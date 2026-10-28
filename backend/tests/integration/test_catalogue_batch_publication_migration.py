"""Additive migration coverage for durable selective Catalogue publication batches."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_batch_publication_migration_is_additive_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261028_0063")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            before_items = await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
            before_publications = await connection.scalar(
                text("SELECT count(*) FROM catalogue_media_item_publications")
            )
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261028_0064")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
                == before_items
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_media_item_publications")
                )
                == before_publications
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_batch_publications')")
                )
                == "catalogue_media_batch_publications"
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_batch_publication_items')")
                )
                == "catalogue_media_batch_publication_items"
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT constraint_name FROM information_schema.table_constraints "
                        "WHERE table_name = 'catalogue_media_batch_publication_items'"
                    )
                )
            )
            assert {
                "uq_catalogue_media_batch_publication_item",
                "uq_catalogue_media_batch_publication_ordinal",
                "ck_catalogue_media_batch_publication_item_terminal",
                "ck_catalogue_media_batch_publication_item_success",
            } <= constraints
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261028_0063")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_media_batch_publications')")
                )
                is None
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_items"))
                == before_items
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_media_item_publications")
                )
                == before_publications
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
