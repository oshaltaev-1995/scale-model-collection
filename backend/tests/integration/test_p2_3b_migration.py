"""Isolated preservation and downgrade-safety tests for Platform P2.3b."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text
from tests.integration.test_p2_3a_migration import (
    _alembic,
    _migration_database,
    _seed_pre_migration_data,
)

from scale_model_collection.database import Database


async def _add_legacy_packaging_shapes(
    database_url: str, ids: dict[str, UUID]
) -> dict[str, UUID | list[UUID]]:
    packaging_ids = [uuid4(), uuid4()]
    item_ids = [uuid4(), uuid4()]
    definition_id, value_id, media_id = uuid4(), uuid4(), uuid4()
    database = Database(database_url)
    async with database.engine.begin() as connection:
        for item_id, packaging_id, status in zip(
            item_ids, packaging_ids, ("none", "unknown"), strict=True
        ):
            await connection.execute(
                text(
                    "INSERT INTO collection_items "
                    "(id, owner_user_id, collection_id, name, lifecycle_status, holding_role, "
                    "private_notes) VALUES (:item, :owner, :collection, :name, 'owned', "
                    "'collection', 'Приватные данные — сохранить')"
                ),
                {**ids, "item": item_id, "name": f"Legacy packaging {status}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO packaging_records "
                    "(id, collection_item_id, owner_user_id, status, description, acquired_start, "
                    "acquired_end, acquired_precision, acquired_display_text, seller_name, source, "
                    "acquisition_price, currency, notes, created_at, updated_at) VALUES "
                    "(:packaging, :item, :owner, :status, :description, DATE '1980-01-01', "
                    "DATE '1989-12-31', 'approximate', 'примерно 1980-е', 'Продавец — Юникод', "
                    "'частный источник', 12.3400, 'EUR', 'Заметки — не классифицировать', "
                    "TIMESTAMPTZ '2020-01-02 03:04:05+00', "
                    "TIMESTAMPTZ '2021-02-03 04:05:06+00')"
                ),
                {
                    **ids,
                    "packaging": packaging_id,
                    "item": item_id,
                    "status": status,
                    "description": f"Legacy {status} — original damaged words are only text",
                },
            )
        await connection.execute(
            text(
                "UPDATE packaging_records SET description = 'Оригинал повреждён — только текст', "
                "seller_name = 'Legacy seller', source = 'Legacy source', "
                "acquisition_price = 1.2500, currency = 'USD', notes = 'Legacy private notes', "
                "created_at = TIMESTAMPTZ '2019-01-02 03:04:05+00', "
                "updated_at = TIMESTAMPTZ '2020-02-03 04:05:06+00' WHERE status = 'present'"
            )
        )
        await connection.execute(
            text(
                "INSERT INTO characteristic_definitions "
                "(id, collection_id, owner_user_id, name, value_type, sort_order, is_active) "
                "VALUES (:definition, :collection, :owner, 'Материал', 'text', 0, true)"
            ),
            {**ids, "definition": definition_id},
        )
        await connection.execute(
            text(
                "INSERT INTO item_characteristic_values "
                "(id, collection_item_id, definition_id, collection_id, owner_user_id, value_json) "
                "VALUES (:value, :item, :definition, :collection, :owner, "
                "CAST(:value_json AS jsonb))"
            ),
            {
                **ids,
                "value": value_id,
                "item": item_ids[0],
                "definition": definition_id,
                "value_json": '"Металл — Unicode"',
            },
        )
        await connection.execute(
            text(
                "INSERT INTO media "
                "(id, owner_user_id, collection_item_id, quarantine_storage_key, "
                "original_filename, declared_media_type, upload_expires_at, photo_type) VALUES "
                "(:media, :owner, :item, :key, 'упаковка.jpg', 'image/jpeg', "
                "TIMESTAMPTZ '2030-01-01 00:00:00+00', 'packaging')"
            ),
            {
                **ids,
                "media": media_id,
                "item": item_ids[0],
                "key": f"quarantine/{ids['owner']}/{media_id}/upload",
            },
        )
    await database.dispose()
    return {
        "packaging": packaging_ids,
        "characteristic_definition": definition_id,
        "characteristic_value": value_id,
        "media": media_id,
        "media_item": item_ids[0],
    }


@pytest.mark.integration
async def test_p2_3b_backfills_all_legacy_packaging_without_semantic_inference() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0010")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        artifact_ids = await _add_legacy_packaging_shapes(database_url, ids)
        database = Database(database_url)
        async with database.sessions() as session:
            before = (
                (
                    await session.execute(
                        text(
                            "SELECT id, collection_item_id, owner_user_id, status, description, "
                            "acquired_start, acquired_end, acquired_precision, acquired_display_text, "
                            "seller_name, source, acquisition_price, currency, notes, created_at, "
                            "updated_at FROM packaging_records ORDER BY id"
                        )
                    )
                )
                .mappings()
                .all()
            )
            untouched_counts = {
                table: await session.scalar(select(func.count()).select_from(text(table)))
                for table in (
                    "collection_items",
                    "acquisitions",
                    "valuations",
                    "dispositions",
                    "custom_events",
                    "wishlist_items",
                    "characteristic_definitions",
                    "item_characteristic_values",
                    "media",
                )
            }
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260828_0011")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.sessions() as session:
            version = await session.scalar(text("SELECT version_num FROM alembic_version"))
            after = (
                (
                    await session.execute(
                        text(
                            "SELECT id, collection_item_id, owner_user_id, presence, kind, condition, "
                            "description, acquired_start, acquired_end, acquired_precision, "
                            "acquired_display_text, seller_name, source, acquisition_price, currency, "
                            "notes, created_at, updated_at, voided_at, void_reason "
                            "FROM packaging_records ORDER BY id"
                        )
                    )
                )
                .mappings()
                .all()
            )
            after_counts = {
                table: await session.scalar(select(func.count()).select_from(text(table)))
                for table in untouched_counts
            }
        await database.dispose()

        assert version == "20260828_0011"
        assert len(before) == len(after) == 3
        assert {row["presence"] for row in after} == {"present", "none", "unknown"}
        assert all(row["kind"] == row["condition"] == "unknown" for row in after)
        assert all(row["voided_at"] is None and row["void_reason"] is None for row in after)
        assert {row["id"] for row in after} >= set(artifact_ids["packaging"])
        preserved_columns = [
            "id",
            "collection_item_id",
            "owner_user_id",
            "description",
            "acquired_start",
            "acquired_end",
            "acquired_precision",
            "acquired_display_text",
            "seller_name",
            "source",
            "acquisition_price",
            "currency",
            "notes",
            "created_at",
            "updated_at",
        ]
        assert [[row[column] for column in preserved_columns] for row in before] == [
            [row[column] for column in preserved_columns] for row in after
        ]
        assert [row["status"] for row in before] == [row["presence"] for row in after]
        assert untouched_counts == after_counts
        database = Database(database_url)
        async with database.sessions() as session:
            characteristic = (
                await session.execute(
                    text(
                        "SELECT id, collection_item_id, definition_id, owner_user_id "
                        "FROM item_characteristic_values WHERE id = :id"
                    ),
                    {"id": artifact_ids["characteristic_value"]},
                )
            ).one()
            media = (
                await session.execute(
                    text(
                        "SELECT id, collection_item_id, owner_user_id, original_filename, photo_type "
                        "FROM media WHERE id = :id"
                    ),
                    {"id": artifact_ids["media"]},
                )
            ).one()
        await database.dispose()
        assert characteristic.id == artifact_ids["characteristic_value"]
        assert characteristic.definition_id == artifact_ids["characteristic_definition"]
        assert characteristic.owner_user_id == ids["owner"]
        assert media.id == artifact_ids["media"]
        assert media.collection_item_id == artifact_ids["media_item"]
        assert media.owner_user_id == ids["owner"]
        assert media.original_filename == "упаковка.jpg" and media.photo_type == "packaging"

        downgraded = await _alembic(database_url, "downgrade", "20260828_0010")
        assert downgraded.returncode == 0, downgraded.stderr
        assert (await _alembic(database_url, "upgrade", "20260828_0011")).returncode == 0


@pytest.mark.integration
async def test_p2_3b_downgrade_refuses_to_discard_new_history() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260828_0010")).returncode == 0
        ids = await _seed_pre_migration_data(database_url)
        assert (await _alembic(database_url, "upgrade", "20260828_0011")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            item_id = ids["month_item"]
            await connection.execute(
                text(
                    "INSERT INTO packaging_records "
                    "(id, collection_item_id, owner_user_id, presence, kind, condition, "
                    "acquired_precision, notes) VALUES "
                    "(:id, :item, :owner, 'present', 'replacement', 'normal', 'unknown', "
                    "'New historical state')"
                ),
                {"id": uuid4(), "item": item_id, "owner": ids["owner"]},
            )
        await database.dispose()

        rejected = await _alembic(database_url, "downgrade", "20260828_0010")
        assert rejected.returncode != 0
        assert "p2_3b_packaging_downgrade_cardinality" in rejected.stderr
        database = Database(database_url)
        async with database.sessions() as session:
            assert await session.scalar(text("SELECT version_num FROM alembic_version")) == (
                "20260828_0011"
            )
            assert (
                await session.scalar(select(func.count()).select_from(text("packaging_records")))
                == 2
            )
        await database.dispose()
