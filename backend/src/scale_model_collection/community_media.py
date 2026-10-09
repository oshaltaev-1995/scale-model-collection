"""Provider-neutral private image lifecycle for Community Posts."""

from __future__ import annotations

import asyncio
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, process_image
from scale_model_collection.models import MediaStatus, Post, PostMedia, PostMediaDerivative
from scale_model_collection.storage import ObjectStorage


class PostMediaError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def post_media_keys(
    *, post_id: UUID, media_id: UUID, owner_user_id: UUID
) -> tuple[str, str, dict[str, str]]:
    root = f"community/posts/{post_id}/{media_id}"
    quarantine = f"community/quarantine/{owner_user_id}/{post_id}/{media_id}/upload"
    original = f"{root}/original"
    derivatives = {kind: f"{root}/v1/{kind}.webp" for kind in ("thumbnail", "gallery", "detail")}
    return quarantine, original, derivatives


async def _delete_keys(storage: ObjectStorage, keys: list[str | None]) -> None:
    for key in dict.fromkeys(key for key in keys if key):
        await storage.delete(key=key)


async def process_post_media(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    media_id: UUID,
    owner_user_id: UUID,
) -> str:
    async with sessions.begin() as session:
        row = await session.scalar(
            select(PostMedia)
            .where(PostMedia.id == media_id, PostMedia.owner_user_id == owner_user_id)
            .with_for_update()
        )
        if row is None:
            return "post-media-missing"
        post = await session.scalar(select(Post).where(Post.id == row.post_id).with_for_update())
        if post is None or post.deleted_at is not None or post.moderation_removed_at is not None:
            row.deleted_at = row.deleted_at or datetime.now().astimezone()
        if row.deleted_at is not None:
            keys = post_media_keys(
                post_id=row.post_id, media_id=row.id, owner_user_id=owner_user_id
            )
            await _delete_keys(storage, [keys[0], keys[1], *keys[2].values()])
            return "post-media-deleted"
        if row.processing_status == MediaStatus.READY:
            return "post-media-ready"
        if row.processing_status == MediaStatus.FAILED:
            return "post-media-failed"
        if row.processing_status not in {MediaStatus.QUARANTINED, MediaStatus.PROCESSING}:
            raise PostMediaError("POST_MEDIA_NOT_FINALIZED")
        row.processing_status = MediaStatus.PROCESSING
        quarantine_key = row.quarantine_storage_key
        declared_media_type = row.declared_media_type
        post_id = row.post_id

    data = await storage.get(key=quarantine_key)
    try:
        processed = await asyncio.to_thread(process_image, data, declared_media_type, settings)
    except ImageRejected as exc:
        await storage.delete(key=quarantine_key)
        async with sessions.begin() as session:
            row = await session.scalar(
                select(PostMedia)
                .where(PostMedia.id == media_id, PostMedia.owner_user_id == owner_user_id)
                .with_for_update()
            )
            if row is not None and row.deleted_at is None:
                row.processing_status = MediaStatus.FAILED
                row.error_code = exc.code
        return f"rejected:{exc.code}"

    _quarantine, original_key, derivative_keys = post_media_keys(
        post_id=post_id, media_id=media_id, owner_user_id=owner_user_id
    )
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
    async with sessions.begin() as session:
        row = await session.scalar(
            select(PostMedia)
            .where(PostMedia.id == media_id, PostMedia.owner_user_id == owner_user_id)
            .with_for_update()
        )
        post = await session.get(Post, post_id)
        if (
            row is None
            or row.deleted_at is not None
            or post is None
            or post.deleted_at is not None
            or post.moderation_removed_at is not None
        ):
            remove_generated = True
        else:
            existing = {
                stored.kind: stored
                for stored in await session.scalars(
                    select(PostMediaDerivative).where(PostMediaDerivative.post_media_id == media_id)
                )
            }
            for generated in processed.derivatives:
                stored_derivative = existing.get(generated.kind)
                if stored_derivative is None:
                    stored_derivative = PostMediaDerivative(
                        post_media_id=media_id,
                        kind=generated.kind,
                        storage_key=derivative_keys[generated.kind],
                        media_type=generated.media_type,
                        byte_size=len(generated.body),
                        width=generated.width,
                        height=generated.height,
                    )
                    session.add(stored_derivative)
                else:
                    stored_derivative.storage_key = derivative_keys[generated.kind]
                    stored_derivative.media_type = generated.media_type
                    stored_derivative.byte_size = len(generated.body)
                    stored_derivative.width = generated.width
                    stored_derivative.height = generated.height
            row.original_storage_key = original_key
            row.detected_media_type = processed.detected_media_type
            row.byte_size = processed.byte_size
            row.width = processed.width
            row.height = processed.height
            row.processing_status = MediaStatus.READY
            row.error_code = None
    if remove_generated:
        await _delete_keys(storage, [original_key, *derivative_keys.values()])
        return "post-media-deleted-during-processing"
    return "post-media-ready"


async def expire_post_media_upload(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    media_id: UUID,
    owner_user_id: UUID,
    expected_expiry: datetime,
) -> str:
    async with sessions.begin() as session:
        row = await session.scalar(
            select(PostMedia)
            .where(PostMedia.id == media_id, PostMedia.owner_user_id == owner_user_id)
            .with_for_update()
        )
        if row is None or row.upload_expires_at != expected_expiry:
            return "stale-post-media-expiry"
        if row.processing_status in {MediaStatus.READY, MediaStatus.FAILED}:
            await storage.delete(key=row.quarantine_storage_key)
            return "post-media-upload-settled"
        if row.upload_expires_at > datetime.now().astimezone():
            raise PostMediaError("POST_MEDIA_EXPIRY_NOT_DUE")
        row.processing_status = MediaStatus.FAILED
        row.error_code = "POST_MEDIA_UPLOAD_EXPIRED"
        quarantine_key = row.quarantine_storage_key
    await storage.delete(key=quarantine_key)
    return "post-media-upload-expired"


async def delete_post_media_objects(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    media_id: UUID,
    owner_user_id: UUID,
    expected_deleted_at: datetime,
) -> str:
    async with sessions() as session:
        row = await session.scalar(
            select(PostMedia).where(
                PostMedia.id == media_id,
                PostMedia.owner_user_id == owner_user_id,
            )
        )
        if row is None:
            return "post-media-missing"
        if row.deleted_at != expected_deleted_at:
            return "stale-post-media-delete"
        derivatives = list(
            await session.scalars(
                select(PostMediaDerivative.storage_key).where(
                    PostMediaDerivative.post_media_id == media_id
                )
            )
        )
        keys = [row.quarantine_storage_key, row.original_storage_key, *derivatives]
    await _delete_keys(storage, keys)
    async with sessions.begin() as session:
        row = await session.scalar(
            select(PostMedia)
            .where(PostMedia.id == media_id, PostMedia.owner_user_id == owner_user_id)
            .with_for_update()
        )
        if row is not None and row.deleted_at == expected_deleted_at:
            row.objects_deleted_at = datetime.now().astimezone()
    return "post-media-objects-deleted"
