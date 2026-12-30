"""Real-PostgreSQL Phase 3 history, lifecycle, archive, and recovery tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url
from tests.removal_commands import removal_payload, remove_item, restore_payload

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailCommand
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    BackgroundJob,
    CollectionItem,
    CustomEvent,
    Disposition,
    JobStatus,
    LifecycleStatus,
    PackagingRecord,
    Valuation,
)
from scale_model_collection.security import decrypt_job_payload, utcnow

ORIGIN = "http://testserver"
TABLES = (
    "auth_rate_limits, audit_events, background_jobs, password_reset_tokens, "
    "email_verification_tokens, sessions, custom_events, dispositions, valuations, "
    "item_characteristic_values, packaging_records, acquisitions, collection_items, "
    "characteristic_definitions, collection_categories, collections, users"
)


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def phase3_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="phase3-worker",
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
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


async def _register_verify_login(
    client: AsyncClient, database: Database, settings: Settings, *, email: str
) -> dict[str, str]:
    headers = await _headers(client)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for phase three",
            "preferred_locale": "en",
            "preferred_currency": "EUR",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert response.status_code == 202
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
    # This helper consumes the token without running the email worker. Settle that simulated
    # delivery so later worker tests do not race an unrelated, older queued intent.
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == job.id)
            .values(
                status=JobStatus.SUCCEEDED,
                provider_message_id="phase3-direct-verification",
                completed_at=utcnow(),
                payload_encrypted=None,
            )
        )
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": email, "password": "a secure password for phase three"},
        )
    ).status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


async def _create_item(
    client: AsyncClient, headers: dict[str, str], *, name: str = "Phase 3 item"
) -> tuple[str, str]:
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return collection_id, response.json()["id"]


def _exact(day: str) -> dict[str, object]:
    return {"start": day, "end": None, "precision": "exact_day", "display_text": day}


@pytest.mark.integration
async def test_valuation_history_current_currency_tie_correction_and_void(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="valuation-owner@example.com"
    )
    _, item_id = await _create_item(client, headers)
    first = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={"date": _exact("2025-01-01"), "amount": "100.0000", "currency": "rub"},
    )
    second = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={"date": _exact("2025-01-01"), "amount": "110.0000", "currency": "RUB"},
    )
    eur = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={"date": _exact("2024-06-01"), "amount": "20.0000", "currency": "EUR"},
    )
    unknown = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={
            "date": {"start": None, "end": None, "precision": "unknown"},
            "amount": "999.0000",
            "currency": "RUB",
        },
    )
    assert all(row.status_code == 201 for row in [first, second, eur, unknown])
    current = (await client.get(f"/api/v1/items/{item_id}/valuations/current")).json()
    assert {row["currency"] for row in current} == {"EUR", "RUB"}
    assert next(row for row in current if row["currency"] == "RUB")["id"] == second.json()["id"]

    corrections = await asyncio.gather(
        client.post(
            f"/api/v1/items/{item_id}/valuations/{second.json()['id']}/correct",
            headers=headers,
            json={
                "date": _exact("2025-02-01"),
                "amount": "120.0000",
                "currency": "RUB",
                "reason": "Corrected entry",
            },
        ),
        client.post(
            f"/api/v1/items/{item_id}/valuations/{second.json()['id']}/correct",
            headers=headers,
            json={
                "date": _exact("2025-03-01"),
                "amount": "130.0000",
                "currency": "RUB",
                "reason": "Competing correction",
            },
        ),
    )
    assert sorted(response.status_code for response in corrections) == [201, 409]
    replacement = next(response.json() for response in corrections if response.status_code == 201)
    assert replacement["supersedes_valuation_id"] == second.json()["id"]
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/valuations/{replacement['id']}/void",
            headers=headers,
            json={"reason": "Not a valid estimate", "confirmed": True},
        )
    ).status_code == 200
    current = (await client.get(f"/api/v1/items/{item_id}/valuations/current")).json()
    assert next(row for row in current if row["currency"] == "RUB")["id"] == first.json()["id"]
    history = (await client.get(f"/api/v1/items/{item_id}/valuations")).json()
    assert len(history) == 5
    assert sum(row["is_current"] for row in history) == 2
    timeline = (await client.get(f"/api/v1/items/{item_id}/timeline")).json()
    statuses = {row["source_id"]: row["status"] for row in timeline if row["kind"] == "valuation"}
    assert statuses[second.json()["id"]] == "superseded"
    assert statuses[replacement["id"]] == "voided"


@pytest.mark.integration
async def test_dispositions_views_archive_and_void_restore_prior_role(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="disposition-owner@example.com"
    )
    collection_id, item_id = await _create_item(client, headers, name="Duplicate for sale")
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
    ).status_code == 200
    sale = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={
            "kind": "sale",
            "date": _exact("2026-08-23"),
            "amount": "50.0000",
            "currency": "EUR",
            "counterparty": "Private buyer",
            "channel": "collector fair",
            "confirmed": True,
        },
    )
    assert sale.status_code == 201, sale.text
    assert sale.json()["prior_holding_role"] == "duplicate"
    disposed = (await client.get(f"/api/v1/items/{item_id}")).json()
    assert disposed["lifecycle_status"] == "sold" and disposed["archived_at"] is None
    current = await client.get(
        f"/api/v1/collections/{collection_id}/items",
        params={"view": "current", "role": "duplicate"},
    )
    former = await client.get(
        f"/api/v1/collections/{collection_id}/items", params={"view": "former"}
    )
    assert current.json()["total"] == 0 and former.json()["total"] == 1

    archived = await client.post(
        f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
    )
    assert archived.status_code == 200
    assert archived.json()["lifecycle_status"] == "sold"
    archive_view = await client.get(
        f"/api/v1/collections/{collection_id}/items", params={"view": "archive"}
    )
    assert archive_view.json()["total"] == 1
    unarchived = await client.post(f"/api/v1/items/{item_id}/unarchive", headers=headers, json={})
    assert unarchived.status_code == 200
    assert unarchived.json()["lifecycle_status"] == "sold"
    assert unarchived.json()["archived_at"] is None
    assert (
        await client.get(f"/api/v1/collections/{collection_id}/items", params={"view": "former"})
    ).json()["total"] == 1
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200
    voids = await asyncio.gather(
        client.post(
            f"/api/v1/items/{item_id}/dispositions/{sale.json()['id']}/void",
            headers=headers,
            json={"reason": "Recorded against the wrong item", "confirmed": True},
        ),
        client.post(
            f"/api/v1/items/{item_id}/dispositions/{sale.json()['id']}/void",
            headers=headers,
            json={"reason": "Recorded against the wrong item", "confirmed": True},
        ),
    )
    assert all(response.status_code == 200 for response in voids)
    restored = (await client.get(f"/api/v1/items/{item_id}")).json()
    assert restored["lifecycle_status"] == "owned"
    assert restored["holding_role"] == "duplicate"
    assert restored["archived_at"] is None

    expected = {"exchange": "exchanged", "gift": "gifted", "lost": "lost"}
    for kind, lifecycle in expected.items():
        _, another_id = await _create_item(client, headers, name=f"Item for {kind}")
        response = await client.post(
            f"/api/v1/items/{another_id}/disposition",
            headers=headers,
            json={"kind": kind, "date": _exact("2026-08-23"), "confirmed": True},
        )
        assert response.status_code == 201
        assert (await client.get(f"/api/v1/items/{another_id}")).json()[
            "lifecycle_status"
        ] == lifecycle


@pytest.mark.integration
async def test_packaging_history_current_correction_void_and_owner_isolation(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="packaging-owner@example.com"
    )
    _, item_id = await _create_item(client, headers, name="Packaging history")

    def packaging(
        presence: str,
        kind: str,
        condition: str,
        day: str | None,
        description: str,
    ) -> dict[str, object]:
        return {
            "presence": presence,
            "kind": kind,
            "condition": condition,
            "description": description,
            "acquired_date": _exact(day) if day else None,
            "seller_name": "Коробочный продавец",
            "source": "collector fair",
            "acquisition_price": "4.2500",
            "currency": "EUR",
            "notes": "Private packaging notes — preserved",
        }

    unknown = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json=packaging("unknown", "unknown", "unknown", None, "Initial uncertainty"),
    )
    original = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json=packaging("present", "original", "damaged", "2022-01-01", "Original box"),
    )
    replacement = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json=packaging("present", "replacement", "normal", "2024-01-01", "Replacement box"),
    )
    assert all(row.status_code == 201 for row in (unknown, original, replacement))
    assert (await client.get(f"/api/v1/items/{item_id}/packaging/current")).json()[
        "id"
    ] == replacement.json()["id"]

    corrected_payload = packaging(
        "present", "original", "damaged", "2022-01-01", "Corrected original-box text"
    )
    corrected = await client.patch(
        f"/api/v1/items/{item_id}/packaging/{original.json()['id']}",
        headers=headers,
        json=corrected_payload,
    )
    assert corrected.status_code == 200
    assert corrected.json()["id"] == original.json()["id"]
    assert corrected.json()["description"] == "Corrected original-box text"

    absent = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json=packaging("none", "unknown", "unknown", "2025-01-01", "Packaging lost"),
    )
    assert absent.status_code == 201
    assert absent.json()["is_current"] is True
    contradictory = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json=packaging("none", "original", "normal", "2026-01-01", "Invalid"),
    )
    assert contradictory.status_code == 422

    voided = await client.post(
        f"/api/v1/items/{item_id}/packaging/{absent.json()['id']}/void",
        headers=headers,
        json={"reason": "Entered against the wrong item", "confirmed": True},
    )
    assert voided.status_code == 200
    assert voided.json()["voided_at"] is not None
    assert (await client.get(f"/api/v1/items/{item_id}/packaging/current")).json()[
        "id"
    ] == replacement.json()["id"]
    history = (await client.get(f"/api/v1/items/{item_id}/packaging")).json()
    assert len(history) == 4
    assert {row["id"] for row in history} == {
        unknown.json()["id"],
        original.json()["id"],
        replacement.json()["id"],
        absent.json()["id"],
    }
    timeline = (await client.get(f"/api/v1/items/{item_id}/timeline")).json()
    packaging_events = [row for row in timeline if row["kind"] == "packaging"]
    assert len(packaging_events) == 4
    assert (
        next(row for row in packaging_events if row["source_id"] == absent.json()["id"])["status"]
        == "voided"
    )
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(PackagingRecord)
                .where(PackagingRecord.collection_item_id == item_id)
            )
            == 4
        )

    client.cookies.clear()
    intruder_headers = await _register_verify_login(
        client, database, settings, email="packaging-intruder@example.com"
    )
    assert (
        await client.get(f"/api/v1/items/{item_id}/packaging", headers=intruder_headers)
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/items/{item_id}/packaging/{original.json()['id']}",
            headers=intruder_headers,
            json=corrected_payload,
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/packaging/{original.json()['id']}/void",
            headers=intruder_headers,
            json={"reason": "Forbidden", "confirmed": True},
        )
    ).status_code == 404


@pytest.mark.integration
async def test_new_disposition_kinds_corrections_filters_and_owner_isolation(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="new-disposition-owner@example.com"
    )
    collection_id, item_id = await _create_item(client, headers, name="Corrected outcome")
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
    ).status_code == 200
    sale = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={"kind": "sale", "date": _exact("2025-01-01"), "confirmed": True},
    )
    assert sale.status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/dispositions/{sale.json()['id']}/void",
            headers=headers,
            json={"reason": "Outcome was entered incorrectly", "confirmed": True},
        )
    ).status_code == 200
    disposed = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={
            "kind": "disposed",
            "date": _exact("2025-01-01"),
            "correction_of_id": sale.json()["id"],
            "confirmed": True,
        },
    )
    assert disposed.status_code == 201
    assert (await client.get(f"/api/v1/items/{item_id}")).json()["lifecycle_status"] == "disposed"
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "other", "date": _exact("2025-02-01"), "confirmed": True},
        )
    ).status_code == 409
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/dispositions/{disposed.json()['id']}/void",
            headers=headers,
            json={"reason": "Actually exchanged", "confirmed": True},
        )
    ).status_code == 200
    restored = (await client.get(f"/api/v1/items/{item_id}")).json()
    assert restored["lifecycle_status"] == "owned" and restored["holding_role"] == "duplicate"
    exchange = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={
            "kind": "exchange",
            "date": _exact("2025-01-01"),
            "correction_of_id": disposed.json()["id"],
            "confirmed": True,
        },
    )
    assert exchange.status_code == 201
    assert exchange.json()["correction_of_id"] == disposed.json()["id"]
    assert (await client.get(f"/api/v1/items/{item_id}")).json()["lifecycle_status"] == "exchanged"

    _, other_id = await _create_item(client, headers, name="Other terminal outcome")
    other = await client.post(
        f"/api/v1/items/{other_id}/disposition",
        headers=headers,
        json={"kind": "other", "date": _exact("2026-01-01"), "confirmed": True},
    )
    assert other.status_code == 201
    assert (await client.get(f"/api/v1/items/{other_id}")).json()["lifecycle_status"] == "disposed"
    filtered = await client.get(
        f"/api/v1/collections/{collection_id}/items",
        params={"view": "former", "lifecycle": "disposed", "disposition_type": "other"},
    )
    assert filtered.status_code == 200
    assert [row["id"] for row in filtered.json()["items"]] == [other_id]
    timeline = (await client.get(f"/api/v1/items/{other_id}/timeline")).json()
    assert any(row["kind"] == "disposition" and row["event_type"] == "other" for row in timeline)
    analytics = (await client.get("/api/v1/analytics/summary")).json()
    assert analytics["overview"]["state"]["disposed"] == 1
    assert {row["key"] for row in analytics["dispositions"]["by_type"]} >= {
        "exchange",
        "other",
    }

    client.cookies.clear()
    intruder_headers = await _register_verify_login(
        client, database, settings, email="new-disposition-intruder@example.com"
    )
    assert (
        await client.get(f"/api/v1/items/{other_id}/dispositions", headers=intruder_headers)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/items/{other_id}/dispositions/{other.json()['id']}/void",
            headers=intruder_headers,
            json={"reason": "Forbidden", "confirmed": True},
        )
    ).status_code == 404


@pytest.mark.integration
async def test_concurrent_disposition_and_transaction_rollback(
    phase3_context: tuple[AsyncClient, Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="race-owner@example.com"
    )
    _, item_id = await _create_item(client, headers, name="Raced disposition")
    results = await asyncio.gather(
        client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "sale", "date": _exact("2026-01-01"), "confirmed": True},
        ),
        client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "exchange", "date": _exact("2026-01-01"), "confirmed": True},
        ),
    )
    assert sorted(response.status_code for response in results) == [201, 409]
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(Disposition)
                .where(Disposition.collection_item_id == item_id, Disposition.voided_at.is_(None))
            )
            == 1
        )

    _, rollback_id = await _create_item(client, headers, name="Rollback disposition")

    def fail_audit(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr("scale_model_collection.api.history.audit", fail_audit)
    with pytest.raises(RuntimeError, match="synthetic audit failure"):
        await client.post(
            f"/api/v1/items/{rollback_id}/disposition",
            headers=headers,
            json={"kind": "gift", "date": _exact("2026-02-01"), "confirmed": True},
        )
    async with database.sessions() as session:
        item = await session.get(CollectionItem, rollback_id)
        count = await session.scalar(
            select(func.count())
            .select_from(Disposition)
            .where(Disposition.collection_item_id == rollback_id)
        )
    assert item is not None and item.lifecycle_status == "owned"
    assert count == 0


@pytest.mark.integration
@pytest.mark.parametrize("holding_role", ["collection", "duplicate"])
async def test_concurrent_mistaken_removal_and_disposition_never_mix_states(
    phase3_context: tuple[AsyncClient, Database, Settings], holding_role: str
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client,
        database,
        settings,
        email=f"remove-disposition-{holding_role}@example.com",
    )
    _, item_id = await _create_item(client, headers, name=f"Removal race {holding_role}")
    if holding_role == "duplicate":
        moved = await client.post(
            f"/api/v1/items/{item_id}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
        assert moved.status_code == 200
    initial = (await client.get(f"/api/v1/items/{item_id}")).json()

    removed, disposed = await asyncio.gather(
        client.post(
            f"/api/v1/items/{item_id}/soft-delete",
            headers=headers,
            json=removal_payload(initial, purpose="mistaken_entry"),
        ),
        client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "sale", "date": _exact("2026-10-30"), "confirmed": True},
        ),
    )
    assert sum(response.status_code in {200, 201} for response in (removed, disposed)) == 1

    async with database.sessions() as session:
        item = await session.get(CollectionItem, UUID(item_id))
        disposition_count = int(
            await session.scalar(
                select(func.count())
                .select_from(Disposition)
                .where(Disposition.collection_item_id == UUID(item_id))
            )
            or 0
        )
    assert item is not None
    if removed.status_code == 200:
        assert disposed.status_code == 404
        assert item.deleted_at is not None
        assert item.lifecycle_status == LifecycleStatus.OWNED
        assert item.holding_role == holding_role
        assert disposition_count == 0
    else:
        assert disposed.status_code == 201
        assert removed.status_code == 409
        assert item.deleted_at is None
        assert item.lifecycle_status == LifecycleStatus.SOLD
        assert disposition_count == 1


@pytest.mark.integration
async def test_collection_item_deletion_constraint_rejects_invalid_three_state_combinations(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="deletion-constraint@example.com"
    )
    _, item_id = await _create_item(client, headers, name="Deletion constraint fixture")
    now = utcnow()
    invalid_states = (
        {
            "deleted_at": now,
            "purge_after": None,
            "lifecycle_status": "owned",
            "archived_at": None,
        },
        {
            "deleted_at": None,
            "purge_after": now + timedelta(days=30),
            "lifecycle_status": "owned",
            "archived_at": None,
        },
        {
            "deleted_at": now,
            "purge_after": now + timedelta(days=30),
            "lifecycle_status": "owned",
            "archived_at": now,
        },
        {
            "deleted_at": now,
            "purge_after": now + timedelta(days=30),
            "lifecycle_status": "sold",
            "archived_at": None,
        },
    )
    statement = text(
        "UPDATE collection_items SET deleted_at = :deleted_at, purge_after = :purge_after, "
        "lifecycle_status = :lifecycle_status, archived_at = :archived_at WHERE id = :item_id"
    )
    for invalid in invalid_states:
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(statement, {**invalid, "item_id": item_id})

    async with database.sessions() as session:
        item = await session.get(CollectionItem, UUID(item_id))
    assert item is not None
    assert (
        item.lifecycle_status,
        item.archived_at,
        item.deleted_at,
        item.purge_after,
    ) == (LifecycleStatus.OWNED, None, None, None)


@pytest.mark.integration
async def test_mistaken_entry_membership_is_consistent_for_navigator_and_analytics_scopes(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="mistaken-membership@example.com"
    )
    collection_id, item_id = await _create_item(client, headers, name="Mistaken membership fixture")
    second = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Membership empty shelf"}
    )
    assert second.status_code == 201
    second_id = second.json()["id"]

    async def membership() -> tuple[set[str], set[str], set[str], tuple[int, int, int]]:
        legacy = await client.get(
            f"/api/v1/collections/{collection_id}/items",
            params={"view": "current", "role": "collection"},
        )
        selected = await client.get(
            "/api/v1/search/items",
            params=[
                ("scope", "selected"),
                ("collection_id", collection_id),
                ("collection_id", second_id),
                ("view", "current"),
                ("role", "collection"),
            ],
        )
        all_items = await client.get(
            "/api/v1/search/items",
            params={"scope": "all", "view": "current", "role": "collection"},
        )
        one_analytics = await client.get(
            "/api/v1/analytics/summary",
            params={"scope": "collection", "collection_id": collection_id},
        )
        selected_analytics = await client.get(
            "/api/v1/analytics/summary",
            params=[
                ("scope", "selected"),
                ("collection_id", collection_id),
                ("collection_id", second_id),
            ],
        )
        all_analytics = await client.get("/api/v1/analytics/summary", params={"scope": "all"})
        assert all(
            response.status_code == 200
            for response in (
                legacy,
                selected,
                all_items,
                one_analytics,
                selected_analytics,
                all_analytics,
            )
        )
        return (
            {row["id"] for row in legacy.json()["items"]},
            {row["id"] for row in selected.json()["items"]},
            {row["id"] for row in all_items.json()["items"]},
            (
                one_analytics.json()["overview"]["state"]["curated"],
                selected_analytics.json()["overview"]["state"]["curated"],
                all_analytics.json()["overview"]["state"]["curated"],
            ),
        )

    expected_present = ({item_id}, {item_id}, {item_id}, (1, 1, 1))
    assert await membership() == expected_present

    removed, _ = await remove_item(client, headers, item_id, purpose="mistaken_entry")
    assert removed.status_code == 200
    assert await membership() == (set(), set(), set(), (0, 0, 0))

    restored = await client.post(
        f"/api/v1/items/{item_id}/restore",
        headers=headers,
        json=restore_payload(removed.json()),
    )
    assert restored.status_code == 200
    assert await membership() == expected_present


@pytest.mark.integration
async def test_archive_soft_delete_restore_and_idempotent_purge(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="deletion-owner@example.com"
    )
    collection_id, owned_id = await _create_item(client, headers, name="Still owned")
    rejected = await client.post(
        f"/api/v1/items/{owned_id}/archive", headers=headers, json={"confirmed": True}
    )
    assert rejected.status_code == 409
    owned_snapshot = (await client.get(f"/api/v1/items/{owned_id}")).json()
    assert (
        await client.post(
            f"/api/v1/items/{owned_id}/soft-delete",
            headers=headers,
            json=removal_payload(owned_snapshot, purpose="terminal_archive"),
        )
    ).status_code == 409

    _, item_id = await _create_item(client, headers, name="Recoverable item")
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "gift", "date": _exact("2025-01-01"), "confirmed": True},
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200
    deleted, first_delete_payload = await remove_item(
        client, headers, item_id, purpose="terminal_archive"
    )
    assert deleted.status_code == 200 and deleted.json()["purge_after"] is not None
    repeated = await client.post(
        f"/api/v1/items/{item_id}/soft-delete",
        headers=headers,
        json=first_delete_payload,
    )
    assert repeated.status_code == 200
    assert repeated.json()["deleted_at"] == deleted.json()["deleted_at"]
    assert (await client.get(f"/api/v1/items/{item_id}")).status_code == 404
    assert (
        await client.get(f"/api/v1/collections/{collection_id}/items", params={"view": "archive"})
    ).json()["total"] == 0
    assert (
        await client.get(f"/api/v1/collections/{collection_id}/items", params={"view": "deleted"})
    ).json()["total"] == 1
    first_restore_payload = restore_payload(deleted.json())
    restored = await client.post(
        f"/api/v1/items/{item_id}/restore", headers=headers, json=first_restore_payload
    )
    assert restored.status_code == 200
    assert restored.json()["archived_at"] is not None and restored.json()["deleted_at"] is None
    assert (
        await client.get(f"/api/v1/collections/{collection_id}/items", params={"view": "archive"})
    ).json()["total"] == 1

    deleted_again, second_delete_payload = await remove_item(
        client, headers, item_id, purpose="terminal_archive"
    )
    assert deleted_again.status_code == 200
    assert (
        second_delete_payload["deletion_generation_id"]
        != first_delete_payload["deletion_generation_id"]
    )
    stale_restore = await client.post(
        f"/api/v1/items/{item_id}/restore", headers=headers, json=first_restore_payload
    )
    assert stale_restore.status_code == 409
    assert stale_restore.json()["detail"]["code"] == "ITEM_STATE_STALE"
    async with database.sessions.begin() as session:
        past = utcnow() - timedelta(seconds=1)
        await session.execute(
            update(CollectionItem).where(CollectionItem.id == item_id).values(purge_after=past)
        )
        await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.kind == "purge_collection_item",
                BackgroundJob.status == JobStatus.QUEUED,
            )
            .values(run_after=past)
        )

    expired_restore = await client.post(
        f"/api/v1/items/{item_id}/restore",
        headers=headers,
        json=restore_payload(deleted_again.json()),
    )
    assert expired_restore.status_code == 409
    assert expired_restore.json()["detail"]["code"] == "RECOVERY_WINDOW_EXPIRED"

    class NoEmail:
        async def send_verification_email(self, _command: EmailCommand) -> str:
            raise AssertionError("purge must not send email")

        async def send_password_reset_email(self, _command: EmailCommand) -> str:
            raise AssertionError("purge must not send email")

    worker = Worker(database.sessions, settings, NoEmail())
    assert await worker.run_once()
    async with database.sessions() as session:
        assert await session.get(CollectionItem, item_id) is None
        purge_jobs = (
            await session.execute(
                select(BackgroundJob).where(BackgroundJob.kind == "purge_collection_item")
            )
        ).scalars()
        assert all(job.status == JobStatus.SUCCEEDED for job in purge_jobs)


@pytest.mark.integration
@pytest.mark.parametrize("holding_role", ["collection", "duplicate"])
async def test_mistaken_entry_exact_generation_repeat_and_aba_safety(
    phase3_context: tuple[AsyncClient, Database, Settings], holding_role: str
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client,
        database,
        settings,
        email=f"mistaken-{holding_role}@example.com",
    )
    collection_id, item_id = await _create_item(client, headers, name=f"Mistaken {holding_role}")
    if holding_role == "duplicate":
        moved = await client.post(
            f"/api/v1/items/{item_id}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
        assert moved.status_code == 200

    before = (await client.get(f"/api/v1/items/{item_id}")).json()
    first_payload = removal_payload(before, purpose="mistaken_entry")
    first = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=first_payload
    )
    assert first.status_code == 200, first.text
    first_deleted = first.json()
    assert first_deleted["lifecycle_status"] == "owned"
    assert first_deleted["holding_role"] == holding_role
    assert first_deleted["archived_at"] is None
    assert first_deleted["deletion_generation_id"] == first_payload["deletion_generation_id"]
    first_deadline = first_deleted["purge_after"]

    repeated = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=first_payload
    )
    assert repeated.status_code == 200
    assert repeated.json()["purge_after"] == first_deadline
    deleted_page = await client.get(
        f"/api/v1/collections/{collection_id}/items", params={"view": "deleted"}
    )
    assert deleted_page.status_code == 200
    assert [row["id"] for row in deleted_page.json()["items"]] == [item_id]

    async with database.sessions() as session:
        purge_jobs = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "purge_collection_item")
            )
            or 0
        )
        delete_audits = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.resource_id == item_id,
                    AuditEvent.action == "item.soft_deleted",
                )
            )
            or 0
        )
        dispositions = int(
            await session.scalar(
                select(func.count())
                .select_from(Disposition)
                .where(Disposition.collection_item_id == item_id)
            )
            or 0
        )
    assert (purge_jobs, delete_audits, dispositions) == (1, 1, 0)

    first_restore_payload = restore_payload(first_deleted)
    restored = await client.post(
        f"/api/v1/items/{item_id}/restore", headers=headers, json=first_restore_payload
    )
    assert restored.status_code == 200
    assert restored.json()["id"] == item_id
    assert restored.json()["holding_role"] == holding_role
    assert restored.json()["deleted_at"] is None
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/restore",
            headers=headers,
            json=first_restore_payload,
        )
    ).status_code == 200

    stale_remove = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=first_payload
    )
    assert stale_remove.status_code == 409
    assert stale_remove.json()["detail"]["code"] == "ITEM_STATE_STALE"

    current = (await client.get(f"/api/v1/items/{item_id}")).json()
    second_payload = removal_payload(current, purpose="mistaken_entry")
    second = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=second_payload
    )
    assert second.status_code == 200
    assert second.json()["deletion_generation_id"] != first_deleted["deletion_generation_id"]
    stale_restore = await client.post(
        f"/api/v1/items/{item_id}/restore", headers=headers, json=first_restore_payload
    )
    assert stale_restore.status_code == 409
    assert stale_restore.json()["detail"]["code"] == "ITEM_STATE_STALE"


@pytest.mark.integration
async def test_known_historical_deletion_generation_reuse_is_rejected_without_changes(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="generation-reuse@example.com"
    )
    _, item_id = await _create_item(client, headers, name="Historical generation reuse")

    initial = (await client.get(f"/api/v1/items/{item_id}")).json()
    first_payload = removal_payload(initial, purpose="mistaken_entry")
    first = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=first_payload
    )
    assert first.status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/restore",
            headers=headers,
            json=restore_payload(first.json()),
        )
    ).status_code == 200

    current = (await client.get(f"/api/v1/items/{item_id}")).json()
    second_payload = removal_payload(current, purpose="mistaken_entry")
    second = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=second_payload
    )
    assert second.status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/restore",
            headers=headers,
            json=restore_payload(second.json()),
        )
    ).status_code == 200

    before_reuse = (await client.get(f"/api/v1/items/{item_id}")).json()
    reused_payload = removal_payload(before_reuse, purpose="mistaken_entry")
    reused_payload["deletion_generation_id"] = first_payload["deletion_generation_id"]
    async with database.sessions() as session:
        before_jobs = int(
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "purge_collection_item")
            )
            or 0
        )
        before_audits = int(
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.resource_id == UUID(item_id),
                    AuditEvent.action == "item.soft_deleted",
                )
            )
            or 0
        )

    reused = await client.post(
        f"/api/v1/items/{item_id}/soft-delete", headers=headers, json=reused_payload
    )
    assert reused.status_code == 409, reused.text
    assert reused.json()["detail"]["code"] == "DELETION_GENERATION_REUSED"

    after_reuse = (await client.get(f"/api/v1/items/{item_id}")).json()
    assert after_reuse["deleted_at"] is None
    assert after_reuse["deletion_generation_id"] == second_payload["deletion_generation_id"]
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.kind == "purge_collection_item")
                )
                or 0
            ),
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(AuditEvent)
                    .where(
                        AuditEvent.resource_id == UUID(item_id),
                        AuditEvent.action == "item.soft_deleted",
                    )
                )
                or 0
            ),
        ) == (before_jobs, before_audits)


@pytest.mark.integration
async def test_custom_events_and_authoritative_timeline_ordering(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="timeline-owner@example.com"
    )
    _, item_id = await _create_item(client, headers)
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/acquisition",
            headers=headers,
            json={"acquisition_type": "purchase", "date": _exact("2020-01-01")},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/packaging",
            headers=headers,
            json={
                "presence": "present",
                "kind": "original",
                "condition": "normal",
                "acquired_date": _exact("2021-01-01"),
            },
        )
    ).status_code == 201
    valuation = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={
            "date": {"start": None, "end": None, "precision": "unknown"},
            "amount": "10.0000",
            "currency": "EUR",
        },
    )
    event = await client.post(
        f"/api/v1/items/{item_id}/custom-events",
        headers=headers,
        json={
            "event_type": "restoration",
            "date": {
                "start": "2022-01-01",
                "end": "2022-12-31",
                "precision": "year",
                "display_text": "2022",
            },
            "title": "Careful restoration",
        },
    )
    assert valuation.status_code == event.status_code == 201
    edited = await client.patch(
        f"/api/v1/items/{item_id}/custom-events/{event.json()['id']}",
        headers=headers,
        json={"notes": "Replaced a worn part"},
    )
    assert edited.status_code == 200
    disposition = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={"kind": "lost", "date": _exact("2023-01-01"), "confirmed": True},
    )
    assert disposition.status_code == 201
    timeline = (await client.get(f"/api/v1/items/{item_id}/timeline")).json()
    assert [row["kind"] for row in timeline] == [
        "acquisition",
        "packaging",
        "custom_event",
        "disposition",
        "valuation",
    ]
    assert timeline[-1]["date"]["precision"] == "unknown"
    assert (
        await client.delete(
            f"/api/v1/items/{item_id}/custom-events/{event.json()['id']}", headers=headers
        )
    ).status_code == 204
    assert (await client.get(f"/api/v1/items/{item_id}/custom-events")).json() == []
    timeline = (await client.get(f"/api/v1/items/{item_id}/timeline")).json()
    voided_event = next(row for row in timeline if row["source_id"] == event.json()["id"])
    assert voided_event["kind"] == "custom_event"
    assert voided_event["status"] == "voided"
    async with database.sessions() as session:
        stored = await session.get(CustomEvent, event.json()["id"])
        assert stored is not None and stored.voided_at is not None
        table_exists = await session.scalar(text("SELECT to_regclass('public.item_events')"))
        assert table_exists is None


@pytest.mark.integration
async def test_timeline_uses_source_kind_when_dates_and_creation_times_tie(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="timeline-tie-owner@example.com"
    )
    _, item_id = await _create_item(client, headers, name="Timeline tie")
    event_date = _exact("2026-01-01")
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/acquisition",
            headers=headers,
            json={"acquisition_type": "purchase", "date": event_date},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/packaging",
            headers=headers,
            json={
                "presence": "present",
                "kind": "original",
                "condition": "normal",
                "acquired_date": event_date,
            },
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/valuations",
            headers=headers,
            json={"date": event_date, "amount": "10.0000", "currency": "EUR"},
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/custom-events",
            headers=headers,
            json={"event_type": "note", "date": event_date},
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "sale", "date": event_date, "confirmed": True},
        )
    ).status_code == 201

    tied_at = datetime(2026, 1, 2, tzinfo=UTC)
    async with database.sessions.begin() as session:
        for model in (Acquisition, PackagingRecord, Valuation, CustomEvent, Disposition):
            await session.execute(
                update(model).where(model.collection_item_id == item_id).values(created_at=tied_at)
            )

    timeline = (await client.get(f"/api/v1/items/{item_id}/timeline")).json()
    assert [row["kind"] for row in timeline] == [
        "acquisition",
        "packaging",
        "valuation",
        "custom_event",
        "disposition",
    ]


@pytest.mark.integration
async def test_phase3_resources_are_tenant_scoped(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = phase3_context
    headers = await _register_verify_login(
        owner, database, settings, email="private-owner@example.com"
    )
    _, item_id = await _create_item(owner, headers, name="Private history")
    valuation = await owner.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={"date": _exact("2025-01-01"), "amount": "1.0000", "currency": "EUR"},
    )
    event = await owner.post(
        f"/api/v1/items/{item_id}/custom-events",
        headers=headers,
        json={"event_type": "note", "date": _exact("2025-01-01"), "title": "Private"},
    )
    disposition = await owner.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={"kind": "sale", "date": _exact("2026-01-01"), "confirmed": True},
    )
    assert disposition.status_code == 201
    assert (
        await owner.post(
            f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200
    deleted, delete_payload = await remove_item(owner, headers, item_id, purpose="terminal_archive")
    assert deleted.status_code == 200
    other = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        other_headers = await _register_verify_login(
            other, database, settings, email="other-history@example.com"
        )
        assert (await other.get(f"/api/v1/items/{item_id}/valuations")).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/valuations",
                headers=other_headers,
                json={"date": _exact("2025-01-01"), "amount": "2", "currency": "EUR"},
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/valuations/{valuation.json()['id']}/correct",
                headers=other_headers,
                json={
                    "date": _exact("2025-01-01"),
                    "amount": "2",
                    "currency": "EUR",
                    "reason": "stolen",
                },
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/disposition",
                headers=other_headers,
                json={"kind": "sale", "date": _exact("2025-01-01"), "confirmed": True},
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/dispositions/{disposition.json()['id']}/void",
                headers=other_headers,
                json={"reason": "stolen", "confirmed": True},
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/archive",
                headers=other_headers,
                json={"confirmed": True},
            )
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/soft-delete",
                headers=other_headers,
                json=delete_payload,
            )
        ).status_code == 404
        assert (
            await other.post(f"/api/v1/items/{item_id}/unarchive", headers=other_headers, json={})
        ).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/restore",
                headers=other_headers,
                json=restore_payload(deleted.json()),
            )
        ).status_code == 404
        assert (await other.get(f"/api/v1/items/{item_id}/timeline")).status_code == 404
        assert (await other.get(f"/api/v1/items/{item_id}/custom-events")).status_code == 404
        assert (
            await other.post(
                f"/api/v1/items/{item_id}/custom-events",
                headers=other_headers,
                json={"event_type": "note", "date": _exact("2025-01-01")},
            )
        ).status_code == 404
        assert (
            await other.patch(
                f"/api/v1/items/{item_id}/custom-events/{event.json()['id']}",
                headers=other_headers,
                json={"title": "stolen"},
            )
        ).status_code == 404
        assert (
            await other.delete(
                f"/api/v1/items/{item_id}/custom-events/{event.json()['id']}",
                headers=other_headers,
            )
        ).status_code == 404
    finally:
        await other.aclose()


@pytest.mark.integration
async def test_immediate_purge_is_bound_to_the_exact_copy_and_generation(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(client, database, settings, email="purge@example.com")
    _, item_id = await _create_item(client, headers, name="Same model")
    _, keep = await _create_item(client, headers, name="Same model")
    path = f"/api/v1/items/{item_id}"
    deleted, _ = await remove_item(client, headers, item_id, purpose="mistaken_entry")
    stale = restore_payload(deleted.json())
    assert (await client.post(path + "/restore", headers=headers, json=stale)).status_code == 200
    assert (await client.post(path + "/purge", headers=headers, json=stale)).status_code == 409
    deleted, _ = await remove_item(client, headers, item_id, purpose="mistaken_entry")
    data = restore_payload(deleted.json())
    assert (await client.post(path + "/purge", headers=headers, json=stale)).status_code == 409
    for wrong in (False, 1, "true", None):
        result = await client.post(
            path + "/purge", headers=headers, json={**data, "confirmed": wrong}
        )
        assert result.status_code == 422
    assert (await client.post(path + "/purge", json=data)).status_code == 403
    answer = await asyncio.gather(
        *(client.post(path + "/purge", headers=headers, json=data) for _ in range(2))
    )
    assert [r.status_code for r in answer] == [202, 202]
    assert (await client.post(path + "/restore", headers=headers, json=data)).status_code == 409
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "item.purge_requested",
                    AuditEvent.resource_id == UUID(item_id),
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.kind == "purge_collection_item",
                    BackgroundJob.status == JobStatus.QUEUED,
                    BackgroundJob.run_after <= utcnow(),
                )
            )
            == 1
        )

    class NoEmail:
        async def send_verification_email(self, _command: EmailCommand) -> str:
            raise AssertionError("purge must not send email")

        async def send_password_reset_email(self, _command: EmailCommand) -> str:
            raise AssertionError("purge must not send email")

    assert await Worker(database.sessions, settings, NoEmail()).run_once()
    async with database.sessions() as session:
        assert await session.get(CollectionItem, item_id) is None
        assert await session.get(CollectionItem, keep) is not None


@pytest.mark.integration
async def test_restore_and_purge_competing_for_one_generation_have_one_winner(
    phase3_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = phase3_context
    headers = await _register_verify_login(
        client, database, settings, email="trash-race@example.com"
    )
    _, item_id = await _create_item(client, headers)
    deleted, _ = await remove_item(client, headers, item_id, purpose="mistaken_entry")
    data = restore_payload(deleted.json())
    restored, purged = await asyncio.gather(
        *(
            client.post(f"/api/v1/items/{item_id}/{action}", headers=headers, json=data)
            for action in ("restore", "purge")
        )
    )
    assert (restored.status_code, purged.status_code) in {(200, 409), (409, 202)}
    async with database.sessions() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        assert (item.deleted_at is None) == (restored.status_code == 200)
        assert (item.purge_after is None) == (restored.status_code == 200)
