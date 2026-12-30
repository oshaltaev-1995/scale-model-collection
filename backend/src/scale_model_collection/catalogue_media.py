"""Shared Catalogue-media lifecycle, projections, and processing helpers."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.catalogue_public_media_registry import (
    PUBLIC_SARATOV_MEDIA_CHECKSUMS,
)
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationStatus,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueMediaStatus,
    JobStatus,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage

RIGHTS_DECLARATION_VERSION = "catalogue-media-rights-v1"
ACTIVE_SUBMISSION_STATUSES = (
    CatalogueMediaStatus.AWAITING_UPLOAD,
    CatalogueMediaStatus.QUARANTINED,
    CatalogueMediaStatus.PROCESSING,
    CatalogueMediaStatus.PENDING_REVIEW,
)
PUBLISHED_STATUS = CatalogueMediaStatus.APPROVED
PUBLIC_MEDIA_POLICY_VERSION = "complete-reviewed-series-v1"


class CatalogueMediaError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class RightsDeclaration:
    rights_basis: str
    confirmed: bool
    source_url: str | None = None
    licence_name: str | None = None
    licence_url: str | None = None
    permission_reference: str | None = None
    evidence_note: str | None = None
    attribution_required: bool = False
    public_attribution: str | None = None
    caption: str | None = None


def clean_optional(value: str | None) -> str | None:
    cleaned = value.strip() if value else ""
    return cleaned or None


def validate_rights(declaration: RightsDeclaration) -> RightsDeclaration:
    values = RightsDeclaration(
        rights_basis=declaration.rights_basis,
        confirmed=declaration.confirmed,
        source_url=clean_optional(declaration.source_url),
        licence_name=clean_optional(declaration.licence_name),
        licence_url=clean_optional(declaration.licence_url),
        permission_reference=clean_optional(declaration.permission_reference),
        evidence_note=clean_optional(declaration.evidence_note),
        attribution_required=declaration.attribution_required,
        public_attribution=clean_optional(declaration.public_attribution),
        caption=clean_optional(declaration.caption),
    )
    if not values.confirmed:
        raise CatalogueMediaError("CATALOGUE_MEDIA_RIGHTS_CONFIRMATION_REQUIRED")
    if values.rights_basis == "own_work":
        pass
    elif values.rights_basis == "licensed":
        if not (values.source_url and values.licence_name and values.licence_url):
            raise CatalogueMediaError("CATALOGUE_MEDIA_LICENCE_EVIDENCE_REQUIRED")
    elif values.rights_basis == "rights_holder_permission":
        if not values.permission_reference:
            raise CatalogueMediaError("CATALOGUE_MEDIA_PERMISSION_EVIDENCE_REQUIRED")
    elif values.rights_basis == "public_domain":
        if not (values.source_url and values.evidence_note):
            raise CatalogueMediaError("CATALOGUE_MEDIA_PUBLIC_DOMAIN_EVIDENCE_REQUIRED")
    elif values.rights_basis == "generated":
        if not values.evidence_note:
            raise CatalogueMediaError("CATALOGUE_MEDIA_GENERATION_EVIDENCE_REQUIRED")
    else:
        raise CatalogueMediaError("CATALOGUE_MEDIA_RIGHTS_BASIS_INVALID")
    if values.attribution_required and not values.public_attribution:
        raise CatalogueMediaError("CATALOGUE_MEDIA_ATTRIBUTION_REQUIRED")
    return values


def declaration_payload(declaration: RightsDeclaration) -> dict[str, object]:
    return {
        "rights_basis": declaration.rights_basis,
        "confirmed": declaration.confirmed,
        "source_url": declaration.source_url,
        "licence_name": declaration.licence_name,
        "licence_url": declaration.licence_url,
        "permission_reference": declaration.permission_reference,
        "evidence_note": declaration.evidence_note,
        "attribution_required": declaration.attribution_required,
        "public_attribution": declaration.public_attribution,
        "caption": declaration.caption,
    }


def rights_declaration_fingerprint(declaration: RightsDeclaration) -> bytes:
    """Bind a Quick Publish authorization to one normalized rights declaration."""

    payload = {
        "declaration_version": RIGHTS_DECLARATION_VERSION,
        "declaration": declaration_payload(declaration),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).digest()


def stored_declaration_payload(row: CatalogueMedia) -> dict[str, object]:
    return {
        "rights_basis": row.rights_basis,
        "confirmed": row.rights_confirmed,
        "source_url": row.source_url,
        "licence_name": row.licence_name,
        "licence_url": row.licence_url,
        "permission_reference": row.permission_reference,
        "evidence_note": row.evidence_note,
        "attribution_required": row.attribution_required,
        "public_attribution": row.public_attribution,
        "caption": row.caption,
    }


def review_fingerprint(row: CatalogueMedia) -> bytes:
    if row.content_sha256 is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_READY")
    payload = {
        "id": str(row.id),
        "catalogue_item_id": str(row.catalogue_item_id),
        "content_sha256": row.content_sha256.hex(),
        "declared_media_type": row.declared_media_type,
        "detected_media_type": row.detected_media_type,
        "byte_size": row.byte_size,
        "width": row.width,
        "height": row.height,
        "media_type": row.media_type,
        "content_kind": row.content_kind,
        "prototype_granularity": row.prototype_granularity,
        "declaration_version": row.rights_declaration_version,
        "declaration": stored_declaration_payload(row),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).digest()


def catalogue_media_keys(
    media_id: UUID, submitter_user_id: UUID
) -> tuple[str, str, dict[str, str]]:
    quarantine = f"catalogue-media/quarantine/{submitter_user_id}/{media_id}/upload"
    original = f"catalogue-media/originals/{media_id}/original"
    derivatives = {
        kind: f"catalogue-media/derivatives/{media_id}/v1/{kind}.webp"
        for kind in ("thumbnail", "gallery", "detail")
    }
    return quarantine, original, derivatives


def enqueue_catalogue_media_processing(
    session: AsyncSession,
    *,
    media_id: UUID,
    settings: Settings,
    submitter_user_id: UUID | None,
    storage_namespace_id: UUID,
    job_id: UUID | None = None,
    run_after: datetime | None = None,
) -> BackgroundJob:
    """Create the one normal processing job for manual and bounded-service candidates.

    Manual uploads retain their participant submitter.  Internal R7 registration has no
    participant submitter and supplies its fixed bounded-service storage namespace instead.
    The normal worker path and media processor are otherwise identical.
    """

    resolved_job_id = job_id or uuid4()
    payload: dict[str, str | None] = {
        "catalogue_media_id": str(media_id),
        "submitter_user_id": (str(submitter_user_id) if submitter_user_id is not None else None),
        "storage_namespace_id": str(storage_namespace_id),
    }
    job = BackgroundJob(
        id=resolved_job_id,
        kind="process_catalogue_media",
        payload_encrypted=encrypt_job_payload(
            payload,
            job_id=str(resolved_job_id),
            settings=settings,
        ),
        idempotency_key=f"catalogue-media-process:{media_id}",
        status=JobStatus.QUEUED,
        attempts=0,
        max_attempts=settings.worker_max_attempts,
        run_after=run_after or utcnow(),
    )
    session.add(job)
    return job


def public_catalogue_media_is_eligible(
    *, catalogue_item_id: UUID | None = None, series_id: UUID | None = None
) -> bool:
    """Return whether a Catalogue item belongs to a completely reviewed public cohort.

    Eligibility is an exact item membership decision. The historical Saratov lineage has
    no Catalogue series FK, so series membership cannot safely grant access. Cross-series
    items remain denied even when they reuse the same internal illustration target.
    """

    del series_id
    return catalogue_item_id in PUBLIC_SARATOV_MEDIA_CHECKSUMS


async def reviewed_primary_rows(
    session: AsyncSession, item_ids: list[UUID], *, derivative_kind: str = "thumbnail"
) -> dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]]:
    """Resolve individually approved media for privileged review/internal workflows."""

    if not item_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogueMedia, CatalogueMediaDerivative)
            .join(
                CatalogueMediaDerivative,
                (CatalogueMediaDerivative.catalogue_media_id == CatalogueMedia.id)
                & (CatalogueMediaDerivative.kind == derivative_kind),
            )
            .where(
                CatalogueMedia.catalogue_item_id.in_(item_ids),
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
                CatalogueMedia.is_primary.is_(True),
            )
        )
    ).all()
    result = {media.catalogue_item_id: (media, derivative) for media, derivative in rows}
    missing = [item_id for item_id in item_ids if item_id not in result]
    if not missing:
        return result
    reusable = (
        await session.execute(
            select(
                CatalogueIllustrationItemPlan.catalogue_item_id,
                CatalogueMedia,
                CatalogueMediaDerivative,
            )
            .join(
                CatalogueIllustrationJob,
                CatalogueIllustrationJob.id == CatalogueIllustrationItemPlan.illustration_job_id,
            )
            .join(
                CatalogueIllustrationAttempt,
                (CatalogueIllustrationAttempt.illustration_job_id == CatalogueIllustrationJob.id)
                & (
                    CatalogueIllustrationAttempt.attempt_number
                    == CatalogueIllustrationJob.selected_attempt_number
                ),
            )
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id,
            )
            .join(
                CatalogueMediaDerivative,
                (CatalogueMediaDerivative.catalogue_media_id == CatalogueMedia.id)
                & (CatalogueMediaDerivative.kind == derivative_kind),
            )
            .where(
                CatalogueIllustrationItemPlan.catalogue_item_id.in_(missing),
                CatalogueIllustrationJob.status == CatalogueIllustrationStatus.PUBLISHED,
                CatalogueMedia.processing_status == PUBLISHED_STATUS,
            )
            .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
        )
    ).all()
    result.update({item_id: (media, derivative) for item_id, media, derivative in reusable})
    return result


async def approved_primary_rows(
    session: AsyncSession,
    item_ids: list[UUID],
    *,
    derivative_kind: str = "thumbnail",
    zoom_keys: dict[UUID, str] | None = None,
) -> dict[UUID, tuple[CatalogueMedia, CatalogueMediaDerivative]]:
    """Resolve media permitted by the public complete-cohort policy.

    A publication row alone is insufficient. New item checkpoints validate their exact frozen
    selection/decision/checksum and current image-significant facts; legacy cohort checkpoints also
    require current scope membership and active selection/suitability. Both require approved
    canonical media and the requested derivative. Keeping those checks at this shared projection
    boundary covers Catalogue, matching, public collections, feeds, Community links, and Exchange
    consumers without trusting a mutable primary flag.
    """

    # Import lazily to keep the media-processing worker independent of the review projection.
    from scale_model_collection.catalogue_media_review import (
        public_rows_from_cohort_publications,
    )

    return await public_rows_from_cohort_publications(
        session, item_ids, derivative_kind=derivative_kind, zoom_keys=zoom_keys
    )


async def _delete_keys(storage: ObjectStorage, keys: list[str]) -> None:
    for key in dict.fromkeys(keys):
        await storage.delete(key=key)


async def process_catalogue_media(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    media_id: UUID,
    submitter_user_id: UUID | None,
    storage_namespace_id: UUID | None = None,
) -> str:
    namespace_id = storage_namespace_id or submitter_user_id
    if namespace_id is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_STORAGE_NAMESPACE_REQUIRED")
    submitter_predicate = (
        CatalogueMedia.submitter_user_id == submitter_user_id
        if submitter_user_id is not None
        else CatalogueMedia.submitter_user_id.is_(None)
    )
    cleanup_only = False
    async with sessions.begin() as session:
        row = await session.scalar(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.id == media_id,
                submitter_predicate,
            )
            .with_for_update()
        )
        if row is None:
            quarantine, original, derivatives = catalogue_media_keys(media_id, namespace_id)
            await _delete_keys(storage, [quarantine, original, *derivatives.values()])
            return "catalogue-media-missing"
        if row.processing_status in {
            CatalogueMediaStatus.PENDING_REVIEW,
            CatalogueMediaStatus.APPROVED,
            CatalogueMediaStatus.REJECTED,
            CatalogueMediaStatus.HIDDEN,
            CatalogueMediaStatus.DUPLICATE,
            CatalogueMediaStatus.FAILED,
        }:
            await _settle_quick_publish_processing(session, row, settings)
            return f"catalogue-media-{row.processing_status}"
        if row.processing_status == CatalogueMediaStatus.WITHDRAWN:
            cleanup_only = True
        elif row.processing_status not in {
            CatalogueMediaStatus.QUARANTINED,
            CatalogueMediaStatus.PROCESSING,
        }:
            raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FINALIZED")
        else:
            row.processing_status = CatalogueMediaStatus.PROCESSING
            quarantine_key = row.quarantine_storage_key
            declared_media_type = row.declared_media_type
            is_illustration = row.content_kind == "prototype_illustration"
            target_id = row.catalogue_item_id
    quarantine, original_key, derivative_keys = catalogue_media_keys(media_id, namespace_id)
    if cleanup_only:
        await _delete_keys(storage, [quarantine, original_key, *derivative_keys.values()])
        return "catalogue-media-withdrawn"

    data = await storage.get(key=quarantine_key)
    try:
        processed = await asyncio.to_thread(
            process_image,
            data,
            declared_media_type,
            settings,
            catalogue_illustration=is_illustration,
        )
    except ImageRejected as exc:
        await storage.delete(key=quarantine_key)
        async with sessions.begin() as session:
            row = await session.scalar(
                select(CatalogueMedia)
                .where(
                    CatalogueMedia.id == media_id,
                    submitter_predicate,
                )
                .with_for_update()
            )
            if row is not None and row.processing_status != CatalogueMediaStatus.WITHDRAWN:
                row.processing_status = CatalogueMediaStatus.FAILED
                row.error_code = exc.code
                row.is_primary = False
                attempt = await session.scalar(
                    select(CatalogueIllustrationAttempt).where(
                        CatalogueIllustrationAttempt.catalogue_media_id == row.id
                    )
                )
                if attempt is not None:
                    illustration = await session.get(
                        CatalogueIllustrationJob, attempt.illustration_job_id
                    )
                    if illustration is not None:
                        illustration.status = CatalogueIllustrationStatus.QA_FAILED
                await _settle_quick_publish_processing(session, row, settings)
        return f"rejected:{exc.code}"

    checksum = hashlib.sha256(data).digest()
    await storage.put(
        key=original_key,
        body=data,
        content_type=processed.detected_media_type,
    )
    for derivative in processed.derivatives:
        await storage.put(
            key=derivative_keys[derivative.kind],
            body=derivative.body,
            content_type=derivative.media_type,
        )
    await storage.delete(key=quarantine_key)

    remove_generated = False
    completion = "catalogue-media-pending-review"
    async with sessions.begin() as session:
        item = await session.scalar(
            select(CatalogueItem).where(CatalogueItem.id == target_id).with_for_update()
        )
        row = await session.scalar(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.id == media_id,
                submitter_predicate,
            )
            .with_for_update()
        )
        if (
            item is None
            or item.merged_into_id is not None
            or row is None
            or row.processing_status == CatalogueMediaStatus.WITHDRAWN
        ):
            remove_generated = True
            completion = "catalogue-media-target-changed"
            if row is not None:
                if row.processing_status != CatalogueMediaStatus.WITHDRAWN:
                    row.processing_status = CatalogueMediaStatus.FAILED
                    row.error_code = "CATALOGUE_MEDIA_TARGET_CHANGED"
                await _settle_quick_publish_processing(session, row, settings)
        else:
            existing = {
                derivative.kind: derivative
                for derivative in await session.scalars(
                    select(CatalogueMediaDerivative).where(
                        CatalogueMediaDerivative.catalogue_media_id == media_id
                    )
                )
            }
            for generated in processed.derivatives:
                stored = existing.get(generated.kind)
                if stored is None:
                    stored = CatalogueMediaDerivative(
                        catalogue_media_id=media_id, kind=generated.kind
                    )
                    session.add(stored)
                stored.storage_key = derivative_keys[generated.kind]
                stored.media_type = generated.media_type
                stored.byte_size = len(generated.body)
                stored.width = generated.width
                stored.height = generated.height
            duplicate = await session.scalar(
                select(CatalogueMedia)
                .where(
                    CatalogueMedia.catalogue_item_id == row.catalogue_item_id,
                    CatalogueMedia.id != row.id,
                    CatalogueMedia.content_sha256 == checksum,
                    CatalogueMedia.processing_status.in_(
                        [
                            CatalogueMediaStatus.PENDING_REVIEW,
                            CatalogueMediaStatus.APPROVED,
                            CatalogueMediaStatus.HIDDEN,
                        ]
                    ),
                )
                .order_by(CatalogueMedia.created_at, CatalogueMedia.id)
                .limit(1)
            )
            row.original_storage_key = original_key
            row.detected_media_type = processed.detected_media_type
            row.byte_size = processed.byte_size
            row.width = processed.width
            row.height = processed.height
            row.content_sha256 = checksum
            row.error_code = None
            row.processing_status = (
                CatalogueMediaStatus.DUPLICATE
                if duplicate is not None
                else CatalogueMediaStatus.PENDING_REVIEW
            )
            row.duplicate_of_id = duplicate.id if duplicate is not None else None
            row.review_fingerprint = review_fingerprint(row)
            illustration_attempt = await session.scalar(
                select(CatalogueIllustrationAttempt).where(
                    CatalogueIllustrationAttempt.catalogue_media_id == row.id
                )
            )
            if illustration_attempt is not None:
                illustration = await session.get(
                    CatalogueIllustrationJob, illustration_attempt.illustration_job_id
                )
                if (
                    illustration is not None
                    and illustration.selected_attempt_number == illustration_attempt.attempt_number
                ):
                    illustration.status = CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW
            if duplicate is not None:
                completion = "catalogue-media-exact-duplicate"
            await _settle_quick_publish_processing(session, row, settings)
    if remove_generated:
        await _delete_keys(storage, [original_key, *derivative_keys.values()])
    return completion


async def _settle_quick_publish_processing(
    session: AsyncSession, media: CatalogueMedia, settings: Settings
) -> None:
    """Atomically bridge media processing to its narrow durable orchestration job."""

    intent = await session.scalar(
        select(CatalogueMediaQuickPublishIntent)
        .where(CatalogueMediaQuickPublishIntent.catalogue_media_id == media.id)
        .with_for_update()
    )
    if intent is None or intent.status in {
        "stale",
        "blocked",
        "failed",
        "verification_failed",
        "published",
    }:
        return

    outcome: tuple[str, str] | None = None
    if media.processing_status == CatalogueMediaStatus.DUPLICATE:
        intent.status = "blocked"
        intent.error_code = "CATALOGUE_MEDIA_EXACT_DUPLICATE"
        intent.completed_at = utcnow()
        outcome = ("failed", "CATALOGUE_MEDIA_EXACT_DUPLICATE")
    elif media.processing_status == CatalogueMediaStatus.FAILED:
        intent.status = "failed"
        intent.error_code = media.error_code or "CATALOGUE_MEDIA_PROCESSING_FAILED"
        intent.completed_at = utcnow()
        outcome = ("failed", intent.error_code)
    elif media.processing_status == CatalogueMediaStatus.WITHDRAWN:
        intent.status = "stale"
        intent.error_code = "CATALOGUE_MEDIA_WITHDRAWN"
        intent.completed_at = utcnow()
        outcome = ("failed", "CATALOGUE_MEDIA_WITHDRAWN")
    elif media.processing_status == CatalogueMediaStatus.PENDING_REVIEW:
        if media.content_sha256 is None or media.review_fingerprint is None:
            intent.status = "failed"
            intent.error_code = "CATALOGUE_MEDIA_PROCESSED_METADATA_MISSING"
            intent.completed_at = utcnow()
            outcome = ("failed", "CATALOGUE_MEDIA_PROCESSED_METADATA_MISSING")
        else:
            intent.content_sha256 = media.content_sha256
            intent.media_review_fingerprint = media.review_fingerprint
            intent.status = "advancing"
            intent.current_step = "technical_approval"
            intent.error_code = None
            outcome = ("succeeded", "CATALOGUE_QUICK_PUBLISH_PROCESSING_COMPLETE")

    if outcome is not None and not await session.scalar(
        select(CatalogueMediaQuickPublishStep.id)
        .where(
            CatalogueMediaQuickPublishStep.intent_id == intent.id,
            CatalogueMediaQuickPublishStep.step_name == "processing",
        )
        .limit(1)
    ):
        session.add(
            CatalogueMediaQuickPublishStep(
                id=uuid4(),
                intent_id=intent.id,
                step_name="processing",
                attempt_number=1,
                status=outcome[0],
                outcome_code=outcome[1],
                domain_resource_type="catalogue_media",
                domain_resource_id=media.id,
                evidence_json={
                    "content_sha256": (
                        media.content_sha256.hex() if media.content_sha256 else None
                    ),
                    "processing_status": media.processing_status,
                    "review_fingerprint": (
                        media.review_fingerprint.hex() if media.review_fingerprint else None
                    ),
                },
            )
        )

    if intent.status != "advancing":
        return
    idempotency_key = f"catalogue-media-quick-publish:{intent.id}"
    if await session.scalar(
        select(BackgroundJob.id).where(
            BackgroundJob.kind == "catalogue_media_quick_publish",
            BackgroundJob.idempotency_key == idempotency_key,
        )
    ):
        return
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind="catalogue_media_quick_publish",
            payload_encrypted=encrypt_job_payload(
                {"intent_id": str(intent.id), "verify_only": False},
                job_id=str(job_id),
                settings=settings,
            ),
            idempotency_key=idempotency_key,
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=utcnow(),
        )
    )


async def expire_catalogue_media_upload(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    media_id: UUID,
    submitter_user_id: UUID,
    expected_expiry: datetime,
) -> str:
    async with sessions.begin() as session:
        row = await session.scalar(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.id == media_id,
                CatalogueMedia.submitter_user_id == submitter_user_id,
            )
            .with_for_update()
        )
        if row is None or row.upload_expires_at != expected_expiry:
            return "stale-catalogue-media-expiry"
        now = await session.scalar(select(func.clock_timestamp()))
        if now is None or row.upload_expires_at > now:
            raise CatalogueMediaError("CATALOGUE_MEDIA_EXPIRY_NOT_DUE")
        quarantine_key = row.quarantine_storage_key
        unsettled = row.processing_status in {
            CatalogueMediaStatus.AWAITING_UPLOAD,
            CatalogueMediaStatus.QUARANTINED,
            CatalogueMediaStatus.PROCESSING,
        }
        if row.processing_status in {
            CatalogueMediaStatus.QUARANTINED,
            CatalogueMediaStatus.PROCESSING,
        }:
            process_status = await session.scalar(
                select(BackgroundJob.status).where(
                    BackgroundJob.idempotency_key == f"catalogue-media-process:{media_id}"
                )
            )
            if process_status != JobStatus.DEAD:
                raise CatalogueMediaError("CATALOGUE_MEDIA_PROCESSING_RECOVERABLE")
        prior_status = row.processing_status
    await storage.delete(key=quarantine_key)
    if not unsettled:
        return "catalogue-media-upload-settled"
    _quarantine, original, derivatives = catalogue_media_keys(media_id, submitter_user_id)
    await _delete_keys(storage, [original, *derivatives.values()])
    async with sessions.begin() as session:
        row = await session.scalar(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.id == media_id,
                CatalogueMedia.submitter_user_id == submitter_user_id,
            )
            .with_for_update()
        )
        if row is not None and row.processing_status == prior_status:
            row.processing_status = CatalogueMediaStatus.FAILED
            row.error_code = (
                "CATALOGUE_MEDIA_UPLOAD_EXPIRED"
                if prior_status == CatalogueMediaStatus.AWAITING_UPLOAD
                else "CATALOGUE_MEDIA_PROCESSING_FAILED"
            )
            row.is_primary = False
    return "catalogue-media-upload-expired"


async def delete_catalogue_media_objects(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    media_id: UUID,
    submitter_user_id: UUID,
) -> str:
    """Delete only one non-published row's deterministic Catalogue objects, idempotently."""

    async with sessions() as session:
        # R7 cleanup/rollback evidence is a separate durable contract.  Even an old or manually
        # constructed generic cleanup job must not bypass it.
        from scale_model_collection.r7_models import R7CandidateRegistrationOperation

        if await session.scalar(
            select(R7CandidateRegistrationOperation.id)
            .where(R7CandidateRegistrationOperation.catalogue_media_id == media_id)
            .limit(1)
        ):
            return "r7-candidate-objects-retained"
        row = await session.scalar(
            select(CatalogueMedia).where(
                CatalogueMedia.id == media_id,
                CatalogueMedia.submitter_user_id == submitter_user_id,
            )
        )
        if row is None:
            quarantine, original, deterministic_derivative_keys = catalogue_media_keys(
                media_id, submitter_user_id
            )
            keys = [quarantine, original, *deterministic_derivative_keys.values()]
        elif row.processing_status not in {
            CatalogueMediaStatus.REJECTED,
            CatalogueMediaStatus.WITHDRAWN,
            CatalogueMediaStatus.FAILED,
        }:
            return "catalogue-media-objects-retained"
        elif row.objects_deleted_at is not None:
            return "catalogue-media-objects-already-deleted"
        else:
            stored_derivative_keys = list(
                await session.scalars(
                    select(CatalogueMediaDerivative.storage_key).where(
                        CatalogueMediaDerivative.catalogue_media_id == media_id
                    )
                )
            )
            keys = [
                row.quarantine_storage_key,
                *([row.original_storage_key] if row.original_storage_key else []),
                *stored_derivative_keys,
            ]
    await _delete_keys(storage, keys)
    async with sessions.begin() as session:
        row = await session.scalar(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.id == media_id,
                CatalogueMedia.submitter_user_id == submitter_user_id,
            )
            .with_for_update()
        )
        if row is None:
            return "catalogue-media-objects-deleted-after-row-removal"
        if row.processing_status not in {
            CatalogueMediaStatus.REJECTED,
            CatalogueMediaStatus.WITHDRAWN,
            CatalogueMediaStatus.FAILED,
        }:
            return "catalogue-media-object-cleanup-state-changed"
        await session.execute(
            delete(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == media_id
            )
        )
        row.objects_deleted_at = utcnow()
    return "catalogue-media-objects-deleted"


async def promote_primary_fallback(session: AsyncSession, catalogue_item_id: UUID) -> None:
    replacement = await session.scalar(
        select(CatalogueMedia)
        .where(
            CatalogueMedia.catalogue_item_id == catalogue_item_id,
            CatalogueMedia.processing_status == CatalogueMediaStatus.APPROVED,
            CatalogueMedia.is_primary.is_(False),
        )
        .order_by(CatalogueMedia.sort_order, CatalogueMedia.created_at, CatalogueMedia.id)
        .with_for_update()
        .limit(1)
    )
    if replacement is not None:
        replacement.is_primary = True


async def set_primary(session: AsyncSession, row: CatalogueMedia) -> None:
    if row.processing_status != CatalogueMediaStatus.APPROVED:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_APPROVED")
    await session.execute(
        update(CatalogueMedia)
        .where(CatalogueMedia.catalogue_item_id == row.catalogue_item_id)
        .values(is_primary=False)
    )
    row.is_primary = True


def apply_declaration(row: CatalogueMedia, declaration: RightsDeclaration, now: datetime) -> None:
    row.rights_basis = declaration.rights_basis
    row.rights_declaration_version = RIGHTS_DECLARATION_VERSION
    row.rights_declared_at = now
    row.rights_confirmed = declaration.confirmed
    row.source_url = declaration.source_url
    row.licence_name = declaration.licence_name
    row.licence_url = declaration.licence_url
    row.permission_reference = declaration.permission_reference
    row.evidence_note = declaration.evidence_note
    row.attribution_required = declaration.attribution_required
    row.public_attribution = declaration.public_attribution
    row.caption = declaration.caption


def declarations_match(row: CatalogueMedia, declaration: RightsDeclaration) -> bool:
    return stored_declaration_payload(row) == declaration_payload(declaration)


def review_row(row: CatalogueMedia, *, reviewer_user_id: UUID, reason: str | None = None) -> None:
    row.reviewer_user_id = reviewer_user_id
    row.review_reason = clean_optional(reason)
    row.reviewed_at = utcnow()
