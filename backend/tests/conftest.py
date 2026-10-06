"""Shared backend test fixtures."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


class StubDatabase:
    """Controllable database boundary for application tests."""

    def __init__(self, *, failure: Exception | None = None) -> None:
        self.failure = failure
        self.disposed = False

    async def check_readiness(self, *, expected_revision: str, timeout_seconds: float) -> None:
        del expected_revision, timeout_seconds
        if self.failure is not None:
            raise self.failure

    async def check_connection(self) -> None:
        if self.failure is not None:
            raise self.failure

    async def dispose(self) -> None:
        self.disposed = True


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/test"),
        log_json=False,
        messaging_exchange_enabled=True,
    )


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    database = StubDatabase()
    app = create_app(settings=settings, database=database)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
