"""Rights-documented, moderated shared Catalogue media API."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, cast
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_review_auth import (
    ReviewerAuth,
)
from scale_model_collection.api.owner_admin_auth import SiteAdminUnsafeAuth
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_english_notes import catalogue_image_credit
from scale_model_collection.catalogue_illustration_factory import sync_illustration_moderation
from scale_model_collection.catalogue_media import (
    ACTIVE_SUBMISSION_STATUSES,
    RIGHTS_DECLARATION_VERSION,
    CatalogueMediaError,
    RightsDeclaration,
    apply_declaration,
    approved_primary_rows,
    catalogue_media_keys,
    declarations_match,
    enqueue_catalogue_media_processing,
    promote_primary_fallback,
    review_fingerprint,
    review_row,
    rights_declaration_fingerprint,
    set_primary,
    validate_rights,
)
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    current_selections,
    select_item_media,
)
from scale_model_collection.catalogue_media_technical_review import (
    TechnicalReview,
    recheck_technical_review,
    technical_review,
)
from scale_model_collection.catalogue_merges import CatalogueMergeError, resolve_catalogue_item
from scale_model_collection.catalogue_prototype_display import prototype_display_labels
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationReference,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaStatus,
    JobStatus,
    User,
)
from scale_model_collection.r7_review import (
    R7ReviewContext,
    R7ReviewError,
    assert_r7_owner_action_current,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

collector_router = APIRouter(prefix="/api/v1/catalogue/media", tags=["catalogue-media"])
reviewer_router = APIRouter(
    prefix="/api/v1/catalogue/review/media", tags=["catalogue-media-review"]
)

DerivativeKind = Literal["thumbnail", "gallery", "detail"]
MediaType = Literal[
    "general", "front", "rear", "side", "bottom", "interior", "packaging", "marking", "other"
]
RightsBasis = Literal[
    "own_work", "licensed", "rights_holder_permission", "public_domain", "generated"
]
ContentKind = Literal["photograph", "prototype_illustration"]
ReviewGranularity = Literal["exact_modification", "base_vehicle", "vehicle_family"]
ALLOWED_UPLOAD_MEDIA_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CatalogueMediaUploadIntentRequest(StrictRequest):
    filename: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=100)
    view_type: MediaType | None = None
    content_kind: ContentKind = "photograph"
    prototype_granularity: ReviewGranularity | None = None
    client_request_id: UUID | None = None

    @field_validator("filename")
    @classmethod
    def clean_filename(cls, value: str) -> str:
        cleaned = value.replace("\\", "/").split("/")[-1].strip()
        cleaned = "".join(character for character in cleaned if character.isprintable())
        if not cleaned:
            raise ValueError("filename must not be blank")
        return cleaned

    @field_validator("media_type")
    @classmethod
    def normalize_media_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ALLOWED_UPLOAD_MEDIA_TYPES:
            raise ValueError("unsupported media type")
        return cleaned

    @field_validator("prototype_granularity")
    @classmethod
    def validate_granularity(
        cls, value: ReviewGranularity | None, info: Any
    ) -> ReviewGranularity | None:
        content_kind = info.data.get("content_kind", "photograph")
        if content_kind == "prototype_illustration" and value is None:
            raise ValueError("illustration granularity is required")
        if content_kind == "photograph" and value is not None:
            raise ValueError("photographs cannot declare prototype granularity")
        return value


class CatalogueMediaFinalizeRequest(StrictRequest):
    rights_basis: RightsBasis
    rights_confirmed: bool
    source_url: AnyHttpUrl | None = None
    licence_name: str | None = Field(default=None, max_length=200)
    licence_url: AnyHttpUrl | None = None
    permission_reference: str | None = Field(default=None, max_length=4000)
    evidence_note: str | None = Field(default=None, max_length=4000)
    attribution_required: bool = False
    public_attribution: str | None = Field(default=None, max_length=1000)
    caption: str | None = Field(default=None, max_length=500)

    def declaration(self) -> RightsDeclaration:
        return validate_rights(
            RightsDeclaration(
                rights_basis=self.rights_basis,
                confirmed=self.rights_confirmed,
                source_url=str(self.source_url) if self.source_url else None,
                licence_name=self.licence_name,
                licence_url=str(self.licence_url) if self.licence_url else None,
                permission_reference=self.permission_reference,
                evidence_note=self.evidence_note,
                attribution_required=self.attribution_required,
                public_attribution=self.public_attribution,
                caption=self.caption,
            )
        )


class ReviewFingerprintRequest(StrictRequest):
    review_fingerprint: str = Field(min_length=64, max_length=64)


class ReviewReasonRequest(ReviewFingerprintRequest):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def nonblank_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class IllustrationAlternativeRequest(ReviewReasonRequest):
    action: Literal["regenerate", "identity_review", "reference_review", "leave_missing"]


class ModerationReasonRequest(StrictRequest):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def nonblank_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class UploadGrantResponse(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class CatalogueMediaDerivativeResponse(BaseModel):
    kind: str
    media_type: str
    byte_size: int
    width: int
    height: int
    url: str
    url_expires_at: datetime


class CatalogueMediaTargetResponse(BaseModel):
    id: UUID
    manufacturer: str
    name: str
    merged_from_id: UUID | None = None


class CatalogueMediaSubmissionResponse(BaseModel):
    id: UUID
    target: CatalogueMediaTargetResponse
    original_target_catalogue_item_id: UUID
    status: str
    error_code: str | None
    view_type: str | None
    content_kind: str
    prototype_granularity: str | None
    caption: str | None
    detected_media_type: str | None
    byte_size: int | None
    width: int | None
    height: int | None
    checksum_sha256: str | None
    rights_basis: str | None
    rights_declaration_version: str | None
    rights_declared_at: datetime | None
    source_url: str | None
    licence_name: str | None
    licence_url: str | None
    permission_reference: str | None
    evidence_note: str | None
    attribution_required: bool
    public_attribution: str | None
    review_fingerprint: str | None
    technical_recheck_required: bool = False
    technical_recheck_fingerprint: str | None = None
    review_reason: str | None
    reviewed_at: datetime | None
    duplicate_of_id: UUID | None
    is_primary: bool
    is_selected: bool | None = None
    upload_expires_at: datetime
    created_at: datetime
    derivatives: list[CatalogueMediaDerivativeResponse]
    submitter_email: str | None = None
    illustration_evidence: dict[str, Any] | None = None


class CatalogueMediaUploadIntentResponse(BaseModel):
    submission: CatalogueMediaSubmissionResponse
    upload: UploadGrantResponse


class CatalogueMediaSubmissionPage(BaseModel):
    items: list[CatalogueMediaSubmissionResponse]
    page: int
    page_size: int
    total: int


class CatalogueMediaPublicResponse(BaseModel):
    id: UUID
    view_type: str | None
    content_kind: str
    prototype_granularity: str | None
    caption: str | None
    attribution_required: bool
    public_attribution: str | None
    is_primary: bool
    derivative: CatalogueMediaDerivativeResponse


class CatalogueMediaGalleryResponse(BaseModel):
    canonical_catalogue_item_id: UUID
    merged_from_id: UUID | None
    items: list[CatalogueMediaPublicResponse]


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _media_error(error: CatalogueMediaError) -> Exception:
    statuses = {
        "CATALOGUE_MEDIA_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "CATALOGUE_MEDIA_ITEM_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "CATALOGUE_MEDIA_RIGHTS_CONFIRMATION_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_LICENCE_EVIDENCE_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_PERMISSION_EVIDENCE_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_PUBLIC_DOMAIN_EVIDENCE_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_GENERATION_EVIDENCE_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_RIGHTS_BASIS_INVALID": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_CONTENT_RIGHTS_MISMATCH": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_ATTRIBUTION_REQUIRED": status.HTTP_422_UNPROCESSABLE_CONTENT,
        "CATALOGUE_MEDIA_REVIEW_FORBIDDEN": status.HTTP_403_FORBIDDEN,
        "CATALOGUE_MEDIA_REVIEW_STALE": status.HTTP_409_CONFLICT,
        "CATALOGUE_MEDIA_EXACT_DUPLICATE": status.HTTP_409_CONFLICT,
        "CATALOGUE_MEDIA_NOT_APPROVED": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_RETRY_LIMIT": status.HTTP_409_CONFLICT,
        "CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE": status.HTTP_409_CONFLICT,
        "CATALOGUE_QUICK_PUBLISH_RIGHTS_CHANGED": status.HTTP_409_CONFLICT,
    }
    return auth_error(error.code, statuses.get(error.code, status.HTTP_409_CONFLICT))


def _storage_error() -> Exception:
    return auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE)


async def _canonical_item(
    session: AsyncSession, item_id: UUID, *, lock: bool = False
) -> tuple[CatalogueItem, UUID | None]:
    try:
        resolved = await resolve_catalogue_item(session, item_id, lock=lock)
    except CatalogueMergeError as exc:
        raise CatalogueMediaError("CATALOGUE_MEDIA_ITEM_NOT_FOUND") from exc
    if resolved is None or resolved[0].editorial_state == "deleted":
        raise CatalogueMediaError("CATALOGUE_MEDIA_ITEM_NOT_FOUND")
    item, path = resolved
    return item, item_id if len(path) > 1 else None


def _enqueue_job(
    session: AsyncSession,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, str],
    run_after: datetime,
    settings: Settings,
) -> None:
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind=kind,
            payload_encrypted=encrypt_job_payload(payload, job_id=str(job_id), settings=settings),
            idempotency_key=idempotency_key,
            status=JobStatus.QUEUED,
            attempts=0,
            max_attempts=settings.worker_max_attempts,
            run_after=run_after,
        )
    )


async def _target(
    session: AsyncSession, item_id: UUID, *, locale: str = "en"
) -> CatalogueMediaTargetResponse:
    row = (
        await session.execute(
            select(CatalogueItem, CatalogueManufacturer)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .where(CatalogueItem.id == item_id)
        )
    ).one_or_none()
    if row is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_ITEM_NOT_FOUND")
    item, manufacturer = row
    manufacturer_name = (
        manufacturer.display_name_ru if locale == "ru" else manufacturer.display_name_en
    )
    return CatalogueMediaTargetResponse(
        id=item.id,
        manufacturer=manufacturer_name or manufacturer.name,
        name=catalogue_item_display_name(item, locale),
    )


async def _submission_response(
    row: CatalogueMedia,
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    include_submitter: bool = False,
    merged_from_id: UUID | None = None,
    locale: str = "en",
    is_selected: bool | None = None,
    include_recheck: bool = False,
) -> CatalogueMediaSubmissionResponse:
    derivatives = list(
        await session.scalars(
            select(CatalogueMediaDerivative)
            .where(CatalogueMediaDerivative.catalogue_media_id == row.id)
            .order_by(CatalogueMediaDerivative.kind)
        )
    )
    try:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=derivative.storage_key,
                    expires_seconds=settings.s3_read_grant_seconds,
                )
                for derivative in derivatives
            )
        )
    except StorageError as exc:
        raise _storage_error() from exc
    target = await _target(session, row.catalogue_item_id, locale=locale)
    target.merged_from_id = merged_from_id
    submitter_email = None
    if include_submitter:
        submitter_email = await session.scalar(
            select(User.email).where(User.id == row.submitter_user_id)
        )
    illustration_evidence = None
    if include_submitter and row.content_kind == "prototype_illustration":
        attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.catalogue_media_id == row.id
            )
        )
        if attempt is not None:
            job = await session.get(CatalogueIllustrationJob, attempt.illustration_job_id)
            if job is not None:
                packet = job.generation_packet_json or {}
                raw_aliases = packet.get("aliases", [])
                aliases = (
                    [str(value) for value in raw_aliases] if isinstance(raw_aliases, list) else []
                )
                display_names = prototype_display_labels(job.canonical_name, aliases)
                r4 = attempt.candidate_qa_json.get("r4", {})
                if not isinstance(r4, dict):
                    r4 = {}
                references = list(
                    await session.scalars(
                        select(CatalogueIllustrationReference)
                        .where(CatalogueIllustrationReference.illustration_job_id == job.id)
                        .order_by(
                            CatalogueIllustrationReference.selected.desc(),
                            CatalogueIllustrationReference.ordinal,
                        )
                    )
                )
                attempts = list(
                    await session.scalars(
                        select(CatalogueIllustrationAttempt)
                        .where(CatalogueIllustrationAttempt.illustration_job_id == job.id)
                        .order_by(CatalogueIllustrationAttempt.attempt_number)
                    )
                )
                catalogue_items = (
                    await session.execute(
                        select(CatalogueItem, CatalogueManufacturer)
                        .join(
                            CatalogueIllustrationItemPlan,
                            CatalogueIllustrationItemPlan.catalogue_item_id == CatalogueItem.id,
                        )
                        .join(
                            CatalogueManufacturer,
                            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                        )
                        .where(CatalogueIllustrationItemPlan.illustration_job_id == job.id)
                        .order_by(
                            CatalogueManufacturer.normalized_name,
                            CatalogueItem.normalized_name,
                            CatalogueItem.id,
                        )
                    )
                ).all()
                job_warnings = job.discovery_diagnostics_json.get("warnings", [])
                qa_warnings = attempt.candidate_qa_json.get("detected_problems", [])
                illustration_evidence = {
                    "prototype_key": job.prototype_key,
                    "canonical_name": job.canonical_name,
                    "display_name": display_names["ru" if locale == "ru" else "en"],
                    "display_names": display_names,
                    "identity_confidence": job.identity_confidence,
                    "granularity": job.target_granularity,
                    "workflow_status": job.status,
                    "catalogue_item_count": len(catalogue_items),
                    "catalogue_items": [
                        {
                            "id": str(item.id),
                            "manufacturer": manufacturer.name,
                            "name": catalogue_item_display_name(item, locale),
                        }
                        for item, manufacturer in catalogue_items
                    ],
                    "selected_attempt_number": attempt.attempt_number,
                    "retry_count": max(0, attempt.attempt_number - 1),
                    "template_version": attempt.template_version,
                    "final_qa_result": attempt.qa_recommendation,
                    "final_qa_score": attempt.candidate_qa_json.get("total_score"),
                    "qa_warnings": [str(value) for value in qa_warnings]
                    if isinstance(qa_warnings, list)
                    else [],
                    "correction_reason": r4.get("correction_reason"),
                    "correction_kind": r4.get("correction_kind"),
                    "orientation": r4.get("orientation"),
                    "selected_references": [
                        {
                            "source_system": reference.source_system,
                            "source_page_url": reference.source_page_url,
                            "creator": reference.creator,
                            "licence_identifier": reference.licence_identifier,
                            "licence_name": reference.licence_name,
                            "licence_url": reference.licence_url,
                            "attribution_text": reference.attribution_text,
                            "visual_qa": reference.visual_qa_json,
                        }
                        for reference in references
                        if reference.selected
                    ],
                    "attempts": [
                        {
                            "attempt_number": value.attempt_number,
                            "provider": value.provider,
                            "model": value.model,
                            "template_version": value.template_version,
                            "correction_instructions": value.correction_instructions_json,
                            "qa": value.candidate_qa_json,
                            "qa_recommendation": value.qa_recommendation,
                        }
                        for value in attempts
                    ],
                    "warnings": [str(value) for value in job_warnings]
                    if isinstance(job_warnings, list)
                    else [],
                }
    recheck: TechnicalReview | None = None
    if include_recheck:
        recheck = await technical_review(session, row)
    return CatalogueMediaSubmissionResponse(
        id=row.id,
        target=target,
        original_target_catalogue_item_id=row.original_target_catalogue_item_id,
        status=row.processing_status,
        error_code=row.error_code,
        view_type=row.media_type,
        content_kind=row.content_kind,
        prototype_granularity=row.prototype_granularity,
        caption=row.caption,
        detected_media_type=row.detected_media_type,
        byte_size=row.byte_size,
        width=row.width,
        height=row.height,
        checksum_sha256=row.content_sha256.hex() if row.content_sha256 else None,
        rights_basis=row.rights_basis,
        rights_declaration_version=row.rights_declaration_version,
        rights_declared_at=row.rights_declared_at,
        source_url=row.source_url,
        licence_name=row.licence_name,
        licence_url=row.licence_url,
        permission_reference=row.permission_reference,
        evidence_note=row.evidence_note,
        attribution_required=row.attribution_required,
        public_attribution=row.public_attribution,
        review_fingerprint=row.review_fingerprint.hex() if row.review_fingerprint else None,
        technical_recheck_required=recheck.stale if recheck else False,
        technical_recheck_fingerprint=(
            recheck.fingerprint.hex() if recheck is not None and recheck.fingerprint else None
        ),
        review_reason=row.review_reason,
        reviewed_at=row.reviewed_at,
        duplicate_of_id=row.duplicate_of_id,
        is_primary=row.is_primary,
        is_selected=is_selected,
        upload_expires_at=row.upload_expires_at,
        created_at=row.created_at,
        derivatives=[
            CatalogueMediaDerivativeResponse(
                kind=derivative.kind,
                media_type=derivative.media_type,
                byte_size=derivative.byte_size,
                width=derivative.width,
                height=derivative.height,
                url=grant.url,
                url_expires_at=grant.expires_at,
            )
            for derivative, grant in zip(derivatives, grants, strict=True)
        ],
        submitter_email=submitter_email,
        illustration_evidence=illustration_evidence,
    )


def _actionable_illustration_condition() -> Any:
    return (
        select(CatalogueIllustrationAttempt.id)
        .join(
            CatalogueIllustrationJob,
            CatalogueIllustrationJob.id == CatalogueIllustrationAttempt.illustration_job_id,
        )
        .join(
            CatalogueIllustrationItemPlan,
            CatalogueIllustrationItemPlan.illustration_job_id == CatalogueIllustrationJob.id,
        )
        .where(
            CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id,
            CatalogueIllustrationAttempt.attempt_number
            == CatalogueIllustrationJob.selected_attempt_number,
            CatalogueIllustrationAttempt.qa_recommendation == "pass",
            CatalogueIllustrationJob.status == "needs_human_review",
            CatalogueIllustrationItemPlan.planning_status == "targeted",
        )
        .exists()
    )


def _selected_attempt_condition(*, has_warning: bool | None, retry_used: bool | None) -> Any:
    conditions = [
        CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id,
        CatalogueIllustrationAttempt.attempt_number
        == CatalogueIllustrationJob.selected_attempt_number,
    ]
    if has_warning is not None:
        warning_condition = or_(
            func.coalesce(
                func.jsonb_array_length(
                    CatalogueIllustrationAttempt.candidate_qa_json["detected_problems"]
                ),
                0,
            )
            > 0,
            func.coalesce(
                func.jsonb_array_length(
                    CatalogueIllustrationJob.discovery_diagnostics_json["warnings"]
                ),
                0,
            )
            > 0,
        )
        conditions.append(warning_condition if has_warning else ~warning_condition)
    if retry_used is not None:
        retry_condition = CatalogueIllustrationAttempt.attempt_number > 1
        conditions.append(retry_condition if retry_used else ~retry_condition)
    return (
        select(CatalogueIllustrationAttempt.id)
        .join(
            CatalogueIllustrationJob,
            CatalogueIllustrationJob.id == CatalogueIllustrationAttempt.illustration_job_id,
        )
        .where(*conditions)
        .exists()
    )


async def _assert_illustration_candidate_actionable(
    session: AsyncSession, row: CatalogueMedia
) -> None:
    if row.content_kind != "prototype_illustration":
        return
    attempt = await session.scalar(
        select(CatalogueIllustrationAttempt)
        .where(CatalogueIllustrationAttempt.catalogue_media_id == row.id)
        .with_for_update()
    )
    if attempt is None:
        owner_upload = bool(
            row.submitter_user_id
            and await session.scalar(
                select(User.is_owner_admin | User.is_site_admin).where(
                    User.id == row.submitter_user_id
                )
            )
        )
        if owner_upload:
            return
        raise CatalogueMediaError("CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE")
    job = await session.scalar(
        select(CatalogueIllustrationJob)
        .where(CatalogueIllustrationJob.id == attempt.illustration_job_id)
        .with_for_update()
    )
    plan_ids = (
        list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan.id)
                .where(
                    CatalogueIllustrationItemPlan.illustration_job_id
                    == attempt.illustration_job_id,
                    CatalogueIllustrationItemPlan.planning_status == "targeted",
                )
                .with_for_update()
            )
        )
        if job is not None
        else []
    )
    if (
        job is None
        or job.status != "needs_human_review"
        or job.selected_attempt_number != attempt.attempt_number
        or attempt.qa_recommendation != "pass"
        or not plan_ids
    ):
        raise CatalogueMediaError("CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE")


async def _owned_submission(
    session: AsyncSession, *, media_id: UUID, submitter_user_id: UUID, lock: bool = False
) -> CatalogueMedia:
    statement = select(CatalogueMedia).where(
        CatalogueMedia.id == media_id,
        CatalogueMedia.submitter_user_id == submitter_user_id,
    )
    if lock:
        statement = statement.with_for_update()
    row = await session.scalar(statement)
    if row is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FOUND")
    return row


async def _review_submission(
    session: AsyncSession, *, media_id: UUID, lock: bool = False
) -> CatalogueMedia:
    statement = select(CatalogueMedia).where(CatalogueMedia.id == media_id)
    if lock:
        statement = statement.with_for_update()
    row = await session.scalar(statement)
    if row is None:
        raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FOUND")
    return row


def _expected_fingerprint(value: str) -> bytes:
    try:
        result = bytes.fromhex(value)
    except ValueError as exc:
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE") from exc
    if len(result) != 32:
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE")
    return result


def _assert_review_current(row: CatalogueMedia, fingerprint: str) -> None:
    if (
        row.content_sha256 is None
        or row.review_fingerprint != _expected_fingerprint(fingerprint)
        or row.review_fingerprint != review_fingerprint(row)
    ):
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE")


async def _assert_owner_review_current(
    session: AsyncSession,
    *,
    storage: ObjectStorage,
    settings: Settings,
    media_id: UUID,
    owner_user_id: UUID,
    fingerprint: str,
) -> R7ReviewContext | None:
    expected = _expected_fingerprint(fingerprint)
    try:
        context = await assert_r7_owner_action_current(
            session,
            storage=storage,
            settings=settings,
            media_id=media_id,
            owner_user_id=owner_user_id,
            expected_review_fingerprint=expected,
        )
    except R7ReviewError as exc:
        if exc.code == "owner_scope_denied":
            raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_FOUND") from exc
        if exc.code == "owner_authority_denied":
            raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_FORBIDDEN") from exc
        raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE") from exc
    return context


@collector_router.post(
    "/items/{catalogue_item_id}/upload-intent",
    response_model=CatalogueMediaUploadIntentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_catalogue_media_upload_intent(
    catalogue_item_id: UUID,
    payload: CatalogueMediaUploadIntentRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaUploadIntentResponse:
    if not auth.user.can_administer_site:
        raise auth_error("CATALOGUE_MEDIA_USER_UPLOAD_DISABLED", status.HTTP_403_FORBIDDEN)
    settings = _settings(request)
    if payload.media_type in {"image/heic", "image/heif"} and not settings.media_heif_enabled:
        raise auth_error("MEDIA_HEIF_DISABLED", status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
    now = utcnow()
    upload_expires_at = now + timedelta(hours=settings.media_upload_expiry_hours)
    try:
        async with session.begin():
            item, merged_from_id = await _canonical_item(session, catalogue_item_id, lock=True)
            media_id = (
                uuid5(
                    NAMESPACE_URL,
                    "oma-verstas:catalogue-media-upload:"
                    f"{auth.user.id}:{item.id}:{payload.client_request_id}",
                )
                if payload.client_request_id is not None
                else uuid4()
            )
            quarantine_key, _original_key, _derivatives = catalogue_media_keys(
                media_id, auth.user.id
            )
            existing = await session.get(CatalogueMedia, media_id, with_for_update=True)
            if existing is not None:
                same_request = (
                    existing.submitter_user_id == auth.user.id
                    and existing.catalogue_item_id == item.id
                    and existing.original_filename == payload.filename
                    and existing.declared_media_type == payload.media_type
                    and existing.media_type == payload.view_type
                    and existing.content_kind == payload.content_kind
                    and existing.prototype_granularity == payload.prototype_granularity
                )
                if not same_request:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_UPLOAD_IDEMPOTENCY_CONFLICT")
                if existing.processing_status != CatalogueMediaStatus.AWAITING_UPLOAD:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_UPLOAD_ALREADY_FINALIZED")
                row = existing
                try:
                    grant = await storage.create_upload_grant(
                        key=row.quarantine_storage_key,
                        max_bytes=settings.media_max_input_bytes,
                        expires_seconds=settings.s3_upload_grant_seconds,
                    )
                except StorageError as exc:
                    raise _storage_error() from exc
                response = await _submission_response(
                    row,
                    session,
                    storage,
                    settings,
                    merged_from_id=merged_from_id,
                )
                return CatalogueMediaUploadIntentResponse(
                    submission=response,
                    upload=UploadGrantResponse(
                        url=grant.url,
                        fields=grant.fields,
                        expires_at=grant.expires_at,
                        maximum_bytes=settings.media_max_input_bytes,
                    ),
                )
            active_count = int(
                (
                    await session.scalar(
                        select(func.count())
                        .select_from(CatalogueMedia)
                        .where(
                            CatalogueMedia.catalogue_item_id == item.id,
                            CatalogueMedia.submitter_user_id == auth.user.id,
                            CatalogueMedia.processing_status.in_(ACTIVE_SUBMISSION_STATUSES),
                        )
                    )
                )
                or 0
            )
            if active_count >= settings.media_max_photos_per_item:
                raise CatalogueMediaError("CATALOGUE_MEDIA_ACTIVE_CANDIDATE_LIMIT_REACHED")
            max_sort = await session.scalar(
                select(func.max(CatalogueMedia.sort_order)).where(
                    CatalogueMedia.catalogue_item_id == item.id
                )
            )
            row = CatalogueMedia(
                id=media_id,
                catalogue_item_id=item.id,
                original_target_catalogue_item_id=catalogue_item_id,
                submitter_user_id=auth.user.id,
                quarantine_storage_key=quarantine_key,
                original_filename=payload.filename,
                declared_media_type=payload.media_type,
                processing_status=CatalogueMediaStatus.AWAITING_UPLOAD,
                media_type=payload.view_type,
                content_kind=payload.content_kind,
                prototype_granularity=payload.prototype_granularity,
                sort_order=int(max_sort or -1) + 1,
                is_primary=False,
                upload_expires_at=upload_expires_at,
            )
            session.add(row)
            _enqueue_job(
                session,
                kind="expire_catalogue_media_upload",
                idempotency_key=f"catalogue-media-expire:{row.id}",
                payload={
                    "catalogue_media_id": str(row.id),
                    "submitter_user_id": str(auth.user.id),
                    "upload_expires_at": upload_expires_at.isoformat(),
                },
                run_after=upload_expires_at,
                settings=settings,
            )
            await session.flush()
            try:
                grant = await storage.create_upload_grant(
                    key=quarantine_key,
                    max_bytes=settings.media_max_input_bytes,
                    expires_seconds=settings.s3_upload_grant_seconds,
                )
            except StorageError as exc:
                raise _storage_error() from exc
            audit(
                session,
                action="catalogue_media.upload_intent_created",
                target_user_id=auth.user.id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={
                    "catalogue_item_id": str(item.id),
                    "canonicalized": merged_from_id is not None,
                },
            )
        response = await _submission_response(
            row,
            session,
            storage,
            settings,
            merged_from_id=merged_from_id,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc
    return CatalogueMediaUploadIntentResponse(
        submission=response,
        upload=UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.media_max_input_bytes,
        ),
    )


@collector_router.post("/{media_id}/finalize", response_model=CatalogueMediaSubmissionResponse)
async def finalize_catalogue_media(
    media_id: UUID,
    payload: CatalogueMediaFinalizeRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    if not auth.user.can_administer_site:
        raise auth_error("CATALOGUE_MEDIA_USER_UPLOAD_DISABLED", status.HTTP_403_FORBIDDEN)
    settings = _settings(request)
    try:
        declaration = payload.declaration()
        rejection: tuple[str, int] | None = None
        async with session.begin():
            row = await _owned_submission(
                session, media_id=media_id, submitter_user_id=auth.user.id, lock=True
            )
            quick_intent = await session.scalar(
                select(CatalogueMediaQuickPublishIntent)
                .where(CatalogueMediaQuickPublishIntent.catalogue_media_id == row.id)
                .with_for_update()
            )
            if (
                quick_intent is not None
                and quick_intent.rights_declaration_fingerprint
                != rights_declaration_fingerprint(declaration)
            ):
                raise CatalogueMediaError("CATALOGUE_QUICK_PUBLISH_RIGHTS_CHANGED")
            if (row.content_kind == "prototype_illustration") != (
                declaration.rights_basis == "generated"
            ):
                raise CatalogueMediaError("CATALOGUE_MEDIA_CONTENT_RIGHTS_MISMATCH")
            database_time = cast(datetime, await session.scalar(select(func.clock_timestamp())))
            if row.processing_status != CatalogueMediaStatus.AWAITING_UPLOAD:
                if row.rights_basis is not None and not declarations_match(row, declaration):
                    raise CatalogueMediaError("CATALOGUE_MEDIA_DECLARATION_IMMUTABLE")
            elif row.upload_expires_at <= database_time:
                row.processing_status = CatalogueMediaStatus.FAILED
                row.error_code = "CATALOGUE_MEDIA_UPLOAD_EXPIRED"
                if quick_intent is not None:
                    quick_intent.status = "failed"
                    quick_intent.error_code = "CATALOGUE_MEDIA_UPLOAD_EXPIRED"
                    quick_intent.completed_at = database_time
                rejection = ("CATALOGUE_MEDIA_UPLOAD_EXPIRED", status.HTTP_410_GONE)
            else:
                try:
                    metadata = await storage.head(key=row.quarantine_storage_key)
                except StorageNotFound as exc:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_UPLOAD_NOT_FOUND") from exc
                except StorageError as exc:
                    raise _storage_error() from exc
                if metadata.byte_size > settings.media_max_input_bytes:
                    row.processing_status = CatalogueMediaStatus.FAILED
                    row.error_code = "MEDIA_FILE_TOO_LARGE"
                    if quick_intent is not None:
                        quick_intent.status = "failed"
                        quick_intent.error_code = "MEDIA_FILE_TOO_LARGE"
                        quick_intent.completed_at = database_time
                    rejection = ("MEDIA_FILE_TOO_LARGE", status.HTTP_413_CONTENT_TOO_LARGE)
                else:
                    apply_declaration(row, declaration, database_time)
                    row.byte_size = metadata.byte_size
                    row.processing_status = CatalogueMediaStatus.QUARANTINED
                    row.error_code = None
                    if quick_intent is not None:
                        quick_intent.status = "processing"
                        quick_intent.current_step = "processing"
                        quick_intent.error_code = None
                        quick_intent.finalized_at = database_time
                    enqueue_catalogue_media_processing(
                        session,
                        media_id=row.id,
                        submitter_user_id=auth.user.id,
                        storage_namespace_id=auth.user.id,
                        run_after=utcnow(),
                        settings=settings,
                    )
                    audit(
                        session,
                        action="catalogue_media.submitted",
                        target_user_id=auth.user.id,
                        resource_type="catalogue_media",
                        resource_id=row.id,
                        request_id=_request_id(request),
                        actor_user_id=auth.user.id,
                        metadata={
                            "catalogue_item_id": str(row.catalogue_item_id),
                            "rights_basis": row.rights_basis,
                            "declaration_version": RIGHTS_DECLARATION_VERSION,
                        },
                    )
        if rejection:
            raise auth_error(*rejection)
        return await _submission_response(row, session, storage, settings)
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@collector_router.get("/submissions", response_model=CatalogueMediaSubmissionPage)
async def list_my_catalogue_media_submissions(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    catalogue_item_id: UUID | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> CatalogueMediaSubmissionPage:
    predicates = [CatalogueMedia.submitter_user_id == auth.user.id]
    if catalogue_item_id is not None:
        predicates.append(CatalogueMedia.catalogue_item_id == catalogue_item_id)
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueMedia).where(*predicates)))
        or 0
    )
    rows = list(
        await session.scalars(
            select(CatalogueMedia)
            .where(*predicates)
            .order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    selections = await current_selections(session, [row.catalogue_item_id for row in rows])
    selected_ids = {item_id: selection.media.id for item_id, selection in selections.items()}
    locale = requested_locale(request, auth.user.preferred_locale)
    items = [
        await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            locale=locale,
            is_selected=selected_ids.get(row.catalogue_item_id) == row.id,
        )
        for row in rows
    ]
    return CatalogueMediaSubmissionPage(items=items, page=page, page_size=page_size, total=total)


@collector_router.get("/submissions/{media_id}", response_model=CatalogueMediaSubmissionResponse)
async def get_my_catalogue_media_submission(
    media_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        row = await _owned_submission(session, media_id=media_id, submitter_user_id=auth.user.id)
        selections = await current_selections(session, [row.catalogue_item_id])
        selection = selections.get(row.catalogue_item_id)
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            locale=requested_locale(request, auth.user.preferred_locale),
            is_selected=selection is not None and selection.media.id == row.id,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@collector_router.post(
    "/submissions/{media_id}/withdraw", response_model=CatalogueMediaSubmissionResponse
)
async def withdraw_catalogue_media_submission(
    media_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            row = await _owned_submission(
                session, media_id=media_id, submitter_user_id=auth.user.id, lock=True
            )
            if row.processing_status == CatalogueMediaStatus.WITHDRAWN:
                pass
            elif row.processing_status not in ACTIVE_SUBMISSION_STATUSES:
                raise CatalogueMediaError("CATALOGUE_MEDIA_WITHDRAW_NOT_ALLOWED")
            else:
                row.processing_status = CatalogueMediaStatus.WITHDRAWN
                row.withdrawn_at = utcnow()
                row.is_primary = False
                _enqueue_job(
                    session,
                    kind="delete_catalogue_media_objects",
                    idempotency_key=f"catalogue-media-delete:{row.id}",
                    payload={
                        "catalogue_media_id": str(row.id),
                        "submitter_user_id": str(row.submitter_user_id),
                    },
                    run_after=utcnow(),
                    settings=_settings(request),
                )
                audit(
                    session,
                    action="catalogue_media.withdrawn",
                    target_user_id=auth.user.id,
                    resource_type="catalogue_media",
                    resource_id=row.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                    metadata={"catalogue_item_id": str(row.catalogue_item_id)},
                )
        return await _submission_response(row, session, storage, _settings(request))
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@collector_router.get(
    "/items/{catalogue_item_id}/gallery", response_model=CatalogueMediaGalleryResponse
)
async def catalogue_media_gallery(
    catalogue_item_id: UUID,
    request: Request,
    _auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaGalleryResponse:
    try:
        item, merged_from_id = await _canonical_item(session, catalogue_item_id)
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc
    locale = requested_locale(request, _auth.user.preferred_locale)
    reusable = await approved_primary_rows(session, [item.id], derivative_kind="gallery")
    rows = [reusable[item.id]] if item.id in reusable else []
    try:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=derivative.storage_key,
                    expires_seconds=_settings(request).s3_read_grant_seconds,
                )
                for _media, derivative in rows
            )
        )
    except StorageError as exc:
        raise _storage_error() from exc
    return CatalogueMediaGalleryResponse(
        canonical_catalogue_item_id=item.id,
        merged_from_id=merged_from_id,
        items=[
            CatalogueMediaPublicResponse(
                id=media.id,
                view_type=media.media_type,
                content_kind=media.content_kind,
                prototype_granularity=media.prototype_granularity,
                caption=media.caption,
                attribution_required=media.attribution_required,
                public_attribution=catalogue_image_credit(
                    media.public_attribution, media.content_kind, locale
                ),
                is_primary=media.is_primary,
                derivative=CatalogueMediaDerivativeResponse(
                    kind=derivative.kind,
                    media_type=derivative.media_type,
                    byte_size=derivative.byte_size,
                    width=derivative.width,
                    height=derivative.height,
                    url=grant.url,
                    url_expires_at=grant.expires_at,
                ),
            )
            for (media, derivative), grant in zip(rows, grants, strict=True)
        ],
    )


@reviewer_router.get("/queue", response_model=CatalogueMediaSubmissionPage)
async def list_catalogue_media_review_queue(
    request: Request,
    _auth: ReviewerAuth,
    session: DBSession,
    storage: Storage,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    view: Annotated[Literal["review", "approved", "hidden"], Query()] = "review",
    granularity: Annotated[ReviewGranularity | None, Query()] = None,
    has_qa_warning: Annotated[bool | None, Query()] = None,
    retry_used: Annotated[bool | None, Query()] = None,
) -> CatalogueMediaSubmissionPage:
    statuses = {
        "review": [CatalogueMediaStatus.PENDING_REVIEW, CatalogueMediaStatus.DUPLICATE],
        "approved": [CatalogueMediaStatus.APPROVED],
        "hidden": [CatalogueMediaStatus.HIDDEN],
    }[view]
    predicate: ColumnElement[bool] = CatalogueMedia.processing_status.in_(statuses)
    if view == "review":
        predicate = and_(
            predicate,
            or_(
                CatalogueMedia.content_kind != "prototype_illustration",
                _actionable_illustration_condition(),
            ),
        )
        if granularity is not None:
            predicate = and_(
                predicate,
                CatalogueMedia.content_kind == "prototype_illustration",
                CatalogueMedia.prototype_granularity == granularity,
            )
        if has_qa_warning is not None or retry_used is not None:
            predicate = and_(
                predicate,
                CatalogueMedia.content_kind == "prototype_illustration",
                _selected_attempt_condition(
                    has_warning=has_qa_warning,
                    retry_used=retry_used,
                ),
            )
    plan_count = (
        select(func.count())
        .select_from(CatalogueIllustrationItemPlan)
        .join(
            CatalogueIllustrationAttempt,
            CatalogueIllustrationAttempt.illustration_job_id
            == CatalogueIllustrationItemPlan.illustration_job_id,
        )
        .where(CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    canonical_name = (
        select(CatalogueIllustrationJob.canonical_name)
        .join(
            CatalogueIllustrationAttempt,
            CatalogueIllustrationAttempt.illustration_job_id == CatalogueIllustrationJob.id,
        )
        .where(CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    granularity_rank = case(
        (CatalogueMedia.prototype_granularity == "exact_modification", 0),
        (CatalogueMedia.prototype_granularity == "base_vehicle", 1),
        (CatalogueMedia.prototype_granularity == "vehicle_family", 2),
        else_=3,
    )
    correction_kind = (
        select(CatalogueIllustrationAttempt.candidate_qa_json["r4"]["correction_kind"].astext)
        .where(CatalogueIllustrationAttempt.catalogue_media_id == CatalogueMedia.id)
        .correlate(CatalogueMedia)
        .scalar_subquery()
    )
    correction_rank = case(
        (correction_kind == "binding_mismatch", 0),
        (correction_kind == "identity_correction", 1),
        (correction_kind == "front_fascia", 2),
        (correction_kind == "orientation", 3),
        else_=4,
    )
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueMedia).where(predicate)))
        or 0
    )
    rows = list(
        await session.scalars(
            select(CatalogueMedia)
            .where(predicate)
            .order_by(
                correction_rank,
                granularity_rank,
                plan_count.desc(),
                func.coalesce(canonical_name, ""),
                CatalogueMedia.created_at,
                CatalogueMedia.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    items = [
        await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=_auth.user.preferred_locale,
        )
        for row in rows
    ]
    return CatalogueMediaSubmissionPage(items=items, page=page, page_size=page_size, total=total)


@reviewer_router.get("/{media_id}", response_model=CatalogueMediaSubmissionResponse)
async def get_catalogue_media_for_review(
    media_id: UUID,
    request: Request,
    _auth: ReviewerAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        row = await _review_submission(session, media_id=media_id)
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=_auth.user.preferred_locale,
            include_recheck=True,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post(
    "/{media_id}/technical-recheck", response_model=CatalogueMediaSubmissionResponse
)
async def recheck_catalogue_media(
    media_id: UUID,
    payload: ReviewFingerprintRequest,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    settings = _settings(request)
    try:
        async with session.begin():
            row = await recheck_technical_review(
                session,
                storage=storage,
                settings=settings,
                media_id=media_id,
                expected_fingerprint=_expected_fingerprint(payload.review_fingerprint),
                owner_id=auth.user.id,
                request_id=_request_id(request),
            )
        return await _submission_response(
            row,
            session,
            storage,
            settings,
            include_submitter=True,
            locale=requested_locale(request, auth.user.preferred_locale),
            include_recheck=True,
        )
    except StorageError as exc:
        raise _storage_error() from exc
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == "55P03":
            raise _media_error(CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE")) from exc
        raise
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/approve", response_model=CatalogueMediaSubmissionResponse)
async def approve_catalogue_media(
    media_id: UUID,
    payload: ReviewReasonRequest,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            r7_candidate = await _assert_owner_review_current(
                session,
                storage=storage,
                settings=_settings(request),
                media_id=media_id,
                owner_user_id=auth.user.id,
                fingerprint=payload.review_fingerprint,
            )
            row = await _review_submission(session, media_id=media_id, lock=True)
            if row.submitter_user_id == auth.user.id and not auth.user.is_owner_admin:
                raise CatalogueMediaError("CATALOGUE_MEDIA_SELF_REVIEW_FORBIDDEN")
            if not r7_candidate:
                _assert_review_current(row, payload.review_fingerprint)
            if row.processing_status == CatalogueMediaStatus.APPROVED:
                pass
            elif row.processing_status == CatalogueMediaStatus.DUPLICATE:
                raise CatalogueMediaError("CATALOGUE_MEDIA_EXACT_DUPLICATE")
            elif row.processing_status != CatalogueMediaStatus.PENDING_REVIEW:
                raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_NOT_PENDING")
            else:
                if not r7_candidate:
                    await _assert_illustration_candidate_actionable(session, row)
                derivative_kinds = set(
                    await session.scalars(
                        select(CatalogueMediaDerivative.kind).where(
                            CatalogueMediaDerivative.catalogue_media_id == row.id
                        )
                    )
                )
                if derivative_kinds != {"thumbnail", "gallery", "detail"}:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_READY")
                # Merged items must be reviewed against their new attachment, not an old token.
                item, _merged_from = await _canonical_item(
                    session, row.catalogue_item_id, lock=True
                )
                if row.catalogue_item_id != item.id:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_STALE")
                row.processing_status = CatalogueMediaStatus.APPROVED
                row.is_primary = False
                review_row(row, reviewer_user_id=auth.user.id, reason=payload.reason)
                await sync_illustration_moderation(
                    session,
                    row,
                    reviewer_user_id=auth.user.id,
                    decision="approved",
                    reason=payload.reason,
                )
                audit(
                    session,
                    action="catalogue_media.approved",
                    target_user_id=row.submitter_user_id,
                    resource_type="catalogue_media",
                    resource_id=row.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                    metadata={
                        "catalogue_item_id": str(row.catalogue_item_id),
                        **(
                            {
                                "r7_candidate_registration_id": str(r7_candidate.registration.id),
                                "r7_decision_reason": payload.reason,
                            }
                            if r7_candidate is not None
                            else {}
                        ),
                    },
                )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/reject", response_model=CatalogueMediaSubmissionResponse)
async def reject_catalogue_media(
    media_id: UUID,
    payload: ReviewReasonRequest,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            r7_candidate = await _assert_owner_review_current(
                session,
                storage=storage,
                settings=_settings(request),
                media_id=media_id,
                owner_user_id=auth.user.id,
                fingerprint=payload.review_fingerprint,
            )
            row = await _review_submission(session, media_id=media_id, lock=True)
            if row.submitter_user_id == auth.user.id and not auth.user.is_owner_admin:
                raise CatalogueMediaError("CATALOGUE_MEDIA_SELF_REVIEW_FORBIDDEN")
            if row.processing_status not in {
                CatalogueMediaStatus.PENDING_REVIEW,
                CatalogueMediaStatus.DUPLICATE,
            }:
                raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_NOT_PENDING")
            if not r7_candidate:
                _assert_review_current(row, payload.review_fingerprint)
                await _assert_illustration_candidate_actionable(session, row)
            row.processing_status = CatalogueMediaStatus.REJECTED
            row.is_primary = False
            review_row(row, reviewer_user_id=auth.user.id, reason=payload.reason)
            await sync_illustration_moderation(
                session,
                row,
                reviewer_user_id=auth.user.id,
                decision="rejected",
                reason=payload.reason,
            )
            if r7_candidate is None:
                _enqueue_job(
                    session,
                    kind="delete_catalogue_media_objects",
                    idempotency_key=f"catalogue-media-delete:{row.id}",
                    payload={
                        "catalogue_media_id": str(row.id),
                        "submitter_user_id": str(row.submitter_user_id),
                    },
                    run_after=utcnow(),
                    settings=_settings(request),
                )
            audit(
                session,
                action="catalogue_media.rejected",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={
                    "catalogue_item_id": str(row.catalogue_item_id),
                    **(
                        {
                            "r7_candidate_registration_id": str(r7_candidate.registration.id),
                            "r7_decision_reason": payload.reason,
                        }
                        if r7_candidate is not None
                        else {}
                    ),
                },
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post(
    "/{media_id}/illustration-action", response_model=CatalogueMediaSubmissionResponse
)
async def catalogue_illustration_action(
    media_id: UUID,
    payload: IllustrationAlternativeRequest,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    """Route an illustration to a bounded correction or explicit unresolved state."""

    try:
        async with session.begin():
            row = await _review_submission(session, media_id=media_id, lock=True)
            if row.submitter_user_id == auth.user.id and not auth.user.is_owner_admin:
                raise CatalogueMediaError("CATALOGUE_MEDIA_SELF_REVIEW_FORBIDDEN")
            if (
                row.processing_status != CatalogueMediaStatus.PENDING_REVIEW
                or row.content_kind != "prototype_illustration"
            ):
                raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_NOT_PENDING")
            await _assert_illustration_candidate_actionable(session, row)
            _assert_review_current(row, payload.review_fingerprint)
            if payload.action == "regenerate":
                attempt = await session.scalar(
                    select(CatalogueIllustrationAttempt).where(
                        CatalogueIllustrationAttempt.catalogue_media_id == row.id
                    )
                )
                if attempt is None:
                    raise CatalogueMediaError("CATALOGUE_MEDIA_REVIEW_NOT_PENDING")
                attempt_count = int(
                    await session.scalar(
                        select(func.count())
                        .select_from(CatalogueIllustrationAttempt)
                        .where(
                            CatalogueIllustrationAttempt.illustration_job_id
                            == attempt.illustration_job_id
                        )
                    )
                    or 0
                )
                if attempt_count >= 3:
                    raise CatalogueMediaError("CATALOGUE_ILLUSTRATION_RETRY_LIMIT")
            decision = cast(
                Literal["regenerate", "identity_review", "reference_review", "missing"],
                {
                    "regenerate": "regenerate",
                    "identity_review": "identity_review",
                    "reference_review": "reference_review",
                    "leave_missing": "missing",
                }[payload.action],
            )
            row.processing_status = CatalogueMediaStatus.REJECTED
            row.is_primary = False
            review_row(row, reviewer_user_id=auth.user.id, reason=payload.reason)
            await sync_illustration_moderation(
                session,
                row,
                reviewer_user_id=auth.user.id,
                decision=decision,
                reason=payload.reason,
            )
            _enqueue_job(
                session,
                kind="delete_catalogue_media_objects",
                idempotency_key=f"catalogue-media-delete:{row.id}",
                payload={
                    "catalogue_media_id": str(row.id),
                    "submitter_user_id": str(row.submitter_user_id),
                },
                run_after=utcnow(),
                settings=_settings(request),
            )
            audit(
                session,
                action=f"catalogue_illustration.{payload.action}",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={"reason": payload.reason},
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/hide", response_model=CatalogueMediaSubmissionResponse)
async def hide_catalogue_media(
    media_id: UUID,
    payload: ModerationReasonRequest,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            row = await _review_submission(session, media_id=media_id, lock=True)
            if row.processing_status != CatalogueMediaStatus.APPROVED:
                raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_APPROVED")
            await _canonical_item(session, row.catalogue_item_id, lock=True)
            was_primary = row.is_primary
            row.processing_status = CatalogueMediaStatus.HIDDEN
            row.is_primary = False
            row.hidden_at = utcnow()
            review_row(row, reviewer_user_id=auth.user.id, reason=payload.reason)
            if was_primary:
                await promote_primary_fallback(session, row.catalogue_item_id)
            audit(
                session,
                action="catalogue_media.hidden",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={"catalogue_item_id": str(row.catalogue_item_id)},
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/unhide", response_model=CatalogueMediaSubmissionResponse)
async def unhide_catalogue_media(
    media_id: UUID,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            row = await _review_submission(session, media_id=media_id, lock=True)
            if row.processing_status != CatalogueMediaStatus.HIDDEN:
                raise CatalogueMediaError("CATALOGUE_MEDIA_NOT_HIDDEN")
            await _canonical_item(session, row.catalogue_item_id, lock=True)
            row.processing_status = CatalogueMediaStatus.APPROVED
            row.hidden_at = None
            row.is_primary = False
            review_row(row, reviewer_user_id=auth.user.id)
            audit(
                session,
                action="catalogue_media.unhidden",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={"catalogue_item_id": str(row.catalogue_item_id)},
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/primary", response_model=CatalogueMediaSubmissionResponse)
async def make_catalogue_media_primary(
    media_id: UUID,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            row = await _review_submission(session, media_id=media_id, lock=True)
            await _canonical_item(session, row.catalogue_item_id, lock=True)
            await set_primary(session, row)
            audit(
                session,
                action="catalogue_media.primary_changed",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={"catalogue_item_id": str(row.catalogue_item_id)},
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=auth.user.preferred_locale,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc


@reviewer_router.post("/{media_id}/select", response_model=CatalogueMediaSubmissionResponse)
async def select_catalogue_media_candidate(
    media_id: UUID,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMediaSubmissionResponse:
    try:
        async with session.begin():
            row = await _review_submission(session, media_id=media_id, lock=True)
            await _canonical_item(session, row.catalogue_item_id, lock=True)
            try:
                selection = await select_item_media(
                    session,
                    item_id=row.catalogue_item_id,
                    media_id=row.id,
                    selected_by_user_id=auth.user.id,
                )
            except CatalogueIllustrationReviewError as exc:
                raise CatalogueMediaError(exc.code) from exc
            audit(
                session,
                action="catalogue_media.candidate_selected",
                target_user_id=row.submitter_user_id,
                resource_type="catalogue_media",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
                metadata={
                    "catalogue_item_id": str(row.catalogue_item_id),
                    "selection_id": str(selection.id),
                },
            )
        return await _submission_response(
            row,
            session,
            storage,
            _settings(request),
            include_submitter=True,
            locale=requested_locale(request, auth.user.preferred_locale),
            is_selected=True,
        )
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc
