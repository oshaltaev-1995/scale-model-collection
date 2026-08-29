"""Isolated migration coverage for the post-Phase-2 item visual shade."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import (
    _alembic,
    _migration_database,
    _seed_pre_migration_data,
)

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_colour_hex_additive_migration_preserves_items_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0010")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        assert (await _alembic(database_url, "upgrade", "20260829_0012")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text("UPDATE collection_items SET colour = 'Тёмно-зелёный' WHERE id = :item"),
                {"item": ids["exact_item"]},
            )
            before_count = await connection.scalar(text("SELECT count(*) FROM collection_items"))
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260829_0013")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            row = (
                await connection.execute(
                    text("SELECT colour, colour_hex FROM collection_items WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
            ).one()
            assert row == ("Тёмно-зелёный", None)
            assert (
                await connection.scalar(text("SELECT count(*) FROM collection_items"))
                == before_count
            )
            await connection.execute(
                text("UPDATE collection_items SET colour_hex = '#A1B2C3' WHERE id = :item"),
                {"item": ids["exact_item"]},
            )

        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE collection_items SET colour_hex = '#a1b2c3' WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260829_0012")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'collection_items' AND column_name = 'colour_hex'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT colour FROM collection_items WHERE id = :item"),
                    {"item": ids["exact_item"]},
                )
                == "Тёмно-зелёный"
            )
        await database.dispose()

        reupgraded = await _alembic(database_url, "upgrade", "20260829_0013")
        assert reupgraded.returncode == 0, reupgraded.stderr
