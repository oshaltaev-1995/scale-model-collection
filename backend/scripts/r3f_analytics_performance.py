"""Measure R3F selected-owned Analytics over an isolated 10,000-item fixture.

The guarded script calls the real HTTP projection for one, several, and all owned
Collections, records SQL count/latency/response size plus representative plans,
and removes only the exact synthetic owner through its database cascade.
"""

# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import r3d_navigator_performance as r3d
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, func, select, text
from sqlalchemy.engine import make_url
from tests.synthetic_collection import seed_synthetic_collection

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    Acquisition,
    Collection,
    CollectionItem,
    CustomEvent,
    User,
    Valuation,
    WishlistItem,
)

TOTAL_ROWS = 10_000


def _guarded_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R3F_ANALYTICS_PERF") != "1":
        raise RuntimeError("R3F performance fixture requires SMC_R3F_ANALYTICS_PERF=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R3F performance fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R3F performance fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R3F performance fixture requires a PostgreSQL *_test database")
    return database_url


async def _seed(database: Database) -> tuple[UUID, ...]:
    await r3d._assert_fixture_absent(database)  # noqa: SLF001
    await r3d._seed_identity(database)  # noqa: SLF001
    async with database.sessions() as session, session.begin():
        seeded = await seed_synthetic_collection(
            session,
            owner_user_id=r3d.USER_ID,
            default_collection_id=r3d.COLLECTION_ID,
            item_count=TOTAL_ROWS,
        )
    collection_ids = tuple(cast(list[UUID], seeded["collection_ids"]))
    if len(collection_ids) != 5 or not all(isinstance(value, UUID) for value in collection_ids):
        raise RuntimeError("R3F performance fixture did not create five owned Collections")
    async with database.engine.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        await connection.execute(
            text(
                "ANALYZE collection_items, acquisitions, dispositions, valuations, "
                "custom_events, wishlist_items, collection_categories"
            )
        )
    return collection_ids


def _params(
    scope: str, collection_ids: tuple[UUID, ...]
) -> list[tuple[str, str | int | float | bool | None]]:
    params: list[tuple[str, str | int | float | bool | None]] = [
        ("scope", scope),
        ("period", "year"),
        ("valuation_scope", "owned"),
    ]
    params.extend(("collection_id", str(collection_id)) for collection_id in collection_ids)
    return params


async def _measure(
    client: AsyncClient,
    database: Database,
    *,
    name: str,
    scope: str,
    collection_ids: tuple[UUID, ...] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = time.perf_counter()
    try:
        response = await client.get(
            "/api/v1/analytics/summary",
            params=_params(scope, collection_ids),
        )
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1_000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert "storage_key" not in response.text
    assert "private_notes" not in response.text
    return (
        {
            "name": name,
            "query_count": statements,
            "elapsed_ms": round(elapsed_ms, 3),
            "response_bytes": len(response.content),
            "state_total": sum(payload["overview"]["state"].values()),
            "acquisition_count": payload["acquisitions"]["recorded_count"],
            "valued_item_count": payload["valuations"]["current"]["valued_item_count"],
        },
        payload,
    )


async def _plans(database: Database, collection_ids: tuple[UUID, ...]) -> dict[str, list[str]]:
    base = """
        FROM collection_items AS ci
        WHERE ci.owner_user_id = :owner_id
          AND ci.deleted_at IS NULL
          AND ci.collection_id = ANY(:collection_ids)
    """
    statements = {
        "selected_state_counts": f"""
            SELECT ci.lifecycle_status, ci.holding_role, count(*)
            {base}
            GROUP BY ci.lifecycle_status, ci.holding_role
        """,
        "selected_purchase_currency_totals": """
            SELECT a.currency, sum(a.price)
            FROM acquisitions AS a
            JOIN collection_items AS ci ON ci.id = a.collection_item_id
            WHERE a.owner_user_id = :owner_id
              AND ci.owner_user_id = :owner_id
              AND ci.deleted_at IS NULL
              AND ci.collection_id = ANY(:collection_ids)
              AND a.acquisition_type = 'purchase'
              AND a.price IS NOT NULL
              AND a.currency IS NOT NULL
            GROUP BY a.currency
        """,
        "selected_latest_valuations": """
            SELECT ranked.currency, sum(ranked.amount)
            FROM (
              SELECT v.currency, v.amount,
                     row_number() OVER (
                       PARTITION BY v.collection_item_id, v.currency
                       ORDER BY v.valued_start DESC NULLS LAST,
                                v.created_at DESC, v.id DESC
                     ) AS row_number
              FROM valuations AS v
              JOIN collection_items AS ci ON ci.id = v.collection_item_id
              WHERE v.owner_user_id = :owner_id
                AND ci.owner_user_id = :owner_id
                AND ci.deleted_at IS NULL
                AND ci.lifecycle_status = 'owned'
                AND ci.collection_id = ANY(:collection_ids)
                AND v.voided_at IS NULL
                AND NOT EXISTS (
                  SELECT 1
                  FROM valuations AS superseder
                  WHERE superseder.supersedes_valuation_id = v.id
                )
            ) AS ranked
            WHERE ranked.row_number = 1
            GROUP BY ranked.currency
        """,
    }
    plans: dict[str, list[str]] = {}
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET LOCAL jit = off"))
        for name, statement in statements.items():
            result = await session.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {statement}"),
                {"owner_id": r3d.USER_ID, "collection_ids": list(collection_ids[:3])},
            )
            plans[name] = [str(line) for line in result.scalars()]
    return plans


async def _cleanup(database: Database) -> dict[str, int]:
    base = await r3d._cleanup(database)  # noqa: SLF001
    async with database.sessions() as session:
        remaining = {
            "remaining_users": int(
                await session.scalar(select(func.count()).where(User.id == r3d.USER_ID)) or 0
            ),
            "remaining_collections": int(
                await session.scalar(
                    select(func.count()).where(Collection.owner_user_id == r3d.USER_ID)
                )
                or 0
            ),
            "remaining_items": int(
                await session.scalar(
                    select(func.count()).where(CollectionItem.owner_user_id == r3d.USER_ID)
                )
                or 0
            ),
            "remaining_acquisitions": int(
                await session.scalar(
                    select(func.count()).where(Acquisition.owner_user_id == r3d.USER_ID)
                )
                or 0
            ),
            "remaining_valuations": int(
                await session.scalar(
                    select(func.count()).where(Valuation.owner_user_id == r3d.USER_ID)
                )
                or 0
            ),
            "remaining_events": int(
                await session.scalar(
                    select(func.count()).where(CustomEvent.owner_user_id == r3d.USER_ID)
                )
                or 0
            ),
            "remaining_wishlist": int(
                await session.scalar(
                    select(func.count()).where(WishlistItem.user_id == r3d.USER_ID)
                )
                or 0
            ),
        }
    if any(remaining.values()):
        raise RuntimeError(f"exact R3F fixture cleanup incomplete: {remaining}")
    return {**base, **remaining}


async def _run(output: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        collection_ids = await _seed(database)
        settings = Settings()
        app = create_app(settings=settings, database=database)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            cookies={settings.session_cookie_name: r3d.RAW_SESSION_TOKEN},
        ) as client:
            measurements: list[dict[str, Any]] = []
            payloads: dict[str, dict[str, Any]] = {}
            scopes = (
                ("single", "collection", collection_ids[:1]),
                ("selected_three", "selected", collection_ids[:3]),
                ("selected_all", "selected", collection_ids),
                ("all", "all", ()),
            )
            for pass_name in ("cold", "warm"):
                for name, scope, ids in scopes:
                    measurement, payload = await _measure(
                        client,
                        database,
                        name=f"{name}_{pass_name}",
                        scope=scope,
                        collection_ids=ids,
                    )
                    measurements.append(measurement)
                    payloads[f"{name}_{pass_name}"] = payload

            counts = {row["name"]: row["query_count"] for row in measurements}
            assert counts["single_warm"] == counts["selected_three_warm"]
            assert counts["selected_three_warm"] == counts["selected_all_warm"]
            assert max(counts.values()) <= 45
            selected_all = payloads["selected_all_warm"]
            all_payload = payloads["all_warm"]
            assert selected_all["overview"]["state"] == all_payload["overview"]["state"]
            for section in (
                "recent_additions",
                "missing_metadata",
                "acquisitions",
                "dispositions",
                "composition",
                "valuations",
                "history",
            ):
                assert selected_all[section] == all_payload[section]
            assert "collections" not in all_payload["scope"]
            plans = await _plans(database, collection_ids)
        cleanup = await _cleanup(database)
        payload = {
            "fixture": {
                "rows": TOTAL_ROWS,
                "collection_ids": [str(value) for value in collection_ids],
                "selected_unique_limit": 50,
                "raw_collection_id_limit": 100,
            },
            "measurements": measurements,
            "plans": plans,
            "cleanup": cleanup,
        }
        await asyncio.to_thread(_write_json, output, payload)
    except Exception:
        try:
            await _cleanup(database)
        except Exception as cleanup_error:
            raise RuntimeError(
                f"R3F run failed and exact cleanup also failed: {cleanup_error}"
            ) from cleanup_error
        raise
    finally:
        await database.dispose()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


async def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("r3f-analytics-performance.json"))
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


if __name__ == "__main__":
    asyncio.run(_main())
