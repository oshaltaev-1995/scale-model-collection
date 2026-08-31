"""Isolated additive migration coverage for P3.1 Catalogue Foundation."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import (
    _alembic,
    _migration_database,
    _seed_pre_migration_data,
)

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_foundation_migration_preserves_items_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0010")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        assert (await _alembic(database_url, "upgrade", "20260829_0013")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            before = (
                await connection.execute(
                    text(
                        "SELECT id, name, colour, colour_hex FROM collection_items WHERE id = :item"
                    ),
                    {"item": ids["exact_item"]},
                )
            ).one()
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260831_0014")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        manufacturer_id, series_id, scale_id, catalogue_item_id = (
            uuid4(),
            uuid4(),
            uuid4(),
            uuid4(),
        )
        async with database.engine.begin() as connection:
            after = (
                await connection.execute(
                    text(
                        "SELECT id, name, colour, colour_hex FROM collection_items WHERE id = :item"
                    ),
                    {"item": ids["exact_item"]},
                )
            ).one()
            assert after == before
            assert (
                await connection.scalar(
                    text("SELECT catalogue_item_id FROM collection_items WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
                is None
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id, name, normalized_name) "
                    "VALUES (:id, 'DeAgostini', 'deagostini')"
                ),
                {"id": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_series (id, manufacturer_id, name, normalized_name) "
                    "VALUES (:id, :manufacturer, 'Автолегенды СССР', 'автолегенды ссср')"
                ),
                {"id": series_id, "manufacturer": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_scales (id, denominator, display_name) "
                    "VALUES (:id, 43, '1:43')"
                ),
                {"id": scale_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items "
                    "(id, manufacturer_id, series_id, scale_id, name, normalized_name, "
                    "issue_number) VALUES "
                    "(:id, :manufacturer, :series, :scale, 'Москвич-407', "
                    "'москвич-407', '1')"
                ),
                {
                    "id": catalogue_item_id,
                    "manufacturer": manufacturer_id,
                    "series": series_id,
                    "scale": scale_id,
                },
            )
            await connection.execute(
                text("UPDATE collection_items SET catalogue_item_id = :catalogue WHERE id = :item"),
                {"catalogue": catalogue_item_id, "item": ids["exact_item"]},
            )
            await connection.execute(
                text("DELETE FROM catalogue_items WHERE id = :id"),
                {"id": catalogue_item_id},
            )
            assert (
                await connection.scalar(
                    text("SELECT catalogue_item_id FROM collection_items WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
                is None
            )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260829_0013")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'collection_items' "
                        "AND column_name = 'catalogue_item_id'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name LIKE 'catalogue_%'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM collection_items WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
                == 1
            )
        await database.dispose()

        reupgraded = await _alembic(database_url, "upgrade", "20260831_0014")
        assert reupgraded.returncode == 0, reupgraded.stderr
