"""Migration coverage for the P6.8 moderation queue workflow."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_moderation_queue_migration_preserves_reports_and_audit_history() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260930_0037")).returncode == 0
        database = Database(database_url)
        owner_user, author_user, reporter_user, moderator_user = (uuid4() for _ in range(4))
        collections = [uuid4() for _ in range(4)]
        owner_profile, author_profile = uuid4(), uuid4()
        item_id, comment_id, report_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email, moderator in (
                (owner_user, collections[0], "mod-owner@example.test", False),
                (author_user, collections[1], "mod-author@example.test", False),
                (reporter_user, collections[2], "mod-reporter@example.test", False),
                (moderator_user, collections[3], "moderator@example.test", True),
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
                (owner_profile, owner_user, "mod-owner"),
                (author_profile, author_user, "mod-author"),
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
                {"id": item_id, "collection": collections[0], "owner": owner_user},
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
                    "reporter": reporter_user,
                    "comment": comment_id,
                    "author": author_profile,
                    "item": item_id,
                },
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261001_0038")).returncode == 0
        database = Database(database_url)
        resolution_id = uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT count(*) FROM discussion_report_resolutions"))
                == 0
            )
            row = (
                await connection.execute(
                    text(
                        "SELECT moderation_removed_at, moderation_resolution_id "
                        "FROM public_item_comments WHERE id=:id"
                    ),
                    {"id": comment_id},
                )
            ).one()
            assert row == (None, None)
            await connection.execute(
                text(
                    "INSERT INTO discussion_report_resolutions "
                    "(id, discussion_report_id, moderator_user_id, outcome, note) "
                    "VALUES (:id, :report, :moderator, 'content_removed', 'Plain audit note')"
                ),
                {"id": resolution_id, "report": report_id, "moderator": moderator_user},
            )
            await connection.execute(
                text(
                    "UPDATE public_item_comments SET moderation_removed_at=CURRENT_TIMESTAMP, "
                    "moderation_resolution_id=:resolution WHERE id=:id"
                ),
                {"resolution": resolution_id, "id": comment_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO discussion_report_resolutions "
                        "(id, discussion_report_id, outcome) VALUES (:id, :report, 'no_action')"
                    ),
                    {"id": uuid4(), "report": report_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO discussion_report_resolutions "
                        "(id, discussion_report_id, outcome) VALUES (:id, :report, 'suspend')"
                    ),
                    {"id": uuid4(), "report": uuid4()},
                )
        async with database.engine.begin() as connection:
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": moderator_user})
            assert (
                await connection.scalar(
                    text(
                        "SELECT moderator_user_id FROM discussion_report_resolutions WHERE id=:id"
                    ),
                    {"id": resolution_id},
                )
                is None
            )
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:id"), {"id": item_id}
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM discussion_reports WHERE id=:id"), {"id": report_id}
                )
                == 1
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM discussion_report_resolutions WHERE id=:id"),
                    {"id": resolution_id},
                )
                == 1
            )
            assert (
                await connection.scalar(
                    text("SELECT reported_body_snapshot FROM discussion_reports WHERE id=:id"),
                    {"id": report_id},
                )
                == "Reported evidence"
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260930_0037")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.discussion_report_resolutions')")
                )
                is None
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM discussion_reports WHERE id=:id"), {"id": report_id}
                )
                == 1
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
