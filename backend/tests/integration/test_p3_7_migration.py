"""Isolated additive migration coverage for P3.7 Catalogue provenance."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_catalogue_provenance_migration_is_additive_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20260915_0022")).returncode == 0
        manufacturer_id, item_id = uuid4(), uuid4()
        source_id, batch_id, record_id = uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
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
            await connection.execute(
                text(
                    "INSERT INTO catalogue_sources "
                    "(id, source_key, name, source_type, adapter_key, enabled) VALUES "
                    "(:id, 'migration.source', 'Migration source', 'structured_file', "
                    "'migration', true)"
                ),
                {"id": source_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_ingestion_batches "
                    "(id, source_id, request_key, status, parser_version) VALUES "
                    "(:id, :source, 'migration', 'closed', 'migration-1')"
                ),
                {"id": batch_id, "source": source_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_source_records "
                    "(id, batch_id, source_id, source_record_key, identity_kind, "
                    "identity_stability, raw_payload_json, raw_record_sha256, candidate_json, "
                    "candidate_sha256, status, proposed_action, target_catalogue_item_id) VALUES "
                    "(:id, :batch, :source, 'migration:record', 'opaque', 'stable', "
                    "'{\"name\":\"Model\"}'::jsonb, decode(repeat('00', 32), 'hex'), "
                    "'{\"name\":\"Model\"}'::jsonb, decode(repeat('11', 32), 'hex'), "
                    "'applied', 'create', :item)"
                ),
                {
                    "id": record_id,
                    "batch": batch_id,
                    "source": source_id,
                    "item": item_id,
                },
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260916_0023")
        assert upgraded.returncode == 0, upgraded.stderr
        assertion_id = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_fact_assertions "
                    "(id, catalogue_item_id, original_catalogue_item_id, fact_key, value_json, "
                    "value_sha256, evidence_origin, evidence_status, source_record_id) VALUES "
                    "(:id, :item, :item, 'name', '\"Model\"'::jsonb, "
                    "decode(repeat('22', 32), 'hex'), 'curated_historical_evidence', "
                    "'supported', :record)"
                ),
                {"id": assertion_id, "item": item_id, "record": record_id},
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_fact_assertions")) == 1
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO catalogue_fact_assertions "
                        "(id, catalogue_item_id, original_catalogue_item_id, fact_key, "
                        "value_json, value_sha256, evidence_origin, evidence_status) VALUES "
                        "(:id, :item, :item, 'name', '\"Model\"'::jsonb, "
                        "decode(repeat('33', 32), 'hex'), 'other', 'supported')"
                    ),
                    {"id": uuid4(), "item": item_id},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260915_0022")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_fact_assertions'"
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
        reupgraded = await _alembic(database_url, "upgrade", "head")
        assert reupgraded.returncode == 0, reupgraded.stderr
