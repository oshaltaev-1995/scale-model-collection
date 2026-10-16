"""Fail-closed public Catalogue media cohort policy coverage."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest

from scale_model_collection.api import catalogue as catalogue_api
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    approved_primary_rows,
    public_catalogue_media_is_eligible,
)
from scale_model_collection.catalogue_public_media_registry import (
    PUBLIC_SARATOV_COHORT_VERSION,
    PUBLIC_SARATOV_MEDIA_CHECKSUMS,
)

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


async def test_public_projection_requires_both_selected_attempt_and_media_checksum() -> None:
    item_id, checksum = next(iter(PUBLIC_SARATOV_MEDIA_CHECKSUMS.items()))
    derivative = SimpleNamespace(kind="thumbnail")
    exact_media = SimpleNamespace(id=uuid4(), duplicate_of_id=None, content_sha256=checksum)
    wrong_media = SimpleNamespace(id=uuid4(), duplicate_of_id=None, content_sha256=b"x" * 32)

    exact = await approved_primary_rows(
        cast(
            Any,
            _Session(
                [(item_id, checksum, exact_media)],
                [(exact_media, derivative)],
            ),
        ),
        [item_id],
    )
    assert exact[item_id] == (exact_media, derivative)

    assert (
        await approved_primary_rows(
            cast(Any, _Session([(item_id, checksum, wrong_media)])),
            [item_id],
        )
        == {}
    )
    assert (
        await approved_primary_rows(
            cast(Any, _Session([(item_id, b"y" * 32, exact_media)])),
            [item_id],
        )
        == {}
    )


async def test_public_projection_follows_an_exact_duplicate_to_approved_canonical_media() -> None:
    item_id, checksum = next(iter(PUBLIC_SARATOV_MEDIA_CHECKSUMS.items()))
    canonical = SimpleNamespace(id=uuid4(), content_sha256=checksum)
    duplicate = SimpleNamespace(id=uuid4(), duplicate_of_id=canonical.id, content_sha256=checksum)
    derivative = SimpleNamespace(kind="thumbnail")

    projected = await approved_primary_rows(
        cast(
            Any,
            _Session(
                [(item_id, checksum, duplicate)],
                [(canonical, derivative)],
            ),
        ),
        [item_id],
    )

    assert projected[item_id] == (canonical, derivative)


async def test_catalogue_image_projection_requests_and_returns_the_selected_derivative(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item_id = uuid4()
    media_id = uuid4()
    item = SimpleNamespace(id=item_id, name="Москвич-412")
    maker = SimpleNamespace(name="Тантал")
    media = SimpleNamespace(
        id=media_id,
        media_type="front",
        content_kind="prototype_illustration",
        prototype_granularity="exact_modification",
        attribution_required=False,
        public_attribution=None,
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
    ) -> dict[object, tuple[object, object]]:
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
