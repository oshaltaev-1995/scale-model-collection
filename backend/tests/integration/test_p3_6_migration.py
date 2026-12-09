"""Isolated additive migration coverage for P3.6 Catalogue media."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_media_migration_is_additive_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260904_0019")).returncode == 0
        submitter_id, collection_id = uuid4(), uuid4()
        manufacturer_id, item_id = uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'p3-6-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active')"
                ),
                {"user": submitter_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :user, 'Migration', 'migration', true)"
                ),
                {"user": submitter_id, "collection": collection_id},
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
                    "VALUES (:item, :manufacturer, 'Model', 'model')"
                ),
                {"item": item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260905_0020")
        assert upgraded.returncode == 0, upgraded.stderr
        media_id = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_media (id, catalogue_item_id, "
                    "original_target_catalogue_item_id, submitter_user_id, "
                    "quarantine_storage_key, original_filename, declared_media_type, "
                    "processing_status, rights_confirmed, attribution_required, sort_order, "
                    "is_primary, upload_expires_at) VALUES "
                    "(:id, :item, :item, :user, :key, 'photo.jpg', 'image/jpeg', "
                    "'awaiting_upload', false, false, 0, false, CURRENT_TIMESTAMP)"
                ),
                {
                    "id": media_id,
                    "item": item_id,
                    "user": submitter_id,
                    "key": f"catalogue-media/quarantine/{submitter_id}/{media_id}/upload",
                },
            )
            assert await connection.scalar(text("SELECT count(*) FROM catalogue_media")) == 1
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE catalogue_media SET is_primary = true WHERE id = :id"),
                    {"id": media_id},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260904_0019")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_media'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id = :id"),
                    {"id": item_id},
                )
                == 1
            )
        await database.dispose()
        reupgraded = await _alembic(database_url, "upgrade", "20260905_0020")
        assert reupgraded.returncode == 0, reupgraded.stderr


@pytest.mark.integration
async def test_fresh_base_upgrades_to_single_p3_6_head() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert EXPECTED_ALEMBIC_HEAD_OUTPUT in heads.stdout
