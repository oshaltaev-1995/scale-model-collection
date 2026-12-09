"""Isolated additive migration coverage for P3.3 match dismissals."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_match_dismissal_migration_is_additive_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260901_0016")).returncode == 0
        owner_id, collection_id, item_id = uuid4(), uuid4(), uuid4()
        manufacturer_id, catalogue_item_id = uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :collection, 'p3-3-migration@example.test', 'hash', "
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
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role) "
                    "VALUES (:item, :owner, :collection, 'Preserved personal item', "
                    "'owned', 'collection')"
                ),
                {"item": item_id, "owner": owner_id, "collection": collection_id},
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
                    "VALUES (:id, :manufacturer, 'Known model', 'known model')"
                ),
                {"id": catalogue_item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260902_0017")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        dismissal_id = uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_match_dismissals "
                    "(id, owner_user_id, collection_item_id, catalogue_item_id, candidate_sha256) "
                    "VALUES (:id, :owner, :item, :catalogue, :digest)"
                ),
                {
                    "id": dismissal_id,
                    "owner": owner_id,
                    "item": item_id,
                    "catalogue": catalogue_item_id,
                    "digest": b"x" * 32,
                },
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM collection_items WHERE id = :id"), {"id": item_id}
                )
                == 1
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "UPDATE catalogue_match_dismissals SET candidate_sha256 = :digest "
                        "WHERE collection_item_id = :item"
                    ),
                    {"item": item_id, "digest": b"short"},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260901_0016")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_match_dismissals'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM collection_items WHERE id = :id"), {"id": item_id}
                )
                == 1
            )
        await database.dispose()
        reupgraded = await _alembic(database_url, "upgrade", "20260902_0017")
        assert reupgraded.returncode == 0, reupgraded.stderr


@pytest.mark.integration
async def test_fresh_base_upgrades_to_single_p3_3_head() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert EXPECTED_ALEMBIC_HEAD_OUTPUT in heads.stdout
