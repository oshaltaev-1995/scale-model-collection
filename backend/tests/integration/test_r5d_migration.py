"""R5D additive incoming-message policy migration coverage."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_incoming_message_policy_defaults_conservatively_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261031_0070")).returncode == 0
        user_id, collection_id, profile_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'r5d-migration@example.test', 'hash', "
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
                    "interests_json, links_json, directory_discoverable, status) VALUES "
                    "(:id, :owner, 'r5d-migration', 'r5d-migration', 'R5D Migration', "
                    "'[]'::jsonb, '[]'::jsonb, false, 'active')"
                ),
                {"id": profile_id, "owner": user_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20261031_0071")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT incoming_message_policy FROM public_profiles WHERE id = :id"),
                    {"id": profile_id},
                )
                == "people_i_follow"
            )
            with pytest.raises(IntegrityError):
                async with connection.begin_nested():
                    await connection.execute(
                        text(
                            "UPDATE public_profiles SET incoming_message_policy = 'unsupported' "
                            "WHERE id = :id"
                        ),
                        {"id": profile_id},
                    )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20261031_0070")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'public_profiles' "
                        "AND column_name = 'incoming_message_policy'"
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
