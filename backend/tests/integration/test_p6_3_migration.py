"""Migration coverage for P6.3 durable private notifications."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_notifications_migration_is_empty_idempotent_and_lifecycle_safe() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260925_0032")).returncode == 0
        database = Database(database_url)
        owner_user, actor_user, recipient_user = uuid4(), uuid4(), uuid4()
        owner_collection, actor_collection, recipient_collection = uuid4(), uuid4(), uuid4()
        owner_profile, actor_profile = uuid4(), uuid4()
        item_id, comment_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email in (
                (owner_user, owner_collection, "notification-owner@example.test"),
                (actor_user, actor_collection, "notification-actor@example.test"),
                (recipient_user, recipient_collection, "notification-recipient@example.test"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO users (id, default_collection_id, email, password_hash, "
                        "preferred_locale, preferred_currency, status) VALUES "
                        "(:id, :collection, :email, 'hash', 'en', 'EUR', 'active')"
                    ),
                    {"id": user_id, "collection": collection_id, "email": email},
                )
                await connection.execute(
                    text(
                        "INSERT INTO collections "
                        "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                        "(:id, :owner, 'Shelf', :slug, true, 'private')"
                    ),
                    {"id": collection_id, "owner": user_id, "slug": str(collection_id)},
                )
            await connection.execute(
                text("UPDATE collections SET visibility='public' WHERE id=:collection"),
                {"collection": owner_collection},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, "
                    "holding_role, visibility) VALUES "
                    "(:id, :collection, :owner, 'Public model', 'owned', 'collection', 'public')"
                ),
                {"id": item_id, "collection": owner_collection, "owner": owner_user},
            )
            for profile_id, user_id, handle in (
                (owner_profile, owner_user, "notification-owner"),
                (actor_profile, actor_user, "notification-actor"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO public_profiles "
                        "(id, owner_user_id, handle, normalized_handle, display_name, status, "
                        "interests_json, links_json) VALUES "
                        "(:id, :owner, :handle, :handle, :handle, 'active', '[]'::jsonb, '[]'::jsonb)"
                    ),
                    {"id": profile_id, "owner": user_id, "handle": handle},
                )
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :actor, 'A comment')"
                ),
                {"id": comment_id, "item": item_id, "actor": actor_profile},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260926_0033")).returncode == 0
        database = Database(database_url)
        notification_id = uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 0
            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                    "collection_item_id, source_comment_id, idempotency_key) VALUES "
                    "(:id, :recipient, 'item_comment_created', :actor, :item, :comment, :key)"
                ),
                {
                    "id": notification_id,
                    "recipient": recipient_user,
                    "actor": actor_profile,
                    "item": item_id,
                    "comment": comment_id,
                    "key": f"item_comment_created:{comment_id}:{recipient_user}",
                },
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO notifications "
                        "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                        "collection_item_id, source_comment_id, idempotency_key) VALUES "
                        "(:id, :recipient, 'item_comment_created', :actor, :item, :comment, :key)"
                    ),
                    {
                        "id": uuid4(),
                        "recipient": recipient_user,
                        "actor": actor_profile,
                        "item": item_id,
                        "comment": comment_id,
                        "key": f"item_comment_created:{comment_id}:{recipient_user}",
                    },
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO notifications "
                        "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                        "collection_item_id, source_comment_id, idempotency_key) VALUES "
                        "(:id, :recipient, 'mention_created', :actor, :item, :comment, :key)"
                    ),
                    {
                        "id": uuid4(),
                        "recipient": recipient_user,
                        "actor": actor_profile,
                        "item": item_id,
                        "comment": comment_id,
                        "key": "unsupported-type",
                    },
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM public_profiles WHERE id=:actor"), {"actor": actor_profile}
            )
            row = (
                await connection.execute(
                    text(
                        "SELECT actor_public_profile_id, source_comment_id "
                        "FROM notifications WHERE id=:id"
                    ),
                    {"id": notification_id},
                )
            ).one()
            assert row == (None, comment_id)
            await connection.execute(
                text("DELETE FROM users WHERE id=:recipient"), {"recipient": recipient_user}
            )
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 0

            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, recipient_user_id, notification_type, collection_item_id, "
                    "source_comment_id, idempotency_key) VALUES "
                    "(:id, :recipient, 'item_comment_created', :item, :comment, :key)"
                ),
                {
                    "id": uuid4(),
                    "recipient": owner_user,
                    "item": item_id,
                    "comment": comment_id,
                    "key": "item-delete-cascade",
                },
            )
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:item"), {"item": item_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260925_0032")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.notifications')")) is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
