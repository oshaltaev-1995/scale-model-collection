"""Isolated additive migration coverage for P3.4 Catalogue contributions."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_contribution_migration_is_additive_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260902_0017")).returncode == 0
        owner_id, collection_id = uuid4(), uuid4()
        manufacturer_id, catalogue_item_id = uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :collection, 'p3-4-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :owner, 'Migration', 'migration', true)"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id, name, normalized_name) "
                    "VALUES (:id, 'Maker', 'maker')"
                ),
                {"id": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items (id, manufacturer_id, name, normalized_name) "
                    "VALUES (:id, :manufacturer, 'Preserved model', 'preserved model')"
                ),
                {"id": catalogue_item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260903_0018")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        contribution_id = uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text("SELECT is_catalogue_reviewer FROM users WHERE id = :id"), {"id": owner_id}
                )
                is False
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_contributions "
                    "(id, contributor_user_id, contribution_type, proposed_payload_json, "
                    "explanation, status) VALUES "
                    "(:id, :owner, 'missing_item', CAST(:payload AS jsonb), 'Evidence', 'pending')"
                ),
                {"id": contribution_id, "owner": owner_id, "payload": '{"name": "New"}'},
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id = :id"),
                    {"id": catalogue_item_id},
                )
                == 1
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE catalogue_contributions SET status = 'approved' WHERE id = :id"),
                    {"id": contribution_id},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260902_0017")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_contributions'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id = :id"),
                    {"id": catalogue_item_id},
                )
                == 1
            )
        await database.dispose()
        reupgraded = await _alembic(database_url, "upgrade", "20260903_0018")
        assert reupgraded.returncode == 0, reupgraded.stderr


@pytest.mark.integration
async def test_fresh_base_upgrades_to_single_p3_4_head() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert EXPECTED_ALEMBIC_HEAD_OUTPUT in heads.stdout
