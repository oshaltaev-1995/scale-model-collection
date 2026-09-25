"""SQLAlchemy and PostgreSQL foundation."""

import asyncio
from collections.abc import AsyncIterator
from typing import Protocol

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Future application mappings register metadata here."""


class DatabaseHealth(Protocol):
    """Small application lifecycle/health boundary used by the FastAPI shell."""

    async def check_readiness(self, *, expected_revision: str, timeout_seconds: float) -> None: ...

    async def check_connection(self) -> None: ...

    async def dispose(self) -> None: ...


class Database:
    """Own the async SQLAlchemy engine and session factory."""

    def __init__(
        self,
        database_url: str,
        *,
        pool_size: int = 5,
        max_overflow: int = 5,
        pool_timeout: int = 5,
    ) -> None:
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_pre_ping=True,
            echo=False,
        )
        self.sessions = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def check_readiness(self, *, expected_revision: str, timeout_seconds: float) -> None:
        """Bound pool acquisition, query, schema check, and connection cleanup."""

        async with asyncio.timeout(timeout_seconds):
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
                revisions = list(
                    (await connection.execute(text("SELECT version_num FROM alembic_version")))
                    .scalars()
                    .all()
                )
                if revisions != [expected_revision]:
                    raise SchemaNotReadyError("database schema is not supported")

    async def check_connection(self) -> None:
        """Preserve the provider-neutral PostgreSQL connectivity probe used by P7.6 tooling."""

        async with self.engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def dispose(self) -> None:
        """Release pooled database resources."""

        await self.engine.dispose()


class SchemaNotReadyError(RuntimeError):
    """The runtime database is reachable but not at the supported application revision."""


async def database_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped session without hiding transaction boundaries."""

    database: Database = request.app.state.database
    async with database.sessions() as session:
        yield session
