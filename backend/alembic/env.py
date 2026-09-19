"""Alembic environment using the same typed runtime configuration as the API."""

import os
from asyncio import run
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from scale_model_collection import models as _models  # noqa: F401
from scale_model_collection.config import get_settings
from scale_model_collection.database import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
migration_url = os.environ.get("SMC_DATABASE_MIGRATION_URL")
if settings.environment.value in {"staging", "production"} and not migration_url:
    raise RuntimeError("SMC_DATABASE_MIGRATION_URL is required for deployed migrations")
if migration_url:
    runtime = make_url(settings.database_url.get_secret_value())
    migration = make_url(migration_url)
    if (
        migration.drivername != "postgresql+psycopg"
        or migration.host != runtime.host
        or (migration.port or 5432) != (runtime.port or 5432)
        or migration.database != runtime.database
    ):
        raise RuntimeError("migration URL must use the runtime database target")
    if (
        settings.environment.value in {"staging", "production"}
        and migration.username != "smc_migration"
    ):
        raise RuntimeError("deployed migrations require the dedicated migration role")
migration_url = migration_url or settings.database_url.get_secret_value()
target_metadata = Base.metadata


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = create_async_engine(migration_url, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    context.configure(
        url=migration_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    run(run_async_migrations())
