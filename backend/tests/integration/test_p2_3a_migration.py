"""Isolated upgrade and preflight tests for the Platform P2.3a migration."""

import asyncio
import os
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from tests.destructive_safety import isolated_database_url

from scale_model_collection.database import Database

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _database_url() -> str:
    return isolated_database_url()


@asynccontextmanager
async def _migration_database() -> AsyncIterator[str]:
    base_url = make_url(_database_url())
    database_name = f"smc_p2_3a_{uuid4().hex}_test"
    admin_url = base_url.set(database="postgres")
    target_url = base_url.set(database=database_name)
    admin = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        await connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    try:
        yield target_url.render_as_string(hide_password=False)
    finally:
        async with admin.connect() as connection:
            await connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :database_name AND pid <> pg_backend_pid()"
                ),
                {"database_name": database_name},
            )
            await connection.execute(text(f'DROP DATABASE "{database_name}"'))
        await admin.dispose()


async def _alembic(database_url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "SMC_ENVIRONMENT": "test",
        "SMC_DATABASE_URL": database_url,
    }
    return await asyncio.to_thread(
        subprocess.run,
        ["uv", "run", "alembic", *arguments],
        cwd=BACKEND_ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )


async def _seed_pre_migration_data(database_url: str) -> dict[str, UUID]:
    ids = {
        "owner": uuid4(),
        "collection": uuid4(),
        "exact_item": uuid4(),
        "month_item": uuid4(),
        "year_item": uuid4(),
        "range_item": uuid4(),
        "approximate_item": uuid4(),
        "unknown_item": uuid4(),
        "null_item": uuid4(),
        "wishlist": uuid4(),
    }
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users "
                "(id, default_collection_id, email, password_hash, preferred_locale, "
                "preferred_currency, status) "
                "VALUES (:owner, :collection, 'migration@example.test', 'not-a-real-hash', "
                "'ru', 'EUR', 'active')"
            ),
            ids,
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "VALUES (:collection, :owner, 'Реальная коллекция', 'реальная-коллекция', true)"
            ),
            ids,
        )
        shapes = (
            ("exact_item", "2024-03-04", None, "exact_day", "4 марта 2024"),
            ("month_item", "2024-02-01", "2024-02-29", "month", "февраль 2024"),
            ("year_item", "2024-01-01", "2024-12-31", "year", "2024"),
            ("range_item", "2020-01-01", "2024-12-31", "range", "2020–2024"),
            (
                "approximate_item",
                "1980-01-01",
                "1989-12-31",
                "approximate",
                "примерно 1980-е",
            ),
            ("unknown_item", None, None, "unknown", "дата неизвестна"),
            ("null_item", None, None, None, None),
        )
        for id_key, start, end, precision, display in shapes:
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role, "
                    "production_start, production_end, production_precision, "
                    "production_display_text, private_notes) "
                    "VALUES (:item, :owner, :collection, :name, 'owned', 'collection', "
                    ":start, :end, :precision, :display, 'Приватная заметка — сохранить без изменений')"
                ),
                {
                    **ids,
                    "item": ids[id_key],
                    "name": f"Imported {id_key}",
                    "start": start,
                    "end": end,
                    "precision": precision,
                    "display": display,
                },
            )
        await connection.execute(
            text(
                "INSERT INTO acquisitions "
                "(id, collection_item_id, owner_user_id, acquisition_type, date_start, date_end, "
                "date_precision, date_display_text, price, currency, notes) "
                "VALUES (:id, :item, :owner, 'purchase', DATE '2024-02-01', DATE '2024-02-29', "
                "'month', 'февраль 2024', 12.34, 'EUR', 'Источник — частный')"
            ),
            {"id": uuid4(), "item": ids["exact_item"], "owner": ids["owner"]},
        )
        await connection.execute(
            text(
                "INSERT INTO packaging_records "
                "(id, collection_item_id, owner_user_id, status, acquired_start, acquired_end, "
                "acquired_precision, acquired_display_text, acquisition_price, currency, notes) "
                "VALUES (:id, :item, :owner, 'present', NULL, NULL, 'unknown', "
                "'неизвестно', 1, 'USD', 'Коробка — оригинал')"
            ),
            {"id": uuid4(), "item": ids["month_item"], "owner": ids["owner"]},
        )
        await connection.execute(
            text(
                "INSERT INTO valuations "
                "(id, collection_item_id, owner_user_id, valued_start, valued_end, "
                "valued_precision, valued_display_text, amount, currency) "
                "VALUES (:id, :item, :owner, DATE '2024-01-01', DATE '2024-12-31', "
                "'year', '2024', 100, 'EUR')"
            ),
            {"id": uuid4(), "item": ids["year_item"], "owner": ids["owner"]},
        )
        await connection.execute(
            text(
                "INSERT INTO dispositions "
                "(id, collection_item_id, owner_user_id, kind, occurred_start, occurred_end, "
                "occurred_precision, prior_holding_role) "
                "VALUES (:id, :item, :owner, 'gift', DATE '2024-03-04', NULL, "
                "'exact_day', 'collection')"
            ),
            {"id": uuid4(), "item": ids["range_item"], "owner": ids["owner"]},
        )
        await connection.execute(
            text(
                "INSERT INTO custom_events "
                "(id, collection_item_id, owner_user_id, event_type, occurred_start, occurred_end, "
                "occurred_precision, occurred_display_text, notes) "
                "VALUES (:id, :item, :owner, 'note', DATE '1980-01-01', DATE '1989-12-31', "
                "'approximate', 'примерно 1980-е', 'Юникод — сохраняется')"
            ),
            {"id": uuid4(), "item": ids["approximate_item"], "owner": ids["owner"]},
        )
        await connection.execute(
            text(
                "INSERT INTO wishlist_items "
                "(id, user_id, name, priority, fulfilled_at, fulfilled_collection_item_id) "
                "VALUES (:wishlist, :owner, 'Исполненное желание', 'normal', "
                "clock_timestamp(), :exact_item)"
            ),
            ids,
        )
    await database.dispose()
    return ids


@pytest.mark.integration
async def test_p2_3a_upgrade_preserves_representative_imported_data() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0009")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        upgraded = await _alembic(database_url, "upgrade", "20260828_0010")
        assert upgraded.returncode == 0, upgraded.stderr

        database = Database(database_url)
        async with database.sessions() as session:
            version = await session.scalar(text("SELECT version_num FROM alembic_version"))
            count = await session.scalar(select(func.count()).select_from(text("collection_items")))
            notes = await session.scalar(
                text("SELECT private_notes FROM collection_items WHERE id = :item"),
                {"item": ids["exact_item"]},
            )
            wishlist_link = await session.execute(
                text(
                    "SELECT fulfilled_at, fulfilled_collection_item_id FROM wishlist_items "
                    "WHERE id = :wishlist"
                ),
                {"wishlist": ids["wishlist"]},
            )
            fulfilled_at, fulfilled_item_id = wishlist_link.one()
        await database.dispose()

        assert version == "20260828_0010"
        assert count == 7
        assert notes == "Приватная заметка — сохранить без изменений"
        assert fulfilled_at is not None and fulfilled_item_id == ids["exact_item"]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("invalid_kind", "expected_constraint"),
    [
        ("date", "ck_acquisitions_date_shape"),
        ("currency", "ck_acquisitions_currency"),
    ],
)
async def test_p2_3a_preflight_rejects_invalid_rows_without_repair(
    invalid_kind: str, expected_constraint: str
) -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0009")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        database = Database(database_url)
        async with database.engine.begin() as connection:
            if invalid_kind == "date":
                await connection.execute(
                    text(
                        "UPDATE acquisitions SET date_start = DATE '2024-01-01', "
                        "date_end = NULL, date_precision = 'unknown' WHERE collection_item_id = :item"
                    ),
                    {"item": ids["exact_item"]},
                )
            else:
                await connection.execute(
                    text(
                        "UPDATE acquisitions SET currency = 'eur' WHERE collection_item_id = :item"
                    ),
                    {"item": ids["exact_item"]},
                )
        await database.dispose()

        rejected = await _alembic(database_url, "upgrade", "20260828_0010")
        assert rejected.returncode != 0
        assert expected_constraint in rejected.stderr

        database = Database(database_url)
        async with database.sessions() as session:
            version = await session.scalar(text("SELECT version_num FROM alembic_version"))
            stored = await session.execute(
                text(
                    "SELECT date_start, date_precision, currency FROM acquisitions "
                    "WHERE collection_item_id = :item"
                ),
                {"item": ids["exact_item"]},
            )
            date_start, precision, currency = stored.one()
        await database.dispose()
        assert version == "20260828_0009"
        if invalid_kind == "date":
            assert date_start is not None and precision == "unknown"
        else:
            assert currency == "eur"
