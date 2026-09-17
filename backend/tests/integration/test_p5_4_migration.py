"""Additive migration coverage for P5.4 Activity Likes."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_like_migration_is_empty_unique_cascading_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260921_0028")).returncode == 0
        database = Database(database_url)
        owner_id, viewer_id = uuid4(), uuid4()
        owner_collection, viewer_collection = uuid4(), uuid4()
        profile_id, activity_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :owner_collection, 'like-owner@example.test', 'hash', "
                    "'en', 'EUR', 'active'), "
                    "(:viewer, :viewer_collection, 'like-viewer@example.test', 'hash', "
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
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name) VALUES "
                    "(:profile, :owner, 'like-owner', 'like-owner', 'Like owner')"
                ),
                {"profile": profile_id, "owner": owner_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO social_activities "
                    "(id, actor_public_profile_id, activity_type, collection_id, "
                    "subject_title, idempotency_key) VALUES "
                    "(:activity, :profile, 'collection_published', :collection, "
                    "'Owner shelf', 'like-migration-activity')"
                ),
                {
                    "activity": activity_id,
                    "profile": profile_id,
                    "collection": owner_collection,
                },
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260922_0029")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM social_activity_likes")) == 0
            await connection.execute(
                text(
                    "INSERT INTO social_activity_likes (id, user_id, social_activity_id) "
                    "VALUES (:id, :viewer, :activity)"
                ),
                {"id": uuid4(), "viewer": viewer_id, "activity": activity_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO social_activity_likes (id, user_id, social_activity_id) "
                        "VALUES (:id, :viewer, :activity)"
                    ),
                    {"id": uuid4(), "viewer": viewer_id, "activity": activity_id},
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM social_activities WHERE id = :activity"),
                {"activity": activity_id},
            )
            assert await connection.scalar(text("SELECT count(*) FROM social_activity_likes")) == 0
            second_activity_id = uuid4()
            await connection.execute(
                text(
                    "INSERT INTO social_activities "
                    "(id, actor_public_profile_id, activity_type, collection_id, "
                    "subject_title, idempotency_key) VALUES "
                    "(:activity, :profile, 'collection_published', :collection, "
                    "'Owner shelf', 'like-migration-user-cascade')"
                ),
                {
                    "activity": second_activity_id,
                    "profile": profile_id,
                    "collection": owner_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO social_activity_likes (id, user_id, social_activity_id) "
                    "VALUES (:id, :viewer, :activity)"
                ),
                {"id": uuid4(), "viewer": viewer_id, "activity": second_activity_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id = :viewer"), {"viewer": viewer_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM social_activity_likes")) == 0
            await connection.execute(
                text("DELETE FROM social_activities WHERE id = :activity"),
                {"activity": second_activity_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260921_0028")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.social_activity_likes')"))
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM social_activities")) == 0
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
