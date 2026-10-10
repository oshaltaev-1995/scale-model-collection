#!/usr/bin/env python3
"""Run the isolated journal-backed erase, restore, quarantine and replay drill."""

# ruff: noqa: S603 - fixed Docker commands with generated isolated identifiers

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
JOURNAL_ENV = Path("/etc/omaverstas/erasure-journal.env")
EXPECTED_JOURNAL_KEYS = {
    "SMC_ERASURE_JOURNAL_ENDPOINT_URL",
    "SMC_ERASURE_JOURNAL_REGION",
    "SMC_ERASURE_JOURNAL_BUCKET",
    "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE",
    "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE",
    "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE",
    "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_ID",
    "SMC_ERASURE_JOURNAL_RETENTION_DAYS",
    "SMC_PRIVACY_STATE_DIR",
}


class DrillError(RuntimeError):
    """The isolated release-closure drill failed safely."""


DRILL_CLEANUP_ERRORS = (DrillError, subprocess.TimeoutExpired)


def _run(
    command: list[str],
    *,
    environment: dict[str, str],
    input_bytes: bytes | None = None,
    timeout: int = 900,
) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        input=input_bytes,
        capture_output=True,
        check=False,
        timeout=timeout,
    )
    if result.returncode:
        diagnostic = result.stderr.decode("utf-8", errors="replace").strip().splitlines()[-8:]
        raise DrillError(
            f"{Path(command[0]).name} failed at {command[-1]}: " + " | ".join(diagnostic)[:1200]
        )
    return result


def _json_result(result: subprocess.CompletedProcess[bytes]) -> dict[str, Any]:
    try:
        value = json.loads(result.stdout.decode("utf-8").strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise DrillError("drill command did not return bounded JSON") from exc
    if not isinstance(value, dict):
        raise DrillError("drill command returned an invalid result")
    return value


def _read_journal_environment() -> dict[str, str]:
    try:
        lines = JOURNAL_ENV.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise DrillError("journal environment is unavailable") from exc
    values: dict[str, str] = {}
    for line in lines:
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if separator != "=" or name not in EXPECTED_JOURNAL_KEYS or not value:
            raise DrillError("journal environment contains an unexpected entry")
        values[name] = value
    required = EXPECTED_JOURNAL_KEYS - {"SMC_PRIVACY_STATE_DIR"}
    if not required.issubset(values):
        raise DrillError("journal environment is incomplete")
    return values


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--application-commit", required=True)
    arguments = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("run through sudo on the production host")
    if re.fullmatch(r"[0-9a-f]{40}", arguments.application_commit) is None:
        raise SystemExit("--application-commit must be one exact lowercase Git SHA")
    journal = _read_journal_environment()
    token = secrets.token_hex(4)
    project = f"smc-release-closure-{token}"
    database = f"smc_release_closure_{token}_test"
    bucket = f"smc-release-closure-{token}-test"
    environment = {name: value for name, value in os.environ.items() if not name.startswith("SMC_")}
    environment.update(
        {
            "SMC_AUTOMATION_POSTGRES_DB": database,
            "SMC_AUTOMATION_S3_BUCKET": bucket,
        }
    )
    started = time.monotonic()
    operation_id = uuid4()
    with tempfile.TemporaryDirectory(prefix="omaverstas-release-closure-") as temporary:
        work = Path(temporary)
        work.chmod(0o700)
        override = work / "drill.override.yaml"
        override.write_text(
            "services:\n"
            "  postgres:\n"
            "    ports: !reset []\n"
            "  garage:\n"
            "    ports: !reset []\n"
            "  backend:\n"
            "    ports: !reset []\n",
            encoding="utf-8",
        )
        compose = [
            "docker",
            "compose",
            "--project-name",
            project,
            "--file",
            str(ROOT / "compose.automation.yaml"),
            "--file",
            str(override),
        ]

        def compose_run(
            *arguments_: str,
            journal_access: bool = False,
            extra_environment: dict[str, str] | None = None,
        ) -> list[str]:
            command = [*compose, "run", "--rm"]
            if journal_access:
                secret_names = (
                    "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE",
                    "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE",
                    "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE",
                )
                for name in secret_names:
                    host_path = Path(journal[name])
                    if not host_path.is_absolute() or host_path.is_symlink():
                        raise DrillError("journal secret path is not an approved regular file")
                    metadata = host_path.stat()
                    if not host_path.is_file() or metadata.st_uid != 0 or metadata.st_mode & 0o077:
                        raise DrillError("journal secret has unsafe owner or permissions")
                    command.extend(("--volume", f"{host_path}:{host_path}:ro"))
                for name, value in sorted(journal.items()):
                    if name != "SMC_PRIVACY_STATE_DIR":
                        command.extend(("--env", f"{name}={value}"))
            for name, value in sorted((extra_environment or {}).items()):
                command.extend(("--env", f"{name}={value}"))
            command.extend(("--volume", f"{work}:/drill", "backend", *arguments_))
            return command

        try:
            _run(
                [*compose, "up", "--detach", "--wait", "postgres", "garage"],
                environment=environment,
            )
            _run([*compose, "build", "backend"], environment=environment)
            _run(
                compose_run("uv", "run", "alembic", "upgrade", "head"),
                environment=environment,
            )
            seeded = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.release_closure_fixture",
                        "seed",
                    ),
                    environment=environment,
                )
            )
            target_id = str(seeded["target_user_id"])
            survivor_id = str(seeded["survivor_user_id"])
            object_key = str(seeded["private_object_key"])
            dump = _run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "postgres",
                    "pg_dump",
                    "--format=custom",
                    "--username=smc_test",
                    f"--dbname={database}",
                ],
                environment=environment,
            ).stdout
            if len(dump) < 1024:
                raise DrillError("pre-erasure database backup is unexpectedly small")

            erased = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.account_erasure",
                        "--user-id",
                        target_id,
                        "--confirm",
                        f"ERASE:{target_id}",
                        "--operator",
                        "release-closure-drill",
                        "--reason",
                        "synthetic disaster restore drill",
                        "--operation-id",
                        str(operation_id),
                        journal_access=True,
                    ),
                    environment=environment,
                )
            )
            live_verified = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.release_closure_fixture",
                        "verify-erased",
                        "--target-user-id",
                        target_id,
                        "--survivor-user-id",
                        survivor_id,
                        "--object-key",
                        object_key,
                    ),
                    environment=environment,
                )
            )
            provider = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.privacy_recovery",
                        "journal-verify",
                        "--operation-id",
                        str(operation_id),
                        journal_access=True,
                    ),
                    environment=environment,
                )
            )

            # Quarantine is entered before any pre-erasure state is restored.
            # The isolated services have no published ports, but this preserves
            # the exact production recovery ordering as a tested invariant.
            _run(
                compose_run(
                    "uv",
                    "run",
                    "python",
                    "-m",
                    "scale_model_collection.privacy_recovery",
                    "--marker",
                    "/drill/active",
                    "enter",
                ),
                environment=environment,
            )
            _run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "postgres",
                    "dropdb",
                    "--force",
                    "--username=smc_test",
                    database,
                ],
                environment=environment,
            )
            _run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "postgres",
                    "createdb",
                    "--username=smc_test",
                    database,
                ],
                environment=environment,
            )
            _run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "postgres",
                    "pg_restore",
                    "--exit-on-error",
                    "--username=smc_test",
                    f"--dbname={database}",
                ],
                environment=environment,
                input_bytes=dump,
            )
            _run(
                compose_run(
                    "uv",
                    "run",
                    "python",
                    "-m",
                    "scale_model_collection.release_closure_fixture",
                    "restore-object",
                    "--target-user-id",
                    target_id,
                    "--object-key",
                    object_key,
                ),
                environment=environment,
            )
            quarantine_probe = (
                "import asyncio\n"
                "from httpx import ASGITransport, AsyncClient\n"
                "from scale_model_collection.config import get_settings\n"
                "from scale_model_collection.factory import create_app\n"
                "\n"
                "async def p():\n"
                " app=create_app(get_settings());\n"
                " async with AsyncClient(transport=ASGITransport(app=app),base_url='http://x') as c:\n"
                "  a=await c.get('/health/live'); b=await c.get('/health/ready');\n"
                "  assert a.status_code==200 and b.status_code==503;\n"
                "  print('privacy-quarantine-http-verified')\n"
                "asyncio.run(p())"
            )
            probe = _run(
                compose_run(
                    "uv",
                    "run",
                    "python",
                    "-c",
                    quarantine_probe,
                    extra_environment={"SMC_PRIVACY_QUARANTINE_MARKER": "/drill/active"},
                ),
                environment=environment,
            ).stdout
            if b"privacy-quarantine-http-verified" not in probe:
                raise DrillError("privacy quarantine HTTP probe did not complete")
            reconciliation = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.privacy_recovery",
                        "--marker",
                        "/drill/active",
                        "reconcile",
                        "--evidence",
                        "/drill/reconciliation.json",
                        journal_access=True,
                    ),
                    environment=environment,
                )
            )
            if not (work / "active").exists():
                raise DrillError("privacy quarantine released before explicit operator gate")
            restored_verified = _json_result(
                _run(
                    compose_run(
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "scale_model_collection.release_closure_fixture",
                        "verify-erased",
                        "--target-user-id",
                        target_id,
                        "--survivor-user-id",
                        survivor_id,
                        "--object-key",
                        object_key,
                    ),
                    environment=environment,
                )
            )
            _run(
                compose_run(
                    "uv",
                    "run",
                    "python",
                    "-m",
                    "scale_model_collection.privacy_recovery",
                    "--marker",
                    "/drill/active",
                    "release",
                    "--evidence",
                    "/drill/reconciliation.json",
                    journal_access=True,
                ),
                environment=environment,
            )
            if (work / "active").exists():
                raise DrillError("privacy quarantine marker survived verified release")
            revision = _run(
                compose_run("uv", "run", "alembic", "current"),
                environment=environment,
            ).stdout.decode("utf-8", errors="replace")
            if "20261010_0051" not in revision:
                raise DrillError("restored database is not at the expected Alembic head")
            result = {
                "status": "verified",
                "application_commit": arguments.application_commit,
                "alembic_revision": "20261010_0051",
                "operation_id": str(operation_id),
                "pre_erasure_backup_bytes": len(dump),
                "journal": provider,
                "live_erasure": live_verified,
                "restore_reconciliation": reconciliation,
                "restored_privacy": restored_verified,
                "quarantine_http": "verified",
                "quarantine_released_only_after_verification": True,
                "duration_seconds": round(time.monotonic() - started, 3),
                "journaled_erasure_result": erased,
            }
            _atomic_json(arguments.evidence, result)
            print(json.dumps(result, sort_keys=True))
            return 0
        except (DrillError, OSError, subprocess.TimeoutExpired) as exc:
            print(f"release-closure erasure restore drill failed: {exc}", file=sys.stderr)
            return 1
        finally:
            try:
                _run(
                    [*compose, "down", "--volumes", "--remove-orphans"],
                    environment=environment,
                    timeout=180,
                )
            except DRILL_CLEANUP_ERRORS:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
