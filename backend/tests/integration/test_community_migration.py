"""COMMUNITY-1 migration, database constraints, and rollback coverage."""

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_community_migration_constraints_fk_actions_and_downgrade() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261006_0046")).returncode == 0
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('posts')")) is None
        await database.dispose()

        upgrade = await _alembic(database_url, "upgrade", "20261009_0047")
        assert upgrade.returncode == 0, upgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            tables = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                        "AND tablename LIKE 'post%'"
                    )
                )
            }
            constraints = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT conname FROM pg_constraint WHERE conrelid IN "
                        "('posts'::regclass, 'post_linked_objects'::regclass, "
                        "'post_media'::regclass, 'post_media_derivatives'::regclass)"
                    )
                )
            }
            fk_actions = dict(
                (
                    await connection.execute(
                        text(
                            "SELECT conname, confdeltype FROM pg_constraint "
                            "WHERE conrelid='post_linked_objects'::regclass AND contype='f'"
                        )
                    )
                ).all()
            )
            index_names = {
                row
                for row in await connection.scalars(
                    text(
                        "SELECT indexname FROM pg_indexes WHERE tablename IN "
                        "('posts', 'post_linked_objects', 'post_media')"
                    )
                )
            }

        assert tables == {
            "posts",
            "post_linked_objects",
            "post_media",
            "post_media_derivatives",
        }
        assert {
            "ck_posts_audience",
            "ck_posts_content_lifecycle",
            "ck_posts_author_lifecycle",
            "ck_post_linked_objects_exact_target",
            "ck_post_media_ready_metadata",
        }.issubset(constraints)
        assert fk_actions == {
            "fk_post_linked_objects_post": "c",
            "fk_post_linked_objects_catalogue_item": "r",
            "fk_post_linked_objects_collection_item": "c",
            "fk_post_linked_objects_collection": "c",
        }
        assert {
            "ix_posts_author_created",
            "ix_post_linked_objects_post",
            "ix_post_media_post_order",
        }.issubset(index_names)
        await database.dispose()

        downgrade = await _alembic(database_url, "downgrade", "20261006_0046")
        assert downgrade.returncode == 0, downgrade.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT to_regclass('posts')")) is None
        await database.dispose()

        reupgrade = await _alembic(database_url, "upgrade", "head")
        assert reupgrade.returncode == 0, reupgrade.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        check = await _alembic(database_url, "check")
        assert check.returncode == 0, check.stderr
