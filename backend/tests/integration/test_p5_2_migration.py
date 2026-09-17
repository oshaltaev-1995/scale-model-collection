"""Additive migration coverage for P5.2 social Activities."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_activity_migration_is_empty_constrained_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260920_0027")).returncode == 0
        database = Database(database_url)
        owner_id, collection_id, profile_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :collection, 'activity-migration@example.test', "
                    "'hash', 'en', 'EUR', 'active')"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:collection, :owner, 'Published shelf', 'published-shelf', true, 'public')"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name) VALUES "
                    "(:profile, :owner, 'activity-migration', "
                    "'activity-migration', 'Activity migration')"
                ),
                {"profile": profile_id, "owner": owner_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260921_0028")).returncode == 0
        database = Database(database_url)
        activity_id = uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM social_activities")) == 0
            await connection.execute(
                text(
                    "INSERT INTO social_activities "
                    "(id, actor_public_profile_id, activity_type, collection_id, "
                    "subject_title, idempotency_key) VALUES "
                    "(:id, :profile, 'collection_published', :collection, "
                    "'Published shelf', 'migration-publication')"
                ),
                {
                    "id": activity_id,
                    "profile": profile_id,
                    "collection": collection_id,
                },
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO social_activities "
                        "(id, actor_public_profile_id, activity_type, collection_id, "
                        "subject_title, idempotency_key) VALUES "
                        "(:id, :profile, 'collection_published', :collection, "
                        "'Duplicate', 'migration-publication')"
                    ),
                    {
                        "id": uuid4(),
                        "profile": profile_id,
                        "collection": collection_id,
                    },
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO social_activities "
                        "(id, actor_public_profile_id, activity_type, collection_id, "
                        "collection_item_id, subject_title, idempotency_key) VALUES "
                        "(:id, :profile, 'collection_published', :collection, :collection, "
                        "'Invalid subject', 'invalid-shape')"
                    ),
                    {
                        "id": uuid4(),
                        "profile": profile_id,
                        "collection": collection_id,
                    },
                )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260920_0027")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.social_activities')"))
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM public_profiles")) == 1
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
