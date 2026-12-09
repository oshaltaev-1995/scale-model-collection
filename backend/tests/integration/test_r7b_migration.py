"""R7B additive migration round-trip and constraint coverage."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.database import Database

R7_TABLE_COUNT = 18


@pytest.mark.integration
async def test_r7b_fresh_upgrade_has_one_head_and_no_schema_drift() -> None:
    async with _migration_database() as database_url:
        upgrade = await _alembic(database_url, "upgrade", "head")
        assert upgrade.returncode == 0, upgrade.stderr
        heads = await _alembic(database_url, "heads")
        assert heads.returncode == 0, heads.stderr
        assert heads.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        current = await _alembic(database_url, "current")
        assert current.returncode == 0, current.stderr
        assert current.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        drift = await _alembic(database_url, "check")
        assert drift.returncode == 0, drift.stderr
        assert "No new upgrade operations detected" in drift.stdout


@pytest.mark.integration
async def test_r7b_upgrades_0071_preserves_data_enforces_constraints_and_round_trips() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261031_0071")).returncode == 0
        owner_id, collection_id, manufacturer_id, item_id = (uuid4() for _ in range(4))
        database = Database(database_url)
        async with database.engine.begin() as connection:
            await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await connection.execute(
                text(
                    "INSERT INTO users (id, default_collection_id, email, password_hash, "
                    "preferred_locale, preferred_currency, status, is_owner_admin) VALUES "
                    "(:owner, :collection, 'r7b-migration@example.test', 'hash', "
                    "'en', 'EUR', 'active', true)"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                    "(:collection, :owner, 'R7B migration', 'r7b-migration', true)"
                ),
                {"owner": owner_id, "collection": collection_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_manufacturers (id, name, normalized_name) VALUES "
                    "(:id, 'R7B migration maker', 'r7b migration maker')"
                ),
                {"id": manufacturer_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO catalogue_items "
                    "(id, manufacturer_id, name, normalized_name, editorial_state, lock_version) "
                    "VALUES (:id, :manufacturer, 'R7B migration item', "
                    "'r7b migration item', 'draft', 1)"
                ),
                {"id": item_id, "manufacturer": manufacturer_id},
            )
        await database.dispose()

        upgraded = await _alembic(database_url, "upgrade", "20261101_0072")
        assert upgraded.returncode == 0, upgraded.stderr
        database = Database(database_url)
        actor_id, correlation_id = uuid4(), uuid4()
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name LIKE 'r7_%'"
                    )
                )
                == R7_TABLE_COUNT
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM users WHERE id = :id"), {"id": owner_id}
                )
                == 1
            )
            await connection.execute(
                text(
                    "INSERT INTO r7_operation_actors "
                    "(id, schema_version, actor_kind, authority_kind, user_id, "
                    "non_user_identity, operation_kind, audit_correlation_id) VALUES "
                    "(:id, 1, 'user', 'owner', :owner, NULL, 'job_create', :correlation)"
                ),
                {"id": actor_id, "owner": owner_id, "correlation": correlation_id},
            )
            with pytest.raises(IntegrityError):
                async with connection.begin_nested():
                    await connection.execute(
                        text(
                            "INSERT INTO r7_operation_actors "
                            "(id, schema_version, actor_kind, authority_kind, user_id, "
                            "non_user_identity, operation_kind, audit_correlation_id) VALUES "
                            "(:id, 1, 'service', 'bounded_service', :owner, "
                            "'r7-orchestrator', 'job_transition', :correlation)"
                        ),
                        {"id": uuid4(), "owner": owner_id, "correlation": uuid4()},
                    )
            with pytest.raises(IntegrityError):
                async with connection.begin_nested():
                    await connection.execute(
                        text(
                            "INSERT INTO r7_operation_actors "
                            "(id, schema_version, actor_kind, authority_kind, user_id, "
                            "non_user_identity, operation_kind, audit_correlation_id) VALUES "
                            "(:id, 1, 'service', 'bounded_service', NULL, "
                            "'unknown-service', 'job_transition', :correlation)"
                        ),
                        {"id": uuid4(), "correlation": uuid4()},
                    )
            with pytest.raises(IntegrityError):
                async with connection.begin_nested():
                    await connection.execute(
                        text(
                            "INSERT INTO r7_media_recovery_jobs "
                            "(id, catalogue_item_id, authorized_owner_user_id, idempotency_key, "
                            "manifest_version, manifest_fingerprint, authorization_fingerprint, "
                            "expected_item_facts_fingerprint, attempt_ceiling, state, "
                            "lock_version, request_fingerprint, authorization_reference, "
                            "schema_version, created_by_actor_id, audit_correlation_id) VALUES "
                            "(:id, :item, :owner, :key, 'v1', :sha, :sha, :sha, 3, "
                            "'published', 1, :sha, 'owner:test', 1, :actor, :correlation)"
                        ),
                        {
                            "id": uuid4(),
                            "item": item_id,
                            "owner": owner_id,
                            "key": uuid4(),
                            "sha": b"x" * 32,
                            "actor": actor_id,
                            "correlation": uuid4(),
                        },
                    )
            assert await connection.scalar(text("SELECT count(*) FROM r7_media_recovery_jobs")) == 0
        await database.dispose()

        downgraded = await _alembic(database_url, "downgrade", "20261031_0071")
        assert downgraded.returncode == 0, downgraded.stderr
        database = Database(database_url)
        async with database.engine.begin() as connection:
            assert (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name LIKE 'r7_%'"
                    )
                )
                == 0
            )
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM catalogue_items WHERE id = :id"), {"id": item_id}
                )
                == 1
            )
        await database.dispose()

        reupgraded = await _alembic(database_url, "upgrade", "head")
        assert reupgraded.returncode == 0, reupgraded.stderr
        current = await _alembic(database_url, "current")
        assert current.returncode == 0, current.stderr
        assert current.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        drift = await _alembic(database_url, "check")
        assert drift.returncode == 0, drift.stderr
