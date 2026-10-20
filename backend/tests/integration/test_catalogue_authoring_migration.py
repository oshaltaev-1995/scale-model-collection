"""Additive migration coverage for Catalogue authoring and immutable revisions."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_authoring_migration_backfills_published_scope_revisions() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261020_0054")).returncode == 0
        maker_id = uuid4()
        series_id = uuid4()
        scale_id = uuid4()
        series_item_id = uuid4()
        standalone_item_id = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id,name,normalized_name) "
                    "VALUES (:id,'Migration maker','migration maker')"
                ),
                {"id": maker_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_series (id,manufacturer_id,name,normalized_name) "
                    "VALUES (:id,:manufacturer_id,'Migration series','migration series')"
                ),
                {"id": series_id, "manufacturer_id": maker_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_scales (id,denominator,display_name) "
                    "VALUES (:id,43,'1:43')"
                ),
                {"id": scale_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items "
                    "(id,manufacturer_id,series_id,scale_id,name,normalized_name) VALUES "
                    "(:series_item,:maker,:series,:scale,'Series item','series item'),"
                    "(:standalone_item,:maker,NULL,:scale,'Standalone item','standalone item')"
                ),
                {
                    "series_item": series_item_id,
                    "standalone_item": standalone_item_id,
                    "maker": maker_id,
                    "series": series_id,
                    "scale": scale_id,
                },
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == 2
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_content_revisions "
                        "WHERE status='published' AND revision_number=1 "
                        "AND published_at IS NOT NULL"
                    )
                )
                == 2
            )
            scopes = set(
                await connection.scalars(text("SELECT scope_kind FROM catalogue_content_revisions"))
            )
            assert scopes == {"series", "manufacturer"}
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_content_revision_items")
                )
                == 2
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_items "
                        "WHERE editorial_state='published' AND lock_version=1"
                    )
                )
                == 2
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261020_0054")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.catalogue_content_revisions')")
                )
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_items")) == 2
        await database.dispose()
