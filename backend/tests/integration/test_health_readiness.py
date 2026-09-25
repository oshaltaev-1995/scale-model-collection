"""P7.11 readiness checks against disposable PostgreSQL state and the real pool."""

import time

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_p2_3a_migration import _alembic, _migration_database

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.ops import collect_operational_status, database_operational_signals
from scale_model_collection.schema import supported_schema_revision


def _settings(*, timeout: float = 2) -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        health_readiness_timeout_seconds=timeout,
        log_json=False,
    )


@pytest.mark.integration
async def test_real_database_and_supported_schema_are_ready() -> None:
    database = Database(isolated_database_url(), pool_size=1, max_overflow=0)
    app = create_app(settings=_settings(), database=database)
    async with database.engine.connect() as connection:
        before = await connection.scalar(text("SELECT count(*) FROM background_jobs"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/ready")
    async with database.engine.connect() as connection:
        after = await connection.scalar(text("SELECT count(*) FROM background_jobs"))
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert after == before
    await database.dispose()


@pytest.mark.integration
async def test_operator_status_exposes_only_safe_aggregate_database_and_worker_signals() -> None:
    settings = _settings()
    database = Database(isolated_database_url(), pool_size=1, max_overflow=0)
    signals = await database_operational_signals(database)
    await database.dispose()
    result, exit_code = await collect_operational_status(settings=settings)

    assert signals["connections_max"] >= signals["connections_used"] >= 1
    assert signals["size_bytes"] > 0
    assert 0 <= signals["connections_percent"] <= 100
    assert exit_code in {0, 1, 2}
    assert result["providers"] == {
        "email": "offline_fixture",
        "storage": "offline_fixture",
    }
    rendered = str(result)
    assert "postgresql" not in rendered
    assert "password" not in rendered


@pytest.mark.integration
async def test_pool_exhaustion_is_bounded_and_recovers_without_leaking() -> None:
    database = Database(isolated_database_url(), pool_size=1, max_overflow=0, pool_timeout=5)
    app = create_app(settings=_settings(timeout=0.25), database=database)
    connection = await database.engine.connect()
    try:
        started = time.monotonic()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            failed = await client.get("/health/ready")
        assert time.monotonic() - started < 0.75
        assert failed.status_code == 503
    finally:
        await connection.close()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        recovered = await client.get("/health/ready")
        for _ in range(5):
            assert (await client.get("/health/ready")).status_code == 200
    assert recovered.status_code == 200
    assert database.engine.pool.checkedout() == 0
    await database.dispose()


@pytest.mark.integration
async def test_missing_or_unsupported_schema_fails_without_repair() -> None:
    async with _migration_database() as database_url:
        fresh_database = Database(database_url, pool_size=1, max_overflow=0)
        fresh_app = create_app(
            settings=Settings(
                environment=RuntimeEnvironment.TEST,
                database_url=SecretStr(database_url),
                log_json=False,
            ),
            database=fresh_database,
        )
        async with AsyncClient(
            transport=ASGITransport(app=fresh_app), base_url="http://test"
        ) as client:
            missing = await client.get("/health/ready")
        assert missing.status_code == 503
        async with fresh_database.engine.connect() as connection:
            table_exists = await connection.scalar(text("SELECT to_regclass('alembic_version')"))
        assert table_exists is None
        await fresh_database.dispose()

        migration = await _alembic(database_url, "upgrade", "head")
        assert migration.returncode == 0, migration.stderr
        database = Database(database_url, pool_size=1, max_overflow=0)
        settings = Settings(
            environment=RuntimeEnvironment.TEST,
            database_url=SecretStr(database_url),
            log_json=False,
        )
        app = create_app(settings=settings, database=database)
        async with database.engine.begin() as connection:
            original = await connection.scalar(text("SELECT version_num FROM alembic_version"))
            await connection.execute(text("UPDATE alembic_version SET version_num = 'unsupported'"))
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
        assert response.status_code == 503
        async with database.engine.connect() as connection:
            assert await connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "unsupported"
            )
        async with database.engine.begin() as connection:
            await connection.execute(
                text("UPDATE alembic_version SET version_num = :revision"),
                {"revision": original},
            )
        assert original == supported_schema_revision()
        await database.dispose()
