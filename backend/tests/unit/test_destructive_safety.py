"""Regression tests for destructive integration-target guards."""

import pytest
from tests.destructive_safety import validate_automation_target


def test_destructive_database_guard_accepts_only_explicit_test_target() -> None:
    validate_automation_target(
        database_url="postgresql+psycopg://smc_test:test@postgres/smc_automation_test",
        environment="test",
    )

    with pytest.raises(ValueError, match="SMC_ENVIRONMENT=test"):
        validate_automation_target(
            database_url="postgresql+psycopg://smc_local:secret@postgres/smc_local",
            environment="local",
        )
    with pytest.raises(ValueError, match="ending in _test"):
        validate_automation_target(
            database_url="postgresql+psycopg://smc_local:secret@postgres/smc_local",
            environment="test",
        )
