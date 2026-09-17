"""Migration coverage for P6.2 shallow discussion structure."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_discussion_structure_migration_preserves_roots_and_foreign_replies() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260924_0031")).returncode == 0
        database = Database(database_url)
        target_user, root_user, reply_user = uuid4(), uuid4(), uuid4()
        collection_id, root_collection_id, reply_collection_id = uuid4(), uuid4(), uuid4()
        item_id, other_item_id = uuid4(), uuid4()
        target_profile, root_profile, reply_profile = uuid4(), uuid4(), uuid4()
        root_id, reply_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, email, default_collection in (
                (target_user, "target@example.test", collection_id),
                (root_user, "root@example.test", root_collection_id),
                (reply_user, "reply@example.test", reply_collection_id),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO users (id, default_collection_id, email, password_hash, "
                        "preferred_locale, preferred_currency, status) VALUES "
                        "(:id, :default_collection, :email, 'hash', 'en', 'EUR', 'active')"
                    ),
                    {"id": user_id, "default_collection": default_collection, "email": email},
                )
            for current_collection, owner_id, slug in (
                (collection_id, target_user, "shelf"),
                (root_collection_id, root_user, "root-shelf"),
                (reply_collection_id, reply_user, "reply-shelf"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO collections "
                        "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                        "(:id, :owner, 'Shelf', :slug, true, 'public')"
                    ),
                    {"id": current_collection, "owner": owner_id, "slug": slug},
                )
            for current_item, name in ((item_id, "Item"), (other_item_id, "Other")):
                await connection.execute(
                    text(
                        "INSERT INTO collection_items "
                        "(id, collection_id, owner_user_id, name, lifecycle_status, "
                        "holding_role, visibility) VALUES "
                        "(:id, :collection, :owner, :name, 'owned', 'collection', 'public')"
                    ),
                    {
                        "id": current_item,
                        "collection": collection_id,
                        "owner": target_user,
                        "name": name,
                    },
                )
            for profile_id, owner_id, handle in (
                (target_profile, target_user, "target"),
                (root_profile, root_user, "root"),
                (reply_profile, reply_user, "reply"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO public_profiles "
                        "(id, owner_user_id, handle, normalized_handle, display_name, status, "
                        "interests_json, links_json) VALUES "
                        "(:id, :owner, :handle, :handle, :handle, 'active', '[]'::jsonb, '[]'::jsonb)"
                    ),
                    {"id": profile_id, "owner": owner_id, "handle": handle},
                )
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :author, 'Existing root')"
                ),
                {"id": root_id, "item": item_id, "author": root_profile},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260925_0032")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            existing = (
                await connection.execute(
                    text(
                        "SELECT parent_comment_id, edited_at FROM public_item_comments WHERE id=:id"
                    ),
                    {"id": root_id},
                )
            ).one()
            assert existing == (None, None)
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, parent_comment_id, body) "
                    "VALUES (:id, :item, :author, :parent, 'Foreign reply')"
                ),
                {
                    "id": reply_id,
                    "item": item_id,
                    "author": reply_profile,
                    "parent": root_id,
                },
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO public_item_comments "
                        "(id, collection_item_id, author_public_profile_id, parent_comment_id, body) "
                        "VALUES (:id, :item, :author, :parent, 'Wrong target')"
                    ),
                    {
                        "id": uuid4(),
                        "item": other_item_id,
                        "author": reply_profile,
                        "parent": root_id,
                    },
                )
        async with database.engine.begin() as connection:
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": root_user})
            rows = (
                await connection.execute(
                    text(
                        "SELECT id, author_public_profile_id, parent_comment_id "
                        "FROM public_item_comments ORDER BY parent_comment_id NULLS FIRST"
                    )
                )
            ).all()
            assert rows == [(root_id, None, None), (reply_id, reply_profile, root_id)]
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:id"), {"id": item_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM public_item_comments")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260924_0031")).returncode == 0
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
