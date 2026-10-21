"""Real-PostgreSQL Phase 5 Wishlist, conversion, and personal-search tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url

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
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-10-17",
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
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/soft-delete", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200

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
