"""Migration coverage for the P6.7 community moderation capability."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_moderation_capability_migration_defaults_false_and_preserves_reviewer() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260929_0036")).returncode == 0
        database = Database(database_url)
        user_id, collection_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status, is_catalogue_reviewer) VALUES "
                    "(:id, :collection, 'existing-reviewer@example.test', 'hash', 'en', 'EUR', "
                    "'active', true)"
                ),
                {"id": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:id, :owner, 'Shelf', 'existing-reviewer', true, 'private')"
                ),
                {"id": collection_id, "owner": user_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260930_0037")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT is_catalogue_reviewer, is_community_moderator FROM users "
                        "WHERE id=:id"
                    ),
                    {"id": user_id},
                )
            ).one()
            assert row == (True, False)
            await connection.execute(
                text("UPDATE users SET is_community_moderator=true WHERE id=:id"),
                {"id": user_id},
            )
            assert (
                await connection.scalar(
                    text("SELECT is_community_moderator FROM users WHERE id=:id"),
                    {"id": user_id},
                )
                is True
            )
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": user_id})
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM users WHERE id=:id"), {"id": user_id}
                )
                == 0
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260929_0036")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name='users' AND column_name='is_community_moderator'"
                    )
                )
                == 0
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
