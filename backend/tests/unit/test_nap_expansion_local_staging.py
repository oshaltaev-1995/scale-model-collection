"""The bounded NAP data runner refuses destinations before any side effect."""

import argparse
import runpy
from pathlib import Path

import pytest

RUNNER = Path(__file__).resolve().parents[3] / "scripts/nap_expansion_local_staging.py"
# These destination-only checks never connect; they need no password in source or test IDs.
LOCAL = "postgresql+psycopg://smc_test@127.0.0.1:25436/smc_nap_expansion_20261118_test"


@pytest.mark.parametrize(
    ("environment", "url", "override"),
    [
        ("production", LOCAL, None),
        ("test", LOCAL.replace("127.0.0.1", "database.invalid"), None),
        ("test", LOCAL.replace("25436", "25435"), None),
        ("test", LOCAL.replace("expansion_20261118_test", "unrelated_test"), None),
        ("test", LOCAL + "?host=database.invalid", None),
        ("test", LOCAL, "PGHOSTADDR"),
        ("test", LOCAL, "PGSERVICE"),
        ("test", LOCAL, "PGSERVICEFILE"),
    ],
)
async def test_rejected_target_cannot_construct_database_or_read_payload(
    monkeypatch: pytest.MonkeyPatch,
    environment: str,
    url: str,
    override: str | None,
) -> None:
    namespace = runpy.run_path(str(RUNNER))
    monkeypatch.setenv("SMC_ENVIRONMENT", environment)
    monkeypatch.setenv("SMC_DATABASE_URL", url)
    for key in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"):
        monkeypatch.delenv(key, raising=False)
    if override:
        monkeypatch.setenv(override, "test-only.invalid")
    constructors = []

    def forbidden_database(*args: object, **kwargs: object) -> None:
        constructors.append((args, kwargs))
        raise AssertionError("Database must not be constructed")

    main = namespace["main"]
    monkeypatch.setitem(main.__globals__, "Database", forbidden_database)
    args = argparse.Namespace(baseline=Path("missing-input-must-not-be-opened.json"))
    with pytest.raises(ValueError):
        await main(args)
    assert constructors == []


def test_clean_package_target_validation_is_read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    namespace = runpy.run_path(str(RUNNER))
    monkeypatch.setenv("SMC_ENVIRONMENT", "test")
    monkeypatch.setenv("SMC_DATABASE_URL", LOCAL)
    for key in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"):
        monkeypatch.delenv(key, raising=False)
    assert namespace["fixture_url"]() == LOCAL
