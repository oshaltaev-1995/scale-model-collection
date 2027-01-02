"""Fail-closed public Catalogue media cohort policy coverage."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from scale_model_collection import personal_image_projection as owner_api
from scale_model_collection.api import catalogue as catalogue_api
from scale_model_collection.catalogue_display_images import display_derivative
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    approved_primary_rows,
    public_catalogue_media_is_eligible,
)
from scale_model_collection.catalogue_public_media_registry import (
    PUBLIC_SARATOV_COHORT_VERSION,
    PUBLIC_SARATOV_MEDIA_CHECKSUMS,
)
from scale_model_collection.models import CatalogueMedia, CatalogueMediaDerivative
from scale_model_collection.storage import ReadGrant, StorageNotFound

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json"


def test_public_catalogue_media_denies_unknown_items_even_with_a_series() -> None:
    assert PUBLIC_MEDIA_POLICY_VERSION == "complete-reviewed-series-v1"
    assert public_catalogue_media_is_eligible(catalogue_item_id=uuid4(), series_id=uuid4()) is False


def test_public_catalogue_media_without_series_is_never_eligible() -> None:
    assert public_catalogue_media_is_eligible(series_id=None) is False


def test_public_registry_exactly_matches_the_authorized_52_record_manifest() -> None:
    manifest = cast(dict[str, Any], json.loads(MANIFEST.read_bytes()))
    expected = {
        relationship["releases"][0]["catalogue_item_id"]: relationship["selected_asset"]["sha256"]
        for relationship in manifest["relationships"]
    }

    assert PUBLIC_SARATOV_COHORT_VERSION == manifest["schema_version"]
    assert manifest["publication_status"] == "public-cohort-authorized"
    assert len(expected) == len(PUBLIC_SARATOV_MEDIA_CHECKSUMS) == 52
    assert expected == {
        str(item_id): checksum.hex() for item_id, checksum in PUBLIC_SARATOV_MEDIA_CHECKSUMS.items()
    }
    assert all(
        public_catalogue_media_is_eligible(catalogue_item_id=item_id, series_id=None)
        for item_id in PUBLIC_SARATOV_MEDIA_CHECKSUMS
    )


class _Rows:
    def __init__(self, rows: list[tuple[object, ...]]) -> None:
        self._rows = rows

    def all(self) -> list[tuple[object, ...]]:
        return self._rows


class _Session:
    def __init__(self, *responses: list[tuple[object, ...]]) -> None:
        self._responses = list(responses)

    async def execute(self, _statement: object) -> _Rows:
        return _Rows(self._responses.pop(0))


async def test_public_projection_delegates_to_dynamic_cohort_publication_gate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id, checksum = next(iter(PUBLIC_SARATOV_MEDIA_CHECKSUMS.items()))
    derivative = SimpleNamespace(kind="thumbnail")
    exact_media = SimpleNamespace(id=uuid4(), duplicate_of_id=None, content_sha256=checksum)
    calls: list[tuple[list[object], str]] = []

    async def dynamic_gate(
        _session: object, item_ids: list[object], *, derivative_kind: str, zoom_keys
    ):
        assert zoom_keys is None
        calls.append((item_ids, derivative_kind))
        return {item_id: (exact_media, derivative)}

    monkeypatch.setattr(
        "scale_model_collection.catalogue_media_review.public_rows_from_cohort_publications",
        dynamic_gate,
    )
    exact = await approved_primary_rows(cast(Any, object()), [item_id])
    assert exact[item_id] == (exact_media, derivative)
    assert calls == [([item_id], "thumbnail")]


async def test_public_projection_is_fail_closed_without_an_active_dynamic_publication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id = next(iter(PUBLIC_SARATOV_MEDIA_CHECKSUMS))

    async def dynamic_gate(
        _session: object, _item_ids: list[object], *, derivative_kind: str, zoom_keys
    ):
        assert zoom_keys is None
        del derivative_kind
        return {}

    monkeypatch.setattr(
        "scale_model_collection.catalogue_media_review.public_rows_from_cohort_publications",
        dynamic_gate,
    )
    assert await approved_primary_rows(cast(Any, object()), [item_id]) == {}


async def test_catalogue_image_projection_requests_and_returns_the_selected_derivative(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id = uuid4()
    media_id = uuid4()
    item = SimpleNamespace(id=item_id, name="Москвич-412")
    maker = SimpleNamespace(name="Тантал", display_name_en="Tantal")
    media = SimpleNamespace(
        id=media_id,
        media_type="front",
        content_kind="prototype_illustration",
        prototype_granularity="exact_modification",
        attribution_required=True,
        public_attribution="Fixture Author — CC BY 4.0",
    )
    derivative = SimpleNamespace(
        storage_key="catalogue-media/derivatives/example/v1/gallery.webp",
        media_type="image/webp",
        width=960,
        height=640,
    )
    requested_kinds: list[str] = []

    async def approved_rows(
        _session: object,
        _item_ids: list[object],
        *,
        derivative_kind: str,
        zoom_keys: dict[UUID, str],
    ) -> dict[object, tuple[object, object]]:
        assert zoom_keys == {}
        requested_kinds.append(derivative_kind)
        return {item_id: (media, derivative)}

    class Storage:
        async def create_read_grant(self, *, key: str, expires_seconds: int) -> object:
            assert key.endswith("/gallery.webp")
            assert expires_seconds == 60
            return SimpleNamespace(
                url="https://media.example.test/gallery.webp",
                expires_at=datetime.now(UTC) + timedelta(seconds=60),
            )

    monkeypatch.setattr(catalogue_api, "approved_primary_rows", approved_rows)
    projected = await catalogue_api.primary_image_projections(
        cast(Any, object()),
        cast(Any, Storage()),
        cast(Any, SimpleNamespace(s3_read_grant_seconds=60)),
        [(item, maker)],
        derivative_kind="gallery",
    )

    assert requested_kinds == ["gallery"]
    assert projected[item_id].media_id == media_id
    assert (projected[item_id].width, projected[item_id].height) == (960, 640)
    assert projected[item_id].url == "https://media.example.test/gallery.webp"
    assert projected[item_id].alt_text.startswith("Tantal ")
    assert projected[item_id].attribution_required is True
    assert projected[item_id].public_attribution == "Fixture Author — CC BY 4.0"
    assert "storage_key" not in projected[item_id].model_dump()
    assert "zoom_url" not in projected[item_id].model_dump()


def _rendition(kind: str, width: int, height: int) -> CatalogueMediaDerivative:
    return CatalogueMediaDerivative(
        kind=kind, storage_key=kind, width=width, height=height, media_type="image/webp"
    )


def test_illustration_zoom_requires_a_bounded_reviewed_pair() -> None:
    image = CatalogueMedia(id=uuid4(), content_kind="prototype_illustration")
    thumb = _rendition("thumbnail", 320, 213)
    card = _rendition("gallery", 900, 600)
    zoom = _rendition("detail", 1200, 800)
    versions = [thumb, card, zoom]
    keys: dict[UUID, str] = {}
    assert display_derivative(image, versions, "thumbnail", keys) is thumb
    assert display_derivative(image, versions, "gallery", keys) is card
    assert display_derivative(image, versions, "detail", None) is zoom
    assert display_derivative(image, [thumb, zoom], "detail", keys) is thumb
    assert display_derivative(image, [thumb, card], "detail", keys) is card
    legacy_card = _rendition("gallery", 960, 640)
    for kind in ("gallery", "detail"):
        assert display_derivative(image, [thumb, legacy_card, zoom], kind, keys) is thumb
    for dimensions in [(1536, 1024), (1200, 801), (1201, 800), (900, 600)]:
        legacy = _rendition("detail", *dimensions)
        assert display_derivative(image, [card, legacy], "detail", keys) is card
    photo = CatalogueMedia(id=uuid4(), content_kind="photograph")
    assert display_derivative(photo, versions, "detail", keys) is zoom
    assert keys == {}
    assert display_derivative(image, versions, "detail", keys) is card
    assert keys == {image.id: zoom.storage_key}


@pytest.mark.parametrize("zoom_available", [True, False])
async def test_display_grants_keep_illustrations_and_own_photos_separate(
    monkeypatch: pytest.MonkeyPatch, zoom_available: bool
) -> None:
    item_id = uuid4()
    model = CatalogueMedia(
        id=uuid4(), content_kind="prototype_illustration", attribution_required=False
    )
    catalogue = SimpleNamespace(id=item_id, name="РАФ-2203 ГАИ")
    card = _rendition("gallery", 900, 600)
    zoom = _rendition("detail", 1200, 800)
    private = SimpleNamespace(id=uuid4(), name="Мой РАФ", catalogue_item_id=item_id)
    other_copy = SimpleNamespace(
        id=uuid4(), name="Дубль", catalogue_item_id=item_id, catalogue_selection=None
    )
    personal = SimpleNamespace(
        id=uuid4(),
        collection_item_id=private.id,
        processing_status="ready",
        is_primary=True,
        frame=None,
    )
    requests = []

    async def projection(_session, ids, *, derivative_kind, zoom_keys):
        assert ids == [item_id]
        selected = display_derivative(model, [card, zoom], derivative_kind, zoom_keys)
        return {item_id: (model, selected)}

    class Session(_Session):
        async def scalars(self, _query):
            return []

    class Storage:
        async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
            requests.append(key)
            if not zoom_available and key == "detail":
                raise StorageNotFound()
            return ReadGrant(
                url="signed/" + key,
                expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds),
            )

    monkeypatch.setattr(catalogue_api, "approved_primary_rows", projection)
    monkeypatch.setattr(owner_api, "approved_primary_rows", projection)
    session = cast(Any, Session([(personal, _rendition("personal", 1600, 1100))]))
    settings = cast(Any, SimpleNamespace(s3_read_grant_seconds=60))
    storage = cast(Any, Storage())
    primary = await catalogue_api.primary_image_projections(
        session,
        storage,
        settings,
        cast(Any, [(catalogue, SimpleNamespace(name="Радон", display_name_en=None))]),
        derivative_kind="detail",
    )
    expected = "signed/detail" if zoom_available else None
    assert primary[item_id].url == "signed/gallery"
    assert primary[item_id].zoom_url == expected
    assert (primary[item_id].width, primary[item_id].height) == (900, 600)
    assert sorted(requests) == ["detail", "gallery"]
    requests.clear()
    shelf = await owner_api.owner_image_projections(
        session,
        storage,
        settings,
        owner_user_id=uuid4(),
        items=cast(Any, [private, other_copy]),
        derivative_kind="detail",
    )
    own = shelf[private.id].display_image
    assert own and own.source == "personal" and own.url == "signed/personal"
    assert own.width == 1600 and "zoom_url" not in own.model_dump()
    fallback = shelf[other_copy.id].display_image
    assert fallback and fallback.source == "catalogue" and fallback.url == "signed/gallery"
    assert fallback.zoom_url == expected
    assert sorted(requests) == ["detail", "gallery", "personal"]


def test_localized_editorial_notes_preserve_original_and_unknown_credits() -> None:
    from scale_model_collection.catalogue_english_notes import catalogue_image_credit

    source = "В названии OMA указано «автокран». Фотогалерея SSM1488 называет AV-3 эвакуатором: на трёхосной Praga видны задняя подъёмная оснастка и стрела. Этот выпуск окрашен в хаки."
    english = catalogue_image_credit(source, "prototype_illustration", "en")
    assert english and english.startswith("OMA lists this model as a mobile crane.")
    assert "SSM1488" in english and "AV-3" in english
    assert catalogue_image_credit(source, "prototype_illustration", "ru") == source
    assert catalogue_image_credit(source, "photo", "en") == source
    updated = source + " © Author"
    assert catalogue_image_credit(updated, "prototype_illustration", "en") == updated
    assert catalogue_image_credit(None, "prototype_illustration", "en") is None
