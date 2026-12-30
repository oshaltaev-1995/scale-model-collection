"""Tenant-safe private media upload, gallery, ordering, and deletion API."""

import asyncio
from datetime import datetime, timedelta
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.collections import _owned_item
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.create_receipts import claim_creation
from scale_model_collection.media_frame import PhotoFrame
from scale_model_collection.media_jobs import enqueue_media_job
from scale_model_collection.models import (
    Media,
    MediaDerivative,
    MediaReplacement,
    MediaStatus,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

router = APIRouter(prefix="/api/v1", tags=["media"])

PhotoType = Literal[
    "general",
    "front",
    "rear",
    "side",
    "bottom",
    "interior",
    "packaging",
    "marking",
    "defect",
    "other",
]
DerivativeKind = Literal["thumbnail", "gallery", "detail"]
ACTIVE_QUOTA_STATUSES = (
    MediaStatus.AWAITING_UPLOAD,
    MediaStatus.QUARANTINED,
    MediaStatus.PROCESSING,
    MediaStatus.READY,
)
ALLOWED_UPLOAD_MEDIA_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UploadIntentRequest(StrictRequest):
    client_request_id: UUID | None = None
    replaces_media_id: UUID | None = None
    filename: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=100)
    photo_type: PhotoType | None = None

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
    def normalise_media_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in ALLOWED_UPLOAD_MEDIA_TYPES:
            raise ValueError("unsupported media type")
        return cleaned


class UploadGrantResponse(BaseModel):
    url: str
    fields: dict[str, str]
    expires_at: datetime
    maximum_bytes: int


class DerivativeResponse(BaseModel):
    kind: str
    media_type: str
    byte_size: int
    width: int
    height: int
    url: str
    url_expires_at: datetime


class MediaResponse(BaseModel):
    id: UUID
    collection_item_id: UUID
    original_filename: str
    declared_media_type: str
    detected_media_type: str | None
    byte_size: int | None
    width: int | None
    height: int | None
    processing_status: str
    error_code: str | None
    photo_type: str | None
    sort_order: int
    is_primary: bool
    upload_expires_at: datetime
    derivatives: list[DerivativeResponse]
    frame: PhotoFrame | None


class UploadIntentResponse(BaseModel):
    media: MediaResponse
    upload: UploadGrantResponse


class ReadGrantResponse(BaseModel):
    media_id: UUID
    kind: str
    url: str
    expires_at: datetime


class MediaTypeUpdate(StrictRequest):
    photo_type: PhotoType | None


class MediaReorder(StrictRequest):
    media_ids: list[UUID] = Field(min_length=1, max_length=10)


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _storage_error() -> Exception:
    return auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


async def _owned_media(
    session: AsyncSession,
    *,
    owner_user_id: UUID,
    media_id: UUID,
    lock: bool = False,
    include_deleted: bool = False,
) -> Media:
    statement = select(Media).where(
        Media.id == media_id,
        Media.owner_user_id == owner_user_id,
    )
    if not include_deleted:
        statement = statement.where(Media.deleted_at.is_(None))
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


async def _owned_media_with_item_lock(
    session: AsyncSession,
    *,
    owner_user_id: UUID,
    media_id: UUID,
) -> Media:
    """Lock a media row in the canonical item-then-media order."""

    item_id = await session.scalar(
        select(Media.collection_item_id).where(
            Media.id == media_id,
            Media.owner_user_id == owner_user_id,
            Media.deleted_at.is_(None),
        )
    )
    if item_id is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    await _owned_item(session, owner_user_id, item_id, lock=True)
    return await _owned_media(
        session,
        owner_user_id=owner_user_id,
        media_id=media_id,
        lock=True,
    )


async def _owned_upload_with_item_lock(
    session: AsyncSession, *, owner_user_id: UUID, media_id: UUID
) -> Media | MediaReplacement:
    """A pending replacement becomes a Media with the same id under the item lock."""
    candidate = select(MediaReplacement).where(
        MediaReplacement.id == media_id, MediaReplacement.owner_user_id == owner_user_id
    )
    item_id = await session.scalar(candidate.with_only_columns(MediaReplacement.collection_item_id))
    if item_id is None:
        return await _owned_media_with_item_lock(
            session, owner_user_id=owner_user_id, media_id=media_id
        )
    await _owned_item(session, owner_user_id, item_id, lock=True)
    pending = await session.scalar(candidate.with_for_update())
    if pending is None:
        # The worker may have finished while waiting for the item lock.
        return await _owned_media(
            session, owner_user_id=owner_user_id, media_id=media_id, lock=True
        )
    await _owned_media(session, owner_user_id=owner_user_id, media_id=pending.target_id)
    return pending


async def _responses(
    rows: list[Media], session: AsyncSession, storage: ObjectStorage, settings: Settings
) -> list[MediaResponse]:
    media_ids = [row.id for row in rows]
    derivatives = (
        (
            await session.execute(
                select(MediaDerivative)
                .where(MediaDerivative.media_id.in_(media_ids))
                .order_by(MediaDerivative.media_id, MediaDerivative.kind)
            )
        )
        .scalars()
        .all()
        if media_ids
        else []
    )
    grouped: dict[UUID, list[MediaDerivative]] = {media_id: [] for media_id in media_ids}
    for derivative in derivatives:
        grouped[derivative.media_id].append(derivative)

    async def one(row: Media) -> MediaResponse:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=derivative.storage_key,
                    expires_seconds=settings.s3_read_grant_seconds,
                )
                for derivative in grouped[row.id]
            )
        )
        return MediaResponse(
            id=row.id,
            collection_item_id=row.collection_item_id,
            original_filename=row.original_filename,
            declared_media_type=row.declared_media_type,
            detected_media_type=row.detected_media_type,
            byte_size=row.byte_size,
            width=row.width,
            height=row.height,
            processing_status=row.processing_status,
            error_code=row.error_code,
            photo_type=row.photo_type,
            sort_order=row.sort_order,
            is_primary=row.is_primary,
            frame=row.frame,
            upload_expires_at=row.upload_expires_at,
            derivatives=[
                DerivativeResponse(
                    kind=derivative.kind,
                    media_type=derivative.media_type,
                    byte_size=derivative.byte_size,
                    width=derivative.width,
                    height=derivative.height,
                    url=grant.url,
                    url_expires_at=grant.expires_at,
                )
                for derivative, grant in zip(grouped[row.id], grants, strict=True)
            ],
        )

    try:
        return list(await asyncio.gather(*(one(row) for row in rows)))
    except StorageError as exc:
        raise _storage_error() from exc


async def _response(
    row: Media | MediaReplacement, session: AsyncSession, storage: ObjectStorage, settings: Settings
) -> MediaResponse:
    if isinstance(row, MediaReplacement):
        return MediaResponse(
            id=row.id,
            collection_item_id=row.collection_item_id,
            original_filename=row.original_filename,
            declared_media_type=row.declared_media_type,
            processing_status=row.processing_status,
            error_code=row.error_code,
            upload_expires_at=row.upload_expires_at,
            byte_size=row.byte_size,
            detected_media_type=None,
            height=None,
            width=None,
            photo_type=None,
            sort_order=0,
            is_primary=False,
            derivatives=[],
            frame=row.frame,
        )
    return (await _responses([row], session, storage, settings))[0]


@router.get("/items/{item_id}/media", response_model=list[MediaResponse])
async def list_media(
    item_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
) -> list[MediaResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = (
        (
            await session.execute(
                select(Media)
                .where(
                    Media.collection_item_id == item_id,
                    Media.owner_user_id == auth.user.id,
                    Media.deleted_at.is_(None),
                )
                .order_by(
                    case((Media.processing_status.in_(ACTIVE_QUOTA_STATUSES), 0), else_=1),
                    Media.sort_order,
                    Media.created_at,
                    Media.id,
                )
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    return await _responses(list(rows), session, storage, _settings(request))


async def _upload_response(
    row: Media | MediaReplacement, session: AsyncSession, storage: ObjectStorage, settings: Settings
) -> UploadIntentResponse:
    # A replay can renew a short-lived POST for the original pending key only.
    # Never grant a write after finalization or extend the reservation's lifetime.
    remaining = int((row.upload_expires_at - utcnow()).total_seconds())
    if remaining <= 0:
        raise auth_error("MEDIA_UPLOAD_EXPIRED", status.HTTP_410_GONE)
    if row.processing_status != MediaStatus.AWAITING_UPLOAD:
        raise auth_error("CREATE_REQUEST_CONFLICT", status.HTTP_409_CONFLICT)
    try:
        grant = await storage.create_upload_grant(
            key=row.quarantine_storage_key,
            max_bytes=settings.media_max_input_bytes,
            expires_seconds=min(settings.s3_upload_grant_seconds, remaining),
        )
    except StorageError as exc:
        raise _storage_error() from exc
    return UploadIntentResponse(
        media=await _response(row, session, storage, settings),
        upload=UploadGrantResponse(
            url=grant.url,
            fields=grant.fields,
            expires_at=grant.expires_at,
            maximum_bytes=settings.media_max_input_bytes,
        ),
    )


@router.post(
    "/items/{item_id}/media/upload-intent",
    status_code=status.HTTP_201_CREATED,
    response_model=UploadIntentResponse,
)
async def create_upload_intent(
    item_id: UUID,
    payload: UploadIntentRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> UploadIntentResponse:
    settings = _settings(request)
    if payload.media_type in {"image/heic", "image/heif"} and not settings.media_heif_enabled:
        raise auth_error("MEDIA_HEIF_DISABLED", status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        creation = await claim_creation(
            session,
            actor_user_id=auth.user.id,
            operation="collection_media",
            client_request_id=payload.client_request_id,
            payload=payload,
            parent_id=item.id,
        )
        media_id = creation.resource_id
        upload_expires_at = utcnow() + timedelta(hours=settings.media_upload_expiry_hours)
        row: Media | MediaReplacement
        if payload.replaces_media_id is not None:
            target = await _owned_media(
                session, owner_user_id=auth.user.id, media_id=payload.replaces_media_id, lock=True
            )
            if (
                target.collection_item_id != item.id
                or target.processing_status != MediaStatus.READY
            ):
                raise auth_error("MEDIA_NOT_READY", status.HTTP_409_CONFLICT)
            previous = await session.scalar(
                select(MediaReplacement)
                .where(
                    MediaReplacement.target_id == target.id,
                    MediaReplacement.collection_item_id == item.id,
                    MediaReplacement.owner_user_id == auth.user.id,
                )
                .with_for_update()
            )
            if creation.replay:
                # Another deliberate replacement may already have superseded this one.
                if previous is None or previous.id != media_id:
                    raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
                return await _upload_response(previous, session, storage, settings)
            if previous is not None:
                if previous.processing_status in {MediaStatus.QUARANTINED, MediaStatus.PROCESSING}:
                    raise auth_error("MEDIA_REPLACEMENT_PENDING", status.HTTP_409_CONFLICT)
                await session.delete(previous)
                await session.flush()
            row = MediaReplacement(
                id=media_id,
                target_id=target.id,
                owner_user_id=auth.user.id,
                collection_item_id=item.id,
                original_filename=payload.filename,
                declared_media_type=payload.media_type,
                processing_status=MediaStatus.AWAITING_UPLOAD,
                upload_expires_at=upload_expires_at,
            )
        else:
            if creation.replay:
                row = await _owned_media(
                    session, owner_user_id=auth.user.id, media_id=media_id, lock=True
                )
                if row.collection_item_id != item.id:
                    raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
                return await _upload_response(row, session, storage, settings)
            active_count, max_sort = (
                await session.execute(
                    select(
                        func.count().filter(Media.processing_status.in_(ACTIVE_QUOTA_STATUSES)),
                        func.max(Media.sort_order),
                    ).where(
                        Media.collection_item_id == item.id,
                        Media.owner_user_id == auth.user.id,
                        Media.deleted_at.is_(None),
                    )
                )
            ).one()
            if active_count >= settings.personal_photos_per_item:
                raise auth_error("MEDIA_PHOTO_LIMIT_REACHED", status.HTTP_409_CONFLICT)
            row = Media(
                id=media_id,
                owner_user_id=auth.user.id,
                collection_item_id=item.id,
                quarantine_storage_key=f"quarantine/{auth.user.id}/{media_id}/upload",
                original_filename=payload.filename,
                declared_media_type=payload.media_type,
                processing_status=MediaStatus.AWAITING_UPLOAD,
                photo_type=payload.photo_type,
                sort_order=(max_sort + 1) if max_sort is not None else 0,
                upload_expires_at=upload_expires_at,
            )
        session.add(row)
        enqueue_media_job(
            session,
            kind="expire_media_upload",
            idempotency_key=f"media-expire:{row.id}",
            payload={
                "media_id": str(row.id),
                "owner_user_id": str(auth.user.id),
                "upload_expires_at": upload_expires_at.isoformat(),
                **({"replacement": "yes"} if isinstance(row, MediaReplacement) else {}),
            },
            run_after=upload_expires_at,
            settings=settings,
        )
        await session.flush()
        audit(
            session,
            action="media.upload_intent_created",
            target_user_id=auth.user.id,
            resource_type="media",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        return await _upload_response(row, session, storage, settings)


@router.post("/media/{media_id}/finalize", response_model=MediaResponse)
async def finalize_upload(
    media_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MediaResponse:
    settings = _settings(request)
    rejection: tuple[str, int] | None = None
    async with session.begin():
        row = await _owned_upload_with_item_lock(
            session, owner_user_id=auth.user.id, media_id=media_id
        )
        database_time = cast(datetime, await session.scalar(select(func.clock_timestamp())))
        if row.processing_status in {
            MediaStatus.QUARANTINED,
            MediaStatus.PROCESSING,
            MediaStatus.READY,
        }:
            pass
        elif row.processing_status == MediaStatus.FAILED:
            raise auth_error(row.error_code or "MEDIA_PROCESSING_FAILED", status.HTTP_409_CONFLICT)
        elif row.upload_expires_at <= database_time:
            row.processing_status = MediaStatus.FAILED
            row.error_code = "MEDIA_UPLOAD_EXPIRED"
            rejection = ("MEDIA_UPLOAD_EXPIRED", status.HTTP_410_GONE)
        elif row.processing_status == MediaStatus.AWAITING_UPLOAD:
            try:
                metadata = await storage.head(key=row.quarantine_storage_key)
            except StorageNotFound as exc:
                raise auth_error("MEDIA_UPLOAD_NOT_FOUND", status.HTTP_409_CONFLICT) from exc
            except StorageError as exc:
                raise _storage_error() from exc
            if metadata.byte_size > settings.media_max_input_bytes:
                row.processing_status = MediaStatus.FAILED
                row.error_code = "MEDIA_FILE_TOO_LARGE"
                rejection = ("MEDIA_FILE_TOO_LARGE", status.HTTP_413_CONTENT_TOO_LARGE)
            else:
                row.byte_size = metadata.byte_size
                row.processing_status = MediaStatus.QUARANTINED
                row.error_code = None
                enqueue_media_job(
                    session,
                    kind="process_media",
                    idempotency_key=f"media-process:{row.id}",
                    payload={
                        "media_id": str(row.id),
                        "owner_user_id": str(auth.user.id),
                        "collection_item_id": str(row.collection_item_id),
                        **({"replacement": "yes"} if isinstance(row, MediaReplacement) else {}),
                    },
                    run_after=utcnow(),
                    settings=settings,
                )
    if rejection is not None:
        raise auth_error(*rejection)
    return await _response(row, session, storage, settings)


@router.get("/media/{media_id}/read-grant", response_model=ReadGrantResponse)
async def create_read_grant(
    media_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    kind: Annotated[DerivativeKind, Query()] = "detail",
) -> ReadGrantResponse:
    row = await _owned_media(session, owner_user_id=auth.user.id, media_id=media_id)
    if row.processing_status != MediaStatus.READY:
        raise auth_error("MEDIA_NOT_READY", status.HTTP_409_CONFLICT)
    derivative = (
        await session.execute(
            select(MediaDerivative).where(
                MediaDerivative.media_id == row.id,
                MediaDerivative.kind == kind,
            )
        )
    ).scalar_one_or_none()
    if derivative is None:
        raise auth_error("MEDIA_DERIVATIVE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    try:
        grant = await storage.create_read_grant(
            key=derivative.storage_key,
            expires_seconds=_settings(request).s3_read_grant_seconds,
        )
    except StorageError as exc:
        raise _storage_error() from exc
    return ReadGrantResponse(media_id=row.id, kind=kind, url=grant.url, expires_at=grant.expires_at)


@router.post("/media/{media_id}/primary", response_model=MediaResponse)
async def set_primary(
    media_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MediaResponse:
    async with session.begin():
        row = await _owned_media_with_item_lock(
            session, owner_user_id=auth.user.id, media_id=media_id
        )
        if row.processing_status != MediaStatus.READY:
            raise auth_error("MEDIA_NOT_READY", status.HTTP_409_CONFLICT)
        await session.execute(
            update(Media)
            .where(
                Media.collection_item_id == row.collection_item_id,
                Media.owner_user_id == auth.user.id,
                Media.deleted_at.is_(None),
            )
            .values(is_primary=False)
        )
        row.is_primary = True
        audit(
            session,
            action="media.primary_changed",
            target_user_id=auth.user.id,
            resource_type="media",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return await _response(row, session, storage, _settings(request))


@router.post("/items/{item_id}/media/reorder", response_model=list[MediaResponse])
async def reorder_media(
    item_id: UUID,
    payload: MediaReorder,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> list[MediaResponse]:
    if len(set(payload.media_ids)) != len(payload.media_ids):
        raise auth_error("MEDIA_ORDER_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        rows = (
            (
                await session.execute(
                    select(Media)
                    .where(
                        Media.collection_item_id == item_id,
                        Media.owner_user_id == auth.user.id,
                        Media.deleted_at.is_(None),
                        Media.processing_status.in_(ACTIVE_QUOTA_STATUSES),
                    )
                    .with_for_update()
                )
            )
            .scalars()
            .all()
        )
        by_id = {row.id: row for row in rows}
        if set(by_id) != set(payload.media_ids):
            raise auth_error("MEDIA_ORDER_INVALID", status.HTTP_409_CONFLICT)
        for sort_order, media_id in enumerate(payload.media_ids):
            by_id[media_id].sort_order = sort_order
    ordered = [by_id[media_id] for media_id in payload.media_ids]
    return await _responses(ordered, session, storage, _settings(request))


@router.patch("/media/{media_id}/frame", response_model=MediaResponse)
async def update_photo_frame(
    media_id: UUID,
    payload: PhotoFrame,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MediaResponse:
    async with session.begin():
        row = await _owned_upload_with_item_lock(
            session, owner_user_id=auth.user.id, media_id=media_id
        )
        if row.processing_status not in ACTIVE_QUOTA_STATUSES:
            raise auth_error("MEDIA_NOT_READY", status.HTTP_409_CONFLICT)
        row.frame = payload
    return await _response(row, session, storage, _settings(request))


@router.patch("/media/{media_id}/type", response_model=MediaResponse)
async def update_media_type(
    media_id: UUID,
    payload: MediaTypeUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
    storage: Storage,
) -> MediaResponse:
    async with session.begin():
        row = await _owned_media_with_item_lock(
            session, owner_user_id=auth.user.id, media_id=media_id
        )
        row.photo_type = payload.photo_type
    return await _response(row, session, storage, _settings(request))


@router.delete("/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    settings = _settings(request)
    now = utcnow()
    async with session.begin():
        existing = await _owned_media(
            session,
            owner_user_id=auth.user.id,
            media_id=media_id,
            include_deleted=True,
        )
        if existing.deleted_at is not None:
            return
        row = await _owned_media_with_item_lock(
            session, owner_user_id=auth.user.id, media_id=media_id
        )
        was_primary = row.is_primary
        row.deleted_at = now
        row.is_primary = False
        if was_primary:
            replacement = (
                await session.execute(
                    select(Media)
                    .where(
                        Media.collection_item_id == row.collection_item_id,
                        Media.owner_user_id == auth.user.id,
                        Media.id != row.id,
                        Media.deleted_at.is_(None),
                        Media.processing_status == MediaStatus.READY,
                    )
                    .order_by(Media.sort_order, Media.created_at, Media.id)
                    .with_for_update()
                    .limit(1)
                )
            ).scalar_one_or_none()
            if replacement is not None:
                replacement.is_primary = True
        enqueue_media_job(
            session,
            kind="delete_media_objects",
            idempotency_key=f"media-delete:{row.id}:{now.isoformat()}",
            payload={
                "media_id": str(row.id),
                "owner_user_id": str(auth.user.id),
                "deleted_at": now.isoformat(),
            },
            run_after=now,
            settings=settings,
        )
        audit(
            session,
            action="media.deleted",
            target_user_id=auth.user.id,
            resource_type="media",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
