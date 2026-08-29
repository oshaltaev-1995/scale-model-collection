"""Isolated additive migration tests for Platform P2.9 private Tags."""

from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import (
    _alembic,
    _migration_database,
    _seed_pre_migration_data,
)

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_p2_9_additive_upgrade_constraints_and_downgrade_round_trip() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0010")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        assert (await _alembic(database_url, "upgrade", "20260828_0011")).returncode == 0
        database = Database(database_url)
        async with database.sessions() as session:
            before_counts = {
                table: await session.scalar(select(func.count()).select_from(text(table)))
                for table in (
                    "users",
                    "collections",
                    "collection_items",
                    "acquisitions",
                    "packaging_records",
                    "valuations",
                    "dispositions",
                    "custom_events",
                    "wishlist_items",
                )
            }
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260829_0012")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        tag_id = uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "20260829_0012"
            )
            after_counts = {
                table: await connection.scalar(select(func.count()).select_from(text(table)))
                for table in before_counts
            }
            assert before_counts == after_counts
            await connection.execute(
                text(
                    "INSERT INTO tags (id, owner_user_id, name, normalized_name) "
                    "VALUES (:tag, :owner, 'Редкая', 'редкая')"
                ),
                {**ids, "tag": tag_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_item_tags "
                    "(owner_user_id, collection_item_id, tag_id) "
                    "VALUES (:owner, :item, :tag)"
                ),
                {"owner": ids["owner"], "item": ids["exact_item"], "tag": tag_id},
            )

        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO tags (id, owner_user_id, name, normalized_name) "
                        "VALUES (:tag, :owner, 'РЕДКАЯ', 'редкая')"
                    ),
                    {"tag": uuid4(), "owner": ids["owner"]},
                )

        foreign_owner, foreign_collection, foreign_item = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:owner, :collection, 'foreign-tags@example.test', 'hash', 'en', 'EUR', 'active')"
                ),
                {"owner": foreign_owner, "collection": foreign_collection},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :owner, 'Foreign', 'foreign', true)"
                ),
                {"owner": foreign_owner, "collection": foreign_collection},
            )
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role) "
                    "VALUES (:item, :owner, :collection, 'Foreign item', 'owned', 'collection')"
                ),
                {"item": foreign_item, "owner": foreign_owner, "collection": foreign_collection},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO collection_item_tags "
                        "(owner_user_id, collection_item_id, tag_id) "
                        "VALUES (:foreign_owner, :foreign_item, :owner_tag)"
                    ),
                    {
                        "foreign_owner": foreign_owner,
                        "foreign_item": foreign_item,
                        "owner_tag": tag_id,
                    },
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260828_0011")
        assert downgraded.returncode == 0, downgraded.stderr
        assert (await _alembic(database_url, "upgrade", "20260829_0012")).returncode == 0
