"""Migration coverage for P6.5 durable discussion mentions."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_mentions_migration_preserves_history_and_enforces_lifecycle() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260927_0034")).returncode == 0
        database = Database(database_url)
        owner_user, actor_user, mentioned_user = uuid4(), uuid4(), uuid4()
        owner_collection, actor_collection, mentioned_collection = uuid4(), uuid4(), uuid4()
        owner_profile, actor_profile, mentioned_profile = uuid4(), uuid4(), uuid4()
        item_id, comment_id, old_notification_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email in (
                (owner_user, owner_collection, "mention-owner@example.test"),
                (actor_user, actor_collection, "mention-actor@example.test"),
                (mentioned_user, mentioned_collection, "mention-recipient@example.test"),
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
                text(
                    "INSERT INTO collection_items "
                    "(id, collection_id, owner_user_id, name, lifecycle_status, "
                    "holding_role, visibility) VALUES "
                    "(:id, :collection, :owner, 'Public model', 'owned', 'collection', 'public')"
                ),
                {"id": item_id, "collection": owner_collection, "owner": owner_user},
            )
            for profile_id, user_id, handle in (
                (owner_profile, owner_user, "mention-owner"),
                (actor_profile, actor_user, "mention-actor"),
                (mentioned_profile, mentioned_user, "mention-recipient"),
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
                    "VALUES (:id, :item, :actor, '@mention-recipient')"
                ),
                {"id": comment_id, "item": item_id, "actor": actor_profile},
            )
            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                    "collection_item_id, source_comment_id, idempotency_key) VALUES "
                    "(:id, :recipient, 'item_comment_created', :actor, :item, :comment, :key)"
                ),
                {
                    "id": old_notification_id,
                    "recipient": owner_user,
                    "actor": actor_profile,
                    "item": item_id,
                    "comment": comment_id,
                    "key": "existing-notification",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO notification_preferences "
                    "(id, user_id, notification_type, enabled) "
                    "VALUES (:id, :user, 'comment_reply_created', false)"
                ),
                {"id": uuid4(), "user": mentioned_user},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260928_0035")).returncode == 0
        database = Database(database_url)
        mention_id = uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM comment_mentions")) == 0
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 1
            assert (
                await connection.scalar(text("SELECT count(*) FROM notification_preferences")) == 1
            )
            await connection.execute(
                text(
                    "INSERT INTO comment_mentions "
                    "(id, comment_id, mentioned_public_profile_id) "
                    "VALUES (:id, :comment, :profile)"
                ),
                {"id": mention_id, "comment": comment_id, "profile": mentioned_profile},
            )
            await connection.execute(
                text(
                    "INSERT INTO notifications "
                    "(id, recipient_user_id, notification_type, actor_public_profile_id, "
                    "collection_item_id, source_comment_id, comment_mention_id, idempotency_key) "
                    "VALUES (:id, :recipient, 'mention_created', :actor, :item, :comment, "
                    ":mention, :key)"
                ),
                {
                    "id": uuid4(),
                    "recipient": mentioned_user,
                    "actor": actor_profile,
                    "item": item_id,
                    "comment": comment_id,
                    "mention": mention_id,
                    "key": "mention-notification",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO notification_preferences "
                    "(id, user_id, notification_type, enabled) "
                    "VALUES (:id, :user, 'mention_created', false)"
                ),
                {"id": uuid4(), "user": mentioned_user},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO comment_mentions "
                        "(id, comment_id, mentioned_public_profile_id) "
                        "VALUES (:id, :comment, :profile)"
                    ),
                    {"id": uuid4(), "comment": comment_id, "profile": mentioned_profile},
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM public_profiles WHERE id=:id"), {"id": mentioned_profile}
            )
            assert (
                await connection.scalar(
                    text("SELECT mentioned_public_profile_id FROM comment_mentions WHERE id=:id"),
                    {"id": mention_id},
                )
                is None
            )
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:id"), {"id": item_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM comment_mentions")) == 0
            assert await connection.scalar(text("SELECT count(*) FROM notifications")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260927_0034")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.comment_mentions')"))
                is None
            )
            assert "comment_mention_id" not in {
                row[0]
                for row in (
                    await connection.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_name='notifications'"
                        )
                    )
                ).all()
            }
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
