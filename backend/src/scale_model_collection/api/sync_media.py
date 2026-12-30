"""Native sync uses private originals and the same gallery as the web application.

One decoded and validated upload is staged at a time. An expiry job is committed
before any object write. An item mutation adopts the upload and cancels that job
in one transaction, so abandoning an edit never replaces an existing original.
"""

import asyncio
import base64
import binascii
import hashlib
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StrictBool, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection import sync_uploads
from scale_model_collection.api.collections import StrictRequest, _request_id
from scale_model_collection.api.media import Storage, UploadIntentRequest, _settings, _storage_error
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.media_frame import PhotoFrame
from scale_model_collection.media_jobs import enqueue_media_job
from scale_model_collection.media_processing import (
    ALLOWED_DECLARED_TYPES,
    DERIVATIVE_SPECS,
    ImageRejected,
    ProcessedImage,
    process_image,
)
from scale_model_collection.models import (
    BackgroundJob,
    CollectionItem,
    JobStatus,
    Media,
    MediaDerivative,
    MediaStatus,
    User,
    UserStatus,
)
from scale_model_collection.security import decrypt_job_payload, utcnow
from scale_model_collection.storage import StorageError

router = APIRouter()
# A single 20 MiB image expands to just under 27 MiB over the native JSON bridge.
MAX_BASE64 = 4 * ((20 * 1024 * 1024 + 2) // 3)


class PhotoUpload(StrictRequest):
    body: str = Field(min_length=1, max_length=MAX_BASE64)
    media_type: str = Field(min_length=1, max_length=100)


class Staged(BaseModel):
    upload_id: UUID
    sha256: str


class Original(BaseModel):
    body: str
    sha256: str


class PhotoReference(StrictRequest):
    id: UUID | None = None
    upload_id: UUID | None = None
    filename: str | None = Field(default=None, min_length=1, max_length=255)
    media_type: str | None = Field(default=None, max_length=100)
    is_primary: StrictBool
    frame: PhotoFrame | None = None

    @model_validator(mode="after")
    def check_reference(self) -> PhotoReference:
        if self.upload_id is None and self.id is None:
            raise ValueError("missing photo reference")
        if self.upload_id is not None:
            if not self.filename or not self.media_type:
                raise ValueError("missing photo metadata")
            self.filename = UploadIntentRequest.clean_filename(self.filename)
            self.media_type = UploadIntentRequest.normalise_media_type(self.media_type)
        return self


async def locked_default(session: AsyncSession, owner: UUID) -> UUID:
    # Serialise with account erasure, default collection changes and other devices.
    collection = await session.scalar(
        select(User.default_collection_id)
        .where(User.id == owner, User.status == UserStatus.ACTIVE, User.deleted_at.is_(None))
        .with_for_update()
    )
    if collection is None:
        raise auth_error("AUTH_SESSION_EXPIRED", 401)
    return collection


def _decode_photo(
    encoded: str, media_type: str, settings: Settings
) -> tuple[bytes, ProcessedImage, str]:
    try:
        body = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ImageRejected("MEDIA_CORRUPT") from exc
    image = process_image(body, media_type, settings)
    return body, image, hashlib.sha256(body).hexdigest()


@router.post("/media", status_code=201)
async def stage_photo(
    payload: PhotoUpload, request: Request, auth: UnsafeAuth, session: DBSession, storage: Storage
) -> Staged:
    settings = _settings(request)
    owner = auth.user.id
    media_type = payload.media_type.strip().lower()
    if media_type not in ALLOWED_DECLARED_TYPES:
        raise auth_error("MEDIA_UNSUPPORTED_FORMAT", 415)
    try:
        body, decoded, digest = await asyncio.get_running_loop().run_in_executor(
            request.app.state.sync_photos, _decode_photo, payload.body, media_type, settings
        )
    except ImageRejected as exc:
        raise auth_error(exc.code, 422) from exc

    media_id = uuid4()
    key = sync_uploads.prefix(owner) + str(media_id)
    metadata = {
        "owner_user_id": str(owner),
        "media_id": str(media_id),
        "sha256": digest,
        "declared": media_type,
        "detected": decoded.detected_media_type,
        "byte_size": str(decoded.byte_size),
        "width": str(decoded.width),
        "height": str(decoded.height),
    }
    for preview in decoded.derivatives:
        metadata.update(
            {
                f"{preview.kind}_bytes": str(len(preview.body)),
                f"{preview.kind}_width": str(preview.width),
                f"{preview.kind}_height": str(preview.height),
                f"{preview.kind}_type": preview.media_type,
            }
        )
    async with session.begin():
        await locked_default(session, owner)
        pending = await session.scalar(
            select(func.count())
            .select_from(BackgroundJob)
            .where(
                BackgroundJob.kind == sync_uploads.EXPIRY_JOB,
                BackgroundJob.idempotency_key.startswith(sync_uploads.prefix(owner)),
                BackgroundJob.status == JobStatus.QUEUED,
                BackgroundJob.run_after > utcnow(),
            )
        )
        # Bound unattached storage while allowing two devices and an interrupted retry.
        if (pending or 0) >= 3 * settings.personal_photos_per_item:
            raise auth_error("SYNC_UPLOAD_LIMIT", 429)
        enqueue_media_job(
            session,
            kind=sync_uploads.EXPIRY_JOB,
            idempotency_key=key,
            payload=metadata,
            run_after=utcnow() + timedelta(hours=settings.media_upload_expiry_hours),
            settings=settings,
        )
    try:
        async with session.begin():
            await locked_default(session, owner)
            await storage.put(
                key=sync_uploads.original(owner, media_id),
                body=body,
                content_type=decoded.detected_media_type,
            )
            for preview in decoded.derivatives:
                await storage.put(
                    key=sync_uploads.derivative(owner, media_id, preview.kind),
                    body=preview.body,
                    content_type=preview.media_type,
                )
    except StorageError as exc:
        raise _storage_error() from exc
    return Staged(upload_id=media_id, sha256=digest)


@router.get("/media/{media_id}")
async def download_photo(
    media_id: UUID, auth: CurrentAuth, session: DBSession, storage: Storage
) -> Original:
    # A model in the recovery window still belongs to the owner. Never expose a
    # removed gallery entry or an item already queued for permanent removal.
    key = await session.scalar(
        select(Media.original_storage_key)
        .join(CollectionItem, CollectionItem.id == Media.collection_item_id)
        .where(
            Media.id == media_id,
            Media.owner_user_id == auth.user.id,
            Media.processing_status == MediaStatus.READY,
            Media.deleted_at.is_(None),
            CollectionItem.owner_user_id == auth.user.id,
            CollectionItem.collection_id == auth.user.default_collection_id,
            CollectionItem.deleted_at.is_(None) | (CollectionItem.purge_after > utcnow()),
        )
    )
    if not key:
        raise auth_error("RESOURCE_NOT_FOUND", 404)
    try:
        body = await storage.get(key=key)
    except StorageError as exc:
        raise _storage_error() from exc
    return Original(
        body=base64.b64encode(body).decode("ascii"), sha256=hashlib.sha256(body).hexdigest()
    )


async def _adopt(
    session: AsyncSession,
    request: Request,
    item: CollectionItem,
    ref: PhotoReference,
    index: int,
    storage: Storage,
) -> Media:
    owner = item.owner_user_id
    media_id = ref.upload_id
    if media_id is None:
        raise auth_error("REQUEST_INVALID", 422)
    intent = await session.scalar(
        select(BackgroundJob)
        .where(
            BackgroundJob.kind == sync_uploads.EXPIRY_JOB,
            BackgroundJob.idempotency_key == sync_uploads.prefix(owner) + str(media_id),
            BackgroundJob.status == JobStatus.QUEUED,
            BackgroundJob.run_after > utcnow(),
        )
        .with_for_update()
    )
    if not intent or not intent.payload_encrypted:
        raise auth_error("SYNC_UPLOAD_EXPIRED", 410)
    meta = decrypt_job_payload(
        intent.payload_encrypted, job_id=str(intent.id), settings=_settings(request)
    )
    if (
        meta["owner_user_id"] != str(owner)
        or meta["media_id"] != str(media_id)
        or meta["declared"] != ref.media_type
    ):
        raise auth_error("SYNC_UPLOAD_MISMATCH", 409)
    key = sync_uploads.original(owner, media_id)
    try:
        if (await storage.head(key=key)).byte_size != int(meta["byte_size"]):
            raise auth_error("SYNC_UPLOAD_MISMATCH", 409)
    except StorageError as exc:
        raise _storage_error() from exc
    intent.status = JobStatus.SUCCEEDED
    intent.completed_at = utcnow()
    intent.payload_encrypted = None
    photo = Media(
        id=media_id,
        collection_item_id=item.id,
        owner_user_id=owner,
        original_filename=ref.filename,
        declared_media_type=meta["declared"],
        original_storage_key=key,
        quarantine_storage_key=f"quarantine/{owner}/{media_id}/upload",
        detected_media_type=meta["detected"],
        byte_size=int(meta["byte_size"]),
        width=int(meta["width"]),
        height=int(meta["height"]),
        processing_status=MediaStatus.READY,
        sort_order=index,
        is_primary=ref.is_primary,
        frame=ref.frame,
        upload_expires_at=intent.run_after,
    )
    session.add(photo)
    await session.flush()
    for kind in DERIVATIVE_SPECS:
        session.add(
            MediaDerivative(
                media_id=media_id,
                kind=kind,
                storage_key=sync_uploads.derivative(owner, media_id, kind),
                media_type=meta[f"{kind}_type"],
                byte_size=int(meta[f"{kind}_bytes"]),
                width=int(meta[f"{kind}_width"]),
                height=int(meta[f"{kind}_height"]),
            )
        )
    audit(
        session,
        action="media.synced",
        target_user_id=owner,
        actor_user_id=owner,
        resource_type="media",
        resource_id=media_id,
        request_id=_request_id(request),
        metadata={"sha256": meta["sha256"]},
    )
    return photo


async def apply_gallery(
    session: AsyncSession,
    request: Request,
    item: CollectionItem,
    refs: list[PhotoReference],
    storage: Storage,
) -> None:
    owner = item.owner_user_id
    settings = _settings(request)
    if len(refs) > settings.personal_photos_per_item:
        raise auth_error("MEDIA_PHOTO_LIMIT_REACHED", 409)
    if refs and sum(ref.is_primary for ref in refs) != 1:
        raise auth_error("SYNC_PRIMARY_REQUIRED", 422)
    photos = await session.scalars(
        select(Media)
        .where(
            Media.owner_user_id == owner,
            Media.collection_item_id == item.id,
            Media.deleted_at.is_(None),
            Media.processing_status == MediaStatus.READY,
        )
        .with_for_update()
    )
    existing = {photo.id: photo for photo in photos}
    linked = [ref.id for ref in refs if ref.id]
    uploads = [ref.upload_id for ref in refs if ref.upload_id]
    if (
        not set(linked).issubset(existing)
        or len(set(linked)) != len(linked)
        or len(set(uploads)) != len(uploads)
    ):
        raise auth_error("SYNC_GALLERY_CHANGED", 409)
    retained = {ref.id for ref in refs if ref.upload_id is None}
    now = utcnow()
    for media_id, row in existing.items():
        row.is_primary = False
        if media_id not in retained:
            row.deleted_at = now
            enqueue_media_job(
                session,
                kind="delete_media_objects",
                idempotency_key=f"media-delete:{media_id}:{now.isoformat()}",
                payload={
                    "media_id": str(media_id),
                    "owner_user_id": str(owner),
                    "deleted_at": now.isoformat(),
                },
                run_after=now,
                settings=settings,
            )
            audit(
                session,
                action="media.deleted",
                target_user_id=owner,
                actor_user_id=owner,
                resource_type="media",
                resource_id=media_id,
                request_id=_request_id(request),
            )
    # Clear the unique primary before enabling a different photo.
    await session.flush()
    for index, ref in enumerate(refs):
        if ref.upload_id is not None:
            new = await _adopt(session, request, item, ref, index, storage)
            if ref.id:
                new.photo_type = existing[ref.id].photo_type
        elif ref.id is not None:
            existing[ref.id].is_primary = ref.is_primary
            existing[ref.id].sort_order = index
            # Earlier clients reorder photos without knowing about their frames.
            if "frame" in ref.model_fields_set:
                existing[ref.id].frame = ref.frame
