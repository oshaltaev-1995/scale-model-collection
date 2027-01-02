"""PostgreSQL and API acceptance tests for Platform P3.1 Catalogue Foundation."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.api import catalogue as catalogue_api
from scale_model_collection.catalogue_brand_reconciliation import reconcile_catalogue_brands
from scale_model_collection.catalogue_content_revisions import publish_scope_revision
from scale_model_collection.catalogue_display_name_reconciliation import (
    reconcile_catalogue_display_names,
)
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
    PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    SARATOV_HISTORICAL_LINEAGE,
    SARATOV_HISTORICAL_LINEAGE_V1,
    saratov_description,
)
from scale_model_collection.catalogue_search_aliases import (
    CatalogueSearchAliasManifest,
    reconcile_catalogue_search_aliases,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
    CatalogueBrand,
    CatalogueContentRevision,
    CatalogueItem,
    CatalogueManufacturer,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueScale,
    CatalogueSeries,
    CollectionItem,
    ExportJob,
    LifecycleStatus,
    User,
    WishlistItem,
)
from scale_model_collection.portable_export import _snapshot

ORIGIN = "http://testserver"


@pytest.fixture
async def catalogue_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    database_url = isolated_database_url()
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE users, catalogue_presentation_groups, catalogue_manufacturers, catalogue_brands, "
                "catalogue_scales RESTART IDENTITY CASCADE"
            )
        )
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


async def _seed_catalogue(database: Database) -> dict[str, UUID]:
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        deagostini = await service.create_manufacturer("DeAgostini")
        nap = await service.create_manufacturer("Наш Автопром")
        brand = await service.create_brand("Москвич")
        series = await service.create_series(deagostini.id, "Автолегенды СССР")
        trucks = await service.create_series(deagostini.id, "Автолегенды СССР. Грузовики")
        scale = await service.create_scale(43)
        issue = await service.create_item(
            manufacturer_id=deagostini.id,
            brand_id=brand.id,
            series_id=series.id,
            scale_id=scale.id,
            name="Москвич-407",
            issue_number="1",
            prototype_model="407",
            colour_name="Красный",
        )
        truck = await service.create_item(
            manufacturer_id=deagostini.id,
            series_id=trucks.id,
            scale_id=scale.id,
            name="ЗИЛ-130",
            issue_number="1",
        )
        article = await service.create_item(
            manufacturer_id=nap.id,
            scale_id=scale.id,
            name="ГАЗ-21 Волга",
            article_number="NAP-GAZ21",
            prototype_model="ГАЗ-21",
        )
        await service.add_alias(issue.id, "Moskvich 407")
        return {
            "deagostini": deagostini.id,
            "nap": nap.id,
            "brand": brand.id,
            "series": series.id,
            "trucks": trucks.id,
            "scale": scale.id,
            "issue": issue.id,
            "truck": truck.id,
            "article": article.id,
        }


@pytest.mark.integration
async def test_catalogue_domain_constraints_support_publication_and_manufacturer_catalogues(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    _client, database, _settings = catalogue_context
    ids = await _seed_catalogue(database)

    async with database.sessions() as session:
        issue = await session.get(CatalogueItem, ids["issue"])
        article = await session.get(CatalogueItem, ids["article"])
        truck = await session.get(CatalogueItem, ids["truck"])
        assert issue is not None and issue.series_id == ids["series"] and issue.issue_number == "1"
        assert article is not None and article.series_id is None and article.issue_number is None
        assert article.article_number == "NAP-GAZ21"
        assert truck is not None and truck.issue_number == issue.issue_number
        for model in (
            CatalogueManufacturer,
            CatalogueBrand,
            CatalogueSeries,
            CatalogueScale,
            CatalogueItem,
            CatalogueAlias,
        ):
            assert "owner_user_id" not in inspect(model).columns

    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).create_manufacturer("  deagostini ")
    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).create_brand("МОСКВИЧ")
    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).create_scale(43)
    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).add_alias(ids["issue"], "  MOSKVICH 407 ")

    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        other = await service.create_manufacturer("IST Models")
        same_name_other_manufacturer = await service.create_series(other.id, "Автолегенды СССР")
        name_only_item = await service.create_item(
            manufacturer_id=other.id,
            name="Release with no Series, issue, or article",
        )
        assert same_name_other_manufacturer.manufacturer_id == other.id
        assert name_only_item.issue_number is None

    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).create_item(
                    manufacturer_id=ids["nap"],
                    series_id=ids["series"],
                    name="Wrong manufacturer Series",
                    issue_number="2",
                )

    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await CatalogueMutationService(session).create_item(
                    manufacturer_id=ids["deagostini"],
                    series_id=ids["series"],
                    name="Duplicate issue variant",
                    issue_number="1",
                )


@pytest.mark.integration
async def test_empty_explicit_placeholders_are_public_navigation_only(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    async with database.sessions() as session, session.begin():
        placeholder = await CatalogueMutationService(session).create_manufacturer("IST Models")
        placeholder.is_catalogue_placeholder = True
        placeholder_id = placeholder.id

    await _register_verify_login(client, database, settings, email="placeholder-reader@example.com")
    manufacturers = await client.get("/api/v1/catalogue/manufacturers")
    assert manufacturers.status_code == 200, manufacturers.text
    projected = next(
        row for row in manufacturers.json()["items"] if row["id"] == str(placeholder_id)
    )
    assert projected["item_count"] == 0
    assert projected["is_catalogue_placeholder"] is True

    detail = await client.get(f"/api/v1/catalogue/manufacturers/{placeholder_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["manufacturer"]["is_catalogue_placeholder"] is True
    assert detail.json()["item_count"] == 0

    groups = await client.get("/api/v1/catalogue/manufacturer-groups")
    assert groups.status_code == 200, groups.text
    deagostini = next(row for row in groups.json()["items"] if row["key"] == "deagostini")
    assert deagostini["landing_manufacturer_id"] == str(ids["deagostini"])

    items = await client.get(
        "/api/v1/catalogue/items", params={"manufacturer_id": str(placeholder_id)}
    )
    assert items.status_code == 200
    assert items.json()["total"] == 0


@pytest.mark.integration
async def test_public_catalogue_read_searches_translated_marque_outside_model_name(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Factory")
        marque = await service.create_brand("УАЗ")
        model = await service.create_item(manufacturer_id=maker.id, brand_id=marque.id, name="452В")
        model_id = model.id
    for query in ("УАЗ", "uaz"):
        response = await client.get("/api/v1/catalogue/items", params={"q": query})
        assert response.status_code == 200
        assert [row["id"] for row in response.json()["items"]] == [str(model_id)]


@pytest.mark.integration
async def test_public_catalogue_read_is_bounded_searchable_and_viewer_safe(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    guest_page = await client.get("/api/v1/catalogue/items")
    assert guest_page.status_code == 200, guest_page.text
    assert guest_page.json()["total"] == 3
    assert all(row["owned"] is False for row in guest_page.json()["items"])
    assert all(row["wishlist_state"] is None for row in guest_page.json()["items"])
    assert all(row["wishlist_item_id"] is None for row in guest_page.json()["items"])
    assert (
        await client.get("/api/v1/catalogue/items", params={"ownership": "owned"})
    ).status_code == 401
    guest_detail = await client.get(f"/api/v1/catalogue/items/{ids['issue']}")
    assert guest_detail.status_code == 200, guest_detail.text
    assert guest_detail.json()["owned"] is False
    assert guest_detail.json()["wishlist_state"] is None
    assert guest_detail.json()["wishlist_item_id"] is None
    forbidden_keys = {
        "owner_user_id",
        "purchase_price",
        "private_notes",
        "tags",
        "photos",
        "acquisition",
    }
    assert forbidden_keys.isdisjoint(guest_detail.json())

    client.cookies.set(settings.session_cookie_name, "expired-session-token")
    stale_session_page = await client.get("/api/v1/catalogue/items")
    stale_session_detail = await client.get(f"/api/v1/catalogue/items/{ids['issue']}")
    stale_session_provenance = await client.get(
        f"/api/v1/catalogue/items/{ids['issue']}/provenance"
    )
    assert stale_session_page.status_code == 200, stale_session_page.text
    assert stale_session_detail.status_code == 200, stale_session_detail.text
    assert stale_session_provenance.status_code == 200, stale_session_provenance.text
    assert stale_session_detail.json()["owned"] is False
    assert stale_session_detail.json()["wishlist_state"] is None
    assert stale_session_detail.json()["wishlist_item_id"] is None
    assert forbidden_keys.isdisjoint(stale_session_detail.json())
    client.cookies.delete(settings.session_cookie_name)

    for route in (
        "/api/v1/catalogue/brands",
        "/api/v1/catalogue/manufacturers",
        "/api/v1/catalogue/manufacturer-groups",
        "/api/v1/catalogue/series",
        "/api/v1/catalogue/scales",
        "/api/v1/catalogue/overview",
        f"/api/v1/catalogue/series/{ids['series']}",
        f"/api/v1/catalogue/items/{ids['issue']}/provenance",
    ):
        response = await client.get(route)
        assert response.status_code == 200, f"{route}: {response.text}"
    await _register_verify_login(client, database, settings, email="catalogue-reader@example.com")

    page = await client.get("/api/v1/catalogue/items", params={"page_size": 2})
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 2
    repeated_page = await client.get("/api/v1/catalogue/items", params={"page_size": 2})
    assert repeated_page.json()["items"] == page.json()["items"]
    assert (
        await client.get("/api/v1/catalogue/items", params={"page_size": 101})
    ).status_code == 422

    for query, expected_id in (
        ("Москвич-407", ids["issue"]),
        ("NAP-GAZ21", ids["article"]),
        ("Moskvich 407", ids["issue"]),
    ):
        found = await client.get("/api/v1/catalogue/items", params={"q": query})
        assert found.status_code == 200
        assert [row["id"] for row in found.json()["items"]] == [str(expected_id)]

    detail = await client.get(f"/api/v1/catalogue/items/{ids['issue']}")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["manufacturer"]["name"] == "DeAgostini"
    assert payload["series"]["name"] == "Автолегенды СССР"
    assert payload["aliases"] == ["Moskvich 407"]
    assert forbidden_keys.isdisjoint(payload)
    manufacturers = (await client.get("/api/v1/catalogue/manufacturers")).json()
    assert manufacturers == {"items": [], "page": 1, "page_size": 50, "total": 0}
    assert (await client.get("/api/v1/catalogue/brands")).json()["total"] == 1
    assert (await client.get("/api/v1/catalogue/series")).json()["total"] == 2
    assert (await client.get("/api/v1/catalogue/scales")).json()["total"] == 1
    assert (
        await client.get("/api/v1/catalogue/items", params={"series_id": str(ids["series"])})
    ).json()["total"] == 1
    assert (
        await client.get("/api/v1/catalogue/items", params={"brand_id": str(ids["brand"])})
    ).json()["total"] == 1
    assert (
        await client.get(
            "/api/v1/catalogue/items",
            params={
                "manufacturer_id": str(ids["deagostini"]),
                "brand_id": str(ids["brand"]),
                "series_id": str(ids["series"]),
            },
        )
    ).json()["total"] == 1
    assert (
        await client.get("/api/v1/catalogue/items", params={"scale_id": str(ids["scale"])})
    ).json()["total"] == 3
    assert (await client.get("/api/v1/catalogue/items", params={"sort": "newest"})).json()[
        "total"
    ] == 0


@pytest.mark.integration
async def test_owned_copies_are_exact_bounded_and_never_include_another_viewer(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    url = f"/api/v1/catalogue/items/{ids['issue']}/owned-copies"
    assert (await client.get(url)).status_code == 401
    foreign_headers = await _register_verify_login(
        client, database, settings, email="copies-foreign@example.com"
    )
    foreign_collection = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    assert (
        await client.post("/api/v1/auth/logout", headers=foreign_headers, json={})
    ).status_code == 200
    await _register_verify_login(client, database, settings, email="copies-owner@example.com")
    collection = (await client.get("/api/v1/collections")).json()[0]
    async with database.sessions() as session, session.begin():
        owner = await session.scalar(select(User).where(User.email == "copies-owner@example.com"))
        foreign = await session.scalar(
            select(User).where(User.email == "copies-foreign@example.com")
        )
        assert owner is not None and foreign is not None
        own_rows = [
            CollectionItem(
                owner_user_id=owner.id,
                collection_id=UUID(collection["id"]),
                catalogue_item_id=ids["issue"],
                name=f"Model {i}",
                holding_role="duplicate" if i % 2 else "collection",
            )
            for i in range(21)
        ]
        session.add_all(
            [
                *own_rows,
                CollectionItem(
                    owner_user_id=owner.id,
                    collection_id=UUID(collection["id"]),
                    catalogue_item_id=ids["truck"],
                    name="Another Catalogue model",
                ),
                CollectionItem(
                    owner_user_id=owner.id,
                    collection_id=UUID(collection["id"]),
                    catalogue_item_id=ids["issue"],
                    lifecycle_status=LifecycleStatus.SOLD,
                    name="Former copy",
                ),
                CollectionItem(
                    owner_user_id=foreign.id,
                    collection_id=foreign_collection,
                    catalogue_item_id=ids["issue"],
                    name="Foreign private copy",
                ),
                CollectionItem(
                    owner_user_id=foreign.id,
                    collection_id=foreign_collection,
                    catalogue_item_id=ids["article"],
                    name="Only in foreign collection",
                ),
            ]
        )
        await session.flush()
        expected = {str(row.id) for row in own_rows}
    for ownership, expected_total in (("owned", 2), ("missing", 1), ("missing_from_collection", 1)):
        for page in (1, 3):
            result = await client.get(
                "/api/v1/catalogue/items",
                params={"ownership": ownership, "page_size": 1, "page": page, "q": "1"},
            )
            assert result.status_code == 200
            assert result.json()["total"] == expected_total
            if page == 3:
                assert result.json()["items"] == []
            elif ownership != "owned":
                assert result.json()["items"][0]["id"] == str(ids["article"])
                assert result.json()["items"][0]["owned"] is False
    first = await client.get(url)
    second = await client.get(url, params={"page": 2})
    assert first.status_code == second.status_code == 200
    assert first.headers["cache-control"] == "private, no-store"
    assert first.json()["has_more"] is True
    assert second.json()["has_more"] is False
    rows = first.json()["items"] + second.json()["items"]
    assert len(first.json()["items"]) == 20 and len(second.json()["items"]) == 1
    assert {row["id"] for row in rows} == expected
    assert all(set(row) == {"id", "name", "collection_name", "created_at"} for row in rows)
    assert all(row["collection_name"] == collection["name"] for row in rows)
    timestamps = [datetime.fromisoformat(row["created_at"]) for row in rows]
    assert timestamps == sorted(timestamps, reverse=True)


@pytest.mark.integration
async def test_catalogue_only_wishlist_filters_before_pagination_with_legacy_and_owner_isolation(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    headers = await _register_verify_login(
        owner, database, settings, email="catalogue-filter-owner@example.com"
    )
    linked_ids: set[str] = set()
    for key in ("issue", "truck", "article"):
        response = await owner.put(
            f"/api/v1/wishlist/catalogue/{ids[key]}", headers=headers, json={}
        )
        assert response.status_code == 200
        linked_ids.add(response.json()["id"])
    manual_ids: list[str] = []
    # Newer manual rows fill the legacy first page: filtering after LIMIT would be wrong.
    for number in range(4):
        response = await owner.post(
            "/api/v1/wishlist", headers=headers, json={"name": f"Manual wish {number}"}
        )
        assert response.status_code == 201
        manual_ids.append(response.json()["id"])

    legacy = await owner.get("/api/v1/wishlist", params={"page_size": 2})
    explicit_false = await owner.get(
        "/api/v1/wishlist", params={"catalogue_only": "false", "page_size": 2}
    )
    assert legacy.status_code == explicit_false.status_code == 200
    assert legacy.json()["total"] == explicit_false.json()["total"] == 7
    assert all(row["catalogue_item_id"] is None for row in legacy.json()["items"])
    assert [row["id"] for row in legacy.json()["items"]] == [
        row["id"] for row in explicit_false.json()["items"]
    ]
    pages = [
        await owner.get(
            "/api/v1/wishlist",
            params={"catalogue_only": "true", "page_size": 2, "page": page},
        )
        for page in (1, 2)
    ]
    assert all(response.status_code == 200 for response in pages)
    assert [response.json()["total"] for response in pages] == [3, 3]
    assert [len(response.json()["items"]) for response in pages] == [2, 1]
    rows = [row for response in pages for row in response.json()["items"]]
    assert {row["id"] for row in rows} == linked_ids
    assert all(row["catalogue_item_id"] is not None for row in rows)
    assert all(response.headers["cache-control"] == "private, no-store" for response in pages)
    issue = next(row for row in rows if row["catalogue_item_id"] == str(ids["issue"]))
    assert issue["catalogue_preview"] == {"issue_number": "1", "image": None}

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url=ORIGIN,
    ) as other:
        assert (
            await other.get("/api/v1/wishlist", params={"catalogue_only": "true"})
        ).status_code == 401
        other_headers = await _register_verify_login(
            other, database, settings, email="catalogue-filter-other@example.com"
        )
        foreign = await other.put(
            f"/api/v1/wishlist/catalogue/{ids['issue']}", headers=other_headers, json={}
        )
        assert foreign.status_code == 200
        other_page = await other.get("/api/v1/wishlist", params={"catalogue_only": "true"})
        assert other_page.json()["total"] == 1
        assert [row["id"] for row in other_page.json()["items"]] == [foreign.json()["id"]]
        own_page = await owner.get("/api/v1/wishlist", params={"catalogue_only": "true"})
        assert own_page.json()["total"] == 3
        assert {row["id"] for row in own_page.json()["items"]} == linked_ids

    assert (
        await owner.post(f"/api/v1/wishlist/{issue['id']}/dismiss", headers=headers, json={})
    ).status_code == 200
    assert (
        await owner.post(f"/api/v1/wishlist/{manual_ids[0]}/dismiss", headers=headers, json={})
    ).status_code == 200
    active = await owner.get("/api/v1/wishlist", params={"catalogue_only": "true"})
    dismissed = await owner.get(
        "/api/v1/wishlist", params={"catalogue_only": "true", "state": "dismissed"}
    )
    legacy_dismissed = await owner.get("/api/v1/wishlist", params={"state": "dismissed"})
    assert active.json()["total"] == 2
    assert dismissed.json()["total"] == 1
    assert legacy_dismissed.json()["total"] == 2
    assert [row["id"] for row in dismissed.json()["items"]] == [issue["id"]]


@pytest.mark.integration
async def test_catalogue_wishlist_is_exact_idempotent_and_supports_both_conversion_modes(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    headers = await _register_verify_login(
        client, database, settings, email="catalogue-wishlist@example.com"
    )
    default_collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]

    first = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['issue']}",
        headers=headers,
        json={"priority": "high", "notes": "exact catalogue release"},
    )
    repeated = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['issue']}",
        headers=headers,
        json={"priority": "normal"},
    )
    assert first.status_code == repeated.status_code == 200
    assert first.json()["id"] == repeated.json()["id"]
    assert first.json()["catalogue_item_id"] == str(ids["issue"])
    assert first.json()["series"] == "Автолегенды СССР"
    assert first.json()["notes"] == repeated.json()["notes"] == "exact catalogue release"

    detail = await client.get(f"/api/v1/catalogue/items/{ids['issue']}")
    assert detail.json()["wishlist_state"] == "active"
    assert detail.json()["wishlist_item_id"] == first.json()["id"]
    assert (
        await client.patch(
            f"/api/v1/wishlist/{first.json()['id']}",
            headers=headers,
            json={"name": "identity drift"},
        )
    ).status_code == 409
    updated = await client.patch(
        f"/api/v1/wishlist/{first.json()['id']}",
        headers=headers,
        json={"notes": "private note remains editable"},
    )
    assert updated.status_code == 200

    converted = await client.post(
        f"/api/v1/wishlist/{first.json()['id']}/convert", headers=headers, json={}
    )
    assert converted.status_code == 200
    assert converted.json()["collection_item"]["catalogue_item_id"] == str(ids["issue"])

    second_wish = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['article']}", headers=headers, json={}
    )
    existing = await client.post(
        f"/api/v1/collections/{default_collection_id}/items",
        headers=headers,
        json={"name": "Already owned physical model"},
    )
    former = await client.post(
        f"/api/v1/collections/{default_collection_id}/items",
        headers=headers,
        json={"name": "Former physical model"},
    )
    async with database.sessions() as session, session.begin():
        former_row = await session.get(CollectionItem, UUID(former.json()["id"]))
        assert former_row is not None
        former_row.lifecycle_status = LifecycleStatus.SOLD
    assert (
        await client.post(
            f"/api/v1/wishlist/{second_wish.json()['id']}/convert",
            headers=headers,
            json={"existing_collection_item_id": former.json()["id"]},
        )
    ).status_code == 404
    linked = await client.post(
        f"/api/v1/wishlist/{second_wish.json()['id']}/convert",
        headers=headers,
        json={"existing_collection_item_id": existing.json()["id"]},
    )
    assert linked.status_code == 200
    assert linked.json()["collection_item"]["id"] == existing.json()["id"]
    assert linked.json()["collection_item"]["catalogue_item_id"] == str(ids["article"])
    assert (
        await client.post(
            f"/api/v1/wishlist/{second_wish.json()['id']}/convert",
            headers=headers,
            json={"existing_collection_item_id": existing.json()["id"]},
        )
    ).json()["already_fulfilled"] is True

    historical_wish = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['truck']}", headers=headers, json={}
    )
    assert (
        await client.post(
            f"/api/v1/wishlist/{historical_wish.json()['id']}/dismiss", headers=headers
        )
    ).status_code == 200
    current_wish = await client.put(
        f"/api/v1/wishlist/catalogue/{ids['truck']}", headers=headers, json={}
    )
    assert current_wish.json()["id"] != historical_wish.json()["id"]
    reactivate_conflict = await client.post(
        f"/api/v1/wishlist/{historical_wish.json()['id']}/reactivate", headers=headers
    )
    assert reactivate_conflict.status_code == 409
    assert reactivate_conflict.json()["detail"]["code"] == "WISHLIST_CATALOGUE_ALREADY_ACTIVE"

    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WishlistItem)
                .where(
                    WishlistItem.catalogue_item_id == ids["issue"],
                    WishlistItem.fulfilled_at.is_(None),
                    WishlistItem.dismissed_at.is_(None),
                    WishlistItem.deleted_at.is_(None),
                )
            )
        ) == 0
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.id == existing.json()["id"])
            )
        ) == 1


@pytest.mark.integration
async def test_catalogue_progress_uses_published_revision_distinct_current_ownership_and_locale(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    counts_path = "/api/v1/catalogue/collection-counts"
    assert (await client.get(counts_path)).status_code == 401
    missing_query = {"series_id": str(ids["series"]), "ownership": "missing_from_collection"}
    assert (await client.get("/api/v1/catalogue/items", params=missing_query)).status_code == 401
    foreign_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="catalogue-progress-foreign@example.com",
    )
    foreign_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    logout = await client.post("/api/v1/auth/logout", headers=foreign_headers, json={})
    assert logout.status_code == 200
    await _register_verify_login(
        client,
        database,
        settings,
        email="catalogue-progress@example.com",
        locale="ru",
    )
    default_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    async with database.sessions() as session, session.begin():
        user = await session.scalar(
            select(User).where(User.email == "catalogue-progress@example.com")
        )
        foreign_user = await session.scalar(
            select(User).where(User.email == "catalogue-progress-foreign@example.com")
        )
        assert user is not None and foreign_user is not None
        service = CatalogueMutationService(session)
        second = await service.create_item(
            manufacturer_id=ids["deagostini"],
            series_id=ids["series"],
            scale_id=ids["scale"],
            name="ВАЗ-2101",
            issue_number="2",
        )
        draft = await service.create_item(
            manufacturer_id=ids["deagostini"],
            series_id=ids["series"],
            scale_id=ids["scale"],
            name="Future draft",
            issue_number="3",
        )
        draft.editorial_state = "draft"
        session.add_all(
            [
                CollectionItem(
                    owner_user_id=user.id,
                    collection_id=default_collection_id,
                    catalogue_item_id=second.id,
                    name="Removed copy",
                    deleted_at=datetime.now(UTC),
                    purge_after=datetime.now(UTC) + timedelta(days=30),
                ),
                CollectionItem(
                    owner_user_id=user.id,
                    collection_id=default_collection_id,
                    catalogue_item_id=draft.id,
                    name="Unpublished copy",
                ),
                CollectionItem(
                    owner_user_id=user.id,
                    collection_id=default_collection_id,
                    catalogue_item_id=ids["issue"],
                    name="Owned first copy",
                ),
                CollectionItem(
                    owner_user_id=user.id,
                    collection_id=default_collection_id,
                    catalogue_item_id=ids["issue"],
                    name="Owned duplicate",
                    holding_role="duplicate",
                ),
                CollectionItem(
                    owner_user_id=foreign_user.id,
                    collection_id=foreign_collection_id,
                    catalogue_item_id=second.id,
                    name="Foreign private copy",
                ),
            ]
        )
        revision = await publish_scope_revision(session, "series", str(ids["series"]), user.id)
        assert revision is not None
        second_id = second.id

    counts = await client.get(counts_path)
    assert "no-store" in counts.headers["cache-control"]
    assert counts.json() == {
        "groups": {"deagostini": 1},
        "manufacturers": {str(ids["deagostini"]): 1},
        "series": {str(ids["series"]): 1},
    }
    missing_live = await client.get("/api/v1/catalogue/items", params=missing_query)
    assert [row["id"] for row in missing_live.json()["items"]] == [str(second_id)]

    progress = await client.get(
        f"/api/v1/catalogue/series/{ids['series']}/progress",
        headers={"X-OMA-Locale": "ru"},
    )
    assert progress.status_code == 200
    assert progress.json()["label"] == "Автолегенды СССР"
    assert progress.json()["total_positions"] == 2
    assert progress.json()["owned_positions"] == 1
    assert progress.json()["missing_catalogue_item_ids"] == [str(second_id)]
    overview_progress = await client.get(
        "/api/v1/catalogue/progress", headers={"X-OMA-Locale": "ru"}
    )
    assert overview_progress.status_code == 200
    assert overview_progress.json()["items"][0]["label"] == "Автолегенды СССР"
    assert overview_progress.json()["items"][0]["route"] == (f"/catalogue/series/{ids['series']}")

    owned = await client.get("/api/v1/catalogue/items", params={"ownership": "owned"})
    missing = await client.get(
        "/api/v1/catalogue/items",
        params={"series_id": str(ids["series"]), "ownership": "missing"},
    )
    assert [row["id"] for row in owned.json()["items"]] == [str(ids["issue"])]
    assert [row["id"] for row in missing.json()["items"]] == [str(second_id)]

    # Reproduce the historical split: a writer changes the item attachment
    # without replacing the published snapshot.
    async with database.sessions() as session, session.begin():
        issue = await session.get(CatalogueItem, ids["issue"])
        assert issue is not None
        issue.series_id = None
    stale_progress = await client.get(f"/api/v1/catalogue/series/{ids['series']}/progress")
    assert stale_progress.status_code == 200
    assert stale_progress.json()["revision_id"] == str(revision.id)
    assert stale_progress.json()["total_positions"] == 1
    assert stale_progress.json()["owned_positions"] == 0
    assert stale_progress.json()["missing_catalogue_item_ids"] == [str(second_id)]
    assert (await client.get("/api/v1/catalogue/progress")).json()["items"] == []

    async with database.sessions() as session, session.begin():
        issue = await session.get(CatalogueItem, ids["issue"])
        assert issue is not None
        issue.series_id = ids["series"]

    async with database.sessions() as session, session.begin():
        copies = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.catalogue_item_id == ids["issue"])
            )
        )
        next(row for row in copies if row.holding_role == "collection").lifecycle_status = "sold"
    # The only retained copy is on the duplicates shelf. It still belongs to the owner
    # for legacy inventory, but does not fill a position in the main web collection.
    assert (await client.get(counts_path)).json()["series"] == {}
    missing_live = await client.get("/api/v1/catalogue/items", params=missing_query)
    assert missing_live.json()["total"] == 2
    assert (await client.get(f"/api/v1/catalogue/series/{ids['series']}/progress")).json()[
        "owned_positions"
    ] == 1

    async with database.sessions() as session, session.begin():
        remaining = await session.scalar(
            select(CollectionItem).where(
                CollectionItem.catalogue_item_id == ids["issue"],
                CollectionItem.lifecycle_status == "owned",
            )
        )
        assert remaining is not None
        remaining.lifecycle_status = "sold"
    final_progress = await client.get(f"/api/v1/catalogue/series/{ids['series']}/progress")
    assert final_progress.json()["owned_positions"] == 0
    assert final_progress.json()["missing_positions"] == 2

    async with database.sessions() as session, session.begin():
        second = await session.get(CatalogueItem, second_id)
        assert second is not None
        second.editorial_state = "archived"
    archive_progress = await client.get(f"/api/v1/catalogue/series/{ids['series']}/progress")
    assert archive_progress.json()["total_positions"] == 1
    assert archive_progress.json()["missing_catalogue_item_ids"] == [str(ids["issue"])]

    async with database.sessions() as session:
        active_revision = await session.scalar(
            select(CatalogueContentRevision).where(
                CatalogueContentRevision.scope_kind == "series",
                CatalogueContentRevision.scope_key == str(ids["series"]),
                CatalogueContentRevision.status == "published",
            )
        )
        assert active_revision is not None and active_revision.item_count == 2


@pytest.mark.integration
async def test_reviewed_izh_aliases_are_idempotent_and_search_unicode_whitespace(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("ПО «Тантал»")
        brand = await service.create_brand("ИЖ")
        item = await service.create_item(
            manufacturer_id=maker.id,
            brand_id=brand.id,
            name="ИЖ-1500 Комби (ИЖ-2125)",
            article_number="С-СО-51Д",
        )
        item_id = item.id

    manifest = CatalogueSearchAliasManifest.model_validate(
        {
            "schema_version": "catalogue-search-aliases-v1",
            "entries": [
                {
                    "catalogue_item_id": str(item_id),
                    "expected_name": "ИЖ-1500 Комби (ИЖ-2125)",
                    "aliases": ["ИЖ Комби", "ИЖ-2125", "ИЖ 2125", "ИЖ-1500 Комби"],
                    "evidence": ["reference/catalogue/illustration-poc-v1.json#izh-2125-kombi"],
                }
            ],
        }
    )
    async with database.sessions() as session, session.begin():
        plan = await reconcile_catalogue_search_aliases(session, manifest, apply=False)
    assert plan.pending_alias_count == 4
    assert plan.inserted_alias_count == 0

    async with database.sessions() as session, session.begin():
        applied = await reconcile_catalogue_search_aliases(session, manifest, apply=True)
    assert applied.inserted_alias_count == 4

    async with database.sessions() as session, session.begin():
        repeated = await reconcile_catalogue_search_aliases(session, manifest, apply=True)
    assert repeated.existing_alias_count == 4
    assert repeated.inserted_alias_count == 0

    await _register_verify_login(client, database, settings, email="izh-search@example.com")
    for query in (
        "ИЖ Комби",
        "иж комби",
        "ИЖ-2125",
        "ИЖ 2125",
        "2125",
        "ИЖ-1500 Комби",
        "  ИЖ\u00a02125  ",
    ):
        response = await client.get("/api/v1/catalogue/items", params={"q": query})
        assert response.status_code == 200
        assert [row["id"] for row in response.json()["items"]] == [str(item_id)]

    article = await client.get("/api/v1/catalogue/items", params={"q": "С-СО-51Д"})
    assert [row["id"] for row in article.json()["items"]] == [str(item_id)]


@pytest.mark.integration
async def test_catalogue_projects_reviewed_russian_title_and_preserves_canonical_search(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("DeAgostini")
        maker.display_name_ru = "ДеАгостини"
        series = await service.create_series(maker.id, "Autolegends")
        series.display_name_en = "Soviet Autolegends"
        series.display_name_ru = "Автолегенды СССР"
        item = await service.create_item(
            manufacturer_id=maker.id,
            series_id=series.id,
            name='VAZ-2101 "Zhigulí"',
            issue_number="1",
        )
        item_id = item.id
        result = await reconcile_catalogue_display_names(
            session,
            apply=True,
            operator_ref="integration-test",
        )
        # New ingestion persists the projection immediately; reconciliation remains idempotent.
        assert result.updated_count == 0
        assert result.already_matching_count == 1
        await service.update_item_allowlisted(item, {"name": 'VAZ-2101 "Zhigulí"'})
        assert item.display_name_ru == 'ВАЗ-2101 "Жигули"'

    await _register_verify_login(client, database, settings, email="display-name@example.com")
    ru_page = await client.get(
        "/api/v1/catalogue/items",
        params={"q": "ВАЗ-2101", "sort": "title"},
        headers={"X-OMA-Locale": "ru"},
    )
    assert ru_page.status_code == 200
    ru_item = ru_page.json()["items"][0]
    assert ru_item["name"] == 'ВАЗ-2101 "Жигули"'
    assert ru_item["manufacturer"]["name"] == "ДеАгостини"
    assert ru_item["series"]["name"] == "Автолегенды СССР"
    assert ru_item["series"]["display_name"] == "Автолегенды СССР"
    latin_search = await client.get(
        "/api/v1/catalogue/items",
        params={"q": "VAZ-2101"},
        headers={"X-OMA-Locale": "ru"},
    )
    assert [row["id"] for row in latin_search.json()["items"]] == [str(item_id)]
    en_detail = await client.get(
        f"/api/v1/catalogue/items/{item_id}",
        headers={"X-OMA-Locale": "en"},
    )
    assert en_detail.json()["manufacturer"]["name"] == "DeAgostini"
    assert en_detail.json()["series"]["name"] == "Soviet Autolegends"
    assert en_detail.json()["name"] == 'VAZ-2101 "Zhigulí"'


@pytest.mark.integration
async def test_saratov_presentation_group_is_exact_ordered_and_composable(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    first_id, second_id = SARATOV_HISTORICAL_LINEAGE.item_ids[:2]
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        tantal = await service.create_manufacturer("ПО «Тантал»")
        radon = await service.create_manufacturer("Радон")
        scale = await service.create_scale(43)
        session.add_all(
            [
                CatalogueItem(
                    id=second_id,
                    manufacturer_id=radon.id,
                    scale_id=scale.id,
                    name="Альфа A2",
                    normalized_name="альфа a2",
                    article_number="A2",
                ),
                CatalogueItem(
                    id=first_id,
                    manufacturer_id=tantal.id,
                    scale_id=scale.id,
                    name="Янтарь A1",
                    normalized_name="янтарь a1",
                    article_number="A1",
                ),
                CatalogueItem(
                    manufacturer_id=tantal.id,
                    scale_id=scale.id,
                    name="Unrelated release",
                    normalized_name="unrelated release",
                ),
            ]
        )
        await session.flush()
        group = CataloguePresentationGroup(
            id=uuid4(),
            key=SARATOV_HISTORICAL_LINEAGE_V1,
            display_name_en="Saratov historical lineage",
            display_name_ru="Саратовская историческая линия",
            editorial_state="published",
        )
        session.add(group)
        session.add_all(
            [
                CataloguePresentationGroupItem(
                    presentation_group_id=group.id,
                    catalogue_item_id=first_id,
                    ordinal=1,
                ),
                CataloguePresentationGroupItem(
                    presentation_group_id=group.id,
                    catalogue_item_id=second_id,
                    ordinal=2,
                ),
            ]
        )

    await _register_verify_login(client, database, settings, email="lineage-reader@example.com")
    grouped = await client.get(
        "/api/v1/catalogue/items",
        params={"presentation_group": SARATOV_HISTORICAL_LINEAGE_V1},
    )
    assert grouped.status_code == 200
    assert grouped.json()["total"] == 2
    assert [row["id"] for row in grouped.json()["items"]] == [str(first_id), str(second_id)]
    assert [row["manufacturer"]["name"] for row in grouped.json()["items"]] == [
        "ПО «Тантал»",
        "Радон",
    ]

    combined = await client.get(
        "/api/v1/catalogue/items",
        params={
            "presentation_group": SARATOV_HISTORICAL_LINEAGE_V1,
            "manufacturer_id": str(radon.id),
        },
    )
    assert combined.status_code == 200
    assert [row["id"] for row in combined.json()["items"]] == [str(second_id)]

    invalid = await client.get(
        "/api/v1/catalogue/items",
        params={"presentation_group": "invented-umbrella-series"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "CATALOGUE_PRESENTATION_GROUP_INVALID"


@pytest.mark.integration
async def test_public_manufacturer_groups_are_exact_complete_and_saratov_is_52_id_registry(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    first_id, second_id = SARATOV_HISTORICAL_LINEAGE.item_ids[:2]
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        deagostini = await service.create_manufacturer("DeAgostini")
        nap = await service.create_manufacturer("Наш Автопром")
        deagostini.description_en = "Magazine series"
        deagostini.description_ru = "Журнальные серии"
        nap.description_en = "Scale models"
        nap.description_ru = "Масштабные модели"
        tantal = await service.create_manufacturer("ПО «Тантал»")
        argon = await service.create_manufacturer("Аргон")
        moskvich = await service.create_brand("Москвич")
        saratov_numbered = await service.create_series(tantal.id, "Saratov numbered")
        scale = await service.create_scale(43)
        session.add_all(
            [
                CatalogueItem(
                    manufacturer_id=deagostini.id,
                    scale_id=scale.id,
                    name="Issue 10",
                    normalized_name="issue 10",
                    issue_number="10",
                ),
                CatalogueItem(
                    manufacturer_id=deagostini.id,
                    scale_id=scale.id,
                    name="Issue 2",
                    normalized_name="issue 2",
                    issue_number="2",
                ),
                CatalogueItem(
                    manufacturer_id=nap.id,
                    scale_id=scale.id,
                    name="Article 10",
                    normalized_name="article 10",
                    article_number="10",
                ),
                CatalogueItem(
                    manufacturer_id=nap.id,
                    scale_id=scale.id,
                    name="Article 2",
                    normalized_name="article 2",
                    article_number="2",
                ),
                CatalogueItem(
                    id=second_id,
                    manufacturer_id=argon.id,
                    scale_id=scale.id,
                    name="Saratov second",
                    normalized_name="saratov second",
                ),
                CatalogueItem(
                    id=first_id,
                    manufacturer_id=tantal.id,
                    brand_id=moskvich.id,
                    series_id=saratov_numbered.id,
                    scale_id=scale.id,
                    name="Saratov first",
                    normalized_name="saratov first",
                ),
                CatalogueItem(
                    manufacturer_id=argon.id,
                    scale_id=scale.id,
                    name="Unreviewed Argon",
                    normalized_name="unreviewed argon",
                ),
            ]
        )
        await session.flush()
        group = CataloguePresentationGroup(
            id=uuid4(),
            key=SARATOV_HISTORICAL_LINEAGE_V1,
            display_name_en="Saratov historical lineage",
            display_name_ru="Саратовская историческая линия",
            editorial_state="published",
        )
        session.add(group)
        session.add_all(
            [
                CataloguePresentationGroupItem(
                    presentation_group_id=group.id,
                    catalogue_item_id=first_id,
                    ordinal=1,
                ),
                CataloguePresentationGroupItem(
                    presentation_group_id=group.id,
                    catalogue_item_id=second_id,
                    ordinal=2,
                ),
            ]
        )

    await _register_verify_login(client, database, settings, email="groups-reader@example.com")
    public_manufacturers = await client.get("/api/v1/catalogue/manufacturers")
    assert public_manufacturers.status_code == 200
    assert public_manufacturers.json()["items"] == []
    overview = await client.get("/api/v1/catalogue/overview", headers={"X-OMA-Locale": "ru"})
    assert overview.status_code == 200
    assert overview.json() == {
        "manufacturer_count": 0,
        "series_count": 1,
        "item_count": 7,
        "presentation_groups": [
            {
                "id": str(group.id),
                "key": SARATOV_HISTORICAL_LINEAGE_V1,
                "display_name": "Саратовская историческая линия",
                "description": None,
                "display_order": 0,
                "item_count": 2,
            }
        ],
    }
    groups = await client.get("/api/v1/catalogue/manufacturer-groups")
    assert groups.status_code == 200
    assert groups.json() == {
        "items": [
            {
                "key": PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI,
                "display_name": None,
                "description": "Magazine series",
                "navigation_kind": "item_cohort",
                "manufacturer_count": 1,
                "series_count": 0,
                "item_count": 2,
                "logo_url": None,
                "logo_source_url": None,
                "logo_attribution": None,
                "landing_manufacturer_id": str(deagostini.id),
            },
            {
                "key": PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
                "display_name": None,
                "description": "Scale models",
                "navigation_kind": "item_cohort",
                "manufacturer_count": 1,
                "series_count": 0,
                "item_count": 2,
                "logo_url": None,
                "logo_source_url": None,
                "logo_attribution": None,
                "landing_manufacturer_id": str(nap.id),
            },
            {
                "key": PUBLIC_MANUFACTURER_GROUP_SARATOV,
                "display_name": None,
                "description": saratov_description("en"),
                "navigation_kind": "item_cohort",
                "manufacturer_count": 2,
                "series_count": 1,
                "item_count": 2,
                "logo_url": None,
                "logo_source_url": None,
                "logo_attribution": None,
                "landing_manufacturer_id": None,
            },
        ],
        "total": 3,
    }
    groups_ru = await client.get(
        "/api/v1/catalogue/manufacturer-groups", headers={"X-OMA-Locale": "ru"}
    )
    assert groups_ru.status_code == 200
    assert {row["key"]: row["description"] for row in groups_ru.json()["items"]} == {
        PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI: "Журнальные серии",
        PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM: "Масштабные модели",
        PUBLIC_MANUFACTURER_GROUP_SARATOV: saratov_description("ru"),
    }
    for group, expected_names in (
        (PUBLIC_MANUFACTURER_GROUP_DEAGOSTINI, ["Issue 2", "Issue 10"]),
        (PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM, ["Article 2", "Article 10"]),
        (PUBLIC_MANUFACTURER_GROUP_SARATOV, ["Saratov first", "Saratov second"]),
    ):
        response = await client.get(
            "/api/v1/catalogue/items",
            params={"manufacturer_group": group},
        )
        assert response.status_code == 200
        assert response.json()["total"] == 2
        assert [row["name"] for row in response.json()["items"]] == expected_names

    saratov_detail = await client.get(f"/api/v1/catalogue/items/{first_id}")
    assert saratov_detail.status_code == 200
    assert saratov_detail.json()["catalogue_section"] == {
        "key": PUBLIC_MANUFACTURER_GROUP_SARATOV,
        "display_name": "Saratov historical lineage",
    }

    all_items = await client.get("/api/v1/catalogue/items", params={"page_size": 100})
    assert all_items.json()["total"] == 7
    combined = await client.get(
        "/api/v1/catalogue/items",
        params={
            "manufacturer_group": PUBLIC_MANUFACTURER_GROUP_SARATOV,
            "brand_id": str(moskvich.id),
            "series_id": str(saratov_numbered.id),
            "scale_id": str(scale.id),
            "q": "first",
        },
    )
    assert combined.status_code == 200
    assert [row["id"] for row in combined.json()["items"]] == [str(first_id)]
    group_series = await client.get(
        "/api/v1/catalogue/series",
        params={"manufacturer_group": PUBLIC_MANUFACTURER_GROUP_SARATOV},
    )
    assert group_series.status_code == 200
    assert [row["id"] for row in group_series.json()["items"]] == [str(saratov_numbered.id)]
    invalid = await client.get(
        "/api/v1/catalogue/items",
        params={"manufacturer_group": "argon"},
    )
    assert invalid.status_code == 422


@pytest.mark.integration
async def test_saratov_display_follows_published_membership_and_keeps_private_fields(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Radon")
        scale = await service.create_scale(43)
        model = await service.create_item(
            manufacturer_id=maker.id, scale_id=scale.id, name="Moskvich-427"
        )
        other = await service.create_item(
            manufacturer_id=maker.id, scale_id=scale.id, name="Outside"
        )
        group = CataloguePresentationGroup(
            id=uuid4(),
            key=SARATOV_HISTORICAL_LINEAGE_V1,
            display_name_en="Saratov historical lineage",
            display_name_ru="Саратовская историческая линия",
            editorial_state="published",
        )
        session.add(group)
        session.add(
            CataloguePresentationGroupItem(
                presentation_group_id=group.id, catalogue_item_id=model.id, ordinal=1
            )
        )
    headers = await _register_verify_login(client, database, settings, email="line@example.com")
    ru = {**headers, "X-OMA-Locale": "ru"}
    results = (await client.get("/api/v1/catalogue/items")).json()["items"]
    listed = {row["id"]: row for row in results}
    assert listed[str(other.id)]["catalogue_section"] is None
    assert listed[str(model.id)]["catalogue_section"]["key"] == "saratov-lineage"
    assert listed[str(model.id)]["manufacturer"]["name"] == "Radon"
    wish = (await client.put(f"/api/v1/wishlist/catalogue/{model.id}", headers=ru, json={})).json()
    assert wish["catalogue_manufacturer"] == "Саратовская линия"
    assert (await client.get("/api/v1/wishlist", headers={"X-OMA-Locale": "en"})).json()["items"][
        0
    ]["catalogue_manufacturer"] == "Saratov line"
    assert (await client.get(f"/api/v1/wishlist/{wish['id']}", headers=ru)).json()[
        "catalogue_manufacturer"
    ] == "Саратовская линия"
    cid = (await client.get("/api/v1/collections")).json()[0]["id"]
    for name, linked, factory in [
        ("Old", model.id, "Radon"),
        ("New", model.id, "Saratov line"),
        ("Custom", model.id, "Personal workshop"),
        ("Manual", None, "Radon"),
        ("Moskvich-427", None, "Агат"),
        ("Outside", None, "Агат"),
        ("Other", other.id, "Radon"),
    ]:
        created = await client.post(
            f"/api/v1/collections/{cid}/items",
            headers=ru,
            json={
                "name": name,
                "catalogue_item_id": str(linked) if linked else None,
                "model_manufacturer": factory,
            },
        )
        assert created.status_code == 201, created.text
        copy = (await client.get("/api/v1/items/" + created.json()["id"], headers=ru)).json()
        assert copy["model_manufacturer"] == factory
        assert (copy.get("catalogue_section_key") == "saratov-lineage") == (
            name in {"Old", "New", "Moskvich-427"}
        )
    counts = (await client.get("/api/v1/catalogue/collection-counts")).json()
    assert counts["groups"] == {"saratov-lineage": 1}
    assert counts["manufacturers"] == {str(maker.id): 2}
    shelf = (await client.get("/api/v1/search/shelf", headers=ru)).json()
    by_name = {row["name"]: row for row in shelf["items"]}
    saratov_names = ("Old", "New", "Moskvich-427")
    for name in saratov_names:
        assert by_name[name]["manufacturer"] == "Саратовская линия"
        assert by_name[name]["manufacturer_id"] is None
        assert by_name[name]["catalogue_section_key"] == "saratov-lineage"
    assert by_name["Moskvich-427"]["catalogue_item_id"] is None
    assert by_name["Outside"]["manufacturer"] == "Агат"
    filtered = (
        await client.get(
            "/api/v1/search/shelf",
            headers=ru,
            params={"include_manufacturers": True, "manufacturer": "Саратовская линия", "q": "427"},
        )
    ).json()
    # The manual copy matches its own name. Old and New match the linked catalogue title.
    assert filtered["total"] == len(saratov_names)
    assert {row["name"]: row for row in filtered["items"]} == {
        name: by_name[name] for name in saratov_names
    }
    assert set(filtered["manufacturers"]) == {
        "Саратовская линия",
        "Radon",
        "Personal workshop",
        "Агат",
    }
    assert by_name["Manual"]["manufacturer"] == by_name["Other"]["manufacturer"] == "Radon"
    assert by_name["Custom"]["manufacturer"] == "Personal workshop"

    for kind, expected in [("readable_xlsx", "Саратовская линия"), ("portable_backup", "Radon")]:
        async with database.sessions() as session, session.begin():
            owner_id = await session.scalar(select(User.id).where(User.email == "line@example.com"))
            assert owner_id is not None
            job = ExportJob(owner_user_id=owner_id, scope="all", output_kind=kind, locale="ru")
            session.add(job)
            await session.flush()
            export_id = job.id
        tables, *_ = await _snapshot(database.sessions, export_id=export_id, owner_user_id=owner_id)
        makers = {row["name"]: row["model_manufacturer"] for row in tables["CollectionItems"]}
        assert makers["Old"] == expected
        assert makers["Moskvich-427"] == (
            "Саратовская линия" if kind == "readable_xlsx" else "Агат"
        )
        assert makers["Manual"] == makers["Other"] == "Radon"
        assert makers["Custom"] == "Personal workshop"
        assert tables["Wishlist"][0]["manufacturer"] == expected


@pytest.mark.integration
async def test_catalogue_sorting_is_server_side_numeric_and_stable(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("DeAgostini")
        series = await service.create_series(maker.id, "Numbered")
        for issue in ("10", "Special", "2", "1"):
            await service.create_item(
                manufacturer_id=maker.id,
                series_id=series.id,
                name=f"Release {issue}",
                issue_number=issue,
            )

    await _register_verify_login(client, database, settings, email="sort-reader@example.com")
    first_page = await client.get(
        "/api/v1/catalogue/items",
        params={"series_id": str(series.id), "page_size": 2},
    )
    second_page = await client.get(
        "/api/v1/catalogue/items",
        params={"series_id": str(series.id), "page_size": 2, "page": 2},
    )
    assert [row["issue_number"] for row in first_page.json()["items"]] == ["1", "2"]
    assert [row["issue_number"] for row in second_page.json()["items"]] == ["10", "Special"]


@pytest.mark.integration
async def test_brand_reconciliation_is_audited_idempotent_and_preserves_conflicts(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    _client, database, _settings = catalogue_context
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Fixture maker")
        wrong_brand = await service.create_brand("Москвич")
        resolvable = await service.create_item(manufacturer_id=maker.id, name="ВАЗ-2101")
        ambiguous = await service.create_item(manufacturer_id=maker.id, name="Модель 500A")
        conflicting = await service.create_item(
            manufacturer_id=maker.id,
            brand_id=wrong_brand.id,
            name="ВАЗ-2102",
        )

        planned = await reconcile_catalogue_brands(
            session,
            apply=False,
            operator_ref="tests/catalogue-brand-reconciliation",
        )
        assert planned.pending_count == 1
        assert planned.unresolved_item_count == 1
        assert planned.conflicting_count == 1

        applied = await reconcile_catalogue_brands(
            session,
            apply=True,
            operator_ref="tests/catalogue-brand-reconciliation",
        )
        assert applied.updated_count == 1

    async with database.sessions() as session, session.begin():
        repeated = await reconcile_catalogue_brands(
            session,
            apply=True,
            operator_ref="tests/catalogue-brand-reconciliation-repeat",
        )
        assert repeated.updated_count == 0
        assert repeated.already_matching_count == 1
        stored_resolvable = await session.get(CatalogueItem, resolvable.id)
        stored_ambiguous = await session.get(CatalogueItem, ambiguous.id)
        stored_conflicting = await session.get(CatalogueItem, conflicting.id)
        assert stored_resolvable is not None and stored_resolvable.brand_id is not None
        assert stored_ambiguous is not None and stored_ambiguous.brand_id is None
        assert stored_conflicting is not None and stored_conflicting.brand_id == wrong_brand.id
        events = list(
            (
                await session.scalars(
                    select(AuditEvent).where(
                        AuditEvent.action == "catalogue.brand_reconciled",
                        AuditEvent.resource_id == resolvable.id,
                    )
                )
            ).all()
        )
        assert len(events) == 1
        assert events[0].metadata_json["source"] == "deterministic-catalogue-identity-v1"


@pytest.mark.integration
async def test_catalogue_browse_and_detail_request_display_sized_derivatives(
    catalogue_context: tuple[AsyncClient, Database, Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    await _register_verify_login(client, database, settings, email="catalogue-images@example.com")
    requested_kinds: list[str] = []

    async def capture_projection(
        *_args: object,
        derivative_kind: str,
        **_kwargs: object,
    ) -> dict[UUID, object]:
        requested_kinds.append(derivative_kind)
        return {}

    monkeypatch.setattr(catalogue_api, "primary_image_projections", capture_projection)

    assert (await client.get("/api/v1/catalogue/items", params={"page_size": 1})).status_code == 200
    assert (await client.get(f"/api/v1/catalogue/items/{ids['issue']}")).status_code == 200
    assert requested_kinds == ["gallery", "detail"]


@pytest.mark.integration
async def test_owner_link_unlink_preserves_personal_item_and_delete_sets_null(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = catalogue_context
    ids = await _seed_catalogue(database)
    headers = await _register_verify_login(
        owner, database, settings, email="link-owner@example.com"
    )
    collection_id = (await owner.get("/api/v1/collections")).json()[0]["id"]
    created = await owner.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": "My physical Moskvich",
            "model_manufacturer": "My spelling",
            "prototype_model": "Personal 407",
            "series": "Personal series",
            "scale": "1/43",
            "colour": "Малиновый",
        },
    )
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert created.json()["catalogue_item_id"] is None

    linked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=headers,
        json={"catalogue_item_id": str(ids["issue"])},
    )
    assert linked.status_code == 200
    assert linked.json()["catalogue_item_id"] == str(ids["issue"])
    for key, value in {
        "name": "My physical Moskvich",
        "model_manufacturer": "My spelling",
        "prototype_model": "Personal 407",
        "series": "Personal series",
        "scale": "1/43",
        "colour": "Малиновый",
    }.items():
        assert linked.json()[key] == value

    edited = await owner.patch(
        f"/api/v1/items/{item_id}", headers=headers, json={"description": "Physical notes"}
    )
    assert edited.status_code == 200
    assert edited.json()["catalogue_item_id"] == str(ids["issue"])

    async with database.sessions() as session, session.begin():
        owner_id = await session.scalar(
            select(User.id).where(User.email == "link-owner@example.com")
        )
        assert owner_id is not None
        export = ExportJob(owner_user_id=owner_id, scope="all")
        session.add(export)
        await session.flush()
        export_id = export.id
    tables, *_ = await _snapshot(
        database.sessions,
        export_id=export_id,
        owner_user_id=owner_id,
    )
    exported_item = next(row for row in tables["CollectionItems"] if row["id"] == item_id)
    assert exported_item["catalogue_item_id"] == str(ids["issue"])
    assert tables["CatalogueReferences"] == [
        {
            "id": str(ids["issue"]),
            "manufacturer_name": "DeAgostini",
            "brand_name": "Москвич",
            "series_name": "Автолегенды СССР",
            "scale": "1:43",
            "name": "Москвич-407",
            "article_number": None,
            "issue_number": "1",
            "prototype_model": "407",
            "colour_name": "Красный",
            "release_date": None,
        }
    ]

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as foreign:
        foreign_headers = await _register_verify_login(
            foreign, database, settings, email="link-foreign@example.com"
        )
        denied = await foreign.put(
            f"/api/v1/items/{item_id}/catalogue-link",
            headers=foreign_headers,
            json={"catalogue_item_id": str(ids["article"])},
        )
        assert denied.status_code == 404
        assert (await foreign.get(f"/api/v1/items/{item_id}")).status_code == 404

    missing = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=headers,
        json={"catalogue_item_id": str(uuid4())},
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "CATALOGUE_ITEM_NOT_FOUND"
    malformed = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=headers,
        json={"catalogue_item_id": "not-a-uuid"},
    )
    assert malformed.status_code == 422
    assert malformed.json()["detail"]["code"] == "REQUEST_INVALID"

    unlinked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=headers,
        json={"catalogue_item_id": None},
    )
    assert unlinked.status_code == 200 and unlinked.json()["catalogue_item_id"] is None
    await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=headers,
        json={"catalogue_item_id": str(ids["issue"])},
    )
    async with database.sessions() as session, session.begin():
        catalogue_item = await session.get(CatalogueItem, ids["issue"])
        assert catalogue_item is not None
        await session.delete(catalogue_item)
    async with database.sessions() as session:
        persisted = await session.get(CollectionItem, UUID(item_id))
        assert persisted is not None and persisted.catalogue_item_id is None
        owner_id = await session.scalar(
            select(User.id).where(User.email == "link-owner@example.com")
        )
        assert persisted.owner_user_id == owner_id


@pytest.mark.integration
async def test_personal_catalogue_copy_edit_keeps_link_and_purchase_private(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = catalogue_context
    issue = str((await _seed_catalogue(database))["issue"])
    catalogue_url = f"/api/v1/catalogue/items/{issue}"
    summary_url = "/api/v1/analytics/summary?period=year"
    original = "Москвич-407"
    custom = "Машинка от дедушки"
    description = "Заменена левая фара"
    payload = {"name": original, "catalogue_item_id": issue, "model_manufacturer": "DeAgostini"}

    headers = await _register_verify_login(
        client, database, settings, email="copy-owner@example.com"
    )
    collection = (await client.get("/api/v1/collections")).json()[0]["id"]
    collection_url = f"/api/v1/collections/{collection}/items"
    created = await client.post(collection_url, headers=headers, json=payload)
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    url = f"/api/v1/items/{item_id}"
    purchase = await client.put(
        f"{url}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "purchase",
            "date": {"precision": "exact_day", "start": "2025-01-02"},
            "price": "42.50",
            "currency": "EUR",
        },
    )
    assert purchase.status_code == 200, purchase.text
    before = (await client.get(summary_url)).json()
    revision = (await client.get(url)).json()["updated_at"]
    changes = {"name": custom, "description": description, "expected_updated_at": revision}
    saved = await client.patch(url, headers=headers, json=changes)
    assert saved.status_code == 200, saved.text
    assert (await client.patch(url, headers=headers, json=changes)).status_code == 409
    record = (await client.get(url)).json()
    assert record["name"] == custom and record["description"] == description
    assert record["catalogue_item_id"] == issue
    for term in (custom, original, "левая фара"):
        matches = await client.get(collection_url, params={"q": term})
        assert [row["id"] for row in matches.json()["items"]] == [item_id], matches.text
        shelf = await client.get("/api/v1/search/shelf", params={"q": term})
        assert [row["id"] for row in shelf.json()["items"]] == [item_id], shelf.text
        assert shelf.json()["items"][0]["name"] == custom
    public = await client.get(catalogue_url)
    assert public.json()["name"] == original
    assert custom not in public.text and description not in public.text
    after = (await client.get(summary_url)).json()
    assert after["recent_additions"][0]["name"] == custom
    assert after["composition"] == before["composition"]
    assert after["acquisitions"] == before["acquisitions"]
    assert after["acquisitions"]["recorded_count"] == 1
    assert after["acquisitions"]["purchase_spending_by_period"] == [
        {"period": "2025", "currency": "EUR", "amount": "42.5000"}
    ]

    corrected = await client.put(
        f"{url}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "purchase",
            "date": {"precision": "exact_day", "start": "2024-12-20"},
            "price": "39.95",
            "currency": "EUR",
        },
    )
    assert corrected.status_code == 200
    updated = (await client.get(summary_url)).json()
    assert updated["acquisitions"]["recorded_count"] == 1
    assert updated["acquisitions"]["purchase_spending_by_period"] == [
        {"period": "2024", "currency": "EUR", "amount": "39.9500"}
    ]
    assert updated["recent_additions"][0]["name"] == custom

    await client.post("/api/v1/auth/logout", headers=headers, json={})
    other = await _register_verify_login(
        client, database, settings, email="copy-neighbour@example.com"
    )
    other_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    other_url = f"/api/v1/collections/{other_id}/items"
    second = await client.post(other_url, headers=other, json=payload)
    assert second.status_code == 201, second.text
    assert (
        await client.patch(url, headers=other, json={"name": "Чужая правка"})
    ).status_code == 404
    assert (await client.get(url)).status_code == 404
    assert (await client.get(other_url, params={"q": custom})).json()["items"] == []
    own = (await client.get(other_url, params={"q": original})).json()["items"]
    assert [(row["id"], row["name"]) for row in own] == [(second.json()["id"], original)]
    assert (await client.get(summary_url)).json()["acquisitions"]["recorded_count"] == 0


@pytest.mark.integration
async def test_marque_boundaries_apply_before_pagination_and_to_aliases(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _settings = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Factory")
        uaz = await service.create_item(manufacturer_id=maker.id, name="Автомобиль УАЗ-469Б")
        alias = await service.create_item(manufacturer_id=maker.id, name="Микроавтобус")
        await service.add_alias(alias.id, "UAZ 452")
        luaz = await service.create_item(manufacturer_id=maker.id, name="ЛуАЗ-969")
        await service.add_alias(luaz.id, "LuAZ-969")
        await service.create_item(manufacturer_id=maker.id, name="КуАЗ-985")
        await service.create_item(manufacturer_id=maker.id, name="КамАЗ-5320")
        await service.create_item(manufacturer_id=maker.id, name="МАЗ-500")
        await service.create_item(manufacturer_id=maker.id, name="Рефрижератор")
        await service.create_item(manufacturer_id=maker.id, name="Traffic")
        ids = {str(uaz.id), str(alias.id)}
    for term in ("УАЗ", "UAZ", "УAЗ", "UАZ"):
        found = set()
        for page in [1, 2]:
            response = await client.get(
                "/api/v1/catalogue/items", params={"q": term, "page": page, "page_size": 1}
            )
            assert response.status_code == 200
            assert response.json()["total"] == 2
            found.add(response.json()["items"][0]["id"])
        assert found == ids
    for term, expected in {
        "УАЗ469": 1,
        "UAZ—469": 1,
        "уаз 452": 1,
        "LuAZ": 1,
        "МАЗ": 1,
        "KamAZ5320": 1,
        "ИЖ": 0,
        "раф": 0,
        "рефриж": 1,
        "УАЗ%": 0,
        "УАЗ.": 0,
        "УАЗ_(.*)": 0,
    }.items():
        response = await client.get("/api/v1/catalogue/items", params={"q": term})
        assert response.status_code == 200
        assert response.json()["total"] == expected, term


@pytest.mark.integration
async def test_catalogue_search_preserves_totals_for_empty_pages_and_literal_fragments(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _ = catalogue_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Workshop")
        other = await service.create_manufacturer("Elsewhere")
        first = await service.create_item(
            manufacturer_id=maker.id, name="Синий", article_number="4152"
        )
        second = await service.create_item(
            manufacturer_id=maker.id, name="Красный", article_number="12"
        )
        await service.add_alias(second.id, "Edition—415")
        await service.add_alias(second.id, "Code 415")
        await service.create_item(manufacturer_id=other.id, name="Edition 415")
        draft = await service.create_item(manufacturer_id=maker.id, name="Draft 415")
        draft.editorial_state = "draft"
        ordered = [str(second.id), str(first.id)]

    route = "/api/v1/catalogue/items"
    for locale in ("en", "ru"):
        headers = {"x-oma-locale": locale}
        for page, expected in enumerate(([ordered[0]], [ordered[1]], []), start=1):
            response = await client.get(
                route,
                headers=headers,
                params={
                    "q": "４１５",
                    "manufacturer_id": str(maker.id),
                    "page": page,
                    "page_size": 1,
                    "sort": "article",
                },
            )
            assert response.status_code == 200
            assert response.json()["total"] == 2
            assert [row["id"] for row in response.json()["items"]] == expected

    for term, expected_total in (
        ("Edition 415", 2),
        ("eDiTi", 2),
        ("КРАСН", 1),
        ("41%", 0),
        ("_15", 0),
        ("414", 0),
    ):
        result = await client.get(route, params={"q": term})
        assert result.status_code == 200
        assert result.json()["total"] == expected_total, term

    for page in [1, 2, 3]:
        makers = await client.get(
            "/api/v1/catalogue/manufacturers", params={"page_size": 1, "page": page}
        )
        assert makers.status_code == 200
        assert makers.json()["total"] == 2
        assert [row["item_count"] for row in makers.json()["items"]] == [[1], [2], []][page - 1]


async def test_imported_titles_search_and_sort_in_the_public_language(
    catalogue_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _settings = catalogue_context
    nap = UUID("ce100109-0c0e-4379-aa5b-fc12c6130c21")
    async with database.sessions() as session, session.begin():
        session.add(
            CatalogueManufacturer(
                id=nap,
                name="Наш Автопром",
                normalized_name="наш автопром",
                display_name_en="Nash Avtoprom (NAP)",
            )
        )
        await session.flush()
        service = CatalogueMutationService(session)
        brand = await service.create_brand("Урал")
        first = await service.create_item(
            manufacturer_id=nap,
            name="500А бортовой - голубой/серый",
            article_number="500A.01",
            prototype_model="ГАЗ-М20В «Победа»",
            colour_name="голубой/серый",
        )
        second = await service.create_item(
            manufacturer_id=nap,
            name="355 АЦ пожарная автоцистерна",
            article_number="H925",
            brand_id=brand.id,
        )
        second.display_name_en = "UralZIS-355 АЦ пожарная автоцистерна"
        custom = await service.create_item(
            manufacturer_id=nap, name="500А бортовой - голубой/серый", article_number="other"
        )
        custom.display_name_en = "Custom release"
        other = await service.create_manufacturer("Different factory")
        await service.create_item(manufacturer_id=other.id, name=first.name)
        first_id = str(first.id)

    async def find(term: str = "", lang: str = "en", **options: str) -> list[dict[str, object]]:
        response = await client.get(
            "/api/v1/catalogue/items",
            params={"q": term, "sort": "title", **options},
            headers={"X-OMA-Locale": lang},
        )
        assert response.status_code == 200, response.text[:300]
        return response.json()["items"]

    truck = "MAZ-500A flatbed truck — light blue/grey"
    assert [item["name"] for item in await find("flatbed truck")] == [truck]
    assert [item["name"] for item in await find("fire tanker")] == ["UralZIS-355 ATs fire tanker"]
    assert [item["name"] for item in await find("GAZ-M20V Pobeda")] == [truck]
    assert [item["name"] for item in await find("Ural")] == ["UralZIS-355 ATs fire tanker"]
    assert [
        item["name"] for item in await find(manufacturer_id=str(nap), page_size="1", page="2")
    ] == [truck]
    assert len(await find("a")) >= 2
    en = (await find("500A.01"))[0]
    ru = (await find("500A.01", lang="ru"))[0]
    assert en["id"] == ru["id"] == first_id
    assert en["colour_name"] == "Light blue/grey"
    assert ru["colour_name"] == "голубой/серый"
    assert en["prototype_model"] == "GAZ-M20V Pobeda"
    assert ru["prototype_model"] == "ГАЗ-М20В «Победа»"
    assert ru["name"] == "500А бортовой - голубой/серый"
    detail = await client.get(f"/api/v1/catalogue/items/{first_id}", headers={"X-OMA-Locale": "en"})
    assert detail.json()["name"] == truck
