"""TS-00 snapshot of the existing anonymous capability contract, in process only."""

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr, ValidationError
from tests.conftest import StubDatabase

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.storage import UnavailableStorage


def _settings(*, private: bool, community: bool, messaging: bool) -> Settings:
    return Settings(
        _env_file=None,
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://localhost/ts00_test"),
        private_web_release=private,
        community_network_enabled=community,
        messaging_exchange_enabled=messaging,
    )


@pytest.mark.parametrize(
    ("private", "community", "messaging"),
    [
        (True, False, False),
        (False, False, False),
        (False, True, False),
        (False, False, True),
        (False, True, True),
    ],
)
async def test_anonymous_capabilities_are_independent_booleans(
    private: bool, community: bool, messaging: bool
) -> None:
    app = create_app(
        settings=_settings(private=private, community=community, messaging=messaging),
        database=StubDatabase(),
        storage=UnavailableStorage(),
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/runtime-capabilities")
    assert response.status_code == 200
    flags = response.json()
    assert set(flags) == {"community_network_enabled", "messaging_exchange_enabled"}
    assert flags["community_network_enabled"] is community
    assert flags["messaging_exchange_enabled"] is messaging


@pytest.mark.parametrize(("community", "messaging"), [(True, False), (False, True), (True, True)])
def test_private_release_rejects_mixed_configuration(community: bool, messaging: bool) -> None:
    with pytest.raises(ValidationError, match="private web release"):
        _settings(private=True, community=community, messaging=messaging)
