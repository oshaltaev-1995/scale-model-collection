"""Migration coverage for P6.4 private notification preferences."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_notification_preferences_migration_is_empty_constrained_and_cascades() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260926_0033")).returncode == 0
        database = Database(database_url)
        user_id, collection_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:id, :collection, 'preference-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"id": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:id, :owner, 'Shelf', :slug, true, 'private')"
                ),
                {"id": collection_id, "owner": user_id, "slug": str(collection_id)},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260927_0034")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_preferences")) == 0
            )
            await connection.execute(
                text(
                    "INSERT INTO notification_preferences "
                    "(id, user_id, notification_type, enabled) VALUES "
                    "(:id, :user, 'item_comment_created', false)"
                ),
                {"id": uuid4(), "user": user_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO notification_preferences "
                        "(id, user_id, notification_type, enabled) VALUES "
                        "(:id, :user, 'item_comment_created', true)"
                    ),
                    {"id": uuid4(), "user": user_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO notification_preferences "
                        "(id, user_id, notification_type, enabled) VALUES "
                        "(:id, :user, 'mention_created', false)"
                    ),
                    {"id": uuid4(), "user": user_id},
                )
        async with database.engine.begin() as connection:
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": user_id})
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_preferences")) == 0
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260926_0033")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.notification_preferences')")
                )
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
