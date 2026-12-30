"""Migration coverage for the additive Closed Alpha role foundation."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_closed_alpha_migration_defaults_existing_accounts_to_no_access() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261010_0051")).returncode == 0
        database = Database(database_url)
        user_id, collection_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status, is_catalogue_reviewer, "
                    "is_community_moderator) VALUES (:id, :collection, "
                    "'existing-alpha@example.test', 'hash', 'en', 'EUR', 'active', true, true)"
                ),
                {"id": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default, visibility) VALUES "
                    "(:id, :owner, 'Shelf', 'existing-alpha', true, 'private')"
                ),
                {"id": collection_id, "owner": user_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT is_catalogue_reviewer, is_site_admin, "
                        "is_owner_admin, closed_alpha_participant, is_community_moderator "
                        "FROM users WHERE id=:id"
                    ),
                    {"id": user_id},
                )
            ).one()
            # A former standalone moderator must never inherit admin privileges.
            assert row == (True, False, False, False, False)
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name='closed_alpha_invitations'"
                    )
                )
                == 1
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261226_0094")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT is_community_moderator FROM users WHERE id=:id"), {"id": user_id}
                )
                is False
            )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261010_0051")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns WHERE table_name='users' "
                        "AND column_name IN ('is_owner_admin', 'closed_alpha_participant')"
                    )
                )
                == 0
            )
        await database.dispose()
