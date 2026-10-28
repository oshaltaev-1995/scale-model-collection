"""Additive migration coverage for durable Catalogue Quick Publish evidence."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_quick_publish_migration_is_additive_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261027_0062")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            before_items = await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
            before_media = await connection.scalar(text("SELECT count(*) FROM catalogue_media"))
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261028_0063")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
                == before_items
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_media"))
                == before_media
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_quick_publish_intents')")
                )
                == "catalogue_media_quick_publish_intents"
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_quick_publish_steps')")
                )
                == "catalogue_media_quick_publish_steps"
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT constraint_name FROM information_schema.table_constraints "
                        "WHERE table_name = 'catalogue_media_quick_publish_intents'"
                    )
                )
            )
            assert {
                "uq_catalogue_media_quick_publish_media",
                "uq_catalogue_media_quick_publish_key",
                "ck_catalogue_media_quick_publish_authority",
                "ck_catalogue_media_quick_publish_draft_authority",
            } <= constraints
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261027_0062")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_quick_publish_intents')")
                )
                is None
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
                == before_items
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_media"))
                == before_media
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
