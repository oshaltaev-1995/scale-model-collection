"""Additive migration coverage for per-item Catalogue media publication events."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_item_publication_migration_is_additive_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261023_0061")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            before = await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261027_0062")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == before
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_item_publications')")
                )
                == "catalogue_media_item_publications"
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT constraint_name FROM information_schema.table_constraints "
                        "WHERE table_name = 'catalogue_media_item_publications'"
                    )
                )
            )
            assert {
                "uq_catalogue_media_item_publications_item_event",
                "ck_catalogue_media_item_publications_event_shape",
            } <= constraints
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261023_0061")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_item_publications')")
                )
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == before
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
