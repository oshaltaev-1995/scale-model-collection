"""Checked catalogue display rendition cache and storage isolation."""

import hashlib
import json
from uuid import uuid4

import pytest
from pydantic import SecretStr

from scale_model_collection.catalogue_display_images import display_derivative
from scale_model_collection.catalogue_media_review import _derivative_manifest_fingerprint
from scale_model_collection.catalogue_renditions import CatalogueZoomKeys, load_renditions
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.media_processing import illustration_processing_spec
from scale_model_collection.models import CatalogueMedia, CatalogueMediaDerivative
from scale_model_collection.storage import ObjectMetadata, S3ObjectStorage, StorageNotFound

PREFIX = "catalogue-media/renditions/v1"


def _encode(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Store(S3ObjectStorage):
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.reads: list[str] = []
        self.missing = False

    async def head(self, *, key: str) -> ObjectMetadata:
        self.reads.append(key)
        if self.missing:
            raise StorageNotFound("no cache")
        return ObjectMetadata(len(self.body), "application/json")

    async def get(self, *, key: str) -> bytes:
        self.reads.append(key)
        return self.body


def _legacy() -> tuple[CatalogueMedia, list[CatalogueMediaDerivative], bytes]:
    media = CatalogueMedia(
        id=uuid4(),
        content_kind="prototype_illustration",
        processing_status="approved",
        content_sha256=b"a" * 32,
        review_fingerprint=b"b" * 32,
    )
    derivatives = [
        CatalogueMediaDerivative(
            id=uuid4(),
            catalogue_media_id=media.id,
            kind=kind,
            storage_key=kind,
            media_type="image/webp",
            width=w,
            height=h,
            byte_size=w,
        )
        for kind, w, h in [("thumbnail", 320, 213), ("gallery", 960, 640), ("detail", 1536, 1024)]
    ]
    reference = _digest(
        b"oma-rendition-v1\0"
        + media.id.bytes
        + b"a" * 32
        + b"b" * 32
        + _derivative_manifest_fingerprint(derivatives)
    )
    body = _encode(
        {
            "version": 1,
            "profile": _digest(_encode(illustration_processing_spec())),
            "entries": {
                reference: [
                    ["c" * 64, 320, 213, 50],
                    ["d" * 64, 900, 600, 100],
                    ["e" * 64, 1200, 800, 150],
                ]
            },
        }
    )
    return media, derivatives, body


async def test_cache_activates_once_per_storage_and_only_for_display() -> None:
    media, ds, body = _legacy()
    storage = Store(body)
    pin = _digest(body)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://localhost/unused_test"),
        catalogue_renditions_sha256=pin,
        s3_manage_bucket=False,
    )
    app = create_app(settings=settings, storage=storage)
    async with app.router.lifespan_context(app):
        for kind in ("thumbnail", "gallery", "detail"):
            keys = CatalogueZoomKeys(storage)
            card = display_derivative(media, ds, kind, keys)
            assert card is not None
            if kind == "thumbnail":
                assert card.storage_key == f"{PREFIX}/thumbnail/{'c' * 64}.webp"
            else:
                assert card.storage_key == f"{PREFIX}/gallery/{'d' * 64}.webp"
                assert (card.width, card.height) == (900, 600)
            if kind == "detail":
                assert keys == {media.id: f"{PREFIX}/detail/{'e' * 64}.webp"}
            else:
                assert not keys
        assert storage.reads == [f"{PREFIX}/index/{pin}.json"] * 2
        assert [d.storage_key for d in ds] == ["thumbnail", "gallery", "detail"]
        assert display_derivative(media, ds, "detail", None) is ds[2]
        assert display_derivative(media, ds, "detail", CatalogueZoomKeys(Store(body))) is ds[0]
        media.content_kind = "photograph"
        assert display_derivative(media, ds, "detail", CatalogueZoomKeys(storage)) is ds[2]


@pytest.mark.parametrize("change", ["media", "source", "review", "manifest", "status", "missing"])
async def test_new_or_changed_approval_never_reuses_previous_renditions(change: str) -> None:
    media, ds, body = _legacy()
    storage = Store(body)
    storage.catalogue_renditions = await load_renditions(storage, _digest(body))
    if change == "media":
        media.id = uuid4()
        for d in ds:
            d.catalogue_media_id = media.id
    if change == "source":
        media.content_sha256 = b"f" * 32
    if change == "review":
        media.review_fingerprint = b"g" * 32
    if change == "manifest":
        ds[0].byte_size += 1
    if change == "status":
        media.processing_status = "withdrawn"
    if change == "missing":
        ds.pop()
    keys = CatalogueZoomKeys(storage)
    assert display_derivative(media, ds, "detail", keys) is ds[0]
    assert not keys


async def test_absent_untrusted_or_invalid_index_never_authorizes_paths() -> None:
    _, _, body = _legacy()
    storage = Store(body)
    assert await load_renditions(storage, "") is None
    assert await load_renditions(storage, "../../private") is None
    assert not storage.reads
    assert await load_renditions(storage, "f" * 64) is None
    storage.missing = True
    assert await load_renditions(storage, _digest(body)) is None
    for bad in [
        b"{",
        b"[]",
        body.replace(b"d" * 64, b"private/original"),
        body.replace(b"900,600", b"960,640"),
        body.replace(b"1200,800", b"1536,1024"),
        body.replace(b"e" * 64, b"d" * 64),
        body.replace(_digest(_encode(illustration_processing_spec())).encode(), b"1" * 64),
    ]:
        assert await load_renditions(Store(bad), _digest(bad)) is None
