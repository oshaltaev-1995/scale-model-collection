"""COMMUNITY-2 migration shape, FK actions, rollback, and drift coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_community_interactions_upgrade_downgrade_and_reupgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261009_0047")).returncode == 0
        upgrade = await _alembic(database_url, "upgrade", "20261010_0048")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            tables = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename IN "
                        "('post_reactions','post_comments','saved_posts',"
                        "'community_content_reports','community_report_media_evidence')"
                    )
                )
            }
            constraints = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT conname FROM pg_constraint WHERE conrelid IN "
                        "('post_reactions'::regclass,'post_comments'::regclass,"
                        "'community_content_reports'::regclass,'notifications'::regclass)"
                    )
                )
            }
        assert tables == {
            "post_reactions",
            "post_comments",
            "saved_posts",
            "community_content_reports",
            "community_report_media_evidence",
        }
        assert {
            "uq_post_reactions_post_user",
            "fk_post_comments_parent_same_post",
            "ck_community_reports_target_shape",
            "ck_notifications_target_shape",
        }.issubset(constraints)
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261009_0047")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('posts')")) == "posts"
            assert await connection.scalar(text("SELECT to_regclass('post_comments')")) is None
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        heads = await _alembic(database_url, "heads")
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
