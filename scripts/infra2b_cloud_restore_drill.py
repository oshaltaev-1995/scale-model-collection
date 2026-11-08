#!/usr/bin/env python3
"""Run the bounded real Cloud.ru P7.13 import and isolated restore drill."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "compose.backup-test.yaml"
sys.path.insert(0, str(ROOT))

from scripts.infra2b_restore_contract import require_restored_revision
from scripts.operational_schema_head import (
    EXPECTED_RELEASE_SCHEMA_HEAD,
    require_expected_repository_head,
)

CURRENT_REVISION = EXPECTED_RELEASE_SCHEMA_HEAD
HISTORICAL_REVISION = "20261004_0041"
DEFAULT_EVIDENCE = Path("/var/lib/omaverstas/backup-activation/evidence")
CONFIG = Path("/etc/omaverstas/backup.env")


class DrillError(RuntimeError):
    """Safe operator-facing restore-drill failure."""


def _progress(stage: str, status: str = "started") -> None:
    """Emit a secret-free, line-buffered operator progress event."""
    print(
        json.dumps(
            {
                "event": "infra2b-restore-drill-progress",
                "stage": stage,
                "status": status,
                "timestamp": datetime.now(UTC).isoformat(),
            },
            sort_keys=True,
        ),
        flush=True,
    )


def _run(
    *arguments: str,
    environment: dict[str, str],
    expected_failure: bool = False,
    capture: bool = True,
    input_text: str | None = None,
    surfaced_error_prefix: str | None = None,
    cwd: Path = ROOT,
) -> str:
    result = subprocess.run(
        arguments,
        cwd=cwd,
        env=environment,
        text=True,
        input=input_text,
        capture_output=capture,
        check=False,
        timeout=14400,
    )
    if expected_failure:
        if result.returncode == 0:
            raise DrillError("an operation expected to fail succeeded")
        return "expected-failure"
    if result.returncode:
        if surfaced_error_prefix:
            detail = (
                result.stderr.strip().splitlines()[-1] if result.stderr.strip() else ""
            )
            if detail.startswith(surfaced_error_prefix):
                raise DrillError(detail[:512])
        raise DrillError(f"{Path(arguments[0]).name} failed at {arguments[-1]}")
    return result.stdout


def _load_config() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in CONFIG.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                name, separator, value = line.partition("=")
                if not separator or not name or not value or name in values:
                    raise DrillError("backup configuration is invalid")
                values[name] = value
    except OSError as exc:
        raise DrillError("backup configuration is unavailable") from exc
    required = {
        "SMC_BACKUP_REPOSITORY",
        "SMC_BACKUP_S3_REGION",
        "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE",
        "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE",
        "SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE",
    }
    if required - values.keys():
        raise DrillError("backup configuration is incomplete")
    return values


def _write_secret(root: Path, name: str, value: str) -> Path:
    path = root / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")
    return path


def _json_output(output: str) -> dict[str, Any]:
    try:
        value = json.loads(output.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise DrillError("operator tool did not return valid evidence") from exc
    if not isinstance(value, dict):
        raise DrillError("operator tool evidence has an invalid shape")
    return dict(value)


def _json_list_output(output: str) -> list[dict[str, Any]]:
    try:
        value = json.loads(output.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise DrillError("operator tool did not return valid evidence") from exc
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise DrillError("operator tool evidence has an invalid shape")
    return [dict(item) for item in value]


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_suffix(".partial")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _verify_checkpoint(checkpoint: Path) -> None:
    expected = checkpoint / "CHECKSUMS.sha256"
    if not expected.is_file() or not (checkpoint / "repository").is_dir():
        raise DrillError("checkpoint structure is incomplete")
    _run(
        "sha256sum",
        "--check",
        "--quiet",
        str(expected),
        environment=os.environ.copy(),
        cwd=checkpoint,
    )


def main() -> int:
    try:
        require_expected_repository_head(ROOT / "backend")
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--source-snapshot")
    parser.add_argument("--existing-cloud-snapshot")
    parser.add_argument("--application-commit", required=True)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--evidence-name", default="infra2b-restore-drill.json")
    parser.add_argument("--source-revision", default=HISTORICAL_REVISION)
    parser.add_argument("--required-object-scope")
    parser.add_argument("--expected-object-count", type=int)
    parser.add_argument("--expected-object-bytes", type=int)
    parser.add_argument("--expected-collection-item-id")
    parser.add_argument("--preserved-snapshot", action="append", default=[])
    arguments = parser.parse_args()
    if os.geteuid() != 0:
        print("run through sudo on omaverstas-prod", file=sys.stderr)
        return 2
    if re.fullmatch(r"[0-9a-f]{40}", arguments.application_commit) is None:
        print("application commit must be one full lowercase Git SHA", file=sys.stderr)
        return 2
    if Path(arguments.evidence_name).name != arguments.evidence_name:
        print("evidence name must be one filename", file=sys.stderr)
        return 2
    checkpoint_source = (
        arguments.checkpoint is not None or arguments.source_snapshot is not None
    )
    cloud_source = arguments.existing_cloud_snapshot is not None
    if checkpoint_source == cloud_source or (
        checkpoint_source
        and (arguments.checkpoint is None or arguments.source_snapshot is None)
    ):
        print(
            "provide either --checkpoint with --source-snapshot, or --existing-cloud-snapshot",
            file=sys.stderr,
        )
        return 2
    selected_snapshot = arguments.existing_cloud_snapshot or arguments.source_snapshot
    if (
        selected_snapshot is None
        or re.fullmatch(r"[0-9a-f]{64}", selected_snapshot) is None
    ):
        print("snapshot must be one full lowercase restic snapshot ID", file=sys.stderr)
        return 2
    expected_item_id: str | None = None
    if arguments.expected_collection_item_id is not None:
        try:
            expected_item_id = str(UUID(arguments.expected_collection_item_id))
        except ValueError:
            print(
                "expected collection item ID must be one canonical UUID",
                file=sys.stderr,
            )
            return 2
        if expected_item_id != arguments.expected_collection_item_id:
            print(
                "expected collection item ID must be one canonical UUID",
                file=sys.stderr,
            )
            return 2
    started = time.monotonic()
    project = "smc-infra2b-" + secrets.token_hex(4)
    compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
    work_root = arguments.evidence.parent / "work"
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    environment = os.environ.copy()
    try:
        if arguments.checkpoint is not None:
            _progress("checkpoint-checksums")
            _verify_checkpoint(arguments.checkpoint)
            _progress("checkpoint-checksums", "verified")
        config = _load_config()
        with tempfile.TemporaryDirectory(
            prefix="credentials-", dir=work_root
        ) as temporary:
            secret_root = Path(temporary)
            secret_root.chmod(0o700)
            environment.update(
                P713_DB_PASSWORD_FILE=str(
                    _write_secret(secret_root, "db-password", "p713-test-password")
                ),
                P713_SOURCE_ACCESS_KEY_FILE=str(
                    _write_secret(
                        secret_root, "source-access", "isolated-unused-source"
                    )
                ),
                P713_SOURCE_SECRET_KEY_FILE=str(
                    _write_secret(
                        secret_root, "source-secret", "isolated-unused-source-secret"
                    )
                ),
                P713_BACKUP_PASSWORD_FILE=config[
                    "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE"
                ],
                P713_BACKUP_ACCESS_KEY_FILE=config[
                    "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE"
                ],
                P713_BACKUP_SECRET_KEY_FILE=config[
                    "SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE"
                ],
                P713_RESTORE_ACCESS_KEY_FILE=str(
                    _write_secret(
                        secret_root,
                        "restore-access",
                        "GKrestore1234567890abcdef123456789",
                    )
                ),
                P713_RESTORE_SECRET_KEY_FILE=str(
                    _write_secret(secret_root, "restore-secret", "3" * 64)
                ),
                P713_BACKUP_REPOSITORY=config["SMC_BACKUP_REPOSITORY"],
                P713_BACKUP_S3_REGION=config["SMC_BACKUP_S3_REGION"],
                P713_EXPECTED_ALEMBIC_REVISION=arguments.source_revision,
                SMC_APPLICATION_COMMIT=arguments.application_commit,
            )
            _progress("compose-contract")
            _run(*compose, "config", "--quiet", environment=environment)
            _progress("compose-contract", "verified")
            _progress("images")
            _run(
                *compose,
                "--profile",
                "verify",
                "build",
                environment=environment,
                capture=False,
            )
            _progress("images", "built")
            destination_helper = ROOT / "scripts" / "infra2b_backup_destination.py"
            helper = (
                "docker",
                "run",
                "--rm",
                "-v",
                "/etc/omaverstas:/etc/omaverstas:ro",
                "-v",
                f"{destination_helper}:/opt/infra2b_backup_destination.py:ro",
                "--entrypoint",
                "/opt/backup-venv/bin/python",
                "scale-model-collection-backup:test",
                "/opt/infra2b_backup_destination.py",
            )
            _progress("cloud-destination-smoke")
            cloud_smoke = _json_output(
                _run(
                    *helper,
                    "smoke",
                    environment=environment,
                    surfaced_error_prefix="INFRA-2B backup destination operation failed:",
                )
            )
            _progress("cloud-destination-smoke", "verified")
            _progress("isolated-restore-services")
            _run(
                *compose,
                "up",
                "-d",
                "--wait",
                "restore-db",
                "restore-storage",
                environment=environment,
                capture=False,
            )
            _progress("isolated-restore-services", "ready")
            if arguments.checkpoint is not None:
                _progress("snapshot-import")
                imported = _json_output(
                    _run(
                        *compose,
                        "--profile",
                        "verify",
                        "run",
                        "--rm",
                        "--no-deps",
                        "-v",
                        f"{arguments.checkpoint}:/checkpoint:ro",
                        "backup-tool",
                        "import-snapshot",
                        "--source-repository",
                        "/checkpoint/repository",
                        "--source-password-file",
                        "/checkpoint/secrets/restic-password",
                        "--snapshot",
                        selected_snapshot,
                        environment=environment,
                        surfaced_error_prefix="backup operation failed:",
                    )
                )
                _progress("snapshot-import", "verified")
            else:
                imported = {
                    "snapshot_id": selected_snapshot,
                    "status": "existing-cloud-snapshot",
                }
            _progress("snapshot-preservation")
            cloud_snapshots = _json_list_output(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--no-deps",
                    "backup-tool",
                    "snapshots",
                    environment=environment,
                )
            )
            cloud_snapshot_ids = {
                str(item["id"])
                for item in cloud_snapshots
                if isinstance(item.get("id"), str)
            }
            required_snapshot_ids = {
                str(imported["snapshot_id"]),
                *arguments.preserved_snapshot,
            }
            if required_snapshot_ids - cloud_snapshot_ids:
                raise DrillError("required Cloud snapshot preservation check failed")
            _progress("snapshot-preservation", "verified")
            wrong = _write_secret(
                secret_root, "wrong-password", "wrong-" + secrets.token_hex(24)
            )
            wrong_environment = environment | {"P713_BACKUP_PASSWORD_FILE": str(wrong)}
            _progress("wrong-key-rejection")
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--no-deps",
                "backup-tool",
                "repository-check",
                environment=wrong_environment,
                expected_failure=True,
            )
            _progress("wrong-key-rejection", "verified")
            _progress("independent-restore")
            restored = _json_output(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--no-deps",
                    "backup-tool",
                    "restore",
                    "--snapshot",
                    str(imported["snapshot_id"]),
                    environment=environment,
                )
            )
            if (
                arguments.required_object_scope is not None
                and restored.get("object_scope") != arguments.required_object_scope
            ):
                raise DrillError(
                    "restored object scope does not match the required scope"
                )
            if (
                arguments.expected_object_count is not None
                and restored.get("object_count") != arguments.expected_object_count
            ):
                raise DrillError(
                    "restored object count does not match the required count"
                )
            if (
                arguments.expected_object_bytes is not None
                and restored.get("object_bytes") != arguments.expected_object_bytes
            ):
                raise DrillError(
                    "restored object bytes do not match the required total"
                )
            _progress("independent-restore", "verified")
            _progress("pre-migration-revision")
            restored_revision_rows = _run(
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
                "SELECT version_num FROM alembic_version ORDER BY version_num",
                environment=environment,
            ).splitlines()
            try:
                require_restored_revision(
                    expected_source_revision=arguments.source_revision,
                    backup_metadata_revision=restored.get("alembic_revision"),
                    database_revisions=restored_revision_rows,
                )
            except RuntimeError as error:
                raise DrillError(str(error)) from error
            _progress("pre-migration-revision", "verified")
            _progress("schema-migration")
            _run(
                *compose,
                "--profile",
                "restore",
                "run",
                "--rm",
                "migrate-restore",
                environment=environment,
            )
            revision = _run(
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
                "SELECT version_num FROM alembic_version",
                environment=environment,
            ).strip()
            if revision != CURRENT_REVISION:
                raise DrillError("restored database did not reach current schema")
            sentinel_present: bool | None = None
            if expected_item_id is not None:
                sentinel_count = _run(
                    *compose,
                    "exec",
                    "-T",
                    "restore-db",
                    "psql",
                    "-U",
                    "smc_migration",
                    "-d",
                    "smc_p713_restore_test",
                    "-v",
                    f"expected_item_id={expected_item_id}",
                    "-At",
                    "-f",
                    "-",
                    environment=environment,
                    input_text=(
                        "SELECT count(*) FROM collection_items "
                        "WHERE id = :'expected_item_id'::uuid;\n"
                    ),
                ).strip()
                sentinel_present = sentinel_count == "1"
                if not sentinel_present:
                    raise DrillError(
                        "expected restored collection item sentinel is absent"
                    )
            _progress("schema-migration", "verified")
            _progress("application-smoke")
            _run(
                *compose,
                "--profile",
                "restore",
                "up",
                "-d",
                "--wait",
                "restore-backend",
                "restore-worker",
                environment=environment,
                capture=False,
            )
            worker = _run(
                *compose,
                "--profile",
                "restore",
                "exec",
                "-T",
                "restore-worker",
                "uv",
                "run",
                "--no-sync",
                "python",
                "-m",
                "scale_model_collection.worker_ops",
                "health",
                environment=environment,
            )
            if '"status": "available"' not in worker.lower():
                raise DrillError("restored worker health check failed")
            _progress("application-smoke", "verified")
            _progress("retention-dry-run")
            retention = _json_output(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--no-deps",
                    "backup-tool",
                    "retention-check",
                    environment=environment,
                )
            )
            _progress("retention-dry-run", "verified")
            _progress("corruption-detection")
            corruption = _json_output(
                _run(
                    *helper,
                    "corruption-smoke",
                    environment=environment,
                    surfaced_error_prefix="INFRA-2B backup destination operation failed:",
                )
            )
            _progress("corruption-detection", "verified")
            evidence = {
                "status": "verified",
                "snapshot_source": (
                    "checkpoint_import"
                    if arguments.checkpoint is not None
                    else "cloud_repository"
                ),
                "cloud_smoke": cloud_smoke,
                "import": imported,
                "preserved_snapshot_ids": sorted(required_snapshot_ids),
                "cloud_snapshot_count": len(cloud_snapshot_ids),
                "wrong_key_rejected": True,
                "restore": restored,
                "current_alembic_revision": revision,
                "expected_collection_item_present": sentinel_present,
                "backend_ready": True,
                "worker_available": True,
                "retention": retention,
                "corruption": corruption,
                "duration_seconds": round(time.monotonic() - started, 3),
                "source_dependencies_during_restore": [],
            }
            _atomic_json(arguments.evidence / arguments.evidence_name, evidence)
            print(json.dumps(evidence, sort_keys=True))
            return 0
    except (DrillError, OSError, ValueError) as exc:
        print(f"INFRA-2B restore drill failed: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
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
        except DrillError:
            pass
        except subprocess.SubprocessError:
            pass
        shutil.rmtree(work_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
