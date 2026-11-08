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


def _clear_pg_target_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    for variable in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE"):
        monkeypatch.delenv(variable, raising=False)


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
    assert (
        "docker",
        "context",
        "inspect",
        "desktop-linux",
        "--format",
        "{{json .Endpoints.docker.Host}}",
    ) in calls


def test_local_linux_docker_socket_is_allowed_and_pinned(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    namespace = _local_drill()
    calls: list[tuple[str, ...]] = []

    def run(*arguments: str, **_kwargs: object) -> str:
        calls.append(tuple(arguments))
        if arguments[:3] == ("docker", "context", "inspect"):
            return json.dumps("unix:///var/run/docker.sock") + "\n"
        if arguments[:3] == ("git", "rev-parse", "HEAD"):
            return "synthetic-commit\n"
        raise AssertionError(f"unexpected process boundary: {arguments!r}")

    namespace["_environment"].__globals__["_run"] = run
    monkeypatch.setenv("DOCKER_HOST", "unix:///var/run/docker.sock")
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)

    environment = namespace["_environment"](
        tmp_path / "secrets",
        expected_revision="20261108_0077",
    )

    assert environment["DOCKER_CONTEXT"] == "default"
    assert "DOCKER_HOST" not in environment
    assert (
        "docker",
        "context",
        "inspect",
        "default",
        "--format",
        "{{json .Endpoints.docker.Host}}",
    ) in calls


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


def test_local_environment_rejects_ambiguous_docker_selection(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    namespace = _local_drill()
    calls: list[tuple[str, ...]] = []
    namespace["_environment"].__globals__["_run"] = _fake_local_process(calls)
    monkeypatch.setenv("DOCKER_HOST", "unix:///var/run/docker.sock")
    monkeypatch.setenv("DOCKER_CONTEXT", "desktop-linux")

    with pytest.raises(RuntimeError, match="ambiguous DOCKER_HOST plus DOCKER_CONTEXT"):
        namespace["_environment"](
            tmp_path / "secrets",
            expected_revision="20261108_0077",
        )

    assert calls == []


def _rendered_compose(namespace: dict[str, object]) -> dict[str, object]:
    expected = namespace["_EXPECTED_COMPOSE_ENVIRONMENT"]
    service_names = {
        "backup-storage",
        "restore-db",
        "restore-storage",
        "source-db",
        "source-storage",
        *expected,
    }
    return {
        "services": {
            name: {
                "environment": dict(expected.get(name, {})),
                "networks": {"backup-test": None},
            }
            for name in service_names
        }
    }


def test_effective_compose_target_conflict_stops_before_daemon_operation() -> None:
    namespace = _local_drill()
    document = _rendered_compose(namespace)
    document["services"]["backup-tool"]["environment"]["SMC_BACKUP_REPOSITORY"] = (
        "s3:https://backup.invalid/foreign/restic"
    )
    calls: list[tuple[str, ...]] = []

    def run(*arguments: str, **_kwargs: object) -> str:
        calls.append(tuple(arguments))
        if arguments[-2:] == ("--format", "json"):
            return json.dumps(document)
        raise AssertionError(f"daemon operation reached after conflict: {arguments!r}")

    validate = namespace["_validate_compose_before_daemon"]
    validate.__globals__["_run"] = run

    with pytest.raises(RuntimeError, match="Compose target rejected"):
        validate(
            ("docker", "compose", "-p", "synthetic", "-f", "compose.backup-test.yaml"),
            {},
        )

    assert len(calls) == 1
    assert "config" in calls[0]
    assert not {"build", "up", "down"}.intersection(calls[0])


def test_effective_compose_contract_accepts_only_package_owned_targets() -> None:
    namespace = _local_drill()

    result = namespace["_require_local_compose_contract"](json.dumps(_rendered_compose(namespace)))

    assert result == {
        "backup_repository": "package-owned-garage",
        "backup_region": "garage",
        "database_targets": "source-db/restore-db",
        "network": "backup-test",
        "storage_targets": "source-storage/backup-storage/restore-storage",
    }


@pytest.mark.parametrize("inherited_builder", ["foreign-builder", None])
def test_local_build_pins_validated_context_over_environment_and_saved_builder(
    inherited_builder: str | None,
) -> None:
    namespace = _local_drill()
    calls: list[tuple[tuple[str, ...], dict[str, str]]] = []

    def run(*arguments: str, **kwargs: object) -> str:
        calls.append((tuple(arguments), dict(kwargs["environment"])))
        return ""

    namespace["_start_isolated_services"].__globals__["_run"] = run
    environment = {"DOCKER_CONTEXT": "desktop-linux"}
    if inherited_builder is not None:
        environment["BUILDX_BUILDER"] = inherited_builder

    namespace["_start_isolated_services"](
        ("docker", "compose", "-p", "synthetic", "-f", "compose.backup-test.yaml"),
        environment,
    )

    build_arguments, build_environment = calls[0]
    assert build_arguments[:4] == (
        "docker",
        "--context",
        "desktop-linux",
        "compose",
    )
    assert build_arguments[-3:] == (
        "build",
        "--builder",
        "default",
    )
    assert "BUILDX_BUILDER" not in build_environment
    assert "DOCKER_CONTEXT" not in build_environment
    assert inherited_builder not in build_arguments
    assert not any("foreign-builder" in arguments for arguments, _environment in calls)
    assert "--no-build" in calls[1][0]


@pytest.mark.parametrize(
    ("command", "database_url"),
    [
        (
            "seed",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/smc_p713_source_test",
        ),
        (
            "verify",
            "postgresql+psycopg://smc_migration:synthetic@restore-db:5432/smc_p713_restore_test",
        ),
    ],
)
def test_restore_fixture_rejects_pghostaddr_before_database_construction(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    database_url: str,
) -> None:
    namespace = _restore_fixture()
    database_constructions: list[str] = []

    class DatabaseBomb:
        def __init__(self, url: str) -> None:
            database_constructions.append(url)
            raise AssertionError("Database constructor reached with PGHOSTADDR")

    namespace["_run"].__globals__["Database"] = DatabaseBomb
    _clear_pg_target_overrides(monkeypatch)
    monkeypatch.setenv("SMC_ENVIRONMENT", "test")
    monkeypatch.setenv("SMC_DATABASE_URL", database_url)
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.10")

    with pytest.raises(RuntimeError, match="client target override"):
        asyncio.run(namespace["_run"](argparse.Namespace(command=command, packet_id=uuid4())))

    assert database_constructions == []


@pytest.mark.parametrize("command", ["seed", "verify"])
@pytest.mark.parametrize("profile_variable", ["PGSERVICE", "PGSERVICEFILE"])
def test_restore_fixture_rejects_pgservice_before_database_construction(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    profile_variable: str,
) -> None:
    namespace = _restore_fixture()
    database_constructions: list[str] = []

    class DatabaseBomb:
        def __init__(self, url: str) -> None:
            database_constructions.append(url)
            raise AssertionError("Database constructor reached with libpq service profile")

    namespace["_run"].__globals__["Database"] = DatabaseBomb
    _clear_pg_target_overrides(monkeypatch)
    monkeypatch.setenv("SMC_ENVIRONMENT", "test")
    monkeypatch.setenv(
        "SMC_DATABASE_URL",
        "postgresql+psycopg://smc_migration:synthetic@"
        + (
            "source-db:5432/smc_p713_source_test"
            if command == "seed"
            else "restore-db:5432/smc_p713_restore_test"
        ),
    )
    monkeypatch.setenv(
        profile_variable,
        "foreign-service"
        if profile_variable == "PGSERVICE"
        else str(ROOT / "foreign.invalid.pgservice"),
    )

    with pytest.raises(RuntimeError, match="client target override"):
        asyncio.run(namespace["_run"](argparse.Namespace(command=command, packet_id=uuid4())))

    assert database_constructions == []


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
    _clear_pg_target_overrides(monkeypatch)
    monkeypatch.setenv("SMC_ENVIRONMENT", environment_name)
    monkeypatch.setenv("SMC_DATABASE_URL", database_url)
    arguments = argparse.Namespace(command=command, packet_id=uuid4())

    with pytest.raises(RuntimeError, match="INFRA-2B fixture"):
        asyncio.run(namespace["_run"](arguments))

    assert database_constructions == []


@pytest.mark.parametrize(
    ("command", "database_url"),
    [
        (
            "seed",
            "postgresql+psycopg://smc_migration:synthetic@source-db:5432/smc_p713_source_test",
        ),
        (
            "verify",
            "postgresql+psycopg://smc_migration:synthetic@restore-db:5432/smc_p713_restore_test",
        ),
    ],
)
def test_restore_fixture_allows_only_exact_command_target(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    database_url: str,
) -> None:
    namespace = _restore_fixture()
    constructed: list[str] = []

    class FakeDatabase:
        def __init__(self, url: str) -> None:
            constructed.append(url)

        async def dispose(self) -> None:
            return None

    async def seed(_database: FakeDatabase) -> object:
        return namespace["FixtureIdentity"](
            item_id=uuid4(),
            job_id=uuid4(),
            packet_id=uuid4(),
        )

    async def verify(_database: FakeDatabase, packet_id: object) -> dict[str, object]:
        return {"packet_id": str(packet_id)}

    globals_ = namespace["_run"].__globals__
    globals_["Database"] = FakeDatabase
    globals_["_seed"] = seed
    globals_["_verify"] = verify
    _clear_pg_target_overrides(monkeypatch)
    monkeypatch.setenv("SMC_ENVIRONMENT", "test")
    monkeypatch.setenv("SMC_DATABASE_URL", database_url)

    asyncio.run(namespace["_run"](argparse.Namespace(command=command, packet_id=uuid4())))

    assert constructed == [database_url]
    assert json.loads(capsys.readouterr().out)["status"] in {"seeded", "verified"}
