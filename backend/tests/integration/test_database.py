"""PostgreSQL-backed foundation tests."""

import os
from typing import Annotated
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Column, MetaData, String, Table, Uuid, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.database import Database
from scale_model_collection.tenancy import scope_to_owner


def _database_url() -> str:
    database_url = os.getenv("SMC_DATABASE_URL")
    if database_url:
        return database_url
    if os.getenv("SMC_RUN_DATABASE_TESTS") == "1":
        pytest.fail("SMC_DATABASE_URL is required when database integration tests are enabled")
    pytest.skip("set SMC_DATABASE_URL to run PostgreSQL integration tests")


@pytest.mark.integration
async def test_postgresql_connection() -> None:
    database = Database(_database_url())
    try:
        await database.check_connection()
    finally:
        await database.dispose()


@pytest.mark.integration
async def test_owner_scope_prevents_cross_tenant_rows() -> None:
    """Canonical API/repository regression pattern for every future private resource."""

    database = Database(_database_url())
    metadata = MetaData()
    table_name = f"phase0_owner_scope_{uuid4().hex}"
    probe = Table(
        table_name,
        metadata,
        Column("id", Uuid, primary_key=True),
        Column("owner_id", Uuid, nullable=False),
        Column("label", String(30), nullable=False),
    )
    owner_a = uuid4()
    owner_b = uuid4()

    try:
        async with database.engine.begin() as connection:
            await connection.run_sync(metadata.create_all)
            await connection.execute(
                insert(probe),
                [
                    {"id": uuid4(), "owner_id": owner_a, "label": "visible"},
                    {"id": uuid4(), "owner_id": owner_b, "label": "isolated"},
                ],
            )

        async def lookup(label: str, owner_id: UUID, session: AsyncSession) -> str:
            statement = scope_to_owner(
                select(probe.c.label).where(probe.c.label == label),
                owner_column=probe.c.owner_id,
                owner_id=owner_id,
            )
            result = (await session.execute(statement)).scalar_one_or_none()
            if result is None:
                raise HTTPException(status_code=404)
            return result

        app = FastAPI()

        @app.get("/test-only/resources/{label}")
        async def get_resource(
            label: str,
            x_test_owner: Annotated[UUID, Header()],
        ) -> dict[str, str]:
            async with database.sessions() as session:
                return {"label": await lookup(label, x_test_owner, session)}

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            own_response = await client.get(
                "/test-only/resources/visible",
                headers={"X-Test-Owner": str(owner_a)},
            )
            cross_owner_response = await client.get(
                "/test-only/resources/isolated",
                headers={"X-Test-Owner": str(owner_a)},
            )

        assert own_response.status_code == 200
        assert own_response.json() == {"label": "visible"}
        assert cross_owner_response.status_code == 404
    finally:
        async with database.engine.begin() as connection:
            await connection.run_sync(metadata.drop_all)
        await database.dispose()
