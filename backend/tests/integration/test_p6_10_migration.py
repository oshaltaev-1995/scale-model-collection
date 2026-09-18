"""Migration coverage for P6.10 notification email delivery."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_notification_email_migration_is_empty_unique_and_lifecycle_safe() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261002_0039")).returncode == 0
        database = Database(database_url)
        owner_id, actor_id = uuid4(), uuid4()
        owner_collection, actor_collection = uuid4(), uuid4()
        owner_profile, actor_profile = uuid4(), uuid4()
        item_id, comment_id, notification_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email in (
                (owner_id, owner_collection, "p610-owner@example.test"),
                (actor_id, actor_collection, "p610-actor@example.test"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO users (id, default_collection_id, email, password_hash, "
                        "preferred_locale, preferred_currency, status, email_verified_at) VALUES "
                        "(:id, :collection, :email, 'hash', 'en', 'EUR', 'active', CURRENT_TIMESTAMP)"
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
            for profile_id, user_id, handle in (
                (owner_profile, owner_id, "p610-owner"),
                (actor_profile, actor_id, "p610-actor"),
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
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, holding_role, visibility) "
                    "VALUES (:id, :collection, :owner, 'Public model', 'owned', 'collection', 'public')"
                ),
                {"id": item_id, "collection": owner_collection, "owner": owner_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :author, 'Existing comment')"
                ),
                {"id": comment_id, "item": item_id, "author": actor_profile},
            )
            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                    "collection_item_id, source_comment_id, idempotency_key) VALUES "
                    "(:id, :recipient, 'item_comment_created', :actor, :item, :comment, :key)"
                ),
                {
                    "id": notification_id,
                    "recipient": owner_id,
                    "actor": actor_profile,
                    "item": item_id,
                    "comment": comment_id,
                    "key": "p610-existing-notification",
                },
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261003_0040")).returncode == 0
        database = Database(database_url)
        delivery_id = uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_email_preferences"))
                == 0
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_email_deliveries"))
                == 0
            )
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 1
            await connection.execute(
                text(
                    "INSERT INTO notification_email_preferences (user_id, enabled) "
                    "VALUES (:user, true)"
                ),
                {"user": actor_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO notification_email_deliveries (id, notification_id) "
                    "VALUES (:id, :notification)"
                ),
                {"id": delivery_id, "notification": notification_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO notification_email_deliveries (id, notification_id) "
                        "VALUES (:id, :notification)"
                    ),
                    {"id": uuid4(), "notification": notification_id},
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM notifications WHERE id=:id"), {"id": notification_id}
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_email_deliveries"))
                == 0
            )
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": actor_id})
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_email_preferences"))
                == 0
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261002_0039")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.notification_email_preferences')")
                )
                is None
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.notification_email_deliveries')")
                )
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
