"""Migration coverage for P6.9 restrictions and durable rate accounting."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_abuse_controls_migration_is_additive_constrained_and_lifecycle_safe() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261001_0038")).returncode == 0
        database = Database(database_url)
        owner_id, author_id, reporter_id, moderator_id = (uuid4() for _ in range(4))
        collection_ids = [uuid4() for _ in range(4)]
        owner_profile, author_profile = uuid4(), uuid4()
        item_id, comment_id, report_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email, moderator in (
                (owner_id, collection_ids[0], "p69-owner@example.test", False),
                (author_id, collection_ids[1], "p69-author@example.test", False),
                (reporter_id, collection_ids[2], "p69-reporter@example.test", False),
                (moderator_id, collection_ids[3], "p69-moderator@example.test", True),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO users (id, default_collection_id, email, password_hash, "
                        "preferred_locale, preferred_currency, status, is_community_moderator) "
                        "VALUES (:id, :collection, :email, 'hash', 'en', 'EUR', 'active', :moderator)"
                    ),
                    {
                        "id": user_id,
                        "collection": collection_id,
                        "email": email,
                        "moderator": moderator,
                    },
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
                (owner_profile, owner_id, "p69-owner"),
                (author_profile, author_id, "p69-author"),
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
                {"id": item_id, "collection": collection_ids[0], "owner": owner_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_item_comments "
                    "(id, collection_item_id, author_public_profile_id, body) "
                    "VALUES (:id, :item, :author, 'Reported evidence')"
                ),
                {"id": comment_id, "item": item_id, "author": author_profile},
            )
            await connection.execute(
                text(
                    "INSERT INTO discussion_reports "
                    "(id, reporter_user_id, reported_comment_id, reported_author_public_profile_id, "
                    "collection_item_id, reason, reported_body_snapshot) VALUES "
                    "(:id, :reporter, :comment, :author, :item, 'spam', 'Reported evidence')"
                ),
                {
                    "id": report_id,
                    "reporter": reporter_id,
                    "comment": comment_id,
                    "author": author_profile,
                    "item": item_id,
                },
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261002_0039")).returncode == 0
        database = Database(database_url)
        restriction_id, event_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM community_posting_restrictions"))
                == 0
            )
            assert await connection.scalar(text("SELECT count(*) FROM community_abuse_events")) == 0
            await connection.execute(
                text(
                    "INSERT INTO community_posting_restrictions "
                    "(id, user_id, imposed_by_user_id, source_discussion_report_id, reason, "
                    "starts_at, expires_at) VALUES "
                    "(:id, :user, :moderator, :report, 'Private reason', CURRENT_TIMESTAMP, "
                    "CURRENT_TIMESTAMP + interval '24 hours')"
                ),
                {
                    "id": restriction_id,
                    "user": author_id,
                    "moderator": moderator_id,
                    "report": report_id,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO community_abuse_events (id, user_id, event_type) "
                    "VALUES (:id, :user, 'discussion_post_created')"
                ),
                {"id": event_id, "user": author_id},
            )
        for statement, params in (
            (
                "INSERT INTO community_abuse_events (id, user_id, event_type) "
                "VALUES (:id, :user, 'automatic_sanction')",
                {"id": uuid4(), "user": author_id},
            ),
            (
                "INSERT INTO community_posting_restrictions "
                "(id, user_id, reason, starts_at, expires_at) VALUES "
                "(:id, :user, '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + interval '1 hour')",
                {"id": uuid4(), "user": author_id},
            ),
        ):
            with pytest.raises(IntegrityError):
                async with database.engine.begin() as connection:
                    await connection.execute(text(statement), params)
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM discussion_reports WHERE id=:id"), {"id": report_id}
            )
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": moderator_id})
            row = (
                await connection.execute(
                    text(
                        "SELECT imposed_by_user_id, source_discussion_report_id "
                        "FROM community_posting_restrictions WHERE id=:id"
                    ),
                    {"id": restriction_id},
                )
            ).one()
            assert row == (None, None)
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": author_id})
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM community_posting_restrictions WHERE id=:id"),
                    {"id": restriction_id},
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM community_abuse_events WHERE id=:id"),
                    {"id": event_id},
                )
                == 0
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261001_0038")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.community_posting_restrictions')")
                )
                is None
            )
            assert (
                await connection.scalar(text("SELECT to_regclass('public.community_abuse_events')"))
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
