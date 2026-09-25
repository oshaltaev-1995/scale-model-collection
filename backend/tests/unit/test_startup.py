"""Application lifespan tests."""

from pydantic import SecretStr
from tests.conftest import StubDatabase

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app


class UnreachableStorage:
    async def ensure_bucket(self, *, allowed_origin: str) -> None:
        del allowed_origin
        raise OSError("synthetic storage outage")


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


async def test_preprovisioned_storage_outage_does_not_block_api_startup() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:secret@localhost/test"),
        s3_endpoint_url="http://storage.invalid",  # type: ignore[arg-type]
        s3_public_endpoint_url="http://storage.invalid",  # type: ignore[arg-type]
        s3_region="test",
        s3_bucket="smc-storage-test",
        s3_access_key=SecretStr("test-access"),
        s3_secret_key=SecretStr("test-secret"),
        s3_manage_bucket=False,
        log_json=False,
    )
    database = StubDatabase()
    app = create_app(settings=settings, database=database, storage=UnreachableStorage())  # type: ignore[arg-type]

    async with app.router.lifespan_context(app):
        assert database.disposed is False

    assert database.disposed is True
