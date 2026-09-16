"""Additive migration coverage for P4.4 bearer share links."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_share_link_migration_constrains_targets_tokens_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260918_0025")).returncode == 0
        user_id, collection_id, item_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'share-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) "
                    "VALUES (:collection, :user, 'Migration', 'migration', true, 'private')"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role, "
                    "visibility) VALUES "
                    "(:item, :user, :collection, 'Item', 'owned', 'collection', 'private')"
                ),
                {"item": item_id, "user": user_id, "collection": collection_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260919_0026")).returncode == 0
        database = Database(database_url)
        first_id, second_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO share_links "
                    "(id, owner_user_id, collection_id, token_hash, token_hint) VALUES "
                    "(:id, :owner, :collection, :hash, 'abcdefgh')"
                ),
                {
                    "id": first_id,
                    "owner": user_id,
                    "collection": collection_id,
                    "hash": b"a" * 32,
                },
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO share_links "
                        "(id, owner_user_id, collection_id, token_hash, token_hint) VALUES "
                        "(:id, :owner, :collection, :hash, 'ijklmnop')"
                    ),
                    {
                        "id": second_id,
                        "owner": user_id,
                        "collection": collection_id,
                        "hash": b"b" * 32,
                    },
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO share_links "
                        "(id, owner_user_id, collection_id, collection_item_id, token_hash, "
                        "token_hint) VALUES "
                        "(:id, :owner, :collection, :item, :hash, 'qrstuvwx')"
                    ),
                    {
                        "id": uuid4(),
                        "owner": user_id,
                        "collection": collection_id,
                        "item": item_id,
                        "hash": b"c" * 32,
                    },
                )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260918_0025")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'share_links'"
                    )
                )
                == 0
            )
            assert await connection.scalar(text("SELECT count(*) FROM collection_items")) == 1
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
