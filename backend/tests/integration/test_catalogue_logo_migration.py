"""Catalogue logo and manufacturer media-cohort migration round-trip coverage."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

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
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr


@pytest.mark.integration
async def test_catalogue_logo_operation_migration_is_additive_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261028_0064")).returncode == 0
        existing_logo = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_logos "
                    "(id, target_kind, target_key, status, original_filename, "
                    "declared_media_type, quarantine_storage_key, rights_basis, usage_context, "
                    "legal_note) VALUES (:id, 'manufacturer_group', 'deagostini', 'disabled', "
                    "'legacy.png', 'image/png', :quarantine, 'generated', 'legacy context', "
                    "'legacy note')"
                ),
                {"id": existing_logo, "quarantine": f"catalogue-logos/legacy/{existing_logo}"},
            )
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261028_0065")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            preserved = await connection.scalar(
                text("SELECT count(*) FROM catalogue_logos WHERE id=:id"),
                {"id": existing_logo},
            )
            operations = await connection.scalar(
                text("SELECT count(*) FROM catalogue_logo_operations")
            )
            operation_index = await connection.scalar(
                text(
                    "SELECT count(*) FROM pg_indexes WHERE schemaname='public' "
                    "AND tablename='catalogue_logo_operations' "
                    "AND indexname='ix_catalogue_logo_operations_target_created'"
                )
            )
        assert preserved == 1
        assert operations == 0
        assert operation_index == 1
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261028_0064")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            operation_table = await connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name='catalogue_logo_operations'"
                )
            )
            preserved = await connection.scalar(
                text("SELECT count(*) FROM catalogue_logos WHERE id=:id"),
                {"id": existing_logo},
            )
        assert operation_table == 0
        assert preserved == 1
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
