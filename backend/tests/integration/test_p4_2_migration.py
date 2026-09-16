"""Additive migration coverage for P4.2 privacy-first visibility."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_privacy_migration_backfills_private_constrains_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260917_0024")).returncode == 0
        user_id, collection_id, item_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'privacy-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :user, 'Migration', 'migration', true)"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role) "
                    "VALUES (:item, :user, :collection, 'Existing item', 'owned', 'collection')"
                ),
                {"item": item_id, "user": user_id, "collection": collection_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260918_0025")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT wishlist_visibility FROM users WHERE id = :id"), {"id": user_id}
                )
                == "private"
            )
            assert (
                await connection.scalar(
                    text("SELECT visibility FROM collections WHERE id = :id"),
                    {"id": collection_id},
                )
                == "private"
            )
            assert (
                await connection.scalar(
                    text("SELECT visibility FROM collection_items WHERE id = :id"),
                    {"id": item_id},
                )
                == "private"
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE collections SET visibility = 'followers' WHERE id = :id"),
                    {"id": collection_id},
                )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260917_0024")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            columns = set(
                (
                    await connection.execute(
                        text(
                            "SELECT table_name || '.' || column_name FROM information_schema.columns "
                            "WHERE (table_name, column_name) IN "
                            "(('users', 'wishlist_visibility'), ('collections', 'visibility'), "
                            "('collection_items', 'visibility'))"
                        )
                    )
                ).scalars()
            )
            assert columns == set()
            assert await connection.scalar(text("SELECT count(*) FROM collection_items")) == 1
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
