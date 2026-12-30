"""Focused acceptance coverage for owner Catalogue authoring."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueContentRevision,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueSeries,
    User,
)


@pytest.mark.integration
async def test_owner_archive_filter_is_paged_scoped_and_preserves_unfiltered_reads(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    email = "catalogue-archive-owner@example.com"
    headers = await _register_verify_login(client, database, settings, email=email)
    maker_id, other_maker_id, series_id = [uuid4() for _ in range(3)]
    archived_ids = [uuid4(), uuid4()]
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == email))
        assert owner is not None
        owner.is_owner_admin = True
        for key, name in ((maker_id, "Archive maker"), (other_maker_id, "Other maker")):
            session.add(
                CatalogueManufacturer(
                    id=key, name=name, normalized_name=name.lower(), editorial_state="published"
                )
            )
        await session.flush()
        session.add(
            CatalogueSeries(
                id=series_id,
                manufacturer_id=maker_id,
                name="Archive series",
                normalized_name="archive series",
                editorial_state="published",
            )
        )
        await session.flush()
        rows = [
            (archived_ids[0], maker_id, series_id, "Sample 01", "archived"),
            (archived_ids[1], maker_id, series_id, "Sample 02", "archived"),
            (uuid4(), other_maker_id, None, "Sample 03", "archived"),
            (uuid4(), maker_id, series_id, "Sample 04", "published"),
            (uuid4(), maker_id, series_id, "Sample 05", "draft"),
            (uuid4(), maker_id, series_id, "Sample 06", "deleted"),
        ]
        for key, manufacturer, series, name, state in rows:
            session.add(
                CatalogueItem(
                    id=key,
                    manufacturer_id=manufacturer,
                    series_id=series,
                    name=name,
                    normalized_name=name.lower(),
                    editorial_state=state,
                    archived_at=datetime.now(UTC) if state == "archived" else None,
                    deleted_at=datetime.now(UTC) if state == "deleted" else None,
                )
            )
    path = "/api/v1/catalogue/authoring/items/page"
    params = {
        "editorial_state": "archived",
        "manufacturer_id": str(maker_id),
        "series_id": str(series_id),
        "q": "sample",
        "page_size": 1,
    }
    for page, expected in ((1, archived_ids[0]), (2, archived_ids[1])):
        response = await client.get(path, headers=headers, params={**params, "page": page})
        assert response.status_code == 200, response.text
        assert response.json()["total"] == 2
        assert response.json()["page_size"] == 1
        assert [(row["id"], row["editorial_state"]) for row in response.json()["items"]] == [
            (str(expected), "archived")
        ]
    mismatched = await client.get(
        path, headers=headers, params={**params, "manufacturer_id": str(other_maker_id)}
    )
    assert mismatched.status_code == 200 and mismatched.json()["total"] == 0
    unfiltered = await client.get(path, headers=headers)
    assert unfiltered.status_code == 200 and unfiltered.json()["total"] == 6
    assert {row["editorial_state"] for row in unfiltered.json()["items"]} == {
        "archived",
        "published",
        "draft",
        "deleted",
    }
    invalid = await client.get(path, headers=headers, params={"editorial_state": "missing"})
    assert invalid.status_code == 422
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == email))
        assert owner is not None
        owner.is_owner_admin = False
    denied = await client.get(path, headers=headers, params={"editorial_state": "archived"})
    assert denied.status_code == 403


@pytest.mark.integration
@pytest.mark.parametrize("as_owner", [True, False], ids=["owner", "site-admin"])
async def test_admin_authoring_is_versioned_audited_and_publication_is_explicit(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
    as_owner: bool,
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(
        client, database, settings, email="catalogue-owner@example.com"
    )
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "catalogue-owner@example.com")
        )
        assert owner is not None
        owner_id = owner.id
        owner.is_owner_admin = as_owner
        owner.is_site_admin = not as_owner

    created = await client.post(
        "/api/v1/catalogue/authoring/manufacturers",
        headers=headers,
        json={
            "name": "Wave A Models",
            "display_name_en": "Wave A Models",
            "display_name_ru": "Модели Wave A",
        },
    )
    assert created.status_code == 201, created.text
    manufacturer = created.json()
    assert manufacturer["editorial_state"] == "draft"
    assert manufacturer["lock_version"] == 1
    assert (await client.get("/api/v1/catalogue/manufacturers", headers=headers)).json()[
        "total"
    ] == 0

    published = await client.post(
        f"/api/v1/catalogue/authoring/manufacturers/{manufacturer['id']}/publish",
        headers=headers,
        json={"expected_lock_version": 1},
    )
    assert published.status_code == 200, published.text
    assert published.json()["lock_version"] == 2
    stale = await client.patch(
        f"/api/v1/catalogue/authoring/manufacturers/{manufacturer['id']}",
        headers=headers,
        json={"expected_lock_version": 1, "description_en": "stale"},
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_AUTHORING_VERSION_CONFLICT"

    series_response = await client.post(
        "/api/v1/catalogue/authoring/series",
        headers=headers,
        json={
            "manufacturer_id": manufacturer["id"],
            "name": "Continuing Series",
            "release_state": "ongoing",
            "catalogue_completeness": "incomplete",
        },
    )
    assert series_response.status_code == 201, series_response.text
    series = series_response.json()
    assert (
        await client.post(
            f"/api/v1/catalogue/authoring/series/{series['id']}/publish",
            headers=headers,
            json={"expected_lock_version": 1},
        )
    ).status_code == 200

    item_response = await client.post(
        "/api/v1/catalogue/authoring/items",
        headers=headers,
        json={
            "manufacturer_id": manufacturer["id"],
            "series_id": series["id"],
            "name": "Reviewable release",
            "display_name_ru": "Проверяемый выпуск",
        },
    )
    assert item_response.status_code == 201, item_response.text
    item = item_response.json()
    assert (
        await client.post(
            f"/api/v1/catalogue/authoring/items/{item['id']}/publish",
            headers=headers,
            json={"expected_lock_version": 1},
        )
    ).status_code == 200
    public_series = await client.get(f"/api/v1/catalogue/series/{series['id']}", headers=headers)
    assert public_series.status_code == 200
    assert public_series.json()["item_count"] == 1
    public_manufacturer = await client.get(
        f"/api/v1/catalogue/manufacturers/{manufacturer['id']}", headers=headers
    )
    assert public_manufacturer.status_code == 200
    assert len(public_manufacturer.json()["series"]) == 1
    assert public_manufacturer.json()["series"][0]["item_count"] == 1
    assert (await client.get("/api/v1/catalogue/overview", headers=headers)).json()[
        "item_count"
    ] == 1
    page = await client.get(
        "/api/v1/catalogue/authoring/items/page",
        headers=headers,
        params={"q": "reviewable", "page": 1, "page_size": 24},
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 1
    assert [row["id"] for row in page.json()["items"]] == [item["id"]]
    exact = await client.get(f"/api/v1/catalogue/authoring/items/{item['id']}", headers=headers)
    assert exact.status_code == 200
    assert exact.json()["lock_version"] == 2

    async with database.sessions() as session:
        revision = await session.scalar(
            select(CatalogueContentRevision).where(
                CatalogueContentRevision.scope_kind == "series",
                CatalogueContentRevision.scope_key == series["id"],
                CatalogueContentRevision.status == "published",
            )
        )
        events = (
            await session.scalars(
                select(AuditEvent)
                .where(AuditEvent.action.like("catalogue.authoring.%"))
                .where(AuditEvent.actor_user_id == owner_id)
            )
        ).all()
    assert revision is not None and revision.item_count == 1
    assert len(events) == 6


@pytest.mark.integration
async def test_saved_titles_agree_between_editor_public_search_and_detail(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    owner_email = "catalogue-localized-owner@example.com"
    headers = await _register_verify_login(client, database, settings, email=owner_email)
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        owner.is_owner_admin = True

    authoring = "/api/v1/catalogue/authoring"
    maker = await client.post(
        f"{authoring}/manufacturers", headers=headers, json={"name": "Localized maker"}
    )
    assert maker.status_code == 201, maker.text
    maker_id = maker.json()["id"]
    assert (
        await client.post(
            f"{authoring}/manufacturers/{maker_id}/publish",
            headers=headers,
            json={"expected_lock_version": 1},
        )
    ).status_code == 200
    original = 'RAF-977DM "Latvija"'
    draft = await client.post(
        f"{authoring}/items",
        headers={**headers, "X-OMA-Locale": "ru"},
        json={"manufacturer_id": maker_id, "name": original},
    )
    assert draft.status_code == 201, draft.text
    item_id = draft.json()["id"]
    assert draft.json()["display_name"] == 'РАФ-977DM "Латвия"'

    ru_title, en_title = "РАФ-977ДМ «Латвия»", "RAF-977DM Latvia Minibus"
    saved = await client.patch(
        f"{authoring}/items/{item_id}",
        headers={**headers, "X-OMA-Locale": "en"},
        json={
            "expected_lock_version": 1,
            "display_name_ru": ru_title,
            "display_name_en": en_title,
        },
    )
    assert saved.status_code == 200, saved.text
    assert (saved.json()["name"], saved.json()["display_name"]) == (original, en_title)
    published = await client.post(
        f"{authoring}/items/{item_id}/publish",
        headers={**headers, "X-OMA-Locale": "ru"},
        json={"expected_lock_version": 2},
    )
    assert published.status_code == 200, published.text
    assert published.json()["display_name"] == ru_title

    for locale, query, title in (
        ("ru", "977ДМ", ru_title),
        ("en", "Latvia Minibus", en_title),
    ):
        localized = {**headers, "X-OMA-Locale": locale}
        authored = await client.get(f"{authoring}/items/{item_id}", headers=localized)
        assert (authored.json()["name"], authored.json()["display_name"]) == (original, title)
        authoring_list = await client.get(
            f"{authoring}/items/page", params={"q": query}, headers=localized
        )
        assert [(row["id"], row["display_name"]) for row in authoring_list.json()["items"]] == [
            (item_id, title)
        ]
        public_list = await client.get(
            "/api/v1/catalogue/items", params={"q": query}, headers=localized
        )
        assert [(row["id"], row["name"]) for row in public_list.json()["items"]] == [
            (item_id, title)
        ]
        detail = await client.get(f"/api/v1/catalogue/items/{item_id}", headers=localized)
        assert detail.json()["name"] == title
        provenance = await client.get(
            f"/api/v1/catalogue/items/{item_id}/provenance", headers=localized
        )
        names = [fact for fact in provenance.json()["facts"] if fact["fact_key"] == "name"]
        assert [fact["current_value"] for fact in names] == [original]


@pytest.mark.integration
async def test_reviewer_cannot_author_or_publish(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(
        client, database, settings, email="catalogue-reviewer-only@example.com"
    )
    async with database.sessions.begin() as session:
        reviewer = await session.scalar(
            select(User).where(User.email == "catalogue-reviewer-only@example.com")
        )
        assert reviewer is not None
        reviewer.is_catalogue_reviewer = True
        reviewer.is_owner_admin = False
    denied = await client.post(
        "/api/v1/catalogue/authoring/manufacturers",
        headers=headers,
        json={"name": "Forbidden reviewer draft"},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "ADMIN_FORBIDDEN"


@pytest.mark.integration
async def test_owner_can_publish_a_direct_manufacturer_item_without_a_series(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(
        client, database, settings, email="catalogue-direct-owner@example.com"
    )
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "catalogue-direct-owner@example.com")
        )
        assert owner is not None
        owner.is_owner_admin = True

    manufacturer = (
        await client.post(
            "/api/v1/catalogue/authoring/manufacturers",
            headers=headers,
            json={"name": "Direct Article Models"},
        )
    ).json()
    assert (
        await client.post(
            f"/api/v1/catalogue/authoring/manufacturers/{manufacturer['id']}/publish",
            headers=headers,
            json={"expected_lock_version": manufacturer["lock_version"]},
        )
    ).status_code == 200
    public_manufacturers = await client.get("/api/v1/catalogue/manufacturers", headers=headers)
    assert public_manufacturers.status_code == 200
    assert public_manufacturers.json()["items"] == []

    item = (
        await client.post(
            "/api/v1/catalogue/authoring/items",
            headers=headers,
            json={
                "manufacturer_id": manufacturer["id"],
                "name": "Direct article 100",
                "article_number": "100",
            },
        )
    ).json()
    assert item["series_id"] is None
    assert (
        await client.post(
            f"/api/v1/catalogue/authoring/items/{item['id']}/publish",
            headers=headers,
            json={"expected_lock_version": item["lock_version"]},
        )
    ).status_code == 200
    public_manufacturers = await client.get("/api/v1/catalogue/manufacturers", headers=headers)
    assert [row["id"] for row in public_manufacturers.json()["items"]] == [manufacturer["id"]]
    detail = await client.get(
        f"/api/v1/catalogue/manufacturers/{manufacturer['id']}", headers=headers
    )
    assert detail.status_code == 200
    assert detail.json()["series"] == []
    assert detail.json()["item_count"] == 1

    manufacturer_path = f"/api/v1/catalogue/authoring/manufacturers/{manufacturer['id']}"
    archive_payload = {"expected_lock_version": manufacturer["lock_version"] + 1}
    blocked = await client.post(
        f"{manufacturer_path}/archive", headers=headers, json=archive_payload
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == {
        "code": "CATALOGUE_PUBLISHED_CHILDREN_EXIST",
        "published_series_count": 0,
        "published_direct_item_count": 1,
    }

    item_path = f"/api/v1/catalogue/authoring/items/{item['id']}"
    destination = await client.post(
        "/api/v1/catalogue/authoring/manufacturers",
        headers=headers,
        json={"name": "Archived destination maker"},
    )
    assert destination.status_code == 201
    destination_data = destination.json()
    archived_destination = await client.post(
        f"/api/v1/catalogue/authoring/manufacturers/{destination_data['id']}/archive",
        headers=headers,
        json={"expected_lock_version": destination_data["lock_version"]},
    )
    assert archived_destination.status_code == 200
    reparent_denied = await client.patch(
        item_path,
        headers=headers,
        json={
            "expected_lock_version": item["lock_version"] + 1,
            "manufacturer_id": destination_data["id"],
        },
    )
    assert reparent_denied.status_code == 409
    assert reparent_denied.json()["detail"]["code"] == "CATALOGUE_PARENT_NOT_PUBLISHED"
    original = (await client.get(item_path, headers=headers)).json()
    assert original["manufacturer_id"] == manufacturer["id"] and original["series_id"] is None
    assert original["lock_version"] == item["lock_version"] + 1

    archived = await client.post(
        f"{item_path}/archive",
        headers=headers,
        json={"expected_lock_version": item["lock_version"] + 1},
    )
    assert archived.status_code == 200 and archived.json()["deleted_at"] is None
    republished = await client.post(
        f"{item_path}/publish",
        headers=headers,
        json={"expected_lock_version": archived.json()["lock_version"]},
    )
    assert republished.status_code == 200
    removed = await client.post(
        f"{item_path}/delete",
        headers=headers,
        json={"expected_lock_version": republished.json()["lock_version"]},
    )
    assert removed.status_code == 200 and removed.json()["deleted_at"] is not None
    assert removed.json()["id"] == item["id"]
    assert (
        await client.post(f"{manufacturer_path}/archive", headers=headers, json=archive_payload)
    ).status_code == 200
