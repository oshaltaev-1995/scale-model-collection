"""Discovery ranking and public/viewer boundaries against real PostgreSQL.

Media approval/grants are deterministic provider fixtures here; the existing media suite
separately exercises actual review and storage eligibility.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue import _seed_catalogue
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.api import catalogue as api
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueItem, CatalogueManufacturer, User, WishlistItem

pytest_plugins = ("tests.integration.test_catalogue",)


@pytest.mark.integration
async def test_discovery_fills_twenty_two_eligible_images_and_stops_at_the_cap(
    catalogue_context: tuple[AsyncClient, Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, database, _settings = catalogue_context
    ordered = tuple(uuid4() for _ in range(26))
    async with database.sessions.begin() as session:
        maker = CatalogueManufacturer(
            id=uuid4(),
            name="Editorial maker",
            normalized_name="editorial maker",
            editorial_state="published",
        )
        session.add(maker)
        await session.flush()
        session.add_all(
            CatalogueItem(
                id=item_id,
                manufacturer_id=maker.id,
                name=f"Model {index}",
                normalized_name=f"model {index}",
                editorial_state="draft" if index == 0 else "published",
            )
            for index, item_id in enumerate(ordered)
        )
    monkeypatch.setattr(api, "CURATED_MODEL_IDS", ordered)

    async def approved(_session: object, item_ids: list[UUID], **_kwargs: object) -> dict:
        return {item_id: True for item_id in item_ids if item_id != ordered[1]}

    async def images(
        _session: object, _storage: object, _settings: object, rows: list, **_kw: object
    ) -> dict:
        return {
            item.id: api.CataloguePrimaryImageResponse(
                media_id=item.id,
                url=f"https://media.test/{item.id}",
                url_expires_at=datetime.now(UTC) + timedelta(minutes=1),
                media_type="image/webp",
                width=960,
                height=640,
                view_type="front",
                content_kind="prototype_illustration",
                prototype_granularity=None,
                alt_text=item.name,
                attribution_required=False,
                public_attribution=None,
            )
            for item, _maker in rows
            if item.id != ordered[2]
        }

    monkeypatch.setattr(api, "approved_primary_rows", approved)
    monkeypatch.setattr(api, "primary_image_projections", images)
    response = await client.get("/api/v1/catalogue/discovery")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["selection"] == "curated"
    assert [row["id"] for row in body["popular_models"]] == [str(value) for value in ordered[3:25]]
    assert len(body["popular_models"]) == 22
    assert all(row["primary_image"] for row in body["popular_models"])
    assert all(row["wishlist_item_id"] is None for row in body["popular_models"])
    assert "favourites_count" not in response.text


@pytest.mark.integration
async def test_discovery_uses_active_favourites_and_preserves_viewer_privacy(
    catalogue_context: tuple[AsyncClient, Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    ordered = (ids["issue"], ids["truck"], ids["article"])
    monkeypatch.setattr(api, "CURATED_MODEL_IDS", ordered)
    eligible = set(ordered)

    async def approved(_session: object, item_ids: list[UUID], **_kwargs: object) -> dict:
        return {item_id: True for item_id in item_ids if item_id in eligible}

    async def images(
        _session: object, _storage: object, _settings: object, rows: list, **_kw: object
    ) -> dict:
        return {
            item.id: api.CataloguePrimaryImageResponse(
                media_id=item.id,
                url=f"https://media.test/{item.id}",
                url_expires_at=datetime.now(UTC) + timedelta(minutes=1),
                media_type="image/webp",
                width=600,
                height=400,
                view_type="front",
                content_kind="generated_illustration",
                prototype_granularity=None,
                alt_text=item.name,
                attribution_required=False,
                public_attribution=None,
            )
            for item, _maker in rows
            if item.id in eligible
        }

    monkeypatch.setattr(api, "approved_primary_rows", approved)
    monkeypatch.setattr(api, "primary_image_projections", images)
    await _register_verify_login(client, database, settings, email="discovery-disabled@example.com")
    client.cookies.clear()
    await _register_verify_login(client, database, settings, email="discovery-active@example.com")
    async with database.sessions.begin() as session:
        users = {u.email: u for u in await session.scalars(select(User))}
        active = users["discovery-active@example.com"]
        disabled = users["discovery-disabled@example.com"]
        disabled.status = "disabled"
        active.wishlist_visibility = "public"
        disabled.wishlist_visibility = "public"
        favourite = WishlistItem(
            user_id=active.id,
            name="private note name",
            catalogue_item_id=ids["article"],
            notes="never public",
        )
        session.add_all(
            [
                favourite,
                WishlistItem(user_id=disabled.id, name="disabled", catalogue_item_id=ids["truck"]),
                WishlistItem(
                    user_id=active.id,
                    name="fulfilled",
                    catalogue_item_id=ids["issue"],
                    fulfilled_at=datetime.now(UTC),
                ),
            ]
        )
        await session.flush()
        favourite_id = favourite.id
    own = await client.get("/api/v1/catalogue/discovery")
    own_row = next(row for row in own.json()["popular_models"] if row["id"] == str(ids["article"]))
    assert own_row["wishlist_item_id"] == str(favourite_id)
    assert own_row["wishlist_state"] == "active"
    client.cookies.clear()
    first = await client.get("/api/v1/catalogue/discovery", headers={"X-Oma-Locale": "ru"})
    assert first.status_code == 200, first.text
    assert first.headers["cache-control"] == "private, no-store"
    body = first.json()
    assert body["selection"] == "mixed"
    assert [row["id"] for row in body["popular_models"]] == [
        str(ids["article"]),
        str(ids["issue"]),
        str(ids["truck"]),
    ]
    assert all(
        row["wishlist_item_id"] is None and row["wishlist_state"] is None and not row["owned"]
        for row in body["popular_models"]
    )
    assert "never public" not in first.text and "private note name" not in first.text
    assert "favourites_count" not in first.text and "user_id" not in first.text
    async with database.sessions.begin() as session:
        private_user = await session.scalar(
            select(User).where(User.email == "discovery-active@example.com")
        )
        assert private_user is not None
        private_user.deleted_at = datetime.now(UTC)
    erased = await client.get("/api/v1/catalogue/discovery")
    assert erased.json()["selection"] == "curated"
    async with database.sessions.begin() as session:
        private_user = await session.scalar(
            select(User).where(User.email == "discovery-active@example.com")
        )
        assert private_user is not None
        private_user.deleted_at = None
        private_user.wishlist_visibility = "private"
    private = await client.get("/api/v1/catalogue/discovery")
    assert private.json()["selection"] == "curated"
    assert [row["id"] for row in private.json()["popular_models"]] == [
        str(value) for value in ordered
    ]
    async with database.sessions.begin() as session:
        row = await session.get(WishlistItem, favourite_id)
        assert row is not None
        row.deleted_at = datetime.now(UTC)
        private_user = await session.scalar(
            select(User).where(User.email == "discovery-active@example.com")
        )
        assert private_user is not None
        private_user.wishlist_visibility = "public"
    deleted = await client.get("/api/v1/catalogue/discovery")
    assert deleted.json()["selection"] == "curated"
    assert [row["id"] for row in deleted.json()["popular_models"]] == [
        str(value) for value in ordered
    ]
    async with database.sessions.begin() as session:
        draft = await session.get(CatalogueItem, ids["truck"])
        assert draft is not None
        draft.editorial_state = "draft"
    eligible.remove(ids["article"])
    fallback = await client.get("/api/v1/catalogue/discovery")
    assert fallback.status_code == 200, fallback.text
    assert fallback.json()["selection"] == "curated"
    assert [row["id"] for row in fallback.json()["popular_models"]] == [str(ids["issue"])]


@pytest.mark.integration
async def test_discovery_includes_manufacturers_beyond_the_first_hundred(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _settings = catalogue_context
    maker_ids = []
    async with database.sessions.begin() as session:
        for index in range(101):
            maker_id = uuid4()
            maker_ids.append(maker_id)
            session.add(
                CatalogueManufacturer(
                    id=maker_id,
                    name=f"Maker {index:03}",
                    normalized_name=f"maker {index:03}",
                    editorial_state="published",
                )
            )
            await session.flush()
            session.add(
                CatalogueItem(
                    id=uuid4(),
                    manufacturer_id=maker_id,
                    name=f"Model {index:03}",
                    normalized_name=f"model {index:03}",
                    editorial_state="published",
                )
            )
    result = await client.get("/api/v1/catalogue/discovery")
    assert result.status_code == 200, result.text
    rows = result.json()["manufacturers"]
    assert len(rows) == 101
    assert {row["id"] for row in rows} == {str(value) for value in maker_ids}
    assert all(row["item_count"] == 1 for row in rows)
    assert result.json()["popular_models"] == []
