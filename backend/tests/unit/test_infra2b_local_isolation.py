from __future__ import annotations

import argparse
import asyncio
import json
import runpy
from pathlib import Path
from uuid import uuid4

import pytest


ROOT = Path(__file__).resolve().parents[3]
LOCAL_REPOSITORY = "s3:http://backup-storage:3900/p713-backup/restic"


def _local_drill() -> dict[str, object]:
    return runpy.run_path(str(ROOT / "scripts/infra2b_local_restore_drill.py"))


def _restore_fixture() -> dict[str, object]:
    return runpy.run_path(str(ROOT / "backend/scripts/infra2b_r7_restore_fixture.py"))


def _fake_local_process(calls: list[tuple[str, ...]]):
    def run(*arguments: str, **_kwargs: object) -> str:
        calls.append(tuple(arguments))
        if arguments[:3] == ("docker", "context", "inspect"):
            return json.dumps("unix:///Users/test/.docker/run/docker.sock") + "\n"
        if arguments[:3] == ("docker", "context", "show"):
            return "desktop-linux\n"
        if arguments[:3] == ("git", "rev-parse", "HEAD"):
            return "synthetic-commit\n"
        raise AssertionError(f"unexpected process boundary: {arguments!r}")

    return run


def test_local_environment_overrides_inherited_backup_destination(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    namespace = _local_drill()
    calls: list[tuple[str, ...]] = []
    namespace["_environment"].__globals__["_run"] = _fake_local_process(calls)
    monkeypatch.setenv("DOCKER_CONTEXT", "desktop-linux")
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    monkeypatch.setenv("P713_BACKUP_REPOSITORY", "s3:https://backup.invalid/foreign/restic")
    monkeypatch.setenv("P713_BACKUP_S3_REGION", "foreign-region")

    environment = namespace["_environment"](
        tmp_path / "secrets",
        expected_revision="20261108_0077",
    )

    assert environment["P713_BACKUP_REPOSITORY"] == LOCAL_REPOSITORY
    assert environment["P713_BACKUP_S3_REGION"] == "garage"
    assert ("docker", "context", "inspect", "desktop-linux", "--format", "{{json .Endpoints.docker.Host}}") in calls


@pytest.mark.parametrize(
    ("docker_variable", "docker_value"),
    [
        ("DOCKER_HOST", "tcp://daemon.invalid:2376"),
        ("DOCKER_CONTEXT", "remote-invalid"),
    ],
)
def test_local_environment_rejects_remote_docker_before_daemon_operations(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    docker_variable: str,
    docker_value: str,
) -> None:
    namespace = _local_drill()
    calls: list[tuple[str, ...]] = []

    def run(*arguments: str, **_kwargs: object) -> str:
        calls.append(tuple(arguments))
        if arguments[:3] == ("docker", "context", "inspect"):
            return json.dumps("tcp://daemon.invalid:2376") + "\n"
        if arguments[:3] == ("git", "rev-parse", "HEAD"):
            return "synthetic-commit\n"
        raise AssertionError(f"unexpected process boundary: {arguments!r}")

    namespace["_environment"].__globals__["_run"] = run
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.setenv(docker_variable, docker_value)

    with pytest.raises(RuntimeError, match="local Docker"):
        namespace["_environment"](
            tmp_path / "secrets",
            expected_revision="20261108_0077",
        )

    assert not any(arguments[:2] == ("docker", "compose") for arguments in calls)


@pytest.mark.parametrize(
    ("environment_name", "database_url", "command"),
    [
        (
            "production",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/smc_p713_source_test",
            "seed",
        ),
        (
            "test",
            "postgresql+psycopg://smc_migration:synthetic@database.invalid:5432/smc_p713_source_test",
            "seed",
        ),
        (
            "test",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/foreign_test",
            "seed",
        ),
        (
            "test",
            "postgresql+psycopg://smc_migration:synthetic@restore-db:5432/smc_p713_restore_test",
            "seed",
        ),
        (
            "test",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/smc_p713_source_test",
            "verify",
        ),
        (
            "test",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/smc_p713_source_test?host=database.invalid",
            "seed",
        ),
    ],
)
def test_restore_fixture_rejects_unsafe_target_before_database_construction(
    monkeypatch: pytest.MonkeyPatch,
    environment_name: str,
    database_url: str,
    command: str,
) -> None:
    namespace = _restore_fixture()
    database_constructions: list[str] = []

    class DatabaseBomb:
        def __init__(self, url: str) -> None:
            database_constructions.append(url)
            raise AssertionError("Database constructor reached for rejected fixture target")

    namespace["_run"].__globals__["Database"] = DatabaseBomb
    monkeypatch.setenv("SMC_ENVIRONMENT", environment_name)
    monkeypatch.setenv("SMC_DATABASE_URL", database_url)
    arguments = argparse.Namespace(command=command, packet_id=uuid4())

    with pytest.raises(RuntimeError, match="INFRA-2B fixture"):
        asyncio.run(namespace["_run"](arguments))

    assert database_constructions == []
