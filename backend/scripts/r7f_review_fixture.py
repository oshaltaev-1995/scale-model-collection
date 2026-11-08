"""Create a bounded R7F browser fixture in an isolated test stack.

The fixture deliberately reuses the real R7C graph builder, registration service,
S3-compatible storage and the ordinary media worker.  It never calls a provider.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import io
import json
import os
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

from PIL import Image
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7_foundation import _transition

from scale_model_collection.catalogue_media import (
    approved_primary_rows,
    catalogue_media_keys,
    review_fingerprint,
)
from scale_model_collection.catalogue_media_review import (
    item_publication_readiness,
    publish_item,
    select_item_media,
    set_item_decision,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.jobs import Worker
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    Collection,
    LegalAcceptance,
    User,
    UserStatus,
)
from scale_model_collection.r7_candidate_registration import R7CandidateRegistrationService
from scale_model_collection.r7_media_recovery import (
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7ReviewerRecommendation,
)
from scale_model_collection.security import hash_password, utcnow
from scale_model_collection.storage import S3ObjectStorage, StorageNotFound

PASSWORD = "bounded R7F browser passphrase"  # noqa: S105 - isolated synthetic account
REVIEWER_EMAIL = "r7f-reviewer@example.test"
ORDINARY_EMAIL = "r7f-ordinary@example.test"
OWNER_EMAILS = {
    "approve": "r7f-owner-approve@example.test",
    "reject": "r7f-owner-reject@example.test",
    "tampered": "r7f-owner-tampered@example.test",
}


def _write_manifest(path: Path, manifest: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


def _jpeg(colour: str) -> bytes:
    # The authoritative R7 graph fixture records these exact dimensions.
    image = Image.new("RGB", (120, 80), colour)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=92)
    return output.getvalue()


def _guarded_database_url() -> str:
    value = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(value)
    if os.environ.get("SMC_R7F_REAL_REVIEW") != "1":
        raise RuntimeError("R7F fixture requires SMC_R7F_REAL_REVIEW=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R7F fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R7F fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R7F fixture requires an isolated PostgreSQL *_test database")
    bucket = os.environ.get("SMC_S3_BUCKET", "")
    if not bucket.endswith(("-test", "_test")) or "r7f" not in bucket.casefold():
        raise RuntimeError("R7F fixture requires an R7F-owned test bucket")
    return value


async def _create_role_user(
    database: Database,
    settings: Settings,
    *,
    email: str,
    reviewer: bool,
) -> UUID:
    user_id, collection_id = uuid4(), uuid4()
    now = utcnow()
    async with database.sessions.begin() as session:
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add(
            User(
                id=user_id,
                default_collection_id=collection_id,
                email=email,
                password_hash=hash_password(PASSWORD, settings),
                email_verified_at=now,
                preferred_locale="en",
                preferred_currency="EUR",
                status=UserStatus.ACTIVE,
                is_catalogue_reviewer=reviewer,
                is_owner_admin=False,
                closed_alpha_participant=True,
                onboarding_version=1,
                onboarding_outcome="skipped",
                onboarding_completed_at=now,
            )
        )
        await session.flush()
        session.add_all(
            [
                Collection(
                    id=collection_id,
                    owner_user_id=user_id,
                    name=f"R7F {email.split('@', 1)[0]}",
                    slug=f"r7f-{user_id}",
                    is_default=True,
                ),
                LegalAcceptance(
                    user_id=user_id,
                    document_type="terms",
                    document_version=TERMS_VERSION,
                ),
                LegalAcceptance(
                    user_id=user_id,
                    document_type="privacy_notice",
                    document_version=PRIVACY_POLICY_VERSION,
                ),
            ]
        )
    return user_id


async def _prepare_owner(
    database: Database,
    settings: Settings,
    *,
    owner_id: UUID,
    label: str,
) -> None:
    now = utcnow()
    async with database.sessions.begin() as session:
        owner = await session.get(User, owner_id, with_for_update=True)
        if owner is None:
            raise RuntimeError("R7F graph owner disappeared before fixture preparation")
        owner.email = OWNER_EMAILS[label]
        owner.password_hash = hash_password(PASSWORD, settings)
        owner.email_verified_at = now
        owner.preferred_locale = "en"
        owner.status = UserStatus.ACTIVE
        owner.is_owner_admin = True
        owner.is_catalogue_reviewer = False
        owner.closed_alpha_participant = True
        owner.onboarding_version = 1
        owner.onboarding_outcome = "skipped"
        owner.onboarding_completed_at = now
        session.add_all(
            [
                LegalAcceptance(
                    user_id=owner_id,
                    document_type="terms",
                    document_version=TERMS_VERSION,
                ),
                LegalAcceptance(
                    user_id=owner_id,
                    document_type="privacy_notice",
                    document_version=PRIVACY_POLICY_VERSION,
                ),
            ]
        )


async def _product_effects(database: Database, item_id: UUID) -> dict[str, object]:
    async with database.sessions() as session:
        selections = list(
            await session.scalars(
                select(CatalogueItemMediaSelection)
                .where(CatalogueItemMediaSelection.catalogue_item_id == item_id)
                .order_by(
                    CatalogueItemMediaSelection.created_at,
                    CatalogueItemMediaSelection.id,
                )
            )
        )
        decisions = list(
            await session.scalars(
                select(CatalogueItemMediaDecision)
                .where(CatalogueItemMediaDecision.catalogue_item_id == item_id)
                .order_by(
                    CatalogueItemMediaDecision.created_at,
                    CatalogueItemMediaDecision.id,
                )
            )
        )
        publications = list(
            await session.scalars(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                .order_by(CatalogueMediaItemPublication.event_number)
            )
        )
        public_rows = await approved_primary_rows(
            session,
            [item_id],
            derivative_kind="thumbnail",
        )
        public = public_rows.get(item_id)
        return {
            "selections": [
                {
                    "id": str(row.id),
                    "media_id": str(row.catalogue_media_id),
                    "superseded_at": (
                        row.superseded_at.isoformat() if row.superseded_at is not None else None
                    ),
                }
                for row in selections
            ],
            "suitability": [
                {
                    "decision": row.decision,
                    "id": str(row.id),
                    "media_id": str(row.catalogue_media_id),
                    "superseded_at": (
                        row.superseded_at.isoformat() if row.superseded_at is not None else None
                    ),
                }
                for row in decisions
            ],
            "publications": [
                {
                    "decision_id": str(row.decision_id) if row.decision_id else None,
                    "event_number": row.event_number,
                    "event_type": row.event_type,
                    "id": str(row.id),
                    "media_id": str(row.catalogue_media_id) if row.catalogue_media_id else None,
                    "selection_id": str(row.selection_id) if row.selection_id else None,
                }
                for row in publications
            ],
            "public_projection": (
                {
                    "derivative_id": str(public[1].id),
                    "media_id": str(public[0].id),
                }
                if public is not None
                else None
            ),
            "revocation_ids": [str(row.id) for row in publications if row.event_type == "revoked"],
        }


async def _process_registered_candidates(
    database: Database,
    storage: S3ObjectStorage,
    settings: Settings,
    media_ids: list[UUID],
) -> int:
    worker_settings = settings.model_copy(
        update={"worker_id": f"{settings.worker_id}:r7h3-seed-processor"}
    )
    worker = Worker(
        database.sessions,
        worker_settings,
        NullEmail(),
        storage,
        worker_id=worker_settings.worker_id,
    )
    processed = 0
    while True:
        async with database.sessions() as session:
            rows = list(
                await session.scalars(
                    select(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids))
                )
            )
        states = {row.id: row.processing_status for row in rows}
        if all(states.get(media_id) == "pending_review" for media_id in media_ids):
            return processed
        if any(state in {"failed", "rejected", "duplicate"} for state in states.values()):
            raise RuntimeError(f"R7F media processing failed: {states}")
        if processed >= 100 or not await worker.run_once():
            raise RuntimeError(f"R7F real worker could not settle registered candidates: {states}")
        processed += 1


async def _seed_existing_public_image(
    database: Database,
    storage: S3ObjectStorage,
    *,
    item_id: UUID,
    owner_id: UUID,
    label: str,
) -> tuple[UUID, list[str]]:
    """Publish fixture image A before the unrelated R7 candidate B is reviewed."""

    body = _jpeg({"approve": "#304f73", "reject": "#6e4636", "tampered": "#375a46"}[label])
    checksum = hashlib.sha256(body).digest()
    media_id = uuid4()
    quarantine_key, original_key, derivative_keys = catalogue_media_keys(media_id, owner_id)
    await storage.put(key=original_key, body=body, content_type="image/jpeg")
    for key in derivative_keys.values():
        await storage.put(key=key, body=body, content_type="image/jpeg")

    now = utcnow()
    async with database.sessions.begin() as session:
        media = CatalogueMedia(
            id=media_id,
            catalogue_item_id=item_id,
            original_target_catalogue_item_id=item_id,
            submitter_user_id=owner_id,
            reviewer_user_id=owner_id,
            quarantine_storage_key=quarantine_key,
            original_storage_key=original_key,
            original_filename=f"r7h2-existing-public-{label}.jpg",
            declared_media_type="image/jpeg",
            detected_media_type="image/jpeg",
            byte_size=len(body),
            width=120,
            height=80,
            content_sha256=checksum,
            processing_status="approved",
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="r7h2-browser-v1",
            rights_declared_at=now,
            rights_confirmed=True,
            evidence_note="Synthetic R7H.2 browser fixture created by OMA VERSTAS.",
            attribution_required=False,
            review_fingerprint=None,
            review_reason="Synthetic Owner-approved baseline image.",
            reviewed_at=now,
            sort_order=0,
            is_primary=False,
            upload_expires_at=now + timedelta(days=1),
        )
        media.review_fingerprint = review_fingerprint(media)
        session.add(media)
        session.add_all(
            CatalogueMediaDerivative(
                id=uuid4(),
                catalogue_media_id=media_id,
                kind=kind,
                storage_key=key,
                media_type="image/jpeg",
                byte_size=len(body),
                width=120,
                height=80,
            )
            for kind, key in derivative_keys.items()
        )

    async with database.sessions.begin() as session:
        selection = await select_item_media(
            session,
            item_id=item_id,
            media_id=media_id,
            selected_by_user_id=owner_id,
        )
        item = await session.get(CatalogueItem, item_id)
        if item is None:
            raise RuntimeError("R7H.2 public-image fixture item disappeared")
        await set_item_decision(
            session,
            item_id=item_id,
            expected_fingerprint=selection.selection_fingerprint,
            expected_item_lock_version=item.lock_version,
            decision="suitable",
            comment=None,
            reviewer_user_id=owner_id,
            decision_source="owner",
            source_ref="r7h2-browser-fixture",
        )
        readiness = await item_publication_readiness(session, item_id)
        if not readiness.ready:
            raise RuntimeError(f"R7H.2 public-image fixture is not ready: {readiness.blockers}")
        await publish_item(
            session,
            item_id=item_id,
            expected_readiness_fingerprint=readiness.publication_fingerprint,
            publisher_user_id=owner_id,
        )

    return media_id, [original_key, *derivative_keys.values()]


async def _seed(manifest_path: Path) -> None:
    settings = Settings()
    database = Database(_guarded_database_url())
    storage = S3ObjectStorage(settings)
    try:
        await storage.ensure_bucket(allowed_origin=str(settings.public_app_url).rstrip("/"))
        reviewer_id = await _create_role_user(
            database, settings, email=REVIEWER_EMAIL, reviewer=True
        )
        ordinary_id = await _create_role_user(
            database, settings, email=ORDINARY_EMAIL, reviewer=False
        )
        candidates: dict[str, dict[str, object]] = {}
        registrations = []
        colours = {"approve": "#a65a44", "reject": "#61737d", "tampered": "#b98a4b"}
        graph_module = importlib.import_module("tests.integration.test_r7c_candidate_registration")
        graph_builder = graph_module._r7c_graph
        owner_and_item = graph_module._owner_and_item
        for label in ("approve", "reject", "tampered"):
            owner_id, item_id = await owner_and_item(database)
            await _prepare_owner(
                database,
                settings,
                owner_id=owner_id,
                label=label,
            )
            public_media_id, public_object_keys = await _seed_existing_public_image(
                database,
                storage,
                item_id=item_id,
                owner_id=owner_id,
                label=label,
            )
            baseline = await _product_effects(database, item_id)
            baseline_projection = baseline.get("public_projection")
            if (
                not isinstance(baseline_projection, dict)
                or baseline_projection.get("media_id") != str(public_media_id)
                or baseline.get("revocation_ids") != []
            ):
                raise RuntimeError("R7H.3 image A was not the exact unrevoked public baseline")

            # Only after A is publicly established do we create the current facts, packet,
            # rights/QA evidence and external-result graph for candidate B on the same item.
            graph = await graph_builder(
                database,
                __import__("scale_model_collection.r7_candidate_registration", fromlist=["unused"]),
                storage,
                body=_jpeg(colours[label]),
                owner_id=owner_id,
                catalogue_item_id=item_id,
            )
            before_registration = await _product_effects(database, item_id)
            if before_registration != baseline:
                raise RuntimeError("R7H.3 B inputs changed image A before registration")
            result = await R7CandidateRegistrationService(
                database.sessions, storage, settings
            ).register(graph.command)
            after_registration = await _product_effects(database, item_id)
            if after_registration != baseline:
                raise RuntimeError("R7H.3 B registration changed image A")
            registrations.append(
                (
                    label,
                    graph,
                    result,
                    public_media_id,
                    public_object_keys,
                    {
                        "a_published_before_b_inputs": baseline,
                        "b_inputs_before_registration": before_registration,
                        "b_registered_before_worker": after_registration,
                    },
                )
            )

        media_ids = [result.catalogue_media_id for _label, _graph, result, *_rest in registrations]
        processed_jobs = await _process_registered_candidates(
            database,
            storage,
            settings,
            media_ids,
        )
        for _label, graph, _result, _public_media_id, _keys, chronology in registrations:
            after_worker = await _product_effects(database, graph.item_id)
            if after_worker != chronology["a_published_before_b_inputs"]:
                raise RuntimeError("R7H.3 B worker processing changed image A")
            chronology["b_processed_before_review"] = after_worker
            chronology["worker_jobs_processed"] = processed_jobs

        # The third candidate's recorded rows remain untouched while its exact original object is
        # overwritten with different same-size bytes.  Detail and all mutations must fail closed
        # on actual Garage contents rather than on a convenient database sentinel.
        tampered_result = registrations[2][2]
        async with database.sessions() as session:
            tampered = await session.get(CatalogueMedia, tampered_result.catalogue_media_id)
            if tampered is None or tampered.original_storage_key is None:
                raise RuntimeError("R7F tamper candidate disappeared")
            tampered_key = tampered.original_storage_key
            tampered_media_type = tampered.detected_media_type or "image/jpeg"
        original_bytes = await storage.get(key=tampered_key)
        changed_bytes = bytes([original_bytes[0] ^ 1]) + original_bytes[1:]
        if len(changed_bytes) != len(original_bytes):
            raise RuntimeError("R7F same-size tamper fixture is not deterministic")
        await storage.put(
            key=tampered_key,
            body=changed_bytes,
            content_type=tampered_media_type,
        )

        for (
            label,
            graph,
            result,
            public_media_id,
            public_object_keys,
            chronology,
        ) in registrations:
            async with database.sessions() as session:
                derivatives = list(
                    await session.scalars(
                        select(CatalogueMediaDerivative).where(
                            CatalogueMediaDerivative.catalogue_media_id == result.catalogue_media_id
                        )
                    )
                )
                operation = await session.get(
                    R7CandidateRegistrationOperation, result.registration_id
                )
                media = await session.get(CatalogueMedia, result.catalogue_media_id)
                if operation is None or media is None:
                    raise RuntimeError("R7F registration did not retain its exact media")
            _quarantine, original, expected_derivatives = catalogue_media_keys(
                result.catalogue_media_id, graph.owner_id
            )
            candidates[label] = {
                "owner_email": OWNER_EMAILS[label],
                "owner_id": str(graph.owner_id),
                "item_id": str(graph.item_id),
                "job_id": str(graph.job_id),
                "registration_id": str(result.registration_id),
                "media_id": str(result.catalogue_media_id),
                "processing_job_id": str(result.processing_job_id),
                "media_status": media.processing_status,
                "public_media_id": str(public_media_id),
                "public_object_keys": sorted(public_object_keys),
                "object_keys": sorted(
                    {
                        original,
                        *expected_derivatives.values(),
                        *(row.storage_key for row in derivatives),
                    }
                ),
                "temporary_object_key": graph.temp_key,
                "chronology": chronology,
                "product_effects_before_review": await _product_effects(database, graph.item_id),
            }
            if label == "tampered":
                candidates[label]["tamper"] = {
                    "kind": "original_same_size_overwrite",
                    "recorded_sha256": hashlib.sha256(original_bytes).hexdigest(),
                    "actual_sha256": hashlib.sha256(changed_bytes).hexdigest(),
                    "byte_size": len(changed_bytes),
                }

        manifest = {
            "schema": "r7f-real-review-fixture-v1",
            "created_at": datetime.now(UTC).isoformat(),
            "password": PASSWORD,
            "reviewer": {"id": str(reviewer_id), "email": REVIEWER_EMAIL},
            "ordinary": {"id": str(ordinary_id), "email": ORDINARY_EMAIL},
            "candidates": candidates,
        }
        await asyncio.to_thread(_write_manifest, manifest_path, manifest)
        print(json.dumps({"status": "seeded", "manifest": str(manifest_path)}), flush=True)
    finally:
        await database.dispose()


def _read_manifest(path: Path) -> dict[str, object]:
    return cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))


async def _verify(manifest_path: Path) -> None:
    settings = Settings()
    database = Database(_guarded_database_url())
    storage = S3ObjectStorage(settings)
    try:
        manifest = await asyncio.to_thread(_read_manifest, manifest_path)
        raw_candidates = manifest.get("candidates")
        if not isinstance(raw_candidates, dict):
            raise RuntimeError("R7F manifest has no candidate map")
        verified: dict[str, object] = {}
        for label, expected_status in (
            ("approve", "approved"),
            ("reject", "rejected"),
            ("tampered", "pending_review"),
        ):
            row = raw_candidates.get(label)
            if not isinstance(row, dict):
                raise RuntimeError(f"R7F manifest is missing {label}")
            registration_id = UUID(str(row["registration_id"]))
            media_id = UUID(str(row["media_id"]))
            item_id = UUID(str(row["item_id"]))
            async with database.sessions() as session:
                registration = await session.get(R7CandidateRegistrationOperation, registration_id)
                media = await session.get(CatalogueMedia, media_id)
                recommendation_count = int(
                    await session.scalar(
                        select(func.count())
                        .select_from(R7ReviewerRecommendation)
                        .where(
                            R7ReviewerRecommendation.candidate_registration_id == registration_id
                        )
                    )
                    or 0
                )
            if registration is None or registration.catalogue_media_id != media_id:
                raise RuntimeError(f"R7F {label} registration identity changed")
            if media is None or media.processing_status != expected_status:
                raise RuntimeError(
                    f"R7F {label} media state is {getattr(media, 'processing_status', None)!r}"
                )
            if label != "tampered" and recommendation_count != 1:
                raise RuntimeError(
                    f"R7F {label} recommendation count is {recommendation_count}, expected 1"
                )
            effects = await _product_effects(database, item_id)
            baseline_effects = row.get("product_effects_before_review")
            if effects != baseline_effects:
                raise RuntimeError(
                    f"R7F {label} changed product effects: {effects} != {baseline_effects}"
                )
            public_media_id = UUID(str(row["public_media_id"]))
            async with database.sessions() as session:
                latest_publication = await session.scalar(
                    select(CatalogueMediaItemPublication)
                    .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                    .order_by(CatalogueMediaItemPublication.event_number.desc())
                    .limit(1)
                )
            if (
                latest_publication is None
                or latest_publication.event_type != "published"
                or latest_publication.catalogue_media_id != public_media_id
            ):
                raise RuntimeError(f"R7F {label} changed its existing public image")
            object_keys = row.get("object_keys")
            if not isinstance(object_keys, list):
                raise RuntimeError(f"R7F {label} object-key manifest is invalid")
            for key in object_keys:
                await storage.head(key=str(key))
            public_object_keys = row.get("public_object_keys")
            if not isinstance(public_object_keys, list):
                raise RuntimeError(f"R7F {label} public object-key manifest is invalid")
            for key in public_object_keys:
                await storage.head(key=str(key))
            verified[label] = {
                "after_review": effects,
                "chronology_stages": [
                    "a_published_before_b_inputs",
                    "b_inputs_before_registration",
                    "b_registered_before_worker",
                    "b_processed_before_review",
                    "after_review",
                ],
                "media_status": media.processing_status,
                "recommendation_count": recommendation_count,
                "product_effects": effects,
                "public_media_id": str(public_media_id),
                "retained_object_count": len(object_keys),
            }
        print(json.dumps({"status": "verified", "candidates": verified}), flush=True)
    finally:
        await database.dispose()


async def _terminalize_rejected(manifest_path: Path) -> None:
    """Close the rejected parent and drain the ordinary queue without deleting R7 objects."""

    settings = Settings()
    database = Database(_guarded_database_url())
    storage = S3ObjectStorage(settings)
    try:
        manifest = await asyncio.to_thread(_read_manifest, manifest_path)
        raw_candidates = manifest.get("candidates")
        rejected = raw_candidates.get("reject") if isinstance(raw_candidates, dict) else None
        if not isinstance(rejected, dict):
            raise RuntimeError("R7F manifest has no reject candidate")
        job_id = UUID(str(rejected["job_id"]))
        media_id = UUID(str(rejected["media_id"]))
        object_keys = rejected.get("object_keys")
        if not isinstance(object_keys, list):
            raise RuntimeError("R7F rejected candidate object inventory is invalid")

        async with database.sessions.begin() as session:
            media = await session.get(CatalogueMedia, media_id, with_for_update=True)
            job = await session.get(R7MediaRecoveryJob, job_id, with_for_update=True)
            actor = await session.scalar(
                select(R7OperationActor).where(
                    R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                    R7OperationActor.non_user_identity == "r7-orchestrator",
                )
            )
            if media is None or media.processing_status != "rejected":
                raise RuntimeError("R7F rejected candidate is not ready for terminal history proof")
            if job is None or actor is None:
                raise RuntimeError("R7F rejected parent/transition actor is unavailable")
            if job.state == R7JobState.RUNNING:
                await R7FoundationRepository().transition(
                    session,
                    actor=actor,
                    request=_transition(
                        operation=R7OperationKind.JOB_TRANSITION,
                        resource=R7ResourceKind.JOB,
                        job_id=job.id,
                        resource_id=job.id,
                        current=R7JobState.RUNNING,
                        target=R7JobState.COMPLETED,
                        version=job.lock_version,
                        authorization_reference=job.authorization_reference,
                    ),
                )
            elif job.state != R7JobState.COMPLETED:
                raise RuntimeError(f"R7F rejected parent has unexpected state {job.state!r}")

        worker_settings = settings.model_copy(
            update={"worker_id": f"{settings.worker_id}:r7f1-terminal-drain"}
        )
        worker = Worker(
            database.sessions,
            worker_settings,
            NullEmail(),
            storage,
            worker_id=worker_settings.worker_id,
        )
        drained = 0
        while await worker.run_once():
            drained += 1
            if drained > 100:
                raise RuntimeError("R7F terminal drain exceeded its bounded attempt ceiling")

        async with database.sessions() as session:
            generic_cleanup_jobs = int(
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.kind == "delete_catalogue_media_objects")
                )
                or 0
            )
            job = await session.get(R7MediaRecoveryJob, job_id)
        if generic_cleanup_jobs != 0:
            raise RuntimeError("R7F rejection enqueued forbidden generic media cleanup")
        if job is None or job.state != R7JobState.COMPLETED:
            raise RuntimeError("R7F rejected parent did not remain terminal")
        for key in object_keys:
            await storage.head(key=str(key))
        print(
            json.dumps(
                {
                    "status": "terminal-history-ready",
                    "job_state": job.state,
                    "ordinary_jobs_drained": drained,
                    "generic_cleanup_jobs": generic_cleanup_jobs,
                    "retained_object_count": len(object_keys),
                }
            ),
            flush=True,
        )
    finally:
        await database.dispose()


async def _cleanup(manifest_path: Path) -> None:
    """Delete only the exact synthetic object keys retained in this fixture manifest."""

    settings = Settings()
    database = Database(_guarded_database_url())
    storage = S3ObjectStorage(settings)
    try:
        manifest = await asyncio.to_thread(_read_manifest, manifest_path)
        raw_candidates = manifest.get("candidates")
        if not isinstance(raw_candidates, dict):
            raise RuntimeError("R7F manifest has no candidate map")
        keys: set[str] = set()
        for row in raw_candidates.values():
            if not isinstance(row, dict):
                raise RuntimeError("R7F cleanup candidate inventory is invalid")
            for field in ("object_keys", "public_object_keys"):
                values = row.get(field)
                if not isinstance(values, list) or not all(
                    isinstance(value, str) for value in values
                ):
                    raise RuntimeError(f"R7F cleanup {field} inventory is invalid")
                keys.update(values)
            temporary = row.get("temporary_object_key")
            if not isinstance(temporary, str):
                raise RuntimeError("R7F cleanup temporary object key is invalid")
            keys.add(temporary)
        for key in sorted(keys):
            await storage.delete(key=key)
        residuals: list[str] = []
        for key in sorted(keys):
            try:
                await storage.head(key=key)
            except StorageNotFound:
                continue
            residuals.append(key)
        if residuals:
            raise RuntimeError(f"R7F exact-key cleanup left {len(residuals)} object(s)")
        print(
            json.dumps(
                {
                    "deleted_exact_keys": len(keys),
                    "residual_exact_keys": 0,
                    "status": "cleaned",
                },
                sort_keys=True,
            ),
            flush=True,
        )
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=("seed", "verify", "terminalize-rejected", "cleanup"),
    )
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "seed":
        asyncio.run(_seed(args.manifest))
    elif args.command == "verify":
        asyncio.run(_verify(args.manifest))
    elif args.command == "terminalize-rejected":
        asyncio.run(_terminalize_rejected(args.manifest))
    else:
        asyncio.run(_cleanup(args.manifest))


if __name__ == "__main__":
    main()
