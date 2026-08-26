"""Fail-closed guards for destructive integration-test targets."""

import os
from urllib.parse import unquote, urlparse

import pytest


def validate_automation_target(*, database_url: str, environment: str) -> None:
    """Reject a database that is not explicitly identifiable as isolated test state."""

    parsed = urlparse(database_url)
    database_name = unquote(parsed.path.lstrip("/"))
    if environment != "test":
        raise ValueError("destructive tests require SMC_ENVIRONMENT=test")
    if parsed.scheme != "postgresql+psycopg" or not database_name.endswith("_test"):
        raise ValueError("destructive tests require a PostgreSQL database ending in _test")


def isolated_database_url() -> str:
    """Return the explicitly enabled disposable URL or skip/fail before any SQL runs."""

    if os.getenv("SMC_RUN_DATABASE_TESTS") != "1":
        pytest.skip("set SMC_RUN_DATABASE_TESTS=1 with an isolated *_test database")
    database_url = os.getenv("SMC_DATABASE_URL")
    if not database_url:
        pytest.fail("SMC_DATABASE_URL is required when database integration tests are enabled")
    try:
        validate_automation_target(
            database_url=database_url,
            environment=os.getenv("SMC_ENVIRONMENT", ""),
        )
    except ValueError as exc:
        pytest.fail(f"unsafe destructive test target: {exc}")
    return database_url


def isolated_s3_bucket() -> str:
    """Return an explicitly enabled disposable bucket name or fail before mutation."""

    if os.getenv("SMC_RUN_S3_TESTS") != "1":
        pytest.skip("set SMC_RUN_S3_TESTS=1 with an isolated *-test bucket")
    isolated_database_url()
    bucket = os.getenv("SMC_S3_BUCKET", "")
    if not bucket.endswith(("-test", "_test")):
        pytest.fail("unsafe destructive storage target: bucket must end in -test or _test")
    return bucket
