"""Fresh bounded R7H rerun on the frozen R7H.1 application checkpoint.

The tests deliberately use the production-shaped PostgreSQL, object-storage,
worker, QA, registration, and review boundaries.  They emit sanitized JSON
ledger rows for the evidence package; UUIDs belong only to the disposable
package database.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
from contextlib import AsyncExitStack
from datetime import UTC, datetime, timedelta
from types import ModuleType, SimpleNamespace
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.test_private_media import NullEmail
from tests.integration.test_r7_foundation import _actor, _transition
from tests.integration.test_r7d_handoff import _graph, _png, _request_job_cancellation
from tests.integration.test_r7f_review import _authenticated_client, _role_user

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
)
from scale_model_collection.r7_candidate_registration import (
    R7C_REGISTRATION_VERSION,
    R7CandidateRegistrationCommand,
    R7CandidateRegistrationService,
    r7_qa_set_fingerprint,
    r7_rights_set_fingerprint,
)
from scale_model_collection.r7_media_recovery import (
    R7ActorKind,
    R7AttemptCorrectionOutcome,
    R7AttemptState,
    R7AuthorityKind,
    R7ConsumeCorrectionCommand,
    R7FoundationRepository,
    R7HandoffState,
    R7OperationKind,
    R7PacketEvidenceMode,
    R7ResourceKind,
    canonical_sha256,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7CorrectionRequest,
    R7ExternalResultReceipt,
    R7FactualVisualQaResult,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7RenderAttempt,
    R7RenderHandoff,
    R7ReviewerRecommendation,
    R7SubjectIdentityVersion,
    R7TechnicalQaResult,
)
from scale_model_collection.r7_review import product_effect_counts
from scale_model_collection.r7_rights_qa import (
    R7_TEST_STUB_MODEL_VERSION,
    R7CompleteAttemptCommand,
    R7FactualQaCommand,
    R7QaService,
    R7TechnicalQaCommand,
)
from scale_model_collection.storage import S3ObjectStorage, StorageNotFound

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

ORIGIN = "http://testserver"


@pytest.fixture
def r7h_api() -> ModuleType:
    return importlib.import_module("scale_model_collection.r7_handoff")


@pytest.fixture
async def r7h_storage() -> S3ObjectStorage:
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("R7H rerun requires the isolated Garage service")
    settings = _settings()
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin=ORIGIN)
    return storage


def _settings() -> Settings:
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL", "http://127.0.0.1:13997")
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id=f"r7h-rerun-{uuid4()}",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=isolated_s3_bucket(),
        s3_access_key=SecretStr(os.getenv("SMC_S3_ACCESS_KEY", "garage")),
        s3_secret_key=SecretStr(os.getenv("SMC_S3_SECRET_KEY", "garage-secret")),
        s3_manage_bucket=True,
    )


async def _zero_effect_inventory(database) -> dict[str, int]:  # type: ignore[no-untyped-def]
    async with database.sessions() as session:
        return {
            "background_jobs": int(
                await session.scalar(select(func.count()).select_from(BackgroundJob)) or 0
            ),
            "catalogue_media": int(
                await session.scalar(select(func.count()).select_from(CatalogueMedia)) or 0
            ),
            "publications": int(
                await session.scalar(
                    select(func.count()).select_from(CatalogueMediaItemPublication)
                )
                or 0
            ),
            "selections": int(
                await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection))
                or 0
            ),
            "suitability": int(
                await session.scalar(select(func.count()).select_from(CatalogueItemMediaDecision))
                or 0
            ),
        }


async def _known_storage_keys(database) -> set[str]:  # type: ignore[no-untyped-def]
    keys: set[str] = set()
    async with database.sessions() as session:
        for row in await session.scalars(select(CatalogueMedia)):
            keys.add(row.quarantine_storage_key)
            if row.original_storage_key:
                keys.add(row.original_storage_key)
        keys.update(await session.scalars(select(CatalogueMediaDerivative.storage_key)))
        for result in await session.scalars(select(R7ExternalResultReceipt)):
            keys.add(f"r7-results/{result.job_id}/{result.id}/output")
    return keys


async def _delete_exact_storage(database, storage: S3ObjectStorage) -> int:  # type: ignore[no-untyped-def]
    keys = await _known_storage_keys(database)
    for key in sorted(keys):
        try:
            await storage.delete(key=key)
        except StorageNotFound:
            pass
    for key in keys:
        with pytest.raises(StorageNotFound):
            await storage.head(key=key)
    return len(keys)


async def _dispatch_result(
    database,  # type: ignore[no-untyped-def]
    api: ModuleType,
    settings: Settings,
    storage: S3ObjectStorage,
    graph: SimpleNamespace,
    *,
    body: bytes,
    reference: str,
) -> SimpleNamespace:
    service = api.R7HandoffService(database.sessions, storage, settings)
    command = api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    first = await service.dispatch(command)
    replay = await service.dispatch(command)
    assert first.replayed is False and replay.replayed is True
    ingress = await service.enqueue_result(
        api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=body,
            claimed_media_type="image/png",
            provider_result_reference=reference,
        )
    )
    worker = Worker(
        database.sessions,
        settings,
        NullEmail(),
        storage,
        worker_id=f"r7h-ingress-{uuid4()}",
    )
    assert await worker.run_once() is True
    return SimpleNamespace(ingress=ingress, worker=worker, body=body)


async def _record_qa(
    database,  # type: ignore[no-untyped-def]
    storage: S3ObjectStorage,
    settings: Settings,
    graph: SimpleNamespace,
    result: SimpleNamespace,
    *,
    factual_pass: bool,
) -> SimpleNamespace:
    technical_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.TECHNICAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    factual_actor = await _actor(
        database,
        actor_kind=R7ActorKind.WORKER,
        authority_kind=R7AuthorityKind.BOUNDED_WORKER,
        operation_kind=R7OperationKind.FACTUAL_QA_RECORD,
        identity="r7-ingress-worker",
    )
    findings: tuple[dict[str, object], ...] = (
        {"code": "identity_consistent", "outcome": "pass"},
        {"code": "geometry_consistent", "outcome": "pass"},
        {"code": "colour_consistent", "outcome": "pass"},
        {
            "code": "markings_consistent",
            "outcome": "pass",
            "detail": "synthetic deterministic pilot finding",
        },
    )
    if not factual_pass:
        findings += (
            {
                "code": "visual_ambiguity",
                "outcome": "fail",
                "detail": "synthetic correction-required ambiguity",
            },
        )
    service = R7QaService(storage, settings)
    async with database.sessions.begin() as session:
        technical_row = await session.get(R7OperationActor, technical_actor.id)
        factual_row = await session.get(R7OperationActor, factual_actor.id)
        assert technical_row is not None and factual_row is not None
        technical = await service.record_technical_qa(
            session,
            actor=technical_row,
            command=R7TechnicalQaCommand(
                job_id=graph.job_id,
                subject_identity_version_id=graph.subject_id,
                generation_packet_id=graph.packet_id,
                attempt_id=graph.attempt_id,
                external_result_id=result.ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                audit_correlation_id=uuid4(),
            ),
        )
        factual = await service.record_factual_qa(
            session,
            actor=factual_row,
            command=R7FactualQaCommand(
                job_id=graph.job_id,
                subject_identity_version_id=graph.subject_id,
                generation_packet_id=graph.packet_id,
                external_result_id=result.ingress.external_result_id,
                run_number=1,
                supersedes_id=None,
                evidence_mode="deterministic_test_stub",
                findings=findings,
                model_version=R7_TEST_STUB_MODEL_VERSION,
                operator_evidence_reference=None,
                audit_correlation_id=uuid4(),
            ),
        )
    return SimpleNamespace(technical=technical, factual=factual, service=service)


async def _complete_attempt(
    database,  # type: ignore[no-untyped-def]
    graph: SimpleNamespace,
    result: SimpleNamespace,
    qa: SimpleNamespace,
) -> None:
    async with database.sessions.begin() as session:
        actor = await session.get(R7OperationActor, graph.attempt_actor_id)
        assert actor is not None
        completed = await qa.service.complete_attempt(
            session,
            actor=actor,
            command=R7CompleteAttemptCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                external_result_id=result.ingress.external_result_id,
                technical_qa_result_id=qa.technical.id,
                factual_visual_qa_result_id=qa.factual.id,
                expected_version=5,
                idempotency_key=uuid4(),
                audit_correlation_id=uuid4(),
            ),
        )
        assert completed.state == R7AttemptState.COMPLETED


async def _register_candidate(
    database,  # type: ignore[no-untyped-def]
    storage: S3ObjectStorage,
    settings: Settings,
    graph: SimpleNamespace,
    result: SimpleNamespace,
    qa: SimpleNamespace,
) -> SimpleNamespace:
    rights = (
        r7_rights_set_fingerprint(
            [
                (
                    1,
                    graph.source_id,
                    graph.source_checksum,
                    graph.rights_id,
                    graph.rights_fingerprint,
                )
            ]
        )
        if graph.source_id is not None
        else graph.rights_fingerprint
    )
    qa_fingerprint = r7_qa_set_fingerprint(
        technical_qa_result_id=qa.technical.id,
        technical_outcome=qa.technical.outcome,
        technical_evidence_checksum=qa.technical.evidence_checksum,
        factual_visual_qa_result_id=qa.factual.id,
        factual_outcome=qa.factual.outcome,
        factual_evidence_checksum=qa.factual.evidence_checksum,
    )
    api = importlib.import_module("scale_model_collection.r7_handoff")
    checksum = hashlib.sha256(result.body).digest()
    token = api.r7d_temporary_receipt_token(
        settings,
        job_id=graph.job_id,
        handoff_id=graph.handoff_id,
        external_result_id=result.ingress.external_result_id,
        output_checksum=checksum,
    )
    registration = await R7CandidateRegistrationService(
        database.sessions, storage, settings
    ).register(
        R7CandidateRegistrationCommand(
            idempotency_key=uuid4(),
            operation_version=R7C_REGISTRATION_VERSION,
            job_id=graph.job_id,
            subject_identity_version_id=graph.subject_id,
            generation_packet_id=graph.packet_id,
            render_attempt_id=graph.attempt_id,
            external_result_id=result.ingress.external_result_id,
            catalogue_item_id=graph.item_id,
            expected_item_facts_fingerprint=graph.facts,
            output_checksum=checksum,
            output_byte_size=len(result.body),
            output_media_type="image/png",
            rights_set_fingerprint=rights,
            technical_qa_result_id=qa.technical.id,
            factual_visual_qa_result_id=qa.factual.id,
            qa_set_fingerprint=qa_fingerprint,
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            temporary_object_receipt_token=token,
        )
    )
    worker = Worker(
        database.sessions,
        settings,
        NullEmail(),
        storage,
        worker_id=f"r7h-media-{uuid4()}",
    )
    assert await worker.run_once() is True
    async with database.sessions() as session:
        media = await session.get(CatalogueMedia, registration.catalogue_media_id)
        assert media is not None and media.processing_status == "pending_review"
    return SimpleNamespace(
        registration_id=registration.registration_id,
        media_id=registration.catalogue_media_id,
    )


async def _review_candidate(
    database,  # type: ignore[no-untyped-def]
    storage: S3ObjectStorage,
    settings: Settings,
    graph: SimpleNamespace,
    registered: SimpleNamespace,
) -> SimpleNamespace:
    reviewer_id = await _role_user(database, reviewer=True)
    ordinary_id = await _role_user(database)
    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncExitStack() as stack:
        guest = await stack.enter_async_context(
            AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
        )
        reviewer, reviewer_headers = await _authenticated_client(
            stack,
            app=app,
            database=database,
            settings=settings,
            user_id=reviewer_id,
        )
        ordinary, _ = await _authenticated_client(
            stack,
            app=app,
            database=database,
            settings=settings,
            user_id=ordinary_id,
        )
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=database,
            settings=settings,
            user_id=graph.owner_id,
        )
        assert (await guest.get("/api/v1/catalogue/review/r7-candidates")).status_code == 401
        assert (await ordinary.get("/api/v1/catalogue/review/r7-candidates")).status_code == 403
        detail = await reviewer.get(
            f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}"
        )
        assert detail.status_code == 200, detail.text
        review_fingerprint = detail.json()["review_fingerprint"]
        denied = await reviewer.post(
            f"/api/v1/catalogue/review/media/{registered.media_id}/approve",
            headers=reviewer_headers,
            json={"review_fingerprint": review_fingerprint, "reason": "Reviewer is advisory."},
        )
        assert denied.status_code == 403
        recommendation = await reviewer.post(
            f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}/recommendations",
            headers=reviewer_headers,
            json={
                "review_fingerprint": review_fingerprint,
                "outcome": "recommend_approve",
                "reason": "Synthetic bounded pilot candidate checked.",
            },
        )
        assert recommendation.status_code == 200, recommendation.text
        owner_detail = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}"
        )
        owner_fingerprint = owner_detail.json()["review_fingerprint"]
        approved = await owner.post(
            f"/api/v1/catalogue/review/media/{registered.media_id}/approve",
            headers=owner_headers,
            json={
                "review_fingerprint": owner_fingerprint,
                "reason": "Owner explicitly approves this synthetic pilot candidate.",
            },
        )
        assert approved.status_code == 200, approved.text
    async with database.sessions() as session:
        recommendation_row = await session.scalar(
            select(R7ReviewerRecommendation).where(
                R7ReviewerRecommendation.candidate_registration_id == registered.registration_id
            )
        )
        assert recommendation_row is not None
        assert await product_effect_counts(session, graph.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }
    return SimpleNamespace(recommendation_id=recommendation_row.id, owner_action="approved")


async def _ledger(
    database,  # type: ignore[no-untyped-def]
    *,
    key: str,
    graph: SimpleNamespace,
    final_disposition: str,
    registration: SimpleNamespace | None = None,
    review: SimpleNamespace | None = None,
    correction_id: UUID | None = None,
) -> None:
    async with database.sessions() as session:
        packet = await session.get(R7GenerationPacket, graph.packet_id)
        subject = await session.get(R7SubjectIdentityVersion, graph.subject_id)
        attempt = await session.get(R7RenderAttempt, graph.attempt_id)
        result = await session.scalar(
            select(R7ExternalResultReceipt)
            .where(R7ExternalResultReceipt.job_id == graph.job_id)
            .order_by(R7ExternalResultReceipt.created_at.desc())
        )
        technical = await session.scalar(
            select(R7TechnicalQaResult)
            .where(R7TechnicalQaResult.job_id == graph.job_id)
            .order_by(R7TechnicalQaResult.created_at.desc())
        )
        factual = await session.scalar(
            select(R7FactualVisualQaResult)
            .where(R7FactualVisualQaResult.job_id == graph.job_id)
            .order_by(R7FactualVisualQaResult.created_at.desc())
        )
        media = await session.get(CatalogueMedia, registration.media_id) if registration else None
        assert packet is not None and subject is not None and attempt is not None
        row = {
            "candidate_registration_id": (
                str(registration.registration_id) if registration else None
            ),
            "catalogue_item_id": str(graph.item_id),
            "catalogue_media_id": str(media.id) if media else None,
            "catalogue_media_state": media.processing_status if media else None,
            "correction_request_id": str(correction_id) if correction_id else None,
            "evidence_mode": packet.evidence_mode,
            "evidence_mode_version": packet.evidence_mode_version,
            "factual_qa_evidence_checksum": (factual.evidence_checksum.hex() if factual else None),
            "factual_qa_id": str(factual.id) if factual else None,
            "factual_qa_outcome": factual.outcome if factual else None,
            "final_disposition": final_disposition,
            "generation_packet_id": str(packet.id),
            "handoff_id": str(graph.handoff_id),
            "identity_checksum": subject.identity_fingerprint.hex(),
            "identity_version_id": str(subject.id),
            "owner_action": review.owner_action if review else None,
            "owner_attestation_fingerprint": (
                packet.owner_reference_attestation_fingerprint.hex()
                if packet.owner_reference_attestation_fingerprint
                else None
            ),
            "owner_external_reference_use_declared": (packet.owner_external_reference_use_declared),
            "packet_checksum": packet.packet_checksum.hex(),
            "packet_version": packet.packet_version,
            "platform_reference_pixels_supplied": packet.platform_reference_pixels_supplied,
            "public_projection_before": "unchanged/no_r7_publication",
            "public_projection_after": "unchanged/no_r7_publication",
            "reference_id": str(graph.source_id) if graph.source_id else None,
            "result_checksum": result.output_checksum.hex() if result else None,
            "result_receipt_id": str(result.id) if result else None,
            "reviewer_recommendation_id": (str(review.recommendation_id) if review else None),
            "rights_disposition_id": str(graph.rights_id) if graph.rights_id else None,
            "rights_status": "allowed" if graph.rights_id else "mode_attestation_or_dossier",
            "subject_key": key,
            "target_granularity": subject.granularity,
            "technical_qa_evidence_checksum": (
                technical.evidence_checksum.hex() if technical else None
            ),
            "technical_qa_id": str(technical.id) if technical else None,
            "technical_qa_outcome": technical.outcome if technical else None,
        }
    print("R7H_RERUN_LEDGER " + json.dumps(row, sort_keys=True), flush=True)


async def _positive_case(
    database,  # type: ignore[no-untyped-def]
    api: ModuleType,
    storage: S3ObjectStorage,
    *,
    key: str,
    mode: str,
    colour: str,
) -> None:
    assert await _zero_effect_inventory(database) == {
        "background_jobs": 0,
        "catalogue_media": 0,
        "publications": 0,
        "selections": 0,
        "suitability": 0,
    }
    settings = _settings()
    graph = await _graph(database, api, evidence_mode=mode)
    if mode != R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING:
        bundle_text = graph.bundle.body.decode("utf-8").casefold()
        assert "http://" not in bundle_text and "https://" not in bundle_text
        assert "source_identifier" not in bundle_text and "reference_url" not in bundle_text
        assert "data:image/" not in bundle_text and "s3://" not in bundle_text
    result = await _dispatch_result(
        database,
        api,
        settings,
        storage,
        graph,
        body=_png(colour),
        reference="interactive-file:package-owned-r7h-rerun.png",
    )
    qa = await _record_qa(database, storage, settings, graph, result, factual_pass=True)
    assert qa.technical.outcome == "pass" and qa.factual.outcome == "pass"
    await _complete_attempt(database, graph, result, qa)
    registered = await _register_candidate(database, storage, settings, graph, result, qa)
    review = await _review_candidate(database, storage, settings, graph, registered)
    await _ledger(
        database,
        key=key,
        graph=graph,
        registration=registered,
        review=review,
        final_disposition="owner_approved_not_selected_not_published",
    )
    removed = await _delete_exact_storage(database, storage)
    assert removed >= 4


async def _create_successor_handoff(
    database,  # type: ignore[no-untyped-def]
    api: ModuleType,
    graph: SimpleNamespace,
    attempt: R7RenderAttempt,
) -> SimpleNamespace:
    handoff_id, handoff_key = uuid4(), uuid4()
    handoff_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.HANDOFF_TRANSITION,
        identity="r7-orchestrator",
    )
    async with database.sessions.begin() as session:
        packet = await session.get(R7GenerationPacket, graph.packet_id)
        subject = await session.get(R7SubjectIdentityVersion, graph.subject_id)
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        assert packet is not None and subject is not None and job is not None
        output_constraints = packet.packet_json["output_constraints"]
        rendering_instructions = packet.packet_json["rendering_instructions"]
        export = api.R7ProviderExportInput(
            handoff_id=handoff_id,
            attempt_id=attempt.id,
            request_idempotency_key=handoff_key,
            subject_facts=subject.identity_json,
            content_kind=packet.packet_json["content_kind"],
            prototype_granularity=packet.packet_json["prototype_granularity"],
            rendering_instructions=rendering_instructions,
            packet_checksum=packet.packet_checksum,
            reference_set_fingerprint=packet.reference_set_fingerprint,
            instruction_checksum=packet.instruction_checksum,
            provider="interactive_file_v1",
            model="operator_selected",
            model_version="v1",
            output_constraints=output_constraints,
            deadline_at=datetime.now(UTC) + timedelta(hours=1),
            evidence_mode=packet.evidence_mode,
            evidence_mode_version=packet.evidence_mode_version,
            factual_dossier_fingerprint=packet.factual_dossier_fingerprint,
            owner_reference_attestation_fingerprint=(
                packet.owner_reference_attestation_fingerprint
            ),
            owner_reference_attestation=packet.owner_reference_attestation_json,
        )
        bundle = api.build_provider_bundle(export)
        handoff = R7RenderHandoff(
            id=handoff_id,
            job_id=job.id,
            attempt_id=attempt.id,
            generation_packet_id=packet.id,
            idempotency_key=handoff_key,
            provider="interactive_file_v1",
            model="operator_selected",
            model_version="v1",
            handoff_mode="interactive",
            expected_packet_checksum=packet.packet_checksum,
            deadline_at=export.deadline_at,
            state=R7HandoffState.PREPARED,
            request_fingerprint=bundle.checksum,
            authorization_reference=job.authorization_reference,
            created_by_actor_id=handoff_actor.id,
            audit_correlation_id=uuid4(),
        )
        session.add(handoff)
        await session.flush([handoff])
    return SimpleNamespace(
        **{
            **vars(graph),
            "attempt_id": attempt.id,
            "attempt_actor_id": attempt.created_by_actor_id,
            "handoff_id": handoff.id,
        }
    )


async def _correction_successor(
    database,  # type: ignore[no-untyped-def]
    api: ModuleType,
    graph: SimpleNamespace,
    qa: SimpleNamespace,
    *,
    reason: str,
) -> tuple[SimpleNamespace, UUID]:
    owner_actor = await _actor(
        database,
        actor_kind=R7ActorKind.USER,
        authority_kind=R7AuthorityKind.OWNER,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        user_id=graph.owner_id,
    )
    service_actor = await _actor(
        database,
        actor_kind=R7ActorKind.SERVICE,
        authority_kind=R7AuthorityKind.BOUNDED_SERVICE,
        operation_kind=R7OperationKind.CORRECTION_TRANSITION,
        identity="r7-orchestrator",
    )
    repository = R7FoundationRepository()
    async with database.sessions.begin() as session:
        job = await session.get(R7MediaRecoveryJob, graph.job_id)
        attempt = await session.get(R7RenderAttempt, graph.attempt_id)
        attempt_actor = await session.get(R7OperationActor, graph.attempt_actor_id)
        owner = await session.get(R7OperationActor, owner_actor.id)
        service = await session.get(R7OperationActor, service_actor.id)
        assert all(row is not None for row in (job, attempt, attempt_actor, owner, service))
        assert job is not None and attempt is not None and attempt_actor is not None
        assert owner is not None and service is not None
        correction = R7CorrectionRequest(
            job_id=job.id,
            failed_attempt_id=attempt.id,
            technical_qa_result_id=qa.technical.id,
            factual_visual_qa_result_id=qa.factual.id,
            idempotency_key=uuid4(),
            instructions_checksum=canonical_sha256({"reason": reason}),
            instructions_json=[{"reason": reason, "action": "correct_and_retry"}],
            next_attempt_ceiling=3,
            state="open",
            request_fingerprint=canonical_sha256({"attempt_id": str(attempt.id), "reason": reason}),
            authorization_reference=job.authorization_reference,
            created_by_actor_id=owner.id,
            audit_correlation_id=uuid4(),
        )
        session.add(correction)
        await session.flush([correction])
        await repository.transition(
            session,
            actor=attempt_actor,
            request=_transition(
                operation=R7OperationKind.ATTEMPT_TRANSITION,
                resource=R7ResourceKind.ATTEMPT,
                job_id=job.id,
                resource_id=attempt.id,
                current=R7AttemptState.QA_PENDING,
                target=R7AttemptState.CORRECTION_REQUIRED,
                version=5,
                authorization_reference=job.authorization_reference,
                outcome=R7AttemptCorrectionOutcome(correction_request_id=correction.id),
            ),
        )
        await repository.transition(
            session,
            actor=owner,
            request=_transition(
                operation=R7OperationKind.CORRECTION_TRANSITION,
                resource=R7ResourceKind.CORRECTION,
                job_id=job.id,
                resource_id=correction.id,
                current="open",
                target="accepted",
                version=1,
                authorization_reference=job.authorization_reference,
            ),
        )
        consume = R7ConsumeCorrectionCommand(
            job_id=job.id,
            correction_request_id=correction.id,
            expected_version=2,
            idempotency_key=uuid4(),
            request_fingerprint=canonical_sha256(
                {"correction_id": str(correction.id), "successor": 2}
            ),
            authorization_reference=job.authorization_reference,
            audit_correlation_id=uuid4(),
        )
        consumed = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=service,
            attempt_actor=attempt_actor,
            command=consume,
        )
        assert consumed.next_attempt.ordinal == 2
        assert consumed.next_attempt.correction_request_id == correction.id
        replay = await repository.consume_correction_and_create_attempt(
            session,
            correction_actor=service,
            attempt_actor=attempt_actor,
            command=consume,
        )
        assert replay.replayed is True and replay.next_attempt.id == consumed.next_attempt.id
        successor = consumed.next_attempt
        correction_id = correction.id
    return await _create_successor_handoff(database, api, graph, successor), correction_id


async def _corrected_case(
    database,  # type: ignore[no-untyped-def]
    api: ModuleType,
    storage: S3ObjectStorage,
    *,
    key: str,
    technical_failure: bool,
) -> None:
    assert (await _zero_effect_inventory(database))["catalogue_media"] == 0
    settings = _settings()
    graph = await _graph(database, api)
    first = await _dispatch_result(
        database,
        api,
        settings,
        storage,
        graph,
        body=_png("#882f35"),
        reference="interactive-file:first-attempt.png",
    )
    if technical_failure:
        await storage.put(
            key=first.ingress.storage_key,
            body=b"not-a-raster",
            content_type="image/png",
        )
    first_qa = await _record_qa(
        database,
        storage,
        settings,
        graph,
        first,
        factual_pass=technical_failure,
    )
    if technical_failure:
        assert first_qa.technical.outcome == "fail"
    else:
        assert first_qa.technical.outcome == "pass"
        assert first_qa.factual.outcome == "fail"
    successor, correction_id = await _correction_successor(
        database,
        api,
        graph,
        first_qa,
        reason="technical_raster_failure" if technical_failure else "factual_visual_mismatch",
    )
    corrected = await _dispatch_result(
        database,
        api,
        settings,
        storage,
        successor,
        body=_png("#3f6b57"),
        reference="interactive-file:corrected-attempt.png",
    )
    corrected_qa = await _record_qa(
        database,
        storage,
        settings,
        successor,
        corrected,
        factual_pass=True,
    )
    assert corrected_qa.technical.outcome == "pass"
    assert corrected_qa.factual.outcome == "pass"
    await _complete_attempt(database, successor, corrected, corrected_qa)
    registered = await _register_candidate(
        database, storage, settings, successor, corrected, corrected_qa
    )
    review = await _review_candidate(database, storage, settings, successor, registered)
    async with database.sessions() as session:
        attempts = list(
            await session.scalars(
                select(R7RenderAttempt)
                .where(R7RenderAttempt.job_id == graph.job_id)
                .order_by(R7RenderAttempt.ordinal)
            )
        )
        assert [row.ordinal for row in attempts] == [1, 2]
        assert attempts[0].state == R7AttemptState.CORRECTION_REQUIRED
        assert attempts[1].state == R7AttemptState.COMPLETED
        assert attempts[1].attempt_ceiling == 3
    await _ledger(
        database,
        key=key,
        graph=successor,
        registration=registered,
        review=review,
        correction_id=correction_id,
        final_disposition="corrected_owner_approved_not_selected_not_published",
    )
    await _delete_exact_storage(database, storage)


async def test_p1_licensed_reference_success_real_garage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    await _positive_case(
        r7_database,
        r7h_api,
        r7h_storage,
        key="P1-licensed-reference-success",
        mode=R7PacketEvidenceMode.LICENSED_VISUAL_CONDITIONING,
        colour="#a65a44",
    )


async def test_p2_research_grounded_text_only_success_real_garage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    await _positive_case(
        r7_database,
        r7h_api,
        r7h_storage,
        key="P2-research-grounded-text-only-success",
        mode=R7PacketEvidenceMode.RESEARCH_GROUNDED_TEXT_ONLY,
        colour="#305b76",
    )


async def test_p3_technical_qa_correction_real_garage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    await _corrected_case(
        r7_database,
        r7h_api,
        r7h_storage,
        key="P3-technical-qa-correction",
        technical_failure=True,
    )


async def test_p4_factual_visual_qa_correction_real_garage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    await _corrected_case(
        r7_database,
        r7h_api,
        r7h_storage,
        key="P4-factual-visual-qa-correction",
        technical_failure=False,
    )


async def test_p6_owner_guided_manual_fallback_real_garage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    await _positive_case(
        r7_database,
        r7h_api,
        r7h_storage,
        key="P6-owner-guided-manual-fallback",
        mode=R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION,
        colour="#6d6659",
    )


async def test_p5_cancel_before_adoption_has_no_candidate_or_media(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    settings = _settings()
    graph = await _graph(r7_database, r7h_api)
    service = r7h_api.R7HandoffService(r7_database.sessions, r7h_storage, settings)
    command = r7h_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    await service.dispatch(command)
    ingress = await service.enqueue_result(
        r7h_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=uuid4(),
            body=_png("#786452"),
            claimed_media_type="image/png",
            provider_result_reference="interactive-file:cancelled-before-adoption.png",
        )
    )
    await _request_job_cancellation(r7_database, graph)
    worker = Worker(
        r7_database.sessions,
        settings,
        NullEmail(),
        r7h_storage,
        worker_id="r7h-cancel-worker",
    )
    assert await worker.run_once() is True
    with pytest.raises(StorageNotFound):
        await r7h_storage.head(key=ingress.storage_key)
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(R7CandidateRegistrationOperation))
            == 0
        )
    await _ledger(
        r7_database,
        key="P5-cancel-before-adoption",
        graph=graph,
        final_disposition="cancelled_without_product_effect",
    )


async def test_p7_incomplete_legacy_rights_block_before_storage(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    settings = _settings()
    graph = await _graph(r7_database, r7h_api, legacy_rights=True)
    service = r7h_api.R7HandoffService(r7_database.sessions, r7h_storage, settings)
    with pytest.raises(Exception, match="rights|eligible|legacy"):
        await service.dispatch(
            r7h_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
        )
    assert await _known_storage_keys(r7_database) == set()
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0
    await _ledger(
        r7_database,
        key="P7-incomplete-rights-blocker",
        graph=graph,
        final_disposition="blocked_before_handoff_and_storage",
    )


async def test_p8_exact_replay_conflict_and_stale_facts_fail_closed(
    r7_database, r7h_api: ModuleType, r7h_storage: S3ObjectStorage
) -> None:  # type: ignore[no-untyped-def]
    settings = _settings()
    graph = await _graph(r7_database, r7h_api)
    service = r7h_api.R7HandoffService(r7_database.sessions, r7h_storage, settings)
    command = r7h_api.R7HandoffCommand(graph.job_id, graph.attempt_id, graph.handoff_id)
    assert (await service.dispatch(command)).replayed is False
    assert (await service.dispatch(command)).replayed is True
    key = uuid4()
    first = await service.enqueue_result(
        r7h_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=key,
            body=_png("#456a61"),
            claimed_media_type="image/png",
            provider_result_reference="interactive-file:exact-replay.png",
        )
    )
    replay = await service.enqueue_result(
        r7h_api.R7ResultIngressCommand(
            job_id=graph.job_id,
            attempt_id=graph.attempt_id,
            handoff_id=graph.handoff_id,
            idempotency_key=key,
            body=_png("#456a61"),
            claimed_media_type="image/png",
            provider_result_reference="interactive-file:exact-replay.png",
        )
    )
    assert first == replay
    with pytest.raises(Exception, match="idempotency|conflict"):
        await service.enqueue_result(
            r7h_api.R7ResultIngressCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
                idempotency_key=key,
                body=_png("#111111"),
                claimed_media_type="image/png",
                provider_result_reference="interactive-file:conflicting-replay.png",
            )
        )
    async with r7_database.sessions.begin() as session:
        item = await session.get(CatalogueItem, graph.item_id)
        assert item is not None
        item.name = "Changed after packet authorization"
        item.normalized_name = "changed after packet authorization"
        item.lock_version += 1
    worker = Worker(
        r7_database.sessions,
        settings,
        NullEmail(),
        r7h_storage,
        worker_id="r7h-stale-worker",
    )
    assert await worker.run_once() is True
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueMedia)) == 0
    await _ledger(
        r7_database,
        key="P8-exact-replay-conflict-stale-facts",
        graph=graph,
        final_disposition="exact_replay_then_stale_facts_blocked",
    )
    await _delete_exact_storage(r7_database, r7h_storage)
