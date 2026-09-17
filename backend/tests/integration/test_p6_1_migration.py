"""Additive migration coverage for P6.1 flat public Item comments."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_public_item_comments_migration_is_empty_constrained_cascading_and_round_trips() -> (
    None
):
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260923_0030")).returncode == 0
        database = Database(database_url)
        owner_id, collection_id, item_id, profile_id = uuid4(), uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :collection, 'comment-owner@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:collection, :owner, 'Shelf', 'shelf', true, 'public')"
                ),
                {"collection": collection_id, "owner": owner_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, "
                    "holding_role, visibility) VALUES "
                    "(:item, :collection, :owner, 'Public model', 'owned', "
                    "'collection', 'public')"
                ),
                {"item": item_id, "collection": collection_id, "owner": owner_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name, status, "
                    "interests_json, links_json) VALUES "
                    "(:profile, :owner, 'comment-owner', 'comment-owner', "
                    "'Comment Owner', 'active', '[]'::jsonb, '[]'::jsonb)"
                ),
                {"profile": profile_id, "owner": owner_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260924_0031")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public_item_comments")) == 0
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :profile, 'A public comment')"
                ),
                {"id": uuid4(), "item": item_id, "profile": profile_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO public_item_comments "
                        "(id, collection_item_id, author_public_profile_id, body) "
                        "VALUES (:id, :item, :profile, '   ')"
                    ),
                    {"id": uuid4(), "item": item_id, "profile": profile_id},
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM collection_items WHERE id = :item"), {"item": item_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM public_item_comments")) == 0
            replacement_item_id = uuid4()
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, "
                    "holding_role, visibility) VALUES "
                    "(:item, :collection, :owner, 'Second public model', 'owned', "
                    "'collection', 'public')"
                ),
                {
                    "item": replacement_item_id,
                    "collection": collection_id,
                    "owner": owner_id,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :profile, 'Author cascade comment')"
                ),
                {"id": uuid4(), "item": replacement_item_id, "profile": profile_id},
            )
            await connection.execute(
                text("DELETE FROM public_profiles WHERE id = :profile"),
                {"profile": profile_id},
            )
            assert await connection.scalar(text("SELECT count(*) FROM public_item_comments")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260923_0030")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.public_item_comments')"))
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
