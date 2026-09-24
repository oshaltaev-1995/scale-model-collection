"""Migration coverage for P7.10 durable worker process state."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.database import Database


@pytest.mark.integration
async def test_worker_reliability_migration_preserves_jobs_and_downgrades() -> None:
    async with _migration_database() as database_url:
        assert (await _alembic(database_url, "upgrade", "20261003_0040")).returncode == 0
        database = Database(database_url)
        job_id = uuid4()
        async with database.engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO background_jobs "
                    "(id, kind, payload_encrypted, idempotency_key, status, attempts, "
                    "max_attempts, run_after) VALUES "
                    "(:id, 'migration-probe', :payload, :key, 'queued', 0, 6, CURRENT_TIMESTAMP)"
                ),
                {"id": job_id, "payload": b"synthetic", "key": f"probe:{job_id}"},
            )
        await database.dispose()

        assert (await _alembic(database_url, "upgrade", "20261004_0041")).returncode == 0
        database = Database(database_url)
        async with database.engine.begin() as connection:
            preserved = await connection.scalar(
                text("SELECT count(*) FROM background_jobs WHERE id=:id"), {"id": job_id}
            )
            await connection.execute(
                text(
                    "INSERT INTO worker_instances "
                    "(worker_id, started_at, last_heartbeat_at, state) VALUES "
                    "('migration-worker', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'running')"
                )
            )
        assert preserved == 1
        await database.dispose()

        assert (await _alembic(database_url, "downgrade", "20261003_0040")).returncode == 0
        database = Database(database_url)
        async with database.engine.connect() as connection:
            assert (
                await connection.scalar(
                    text("SELECT count(*) FROM background_jobs WHERE id=:id"), {"id": job_id}
                )
                == 1
            )
            assert await connection.scalar(text("SELECT to_regclass('worker_instances')")) is None
        await database.dispose()
        assert (await _alembic(database_url, "upgrade", "head")).returncode == 0
