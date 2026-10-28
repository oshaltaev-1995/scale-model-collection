"""Catalogue logo and manufacturer media-cohort migration round-trip coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_logo_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261021_0056")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261021_0058")
        assert upgrade.returncode == 0, upgrade.stderr

        database = Database(database_url)
        async with database.engine.connect() as connection:
            logo_table = await connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name='catalogue_logos'"
                )
            )
            active_index = await connection.scalar(
                text(
                    "SELECT count(*) FROM pg_indexes WHERE schemaname='public' "
                    "AND tablename='catalogue_logos' "
                    "AND indexname='uq_catalogue_logos_active_target'"
                )
            )
            cohort_constraint = await connection.scalar(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                    "WHERE conname='ck_catalogue_media_cohort_publications_scope_kind'"
                )
            )
        assert logo_table == 1
        assert active_index == 1
        assert cohort_constraint is not None and "manufacturer" in cohort_constraint
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261021_0056")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            logo_table = await connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name='catalogue_logos'"
                )
            )
            cohort_constraint = await connection.scalar(
                text(
                    "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                    "WHERE conname='ck_catalogue_media_cohort_publications_scope_kind'"
                )
            )
        assert logo_table == 0
        assert cohort_constraint is not None and "manufacturer" not in cohort_constraint
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == "20261028_0063 (head)"
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
