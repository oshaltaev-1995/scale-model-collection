"""C2 runtime capability and fail-closed route boundary."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from scale_model_collection.api.direct_messaging import moderation_router
from scale_model_collection.api.transfers import router as transfers_router
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.feature_gate import require_messaging_exchange_enabled


class _Database:
    async def dispose(self) -> None:
        return None


async def _client(*, enabled: bool) -> AsyncIterator[AsyncClient]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/smc_test"),
        messaging_exchange_enabled=enabled,
    )
    app = create_app(settings=settings, database=_Database())  # type: ignore[arg-type]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_capability_is_anonymous_minimal_and_reflects_setting() -> None:
    async for off_client in _client(enabled=False):
        response = await off_client.get("/api/v1/runtime-capabilities")
        assert response.status_code == 200
        assert response.json() == {
            "messaging_exchange_enabled": False,
            "community_network_enabled": False,
        }

    async for on_client in _client(enabled=True):
        response = await on_client.get("/api/v1/runtime-capabilities")
        assert response.json() == {
            "messaging_exchange_enabled": True,
            "community_network_enabled": False,
        }


@pytest.mark.asyncio
async def test_interactive_routes_are_neutral_404_off() -> None:
    paths = (
        "/api/v1/direct-conversations",
        "/api/v1/direct-conversations/unread-count",
        "/api/v1/direct-message-reports/state",
        "/api/v1/items/00000000-0000-0000-0000-000000000001/exchange-offer",
        "/api/v1/catalogue/items/00000000-0000-0000-0000-000000000001/exchange-offers",
        "/api/v1/public-profiles/collector/exchange-offers",
    )
    async for off_client in _client(enabled=False):
        for path in paths:
            response = await off_client.get(path)
            assert response.status_code == 404, path
            assert response.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}


@pytest.mark.asyncio
async def test_safety_privacy_and_health_routes_remain_reachable_off() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/smc_test"),
        messaging_exchange_enabled=False,
    )
    app = create_app(settings=settings, database=_Database())  # type: ignore[arg-type]
    paths = app.openapi()["paths"]
    assert not any(path.startswith("/api/v1/imports") for path in paths)
    assert "/api/v1/exports" in paths and "/api/v1/restores" in paths
    lifecycle_routers = (moderation_router, transfers_router)
    included = [
        route
        for route in app.routes
        if any(getattr(route, "original_router", None) is router for router in lifecycle_routers)
    ]
    assert len(included) == len(lifecycle_routers)
    for route in included:
        assert all(
            dependency.dependency is not require_messaging_exchange_enabled
            for dependency in route.include_context.dependencies
        )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        health = await client.get("/health/live")
        assert health.status_code == 200
