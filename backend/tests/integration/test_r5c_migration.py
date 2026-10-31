"""R5C additive opt-in Collector Directory migration coverage."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_directory_preference_defaults_private_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261030_0069")).returncode == 0
        user_id, collection_id, profile_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'r5c-migration@example.test', 'hash', "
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
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name, "
                    "interests_json, links_json, status) VALUES "
                    "(:id, :owner, 'r5c-migration', 'r5c-migration', 'R5C Migration', "
                    "'[]'::jsonb, '[]'::jsonb, 'active')"
                ),
                {"id": profile_id, "owner": user_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20261031_0070")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT directory_discoverable FROM public_profiles WHERE id = :id"),
                    {"id": profile_id},
                )
                is False
            )
            default_value = await connection.scalar(
                text(
                    "SELECT column_default FROM information_schema.columns "
                    "WHERE table_name = 'public_profiles' "
                    "AND column_name = 'directory_discoverable'"
                )
            )
            assert default_value == "false"
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20261030_0069")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'public_profiles' "
                        "AND column_name = 'directory_discoverable'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM public_profiles WHERE id = :id"),
                    {"id": profile_id},
                )
                == 1
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
