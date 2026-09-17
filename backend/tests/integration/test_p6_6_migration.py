"""Migration coverage for P6.6 private durable discussion reports."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_reporting_migration_preserves_evidence_and_anonymizes_references() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260928_0035")).returncode == 0
        assert (await _alembic(database_url, "upgrade", "20260929_0036")).returncode == 0
        database = Database(database_url)
        owner_user, author_user, reporter_user = uuid4(), uuid4(), uuid4()
        owner_collection, author_collection, reporter_collection = uuid4(), uuid4(), uuid4()
        owner_profile, author_profile = uuid4(), uuid4()
        item_id, comment_id, report_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM discussion_reports")) == 0
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            for user_id, collection_id, email in (
                (owner_user, owner_collection, "report-owner@example.test"),
                (author_user, author_collection, "report-author@example.test"),
                (reporter_user, reporter_collection, "reporter@example.test"),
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
            for profile_id, user_id, handle in (
                (owner_profile, owner_user, "report-owner"),
                (author_profile, author_user, "report-author"),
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
                    "(id, collection_id, owner_user_id, name, lifecycle_status, holding_role, "
                    "visibility) VALUES "
                    "(:id, :collection, :owner, 'Public model', 'owned', 'collection', 'public')"
                ),
                {"id": item_id, "collection": owner_collection, "owner": owner_user},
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
                    "(id, reporter_user_id, reported_comment_id, "
                    "reported_author_public_profile_id, collection_item_id, reason, details, "
                    "reported_body_snapshot) VALUES "
                    "(:id, :reporter, :comment, :author, :item, 'other', 'Context', 'Evidence')"
                ),
                {
                    "id": report_id,
                    "reporter": reporter_user,
                    "comment": comment_id,
                    "author": author_profile,
                    "item": item_id,
                },
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO discussion_reports "
                        "(id, reporter_user_id, reported_comment_id, reason, "
                        "reported_body_snapshot) VALUES "
                        "(:id, :reporter, :comment, 'spam', 'Evidence')"
                    ),
                    {"id": uuid4(), "reporter": reporter_user, "comment": comment_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO discussion_reports "
                        "(id, reason, reported_body_snapshot) "
                        "VALUES (:id, 'other', 'Evidence')"
                    ),
                    {"id": uuid4()},
                )
        async with database.engine.begin() as connection:
            await connection.execute(text("DELETE FROM users WHERE id=:id"), {"id": reporter_user})
            assert (
                await connection.scalar(
                    text("SELECT reporter_user_id FROM discussion_reports WHERE id=:id"),
                    {"id": report_id},
                )
                is None
            )
            await connection.execute(
                text("DELETE FROM public_profiles WHERE id=:id"), {"id": author_profile}
            )
            await connection.execute(
                text("DELETE FROM collection_items WHERE id=:id"), {"id": item_id}
            )
            row = (
                await connection.execute(
                    text(
                        "SELECT reported_comment_id, reported_author_public_profile_id, "
                        "collection_item_id, reported_body_snapshot FROM discussion_reports "
                        "WHERE id=:id"
                    ),
                    {"id": report_id},
                )
            ).one()
            assert row[:3] == (None, None, None)
            assert row[3] == "Evidence"
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260928_0035")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.discussion_reports')"))
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
