"""Additive migration coverage for P5.1 public-profile follows."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_follow_migration_is_empty_constrained_cascading_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260919_0026")).returncode == 0
        database = Database(database_url)
        follower_id, target_owner_id = uuid4(), uuid4()
        follower_collection, target_collection = uuid4(), uuid4()
        profile_id = uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:follower, :follower_collection, 'migration-follower@example.test', "
                    "'hash', 'en', 'EUR', 'active'), "
                    "(:target, :target_collection, 'migration-target@example.test', "
                    "'hash', 'en', 'EUR', 'active')"
                ),
                {
                    "follower": follower_id,
                    "follower_collection": follower_collection,
                    "target": target_owner_id,
                    "target_collection": target_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                    "(:follower_collection, :follower, 'Follower', 'follower', true), "
                    "(:target_collection, :target, 'Target', 'target', true)"
                ),
                {
                    "follower": follower_id,
                    "follower_collection": follower_collection,
                    "target": target_owner_id,
                    "target_collection": target_collection,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name) VALUES "
                    "(:profile, :owner, 'migration-target', 'migration-target', 'Target')"
                ),
                {"profile": profile_id, "owner": target_owner_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260920_0027")).returncode == 0
        database = Database(database_url)
        follow_id = uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public_profile_follows")) == 0
            await connection.execute(
                text(
                    "INSERT INTO public_profile_follows "
                    "(id, follower_user_id, followed_public_profile_id) "
                    "VALUES (:id, :follower, :profile)"
                ),
                {"id": follow_id, "follower": follower_id, "profile": profile_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO public_profile_follows "
                        "(id, follower_user_id, followed_public_profile_id) "
                        "VALUES (:id, :follower, :profile)"
                    ),
                    {"id": uuid4(), "follower": follower_id, "profile": profile_id},
                )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM public_profiles WHERE id = :profile"), {"profile": profile_id}
            )
            assert await connection.scalar(text("SELECT count(*) FROM public_profile_follows")) == 0
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260919_0026")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.public_profile_follows')"))
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM users")) == 2
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
