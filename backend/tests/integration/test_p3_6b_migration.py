"""Additive migration coverage for durable P3.6B illustration semantics."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_p3_6b_migration_adds_narrow_factory_and_round_trips() -> None:
    async with _migration_database() as database_url:
        previous = await _alembic(database_url, "upgrade", "20260905_0020")
        assert previous.returncode == 0, previous.stderr
        user_id, collection_id, manufacturer_id, item_id = uuid4(), uuid4(), uuid4(), uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status) VALUES "
                    "(:user, :collection, 'p3-6b@example.test', 'hash', 'en', 'EUR', 'active')"
                ),
                {"user": user_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                    "VALUES (:collection, :user, 'Migration', 'migration', true)"
                ),
                {"user": user_id, "collection": collection_id},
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
                    "VALUES (:item, :manufacturer, 'VAZ-2101', 'vaz-2101')"
                ),
                {"item": item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260913_0021")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        job_id, plan_id, media_id = uuid4(), uuid4(), uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_illustration_jobs "
                    "(id, prototype_key, canonical_name, normalized_identity, identity_confidence, "
                    "target_granularity, status, manifest_version, planner_version, "
                    "search_plan_json, discovery_diagnostics_json) VALUES "
                    "(:id, 'vaz-2101', 'ВАЗ-2101', 'ваз-2101', 'exact', "
                    "'exact_modification', 'planned', 'manifest-1', 'planner-1', '{}', '{}')"
                ),
                {"id": job_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_illustration_item_plans "
                    "(id, catalogue_item_id, original_catalogue_item_id, illustration_job_id, "
                    "planning_status, coverage_granularity, planner_version) VALUES "
                    "(:id, :item, :item, :job, 'targeted', 'exact_modification', 'planner-1')"
                ),
                {"id": plan_id, "item": item_id, "job": job_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_media (id, catalogue_item_id, "
                    "original_target_catalogue_item_id, submitter_user_id, quarantine_storage_key, "
                    "original_filename, declared_media_type, processing_status, content_kind, "
                    "prototype_granularity, rights_basis, rights_declared_at, "
                    "rights_declaration_version, rights_confirmed, attribution_required, "
                    "sort_order, is_primary, upload_expires_at) VALUES "
                    "(:id, :item, :item, :user, :key, 'candidate.png', 'image/png', "
                    "'quarantined', 'prototype_illustration', 'exact_modification', 'generated', "
                    "CURRENT_TIMESTAMP, 'catalogue-prototype-illustration-v1', true, false, 0, "
                    "false, CURRENT_TIMESTAMP)"
                ),
                {
                    "id": media_id,
                    "item": item_id,
                    "user": user_id,
                    "key": f"catalogue-media/quarantine/{user_id}/{media_id}/upload",
                },
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM catalogue_illustration_jobs"))
                == 1
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text("UPDATE catalogue_media SET prototype_granularity = NULL WHERE id = :id"),
                    {"id": media_id},
                )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "UPDATE catalogue_media SET content_kind = 'photograph', "
                        "prototype_granularity = NULL WHERE id = :id"
                    ),
                    {"id": media_id},
                )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260905_0020")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_name = 'catalogue_illustration_jobs'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'catalogue_media' AND column_name = 'content_kind'"
                    )
                )
                == 0
            )
        await database.dispose()


@pytest.mark.integration
async def test_r4_migration_allows_bounded_human_correction_history_and_round_trips() -> None:
    async with _migration_database() as database_url:
        previous = await _alembic(database_url, "upgrade", "20260913_0021")
        assert previous.returncode == 0, previous.stderr
        job_id = uuid4()
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_illustration_jobs "
                    "(id, prototype_key, canonical_name, normalized_identity, identity_confidence, "
                    "target_granularity, status, manifest_version, planner_version, "
                    "search_plan_json, discovery_diagnostics_json) VALUES "
                    "(:id, 'r4-migration', 'R4 migration', 'r4 migration', 'exact', "
                    "'exact_modification', 'planned', 'manifest-1', 'planner-1', '{}', '{}')"
                ),
                {"id": job_id},
            )
        with pytest.raises(IntegrityError):
            async with database.engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO catalogue_illustration_attempts "
                        "(id, illustration_job_id, attempt_number, provider, model, "
                        "template_version, candidate_storage_key, candidate_checksum, byte_size, "
                        "width, height, mime_type, correction_instructions_json, "
                        "candidate_qa_json, qa_recommendation) VALUES "
                        "(:id, :job, 4, 'fixture', 'fixture', 'v2-r4', 'attempt-4.png', "
                        ":checksum, 1, 1, 1, 'image/png', '[]', '{}', 'pass')"
                    ),
                    {"id": uuid4(), "job": job_id, "checksum": b"4" * 32},
                )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20260915_0022")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO catalogue_illustration_attempts "
                    "(id, illustration_job_id, attempt_number, provider, model, template_version, "
                    "candidate_storage_key, candidate_checksum, byte_size, width, height, "
                    "mime_type, correction_instructions_json, candidate_qa_json, "
                    "qa_recommendation) VALUES "
                    "(:id, :job, 4, 'fixture', 'fixture', 'v2-r4', 'attempt-4.png', :checksum, "
                    "1, 1, 1, 'image/png', '[]', '{}', 'pass')"
                ),
                {"id": uuid4(), "job": job_id, "checksum": b"4" * 32},
            )
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM catalogue_illustration_attempts "
                        "WHERE illustration_job_id = :job AND attempt_number = 4"
                    ),
                    {"job": job_id},
                )
                == 1
            )
            await connection.execute(
                text(
                    "DELETE FROM catalogue_illustration_attempts WHERE illustration_job_id = :job"
                ),
                {"job": job_id},
            )
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20260913_0021")
        assert downgraded.returncode == 0, downgraded.stderr
        reupgraded = await _alembic(database_url, "upgrade", "20260915_0022")
        assert reupgraded.returncode == 0, reupgraded.stderr
