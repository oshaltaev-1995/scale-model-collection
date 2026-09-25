"""Health endpoint contract tests."""

import asyncio
import time

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError
from tests.conftest import StubDatabase

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


class SlowDatabase(StubDatabase):
    async def check_readiness(self, *, expected_revision: str, timeout_seconds: float) -> None:
        del expected_revision
        async with asyncio.timeout(timeout_seconds):
            await asyncio.sleep(5)


async def test_liveness_does_not_depend_on_database(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "live"}
    assert response.headers["cache-control"] == "no-store"


async def test_readiness_reports_available_database(client: AsyncClient) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert response.headers["cache-control"] == "no-store"


async def test_readiness_fails_closed_without_leaking_details() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:secret@localhost/test"),
        log_json=False,
    )
    database = StubDatabase(failure=OperationalError("SELECT 1", {}, Exception("private")))
    app = create_app(settings=settings, database=database)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        response = await test_client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
    assert response.headers["cache-control"] == "no-store"
    assert "private" not in response.text


async def test_liveness_stays_independent_and_readiness_timeout_is_complete() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:secret@localhost/test"),
        health_readiness_timeout_seconds=0.25,
        log_json=False,
    )
    app = create_app(settings=settings, database=SlowDatabase())
    started = time.monotonic()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ready_response = await client.get("/health/ready")
        live_response = await client.get("/health/live")
    elapsed = time.monotonic() - started

    assert ready_response.status_code == 503
    assert live_response.status_code == 200
    assert elapsed < 0.75
