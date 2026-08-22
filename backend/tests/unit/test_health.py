"""Health endpoint contract tests."""

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError
from tests.conftest import StubDatabase

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


async def test_liveness_does_not_depend_on_database(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "live"}


async def test_readiness_reports_available_database(client: AsyncClient) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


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
    assert "private" not in response.text
