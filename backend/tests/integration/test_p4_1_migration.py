"""Additive migration coverage for P4.1 public identity."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_public_profile_migration_is_opt_in_constrained_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260916_0023")).returncode == 0
        user_id, collection_id = uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'profile-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :user, 'Migration', 'migration', true)"
                ),
                {"user": user_id, "collection": collection_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20260917_0024")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public_profiles")) == 0
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name) VALUES "
                    "(:id, :owner, 'collector-43', 'collector-43', 'Коллекционер')"
                ),
                {"id": uuid4(), "owner": user_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO public_profiles "
                        "(id, owner_user_id, handle, normalized_handle, display_name) VALUES "
                        "(:id, :owner, 'second-handle', 'second-handle', 'Second')"
                    ),
                    {"id": uuid4(), "owner": user_id},
                )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20260916_0023")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT to_regclass('public.public_profiles')"))
                is None
            )
            assert await connection.scalar(text("SELECT count(*) FROM users")) == 1
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
