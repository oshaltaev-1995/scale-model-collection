"""Run the guarded R3D 10,000-item Navigator performance fixture.

The script owns one synthetic user and collection. It refuses non-test databases,
measures the real private HTTP projection, records representative PostgreSQL plans,
and removes only its exact fixture through the synthetic user cascade.
"""

# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, event, func, insert, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import (
    Acquisition,
    Collection,
    CollectionItem,
    LegalAcceptance,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import token_digest, utcnow

USER_ID = UUID("73d00000-0000-4000-8000-000000000001")
COLLECTION_ID = UUID("73d00000-0000-4000-8000-000000000002")
SESSION_ID = UUID("73d00000-0000-4000-8000-000000000003")
ITEM_BASE = UUID("73d10000-0000-4000-8000-000000000000").int
ACQUISITION_BASE = UUID("73d20000-0000-4000-8000-000000000000").int
RAW_SESSION_TOKEN = "r3d-bounded-performance-session-token"  # noqa: S105 - synthetic
RAW_CSRF_TOKEN = "r3d-bounded-performance-csrf-token"  # noqa: S105 - synthetic
TOTAL_ROWS = 10_000
PAGE_SIZE = 24


def _guarded_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R3D_NAVIGATOR_PERF") != "1":
        raise RuntimeError("R3D performance fixture requires SMC_R3D_NAVIGATOR_PERF=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R3D performance fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R3D performance fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R3D performance fixture requires a PostgreSQL *_test database")
    return database_url


def _item_id(index: int) -> UUID:
    return UUID(int=ITEM_BASE + index)


def _acquisition_id(index: int) -> UUID:
    return UUID(int=ACQUISITION_BASE + index)


async def _assert_fixture_absent(database: Database) -> None:
    async with database.sessions() as session:
        existing = await session.scalar(
            select(func.count()).select_from(User).where(User.id == USER_ID)
        )
    if existing:
        raise RuntimeError("exact R3D fixture already exists; run --cleanup before reseeding")


async def _seed_identity(database: Database) -> None:
    now = utcnow()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add(
            User(
                id=USER_ID,
                default_collection_id=COLLECTION_ID,
                email="r3d-performance@example.com",
                password_hash="unused-isolated-fixture-hash",  # noqa: S106 - no login use
                email_verified_at=now,
                preferred_locale="en",
                preferred_currency="EUR",
                status=UserStatus.ACTIVE,
                closed_alpha_participant=True,
                onboarding_version=1,
                onboarding_outcome="skipped",
                onboarding_completed_at=now,
            )
        )
        await session.flush()
        session.add_all(
            [
                Collection(
                    id=COLLECTION_ID,
                    owner_user_id=USER_ID,
                    name="R3D 10k performance shelf",
                    slug="r3d-10k-performance-shelf",
                    is_default=True,
                ),
                LegalAcceptance(
                    user_id=USER_ID,
                    document_type="terms",
                    document_version=TERMS_VERSION,
                ),
                LegalAcceptance(
                    user_id=USER_ID,
                    document_type="privacy_notice",
                    document_version=PRIVACY_POLICY_VERSION,
                ),
                Session(
                    id=SESSION_ID,
                    user_id=USER_ID,
                    token_hash=token_digest(RAW_SESSION_TOKEN),
                    csrf_hash=token_digest(RAW_CSRF_TOKEN),
                    created_at=now,
                    last_seen_at=now,
                    idle_expires_at=now + timedelta(days=7),
                    absolute_expires_at=now + timedelta(days=30),
                ),
            ]
        )


def _item_rows(start: int, stop: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index in range(start, stop):
        produced_year = 1960 + (index % 60)
        rows.append(
            {
                "id": _item_id(index),
                "owner_user_id": USER_ID,
                "collection_id": COLLECTION_ID,
                "name": f"R3D synthetic model {index:05d}",
                "lifecycle_status": "owned",
                "holding_role": "collection",
                "visibility": "private",
                "model_manufacturer": f"Maker {index % 40:02d}",
                "model_number": f"A{index % 500}{chr(65 + (index % 3))}",
                "issue_number": f"{index % 100:03d}" if index % 13 else "Special-A",
                "series": f"Series {index % 25:02d}",
                "production_start": date(produced_year, 1, 1),
                "production_end": date(produced_year, 12, 31),
                "production_precision": "year",
                "condition": "good" if index % 2 else "excellent",
            }
        )
    return rows


def _acquisition_rows(start: int, stop: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index in range(start, stop):
        if index % 5 == 0:
            continue
        year = 2010 + (index % 16)
        precision = "unknown" if index % 11 == 0 else "year"
        price: Decimal | None = None if index % 7 == 0 else Decimal(index % 5000)
        if index % 17 == 0:
            price = Decimal(0)
        rows.append(
            {
                "id": _acquisition_id(index),
                "collection_item_id": _item_id(index),
                "owner_user_id": USER_ID,
                "acquisition_type": ["purchase", "gift", "exchange", "other"][index % 4],
                "date_start": None if precision == "unknown" else date(year, 1, 1),
                "date_end": None if precision == "unknown" else date(year, 12, 31),
                "date_precision": precision,
                "seller_name": None if index % 9 == 0 else f"Dealer {index % 30:02d}",
                "price": price,
                "currency": None if price is None else ("RUB" if index % 2 == 0 else "EUR"),
            }
        )
    return rows


async def _seed_rows(database: Database, start: int, stop: int) -> None:
    for chunk_start in range(start, stop, 1_000):
        chunk_stop = min(chunk_start + 1_000, stop)
        async with database.sessions() as session, session.begin():
            await session.execute(insert(CollectionItem), _item_rows(chunk_start, chunk_stop))
            acquisitions = _acquisition_rows(chunk_start, chunk_stop)
            if acquisitions:
                await session.execute(insert(Acquisition), acquisitions)


async def _analyze_fixture_tables(database: Database) -> None:
    async with database.engine.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        await connection.execute(text("ANALYZE collection_items, acquisitions"))


async def _measure(
    client: AsyncClient,
    database: Database,
    *,
    name: str,
    params: dict[str, str | int],
) -> dict[str, Any]:
    statements = 0
    page_size = int(params.get("page_size", PAGE_SIZE))

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = time.perf_counter()
    try:
        response = await client.get(
            f"/api/v1/collections/{COLLECTION_ID}/items",
            params={"page_size": PAGE_SIZE, **params},
        )
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1_000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["items"]) <= page_size
    return {
        "name": name,
        "query_count": statements,
        "elapsed_ms": round(elapsed_ms, 3),
        "response_bytes": len(response.content),
        "total": payload["total"],
        "returned": len(payload["items"]),
        "page_size": page_size,
    }


async def _plans(database: Database) -> dict[str, list[str]]:
    statements = {
        "price_sort_rub": """
            SELECT ci.id
            FROM collection_items AS ci
            LEFT JOIN acquisitions AS a
              ON a.collection_item_id = ci.id AND a.owner_user_id = :owner_id
            WHERE ci.owner_user_id = :owner_id
              AND ci.collection_id = :collection_id
              AND ci.deleted_at IS NULL AND ci.archived_at IS NULL
              AND ci.lifecycle_status = 'owned' AND ci.holding_role = 'collection'
              AND a.currency = 'RUB' AND a.price BETWEEN 0 AND 2500
            ORDER BY a.price ASC NULLS LAST, ci.id ASC
            LIMIT 24
        """,
        "acquisition_overlap": """
            SELECT ci.id
            FROM collection_items AS ci
            LEFT JOIN acquisitions AS a
              ON a.collection_item_id = ci.id AND a.owner_user_id = :owner_id
            WHERE ci.owner_user_id = :owner_id
              AND ci.collection_id = :collection_id
              AND ci.deleted_at IS NULL AND ci.archived_at IS NULL
              AND ci.lifecycle_status = 'owned' AND ci.holding_role = 'collection'
              AND a.date_precision IS NOT NULL AND a.date_precision <> 'unknown'
              AND a.date_start IS NOT NULL
              AND COALESCE(a.date_end, a.date_start) >= DATE '2020-01-01'
              AND a.date_start <= DATE '2021-12-31'
            ORDER BY a.date_start DESC NULLS LAST, ci.id ASC
            LIMIT 24
        """,
        "exact_issue": """
            SELECT ci.id
            FROM collection_items AS ci
            LEFT JOIN acquisitions AS a
              ON a.collection_item_id = ci.id AND a.owner_user_id = :owner_id
            WHERE ci.owner_user_id = :owner_id
              AND ci.collection_id = :collection_id
              AND ci.deleted_at IS NULL AND ci.archived_at IS NULL
              AND ci.lifecycle_status = 'owned' AND ci.holding_role = 'collection'
              AND lower(btrim(ci.issue_number)) = '007'
            ORDER BY ci.created_at DESC NULLS LAST, ci.id ASC
            LIMIT 24
        """,
        "exact_issue_count": """
            SELECT count(*)
            FROM collection_items AS ci
            LEFT JOIN acquisitions AS a
              ON a.collection_item_id = ci.id AND a.owner_user_id = :owner_id
            WHERE ci.owner_user_id = :owner_id
              AND ci.collection_id = :collection_id
              AND ci.deleted_at IS NULL AND ci.archived_at IS NULL
              AND ci.lifecycle_status = 'owned' AND ci.holding_role = 'collection'
              AND lower(btrim(ci.issue_number)) = '007'
        """,
    }
    plans: dict[str, list[str]] = {}
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET LOCAL jit = off"))
        for name, statement in statements.items():
            result = await session.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {statement}"),
                {"owner_id": USER_ID, "collection_id": COLLECTION_ID},
            )
            plans[name] = [str(line) for line in result.scalars()]
    return plans


async def _cleanup(database: Database) -> dict[str, int]:
    async with database.sessions() as session:
        deleted_users = int(
            (await session.scalar(select(func.count()).where(User.id == USER_ID))) or 0
        )
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await session.execute(delete(User).where(User.id == USER_ID))
    async with database.sessions() as session:
        remaining_items = int(
            (
                await session.scalar(
                    select(func.count()).where(CollectionItem.owner_user_id == USER_ID)
                )
            )
            or 0
        )
        remaining_acquisitions = int(
            (await session.scalar(select(func.count()).where(Acquisition.owner_user_id == USER_ID)))
            or 0
        )
        remaining_users = int(
            (await session.scalar(select(func.count()).where(User.id == USER_ID))) or 0
        )
    summary = {
        "deleted_users": deleted_users,
        "remaining_users": remaining_users,
        "remaining_items": remaining_items,
        "remaining_acquisitions": remaining_acquisitions,
    }
    if any(
        summary[key] for key in ("remaining_users", "remaining_items", "remaining_acquisitions")
    ):
        raise RuntimeError(f"exact R3D fixture cleanup incomplete: {summary}")
    return summary


async def _run(output: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        await _assert_fixture_absent(database)
        await _seed_identity(database)
        await _seed_rows(database, 0, 100)
        await _analyze_fixture_tables(database)
        settings = Settings()
        app = create_app(settings=settings, database=database)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            cookies={settings.session_cookie_name: RAW_SESSION_TOKEN},
        ) as client:
            small = [
                await _measure(client, database, name="small_default", params={}),
                await _measure(
                    client,
                    database,
                    name="small_price_sort_rub",
                    params={"sort_by": "acquisition_price", "price_currency": "RUB"},
                ),
            ]
            await _seed_rows(database, 100, TOTAL_ROWS)
            await _analyze_fixture_tables(database)
            large = [
                await _measure(client, database, name="large_default", params={}),
                await _measure(
                    client,
                    database,
                    name="large_price_sort_rub",
                    params={
                        "sort_by": "acquisition_price",
                        "sort_direction": "asc",
                        "price_currency": "RUB",
                        "price_min": "0",
                        "price_max": "2500",
                    },
                ),
                await _measure(
                    client,
                    database,
                    name="large_acquisition_overlap",
                    params={
                        "acquired_from": "2020-01-01",
                        "acquired_to": "2021-12-31",
                        "sort_by": "acquisition_date",
                    },
                ),
                await _measure(
                    client,
                    database,
                    name="large_exact_issue_page_1",
                    params={"issue_number_exact": "007", "page_size": 1},
                ),
                await _measure(
                    client,
                    database,
                    name="large_exact_issue_page_24",
                    params={"issue_number_exact": "007", "page_size": 24},
                ),
                await _measure(
                    client,
                    database,
                    name="large_seller_sort",
                    params={"sort_by": "seller", "sort_direction": "asc"},
                ),
            ]
            assert small[0]["query_count"] == large[0]["query_count"]
            assert small[1]["query_count"] == large[1]["query_count"]
            exact_one = next(row for row in large if row["name"] == "large_exact_issue_page_1")
            exact_twenty_four = next(
                row for row in large if row["name"] == "large_exact_issue_page_24"
            )
            assert exact_one["total"] == exact_twenty_four["total"]
            assert exact_one["returned"] == 1
            assert exact_twenty_four["returned"] == 24
            assert exact_one["query_count"] == exact_twenty_four["query_count"]
            assert max(row["query_count"] for row in [*small, *large]) <= 20
            plans = await _plans(database)
        cleanup = await _cleanup(database)
        await asyncio.to_thread(
            _write_json,
            output,
            {
                "fixture": {
                    "rows": TOTAL_ROWS,
                    "page_size": PAGE_SIZE,
                    "user_id": str(USER_ID),
                    "collection_id": str(COLLECTION_ID),
                },
                "measurements": [*small, *large],
                "plans": plans,
                "cleanup": cleanup,
            },
        )
    except Exception:
        try:
            await _cleanup(database)
        except Exception as cleanup_error:
            raise RuntimeError(
                f"R3D run failed and exact cleanup also failed: {cleanup_error}"
            ) from cleanup_error
        raise
    finally:
        await database.dispose()


async def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("r3d-performance.json"))
    args = parser.parse_args()
    if args.cleanup:
        database = Database(_guarded_database_url())
        try:
            print(json.dumps(await _cleanup(database), sort_keys=True))
        finally:
            await database.dispose()
        return
    await _run(args.output)
    print(json.dumps({"status": "ok", "output": str(args.output)}, sort_keys=True))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    asyncio.run(_main())
