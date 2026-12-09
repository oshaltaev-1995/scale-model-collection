"""Isolated additive migration coverage for P3.2a ingestion staging."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_ingestion_foundation_migration_preserves_p3_1_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260831_0014")).returncode == 0
        manufacturer_id, item_id = uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id, name, normalized_name) "
                    "VALUES (:id, 'Existing maker', 'existing maker')"
                ),
                {"id": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items "
                    "(id, manufacturer_id, name, normalized_name, article_number) "
                    "VALUES (:id, :manufacturer, 'Existing release', "
                    "'existing release', '001-A')"
                ),
                {"id": item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260831_0015")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            table_count = await connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_name = ANY(:names)"
                ),
                {
                    "names": [
                        "catalogue_sources",
                        "catalogue_ingestion_batches",
                        "catalogue_source_records",
                        "catalogue_item_source_links",
                    ]
                },
            )
            assert table_count == 4
            preserved = (
                await connection.execute(
                    text("SELECT name, article_number FROM catalogue_items WHERE id = :id"),
                    {"id": item_id},
                )
            ).one()
            assert preserved == ("Existing release", "001-A")
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260831_0014")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name = ANY(:names)"
                    ),
                    {
                        "names": [
                            "catalogue_sources",
                            "catalogue_ingestion_batches",
                            "catalogue_source_records",
                            "catalogue_item_source_links",
                        ]
                    },
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id = :id"), {"id": item_id}
                )
                == 1
            )
        await database.dispose()

        reupgraded = await _alembic(database_url, "upgrade", "20260831_0015")
        assert reupgraded.returncode == 0, reupgraded.stderr


@pytest.mark.integration
async def test_fresh_base_upgrades_to_single_current_head() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert EXPECTED_ALEMBIC_HEAD_OUTPUT in heads.stdout
