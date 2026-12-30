"""Owner-private display image projection for physical collection items.

The projection deliberately keeps private ``Media`` and global ``CatalogueMedia``
identities separate.  It resolves a display source without repairing mutable media
rows during a read and without copying Catalogue bytes into the private store.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_executions import public_selected_colours
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.catalogue_renditions import CatalogueZoomKeys
from scale_model_collection.catalogue_selection import saved_selection
from scale_model_collection.config import Settings
from scale_model_collection.media_frame import PhotoFrame
from scale_model_collection.models import CatalogueItem, CollectionItem, Media, MediaDerivative
from scale_model_collection.storage import ObjectStorage, ReadGrant, StorageError

DisplayImageSource = Literal["personal", "catalogue"]
DisplayImageContentKind = Literal["personal_photo", "photograph", "prototype_illustration"]
DisplayDeliveryState = Literal["ready", "unavailable", "none"]
PersonalMediaState = Literal["ready", "processing", "failed", "none"]


class OwnerDisplayImageResponse(BaseModel):
    source: DisplayImageSource
    media_id: UUID
    content_kind: DisplayImageContentKind
    url: str | None
    zoom_url: str | None = Field(default=None, exclude_if=lambda value: value is None)
    url_expires_at: datetime | None
    media_type: str | None
    width: int | None
    height: int | None
    alt_text: str
    public_attribution: str | None = None
    attribution_required: bool = False
    is_primary: bool | None = None
    frame: PhotoFrame | None = None


class OwnerPersonalMediaSummaryResponse(BaseModel):
    ready_count: int = Field(default=0, ge=0)
    processing_count: int = Field(default=0, ge=0)
    failed_count: int = Field(default=0, ge=0)


class OwnerImageProjectionResponse(BaseModel):
    catalogue_link_state: Literal["deleted"] | None = None
    display_image: OwnerDisplayImageResponse | None = None
    display_delivery_state: DisplayDeliveryState = "none"
    personal_media_state: PersonalMediaState = "none"
    personal_media_summary: OwnerPersonalMediaSummaryResponse = Field(
        default_factory=OwnerPersonalMediaSummaryResponse
    )


def empty_owner_image_projection() -> OwnerImageProjectionResponse:
    return OwnerImageProjectionResponse()


def _personal_state(summary: OwnerPersonalMediaSummaryResponse) -> PersonalMediaState:
    if summary.ready_count:
        return "ready"
    if summary.processing_count:
        return "processing"
    if summary.failed_count:
        return "failed"
    return "none"


async def _safe_read_grant(
    storage: ObjectStorage, *, key: str, expires_seconds: int
) -> ReadGrant | None:
    """Isolate an expected object-storage failure to one projected image."""

    try:
        return await storage.create_read_grant(key=key, expires_seconds=expires_seconds)
    except StorageError:
        return None


async def owner_image_projections(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    owner_user_id: UUID,
    items: list[CollectionItem],
    derivative_kind: Literal["thumbnail", "gallery", "detail"] = "thumbnail",
) -> dict[UUID, OwnerImageProjectionResponse]:
    """Resolve bounded owner display images for an already-paged item set.

    Priority is: active ready personal primary, ordered active ready personal
    fallback, eligible published Catalogue image, then no source.  A selected
    personal source whose derivative or delivery is unavailable remains a known
    personal source and is never silently replaced with Catalogue media.
    """

    if not items:
        return {}

    item_ids = [item.id for item in items]
    rows = (
        await session.execute(
            select(Media, MediaDerivative)
            .outerjoin(
                MediaDerivative,
                and_(
                    MediaDerivative.media_id == Media.id,
                    MediaDerivative.kind == derivative_kind,
                ),
            )
            .where(
                Media.owner_user_id == owner_user_id,
                Media.collection_item_id.in_(item_ids),
                Media.deleted_at.is_(None),
            )
            .order_by(
                Media.collection_item_id,
                Media.sort_order,
                Media.created_at,
                Media.id,
            )
        )
    ).all()

    media_by_item: dict[UUID, list[tuple[Media, MediaDerivative | None]]] = defaultdict(list)
    for media, derivative in rows:
        media_by_item[media.collection_item_id].append((media, derivative))

    selected_personal: dict[UUID, tuple[Media, MediaDerivative | None]] = {}
    summaries: dict[UUID, OwnerPersonalMediaSummaryResponse] = {}
    base_by_copy: dict[UUID, UUID] = {}
    exact_by_copy: dict[UUID, tuple[UUID, UUID, UUID]] = {}
    for item in items:
        item_rows = media_by_item.get(item.id, [])
        ready_rows = [row for row in item_rows if row[0].processing_status == "ready"]
        selected = next((row for row in ready_rows if row[0].is_primary), None)
        if selected is None and ready_rows:
            selected = ready_rows[0]
        if selected is not None:
            selected_personal[item.id] = selected
        elif item.catalogue_item_id is not None:
            choice = saved_selection(item)
            if choice and choice.image_colour_id and choice.media_id:
                exact_by_copy[item.id] = (
                    item.catalogue_item_id,
                    choice.image_colour_id,
                    choice.media_id,
                )
            elif not choice or not choice.execution_id:
                base_by_copy[item.id] = item.catalogue_item_id
            # An execution with no approved artwork intentionally has no catalogue cover.

        summaries[item.id] = OwnerPersonalMediaSummaryResponse(
            ready_count=len(ready_rows),
            processing_count=sum(
                row[0].processing_status in {"awaiting_upload", "quarantined", "processing"}
                for row in item_rows
            ),
            failed_count=sum(row[0].processing_status == "failed" for row in item_rows),
        )

    linked_catalogue_ids = {
        item.catalogue_item_id for item in items if item.catalogue_item_id is not None
    }
    deleted_catalogue_ids = (
        set(
            await session.scalars(
                select(CatalogueItem.id).where(
                    CatalogueItem.id.in_(linked_catalogue_ids),
                    CatalogueItem.editorial_state == "deleted",
                )
            )
        )
        if linked_catalogue_ids
        else set()
    )
    zoom_keys = CatalogueZoomKeys(storage)
    catalogue_rows = await approved_primary_rows(
        session,
        list(set(base_by_copy.values()) - deleted_catalogue_ids),
        derivative_kind=derivative_kind,
        zoom_keys=zoom_keys,
    )
    catalogue_by_copy = {
        copy_id: catalogue_rows[base_id]
        for copy_id, base_id in base_by_copy.items()
        if base_id in catalogue_rows
    }
    colours = await public_selected_colours(
        session, {c for _, c, _ in exact_by_copy.values()}, derivative_kind, zoom_keys=zoom_keys
    )
    for copy_id, (base_id, colour_id, media_id) in exact_by_copy.items():
        child = colours.get(colour_id)
        if (
            child
            and child.colour.catalogue_item_id == base_id
            and child.media
            and child.media.id == media_id
            and child.derivative
        ):
            catalogue_by_copy[copy_id] = (child.media, child.derivative)

    grant_requests: set[tuple[str, UUID, str]] = set()
    for item in items:
        if (personal := selected_personal.get(item.id)) is not None:
            media, derivative = personal
            if derivative is not None:
                grant_requests.add(("personal", media.id, derivative.storage_key))
            continue
        if item.catalogue_item_id is None:
            continue
        catalogue = catalogue_by_copy.get(item.id)
        if catalogue is not None:
            media, derivative = catalogue
            grant_requests.add(("catalogue", media.id, derivative.storage_key))
            if zoom_key := zoom_keys.get(media.id):
                grant_requests.add(("catalogue", media.id, zoom_key))

    grant_keys = sorted(grant_requests)
    grant_results = await asyncio.gather(
        *(
            _safe_read_grant(
                storage,
                key=key[2],
                expires_seconds=settings.s3_read_grant_seconds,
            )
            for key in grant_keys
        )
    )
    grants = dict(zip(grant_keys, grant_results, strict=True))

    result: dict[UUID, OwnerImageProjectionResponse] = {}
    for item in items:
        summary = summaries[item.id]
        personal_state = _personal_state(summary)
        link_state: Literal["deleted"] | None = (
            "deleted" if item.catalogue_item_id in deleted_catalogue_ids else None
        )
        if (personal := selected_personal.get(item.id)) is not None:
            media, derivative = personal
            grant = (
                grants.get(("personal", media.id, derivative.storage_key))
                if derivative is not None
                else None
            )
            result[item.id] = OwnerImageProjectionResponse(
                catalogue_link_state=link_state,
                display_image=OwnerDisplayImageResponse(
                    source="personal",
                    media_id=media.id,
                    content_kind="personal_photo",
                    url=grant.url if grant else None,
                    url_expires_at=grant.expires_at if grant else None,
                    media_type=derivative.media_type if derivative else None,
                    width=derivative.width if derivative else None,
                    height=derivative.height if derivative else None,
                    alt_text=item.name,
                    is_primary=media.is_primary,
                    frame=media.frame,
                ),
                display_delivery_state="ready" if grant else "unavailable",
                personal_media_state=personal_state,
                personal_media_summary=summary,
            )
            continue

        catalogue = catalogue_by_copy.get(item.id)
        if catalogue is not None:
            media, derivative = catalogue
            grant = grants.get(("catalogue", media.id, derivative.storage_key))
            zoom = grants.get(("catalogue", media.id, zoom_keys.get(media.id, "")))
            result[item.id] = OwnerImageProjectionResponse(
                catalogue_link_state=link_state,
                display_image=OwnerDisplayImageResponse(
                    source="catalogue",
                    media_id=media.id,
                    content_kind=cast(DisplayImageContentKind, media.content_kind),
                    url=grant.url if grant else None,
                    zoom_url=zoom.url if grant and zoom else None,
                    url_expires_at=grant.expires_at if grant else None,
                    media_type=derivative.media_type,
                    width=derivative.width,
                    height=derivative.height,
                    alt_text=item.name,
                    public_attribution=media.public_attribution,
                    attribution_required=media.attribution_required,
                    is_primary=None,
                ),
                display_delivery_state="ready" if grant else "unavailable",
                personal_media_state=personal_state,
                personal_media_summary=summary,
            )
            continue

        result[item.id] = OwnerImageProjectionResponse(
            catalogue_link_state=link_state,
            personal_media_state=personal_state,
            personal_media_summary=summary,
        )

    return result
