"""COMMUNITY-4 interest graph migration shape and rollback coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_interest_graph_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261010_0048")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261010_0049")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            tables = set(
                await connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename "
                        "IN ('interest_terms','post_interest_terms','user_interest_signals')"
                    )
                )
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT conname FROM pg_constraint WHERE conrelid IN "
                        "('interest_terms'::regclass,'post_interest_terms'::regclass,"
                        "'user_interest_signals'::regclass)"
                    )
                )
            )
        assert tables == {"interest_terms", "post_interest_terms", "user_interest_signals"}
        assert {
            "uq_interest_terms_identity",
            "uq_post_interest_terms_post_term",
            "uq_user_interest_signals_source",
            "fk_user_interest_signals_user",
        }.issubset(constraints)
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261010_0048")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('posts')")) == "posts"
            assert await connection.scalar(text("SELECT to_regclass('interest_terms')")) is None
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
