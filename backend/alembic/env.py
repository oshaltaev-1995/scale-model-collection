"""Alembic environment using the same typed runtime configuration as the API."""

import os
from asyncio import run
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Column, Connection, pool
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.schema import SchemaItem

from scale_model_collection import models as _models  # noqa: F401
from scale_model_collection.config import RuntimeEnvironment, get_settings
from scale_model_collection.database import Base
from scale_model_collection.secret_files import deployed_database_url, read_secret_file

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

environment = RuntimeEnvironment(os.environ.get("SMC_ENVIRONMENT", "local"))
if environment in {RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION}:
    if os.environ.get("SMC_DATABASE_URL") or os.environ.get("SMC_DATABASE_MIGRATION_URL"):
        raise RuntimeError("deployed migration credentials must use the dedicated secret file")
    host = os.environ.get("SMC_DB_HOST", "")
    database = os.environ.get("SMC_POSTGRES_DB", "")
    password_file = os.environ.get("SMC_DB_MIGRATION_PASSWORD_FILE", "")
    if not host or not database or not password_file:
        raise RuntimeError("deployed migration host, database and password file are required")
    migration_url = deployed_database_url(
        host=host,
        database=database,
        role="smc_migration",
        password=read_secret_file(password_file, name="SMC_DB_MIGRATION_PASSWORD_FILE"),
        environment=environment.value,
    )
else:
    settings = get_settings()
    migration_url = os.environ.get("SMC_DATABASE_MIGRATION_URL")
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
    migration_url = migration_url or settings.database_url.get_secret_value()
target_metadata = Base.metadata


def include_object(
    obj: SchemaItem, name: str | None, type_: str, reflected: bool, compare_to: SchemaItem | None
) -> bool:
    # 0095 keeps this legacy column for rollback. The ORM no longer reads or writes it.
    return not (
        reflected
        and compare_to is None
        and type_ == "column"
        and name == "is_community_moderator"
        and isinstance(obj, Column)
        and obj.table.fullname == "users"
    )


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=include_object,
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
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    run(run_async_migrations())
