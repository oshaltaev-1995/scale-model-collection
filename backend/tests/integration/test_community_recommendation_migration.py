"""COMMUNITY-5 recommendation feedback migration and rollback coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_recommendation_feedback_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261010_0049")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261010_0050")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            tables = set(
                await connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename "
                        "IN ('post_impressions','post_viewer_preferences',"
                        "'author_recommendation_preferences')"
                    )
                )
            )
            constraints = set(
                await connection.scalars(
                    text(
                        "SELECT conname FROM pg_constraint WHERE conrelid IN "
                        "('post_impressions'::regclass,'post_viewer_preferences'::regclass,"
                        "'author_recommendation_preferences'::regclass)"
                    )
                )
            )
            cascades = int(
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.referential_constraints "
                        "WHERE constraint_schema='public' AND delete_rule='CASCADE' AND "
                        "constraint_name IN ('fk_post_impressions_viewer',"
                        "'fk_post_impressions_post','fk_post_viewer_preferences_viewer',"
                        "'fk_post_viewer_preferences_post',"
                        "'fk_author_recommendation_preferences_viewer',"
                        "'fk_author_recommendation_preferences_author')"
                    )
                )
                or 0
            )
        assert tables == {
            "post_impressions",
            "post_viewer_preferences",
            "author_recommendation_preferences",
        }
        assert {
            "uq_post_impressions_viewer_delivery",
            "ck_post_impressions_position",
            "uq_post_viewer_preferences_viewer_post",
            "ck_post_viewer_preferences_kind",
            "uq_author_recommendation_preferences_viewer_author",
            "ck_author_recommendation_preferences_kind",
        }.issubset(constraints)
        assert cascades == 6
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261010_0049")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('posts')")) == "posts"
            assert await connection.scalar(text("SELECT to_regclass('post_impressions')")) is None
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
