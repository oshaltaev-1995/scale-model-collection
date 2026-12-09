"""Catalogue Wishlist identity-link migration round-trip coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_wishlist_progress_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261021_0055")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261021_0056")
        assert upgrade.returncode == 0, upgrade.stderr

        database = Database(database_url)
        async with database.engine.connect() as connection:
            columns = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema='public' AND table_name='wishlist_items'"
                    )
                )
            }
            indexes = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes WHERE schemaname='public' "
                        "AND tablename='wishlist_items'"
                    )
                )
            }
            fk_delete = await connection.scalar(
                text(
                    "SELECT confdeltype FROM pg_constraint "
                    "WHERE conname='fk_wishlist_items_catalogue_item'"
                )
            )
        assert "catalogue_item_id" in columns
        assert "series" in columns
        assert {
            "ix_wishlist_items_catalogue_item",
            "uq_wishlist_items_active_catalogue_item",
        }.issubset(indexes)
        assert fk_delete == "r"
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261021_0055")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            remaining_columns = await connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.columns "
                    "WHERE table_schema='public' AND table_name='wishlist_items' "
                    "AND column_name IN ('catalogue_item_id','series')"
                )
            )
            assert remaining_columns == 0
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
