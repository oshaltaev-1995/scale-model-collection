"""Choose card and zoom assets from one already-authorized derivative set."""

from uuid import UUID

from scale_model_collection.catalogue_renditions import CatalogueZoomKeys, cached_derivative
from scale_model_collection.media_processing import ILLUSTRATION_BOUNDS
from scale_model_collection.models import CatalogueMedia, CatalogueMediaDerivative
from scale_model_collection.storage import ObjectStorage, StorageError


def display_derivative(
    media: CatalogueMedia,
    derivatives: list[CatalogueMediaDerivative],
    kind: str,
    zoom_keys: dict[UUID, str] | None,
) -> CatalogueMediaDerivative | None:
    """Keep the original kind for technical reads and non-generated photos.

    The display caller opts into paired reads by supplying a request-local map.
    Cached derivatives require an exact match to the currently authorized manifest.
    """
    if isinstance(zoom_keys, CatalogueZoomKeys) and zoom_keys.renditions:
        cached = cached_derivative(media, derivatives, kind, zoom_keys)
        if cached is not None:
            return cached
    available = {row.kind: row for row in derivatives}
    if (
        zoom_keys is None
        or media.content_kind != "prototype_illustration"
        or kind not in {"gallery", "detail"}
    ):
        return available.get(kind)
    card = available.get("gallery")
    if card is None:
        return available.get("thumbnail")
    max_width, max_height = ILLUSTRATION_BOUNDS["gallery"]
    if card.width > max_width or card.height > max_height:
        # Older publications have an unmarked, full-size detail. Keep them
        # visible at reduced size until the new pair has been reviewed.
        return available.get("thumbnail")
    if kind == "gallery":
        return card
    zoom = available.get("detail")
    max_width, max_height = ILLUSTRATION_BOUNDS["detail"]
    if (
        zoom is not None
        and card.width < zoom.width <= max_width
        and card.height < zoom.height <= max_height
        and zoom.storage_key != card.storage_key
    ):
        zoom_keys[media.id] = zoom.storage_key
    return card


async def optional_zoom_url(
    storage: ObjectStorage, key: str | None, expires_seconds: int
) -> str | None:
    if key is None:
        return None
    try:
        return (await storage.create_read_grant(key=key, expires_seconds=expires_seconds)).url
    except StorageError:
        # A failed enlargement must not hide an available card.
        return None
