"""Owner-only API for one durable manual-image Quick Publish intent."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from scale_model_collection.api.catalogue_media import (
    CatalogueMediaFinalizeRequest,
    CatalogueMediaSubmissionResponse,
    CatalogueMediaUploadIntentRequest,
    Storage,
    StrictRequest,
    UploadGrantResponse,
    _media_error,
    _request_id,
    _settings,
    _submission_response,
    create_catalogue_media_upload_intent,
)
from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth, OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    rights_declaration_fingerprint,
)
from scale_model_collection.catalogue_media_review import (
    current_selections,
    item_facts_fingerprint,
    latest_item_publications,
)
from scale_model_collection.catalogue_quick_publish import (
    QuickPublishRequestFacts,
    quick_publish_authorization_fingerprint,
    quick_publish_request_fingerprint,
    upload_identity_fingerprint,
)
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    JobStatus,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import StorageError

router = APIRouter(prefix="/api/v1/catalogue/media", tags=["catalogue-media-quick-publish"])


class QuickPublishCreateRequest(StrictRequest):
    upload: CatalogueMediaUploadIntentRequest
    declaration: CatalogueMediaFinalizeRequest
    expected_item_lock_version: int = Field(ge=1)
    authorize_record_publication: bool = False
    idempotency_key: UUID


class QuickPublishRetryRequest(StrictRequest):
    idempotency_key: UUID


class QuickPublishStepResponse(BaseModel):
    step_name: str
    attempt_number: int
    status: str
    outcome_code: str
    domain_resource_type: str | None
    domain_resource_id: UUID | None
    created_at: datetime


class QuickPublishIntentResponse(BaseModel):
    id: UUID
    catalogue_item_id: UUID
    catalogue_media_id: UUID
    status: Literal[
        "awaiting_upload",
        "processing",
        "advancing",
        "stale",
        "blocked",
        "failed",
        "verification_failed",
        "published",
    ]
    current_step: str
    error_code: str | None
    initial_editorial_state: Literal["draft", "published"]
    authorize_record_publication: bool
    publication_id: UUID | None
    public_derivative_id: UUID | None
    finalized_at: datetime | None
    verified_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_retry_verification: bool
    steps: list[QuickPublishStepResponse]


class QuickPublishUploadIntentResponse(BaseModel):
    submission: CatalogueMediaSubmissionResponse
    upload: UploadGrantResponse | None
    intent: QuickPublishIntentResponse


async def _intent_response(
    session: DBSession, intent: CatalogueMediaQuickPublishIntent
) -> QuickPublishIntentResponse:
    steps = list(
        await session.scalars(
            select(CatalogueMediaQuickPublishStep)
            .where(CatalogueMediaQuickPublishStep.intent_id == intent.id)
            .order_by(
                CatalogueMediaQuickPublishStep.created_at,
                CatalogueMediaQuickPublishStep.step_name,
                CatalogueMediaQuickPublishStep.attempt_number,
            )
        )
    )
    return QuickPublishIntentResponse(
        id=intent.id,
        catalogue_item_id=intent.catalogue_item_id,
        catalogue_media_id=intent.catalogue_media_id,
        status=intent.status,
        current_step=intent.current_step,
        error_code=intent.error_code,
        initial_editorial_state=intent.initial_editorial_state,
        authorize_record_publication=intent.authorize_record_publication,
        publication_id=intent.publication_id,
        public_derivative_id=intent.public_derivative_id,
        finalized_at=intent.finalized_at,
        verified_at=intent.verified_at,
        completed_at=intent.completed_at,
        created_at=intent.created_at,
        updated_at=intent.updated_at,
        can_retry_verification=(
            intent.status == "verification_failed" and intent.publication_id is not None
        ),
        steps=[
            QuickPublishStepResponse(
                step_name=row.step_name,
                attempt_number=row.attempt_number,
                status=row.status,
                outcome_code=row.outcome_code,
                domain_resource_type=row.domain_resource_type,
                domain_resource_id=row.domain_resource_id,
                created_at=row.created_at,
            )
            for row in steps
        ],
    )


def _quick_error(code: str, http_status: int = status.HTTP_409_CONFLICT) -> Exception:
    return auth_error(code, http_status)


async def _existing_upload_response(
    *,
    intent: CatalogueMediaQuickPublishIntent,
    request_fingerprint: bytes,
    auth: OwnerAdminAuth | OwnerAdminUnsafeAuth,
    request: Request,
    session: DBSession,
    storage: Storage,
) -> QuickPublishUploadIntentResponse:
    if intent.owner_user_id != auth.user.id or intent.request_fingerprint != request_fingerprint:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_IDEMPOTENCY_CONFLICT")
    media = await session.get(CatalogueMedia, intent.catalogue_media_id)
    if media is None:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_MEDIA_MISSING")
    upload = None
    if media.processing_status == "awaiting_upload":
        try:
            grant = await storage.create_upload_grant(
                key=media.quarantine_storage_key,
                max_bytes=_settings(request).media_max_input_bytes,
                expires_seconds=_settings(request).s3_upload_grant_seconds,
            )
        except StorageError as exc:
            raise auth_error(
                "MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
            ) from exc
        upload = UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=_settings(request).media_max_input_bytes,
        )
    return QuickPublishUploadIntentResponse(
        submission=await _submission_response(
            media,
            session,
            storage,
            _settings(request),
            locale=auth.user.preferred_locale,
        ),
        upload=upload,
        intent=await _intent_response(session, intent),
    )


@router.post(
    "/items/{catalogue_item_id}/quick-publish-intents",
    response_model=QuickPublishUploadIntentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_quick_publish_intent(
    catalogue_item_id: UUID,
    payload: QuickPublishCreateRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> QuickPublishUploadIntentResponse:
    if payload.upload.client_request_id not in {None, payload.idempotency_key}:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_IDEMPOTENCY_CONFLICT")
    try:
        declaration = payload.declaration.declaration()
    except CatalogueMediaError as exc:
        raise _media_error(exc) from exc
    rights_fingerprint = rights_declaration_fingerprint(declaration)
    request_fingerprint = quick_publish_request_fingerprint(
        QuickPublishRequestFacts(
            item_id=catalogue_item_id,
            owner_user_id=auth.user.id,
            idempotency_key=payload.idempotency_key,
            filename=payload.upload.filename,
            declared_media_type=payload.upload.media_type,
            view_type=payload.upload.view_type,
            content_kind=payload.upload.content_kind,
            prototype_granularity=payload.upload.prototype_granularity,
            expected_item_lock_version=payload.expected_item_lock_version,
            authorize_record_publication=payload.authorize_record_publication,
            rights_fingerprint=rights_fingerprint,
        )
    )
    existing = await session.scalar(
        select(CatalogueMediaQuickPublishIntent).where(
            CatalogueMediaQuickPublishIntent.idempotency_key == payload.idempotency_key
        )
    )
    if existing is not None:
        return await _existing_upload_response(
            intent=existing,
            request_fingerprint=request_fingerprint,
            auth=auth,
            request=request,
            session=session,
            storage=storage,
        )

    item = await session.get(CatalogueItem, catalogue_item_id)
    if item is None or item.merged_into_id is not None:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if item.lock_version != payload.expected_item_lock_version:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
    if item.editorial_state == "draft" and not payload.authorize_record_publication:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_RECORD_AUTHORIZATION_REQUIRED")
    if item.editorial_state not in {"draft", "published"}:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_ITEM_STATE_INVALID")
    # The read-only preflight starts SQLAlchemy's implicit transaction. Commit that
    # transaction before delegating creation of the ordinary upload submission. The
    # request session has expire_on_commit=False, so the authenticated context remains
    # safely usable by the existing upload boundary.
    await session.commit()

    upload_payload = payload.upload.model_copy(
        update={"client_request_id": payload.idempotency_key}
    )
    upload_response = await create_catalogue_media_upload_intent(
        catalogue_item_id,
        upload_payload,
        request,
        auth,
        session,
        storage,
    )
    # The ordinary response projection performs reads after its committed mutation.
    await session.commit()
    media_id = upload_response.submission.id

    async with session.begin():
        locked_item = await session.scalar(
            select(CatalogueItem).where(CatalogueItem.id == catalogue_item_id).with_for_update()
        )
        media = await session.scalar(
            select(CatalogueMedia).where(CatalogueMedia.id == media_id).with_for_update()
        )
        existing = await session.scalar(
            select(CatalogueMediaQuickPublishIntent)
            .where(CatalogueMediaQuickPublishIntent.idempotency_key == payload.idempotency_key)
            .with_for_update()
        )
        if existing is not None:
            if (
                existing.owner_user_id != auth.user.id
                or existing.request_fingerprint != request_fingerprint
            ):
                raise _quick_error("CATALOGUE_QUICK_PUBLISH_IDEMPOTENCY_CONFLICT")
            intent = existing
        else:
            if (
                locked_item is None
                or locked_item.merged_into_id is not None
                or locked_item.lock_version != payload.expected_item_lock_version
                or locked_item.editorial_state not in {"draft", "published"}
                or (
                    locked_item.editorial_state == "draft"
                    and not payload.authorize_record_publication
                )
                or media is None
                or media.catalogue_item_id != catalogue_item_id
                or media.submitter_user_id != auth.user.id
                or media.processing_status != "awaiting_upload"
            ):
                raise _quick_error("CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED")
            current = (await current_selections(session, [catalogue_item_id])).get(
                catalogue_item_id
            )
            persisted = await session.scalar(
                select(CatalogueItemMediaSelection).where(
                    CatalogueItemMediaSelection.catalogue_item_id == catalogue_item_id,
                    CatalogueItemMediaSelection.superseded_at.is_(None),
                )
            )
            latest = (await latest_item_publications(session, [catalogue_item_id])).get(
                catalogue_item_id
            )
            facts_fingerprint = item_facts_fingerprint(locked_item)
            upload_fingerprint = upload_identity_fingerprint(media, auth.user.id)
            intent = CatalogueMediaQuickPublishIntent(
                id=uuid4(),
                catalogue_item_id=catalogue_item_id,
                catalogue_media_id=media.id,
                owner_user_id=auth.user.id,
                idempotency_key=payload.idempotency_key,
                request_fingerprint=request_fingerprint,
                authorization_fingerprint=quick_publish_authorization_fingerprint(
                    request_fingerprint=request_fingerprint,
                    item_facts=facts_fingerprint,
                    upload_identity=upload_fingerprint,
                    expected_selection_id=persisted.id if persisted else None,
                    expected_selection_media_id=current.media.id if current else None,
                    expected_selection_fingerprint=current.fingerprint if current else None,
                    expected_publication_id=latest.id if latest else None,
                    expected_publication_event_number=latest.event_number if latest else None,
                ),
                rights_declaration_fingerprint=rights_fingerprint,
                upload_identity_fingerprint=upload_fingerprint,
                expected_item_lock_version=locked_item.lock_version,
                effective_item_lock_version=locked_item.lock_version,
                expected_item_facts_fingerprint=facts_fingerprint,
                expected_selection_id=persisted.id if persisted else None,
                expected_selection_media_id=current.media.id if current else None,
                expected_selection_fingerprint=current.fingerprint if current else None,
                expected_publication_id=latest.id if latest else None,
                expected_publication_event_number=latest.event_number if latest else None,
                initial_editorial_state=locked_item.editorial_state,
                authorize_suitability=True,
                authorize_item_publication=True,
                authorize_record_publication=payload.authorize_record_publication,
                status="awaiting_upload",
                current_step="upload",
            )
            session.add(intent)
            await session.flush()
            audit(
                session,
                action="catalogue_media.quick_publish_authorized",
                actor_user_id=auth.user.id,
                target_user_id=None,
                resource_type="catalogue_media_quick_publish_intent",
                resource_id=intent.id,
                request_id=_request_id(request),
                metadata={
                    "catalogue_item_id": str(catalogue_item_id),
                    "catalogue_media_id": str(media.id),
                    "record_publication_authorized": payload.authorize_record_publication,
                },
            )
    return QuickPublishUploadIntentResponse(
        submission=upload_response.submission,
        upload=upload_response.upload,
        intent=await _intent_response(session, intent),
    )


@router.get(
    "/items/{catalogue_item_id}/quick-publish-intent",
    response_model=QuickPublishIntentResponse,
)
async def get_latest_quick_publish_intent(
    catalogue_item_id: UUID,
    auth: OwnerAdminAuth,
    session: DBSession,
) -> QuickPublishIntentResponse:
    intent = await session.scalar(
        select(CatalogueMediaQuickPublishIntent)
        .where(
            CatalogueMediaQuickPublishIntent.catalogue_item_id == catalogue_item_id,
            CatalogueMediaQuickPublishIntent.owner_user_id == auth.user.id,
        )
        .order_by(
            CatalogueMediaQuickPublishIntent.created_at.desc(),
            CatalogueMediaQuickPublishIntent.id.desc(),
        )
        .limit(1)
    )
    if intent is None:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _intent_response(session, intent)


@router.get("/quick-publish-intents/{intent_id}", response_model=QuickPublishIntentResponse)
async def get_quick_publish_intent(
    intent_id: UUID,
    auth: OwnerAdminAuth,
    session: DBSession,
) -> QuickPublishIntentResponse:
    intent = await session.get(CatalogueMediaQuickPublishIntent, intent_id)
    if intent is None or intent.owner_user_id != auth.user.id:
        raise _quick_error("CATALOGUE_QUICK_PUBLISH_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _intent_response(session, intent)


@router.post(
    "/quick-publish-intents/{intent_id}/retry-verification",
    response_model=QuickPublishIntentResponse,
)
async def retry_quick_publish_verification(
    intent_id: UUID,
    payload: QuickPublishRetryRequest,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> QuickPublishIntentResponse:
    settings = _settings(request)
    async with session.begin():
        intent = await session.scalar(
            select(CatalogueMediaQuickPublishIntent)
            .where(CatalogueMediaQuickPublishIntent.id == intent_id)
            .with_for_update()
        )
        if intent is None or intent.owner_user_id != auth.user.id:
            raise _quick_error("CATALOGUE_QUICK_PUBLISH_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if intent.status == "published":
            return await _intent_response(session, intent)
        if intent.status != "verification_failed" or intent.publication_id is None:
            raise _quick_error("CATALOGUE_QUICK_PUBLISH_VERIFICATION_RETRY_INVALID")
        idempotency_key = f"catalogue-media-quick-verify:{intent.id}:{payload.idempotency_key}"
        existing_job = await session.scalar(
            select(BackgroundJob.id).where(
                BackgroundJob.kind == "catalogue_media_quick_publish",
                BackgroundJob.idempotency_key == idempotency_key,
            )
        )
        if existing_job is None:
            job_id = uuid4()
            session.add(
                BackgroundJob(
                    id=job_id,
                    kind="catalogue_media_quick_publish",
                    payload_encrypted=encrypt_job_payload(
                        {"intent_id": str(intent.id), "verify_only": True},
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
        intent.status = "advancing"
        intent.current_step = "public_verification"
        intent.error_code = None
        intent.completed_at = None
        audit(
            session,
            action="catalogue_media.quick_publish_verification_retried",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="catalogue_media_quick_publish_intent",
            resource_id=intent.id,
            request_id=_request_id(request),
            metadata={"catalogue_item_id": str(intent.catalogue_item_id)},
        )
    return await _intent_response(session, intent)
