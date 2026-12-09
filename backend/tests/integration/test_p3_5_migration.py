"""Isolated additive migration coverage for P3.5 Catalogue merges."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_merge_migration_is_additive_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260903_0018")).returncode == 0
        reviewer_id, collection_id = uuid4(), uuid4()
        manufacturer_id, survivor_id, duplicate_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status, is_catalogue_reviewer) VALUES "
                    "(:reviewer, :collection, 'p3-5-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active', true)"
                ),
                {"reviewer": reviewer_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :reviewer, 'Migration', 'migration', true)"
                ),
                {"reviewer": reviewer_id, "collection": collection_id},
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
                    "VALUES (:survivor, :manufacturer, 'Model', 'model'), "
                    "(:duplicate, :manufacturer, 'Model', 'model')"
                ),
                {
                    "survivor": survivor_id,
                    "duplicate": duplicate_id,
                    "manufacturer": manufacturer_id,
                },
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260904_0019")
        assert upgraded.returncode == 0, upgraded.stderr
        merge_id = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE catalogue_items SET merged_into_id = :survivor, "
                    "merged_at = CURRENT_TIMESTAMP WHERE id = :duplicate"
                ),
                {"survivor": survivor_id, "duplicate": duplicate_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_merges "
                    "(id, survivor_item_id, duplicate_item_id, reviewer_user_id, reason, "
                    "preview_sha256, plan_summary_json) VALUES "
                    "(:id, :survivor, :duplicate, :reviewer, 'Reviewed duplicate', "
                    ":fingerprint, CAST('{}' AS jsonb))"
                ),
                {
                    "id": merge_id,
                    "survivor": survivor_id,
                    "duplicate": duplicate_id,
                    "reviewer": reviewer_id,
                    "fingerprint": b"p" * 32,
                },
            )
            assert (
                await connection.scalar(
                    text("SELECT merged_into_id FROM catalogue_items WHERE id = :id"),
                    {"id": duplicate_id},
                )
                == survivor_id
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "UPDATE catalogue_items SET merged_into_id = id, "
                        "merged_at = CURRENT_TIMESTAMP WHERE id = :id"
                    ),
                    {"id": survivor_id},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260903_0018")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_merges'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'catalogue_items' AND column_name = 'merged_into_id'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id IN (:a, :b)"),
                    {"a": survivor_id, "b": duplicate_id},
                )
                == 2
            )
        await database.dispose()
        reupgraded = await _alembic(database_url, "upgrade", "20260904_0019")
        assert reupgraded.returncode == 0, reupgraded.stderr


@pytest.mark.integration
async def test_fresh_base_upgrades_to_single_p3_5_head() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0
        assert EXPECTED_ALEMBIC_HEAD_OUTPUT in heads.stdout
