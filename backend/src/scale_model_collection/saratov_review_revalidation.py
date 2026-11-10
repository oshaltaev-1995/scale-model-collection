"""One bounded operator revalidation of the already accepted Saratov cohort.

No bytes, selection, suitability, publication, factory or R7 state is written. A stale technical
review is refreshed only after exact bytes/rights/derivatives are checked; all existing public
authorizations must then pass the ordinary projector or the transaction is rolled back.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.auth import audit
from scale_model_collection.catalogue_media import (
    RightsDeclaration,
    approved_primary_rows,
    review_fingerprint,
    review_row,
    validate_rights,
)
from scale_model_collection.catalogue_media_review import (
    active_decisions,
    current_selections,
    item_publication_readiness,
)
from scale_model_collection.catalogue_public_media_registry import PUBLIC_SARATOV_MEDIA_CHECKSUMS
from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.media_processing import process_image
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaDerivative,
    User,
)
from scale_model_collection.r7_models import R7CandidateRegistrationOperation
from scale_model_collection.storage import ObjectStorage, S3ObjectStorage

MANIFEST_SHA256 = "58e13811074abce48e971151bcc5d26a4353760f081edce391289a75b6e11f70"
CONFIRMATION = "REVALIDATE ACCEPTED 52 SARATOV REVIEWS"
REASON = "Owner-authorized current-byte revalidation of accepted Saratov cohort, 2026-11-10"


def _seal(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def verify_manifest(path: Path) -> dict[UUID, bytes]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("SARATOV_MANIFEST_CHANGED")
    manifest = json.loads(raw)
    targets = {
        UUID(row["releases"][0]["catalogue_item_id"]): bytes.fromhex(
            row["selected_asset"]["sha256"]
        )
        for row in manifest["relationships"]
    }
    if len(targets) != 52 or targets != dict(PUBLIC_SARATOV_MEDIA_CHECKSUMS):
        raise ValueError("SARATOV_REGISTRY_MISMATCH")
    return targets


async def _validate_bytes(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    row: CatalogueMedia,
    expected: bytes,
) -> list[dict[str, object]]:
    if (
        row.processing_status != "approved"
        or row.content_sha256 != expected
        or not row.original_storage_key
        or row.objects_deleted_at is not None
        or row.withdrawn_at is not None
        or row.hidden_at is not None
        or not (row.rights_declaration_version and row.rights_declaration_version.strip())
        or row.rights_declared_at is None
    ):
        raise ValueError(f"SARATOV_MEDIA_INELIGIBLE:{row.id}")
    validate_rights(
        RightsDeclaration(
            rights_basis=row.rights_basis or "",
            confirmed=row.rights_confirmed,
            source_url=row.source_url,
            licence_name=row.licence_name,
            licence_url=row.licence_url,
            permission_reference=row.permission_reference,
            evidence_note=row.evidence_note,
            attribution_required=row.attribution_required,
            public_attribution=row.public_attribution,
            caption=row.caption,
        )
    )
    body = await storage.get(key=row.original_storage_key)
    if hashlib.sha256(body).digest() != expected:
        raise ValueError("SARATOV_ORIGINAL_CHECKSUM_MISMATCH")
    original = await asyncio.to_thread(process_image, body, row.declared_media_type, settings)
    if (original.byte_size, original.width, original.height, original.detected_media_type) != (
        row.byte_size,
        row.width,
        row.height,
        row.detected_media_type,
    ):
        raise ValueError("SARATOV_ORIGINAL_METADATA_MISMATCH")
    derivatives = list(
        await session.scalars(
            select(CatalogueMediaDerivative)
            .where(CatalogueMediaDerivative.catalogue_media_id == row.id)
            .order_by(CatalogueMediaDerivative.kind)
        )
    )
    if len(derivatives) != 3 or {entry.kind for entry in derivatives} != {
        "thumbnail",
        "gallery",
        "detail",
    }:
        raise ValueError("SARATOV_DERIVATIVES_INCOMPLETE")
    evidence: list[dict[str, object]] = []
    for entry in derivatives:
        payload = await storage.get(key=entry.storage_key)
        decoded = await asyncio.to_thread(process_image, payload, entry.media_type, settings)
        if (decoded.byte_size, decoded.width, decoded.height) != (
            entry.byte_size,
            entry.width,
            entry.height,
        ):
            raise ValueError("SARATOV_DERIVATIVE_METADATA_MISMATCH")
        evidence.append(
            {
                "id": str(entry.id),
                "kind": entry.kind,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes": len(payload),
            }
        )
    return evidence


async def revalidate_accepted_reviews(
    session: AsyncSession,
    *,
    storage: ObjectStorage,
    settings: Settings,
    owner_id: UUID,
    targets: Mapping[UUID, bytes],
    apply: bool = False,
    expected_plan_sha256: str | None = None,
) -> dict[str, object]:
    """Caller owns the transaction; synthetic tests supply their own small exact target set."""
    owner_query = select(User).where(User.id == owner_id)
    owner = await session.scalar(owner_query.with_for_update() if apply else owner_query)
    if owner is None or not owner.is_owner_admin or owner.status != "active" or owner.deleted_at:
        raise ValueError("SARATOV_ACTIVE_OWNER_REQUIRED")
    ids = sorted(targets, key=str)
    if not ids or len(ids) > 52:
        raise ValueError("SARATOV_TARGET_BOUND_INVALID")
    selections = await current_selections(session, ids)
    if set(selections) != set(ids):
        raise ValueError("SARATOV_SELECTION_MISSING")
    media_ids = {value.media.id for value in selections.values()}
    media_ids.update(
        value.media.duplicate_of_id for value in selections.values() if value.media.duplicate_of_id
    )
    if apply:
        attached_ids = set(
            await session.scalars(
                select(CatalogueMedia.catalogue_item_id).where(CatalogueMedia.id.in_(media_ids))
            )
        )
        await session.execute(
            select(CatalogueItem.id)
            .where(CatalogueItem.id.in_(set(ids) | attached_ids))
            .order_by(CatalogueItem.id)
            .with_for_update()
        )
        await session.execute(
            select(CatalogueMedia.id)
            .where(CatalogueMedia.id.in_(media_ids))
            .order_by(CatalogueMedia.id)
            .with_for_update()
        )
        await session.execute(
            select(CatalogueMediaDerivative.id)
            .where(CatalogueMediaDerivative.catalogue_media_id.in_(media_ids))
            .order_by(CatalogueMediaDerivative.id)
            .with_for_update()
        )
        for model in (CatalogueItemMediaSelection, CatalogueItemMediaDecision):
            await session.execute(
                select(model.id)
                .where(model.catalogue_item_id.in_(ids), model.superseded_at.is_(None))
                .order_by(model.id)
                .with_for_update()
            )
        session.expire_all()
        owner = await session.scalar(owner_query.execution_options(populate_existing=True))
        if (
            owner is None
            or not owner.is_owner_admin
            or owner.status != "active"
            or owner.deleted_at
        ):
            raise ValueError("SARATOV_ACTIVE_OWNER_REQUIRED")
        selections = await current_selections(session, ids)
    if await session.scalar(
        select(R7CandidateRegistrationOperation.id)
        .where(R7CandidateRegistrationOperation.catalogue_media_id.in_(media_ids))
        .limit(1)
    ):
        raise ValueError("SARATOV_R7_REGISTRATION_OUT_OF_SCOPE")
    decisions = await active_decisions(session, ids)
    rows: list[dict[str, object]] = []
    checked: dict[UUID, list[dict[str, object]]] = {}
    stale: dict[UUID, CatalogueMedia] = {}
    for item_id in ids:
        selection = selections.get(item_id)
        decision = decisions.get(item_id)
        if (
            selection is None
            or selection.media.content_sha256 != targets[item_id]
            or decision is None
            or decision.decision != "suitable"
            or decision.selection_fingerprint != selection.fingerprint
        ):
            raise ValueError("SARATOV_SELECTION_OR_SUITABILITY_CHANGED")
        readiness = await item_publication_readiness(session, item_id)
        if set(readiness.blockers) - {"media_review_stale", "canonical_review_stale"}:
            raise ValueError("SARATOV_PUBLICATION_BLOCKED")
        members = [selection.media]
        if selection.media.duplicate_of_id:
            canonical = await session.get(CatalogueMedia, selection.media.duplicate_of_id)
            if canonical is None:
                raise ValueError("SARATOV_CANONICAL_MISSING")
            members.append(canonical)
        member_rows: list[dict[str, object]] = []
        for media in members:
            if media.id not in checked:
                checked[media.id] = await _validate_bytes(
                    session, storage, settings, media, targets[item_id]
                )
            current = review_fingerprint(media)
            if media.review_fingerprint != current:
                stale[media.id] = media
            member_rows.append(
                {
                    "media_id": str(media.id),
                    "current_item_id": str(media.catalogue_item_id),
                    "old_review": media.review_fingerprint.hex()
                    if media.review_fingerprint
                    else None,
                    "current_review": current.hex(),
                    "reviewed_at": media.reviewed_at.isoformat() if media.reviewed_at else None,
                    "reviewer_id": str(media.reviewer_user_id) if media.reviewer_user_id else None,
                    "derivatives": checked[media.id],
                }
            )
        rows.append(
            {
                "item_id": str(item_id),
                "expected_checksum": targets[item_id].hex(),
                "selection": selection.fingerprint.hex(),
                "decision_id": str(decision.id),
                "readiness": readiness.publication_fingerprint.hex(),
                "media": member_rows,
            }
        )
    plan_sha256 = _seal(
        {"manifest_sha256": MANIFEST_SHA256, "owner_id": str(owner_id), "rows": rows}
    )
    report: dict[str, object] = {
        "apply": apply,
        "targets": len(ids),
        "plan_sha256": plan_sha256,
        "stale_media_ids": [str(value) for value in sorted(stale, key=str)],
        "rows": rows,
    }
    if not apply:
        return report
    if expected_plan_sha256 != plan_sha256:
        raise ValueError("SARATOV_DRY_RUN_PLAN_CHANGED")
    for media in stale.values():
        prior = {
            "review_fingerprint": media.review_fingerprint.hex()
            if media.review_fingerprint
            else None,
            "reviewer_user_id": str(media.reviewer_user_id) if media.reviewer_user_id else None,
            "reviewed_at": media.reviewed_at.isoformat() if media.reviewed_at else None,
            "review_reason": media.review_reason,
        }
        review_row(media, reviewer_user_id=owner_id, reason=REASON)
        media.review_fingerprint = review_fingerprint(media)
        audit(
            session,
            action="catalogue_media.approved",
            target_user_id=media.submitter_user_id,
            resource_type="catalogue_media",
            resource_id=media.id,
            request_id="PROD-UAT-CLOSEOUT-20261110",
            actor_user_id=owner_id,
            metadata={
                "catalogue_item_id": str(media.catalogue_item_id),
                "operator_revalidation": "accepted_saratov_v1",
                "manifest_sha256": MANIFEST_SHA256,
                "plan_sha256": plan_sha256,
                "prior_review": prior,
                "current_review_fingerprint": media.review_fingerprint.hex(),
            },
        )
    await session.flush()
    for item_id in ids:
        if not (await item_publication_readiness(session, item_id)).ready:
            raise ValueError("SARATOV_REVALIDATION_NOT_READY")
    for kind in ("thumbnail", "detail"):
        public = await approved_primary_rows(session, ids, derivative_kind=kind)
        if set(public) != set(ids) or any(
            public[item_id][0].content_sha256 != targets[item_id] for item_id in ids
        ):
            raise ValueError("SARATOV_EXISTING_PUBLIC_AUTHORIZATION_NOT_RESTORED")
    report.update(
        {
            "reviews_refreshed": len(stale),
            "public_thumbnail": len(ids),
            "public_detail": len(ids),
            "selection_suitability_publication": "preserved",
        }
    )
    return report


async def _run(args: argparse.Namespace) -> None:
    targets = verify_manifest(args.manifest)
    if args.apply and (args.confirm != CONFIRMATION or not args.plan_sha256):
        raise ValueError("SARATOV_APPLY_REQUIRES_CONFIRMATION_AND_PLAN")
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions.begin() as session:
            if not args.apply:
                await session.execute(text("SET TRANSACTION READ ONLY"))
            report = await revalidate_accepted_reviews(
                session,
                storage=S3ObjectStorage(settings),
                settings=settings,
                owner_id=args.owner,
                targets=targets,
                apply=args.apply,
                expected_plan_sha256=args.plan_sha256,
            )
        print(json.dumps(report, sort_keys=True))
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--owner", type=UUID, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--plan-sha256")
    parser.add_argument("--confirm")
    asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    main()
