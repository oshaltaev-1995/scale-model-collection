"""Application lifespan tests."""

from pydantic import SecretStr
from tests.conftest import StubDatabase

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


async def test_application_starts_and_disposes_database() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:secret@localhost/test"),
        log_json=False,
    )
    database = StubDatabase()
    app = create_app(settings=settings, database=database)

    async with app.router.lifespan_context(app):
        assert database.disposed is False

    assert database.disposed is True
