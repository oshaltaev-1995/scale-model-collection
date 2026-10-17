"""Additive migration coverage for legal acceptance and publication consent."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_legal_acceptance_migration_is_additive_constrained_and_reversible() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261016_0052")).returncode == 0
        database = Database(database_url)
        user_id, collection_id, profile_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user_id, :collection_id, 'legal-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"user_id": user_id, "collection_id": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections "
                    "(id, owner_user_id, name, slug, is_default) VALUES "
                    "(:collection_id, :user_id, 'Legal migration', 'legal-migration', true)"
                ),
                {"user_id": user_id, "collection_id": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_profiles "
                    "(id, owner_user_id, handle, normalized_handle, display_name, "
                    "interests_json, links_json, status) VALUES "
                    "(:profile_id, :user_id, 'legacy-profile', 'legacy-profile', "
                    "'Legacy profile', '[]'::jsonb, '[]'::jsonb, 'active')"
                ),
                {"profile_id": profile_id, "user_id": user_id},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261017_0053")).returncode == 0
        database = Database(database_url)
        acceptance_id, grant_id, revoke_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM legal_acceptances")) == 0
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM public_profile_publication_consents")
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT status FROM public_profiles WHERE id = :profile_id"),
                    {"profile_id": profile_id},
                )
                == "inactive"
            )
            await connection.execute(
                text(
                    "INSERT INTO legal_acceptances "
                    "(id, user_id, document_type, document_version) VALUES "
                    "(:id, :user_id, 'terms', '2026-10-17')"
                ),
                {"id": acceptance_id, "user_id": user_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO public_profile_publication_consents "
                    "(id, user_id, document_version, fields_json, action) VALUES "
                    "(:grant_id, :user_id, '2026-10-17', "
                    "'[\"handle\", \"display_name\"]'::jsonb, 'grant'), "
                    "(:revoke_id, :user_id, '2026-10-17', '[]'::jsonb, 'revoke')"
                ),
                {"grant_id": grant_id, "revoke_id": revoke_id, "user_id": user_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO legal_acceptances "
                        "(id, user_id, document_type, document_version) VALUES "
                        "(:id, :user_id, 'terms', '2026-10-17')"
                    ),
                    {"id": uuid4(), "user_id": user_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO public_profile_publication_consents "
                        "(id, user_id, document_version, fields_json, action) VALUES "
                        "(:id, :user_id, '2026-10-17', '[]'::jsonb, 'approve')"
                    ),
                    {"id": uuid4(), "user_id": user_id},
                )
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261016_0052")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM users")) == 1
            assert (
                await connection.scalar(text("SELECT to_regclass('public.legal_acceptances')"))
                is None
            )
            assert (
                await connection.scalar(
                    text("SELECT to_regclass('public.public_profile_publication_consents')")
                )
                is None
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
