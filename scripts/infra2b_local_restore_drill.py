#!/usr/bin/env python3
"""Run the isolated local INFRA-2B restore contract without cloud or production access."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "compose.backup-test.yaml"
CURRENT_REVISION = "20261117_0080"
HISTORICAL_REVISION = "20261103_0076"
LOCAL_BACKUP_REPOSITORY = "s3:http://backup-storage:3900/p713-backup/restic"
LOCAL_BACKUP_REGION = "garage"
LOCAL_NETWORK = "backup-test"
_DOCKER_TARGET_VARIABLES = (
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_TLS_VERIFY",
    "DOCKER_CERT_PATH",
)
_COMPOSE_TARGET_VARIABLES = (
    "COMPOSE_ENV_FILES",
    "COMPOSE_FILE",
    "COMPOSE_PROFILES",
    "COMPOSE_PROJECT_NAME",
)
_BUILDX_TARGET_VARIABLES = ("BUILDX_BUILDER",)

_EXPECTED_COMPOSE_ENVIRONMENT: dict[str, dict[str, str]] = {
    "backup-tool": {
        "SMC_BACKUP_REPOSITORY": LOCAL_BACKUP_REPOSITORY,
        "SMC_BACKUP_S3_REGION": LOCAL_BACKUP_REGION,
        "SMC_DB_HOST": "source-db",
        "SMC_DB_NAME": "smc_p713_source_test",
        "SMC_RESTORE_CONFIRM": "RESTORE:smc_p713_restore_test:p713-restore",
        "SMC_RESTORE_DB_HOST": "restore-db",
        "SMC_RESTORE_DB_NAME": "smc_p713_restore_test",
        "SMC_RESTORE_S3_ENDPOINT_URL": "http://restore-storage:3900",
        "SMC_RESTORE_S3_REGION": LOCAL_BACKUP_REGION,
        "SMC_RESTORE_S3_BUCKET": "p713-restore",
        "SMC_S3_ENDPOINT_URL": "http://source-storage:3900",
        "SMC_S3_REGION": LOCAL_BACKUP_REGION,
        "SMC_S3_BUCKET": "p713-source",
    },
    "fixture": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "source-db:5432/smc_p713_source_test"
        ),
        "SMC_ENVIRONMENT": "test",
        "SMC_S3_ENDPOINT_URL": "http://source-storage:3900",
        "SMC_S3_BUCKET": "p713-source",
    },
    "migrate-restore": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "restore-db:5432/smc_p713_restore_test"
        ),
        "SMC_ENVIRONMENT": "test",
    },
    "migrate-source": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "source-db:5432/smc_p713_source_test"
        ),
        "SMC_ENVIRONMENT": "test",
    },
    "restore-backend": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "restore-db:5432/smc_p713_restore_test"
        ),
        "SMC_ENVIRONMENT": "test",
        "SMC_S3_ENDPOINT_URL": "http://restore-storage:3900",
        "SMC_S3_BUCKET": "p713-restore",
    },
    "restore-smoke": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "restore-db:5432/smc_p713_restore_test"
        ),
        "SMC_ENVIRONMENT": "test",
        "SMC_S3_ENDPOINT_URL": "http://restore-storage:3900",
        "SMC_S3_BUCKET": "p713-restore",
    },
    "restore-worker": {
        "SMC_DATABASE_URL": (
            "postgresql+psycopg://smc_migration:p713-test-password@"
            "restore-db:5432/smc_p713_restore_test"
        ),
        "SMC_ENVIRONMENT": "test",
        "SMC_S3_ENDPOINT_URL": "http://restore-storage:3900",
        "SMC_S3_BUCKET": "p713-restore",
    },
}
sys.path.insert(0, str(ROOT))

from scripts.infra2b_restore_contract import require_restored_revision
from scripts.operational_schema_head import (
    EXPECTED_RELEASE_SCHEMA_HEAD,
    require_expected_database_revisions,
    require_expected_repository_head,
)


def _run(
    *arguments: str,
    environment: dict[str, str],
    expected_failure: bool = False,
    capture: bool = True,
) -> str:
    result = subprocess.run(
        arguments,
        cwd=ROOT,
        env=environment,
        text=True,
        capture_output=capture,
        check=False,
        timeout=14_400,
    )
    if expected_failure:
        if result.returncode == 0:
            raise RuntimeError(
                f"expected local restore failure succeeded: {arguments[-1]}"
            )
        return (result.stderr or result.stdout).strip()
    if result.returncode:
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        safe = re.sub(
            r"infra2b-local-[A-Za-z0-9-]+", "[local-project]", " | ".join(detail[-8:])
        )
        raise RuntimeError(f"local INFRA-2B command failed at {arguments[-1]}: {safe}")
    return result.stdout or ""


def _write_secret(root: Path, name: str, value: str) -> Path:
    target = root / name
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")
    return target


def _json(output: str) -> dict[str, object]:
    value = json.loads(output.strip().splitlines()[-1])
    if not isinstance(value, dict):
        raise TypeError("local INFRA-2B command did not return a JSON object")
    return dict(value)


def _require_local_unix_endpoint(endpoint: str) -> str:
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme != "unix"
        or parsed.netloc
        or not parsed.path.startswith("/")
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "local INFRA-2B requires an unambiguous local Docker unix endpoint"
        )
    return endpoint


def _validated_docker_environment(source: dict[str, str]) -> dict[str, str]:
    metadata_source = source.copy()
    for variable in _BUILDX_TARGET_VARIABLES:
        metadata_source.pop(variable, None)
    host = source.get("DOCKER_HOST", "").strip()
    context = source.get("DOCKER_CONTEXT", "").strip()
    if host and context:
        raise RuntimeError(
            "local INFRA-2B rejects ambiguous DOCKER_HOST plus DOCKER_CONTEXT"
        )
    if (
        source.get("DOCKER_TLS_VERIFY", "").strip()
        or source.get("DOCKER_CERT_PATH", "").strip()
    ):
        raise RuntimeError(
            "local INFRA-2B rejects TLS/certificate Docker endpoint overrides"
        )
    if host:
        _require_local_unix_endpoint(host)
        if host != "unix:///var/run/docker.sock":
            raise RuntimeError(
                "local INFRA-2B requires a validated Docker context for a nonstandard unix socket"
            )
        metadata_environment = metadata_source.copy()
        for variable in _DOCKER_TARGET_VARIABLES:
            metadata_environment.pop(variable, None)
        raw_endpoint = _run(
            "docker",
            "context",
            "inspect",
            "default",
            "--format",
            "{{json .Endpoints.docker.Host}}",
            environment=metadata_environment,
        ).strip()
        try:
            default_endpoint = json.loads(raw_endpoint)
        except json.JSONDecodeError as error:
            raise RuntimeError(
                "local INFRA-2B default Docker context metadata is invalid"
            ) from error
        if default_endpoint != host:
            raise RuntimeError(
                "local INFRA-2B Linux socket does not match the default Docker context"
            )
        return {"DOCKER_CONTEXT": "default"}

    if not context:
        context = _run("docker", "context", "show", environment=metadata_source).strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", context):
        raise RuntimeError("local INFRA-2B Docker context name is invalid")
    raw_endpoint = _run(
        "docker",
        "context",
        "inspect",
        context,
        "--format",
        "{{json .Endpoints.docker.Host}}",
        environment=metadata_source,
    ).strip()
    try:
        endpoint = json.loads(raw_endpoint)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "local INFRA-2B Docker context endpoint metadata is invalid"
        ) from error
    if not isinstance(endpoint, str):
        raise TypeError("local INFRA-2B Docker context endpoint metadata is ambiguous")
    _require_local_unix_endpoint(endpoint)
    return {"DOCKER_CONTEXT": context}


def _environment(root: Path, *, expected_revision: str) -> dict[str, str]:
    root.mkdir(parents=True, mode=0o700)
    values = {
        "P713_DB_PASSWORD_FILE": ("db", "p713-test-password"),
        "P713_SOURCE_ACCESS_KEY_FILE": (
            "source-id",
            "GKsource1234567890abcdef1234567890a",
        ),
        "P713_SOURCE_SECRET_KEY_FILE": ("source-key", "1" * 64),
        "P713_BACKUP_PASSWORD_FILE": (
            "backup-password",
            "infra2b-local-restic-" + secrets.token_urlsafe(32),
        ),
        "P713_BACKUP_ACCESS_KEY_FILE": (
            "backup-id",
            "GKbackup1234567890abcdef1234567890a",
        ),
        "P713_BACKUP_SECRET_KEY_FILE": ("backup-key", "2" * 64),
        "P713_RESTORE_ACCESS_KEY_FILE": (
            "restore-id",
            "GKrestore1234567890abcdef123456789",
        ),
        "P713_RESTORE_SECRET_KEY_FILE": ("restore-key", "3" * 64),
    }
    source_environment = os.environ.copy()
    docker_environment = _validated_docker_environment(source_environment)
    environment = source_environment.copy()
    for variable in (
        *_DOCKER_TARGET_VARIABLES,
        *_COMPOSE_TARGET_VARIABLES,
        *_BUILDX_TARGET_VARIABLES,
    ):
        environment.pop(variable, None)
    environment.update(docker_environment)
    environment["P713_BACKUP_REPOSITORY"] = LOCAL_BACKUP_REPOSITORY
    environment["P713_BACKUP_S3_REGION"] = LOCAL_BACKUP_REGION
    environment["P713_EXPECTED_ALEMBIC_REVISION"] = expected_revision
    environment["SMC_APPLICATION_COMMIT"] = _run(
        "git", "rev-parse", "HEAD", environment=environment
    ).strip()
    for variable, (filename, value) in values.items():
        environment[variable] = str(_write_secret(root, filename, value))
    return environment


def _require_local_compose_contract(rendered: str) -> dict[str, str]:
    try:
        document = json.loads(rendered)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "local INFRA-2B Compose contract is not valid JSON"
        ) from error
    services = document.get("services") if isinstance(document, dict) else None
    if not isinstance(services, dict):
        raise TypeError("local INFRA-2B Compose services are missing")
    required_services = {
        "backup-storage",
        "restore-db",
        "restore-storage",
        "source-db",
        "source-storage",
        *_EXPECTED_COMPOSE_ENVIRONMENT,
    }
    if not required_services.issubset(services):
        raise RuntimeError("local INFRA-2B Compose service set is incomplete")
    for service_name, expected in _EXPECTED_COMPOSE_ENVIRONMENT.items():
        service = services.get(service_name)
        environment = service.get("environment") if isinstance(service, dict) else None
        if not isinstance(environment, dict):
            raise TypeError(
                f"local INFRA-2B Compose environment is missing for {service_name}"
            )
        for variable, value in expected.items():
            if environment.get(variable) != value:
                raise RuntimeError(
                    "local INFRA-2B Compose target rejected at "
                    f"{service_name}.{variable}"
                )
    for service_name in required_services:
        service = services[service_name]
        networks = service.get("networks") if isinstance(service, dict) else None
        if not isinstance(networks, dict) or LOCAL_NETWORK not in networks:
            raise RuntimeError(
                f"local INFRA-2B Compose network is missing for {service_name}"
            )
    return {
        "backup_repository": "package-owned-garage",
        "backup_region": LOCAL_BACKUP_REGION,
        "database_targets": "source-db/restore-db",
        "network": LOCAL_NETWORK,
        "storage_targets": "source-storage/backup-storage/restore-storage",
    }


def _validate_compose_before_daemon(
    compose: tuple[str, ...], environment: dict[str, str]
) -> dict[str, str]:
    rendered = _run(
        *compose,
        "--profile",
        "verify",
        "--profile",
        "restore",
        "config",
        "--format",
        "json",
        environment=environment,
    )
    return _require_local_compose_contract(rendered)


def _revision_rows(
    compose: tuple[str, ...], environment: dict[str, str], *, service: str
) -> tuple[str, ...]:
    output = _run(
        *compose,
        "exec",
        "-T",
        service,
        "psql",
        "-U",
        "smc_migration",
        "-d",
        "smc_p713_restore_test" if service == "restore-db" else "smc_p713_source_test",
        "-Atc",
        "SELECT version_num FROM alembic_version ORDER BY version_num",
        environment=environment,
    )
    return tuple(line for line in output.splitlines() if line)


def _restore_db_query(
    compose: tuple[str, ...], environment: dict[str, str], sql: str
) -> str:
    return _run(
        *compose,
        "exec",
        "-T",
        "restore-db",
        "psql",
        "-U",
        "smc_migration",
        "-d",
        "smc_p713_restore_test",
        "-Atc",
        sql,
        environment=environment,
    ).strip()


def _compose_fixture(
    compose: tuple[str, ...],
    environment: dict[str, str],
    *arguments: str,
    restore: bool = False,
) -> dict[str, object]:
    command = [*compose, "--profile", "verify", "run", "--rm", "--no-deps"]
    if restore:
        command.extend(
            [
                "-e",
                (
                    "SMC_DATABASE_URL=postgresql+psycopg://smc_migration:"
                    "p713-test-password@restore-db:5432/smc_p713_restore_test"
                ),
            ]
        )
    command.extend(
        [
            "fixture",
            "uv",
            "run",
            "--no-sync",
            "python",
            "scripts/infra2b_r7_restore_fixture.py",
            *arguments,
        ]
    )
    return _json(_run(*command, environment=environment))


def _start_isolated_services(
    compose: tuple[str, ...], environment: dict[str, str]
) -> None:
    context = environment.get("DOCKER_CONTEXT", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", context):
        raise RuntimeError("local INFRA-2B build requires the validated local Docker context")
    if compose[:2] != ("docker", "compose"):
        raise RuntimeError("local INFRA-2B Compose command shape is invalid")
    local_compose = ("docker", "--context", context, "compose", *compose[2:])
    build_environment = environment.copy()
    build_environment.pop("BUILDX_BUILDER", None)
    build_environment.pop("DOCKER_CONTEXT", None)
    build_environment.pop("DOCKER_HOST", None)
    _run(
        *local_compose,
        "--profile",
        "verify",
        "build",
        "--builder",
        "default",
        environment=build_environment,
        capture=False,
    )
    _run(
        *local_compose,
        "up",
        "--no-build",
        "-d",
        "--wait",
        "source-db",
        "restore-db",
        "source-storage",
        "backup-storage",
        "restore-storage",
        environment=build_environment,
        capture=False,
    )


def _current_restore(root: Path) -> dict[str, object]:
    project = "smc-infra2b-local-current-" + secrets.token_hex(4)
    compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
    environment = _environment(root, expected_revision=CURRENT_REVISION)
    compose_contract = _validate_compose_before_daemon(compose, environment)
    try:
        _start_isolated_services(compose, environment)
        _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "migrate-source",
            environment=environment,
        )
        _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "fixture",
            environment=environment,
        )
        r7 = _compose_fixture(compose, environment, "seed")
        source_rows = _revision_rows(compose, environment, service="source-db")
        require_expected_database_revisions(source_rows)
        backup = _json(
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "backup",
                environment=environment,
            )
        )
        if backup.get("alembic_revision") != CURRENT_REVISION:
            raise RuntimeError(f"current INFRA-2B backup metadata is not {CURRENT_REVISION}")

        contradiction = environment | {
            "P713_EXPECTED_ALEMBIC_REVISION": HISTORICAL_REVISION
        }
        conflict = _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "backup-tool",
            "restore",
            environment=contradiction,
            expected_failure=True,
        )
        if "backup schema revision is unsupported" not in conflict:
            raise RuntimeError(
                f"{HISTORICAL_REVISION}/{CURRENT_REVISION} contradiction did not fail at backup metadata"
            )
        restore_untouched = _restore_db_query(
            compose,
            environment,
            "SELECT to_regclass('public.alembic_version') IS NULL",
        )
        if restore_untouched != "t":
            raise RuntimeError(
                "contradictory restore changed the empty target database"
            )

        restored = _json(
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "restore",
                environment=environment,
            )
        )
        restored_rows = _revision_rows(compose, environment, service="restore-db")
        require_restored_revision(
            expected_source_revision=CURRENT_REVISION,
            backup_metadata_revision=restored.get("alembic_revision"),
            database_revisions=restored_rows,
        )
        verified = _compose_fixture(
            compose,
            environment,
            "verify",
            "--packet-id",
            str(r7["packet_id"]),
            restore=True,
        )
        return {
            "backup_id": backup["backup_id"],
            "conflict_rejected_before_restore": True,
            "compose_contract": compose_contract,
            "declared_revision": CURRENT_REVISION,
            "r7": verified,
            "restore": restored,
            "restored_revision_rows": list(restored_rows),
            "source_r7": r7,
        }
    finally:
        _run(
            *compose,
            "--profile",
            "verify",
            "--profile",
            "restore",
            "down",
            "--volumes",
            "--remove-orphans",
            environment=environment,
            capture=False,
        )


def _historical_restore(root: Path) -> dict[str, object]:
    project = "smc-infra2b-local-historical-" + secrets.token_hex(4)
    compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
    environment = _environment(root, expected_revision=HISTORICAL_REVISION)
    compose_contract = _validate_compose_before_daemon(compose, environment)
    try:
        _start_isolated_services(compose, environment)
        _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "--entrypoint",
            "uv",
            "migrate-source",
            "run",
            "--no-sync",
            "alembic",
            "upgrade",
            HISTORICAL_REVISION,
            environment=environment,
        )
        _run(
            *compose,
            "--profile",
            "verify",
            "run",
            "--rm",
            "fixture",
            environment=environment,
        )
        backup = _json(
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "backup",
                environment=environment,
            )
        )
        restored = _json(
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "restore",
                environment=environment,
            )
        )
        restored_rows = _revision_rows(compose, environment, service="restore-db")
        require_restored_revision(
            expected_source_revision=HISTORICAL_REVISION,
            backup_metadata_revision=restored.get("alembic_revision"),
            database_revisions=restored_rows,
        )
        sentinel_before = int(
            _restore_db_query(
                compose, environment, "SELECT count(*) FROM collection_items"
            )
        )
        if sentinel_before < 1:
            raise RuntimeError(
                "historical restored synthetic record is absent before migration"
            )
        _run(
            *compose,
            "--profile",
            "restore",
            "run",
            "--rm",
            "migrate-restore",
            environment=environment,
        )
        current_rows = _revision_rows(compose, environment, service="restore-db")
        require_expected_database_revisions(current_rows)
        sentinel_after = int(
            _restore_db_query(
                compose, environment, "SELECT count(*) FROM collection_items"
            )
        )
        if sentinel_after != sentinel_before:
            raise RuntimeError(
                f"historical synthetic record changed during {HISTORICAL_REVISION} -> {CURRENT_REVISION} migration"
            )
        r7_objects = _restore_db_query(
            compose,
            environment,
            "SELECT (to_regprocedure('r7h1_packet_evidence_is_valid(uuid)') IS NOT NULL "
            "AND EXISTS (SELECT 1 FROM pg_trigger WHERE "
            "tgrelid='r7_generation_packets'::regclass "
            "AND tgname='trg_r7_generation_packets_seal_only' "
            "AND tgenabled='O' AND NOT tgisinternal))",
        )
        if r7_objects != "t":
            raise RuntimeError(
                "historical restore upgrade did not create the 0077 R7 objects"
            )
        return {
            "backup_id": backup["backup_id"],
            "compose_contract": compose_contract,
            "declared_source_revision": HISTORICAL_REVISION,
            "post_migration_revision": current_rows[0],
            "pre_migration_revision": restored_rows[0],
            "sentinel_count": sentinel_after,
        }
    finally:
        _run(
            *compose,
            "--profile",
            "verify",
            "--profile",
            "restore",
            "down",
            "--volumes",
            "--remove-orphans",
            environment=environment,
            capture=False,
        )


def main() -> None:
    started = time.monotonic()
    target = require_expected_repository_head(ROOT / "backend")
    if target != CURRENT_REVISION or target != EXPECTED_RELEASE_SCHEMA_HEAD:
        raise RuntimeError("local INFRA-2B target does not match the operational head")
    with tempfile.TemporaryDirectory(prefix="smc-infra2b-local-") as temporary:
        root = Path(temporary)
        root.chmod(0o700)
        try:
            current = _current_restore(root / "current")
            historical = _historical_restore(root / "historical")
            print(
                json.dumps(
                    {
                        "current": current,
                        "duration_seconds": round(time.monotonic() - started, 3),
                        "historical": historical,
                        "isolation": {
                            "backup_repository": "package-owned-garage",
                            "docker_endpoint": "local-unix",
                            "region": LOCAL_BACKUP_REGION,
                        },
                        "status": "verified",
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
