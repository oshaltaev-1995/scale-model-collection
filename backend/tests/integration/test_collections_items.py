"""Real-PostgreSQL Phase 2 collection and personal-item acceptance tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    BackgroundJob,
    Collection,
    CollectionItem,
    ExportJob,
    ImportJob,
    ItemCharacteristicValue,
    PackagingRecord,
    User,
)
from scale_model_collection.security import decrypt_job_payload

ORIGIN = "http://testserver"
TABLES = (
    "auth_rate_limits, audit_events, background_jobs, password_reset_tokens, "
    "email_verification_tokens, sessions, item_characteristic_values, packaging_records, "
    "acquisitions, collection_items, characteristic_definitions, collection_categories, "
    "collections, users"
)


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def phase2_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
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
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


async def _headers(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN") or "",
        "Content-Type": "application/json",
    }


async def _register_verify_login(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    locale: str = "en",
) -> dict[str, str]:
    headers = await _headers(client)
    registered = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for phase two",
            "preferred_locale": locale,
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
    verified = await client.post(
        "/api/v1/auth/verify-email", headers=headers, json={"token": token}
    )
    assert verified.status_code == 200
    logged_in = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": email, "password": "a secure password for phase two"},
    )
    assert logged_in.status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN") or "",
        "Content-Type": "application/json",
    }


@pytest.mark.integration
async def test_locale_default_multiple_collections_and_concurrent_default_switch(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(
        client, database, settings, email="owner@example.com", locale="ru"
    )
    collections = (await client.get("/api/v1/collections")).json()
    assert len(collections) == 1
    assert collections[0]["name"] == "Моя коллекция"
    assert collections[0]["slug"] == "моя-коллекция"
    assert collections[0]["archived_at"] is None
    assert collections[0]["created_at"] and collections[0]["updated_at"]

    first = await client.post(
        "/api/v1/collections",
        headers=headers,
        json={"name": "1:43", "description": "Primary scale"},
    )
    second = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Railway models"}
    )
    assert first.status_code == second.status_code == 201

    results = await asyncio.gather(
        client.post(f"/api/v1/collections/{first.json()['id']}/default", headers=headers, json={}),
        client.post(f"/api/v1/collections/{second.json()['id']}/default", headers=headers, json={}),
    )
    assert all(response.status_code == 200 for response in results)
    async with database.sessions() as session:
        user_id = await session.scalar(select(User.id).where(User.email == "owner@example.com"))
        count = await session.scalar(
            select(func.count())
            .select_from(Collection)
            .where(Collection.owner_user_id == user_id, Collection.is_default.is_(True))
        )
        user = await session.scalar(select(User).where(User.id == user_id))
        default_id = await session.scalar(
            select(Collection.id).where(
                Collection.owner_user_id == user_id, Collection.is_default.is_(True)
            )
        )
    assert count == 1
    assert user is not None and user.default_collection_id == default_id


@pytest.mark.integration
async def test_collection_slugs_are_stable_unicode_safe_and_owner_scoped(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase2_context
    headers = await _register_verify_login(owner, database, settings, email="slug@example.com")
    first = await owner.post(
        "/api/v1/collections", headers=headers, json={"name": "Модели СССР!!!"}
    )
    collision = await owner.post(
        "/api/v1/collections", headers=headers, json={"name": "Модели---СССР"}
    )
    fallback = await owner.post("/api/v1/collections", headers=headers, json={"name": "🚗🚙"})
    maximum = await owner.post("/api/v1/collections", headers=headers, json={"name": "А" * 200})
    assert first.json()["slug"] == "модели-ссср"
    assert collision.json()["slug"] == "модели-ссср-2"
    assert fallback.json()["slug"] == "collection"
    assert len(maximum.json()["slug"]) == 160
    renamed = await owner.patch(
        f"/api/v1/collections/{first.json()['id']}",
        headers=headers,
        json={"name": "Entirely new name"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["slug"] == "модели-ссср"

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as other:
        other_headers = await _register_verify_login(
            other, database, settings, email="slug-other@example.com"
        )
        same = await other.post(
            "/api/v1/collections", headers=other_headers, json={"name": "Модели СССР"}
        )
        assert same.json()["slug"] == "модели-ссср"


@pytest.mark.integration
async def test_collection_archive_restore_active_targets_and_history_readability(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="archive@example.com")
    default_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Historical shelf"}
    )
    collection_id = collection.json()["id"]
    item = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Preserved item"},
    )
    assert item.status_code == 201

    rejected_default = await client.post(
        f"/api/v1/collections/{default_id}/archive", headers=headers, json={}
    )
    assert rejected_default.status_code == 409
    assert rejected_default.json()["detail"]["code"] == "COLLECTION_DEFAULT_ARCHIVE_FORBIDDEN"

    archived = await client.post(
        f"/api/v1/collections/{collection_id}/archive", headers=headers, json={}
    )
    assert archived.status_code == 200 and archived.json()["archived_at"] is not None
    archived_at = archived.json()["archived_at"]
    repeated = await client.post(
        f"/api/v1/collections/{collection_id}/archive", headers=headers, json={}
    )
    assert repeated.status_code == 200 and repeated.json()["archived_at"] == archived_at
    assert (await client.get(f"/api/v1/collections/{collection_id}")).status_code == 200
    assert (await client.get(f"/api/v1/items/{item.json()['id']}")).status_code == 200

    create_rejected = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Must not be added"},
    )
    assert create_rejected.status_code == 409
    assert create_rejected.json()["detail"]["code"] == "COLLECTION_ARCHIVED_TARGET_FORBIDDEN"
    default_rejected = await client.post(
        f"/api/v1/collections/{collection_id}/default", headers=headers, json={}
    )
    assert default_rejected.status_code == 409
    assert default_rejected.json()["detail"]["code"] == "COLLECTION_ARCHIVED_DEFAULT_FORBIDDEN"

    renamed = await client.patch(
        f"/api/v1/collections/{collection_id}",
        headers=headers,
        json={"name": "Corrected historical shelf"},
    )
    assert renamed.status_code == 200 and renamed.json()["slug"] == "historical-shelf"
    restored = await client.post(
        f"/api/v1/collections/{collection_id}/restore", headers=headers, json={}
    )
    assert restored.status_code == 200 and restored.json()["archived_at"] is None
    repeated_restore = await client.post(
        f"/api/v1/collections/{collection_id}/restore", headers=headers, json={}
    )
    assert repeated_restore.status_code == 200 and repeated_restore.json()["archived_at"] is None


@pytest.mark.integration
async def test_collection_delete_preserves_import_and_export_history(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="jobs@example.com")
    import_collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Imported shelf"}
    )
    export_collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Exported shelf"}
    )
    async with database.sessions() as session:
        owner_id = await session.scalar(select(User.id).where(User.email == "jobs@example.com"))
        assert owner_id is not None
        import_job = ImportJob(
            owner_user_id=owner_id,
            target_collection_id=UUID(import_collection.json()["id"]),
            original_filename="history.xlsx",
            source_storage_key="imports/history/source.xlsx",
            source_expires_at=datetime.now(UTC) + timedelta(days=1),
        )
        export_job = ExportJob(
            owner_user_id=owner_id,
            scope="collection",
            collection_id=UUID(export_collection.json()["id"]),
        )
        session.add_all([import_job, export_job])
        await session.commit()
        import_job_id, export_job_id = import_job.id, export_job.id

    for collection_id in (import_collection.json()["id"], export_collection.json()["id"]):
        rejected = await client.delete(f"/api/v1/collections/{collection_id}", headers=headers)
        assert rejected.status_code == 409
        assert rejected.json()["detail"]["code"] == "COLLECTION_TRANSFER_HISTORY_EXISTS"
    async with database.sessions() as session:
        assert await session.get(ImportJob, import_job_id) is not None
        assert await session.get(ExportJob, export_job_id) is not None


@pytest.mark.integration
async def test_concurrent_item_create_and_collection_delete_settle_without_server_error(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="race@example.com")
    collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Concurrent target"}
    )
    collection_id = collection.json()["id"]
    created, deleted = await asyncio.gather(
        client.post(
            f"/api/v1/collections/{collection_id}/items",
            headers=headers,
            json={"name": "Racing item"},
        ),
        client.delete(f"/api/v1/collections/{collection_id}", headers=headers),
    )
    assert (created.status_code, deleted.status_code) in {(201, 409), (404, 204)}


@pytest.mark.integration
async def test_collection_deletion_requires_owned_empty_non_default_collection(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="owner@example.com")
    default_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    rejected_default = await client.delete(f"/api/v1/collections/{default_id}", headers=headers)
    assert rejected_default.status_code == 409
    assert rejected_default.json()["detail"]["code"] == "COLLECTION_DEFAULT_DELETE_FORBIDDEN"

    empty = await client.post("/api/v1/collections", headers=headers, json={"name": "Empty"})
    empty_id = empty.json()["id"]
    deleted = await client.delete(f"/api/v1/collections/{empty_id}", headers=headers)
    assert deleted.status_code == 204
    assert (await client.get(f"/api/v1/collections/{empty_id}")).status_code == 404

    non_empty = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Has an item"}
    )
    non_empty_id = non_empty.json()["id"]
    item = await client.post(
        f"/api/v1/collections/{non_empty_id}/items",
        headers=headers,
        json={"name": "Preserved physical item"},
    )
    assert item.status_code == 201
    rejected_non_empty = await client.delete(f"/api/v1/collections/{non_empty_id}", headers=headers)
    assert rejected_non_empty.status_code == 409
    assert rejected_non_empty.json()["detail"]["code"] == "COLLECTION_NOT_EMPTY"
    assert (await client.get(f"/api/v1/items/{item.json()['id']}")).status_code == 200

    async with database.sessions() as session:
        audit_event = await session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "collection.deleted", AuditEvent.resource_id == empty_id
            )
        )
        assert audit_event is not None


@pytest.mark.integration
async def test_minimal_and_rich_items_role_dates_packaging_acquisition_and_filters(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="owner@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    category = await client.post(
        f"/api/v1/collections/{collection_id}/categories",
        headers=headers,
        json={"name": "Rare", "sort_order": 1},
    )
    assert category.status_code == 201
    second_collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Other scale"}
    )
    cross_collection_category = await client.post(
        f"/api/v1/collections/{second_collection.json()['id']}/items",
        headers=headers,
        json={"name": "Wrong category", "category_id": category.json()["id"]},
    )
    assert cross_collection_category.status_code == 422
    definition = await client.post(
        f"/api/v1/collections/{collection_id}/characteristics",
        headers=headers,
        json={
            "name": "Factory variation",
            "value_type": "select",
            "options": ["A", "B"],
            "sort_order": 0,
        },
    )
    assert definition.status_code == 201

    minimal = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Unnamed discovery"},
    )
    assert minimal.status_code == 201
    assert minimal.json()["lifecycle_status"] == "owned"
    assert minimal.json()["holding_role"] == "collection"

    rich = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": "Special model",
            "model_manufacturer": "Example Works",
            "prototype_brand": "Example",
            "prototype_model": "Roadster",
            "vehicle_type": "car",
            "scale": "1:87",
            "colour": "red",
            "condition": "excellent",
            "category_id": category.json()["id"],
            "production_date": {
                "start": "1980-01-01",
                "end": "1989-12-31",
                "precision": "range",
                "display_text": "approximately the 1980s",
            },
            "description": "A physical model description",
            "private_notes": "Private provenance notes",
        },
    )
    assert rich.status_code == 201, rich.text
    item_id = rich.json()["id"]

    acquisition = await client.put(
        f"/api/v1/items/{item_id}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "purchase",
            "date": {
                "start": "2020-05-01",
                "end": "2020-05-31",
                "precision": "month",
                "display_text": "May 2020",
            },
            "seller_name": "Specialist seller",
            "source": "fair",
            "price": "12.3400",
            "currency": "eur",
        },
    )
    assert acquisition.status_code == 200, acquisition.text
    assert acquisition.json()["price"] == "12.3400"
    packaging = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json={
            "presence": "present",
            "kind": "original",
            "condition": "normal",
            "description": "Original box",
            "acquired_date": {
                "start": "2021-01-01",
                "end": "2021-12-31",
                "precision": "year",
                "display_text": "2021",
            },
            "seller_name": "Another seller",
            "acquisition_price": "3.0000",
            "currency": "EUR",
        },
    )
    assert packaging.status_code == 201, packaging.text
    characteristics = await client.put(
        f"/api/v1/items/{item_id}/characteristics",
        headers=headers,
        json={"values": [{"definition_id": definition.json()["id"], "value": "B"}]},
    )
    assert characteristics.status_code == 200
    deactivated_category = await client.patch(
        f"/api/v1/collections/{collection_id}/categories/{category.json()['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivated_category.status_code == 200
    retained_category = await client.patch(
        f"/api/v1/items/{item_id}",
        headers=headers,
        json={"name": "Special model, documented", "category_id": category.json()["id"]},
    )
    assert retained_category.status_code == 200
    canonical_year_update = await client.patch(
        f"/api/v1/items/{item_id}",
        headers=headers,
        json={
            "name": "Special model, documented",
            "production_date": {
                "start": "1978-01-01",
                "end": "1978-12-31",
                "precision": "year",
                "display_text": "1978",
            },
        },
    )
    assert canonical_year_update.status_code == 200, canonical_year_update.text
    rejected_incomplete_year = await client.patch(
        f"/api/v1/items/{item_id}",
        headers=headers,
        json={
            "production_date": {
                "start": "1978-06-15",
                "end": None,
                "precision": "year",
                "display_text": "1978",
            }
        },
    )
    assert rejected_incomplete_year.status_code == 422
    deactivated_definition = await client.patch(
        f"/api/v1/collections/{collection_id}/characteristics/{definition.json()['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivated_definition.status_code == 200
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/characteristics", headers=headers, json={"values": []}
        )
    ).status_code == 200
    retained_values = await client.get(f"/api/v1/items/{item_id}/characteristics")
    assert len(retained_values.json()) == 1

    moved = await client.post(
        f"/api/v1/items/{item_id}/holding-role",
        headers=headers,
        json={"holding_role": "duplicate"},
    )
    assert moved.status_code == 200
    assert moved.json()["lifecycle_status"] == "owned"
    assert moved.json()["holding_role"] == "duplicate"
    filtered = await client.get(
        f"/api/v1/collections/{collection_id}/items",
        params={"role": "duplicate", "q": "special", "scale": "1:87"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    rejected_lifecycle = await client.patch(
        f"/api/v1/items/{item_id}",
        headers=headers,
        json={"lifecycle_status": "sold"},
    )
    assert rejected_lifecycle.status_code == 422
    invalid_date = await client.patch(
        f"/api/v1/items/{item_id}",
        headers=headers,
        json={
            "production_date": {
                "start": "2020-02-01",
                "end": "2020-02-28",
                "precision": "year",
            }
        },
    )
    assert invalid_date.status_code == 422
    async with database.sessions() as session:
        stored = await session.scalar(select(CollectionItem).where(CollectionItem.id == item_id))
        assert stored is not None and stored.lifecycle_status == "owned"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(Acquisition)
                .where(Acquisition.collection_item_id == item_id)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(PackagingRecord)
                .where(PackagingRecord.collection_item_id == item_id)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(ItemCharacteristicValue)
                .where(ItemCharacteristicValue.collection_item_id == item_id)
            )
            == 1
        )


@pytest.mark.integration
async def test_tenant_boundaries_apply_to_every_phase2_resource(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase2_context
    owner_headers = await _register_verify_login(
        owner, database, settings, email="owner@example.com"
    )
    collection_id = (await owner.get("/api/v1/collections")).json()[0]["id"]
    item = await owner.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=owner_headers,
        json={"name": "Private item"},
    )
    category = await owner.post(
        f"/api/v1/collections/{collection_id}/categories",
        headers=owner_headers,
        json={"name": "Private category"},
    )

    other = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        other_headers = await _register_verify_login(
            other, database, settings, email="other@example.com"
        )
        assert (await other.get(f"/api/v1/collections/{collection_id}")).status_code == 404
        assert (
            await other.patch(
                f"/api/v1/collections/{collection_id}",
                headers=other_headers,
                json={"name": "stolen"},
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/collections/{collection_id}/default", headers=other_headers, json={}
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/collections/{collection_id}/archive", headers=other_headers, json={}
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/collections/{collection_id}/restore", headers=other_headers, json={}
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/collections/{collection_id}/items",
                headers=other_headers,
                json={"name": "stolen"},
            )
        ).status_code == 404
        assert (
            await other.delete(f"/api/v1/collections/{collection_id}", headers=other_headers)
        ).status_code == 404
        assert (await other.get(f"/api/v1/items/{item.json()['id']}")).status_code == 404
        response = await other.patch(
            f"/api/v1/collections/{collection_id}/categories/{category.json()['id']}",
            headers=other_headers,
            json={"name": "stolen"},
        )
        assert response.status_code == 404
    finally:
        await other.aclose()


@pytest.mark.integration
async def test_p2_8_text_search_parity_normalized_filters_and_composition(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(
        client, database, settings, email="search-owner@example.com"
    )
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    created = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": "Parity flagship",
            "prototype_brand": "Volga Brand",
            "prototype_model": "Prototype Meteor",
            "model_manufacturer": "Example Works",
            "model_number": "MODEL-778",
            "article_number": "ARTICLE-991",
            "series": "Classic Series",
            "scale": "H0",
            "vehicle_type": "Railway",
            "description": "Documented exhibition history",
            "private_notes": "Private provenance СЕКРЕТНАЯ",
            "condition": "excellent",
        },
    )
    assert created.status_code == 201, created.text
    expected_id = created.json()["id"]

    terms = [
        "flagship",
        "volga brand",
        "prototype meteor",
        "example works",
        "model-778",
        "article-991",
        "classic series",
        "h0",
        "railway",
        "exhibition history",
        "private provenance",
        "секретная",
    ]
    for term in terms:
        scoped = await client.get(f"/api/v1/collections/{collection_id}/items", params={"q": term})
        personal = await client.get("/api/v1/search/items", params={"q": term})
        assert scoped.status_code == personal.status_code == 200
        assert [row["id"] for row in scoped.json()["items"]] == [expected_id]
        assert [row["id"] for row in personal.json()["items"]] == [expected_id]

    special_names = {
        "%": "Literal 100% model",
        "_": "Literal under_score",
        "\\": "Literal back\\slash",
    }
    for value in special_names.values():
        response = await client.post(
            f"/api/v1/collections/{collection_id}/items", headers=headers, json={"name": value}
        )
        assert response.status_code == 201
    for query, expected_name in special_names.items():
        scoped = await client.get(f"/api/v1/collections/{collection_id}/items", params={"q": query})
        personal = await client.get("/api/v1/search/items", params={"q": query})
        assert [row["name"] for row in scoped.json()["items"]] == [expected_name]
        assert [row["name"] for row in personal.json()["items"]] == [expected_name]

    all_scoped = await client.get(f"/api/v1/collections/{collection_id}/items", params={"q": "   "})
    all_personal = await client.get("/api/v1/search/items", params={"q": "   "})
    assert all_scoped.json()["total"] == all_personal.json()["total"] == 4

    composed = await client.get(
        f"/api/v1/collections/{collection_id}/items",
        params={
            "q": "parity",
            "manufacturer": "  example works  ",
            "brand": "  VOLGA BRAND ",
            "series": " classic SERIES ",
            "scale": " h0 ",
            "vehicle_type": " RAILWAY ",
            "condition": "excellent",
            "role": "collection",
            "lifecycle": "owned",
        },
    )
    assert composed.status_code == 200
    assert [row["id"] for row in composed.json()["items"]] == [expected_id]

    narrowed = await client.get(
        f"/api/v1/collections/{collection_id}/items",
        params={"brand": "Volga Brand", "series": "Different series"},
    )
    assert narrowed.json()["total"] == 0


@pytest.mark.integration
async def test_p2_8_sorting_is_allowlisted_nulls_last_and_page_stable(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    await _register_verify_login(client, database, settings, email="sort-owner@example.com")
    collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    async with database.sessions() as session:
        collection = await session.get(Collection, collection_id)
        assert collection is not None
        session.add_all(
            [
                CollectionItem(
                    id=UUID("00000000-0000-4000-8000-000000000005"),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name="Alpha",
                    model_manufacturer="Zulu Maker",
                ),
                CollectionItem(
                    id=UUID("00000000-0000-4000-8000-000000000002"),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name="Same",
                    model_manufacturer="Alpha Maker",
                ),
                CollectionItem(
                    id=UUID("00000000-0000-4000-8000-000000000003"),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name="Same",
                    model_manufacturer="Alpha Maker",
                ),
                CollectionItem(
                    id=UUID("00000000-0000-4000-8000-000000000004"),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name="Omega",
                    model_manufacturer="Middle Maker",
                ),
                CollectionItem(
                    id=UUID("00000000-0000-4000-8000-000000000001"),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name="Null maker",
                ),
            ]
        )
        await session.commit()

    endpoint = f"/api/v1/collections/{collection_id}/items"
    ascending = await client.get(
        endpoint, params={"sort_by": "name", "sort_direction": "asc", "page_size": 100}
    )
    descending = await client.get(
        endpoint, params={"sort_by": "name", "sort_direction": "desc", "page_size": 100}
    )
    assert [row["name"] for row in ascending.json()["items"]] == [
        "Alpha",
        "Null maker",
        "Omega",
        "Same",
        "Same",
    ]
    assert [row["name"] for row in descending.json()["items"]] == [
        "Same",
        "Same",
        "Omega",
        "Null maker",
        "Alpha",
    ]
    same_ids = [row["id"] for row in descending.json()["items"] if row["name"] == "Same"]
    assert same_ids == sorted(same_ids)

    manufacturers = await client.get(
        endpoint,
        params={"sort_by": "manufacturer", "sort_direction": "asc", "page_size": 100},
    )
    assert manufacturers.json()["items"][-1]["model_manufacturer"] is None

    pages: list[str] = []
    for page in (1, 2, 3):
        response = await client.get(
            endpoint,
            params={
                "sort_by": "name",
                "sort_direction": "asc",
                "page": page,
                "page_size": 2,
            },
        )
        pages.extend(row["id"] for row in response.json()["items"])
    assert pages == [row["id"] for row in ascending.json()["items"]]
    assert len(pages) == len(set(pages)) == 5


@pytest.mark.integration
async def test_post_p2_model_number_sort_is_natural_composable_and_page_stable(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    await _register_verify_login(client, database, settings, email="natural-sort@example.com")
    collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    values = (
        ("00000000-0000-4000-8000-000000000011", "Latin A1", "A1", "Latin"),
        ("00000000-0000-4000-8000-000000000012", "Latin A2 first", "A2", "Latin"),
        ("00000000-0000-4000-8000-000000000013", "Latin A10", "A10", "Latin"),
        ("00000000-0000-4000-8000-000000000014", "Latin A10a", "A10a", "Latin"),
        ("00000000-0000-4000-8000-000000000015", "Latin A10b", "A10b", "Latin"),
        ("00000000-0000-4000-8000-000000000016", "Latin free text", "Special", "Latin"),
        ("00000000-0000-4000-8000-000000000017", "Latin blank", "   ", "Latin"),
        ("00000000-0000-4000-8000-000000000018", "Latin missing", None, "Latin"),
        ("00000000-0000-4000-8000-000000000019", "Latin A2 second", "A2", "Latin"),
        ("00000000-0000-4000-8000-000000000021", "Cyrillic A1", "А1", "Cyrillic"),
        ("00000000-0000-4000-8000-000000000022", "Cyrillic A2", "А2", "Cyrillic"),
        ("00000000-0000-4000-8000-000000000023", "Cyrillic A10", "А10", "Cyrillic"),
        ("00000000-0000-4000-8000-000000000031", "Numeric 1", "1", "Numeric"),
        ("00000000-0000-4000-8000-000000000032", "Numeric 2", "2", "Numeric"),
        ("00000000-0000-4000-8000-000000000033", "Numeric 10", "10", "Numeric"),
    )
    async with database.sessions() as session:
        collection = await session.get(Collection, collection_id)
        assert collection is not None
        session.add_all(
            [
                CollectionItem(
                    id=UUID(item_id),
                    owner_user_id=collection.owner_user_id,
                    collection_id=collection_id,
                    name=name,
                    model_number=model_number,
                    model_manufacturer=manufacturer,
                )
                for item_id, name, model_number, manufacturer in values
            ]
        )
        await session.commit()

    endpoint = f"/api/v1/collections/{collection_id}/items"

    async def sorted_models(manufacturer: str, direction: str = "asc") -> list[str | None]:
        response = await client.get(
            endpoint,
            params={
                "manufacturer": manufacturer,
                "q": manufacturer,
                "sort_by": "model_number",
                "sort_direction": direction,
                "page_size": 100,
            },
        )
        assert response.status_code == 200
        return [row["model_number"] for row in response.json()["items"]]

    assert await sorted_models("Latin") == [
        "A1",
        "A2",
        "A2",
        "A10",
        "A10a",
        "A10b",
        "Special",
        "   ",
        None,
    ]
    assert await sorted_models("Latin", "desc") == [
        "A10b",
        "A10a",
        "A10",
        "A2",
        "A2",
        "A1",
        "Special",
        "   ",
        None,
    ]
    assert await sorted_models("Cyrillic") == ["А1", "А2", "А10"]
    assert await sorted_models("Numeric") == ["1", "2", "10"]

    expected_ids: list[str] = []
    for page in range(1, 6):
        response = await client.get(
            endpoint,
            params={
                "manufacturer": "Latin",
                "sort_by": "model_number",
                "sort_direction": "asc",
                "page": page,
                "page_size": 2,
            },
        )
        expected_ids.extend(row["id"] for row in response.json()["items"])
    assert len(expected_ids) == len(set(expected_ids)) == 9
    duplicate_ids = [
        item_id
        for item_id in expected_ids
        if item_id
        in {
            "00000000-0000-4000-8000-000000000012",
            "00000000-0000-4000-8000-000000000019",
        }
    ]
    assert duplicate_ids == sorted(duplicate_ids)


@pytest.mark.integration
async def test_post_p2_item_visual_shade_is_optional_normalized_and_owner_safe(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase2_context
    headers = await _register_verify_login(
        owner, database, settings, email="colour-owner@example.com"
    )
    collection_id = (await owner.get("/api/v1/collections")).json()[0]["id"]
    created = await owner.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Custom shade", "colour": "Deep green", "colour_hex": "#1a2b3c"},
    )
    assert created.status_code == 201
    assert created.json()["colour"] == "Deep green"
    assert created.json()["colour_hex"] == "#1A2B3C"
    item_id = created.json()["id"]

    for malformed in ("red", "#1234", "#GG0000", " #112233"):
        rejected = await owner.patch(
            f"/api/v1/items/{item_id}",
            headers=headers,
            json={"colour_hex": malformed},
        )
        assert rejected.status_code == 422

    reset = await owner.patch(
        f"/api/v1/items/{item_id}", headers=headers, json={"colour_hex": None}
    )
    assert reset.status_code == 200
    assert reset.json()["colour"] == "Deep green"
    assert reset.json()["colour_hex"] is None

    other = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        other_headers = await _register_verify_login(
            other, database, settings, email="colour-other@example.com"
        )
        foreign = await other.patch(
            f"/api/v1/items/{item_id}",
            headers=other_headers,
            json={"colour_hex": "#ABCDEF"},
        )
        assert foreign.status_code == 404
        assert foreign.json()["detail"]["code"] == "RESOURCE_NOT_FOUND"
    finally:
        await other.aclose()


@pytest.mark.integration
async def test_p2_8_rejects_invalid_queries_and_foreign_collection_scope(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase2_context
    await _register_verify_login(owner, database, settings, email="query-owner@example.com")
    collection_id = (await owner.get("/api/v1/collections")).json()[0]["id"]
    endpoint = f"/api/v1/collections/{collection_id}/items"
    for params in (
        {"sort_by": "raw sql"},
        {"sort_direction": "sideways"},
        {"lifecycle": "other"},
        {"condition": "restored"},
    ):
        assert (await owner.get(endpoint, params=params)).status_code == 422

    other = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        await _register_verify_login(other, database, settings, email="query-other@example.com")
        foreign_collection_id = (await other.get("/api/v1/collections")).json()[0]["id"]
        foreign = await owner.get(f"/api/v1/collections/{foreign_collection_id}/items")
        assert foreign.status_code == 404
        assert foreign.json()["detail"]["code"] == "RESOURCE_NOT_FOUND"
    finally:
        await other.aclose()


@pytest.mark.integration
async def test_r3d_single_collection_navigator_contract(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase2_context
    headers = await _register_verify_login(owner, database, settings, email="r3d@example.com")
    collection_id = UUID((await owner.get("/api/v1/collections")).json()[0]["id"])
    endpoint = f"/api/v1/collections/{collection_id}/items"

    created = await owner.post(
        endpoint,
        headers=headers,
        json={
            "name": "Issue seven",
            "model_number": " A2 ",
            "issue_number": " 007 ",
            "series": "Magazine",
            "production_date": {
                "start": "1990-01-01",
                "end": "1990-12-31",
                "precision": "year",
            },
        },
    )
    assert created.status_code == 201
    assert created.json()["issue_number"] == "007"
    first_id = UUID(created.json()["id"])
    acquisition = await owner.put(
        f"/api/v1/items/{first_id}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "gift",
            "date": {
                "start": "2020-01-01",
                "end": "2020-12-31",
                "precision": "year",
            },
            "seller_name": "  Alpha Shop  ",
            "source": None,
            "price": "0",
            "currency": "rub",
            "notes": None,
        },
    )
    assert acquisition.status_code == 200
    assert acquisition.json()["price"] == "0"
    assert acquisition.json()["currency"] == "RUB"

    async with database.sessions() as session:
        collection = await session.get(Collection, collection_id)
        assert collection is not None
        second = CollectionItem(
            id=UUID("00000000-0000-4000-8000-000000000072"),
            owner_user_id=collection.owner_user_id,
            collection_id=collection_id,
            name="Issue plain seven",
            model_number="A20",
            issue_number="7",
            series="Magazine",
            production_precision="unknown",
        )
        third = CollectionItem(
            id=UUID("00000000-0000-4000-8000-000000000073"),
            owner_user_id=collection.owner_user_id,
            collection_id=collection_id,
            name="No acquisition",
            model_number="A2",
        )
        fourth = CollectionItem(
            id=UUID("00000000-0000-4000-8000-000000000074"),
            owner_user_id=collection.owner_user_id,
            collection_id=collection_id,
            name="Range item",
            model_number="B1",
            issue_number="008",
            production_start=date(1989, 1, 1),
            production_end=date(1991, 12, 31),
            production_precision="range",
        )
        fifth = CollectionItem(
            id=UUID("00000000-0000-4000-8000-000000000075"),
            owner_user_id=collection.owner_user_id,
            collection_id=collection_id,
            name="Issue seven copy",
            model_number="A2C",
            issue_number="007",
            series="Magazine",
            production_start=date(1990, 6, 1),
            production_end=date(1990, 6, 30),
            production_precision="month",
        )
        sixth = CollectionItem(
            id=UUID("00000000-0000-4000-8000-000000000076"),
            owner_user_id=collection.owner_user_id,
            collection_id=collection_id,
            name="Approximate production",
            model_number="Special-A",
            issue_number="Special-A",
            production_start=date(1988, 1, 1),
            production_end=date(1992, 12, 31),
            production_precision="approximate",
            production_display_text="circa 1990",
        )
        session.add_all([second, third, fourth, fifth, sixth])
        await session.flush()
        session.add_all(
            [
                Acquisition(
                    collection_item_id=second.id,
                    owner_user_id=collection.owner_user_id,
                    acquisition_type="purchase",
                    date_precision="unknown",
                    seller_name="   ",
                ),
                Acquisition(
                    collection_item_id=fourth.id,
                    owner_user_id=collection.owner_user_id,
                    acquisition_type="purchase",
                    date_start=date(2022, 5, 4),
                    date_precision="exact_day",
                    seller_name="Beta",
                    price=Decimal("10"),
                    currency="EUR",
                ),
                Acquisition(
                    collection_item_id=fifth.id,
                    owner_user_id=collection.owner_user_id,
                    acquisition_type="exchange",
                    date_start=date(2020, 1, 1),
                    date_end=date(2020, 12, 31),
                    date_precision="approximate",
                    date_display_text="circa 2020",
                    seller_name="alpha shop",
                    price=Decimal("0"),
                    currency="RUB",
                ),
                Acquisition(
                    collection_item_id=sixth.id,
                    owner_user_id=collection.owner_user_id,
                    acquisition_type="gift",
                    date_start=date(2021, 3, 1),
                    date_end=date(2021, 3, 31),
                    date_precision="month",
                    seller_name="Gamma",
                    price=Decimal("100"),
                    currency="RUB",
                ),
            ]
        )
        await session.commit()

    async def rows(**params: str | int | None) -> dict[str, Any]:
        response = await owner.get(endpoint, params=params)
        assert response.status_code == 200, response.text
        data = response.json()
        assert isinstance(data, dict)
        return data

    async def names(**params: str | int | None) -> list[str]:
        payload = await rows(**params)
        assert payload["total"] == len(payload["items"])
        return [row["name"] for row in payload["items"]]

    assert set(await names(model_number_exact="a2", page_size=100)) == {
        "No acquisition",
        "Issue seven",
    }
    assert set(await names(issue_number_exact="007", series=" magazine ")) == {
        "Issue seven",
        "Issue seven copy",
    }
    assert set(await names(q="007")) == {"Issue seven", "Issue seven copy"}
    assert set(await names(acquired_from="2019-06-01", acquired_to="2020-06-01")) == {
        "Issue seven",
        "Issue seven copy",
    }
    assert set(await names(acquisition_date_state="known", page_size=100)) == {
        "Issue seven",
        "Range item",
        "Issue seven copy",
        "Approximate production",
    }
    assert await names(acquisition_date_state="unknown") == ["Issue plain seven"]
    assert await names(acquisition_date_state="missing") == ["No acquisition"]
    assert set(await names(produced_from="1990-06-01", produced_to="1990-06-30")) == {
        "Issue seven",
        "Range item",
        "Issue seven copy",
        "Approximate production",
    }
    assert await names(production_date_state="unknown") == ["Issue plain seven"]
    assert await names(production_date_state="missing") == ["No acquisition"]
    assert set(await names(seller=" alpha shop ")) == {"Issue seven", "Issue seven copy"}
    assert set(await names(price_state="present", page_size=100)) == {
        "Issue seven",
        "Range item",
        "Issue seven copy",
        "Approximate production",
    }
    assert set(await names(price_min="0", price_max="0", price_currency="rub")) == {
        "Issue seven",
        "Issue seven copy",
    }
    assert await names(
        sort_by="acquisition_price",
        sort_direction="asc",
        price_currency="EUR",
    ) == ["Range item"]
    assert await names(acquisition_state="missing") == ["No acquisition"]
    for compatible_missing in (
        {"price_state": "missing"},
        {"seller_state": "missing"},
        {"acquisition_date_state": "missing"},
        {
            "price_state": "missing",
            "seller_state": "missing",
            "acquisition_date_state": "missing",
        },
    ):
        assert await names(acquisition_state="missing", **compatible_missing) == ["No acquisition"]
    assert await names(
        acquisition_state="missing",
        seller_state="missing",
        sort_by="seller",
        sort_direction="asc",
    ) == ["No acquisition"]
    assert await names(
        acquisition_state="missing",
        acquisition_date_state="missing",
        sort_by="acquisition_date",
        sort_direction="desc",
    ) == ["No acquisition"]
    assert set(await names(acquisition_state="present", seller_state="missing")) == {
        "Issue plain seven"
    }
    assert set(await names(acquisition_state="present", price_state="missing")) == {
        "Issue plain seven"
    }

    tied_rows = sorted(
        [created.json(), {"id": str(fifth.id), "name": fifth.name}],
        key=lambda row: row["id"],
    )
    first_tie_page = await rows(
        sort_by="acquisition_price",
        sort_direction="asc",
        price_currency="RUB",
        price_max="0",
        page=1,
        page_size=1,
    )
    second_tie_page = await rows(
        sort_by="acquisition_price",
        sort_direction="asc",
        price_currency="RUB",
        price_max="0",
        page=2,
        page_size=1,
    )
    assert first_tie_page["total"] == second_tie_page["total"] == 2
    assert [
        first_tie_page["items"][0]["id"],
        second_tie_page["items"][0]["id"],
    ] == [row["id"] for row in tied_rows]
    assert await names(
        sort_by="acquisition_price",
        sort_direction="desc",
        price_currency="RUB",
        page_size=100,
    ) == ["Approximate production", *[row["name"] for row in tied_rows]]
    assert await names(sort_by="seller", sort_direction="asc", page_size=100) == [
        *[row["name"] for row in tied_rows],
        "Range item",
        "Approximate production",
        "Issue plain seven",
        "No acquisition",
    ]
    assert await names(sort_by="acquisition_date", sort_direction="desc", page_size=100) == [
        "Range item",
        "Approximate production",
        *[row["name"] for row in tied_rows],
        "Issue plain seven",
        "No acquisition",
    ]

    for params, code in (
        (
            {"acquired_from": "2021-01-01", "acquired_to": "2020-01-01"},
            "ACQUISITION_DATE_RANGE_INVALID",
        ),
        ({"price_min": "1"}, "ACQUISITION_PRICE_CURRENCY_REQUIRED"),
        ({"sort_by": "acquisition_price"}, "ACQUISITION_PRICE_CURRENCY_REQUIRED"),
        ({"price_state": "missing", "price_currency": "RUB"}, "ACQUISITION_PRICE_FILTER_CONFLICT"),
        ({"acquisition_state": "missing", "seller": "Alpha"}, "ACQUISITION_FILTER_CONFLICT"),
        (
            {"acquisition_state": "missing", "seller_state": "present"},
            "ACQUISITION_FILTER_CONFLICT",
        ),
        (
            {"acquisition_state": "missing", "price_state": "present"},
            "ACQUISITION_FILTER_CONFLICT",
        ),
        (
            {"acquisition_state": "missing", "acquisition_date_state": "unknown"},
            "ACQUISITION_FILTER_CONFLICT",
        ),
        (
            {"acquisition_state": "missing", "acquisition_date_state": "known"},
            "ACQUISITION_FILTER_CONFLICT",
        ),
        ({"price_min": "1e1000", "price_currency": "RUB"}, "ACQUISITION_PRICE_INVALID"),
    ):
        rejected = await owner.get(endpoint, params=params)
        assert rejected.status_code == 422
        assert rejected.json()["detail"]["code"] == code

    for params in (
        {"acquired_from": "not-a-date"},
        {"acquisition_date_state": "future"},
        {"price_min": "NaN", "price_currency": "RUB"},
    ):
        rejected = await owner.get(endpoint, params=params)
        assert rejected.status_code == 422

    cleared = await owner.patch(
        f"/api/v1/items/{first_id}", headers=headers, json={"issue_number": "   "}
    )
    assert cleared.status_code == 200
    assert cleared.json()["issue_number"] is None


async def test_private_shelf_history_moves_and_corrections(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    path = "/api/v1/search/shelf/history"
    assert (await client.get(path)).status_code == 401
    headers = await _register_verify_login(client, database, settings, email="ledger@example.com")
    cid = (await client.get("/api/v1/collections")).json()[0]["id"]
    payload = {
        "name": "M426",
        "model_manufacturer": "Studio",
        "copy_history": {
            "acquisition": {
                "acquisition_type": "purchase",
                "source": "private seller",
                "price": "25.60",
                "currency": "rub",
                "date": {"precision": "exact_day", "start": "1975-07-14"},
            },
            "packaging": "First box",
        },
    }
    created = await client.post(f"/api/v1/collections/{cid}/items", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["copy_history"]["packaging"] == "First box"
    url = "/api/v1/items/" + item["id"]
    sale = {
        "kind": "sale",
        "date": {"precision": "exact_day", "start": "2025-01-02"},
        "amount": "240",
        "currency": "EUR",
    }

    async def move(target: str, **values: Any) -> dict[str, Any]:
        response = await client.post(
            url + "/shelf",
            headers=headers,
            json={"target": target, "expected_updated_at": item["updated_at"], **values},
        )
        assert response.status_code == 200, response.text
        return dict(response.json())

    item = await move("duplicates")
    item = await move("archive", departure=sale)
    assert item["lifecycle_status"] == "sold"
    res = await client.get(path)
    assert "private seller" not in res.text and "no-store" in res.headers["cache-control"]
    assert len(res.json()) == 1 and res.json()[0]["date"]["start"] == "1975-07-14"
    assert res.json()[0]["currency"] == "RUB" and res.json()[0]["section"] == "archive"
    bad = await client.patch(
        url, headers=headers, json={"copy_history": {"departure": {**sale, "kind": "gift"}}}
    )
    assert bad.status_code == 422
    invalid_date = await client.patch(
        url,
        headers=headers,
        json={
            "name": "rollback",
            "copy_history": {
                "packaging": "rollback",
                "departure": {**sale, "date": {"precision": "exact_day", "start": "1960-12-01"}},
            },
        },
    )
    assert invalid_date.status_code == 422
    unchanged = (await client.get(url)).json()
    assert unchanged["name"] == "M426" and unchanged["copy_history"]["packaging"] == "First box"
    assert unchanged["copy_history"]["departure"]["date"]["start"] == "2025-01-02"
    corrected = await client.patch(
        url,
        headers=headers,
        json={"copy_history": {"departure": {**sale, "amount": "260"}, "packaging": "New box"}},
    )
    assert corrected.status_code == 200, corrected.text
    item = corrected.json()
    assert item["copy_history"]["acquisition"]["source"] == "private seller"
    assert Decimal((await client.get(path)).json()[0]["departure"]["amount"]) == 260
    item = await move("collection", undo_disposition=True)
    assert (await client.get(path)).json()[0]["departure"] is None
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as other:
        foreign = await _register_verify_login(
            other, database, settings, email="foreign@example.com"
        )
        assert (await other.get(path)).json() == []
        assert (await other.get(url)).status_code == 404
        assert (
            await other.patch(url, headers=foreign, json={"copy_history": {"packaging": "foreign"}})
        ).status_code == 404
    assert (await client.get(url)).json()["copy_history"]["packaging"] == "New box"


async def test_shelf_calendar_precision_survives_edits_and_rejects_impossible_sale(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(client, database, settings, email="years@example.com")
    cid = (await client.get("/api/v1/collections")).json()[0]["id"]
    year = {"precision": "year", "start": "1976-01-01", "end": "1976-12-31", "display_text": None}
    month = {**year, "precision": "month", "start": "1976-02-01", "end": "1976-02-29"}
    purchase = {"acquisition_type": "purchase", "date": year, "price": "12.5", "currency": "SUR"}
    sale = {"kind": "sale", "date": month, "amount": "18", "currency": "SUR"}
    result = await client.post(
        f"/api/v1/collections/{cid}/items",
        headers=headers,
        json={
            "name": "M426",
            "shelf_section": "archive",
            "copy_history": {"acquisition": purchase, "departure": sale},
        },
    )
    assert result.status_code == 201
    url = "/api/v1/items/" + result.json()["id"]
    path = "/api/v1/search/shelf/history"
    event = (await client.get(path)).json()[0]
    assert event["date"] == year
    assert event["departure"]["date"] == month

    for invalid in (
        {**month, "end": "1976-02-28"},
        {**year, "end": "1976-12-30"},
        {**month, "start": "1976-03-01", "end": "1976-03-31"},
    ):
        rejected = await client.patch(
            url,
            headers=headers,
            json={"copy_history": {"acquisition": {**purchase, "date": invalid}}},
        )
        assert rejected.status_code == 422
        assert (await client.get(path)).json() == [event]

    corrected = await client.patch(
        url,
        headers=headers,
        json={"copy_history": {"acquisition": {**purchase, "date": month, "price": "15"}}},
    )
    assert corrected.status_code == 200
    assert (await client.get(url)).json()["copy_history"]["acquisition"]["date"] == month
    assert (await client.get(path)).json()[0]["date"] == month


async def test_manual_mixed_shelf_filters_and_versioned_edits(
    phase2_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase2_context
    headers = await _register_verify_login(
        client, database, settings, email="manual-mix@example.com"
    )
    cid = (await client.get("/api/v1/collections")).json()[0]["id"]
    copies = []
    for maker in (None, "  ", "North   Wind", "north wind"):
        result = await client.post(
            f"/api/v1/collections/{cid}/items",
            headers=headers,
            json={"name": "M426", "model_manufacturer": maker},
        )
        assert result.status_code == 201
        copies.append(result.json())
    shelf = "/api/v1/search/shelf"
    filtered = (
        await client.get(
            shelf,
            params={
                "include_manufacturers": True,
                "missing_manufacturer": True,
                "page_size": 1,
            },
        )
    ).json()
    assert filtered["total"] == 2 and len(filtered["items"]) == 1
    assert filtered["has_missing_manufacturer"] and filtered["items"][0]["manufacturer"] is None
    assert len(filtered["manufacturers"]) == 1
    result = await client.get(shelf, params={"manufacturer": "NORTH    WIND"})
    assert result.json()["total"] == 2
    assert len((await client.get(shelf + "/history")).json()) == 4
    url = "/api/v1/items/" + copies[0]["id"]
    version = copies[0]["updated_at"]
    purchase = {
        "acquisition_type": "purchase",
        "price": "25",
        "currency": "RUB",
        "date": {"precision": "exact_day", "start": "2025-12-29"},
    }
    body = {"copy_history": {"acquisition": purchase}, "expected_updated_at": version}
    assert (await client.patch(url, headers=headers, json=body)).status_code == 200
    stale = await client.patch(url, headers=headers, json={**body, "name": "Stale"})
    assert stale.status_code == 409
    assert (await client.get(url)).json()["name"] == "M426"
    disposition = {
        "kind": "sale",
        "confirmed": True,
        "date": {"precision": "exact_day", "start": "2025-12-28"},
    }
    assert (
        await client.post(url + "/disposition", headers=headers, json=disposition)
    ).status_code == 422
    disposition["date"] = {"precision": "exact_day", "start": "2025-12-30"}
    assert (
        await client.post(url + "/disposition", headers=headers, json=disposition)
    ).status_code == 201
    purchase["date"] = {"precision": "exact_day", "start": "2025-12-31"}
    assert (
        await client.put(url + "/acquisition", headers=headers, json=purchase)
    ).status_code == 422
    history = (await client.get(shelf + "/history")).json()
    row = next(r for r in history if r["id"] == copies[0]["id"])
    assert row["section"] == "archive" and row["date"]["start"] == "2025-12-29"
