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

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "compose.backup-test.yaml"
CURRENT_REVISION = "20261108_0077"
HISTORICAL_REVISION = "20261103_0076"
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
    environment = os.environ.copy()
    environment["P713_EXPECTED_ALEMBIC_REVISION"] = expected_revision
    environment["SMC_APPLICATION_COMMIT"] = _run(
        "git", "rev-parse", "HEAD", environment=environment
    ).strip()
    for variable, (filename, value) in values.items():
        environment[variable] = str(_write_secret(root, filename, value))
    return environment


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
    _run(*compose, "config", "--quiet", environment=environment)
    _run(
        *compose,
        "--profile",
        "verify",
        "build",
        environment=environment,
        capture=False,
    )
    _run(
        *compose,
        "up",
        "-d",
        "--wait",
        "source-db",
        "restore-db",
        "source-storage",
        "backup-storage",
        "restore-storage",
        environment=environment,
        capture=False,
    )


def _current_restore(root: Path) -> dict[str, object]:
    project = "smc-infra2b-local-current-" + secrets.token_hex(4)
    compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
    environment = _environment(root, expected_revision=CURRENT_REVISION)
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
            raise RuntimeError("current INFRA-2B backup metadata is not 0077")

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
                "0076/0077 contradiction did not fail at backup metadata"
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
                "historical synthetic record changed during 0076 -> 0077 migration"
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
