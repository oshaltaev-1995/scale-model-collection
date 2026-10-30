"""Measure the guarded R3E selected-owned Collection Navigator over 10,000 items.

The fixture reuses the accepted R3D synthetic identity and row builders, distributes
its items over three owned Collections, exercises the real private HTTP projection,
records representative PostgreSQL plans, and removes only its exact synthetic user.
"""

# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any
from uuid import UUID

import r3d_navigator_performance as r3d
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, insert, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import Acquisition, Collection, CollectionItem

COLLECTION_IDS = (
    r3d.COLLECTION_ID,
    UUID("73d00000-0000-4000-8000-000000000004"),
    UUID("73d00000-0000-4000-8000-000000000005"),
)
TOTAL_ROWS = 10_000


def _guarded_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R3E_NAVIGATOR_PERF") != "1":
        raise RuntimeError("R3E performance fixture requires SMC_R3E_NAVIGATOR_PERF=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R3E performance fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R3E performance fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R3E performance fixture requires a PostgreSQL *_test database")
    return database_url


async def _seed_identity(database: Database) -> None:
    await r3d._seed_identity(database)  # noqa: SLF001
    async with database.sessions() as session, session.begin():
        session.add_all(
            [
                Collection(
                    id=COLLECTION_IDS[1],
                    owner_user_id=r3d.USER_ID,
                    name="R3E performance cabinet",
                    slug="r3e-performance-cabinet",
                    is_default=False,
                ),
                Collection(
                    id=COLLECTION_IDS[2],
                    owner_user_id=r3d.USER_ID,
                    name="R3E performance archive",
                    slug="r3e-performance-archive",
                    is_default=False,
                ),
            ]
        )


async def _seed_rows(database: Database, start: int, stop: int) -> None:
    for chunk_start in range(start, stop, 1_000):
        chunk_stop = min(chunk_start + 1_000, stop)
        items = r3d._item_rows(chunk_start, chunk_stop)  # noqa: SLF001
        for index, row in enumerate(items, start=chunk_start):
            row["collection_id"] = COLLECTION_IDS[index % len(COLLECTION_IDS)]
        async with database.sessions() as session, session.begin():
            await session.execute(insert(CollectionItem), items)
            acquisitions = r3d._acquisition_rows(chunk_start, chunk_stop)  # noqa: SLF001
            if acquisitions:
                await session.execute(insert(Acquisition), acquisitions)


def _scope_params(mode: str, collection_ids: tuple[UUID, ...]) -> list[tuple[str, str]]:
    params = [("scope", mode)]
    params.extend(("collection_id", str(collection_id)) for collection_id in collection_ids)
    return params


async def _measure(
    client: AsyncClient,
    database: Database,
    *,
    name: str,
    scope: str,
    collection_ids: tuple[UUID, ...] = (),
    page_size: int = 24,
) -> dict[str, Any]:
    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = time.perf_counter()
    try:
        response = await client.get(
            "/api/v1/search/items",
            params=[
                *_scope_params(scope, collection_ids),
                ("view", "current"),
                ("role", "collection"),
                ("q", "R3D synthetic model"),
                ("sort_by", "name"),
                ("sort_direction", "asc"),
                ("page_size", str(page_size)),
            ],
        )
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1_000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["items"]) <= page_size
    assert all("storage_key" not in row for row in payload["items"])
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
    collection_values = ", ".join(
        f"'{collection_id}'::uuid" for collection_id in COLLECTION_IDS[:2]
    )
    base = f"""
        FROM collection_items AS ci
        JOIN collections AS c ON c.id = ci.collection_id
        LEFT JOIN acquisitions AS a
          ON a.collection_item_id = ci.id AND a.owner_user_id = :owner_id
        WHERE ci.owner_user_id = :owner_id
          AND c.owner_user_id = :owner_id
          AND ci.collection_id IN ({collection_values})
          AND ci.lifecycle_status = 'owned'
          AND ci.holding_role = 'collection'
          AND ci.archived_at IS NULL
          AND ci.deleted_at IS NULL
          AND (
            ci.name ILIKE '%R3D synthetic model%'
            OR ci.model_number ILIKE '%R3D synthetic model%'
          )
    """
    statements = {
        "selected_two_count": f"SELECT count(*) {base}",
        "selected_two_ordered_page": (
            f"SELECT ci.id, c.name {base} ORDER BY ci.name ASC NULLS LAST, ci.id ASC LIMIT 24"
        ),
    }
    plans: dict[str, list[str]] = {}
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET LOCAL jit = off"))
        for name, statement in statements.items():
            result = await session.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {statement}"),
                {"owner_id": r3d.USER_ID},
            )
            plans[name] = [str(line) for line in result.scalars()]
    return plans


async def _run(output: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        await r3d._assert_fixture_absent(database)  # noqa: SLF001
        await _seed_identity(database)
        await _seed_rows(database, 0, 100)
        await r3d._analyze_fixture_tables(database)  # noqa: SLF001
        settings = Settings()
        app = create_app(settings=settings, database=database)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            cookies={settings.session_cookie_name: r3d.RAW_SESSION_TOKEN},
        ) as client:
            small = [
                await _measure(
                    client,
                    database,
                    name="small_singleton",
                    scope="selected",
                    collection_ids=(COLLECTION_IDS[0],),
                ),
                await _measure(
                    client,
                    database,
                    name="small_selected_two",
                    scope="selected",
                    collection_ids=COLLECTION_IDS[:2],
                ),
                await _measure(client, database, name="small_all", scope="all"),
            ]
            await _seed_rows(database, 100, TOTAL_ROWS)
            await r3d._analyze_fixture_tables(database)  # noqa: SLF001
            large_cold = [
                await _measure(
                    client,
                    database,
                    name="large_singleton_cold",
                    scope="selected",
                    collection_ids=(COLLECTION_IDS[0],),
                ),
                await _measure(
                    client,
                    database,
                    name="large_selected_two_cold",
                    scope="selected",
                    collection_ids=COLLECTION_IDS[:2],
                ),
                await _measure(client, database, name="large_all_cold", scope="all"),
                await _measure(
                    client,
                    database,
                    name="large_selected_two_page_1_cold",
                    scope="selected",
                    collection_ids=COLLECTION_IDS[:2],
                    page_size=1,
                ),
            ]
            large_warm = [
                await _measure(
                    client,
                    database,
                    name="large_singleton_warm",
                    scope="selected",
                    collection_ids=(COLLECTION_IDS[0],),
                ),
                await _measure(
                    client,
                    database,
                    name="large_selected_two_warm",
                    scope="selected",
                    collection_ids=COLLECTION_IDS[:2],
                ),
                await _measure(client, database, name="large_all_warm", scope="all"),
                await _measure(
                    client,
                    database,
                    name="large_selected_two_page_1_warm",
                    scope="selected",
                    collection_ids=COLLECTION_IDS[:2],
                    page_size=1,
                ),
            ]
            assert small[0]["query_count"] == large_cold[0]["query_count"]
            assert small[1]["query_count"] == large_cold[1]["query_count"]
            assert small[2]["query_count"] == large_cold[2]["query_count"]
            assert large_cold[0]["query_count"] == large_cold[1]["query_count"]
            assert large_cold[1]["query_count"] == large_cold[3]["query_count"]
            assert large_cold[1]["total"] == large_cold[3]["total"]
            assert large_cold[3]["returned"] == 1
            assert large_cold[1]["returned"] == 24
            assert max(row["query_count"] for row in [*small, *large_cold, *large_warm]) <= 20
            plans = await _plans(database)
        cleanup = await r3d._cleanup(database)  # noqa: SLF001
        await asyncio.to_thread(
            _write_json,
            output,
            {
                "fixture": {
                    "rows": TOTAL_ROWS,
                    "collection_ids": [str(value) for value in COLLECTION_IDS],
                    "selected_unique_limit": 50,
                    "raw_collection_id_limit": 100,
                },
                "measurements": [*small, *large_cold, *large_warm],
                "plans": plans,
                "cleanup": cleanup,
            },
        )
    except Exception:
        try:
            await r3d._cleanup(database)  # noqa: SLF001
        except Exception as cleanup_error:
            raise RuntimeError(
                f"R3E run failed and exact cleanup also failed: {cleanup_error}"
            ) from cleanup_error
        raise
    finally:
        await database.dispose()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


async def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("r3e-performance.json"))
    args = parser.parse_args()
    database = Database(_guarded_database_url())
    if args.cleanup:
        try:
            print(json.dumps(await r3d._cleanup(database), sort_keys=True))  # noqa: SLF001
        finally:
            await database.dispose()
        return
    await database.dispose()
    await _run(args.output)
    print(json.dumps({"status": "ok", "output": str(args.output)}, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(_main())
