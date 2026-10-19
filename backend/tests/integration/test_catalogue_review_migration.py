"""Additive migration coverage for Catalogue review/publication state."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_review_migration_is_additive_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261017_0053")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            before = await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261020_0054")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == before
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_item_media_decisions')")
                )
                == "catalogue_item_media_decisions"
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_cohort_publications')")
                )
                == "catalogue_media_cohort_publications"
            )
            columns = set(
                await connection.scalars(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'catalogue_items'"
                    )
                )
            )
            assert {"display_name_ru", "normalized_display_name_ru"} <= columns
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261017_0053")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_item_media_decisions')")
                )
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == before
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
