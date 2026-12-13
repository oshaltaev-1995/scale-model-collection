"""Wishlist display labels follow the current Catalogue locale without rewriting private history."""

from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueSeries,
    User,
    WishlistItem,
)
from scale_model_collection.security import utcnow


async def _localized_catalogue(database: Database) -> dict[str, UUID]:
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Radon")
        maker.display_name_ru = "Радон"
        maker.display_name_en = "Radon models"
        series = await service.create_series(maker.id, "Original series")
        series.display_name_ru = "Наши Грузовики"
        series.display_name_en = "Our Trucks"
        item = await service.create_item(
            manufacturer_id=maker.id,
            series_id=series.id,
            name='GAZ-24-12 "Volga"',
            issue_number="12",
        )
        item.display_name_ru = "ГАЗ-24-12 «Волга»"
        item.display_name_en = "GAZ-24-12 Volga estate"
        return {"item": item.id, "maker": maker.id, "series": series.id}


@pytest.mark.integration
async def test_existing_wishlist_switches_locale_without_rewriting_snapshot_or_manual_text(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    ids = await _localized_catalogue(database)
    await _register_verify_login(client, database, settings, email="wishlist-labels@example.com")
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "wishlist-labels@example.com")
        )
        assert owner is not None
        linked = WishlistItem(
            user_id=owner.id,
            catalogue_item_id=ids["item"],
            name='GAZ-24-12 "Volga"',
            manufacturer="Radon",
            series="Legacy English series",
            notes="My private English note",
            desired_variant="My blue execution",
        )
        manual = WishlistItem(
            user_id=owner.id,
            name='GAZ-24-12 "Volga"',
            manufacturer="My personal maker text",
            series="My personal series text",
            notes="Keep my mixed RU/EN text: Волга",
        )
        session.add_all([linked, manual])
        await session.flush()
        linked_id, manual_id, before_updated = linked.id, manual.id, linked.updated_at

    for locale, expected in (
        ("ru", ("ГАЗ-24-12 «Волга»", "Радон", "Наши Грузовики")),
        ("en", ("GAZ-24-12 Volga estate", "Radon models", "Our Trucks")),
        ("ru", ("ГАЗ-24-12 «Волга»", "Радон", "Наши Грузовики")),
    ):
        page = await client.get("/api/v1/wishlist", headers={"X-OMA-Locale": locale})
        assert page.status_code == 200
        assert page.headers["cache-control"] == "private, no-store"
        linked_view = next(row for row in page.json()["items"] if row["id"] == str(linked_id))
        detail = await client.get(f"/api/v1/wishlist/{linked_id}", headers={"X-OMA-Locale": locale})
        assert detail.status_code == 200
        assert detail.headers["cache-control"] == "private, no-store"
        for view in (linked_view, detail.json()):
            assert (
                view["catalogue_display_name"],
                view["catalogue_manufacturer"],
                view["catalogue_series"],
            ) == expected
            assert view["name"] == 'GAZ-24-12 "Volga"'
            assert view["manufacturer"] == "Radon"
            assert view["series"] == "Legacy English series"
            assert view["notes"] == "My private English note"
            assert view["desired_variant"] == "My blue execution"
        manual_view = next(row for row in page.json()["items"] if row["id"] == str(manual_id))
        assert manual_view["name"] == 'GAZ-24-12 "Volga"'
        assert manual_view["manufacturer"] == "My personal maker text"
        assert manual_view["series"] == "My personal series text"
        assert manual_view["notes"] == "Keep my mixed RU/EN text: Волга"
        assert manual_view["catalogue_item_id"] is None
        assert all(
            manual_view[field] is None
            for field in ("catalogue_display_name", "catalogue_manufacturer", "catalogue_series")
        )

    async with database.sessions() as session:
        stored = await session.get(WishlistItem, linked_id)
        assert stored is not None
        assert (stored.name, stored.manufacturer, stored.series, stored.updated_at) == (
            'GAZ-24-12 "Volga"',
            "Radon",
            "Legacy English series",
            before_updated,
        )


@pytest.mark.integration
@pytest.mark.parametrize("locale,preference", [("ru", "en"), ("en", "ru")])
async def test_add_uses_requested_locale_and_repeat_does_not_rewrite_the_saved_snapshot(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
    locale: str,
    preference: str,
) -> None:
    client, database, settings = catalogue_context
    ids = await _localized_catalogue(database)
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-add-locale@example.com"
    )
    async with database.sessions.begin() as session:
        user = await session.scalar(
            select(User).where(User.email == "wishlist-add-locale@example.com")
        )
        assert user is not None
        user.preferred_locale = preference
    expected = (
        ("ГАЗ-24-12 «Волга»", "Радон", "Наши Грузовики")
        if locale == "ru"
        else ("GAZ-24-12 Volga estate", "Radon models", "Our Trucks")
    )
    added = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['item']}",
        headers={**headers, "X-OMA-Locale": locale},
        json={"priority": "high", "notes": "Keep this private note"},
    )
    assert added.status_code == 200
    first = added.json()
    assert (first["name"], first["manufacturer"], first["series"]) == expected
    assert (
        first["catalogue_display_name"],
        first["catalogue_manufacturer"],
        first["catalogue_series"],
    ) == expected
    repeated = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['item']}",
        headers={**headers, "X-OMA-Locale": preference},
        json={"priority": "low", "notes": "Do not replace an existing private note"},
    )
    assert repeated.status_code == 200
    again = repeated.json()
    assert again["id"] == first["id"]
    assert (again["name"], again["manufacturer"], again["series"]) == expected
    assert again["notes"] == "Keep this private note"
    assert again["priority"] == "high"
    assert again["updated_at"] == first["updated_at"]
    assert again["catalogue_display_name"] != first["catalogue_display_name"]
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(WishlistItem)) == 1
    # An invalid/absent header follows the authenticated preference, never a guessed language.
    fallback = await client.get(
        f"/api/v1/wishlist/{first['id']}", headers={"X-OMA-Locale": "unsupported"}
    )
    assert fallback.json()["catalogue_display_name"] == again["catalogue_display_name"]


@pytest.mark.integration
@pytest.mark.parametrize("unavailable", ["item", "maker", "merged", "series"])
async def test_nonpublic_catalogue_labels_fall_back_to_retained_private_snapshots(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
    unavailable: str,
) -> None:
    client, database, settings = catalogue_context
    ids = await _localized_catalogue(database)
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-unavailable@example.com"
    )
    added = await client.put(f"/api/v1/wishlist/catalogue/{ids['item']}", headers=headers, json={})
    wishlist_id = added.json()["id"]
    async with database.sessions.begin() as session:
        if unavailable == "merged":
            item = await session.get(CatalogueItem, ids["item"])
            survivor = await CatalogueMutationService(session).create_item(
                manufacturer_id=ids["maker"], name="Surviving identity"
            )
            assert item is not None
            item.merged_into_id, item.merged_at = survivor.id, utcnow()
        else:
            model = {
                "item": CatalogueItem,
                "maker": CatalogueManufacturer,
                "series": CatalogueSeries,
            }[unavailable]
            entity = await session.get(model, ids[unavailable])
            assert entity is not None
            entity.editorial_state = "archived"
            entity.display_name_ru = "Unpublished editorial label"
    for path in ("/api/v1/wishlist", f"/api/v1/wishlist/{wishlist_id}"):
        response = await client.get(path, headers={"X-OMA-Locale": "ru"})
        assert response.status_code == 200
        row = response.json()["items"][0] if path.endswith("wishlist") else response.json()
        assert row["name"] == added.json()["name"]
        assert row["manufacturer"] == added.json()["manufacturer"]
        assert row["series"] == added.json()["series"]
        assert "Unpublished editorial label" not in response.text
        if unavailable == "series":
            assert row["catalogue_display_name"] == "ГАЗ-24-12 «Волга»"
            assert row["catalogue_manufacturer"] == "Радон"
        else:
            assert row["catalogue_display_name"] is None
            assert row["catalogue_manufacturer"] is None
            if "catalogue_preview" in row:
                assert row["catalogue_preview"] is None
        assert row["catalogue_series"] is None


@pytest.mark.integration
async def test_missing_translations_use_the_same_catalogue_fallback_without_changing_user_text(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    ids = await _localized_catalogue(database)
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-fallback@example.com"
    )
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, ids["item"])
        maker = await session.get(CatalogueManufacturer, ids["maker"])
        series = await session.get(CatalogueSeries, ids["series"])
        assert item is not None and maker is not None and series is not None
        for entity in (item, maker, series):
            entity.display_name_en = None
            entity.display_name_ru = None
        item.normalized_display_name_ru = None
    added = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['item']}",
        headers={**headers, "X-OMA-Locale": "ru"},
        json={},
    )
    assert added.status_code == 200
    assert added.json()["catalogue_display_name"] == 'ГАЗ-24-12 "Волга"'
    assert added.json()["catalogue_manufacturer"] == "Radon"
    assert added.json()["catalogue_series"] == "Original series"
    detail = await client.get(
        f"/api/v1/wishlist/{added.json()['id']}", headers={"X-OMA-Locale": "en"}
    )
    assert detail.json()["catalogue_display_name"] == 'GAZ-24-12 "Volga"'
    assert detail.json()["name"] == added.json()["name"]


@pytest.mark.integration
async def test_localized_wishlist_detail_and_list_remain_tenant_scoped(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    ids = await _localized_catalogue(database)
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-owner@example.com"
    )
    added = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['item']}",
        headers=headers,
        json={"notes": "Owner private note"},
    )
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url="http://testserver",
    ) as other:
        assert (
            await other.get(
                f"/api/v1/wishlist/{added.json()['id']}", headers={"X-OMA-Locale": "ru"}
            )
        ).status_code == 401
        other_headers = await _register_verify_login(
            other, database, settings, email="wishlist-other@example.com"
        )
        forbidden = await other.get(
            f"/api/v1/wishlist/{added.json()['id']}", headers={"X-OMA-Locale": "ru"}
        )
        assert forbidden.status_code == 404
        assert "Owner private note" not in forbidden.text
        page = await other.get("/api/v1/wishlist", headers={"X-OMA-Locale": "ru"})
        assert page.json()["total"] == 0
        own = await other.put(
            f"/api/v1/wishlist/catalogue/{ids['item']}",
            headers={**other_headers, "X-OMA-Locale": "ru"},
            json={"notes": "Other note"},
        )
        assert own.status_code == 200
        assert own.json()["id"] != added.json()["id"]
        assert own.json()["catalogue_display_name"] == "ГАЗ-24-12 «Волга»"
        assert own.json()["notes"] == "Other note"


@pytest.mark.integration
@pytest.mark.parametrize("locale", ["ru", "en"])
async def test_long_generated_taxonomy_snapshots_are_bounded_but_display_labels_stay_complete(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
    locale: str,
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-long-labels@example.com"
    )
    maker_source, series_source = "M" * 200, "S" * 200
    maker_ru, series_ru = "П" * 200, "С" * 200
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer(maker_source)
        maker.display_name_ru = maker_ru
        series = await service.create_series(maker.id, series_source)
        series.display_name_ru = series_ru
        item = await service.create_item(
            manufacturer_id=maker.id, series_id=series.id, name="Long taxonomy model"
        )
        item_id = item.id
    response = await client.put(
        f"/api/v1/wishlist/catalogue/{item_id}",
        headers={**headers, "X-OMA-Locale": locale},
        json={},
    )
    assert response.status_code == 200
    first = response.json()
    expected_maker, expected_series = (
        (maker_ru, series_ru) if locale == "ru" else (maker_source, series_source)
    )
    assert first["catalogue_manufacturer"] == expected_maker
    assert first["catalogue_series"] == expected_series
    assert first["manufacturer"] == expected_maker[:159] + "…"
    assert first["series"] == expected_series[:159] + "…"
    assert len(first["manufacturer"]) == len(first["series"]) == 160
    repeated = await client.put(
        f"/api/v1/wishlist/catalogue/{item_id}",
        headers={**headers, "X-OMA-Locale": "en" if locale == "ru" else "ru"},
        json={},
    )
    assert repeated.status_code == 200
    assert repeated.json()["id"] == first["id"]
    assert repeated.json()["manufacturer"] == first["manufacturer"]
    assert repeated.json()["series"] == first["series"]
    assert repeated.json()["updated_at"] == first["updated_at"]
    detail = await client.get(f"/api/v1/wishlist/{first['id']}", headers={"X-OMA-Locale": locale})
    assert detail.json()["catalogue_manufacturer"] == expected_maker
    assert detail.json()["catalogue_series"] == expected_series
    async with database.sessions() as session:
        stored = await session.get(WishlistItem, UUID(first["id"]))
        assert stored is not None
        assert stored.manufacturer == first["manufacturer"]
        assert stored.series == first["series"]
        assert await session.scalar(select(func.count()).select_from(WishlistItem)) == 1
