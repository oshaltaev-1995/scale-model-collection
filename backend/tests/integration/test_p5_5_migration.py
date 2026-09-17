"""Additive migration coverage for P5.5 private Saved content."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_saved_content_migration_is_empty_constrained_cascading_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260922_0029")).returncode == 0
        database = Database(database_url)
        owner_id, viewer_id = uuid4(), uuid4()
        owner_collection, viewer_collection = uuid4(), uuid4()
        item_id = uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :owner_collection, 'saved-owner@example.test', 'hash', "
                    "'en', 'EUR', 'active'), "
                    "(:viewer, :viewer_collection, 'saved-viewer@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {
                    "owner": owner_id,
                    "owner_collection": owner_collection,
                    "viewer": viewer_id,
                    "viewer_collection": viewer_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:owner_collection, :owner, 'Owner shelf', 'owner-shelf', true, 'public'), "
                    "(:viewer_collection, :viewer, 'Viewer shelf', 'viewer-shelf', true, 'private')"
                ),
                {
                    "owner": owner_id,
                    "owner_collection": owner_collection,
                    "viewer": viewer_id,
                    "viewer_collection": viewer_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, "
                    "holding_role, visibility) VALUES "
                    "(:item, :collection, :owner, 'Public model', 'owned', "
                    "'collection', 'public')"
                ),
                {"item": item_id, "collection": owner_collection, "owner": owner_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260923_0030")).returncode == 0
        database = Database(database_url)
        collection_saved_id, item_saved_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM saved_public_content")) == 0
            await connection.execute(
                text(
                    "INSERT INTO saved_public_content "
                    "(id, user_id, collection_id) VALUES (:id, :viewer, :collection)"
                ),
                {
                    "id": collection_saved_id,
                    "viewer": viewer_id,
                    "collection": owner_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO saved_public_content "
                    "(id, user_id, collection_item_id) VALUES (:id, :viewer, :item)"
                ),
                {"id": item_saved_id, "viewer": viewer_id, "item": item_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO saved_public_content "
                        "(id, user_id, collection_id) VALUES (:id, :viewer, :collection)"
                    ),
                    {"id": uuid4(), "viewer": viewer_id, "collection": owner_collection},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO saved_public_content "
                        "(id, user_id, collection_id, collection_item_id) "
                        "VALUES (:id, :viewer, :collection, :item)"
                    ),
                    {
                        "id": uuid4(),
                        "viewer": viewer_id,
                        "collection": owner_collection,
                        "item": item_id,
                    },
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM collection_items WHERE id = :item"), {"item": item_id}
            )
            assert (await connection.scalar(text("SELECT count(*) FROM saved_public_content"))) == 1
            await connection.execute(
                text("DELETE FROM users WHERE id = :viewer"), {"viewer": viewer_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM saved_public_content")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260922_0029")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.saved_public_content')"))
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
