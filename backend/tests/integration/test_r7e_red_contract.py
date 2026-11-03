"""Behavior-level RED regressions for the R7E downstream boundary."""

from __future__ import annotations

import importlib
from types import ModuleType

import pytest
from pydantic import AnyHttpUrl, SecretStr
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_r7d_handoff import _graph

from scale_model_collection.config import RuntimeEnvironment, Settings

pytest_plugins = ("tests.integration.test_r7_foundation",)


@pytest.fixture
def r7e_api() -> ModuleType:
    return importlib.import_module("scale_model_collection.r7_handoff")


@pytest.fixture
def r7e_settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r7e-test-worker",
        worker_lease_seconds=10,
    )


@pytest.mark.integration
async def test_r7d_cannot_dispatch_legacy_allowed_label_without_policy_evidence(
    r7_database,
    r7e_api: ModuleType,
    r7e_settings: Settings,
) -> None:
    """A sealed packet and an ``allowed`` string are not sufficient after R7E."""

    graph = await _graph(r7_database, r7e_api, legacy_rights=True)
    service = r7e_api.R7HandoffService(r7_database.sessions, MemoryStorage(), r7e_settings)

    with pytest.raises(r7e_api.R7HandoffError, match="rights_not_eligible"):
        await service.dispatch(
            r7e_api.R7HandoffCommand(
                job_id=graph.job_id,
                attempt_id=graph.attempt_id,
                handoff_id=graph.handoff_id,
            )
        )
