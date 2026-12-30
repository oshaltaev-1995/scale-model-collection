"""Optional, digest-pinned WebP cache for unchanged, reviewed catalogue illustrations."""

import asyncio
import hashlib
import json
import re
from dataclasses import dataclass
from uuid import UUID

from scale_model_collection.media_processing import (
    ILLUSTRATION_BOUNDS,
    illustration_processing_spec,
)
from scale_model_collection.models import CatalogueMedia, CatalogueMediaDerivative
from scale_model_collection.storage import ObjectStorage, S3ObjectStorage, StorageError

_PREFIX = "catalogue-media/renditions/v1"
_KINDS = ("thumbnail", "gallery", "detail")
_DIGEST = re.compile("[0-9a-f]{64}")
_INDEX_LIMIT = 16 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class _Asset:
    key: str
    width: int
    height: int
    size: int


type RenditionIndex = dict[str, dict[str, _Asset]]


class CatalogueZoomKeys(dict[UUID, str]):
    """Per-request zoom URLs are derived only from this storage instance's verified index."""

    def __init__(self, storage: ObjectStorage) -> None:
        super().__init__()
        self.renditions = (
            storage.catalogue_renditions if isinstance(storage, S3ObjectStorage) else None
        )


def _parse_index(body: bytes, pin: str) -> RenditionIndex:
    if hashlib.sha256(body).hexdigest() != pin:
        raise ValueError("unverified rendition index")
    data = json.loads(body)
    profile = json.dumps(
        illustration_processing_spec(), separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()
    if (
        not isinstance(data, dict)
        or data.get("version") != 1
        or data.get("profile") != hashlib.sha256(profile).hexdigest()
        or not isinstance(data.get("entries"), dict)
        or not data["entries"]
    ):
        raise ValueError("incompatible rendition index")
    index: RenditionIndex = {}
    for reference, assets in data["entries"].items():
        if not _DIGEST.fullmatch(reference) or not isinstance(assets, list):
            raise ValueError("invalid illustration reference")
        group: dict[str, _Asset] = {}
        for kind, asset in zip(_KINDS, assets, strict=True):
            if not isinstance(asset, list):
                raise ValueError("invalid rendition")
            checksum, width, height, size = asset
            w, h = ILLUSTRATION_BOUNDS[kind]
            if (
                not isinstance(checksum, str)
                or not _DIGEST.fullmatch(checksum)
                or not all(type(v) is int and v > 0 for v in (width, height, size))
                or width > w
                or height > h
            ):
                raise ValueError("invalid rendition facts")
            # The index cannot supply arbitrary paths, URLs or original/private media keys.
            group[kind] = _Asset(f"{_PREFIX}/{kind}/{checksum}.webp", width, height, size)
        if assets[1][0] == assets[2][0]:
            raise ValueError("missing distinct enlargement")
        index[reference] = group
    return index


async def load_renditions(storage: ObjectStorage, pin: str) -> RenditionIndex | None:
    """Load once at startup. A missing or incompatible cache leaves normal reads intact."""
    if not _DIGEST.fullmatch(pin):
        return None
    key = f"{_PREFIX}/index/{pin}.json"
    try:
        async with asyncio.timeout(5):
            metadata = await storage.head(key=key)
            if not 0 < metadata.byte_size < _INDEX_LIMIT:
                return None
            body = await storage.get(key=key)
            if len(body) != metadata.byte_size:
                return None
            return _parse_index(body, pin)
    except StorageError, OSError, ValueError, RecursionError:
        return None


def cached_derivative(
    media: CatalogueMedia,
    derivatives: list[CatalogueMediaDerivative],
    kind: str,
    zoom_keys: CatalogueZoomKeys,
) -> CatalogueMediaDerivative | None:
    """Bind the cache hit to exactly the live media, review and derivative manifest."""
    from scale_model_collection.catalogue_media_review import _derivative_manifest_fingerprint

    if (
        not zoom_keys.renditions
        or media.content_kind != "prototype_illustration"
        or media.processing_status != "approved"
        or not media.content_sha256
        or not media.review_fingerprint
        or kind not in _KINDS
        or len(derivatives) != 3
        or {row.kind for row in derivatives} != set(_KINDS)
        or any(row.catalogue_media_id != media.id for row in derivatives)
    ):
        return None
    reference = hashlib.sha256(
        b"oma-rendition-v1\0"
        + media.id.bytes
        + media.content_sha256
        + media.review_fingerprint
        + _derivative_manifest_fingerprint(derivatives)
    ).hexdigest()
    group = zoom_keys.renditions.get(reference)
    if group is None:
        return None
    shown = "thumbnail" if kind == "thumbnail" else "gallery"
    card = group[shown]
    detail = group["detail"]
    if kind == "detail" and card.width < detail.width and card.height < detail.height:
        zoom_keys[media.id] = detail.key
    # Return a transient projection. Never mutate the reviewed SQLAlchemy rows.
    return CatalogueMediaDerivative(
        catalogue_media_id=media.id,
        kind=shown,
        storage_key=card.key,
        media_type="image/webp",
        width=card.width,
        height=card.height,
        byte_size=card.size,
    )
