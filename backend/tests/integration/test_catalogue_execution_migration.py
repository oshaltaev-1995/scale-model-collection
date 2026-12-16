"""Additive execution foundation preserves identities and refuses evidence loss."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_catalogue_ingestion import _batch, _source
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueSourceRecord


@pytest.mark.integration
async def test_execution_foundation_preserves_legacy_variants_and_guards_downgrade() -> None:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "20261209_0081")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        manufacturer_id, item_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id,name,normalized_name) "
                    "VALUES (:id,'Legacy maker','legacy maker')"
                ),
                {"id": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items (id,manufacturer_id,name,normalized_name) "
                    "VALUES (:id,:maker,'Legacy base identity','legacy base identity')"
                ),
                {"id": item_id, "maker": manufacturer_id},
            )
        source = await _source(database, key="execution-migration-fixture")
        batch = await _batch(database, source.id, "execution-migration-fixture")
        record_id, execution_id, colour_id = uuid4(), uuid4(), uuid4()
        async with database.sessions.begin() as session:
            session.add(
                CatalogueSourceRecord(
                    id=record_id,
                    batch_id=batch.id,
                    source_id=source.id,
                    source_record_key="legacy",
                    identity_kind="opaque",
                    identity_stability="snapshot_only",
                    raw_payload_json={},
                    raw_record_sha256=b"a" * 32,
                    candidate_json={},
                    candidate_sha256=b"b" * 32,
                    status="needs_review",
                    proposed_action="link",
                    target_catalogue_item_id=item_id,
                )
            )
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_variants (id,catalogue_item_id,designation,"
                    "normalized_designation,execution_type,source_record_id,source_fact_key) "
                    "VALUES (:id,:item,'Legacy','legacy','decoration',:record,'original-fact')"
                ),
                {"id": execution_id, "item": item_id, "record": record_id},
            )
        await database.dispose()
        upgraded = await _alembic(database_url, "upgrade", "20261209_0082")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            preserved = (
                await connection.execute(
                    text(
                        "SELECT catalogue_item_id,designation,source_record_id,source_fact_key,"
                        "confirmation_state,display_order FROM catalogue_variants WHERE id=:id"
                    ),
                    {"id": execution_id},
                )
            ).one()
            assert preserved == (item_id, "Legacy", record_id, "original-fact", "draft", 0)
            await connection.execute(
                text("UPDATE catalogue_variants SET livery_ru='Exact evidence' WHERE id=:id"),
                {"id": execution_id},
            )
        await database.dispose()
        refused = await _alembic(database_url, "downgrade", "20261209_0081")
        assert (
            refused.returncode != 0
            and "Cannot downgrade execution/colour foundation" in refused.stderr
        )
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == "20261209_0082"
            )
            await connection.execute(
                text("UPDATE catalogue_variants SET livery_ru=NULL WHERE id=:id"),
                {"id": execution_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_colour_variants "
                    "(id,catalogue_item_id,execution_id,colour_key,name_ru,source_record_id,source_fact_key) "
                    "VALUES (:id,:item,:execution,'unconfirmed','Не подтверждено',:record,'colour-evidence')"
                ),
                {"id": colour_id, "item": item_id, "execution": execution_id, "record": record_id},
            )
        await database.dispose()
        refused = await _alembic(database_url, "downgrade", "20261209_0081")
        assert (
            refused.returncode != 0
            and "Cannot downgrade execution/colour foundation" in refused.stderr
        )
        database = Database(database_url)
        async with database.engine.begin() as connection:
            # This is only this test's synthetic draft, not a production cleanup operation.
            await connection.execute(
                text("DELETE FROM catalogue_colour_variants WHERE id=:id"), {"id": colour_id}
            )
        await database.dispose()
        assert (
            down := await _alembic(database_url, "downgrade", "20261209_0081")
        ).returncode == 0, down.stderr
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(
                    text("SELECT source_record_id FROM catalogue_variants WHERE id=:id"),
                    {"id": execution_id},
                )
                == record_id
            )
            assert (
                await connection.scalar(
                    text("SELECT name FROM catalogue_items WHERE id=:id"), {"id": item_id}
                )
                == "Legacy base identity"
            )
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
        assert (
            await _alembic(database_url, "heads")
        ).stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        assert (check := await _alembic(database_url, "check")).returncode == 0, check.stderr
