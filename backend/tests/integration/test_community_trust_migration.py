"""COMMUNITY-7 trust-safety migration and drift coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_community_trust_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261010_0050")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261010_0051")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            columns = set(
                await connection.scalars(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name='community_content_reports' AND "
                        "column_name IN ('source','automated_rule')"
                    )
                )
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT conname FROM pg_constraint WHERE conrelid IN "
                        "('community_content_reports'::regclass,'community_abuse_events'::regclass)"
                    )
                )
            )
            indexes = set(
                await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes WHERE tablename='community_content_reports'"
                    )
                )
            )
        assert columns == {"source", "automated_rule"}
        assert {
            "ck_community_reports_source",
            "ck_community_reports_automated_shape",
            "ck_community_abuse_events_type",
        }.issubset(constraints)
        assert {
            "uq_community_reports_open_automated_post",
            "uq_community_reports_open_automated_comment",
        }.issubset(indexes)
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261010_0050")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name='community_content_reports' AND "
                        "column_name IN ('source','automated_rule')"
                    )
                )
                == 0
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
