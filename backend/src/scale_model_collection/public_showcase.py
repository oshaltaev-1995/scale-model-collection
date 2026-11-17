"""Shared predicates for a photograph selected for a collection's public showcase."""

from typing import Literal
from uuid import UUID

from sqlalchemy import Select, String, and_, cast, func, or_, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.media_processing import DERIVATIVE_SPECS
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    Media,
    MediaDerivative,
    MediaStatus,
    PublicShowcasePhoto,
    ResourceVisibility,
)

ShowcaseImageMode = Literal["catalogue_only", "selected_photos"]
ShowcasePhotoVariant = Literal["thumbnail", "detail"]
MAX_PUBLIC_PHOTO_BYTES = 12 * 1024 * 1024
SHOWCASE_CACHE_CONTROL = "private, no-store, max-age=0"
_UUID_KEY_SEGMENT = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def ready_showcase_media() -> tuple[ColumnElement[bool], ...]:
    return (
        Media.processing_status == MediaStatus.READY,
        Media.deleted_at.is_(None),
        Media.objects_deleted_at.is_(None),
    )


def showcase_derivative(variant: ShowcasePhotoVariant) -> tuple[ColumnElement[bool], ...]:
    width, height = DERIVATIVE_SPECS[variant]
    owner_id = cast(Media.owner_user_id, String)
    media_id = cast(Media.id, String)
    uploaded_key = "derivatives/" + owner_id + "/" + media_id + f"/v1/{variant}.webp"
    restored_original = (
        "^restores/"
        + owner_id
        + f"/{_UUID_KEY_SEGMENT}/attempts/{_UUID_KEY_SEGMENT}/media/"
        + media_id
        + "/original$"
    )
    restored_derivative = and_(
        Media.original_storage_key.regexp_match(restored_original),
        MediaDerivative.storage_key
        == func.regexp_replace(Media.original_storage_key, "/original$", f"/{variant}.webp"),
    )
    return (
        MediaDerivative.kind == variant,
        MediaDerivative.media_type == "image/webp",
        or_(MediaDerivative.storage_key == uploaded_key, restored_derivative),
        MediaDerivative.byte_size.between(1, MAX_PUBLIC_PHOTO_BYTES),
        MediaDerivative.width <= width,
        MediaDerivative.height <= height,
    )


def selected_showcase_media() -> ColumnElement[bool]:
    return and_(
        Media.id == PublicShowcasePhoto.media_id,
        Media.collection_item_id == PublicShowcasePhoto.collection_item_id,
        Media.owner_user_id == PublicShowcasePhoto.owner_user_id,
    )


def public_showcase_photo_query(
    variant: ShowcasePhotoVariant,
) -> Select[tuple[UUID, UUID, int, int, str, int]]:
    """Every selected photo must qualify in its current parent and item context."""
    return (
        select(
            PublicShowcasePhoto.collection_item_id,
            PublicShowcasePhoto.id,
            MediaDerivative.width,
            MediaDerivative.height,
            MediaDerivative.storage_key,
            MediaDerivative.byte_size,
        )
        .select_from(PublicShowcasePhoto)
        .join(
            CollectionItem,
            (CollectionItem.id == PublicShowcasePhoto.collection_item_id)
            & (CollectionItem.collection_id == PublicShowcasePhoto.collection_id)
            & (CollectionItem.owner_user_id == PublicShowcasePhoto.owner_user_id),
        )
        .join(
            Collection,
            (Collection.id == CollectionItem.collection_id)
            & (Collection.owner_user_id == CollectionItem.owner_user_id),
        )
        .join(Media, selected_showcase_media())
        .join(MediaDerivative, MediaDerivative.media_id == Media.id)
        .where(
            Collection.visibility == ResourceVisibility.PUBLIC,
            Collection.archived_at.is_(None),
            Collection.showcase_image_mode == "selected_photos",
            CollectionItem.visibility == ResourceVisibility.PUBLIC,
            CollectionItem.archived_at.is_(None),
            CollectionItem.deleted_at.is_(None),
            *ready_showcase_media(),
            *showcase_derivative(variant),
        )
    )


def is_metadata_free_webp(data: bytes) -> bool:
    """Reject any chunk beyond the still-image chunks emitted by our processor."""
    if len(data) < 20 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return False
    if int.from_bytes(data[4:8], "little") + 8 != len(data):
        return False
    has_image = False
    offset = 12
    while offset + 8 <= len(data):
        kind = data[offset : offset + 4]
        if kind not in {b"VP8 ", b"VP8L", b"VP8X", b"ALPH"}:
            return False
        has_image |= kind in {b"VP8 ", b"VP8L"}
        size = int.from_bytes(data[offset + 4 : offset + 8], "little")
        offset += 8 + size + (size % 2)
    return offset == len(data) and has_image
