"""Real-PostgreSQL Phase 5 Wishlist, conversion, and personal-search tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.removal_commands import remove_item

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailCommand
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import Acquisition, BackgroundJob, CollectionItem, WishlistItem
from scale_model_collection.security import decrypt_job_payload, utcnow

ORIGIN = "http://testserver"


class NoEmail:
    async def send_verification_email(self, _command: EmailCommand) -> str:
        return "verification-not-used"

    async def send_password_reset_email(self, _command: EmailCommand) -> str:
        return "reset-not-used"


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def phase5_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings, FastAPI]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings, app
    await database.dispose()


async def _headers(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


async def _register_verify_login(
    client: AsyncClient, database: Database, settings: Settings, *, email: str
) -> dict[str, str]:
    headers = await _headers(client)
    registered = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for phase five",
            "preferred_locale": "en",
            "preferred_currency": "EUR",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert registered.status_code == 202
    async with database.sessions() as session:
        job = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.kind == "send_verification_email")
                    .order_by(BackgroundJob.created_at.desc())
                )
            )
            .scalars()
            .first()
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
    token = parse_qs(urlparse(str(payload["link"])).query)["token"][0]
    assert (
        await client.post("/api/v1/auth/verify-email", headers=headers, json={"token": token})
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": email, "password": "a secure password for phase five"},
        )
    ).status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


@pytest.mark.integration
async def test_wishlist_crud_states_money_filters_search_and_tenant_isolation(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    owner, database, settings, app = phase5_context
    headers = await _register_verify_login(owner, database, settings, email="owner5@example.com")
    collections = (await owner.get("/api/v1/collections")).json()
    default_id = collections[0]["id"]

    minimal = await owner.post("/api/v1/wishlist", headers=headers, json={"name": "Wanted tram"})
    assert minimal.status_code == 201
    assert minimal.json()["priority"] == "normal"
    assert minimal.json()["state"] == "active"
    assert minimal.json()["target_collection_id"] is None

    rich = await owner.post(
        "/api/v1/wishlist",
        headers=headers,
        json={
            "name": "Limited bus",
            "manufacturer": "Maker",
            "model_number": "M-5",
            "article_number": "A-5",
            "series": "Collector line",
            "scale": "1:43",
            "desired_variant": "Blue release",
            "desired_condition": "unopened",
            "maximum_price": "125.50",
            "currency": "eur",
            "priority": "high",
            "notes": "watch specialist shops",
            "target_collection_id": default_id,
        },
    )
    assert rich.status_code == 201
    rich_id = rich.json()["id"]
    assert rich.json()["currency"] == "EUR"
    assert rich.json()["maximum_price"] == "125.50"
    assert rich.json()["series"] == "Collector line"

    disposable_collection = await owner.post(
        "/api/v1/collections", headers=headers, json={"name": "Temporary Wishlist target"}
    )
    disposable_wishlist = await owner.post(
        "/api/v1/wishlist",
        headers=headers,
        json={
            "name": "Target can disappear",
            "target_collection_id": disposable_collection.json()["id"],
        },
    )
    assert (
        await owner.delete(
            f"/api/v1/collections/{disposable_collection.json()['id']}", headers=headers
        )
    ).status_code == 204
    cleared = await owner.get(f"/api/v1/wishlist/{disposable_wishlist.json()['id']}")
    assert cleared.json()["target_collection_id"] is None
    assert (
        await owner.delete(f"/api/v1/wishlist/{disposable_wishlist.json()['id']}", headers=headers)
    ).status_code == 204

    invalid_money = await owner.patch(
        f"/api/v1/wishlist/{rich_id}", headers=headers, json={"maximum_price": "90"}
    )
    assert invalid_money.status_code == 422
    assert (
        await owner.patch(
            f"/api/v1/wishlist/{rich_id}",
            headers=headers,
            json={"maximum_price": "90", "currency": "USD", "priority": "low"},
        )
    ).status_code == 200
    filtered = await owner.get("/api/v1/wishlist", params={"q": "specialist", "priority": "low"})
    assert filtered.status_code == 200
    assert [row["id"] for row in filtered.json()["items"]] == [rich_id]

    dismissed = await owner.post(f"/api/v1/wishlist/{rich_id}/dismiss", headers=headers, json={})
    assert dismissed.json()["state"] == "dismissed"
    assert (await owner.get("/api/v1/wishlist")).json()["total"] == 1
    assert (await owner.get("/api/v1/wishlist", params={"state": "dismissed"})).json()["total"] == 1
    assert (
        await owner.post(f"/api/v1/wishlist/{rich_id}/reactivate", headers=headers, json={})
    ).json()["state"] == "active"

    item = await owner.post(
        f"/api/v1/collections/{default_id}/items",
        headers=headers,
        json={"name": "Searchable coach"},
    )
    assert item.status_code == 201
    search = await owner.get("/api/v1/search/items", params={"q": "Searchable"})
    assert search.status_code == 200
    assert search.json()["items"][0]["collection_name"] == collections[0]["name"]

    now = utcnow()
    async with database.sessions() as session:
        owner_item = (
            await session.execute(
                select(CollectionItem).where(CollectionItem.id == item.json()["id"])
            )
        ).scalar_one()
        session.add_all(
            [
                CollectionItem(
                    owner_user_id=owner_item.owner_user_id,
                    collection_id=owner_item.collection_id,
                    name="Personal search duplicate",
                    holding_role="duplicate",
                ),
                CollectionItem(
                    owner_user_id=owner_item.owner_user_id,
                    collection_id=owner_item.collection_id,
                    name="Personal search former",
                    lifecycle_status="sold",
                ),
                CollectionItem(
                    owner_user_id=owner_item.owner_user_id,
                    collection_id=owner_item.collection_id,
                    name="Personal search archive",
                    lifecycle_status="sold",
                    archived_at=now,
                ),
                CollectionItem(
                    owner_user_id=owner_item.owner_user_id,
                    collection_id=owner_item.collection_id,
                    name="Personal search deleted",
                    lifecycle_status="sold",
                    archived_at=now,
                    deleted_at=now,
                    purge_after=now + timedelta(days=30),
                ),
            ]
        )
        await session.commit()
    duplicate_search = await owner.get(
        "/api/v1/search/items", params={"q": "Personal search", "role": "duplicate"}
    )
    assert [row["name"] for row in duplicate_search.json()["items"]] == [
        "Personal search duplicate"
    ]
    former_search = await owner.get(
        "/api/v1/search/items", params={"q": "Personal search", "view": "former"}
    )
    assert [row["name"] for row in former_search.json()["items"]] == ["Personal search former"]
    archive_search = await owner.get(
        "/api/v1/search/items", params={"q": "Personal search", "view": "archive"}
    )
    assert [row["name"] for row in archive_search.json()["items"]] == ["Personal search archive"]
    assert (await owner.get("/api/v1/search/items", params={"q": "deleted"})).json()["total"] == 0

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other:
        other_headers = await _register_verify_login(
            other, database, settings, email="other5@example.com"
        )
        other_collection_id = (await other.get("/api/v1/collections")).json()[0]["id"]
        assert (
            await owner.patch(
                f"/api/v1/wishlist/{rich_id}",
                headers=headers,
                json={"target_collection_id": other_collection_id},
            )
        ).status_code == 404
        assert (await other.get(f"/api/v1/wishlist/{rich_id}")).status_code == 404
        assert (
            await other.patch(
                f"/api/v1/wishlist/{rich_id}", headers=other_headers, json={"priority": "high"}
            )
        ).status_code == 404
        assert (
            await other.post(f"/api/v1/wishlist/{rich_id}/dismiss", headers=other_headers, json={})
        ).status_code == 404
        assert (
            await other.post(f"/api/v1/wishlist/{rich_id}/convert", headers=other_headers, json={})
        ).status_code == 404
        assert (await other.get("/api/v1/search/items", params={"q": "Searchable"})).json()[
            "total"
        ] == 0


@pytest.mark.integration
async def test_selected_owned_collection_search_scope_contract_and_singleton_parity(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    owner, database, settings, app = phase5_context
    headers = await _register_verify_login(owner, database, settings, email="scope5@example.com")
    default = (await owner.get("/api/v1/collections")).json()[0]
    second = (
        await owner.post("/api/v1/collections", headers=headers, json={"name": "Second shelf"})
    ).json()
    third = (
        await owner.post("/api/v1/collections", headers=headers, json={"name": "Archived shelf"})
    ).json()
    created: dict[str, str] = {}
    for collection, name in (
        (default, "Scope A2"),
        (second, "Scope A20"),
        (third, "Scope archived"),
    ):
        response = await owner.post(
            f"/api/v1/collections/{collection['id']}/items",
            headers=headers,
            json={"name": name, "model_number": name.removeprefix("Scope ")},
        )
        assert response.status_code == 201
        created[name] = response.json()["id"]
    for item_name, price, currency, seller in (
        ("Scope A2", "0", "RUB", "Продавец Ё"),
        ("Scope A20", "100", "EUR", "Second seller"),
    ):
        acquisition = await owner.put(
            f"/api/v1/items/{created[item_name]}/acquisition",
            headers=headers,
            json={
                "acquisition_type": "purchase",
                "date": {
                    "start": "2020-01-01",
                    "end": "2020-12-31",
                    "precision": "year",
                },
                "seller_name": seller,
                "source": "Synthetic R3E fixture",
                "price": price,
                "currency": currency,
                "notes": None,
            },
        )
        assert acquisition.status_code == 200
    missing = await owner.post(
        f"/api/v1/collections/{second['id']}/items",
        headers=headers,
        json={
            "name": "Scope missing acquisition",
            "model_number": "A200",
            "issue_number": "007",
            "private_notes": "R3E-PRIVATE-SENTINEL",
        },
    )
    assert missing.status_code == 201
    created["Scope missing acquisition"] = missing.json()["id"]

    duplicate = await owner.post(
        f"/api/v1/collections/{default['id']}/items",
        headers=headers,
        json={"name": "Scope duplicate", "model_number": "D1"},
    )
    assert duplicate.status_code == 201
    created["Scope duplicate"] = duplicate.json()["id"]
    assert (
        await owner.post(
            f"/api/v1/items/{duplicate.json()['id']}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
    ).status_code == 200

    tie_ids: list[str] = []
    for collection in (default, second):
        tie = await owner.post(
            f"/api/v1/collections/{collection['id']}/items",
            headers=headers,
            json={"name": "Scope stable tie", "model_number": "T1"},
        )
        assert tie.status_code == 201
        tie_ids.append(tie.json()["id"])
    assert (
        await owner.post(f"/api/v1/collections/{third['id']}/archive", headers=headers, json={})
    ).status_code == 200

    single = await owner.get(
        f"/api/v1/collections/{default['id']}/items",
        params={
            "view": "current",
            "role": "collection",
            "sort_by": "model_number",
            "sort_direction": "asc",
        },
    )
    combined_single = await owner.get(
        "/api/v1/search/items",
        params=[
            ("scope", "selected"),
            ("collection_id", default["id"]),
            ("view", "current"),
            ("role", "collection"),
            ("sort_by", "model_number"),
            ("sort_direction", "asc"),
        ],
    )
    assert single.status_code == combined_single.status_code == 200
    assert [row["id"] for row in single.json()["items"]] == [
        row["id"] for row in combined_single.json()["items"]
    ]
    assert single.json()["total"] == combined_single.json()["total"] == 2

    selected = await owner.get(
        "/api/v1/search/items",
        params=[
            ("scope", "selected"),
            ("collection_id", second["id"]),
            ("collection_id", default["id"]),
            ("collection_id", second["id"]),
            ("view", "current"),
            ("role", "collection"),
            ("sort_by", "model_number"),
            ("sort_direction", "asc"),
        ],
    )
    assert selected.status_code == 200
    assert [row["id"] for row in selected.json()["items"]] == [
        created["Scope A2"],
        created["Scope A20"],
        created["Scope missing acquisition"],
        *sorted(tie_ids),
    ]
    assert {row["collection_name"] for row in selected.json()["items"]} == {
        default["name"],
        second["name"],
    }
    assert selected.json()["collection_count"] == 5
    assert selected.json()["duplicate_count"] == 1
    assert "R3E-PRIVATE-SENTINEL" not in selected.text
    assert all(
        "private_notes" not in row and "description" not in row and "storage_key" not in row
        for row in selected.json()["items"]
    )

    scope_params = [
        ("scope", "selected"),
        ("collection_id", second["id"]),
        ("collection_id", default["id"]),
    ]
    zero_price = await owner.get(
        "/api/v1/search/items",
        params=[
            *scope_params,
            ("view", "current"),
            ("role", "collection"),
            ("price_min", "0"),
            ("price_max", "0"),
            ("price_currency", "RUB"),
        ],
    )
    assert zero_price.status_code == 200
    assert [row["id"] for row in zero_price.json()["items"]] == [created["Scope A2"]]
    missing_acquisition = await owner.get(
        "/api/v1/search/items",
        params=[
            *scope_params,
            ("view", "current"),
            ("role", "collection"),
            ("acquisition_state", "missing"),
            ("sort_by", "name"),
            ("sort_direction", "asc"),
        ],
    )
    assert missing_acquisition.status_code == 200
    assert {row["id"] for row in missing_acquisition.json()["items"]} == {
        created["Scope missing acquisition"],
        *tie_ids,
    }
    unicode_seller = await owner.get(
        "/api/v1/search/items",
        params=[*scope_params, ("seller", " продавец ё ")],
    )
    assert unicode_seller.status_code == 200
    assert [row["id"] for row in unicode_seller.json()["items"]] == [created["Scope A2"]]
    exact_issue = await owner.get(
        "/api/v1/search/items",
        params=[*scope_params, ("issue_number_exact", "007")],
    )
    assert exact_issue.status_code == 200
    assert [row["id"] for row in exact_issue.json()["items"]] == [
        created["Scope missing acquisition"]
    ]

    first_tag = await owner.post("/api/v1/tags", headers=headers, json={"name": "R3E first"})
    second_tag = await owner.post("/api/v1/tags", headers=headers, json={"name": "R3E second"})
    assert first_tag.status_code == second_tag.status_code == 201
    for item_id, tag_ids in (
        (created["Scope A2"], [first_tag.json()["id"], second_tag.json()["id"]]),
        (created["Scope A20"], [first_tag.json()["id"]]),
    ):
        assert (
            await owner.put(
                f"/api/v1/items/{item_id}/tags", headers=headers, json={"tag_ids": tag_ids}
            )
        ).status_code == 200
    and_tags = await owner.get(
        "/api/v1/search/items",
        params=[
            *scope_params,
            ("tag_ids", first_tag.json()["id"]),
            ("tag_ids", second_tag.json()["id"]),
        ],
    )
    assert and_tags.status_code == 200
    assert [row["id"] for row in and_tags.json()["items"]] == [created["Scope A2"]]

    tie_pages: list[str] = []
    for page in (1, 2):
        response = await owner.get(
            "/api/v1/search/items",
            params=[
                *scope_params,
                ("q", "Scope stable tie"),
                ("sort_by", "name"),
                ("sort_direction", "asc"),
                ("page", str(page)),
                ("page_size", "1"),
            ],
        )
        assert response.status_code == 200
        assert response.json()["total"] == 2
        tie_pages.append(response.json()["items"][0]["id"])
    assert tie_pages == sorted(tie_ids)

    categories = []
    for collection_id in (default["id"], second["id"]):
        category = await owner.post(
            f"/api/v1/collections/{collection_id}/categories",
            headers=headers,
            json={"name": "Same label"},
        )
        assert category.status_code == 201
        categories.append(category.json())
    assert (
        await owner.patch(
            f"/api/v1/items/{created['Scope A2']}",
            headers=headers,
            json={"category_id": categories[0]["id"]},
        )
    ).status_code == 200
    assert (
        await owner.patch(
            f"/api/v1/items/{created['Scope A20']}",
            headers=headers,
            json={"category_id": categories[1]["id"]},
        )
    ).status_code == 200
    category_metadata = await owner.get("/api/v1/collection-categories", params=scope_params)
    assert category_metadata.status_code == 200
    assert {(row["id"], row["collection_name"]) for row in category_metadata.json()} == {
        (categories[0]["id"], default["name"]),
        (categories[1]["id"], second["name"]),
    }
    category_result = await owner.get(
        "/api/v1/search/items",
        params=[*scope_params, ("view", "current"), ("category_id", categories[1]["id"])],
    )
    assert category_result.status_code == 200
    assert [row["id"] for row in category_result.json()["items"]] == [created["Scope A20"]]
    outside_category = await owner.get(
        "/api/v1/search/items",
        params=[
            ("scope", "selected"),
            ("collection_id", default["id"]),
            ("category_id", categories[1]["id"]),
        ],
    )
    assert outside_category.status_code == 422

    all_scope = await owner.get(
        "/api/v1/search/items",
        params={"scope": "all", "view": "current", "role": "collection", "sort_by": "name"},
    )
    assert all_scope.status_code == 200
    expected_all = set(created.values()) | set(tie_ids)
    expected_all.remove(created["Scope duplicate"])
    assert {row["id"] for row in all_scope.json()["items"]} == expected_all
    assert any(row["collection_id"] == third["id"] for row in all_scope.json()["items"])

    invalid_requests = [
        [("scope", "selected")],
        [("collection_id", default["id"])],
        [("scope", "all"), ("collection_id", default["id"])],
        [("scope", "selected"), ("collection_id", "not-a-uuid")],
        [("scope", "unsupported")],
        [("scope", "all"), ("sort", "created"), ("sort_by", "name")],
    ]
    for params in invalid_requests:
        response = await owner.get("/api/v1/search/items", params=params)
        assert response.status_code == 422, (params, response.text)
    too_many_unique = [("scope", "selected"), *[("collection_id", str(uuid4())) for _ in range(51)]]
    assert (await owner.get("/api/v1/search/items", params=too_many_unique)).status_code == 422
    raw_flood = [("scope", "selected"), *[("collection_id", default["id"]) for _ in range(101)]]
    assert (await owner.get("/api/v1/search/items", params=raw_flood)).status_code == 422

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as foreign:
        await _register_verify_login(
            foreign, database, settings, email="foreign-scope5@example.com"
        )
        foreign_id = (await foreign.get("/api/v1/collections")).json()[0]["id"]
        mixed = await owner.get(
            "/api/v1/search/items",
            params=[
                ("scope", "selected"),
                ("collection_id", default["id"]),
                ("collection_id", foreign_id),
            ],
        )
        assert mixed.status_code == 404
        assert "Scope A2" not in mixed.text
        mixed_categories = await owner.get(
            "/api/v1/collection-categories",
            params=[
                ("scope", "selected"),
                ("collection_id", default["id"]),
                ("collection_id", foreign_id),
            ],
        )
        assert mixed_categories.status_code == 404
        assert default["name"] not in mixed_categories.text
        foreign_all = await foreign.get("/api/v1/search/items", params={"scope": "all"})
        assert foreign_all.status_code == 200
        assert foreign_all.json()["total"] == 0
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest:
        assert (await guest.get("/api/v1/search/items", params={"scope": "all"})).status_code == 401


@pytest.mark.integration
async def test_inactive_category_remains_an_exact_owned_read_filter_across_scopes(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    owner, database, settings, app = phase5_context
    headers = await _register_verify_login(
        owner, database, settings, email="inactive-category-scope5@example.com"
    )
    collection_a = (await owner.get("/api/v1/collections")).json()[0]
    collection_b = (
        await owner.post(
            "/api/v1/collections", headers=headers, json={"name": "Inactive category shelf B"}
        )
    ).json()
    category_a = (
        await owner.post(
            f"/api/v1/collections/{collection_a['id']}/categories",
            headers=headers,
            json={"name": "Retained category"},
        )
    ).json()
    category_b = (
        await owner.post(
            f"/api/v1/collections/{collection_b['id']}/categories",
            headers=headers,
            json={"name": "Retained category"},
        )
    ).json()
    retained = await owner.post(
        f"/api/v1/collections/{collection_a['id']}/items",
        headers=headers,
        json={"name": "Retained inactive assignment", "category_id": category_a["id"]},
    )
    assert retained.status_code == 201
    retained_id = retained.json()["id"]
    unrelated = await owner.post(
        f"/api/v1/collections/{collection_b['id']}/items",
        headers=headers,
        json={"name": "Other collection item", "category_id": category_b["id"]},
    )
    assert unrelated.status_code == 201
    unassigned = await owner.post(
        f"/api/v1/collections/{collection_a['id']}/items",
        headers=headers,
        json={"name": "Unassigned item"},
    )
    assert unassigned.status_code == 201

    deactivated = await owner.patch(
        f"/api/v1/collections/{collection_a['id']}/categories/{category_a['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    read_cases: list[tuple[str, list[tuple[str, str]] | dict[str, str]]] = [
        (
            f"/api/v1/collections/{collection_a['id']}/items",
            {"category_id": category_a["id"], "sort_by": "name", "sort_direction": "asc"},
        ),
        (
            "/api/v1/search/items",
            [
                ("scope", "selected"),
                ("collection_id", collection_a["id"]),
                ("category_id", category_a["id"]),
                ("sort_by", "name"),
                ("sort_direction", "asc"),
            ],
        ),
        (
            "/api/v1/search/items",
            [
                ("scope", "selected"),
                ("collection_id", collection_a["id"]),
                ("collection_id", collection_b["id"]),
                ("category_id", category_a["id"]),
                ("sort_by", "name"),
                ("sort_direction", "asc"),
            ],
        ),
        (
            "/api/v1/search/items",
            {
                "scope": "all",
                "category_id": category_a["id"],
                "sort_by": "name",
                "sort_direction": "asc",
            },
        ),
    ]
    for endpoint, params in read_cases:
        response = await owner.get(endpoint, params=params)
        assert response.status_code == 200, (endpoint, params, response.text)
        assert response.json()["total"] == 1
        assert [row["id"] for row in response.json()["items"]] == [retained_id]

    single_categories = await owner.get(f"/api/v1/collections/{collection_a['id']}/categories")
    assert any(
        row["id"] == category_a["id"] and row["is_active"] is False
        for row in single_categories.json()
    )
    scoped_categories = await owner.get(
        "/api/v1/collection-categories",
        params=[
            ("scope", "selected"),
            ("collection_id", collection_a["id"]),
            ("collection_id", collection_b["id"]),
        ],
    )
    assert any(
        row["id"] == category_a["id"]
        and row["collection_id"] == collection_a["id"]
        and row["is_active"] is False
        for row in scoped_categories.json()
    )

    out_of_scope = await owner.get(
        "/api/v1/search/items",
        params=[
            ("scope", "selected"),
            ("collection_id", collection_a["id"]),
            ("category_id", category_b["id"]),
        ],
    )
    assert out_of_scope.status_code == 422
    assert out_of_scope.json()["detail"]["code"] == "ITEM_CATEGORY_INVALID"
    missing = await owner.get(
        "/api/v1/search/items",
        params={"scope": "all", "category_id": str(uuid4())},
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "ITEM_CATEGORY_INVALID"

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as foreign:
        foreign_headers = await _register_verify_login(
            foreign, database, settings, email="inactive-category-foreign5@example.com"
        )
        foreign_collection = (await foreign.get("/api/v1/collections")).json()[0]
        foreign_category = await foreign.post(
            f"/api/v1/collections/{foreign_collection['id']}/categories",
            headers=foreign_headers,
            json={"name": "Foreign category"},
        )
        assert foreign_category.status_code == 201
        foreign_filter = await owner.get(
            "/api/v1/search/items",
            params={"scope": "all", "category_id": foreign_category.json()["id"]},
        )
        assert foreign_filter.status_code == 422
        assert foreign_filter.json()["detail"]["code"] == "ITEM_CATEGORY_INVALID"

    rejected_create = await owner.post(
        f"/api/v1/collections/{collection_a['id']}/items",
        headers=headers,
        json={"name": "Rejected inactive assignment", "category_id": category_a["id"]},
    )
    assert rejected_create.status_code == 422
    rejected_change = await owner.patch(
        f"/api/v1/items/{unassigned.json()['id']}",
        headers=headers,
        json={"category_id": category_a["id"]},
    )
    assert rejected_change.status_code == 422
    retained_edit = await owner.patch(
        f"/api/v1/items/{retained_id}",
        headers=headers,
        json={"name": "Retained inactive assignment updated"},
    )
    assert retained_edit.status_code == 200
    assert retained_edit.json()["category_id"] == category_a["id"]


@pytest.mark.integration
async def test_conversion_mapping_targets_roles_acquisition_idempotency_and_concurrency(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    client, database, settings, _app = phase5_context
    headers = await _register_verify_login(client, database, settings, email="convert5@example.com")
    default_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    second = await client.post("/api/v1/collections", headers=headers, json={"name": "Duplicates"})
    second_id = second.json()["id"]
    wanted = await client.post(
        "/api/v1/wishlist",
        headers=headers,
        json={
            "name": "Desired trolleybus",
            "manufacturer": "Wishlist maker",
            "model_number": "W-10",
            "article_number": "ART-10",
            "series": "Wishlist series",
            "scale": "1:43",
            "desired_variant": "wanted variant only",
            "desired_condition": "mint wanted",
            "maximum_price": "500",
            "currency": "EUR",
            "target_collection_id": second_id,
        },
    )
    wishlist_id = wanted.json()["id"]
    payload = {
        "holding_role": "duplicate",
        "condition": "good",
        "acquisition": {
            "acquisition_type": "gift",
            "date": {
                "start": "2026-08-01",
                "end": None,
                "precision": "exact_day",
                "display_text": None,
            },
            "seller_name": "Private source",
            "source": "Collector fair",
            "price": "75.25",
            "currency": "USD",
            "notes": "actual acquisition",
        },
    }
    first, second_attempt = await asyncio.gather(
        client.post(f"/api/v1/wishlist/{wishlist_id}/convert", headers=headers, json=payload),
        client.post(f"/api/v1/wishlist/{wishlist_id}/convert", headers=headers, json=payload),
    )
    assert first.status_code == second_attempt.status_code == 200
    ids = {first.json()["collection_item"]["id"], second_attempt.json()["collection_item"]["id"]}
    assert len(ids) == 1
    assert {first.json()["already_fulfilled"], second_attempt.json()["already_fulfilled"]} == {
        False,
        True,
    }
    created = first.json()["collection_item"]
    assert created["collection_id"] == second_id
    assert created["holding_role"] == "duplicate"
    assert created["condition"] == "good"
    assert created["model_manufacturer"] == "Wishlist maker"
    assert created["series"] == "Wishlist series"
    assert created["description"] is None and created["private_notes"] is None

    async with database.sessions() as session:
        item_count = await session.scalar(
            select(func.count()).select_from(CollectionItem).where(CollectionItem.id.in_(ids))
        )
        acquisition = (
            await session.execute(
                select(Acquisition).where(Acquisition.collection_item_id.in_(ids))
            )
        ).scalar_one()
        fulfilled = (
            await session.execute(select(WishlistItem).where(WishlistItem.id == wishlist_id))
        ).scalar_one()
    assert item_count == 1
    assert acquisition.price == 75.25 and acquisition.currency == "USD"
    assert str(fulfilled.fulfilled_collection_item_id) in ids
    fulfilled_view = await client.get("/api/v1/wishlist", params={"state": "fulfilled"})
    assert [row["id"] for row in fulfilled_view.json()["items"]] == [wishlist_id]

    no_details = await client.post("/api/v1/wishlist", headers=headers, json={"name": "No details"})
    converted = await client.post(
        f"/api/v1/wishlist/{no_details.json()['id']}/convert", headers=headers, json={}
    )
    assert converted.status_code == 200
    assert converted.json()["collection_item"]["collection_id"] == default_id
    assert converted.json()["collection_item"]["holding_role"] == "collection"
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(Acquisition)
                .where(Acquisition.collection_item_id == converted.json()["collection_item"]["id"])
            )
        ) == 0

    archived_target = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Archived target"}
    )
    archived_target_id = archived_target.json()["id"]
    archive_preference = await client.post(
        "/api/v1/wishlist",
        headers=headers,
        json={"name": "Falls back safely", "target_collection_id": archived_target_id},
    )
    assert (
        await client.post(
            f"/api/v1/collections/{archived_target_id}/archive", headers=headers, json={}
        )
    ).status_code == 200
    rejected_create = await client.post(
        "/api/v1/wishlist",
        headers=headers,
        json={"name": "Rejected preference", "target_collection_id": archived_target_id},
    )
    assert rejected_create.status_code == 409
    rejected_explicit = await client.post(
        f"/api/v1/wishlist/{archive_preference.json()['id']}/convert",
        headers=headers,
        json={"target_collection_id": archived_target_id},
    )
    assert rejected_explicit.status_code == 409
    fallback_conversion = await client.post(
        f"/api/v1/wishlist/{archive_preference.json()['id']}/convert",
        headers=headers,
        json={},
    )
    assert fallback_conversion.status_code == 200
    assert fallback_conversion.json()["collection_item"]["collection_id"] == default_id

    explicit_target = await client.post(
        "/api/v1/wishlist", headers=headers, json={"name": "Explicit target"}
    )
    explicitly_converted = await client.post(
        f"/api/v1/wishlist/{explicit_target.json()['id']}/convert",
        headers=headers,
        json={"target_collection_id": second_id, "holding_role": "collection"},
    )
    assert explicitly_converted.status_code == 200
    assert explicitly_converted.json()["collection_item"]["collection_id"] == second_id


@pytest.mark.integration
async def test_fulfilled_wishlist_survives_permanent_collection_item_purge(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    client, database, settings, _app = phase5_context
    headers = await _register_verify_login(
        client, database, settings, email="wishlist-purge@example.com"
    )
    wanted = await client.post(
        "/api/v1/wishlist", headers=headers, json={"name": "Fulfilled then purged"}
    )
    wishlist_id = wanted.json()["id"]
    converted = await client.post(
        f"/api/v1/wishlist/{wishlist_id}/convert", headers=headers, json={}
    )
    assert converted.status_code == 200
    item_id = converted.json()["collection_item"]["id"]
    fulfilled_at = converted.json()["wishlist"]["fulfilled_at"]
    historical_date = {
        "start": "2026-08-28",
        "end": None,
        "precision": "exact_day",
        "display_text": "28 August 2026",
    }
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "gift", "date": historical_date, "confirmed": True},
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200
    removed, _ = await remove_item(client, headers, item_id, purpose="terminal_archive")
    assert removed.status_code == 200

    async with database.sessions.begin() as session:
        await session.execute(
            text(
                "UPDATE collection_items SET purge_after = clock_timestamp() - interval '1 second' "
                "WHERE id = :item_id"
            ),
            {"item_id": item_id},
        )
        await session.execute(
            text(
                "UPDATE background_jobs SET run_after = clock_timestamp() "
                "WHERE kind = 'purge_collection_item'"
            )
        )

    worker = Worker(database.sessions, settings, NoEmail())
    for _ in range(10):
        await worker.run_once()
        async with database.sessions() as session:
            if await session.get(CollectionItem, UUID(item_id)) is None:
                break
    else:
        raise AssertionError("CollectionItem purge did not complete")

    fulfilled_view = await client.get("/api/v1/wishlist", params={"state": "fulfilled"})
    assert fulfilled_view.status_code == 200
    survivor = next(row for row in fulfilled_view.json()["items"] if row["id"] == wishlist_id)
    assert survivor["state"] == "fulfilled"
    assert survivor["fulfilled_at"] == fulfilled_at
    assert survivor["fulfilled_collection_item_id"] is None
    assert (
        await client.post(f"/api/v1/wishlist/{wishlist_id}/convert", headers=headers, json={})
    ).status_code == 409


@pytest.mark.integration
async def test_conversion_rolls_back_when_acquisition_insert_fails(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    client, database, settings, _app = phase5_context
    headers = await _register_verify_login(
        client, database, settings, email="rollback5@example.com"
    )
    wanted = await client.post("/api/v1/wishlist", headers=headers, json={"name": "Rollback model"})
    wishlist_id = wanted.json()["id"]
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "CREATE FUNCTION phase5_reject_acquisition() RETURNS trigger LANGUAGE plpgsql "
                "AS 'BEGIN RAISE EXCEPTION ''phase5 forced rollback''; END'"
            )
        )
        await connection.execute(
            text(
                "CREATE TRIGGER phase5_reject_acquisition BEFORE INSERT ON acquisitions "
                "FOR EACH ROW EXECUTE FUNCTION phase5_reject_acquisition()"
            )
        )
    try:
        with pytest.raises(Exception, match="phase5 forced rollback"):
            await client.post(
                f"/api/v1/wishlist/{wishlist_id}/convert",
                headers=headers,
                json={"acquisition": {"acquisition_type": "other"}},
            )
    finally:
        async with database.engine.begin() as connection:
            await connection.execute(text("DROP TRIGGER phase5_reject_acquisition ON acquisitions"))
            await connection.execute(text("DROP FUNCTION phase5_reject_acquisition()"))
    async with database.sessions() as session:
        row = (
            await session.execute(select(WishlistItem).where(WishlistItem.id == wishlist_id))
        ).scalar_one()
        orphan_count = await session.scalar(
            select(func.count())
            .select_from(CollectionItem)
            .where(CollectionItem.name == "Rollback model")
        )
    assert row.fulfilled_at is None and row.fulfilled_collection_item_id is None
    assert orphan_count == 0


@pytest.mark.integration
async def test_marque_query_matches_the_same_models_in_shelf_collection_and_wishlist(
    phase5_context: tuple[AsyncClient, Database, Settings, FastAPI],
) -> None:
    owner, database, settings, _app = phase5_context
    headers = await _register_verify_login(owner, database, settings, email="marque@example.com")
    collection = (await owner.get("/api/v1/collections")).json()[0]["id"]
    items = f"/api/v1/collections/{collection}/items"
    wishlist = "/api/v1/wishlist"
    for name in ("ЛуАЗ-969", "УАЗ-469Б", "КуАЗ-985", "КамАЗ-5320", "МАЗ-500"):
        for endpoint in (items, wishlist):
            result = await owner.post(endpoint, headers=headers, json={"name": name})
            assert result.status_code == 201, result.text
    for endpoint in (items, wishlist, "/api/v1/search/items", "/api/v1/search/shelf"):
        for query, expected in {
            "УАЗ": "УАЗ-469Б",
            "UAZ469": "УАЗ-469Б",
            "LuAZ": "ЛуАЗ-969",
            "мАз": "МАЗ-500",
            "КамАЗ": "КамАЗ-5320",
        }.items():
            result = await owner.get(endpoint, params={"q": query})
            assert result.status_code == 200
            assert [r["name"] for r in result.json()["items"]] == [expected], (endpoint, query)
