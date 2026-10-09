#!/usr/bin/env python3
"""Create a durable full-bucket P7.13 checkpoint from the local pre-production state."""

# ruff: noqa: S603, S607 - fixed Docker/Git commands; no shell interpolation

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import stat
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_ROOT = Path.home() / "Backups" / "oma-verstas" / "current-full-corpus"
BACKUP_IMAGE = "scale-model-collection-backup:freshness"


class FreshnessError(RuntimeError):
    """The local freshness checkpoint could not be proven complete."""


def _run(
    *arguments: str,
    capture: bool = True,
    surfaced_error_prefix: str | None = None,
) -> str:
    result = subprocess.run(
        arguments,
        cwd=ROOT,
        text=True,
        capture_output=capture,
        check=False,
        timeout=14400,
    )
    if result.returncode:
        if surfaced_error_prefix:
            detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else ""
            if detail.startswith(surfaced_error_prefix):
                raise FreshnessError(detail[:512])
        raise FreshnessError(f"{Path(arguments[0]).name} failed at {arguments[-1]}")
    return result.stdout


def _container_environment(container: str) -> dict[str, str]:
    raw = _run("docker", "inspect", container, "--format", "{{json .Config.Env}}")
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FreshnessError("container environment could not be inspected") from exc
    if not isinstance(values, list):
        raise FreshnessError("container environment has an invalid shape")
    environment: dict[str, str] = {}
    for item in values:
        if isinstance(item, str) and "=" in item:
            name, value = item.split("=", 1)
            environment[name] = value
    return environment


def _required(values: dict[str, str], name: str) -> str:
    value = values.get(name, "")
    if not value:
        raise FreshnessError(f"required local container setting is missing: {name}")
    return value


def _write_secret(root: Path, name: str, value: str) -> Path:
    path = root / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(value, output, sort_keys=True, separators=(",", ":"))
        output.write("\n")


def _write_checksums(checkpoint: Path) -> None:
    paths = sorted(
        path for path in checkpoint.rglob("*") if path.is_file() and path.name != "CHECKSUMS.sha256"
    )
    checksum_path = checkpoint / "CHECKSUMS.sha256"
    descriptor = os.open(checksum_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        for path in paths:
            output.write(f"{_sha256(path)}  {path.relative_to(checkpoint)}\n")


def _assert_protected_tree(checkpoint: Path) -> None:
    for path in checkpoint.rglob("*"):
        mode = stat.S_IMODE(path.stat().st_mode)
        if path.is_dir() and mode & 0o077:
            raise FreshnessError("checkpoint directory permissions are too broad")
        if path.is_file() and mode & 0o077:
            raise FreshnessError("checkpoint file permissions are too broad")


def _protect_tree(checkpoint: Path) -> None:
    for path in checkpoint.rglob("*"):
        path.chmod(0o700 if path.is_dir() else 0o600)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--expected-object-count", type=int, required=True)
    parser.add_argument("--expected-object-bytes", type=int, required=True)
    parser.add_argument("--expected-catalogue-items", type=int, required=True)
    parser.add_argument("--expected-alembic-revision", required=True)
    parser.add_argument("--postgres-container", default="scale-model-collection-postgres-1")
    parser.add_argument("--garage-container", default="scale-model-collection-garage-1")
    parser.add_argument("--network", default="scale-model-collection_application")
    arguments = parser.parse_args()
    try:
        output_root = arguments.output_root.expanduser().resolve()
        output_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        output_root.chmod(0o700)
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        checkpoint = output_root / f"checkpoint-{timestamp}"
        checkpoint.mkdir(mode=0o700)
        repository = checkpoint / "repository"
        state = checkpoint / "state"
        evidence = checkpoint / "evidence"
        secret_root = checkpoint / "secrets"
        for path in (repository, state, evidence, secret_root):
            path.mkdir(mode=0o700)

        database = _container_environment(arguments.postgres_container)
        storage = _container_environment(arguments.garage_container)
        application_commit = _run("git", "rev-parse", "HEAD").strip()
        _write_secret(secret_root, "restic-password", secrets.token_urlsafe(48))

        print(json.dumps({"event": "freshness-checkpoint", "stage": "image-build"}), flush=True)
        _run(
            "docker",
            "build",
            "--file",
            "infra/backup/Dockerfile",
            "--tag",
            BACKUP_IMAGE,
            ".",
            capture=False,
        )
        with tempfile.TemporaryDirectory(prefix="infra2-freshness-", dir=output_root) as temporary:
            temporary_root = Path(temporary)
            temporary_root.chmod(0o700)
            database_password = _write_secret(
                temporary_root, "database-password", _required(database, "POSTGRES_PASSWORD")
            )
            source_access = _write_secret(
                temporary_root,
                "source-access",
                _required(storage, "GARAGE_DEFAULT_ACCESS_KEY"),
            )
            source_secret = _write_secret(
                temporary_root,
                "source-secret",
                _required(storage, "GARAGE_DEFAULT_SECRET_KEY"),
            )
            dummy_access = _write_secret(temporary_root, "dummy-access", "local-repository")
            dummy_secret = _write_secret(temporary_root, "dummy-secret", secrets.token_urlsafe(32))
            work_volume = "smc-infra2-freshness-" + secrets.token_hex(8)
            _run("docker", "volume", "create", work_volume)
            _run(
                "docker",
                "run",
                "--rm",
                "--volume",
                f"{work_volume}:/work",
                "--entrypoint",
                "chown",
                BACKUP_IMAGE,
                f"{os.getuid()}:{os.getgid()}",
                "/work",
            )
            _run(
                "docker",
                "run",
                "--rm",
                "--volume",
                f"{work_volume}:/work",
                "--entrypoint",
                "chmod",
                BACKUP_IMAGE,
                "700",
                "/work",
            )
            environment = {
                "SMC_DB_HOST": "postgres",
                "SMC_DB_PORT": "5432",
                "SMC_DB_NAME": _required(database, "POSTGRES_DB"),
                "SMC_DB_USER": _required(database, "POSTGRES_USER"),
                "SMC_DB_MIGRATION_PASSWORD_FILE": "/run/secrets/database-password",
                "SMC_S3_ENDPOINT_URL": "http://garage:3900",
                "SMC_S3_REGION": "garage",
                "SMC_S3_BUCKET": _required(storage, "GARAGE_DEFAULT_BUCKET"),
                "SMC_S3_ACCESS_KEY_FILE": "/run/secrets/source-access",
                "SMC_S3_SECRET_KEY_FILE": "/run/secrets/source-secret",
                "SMC_BACKUP_REPOSITORY": "/checkpoint/repository",
                "SMC_BACKUP_PASSWORD_FILE": "/checkpoint/secrets/restic-password",
                "SMC_BACKUP_S3_REGION": "local",
                "SMC_BACKUP_S3_ACCESS_KEY_FILE": "/run/secrets/dummy-access",
                "SMC_BACKUP_S3_SECRET_KEY_FILE": "/run/secrets/dummy-secret",
                "SMC_BACKUP_WORK_ROOT": "/work",
                "SMC_BACKUP_LOCK_FILE": "/checkpoint/state/backup.lock",
                "SMC_BACKUP_STATUS_FILE": "/checkpoint/state/latest.json",
                "SMC_BACKUP_COMMAND_TIMEOUT_SECONDS": "14400",
                "SMC_APPLICATION_COMMIT": application_commit,
                "SMC_BACKUP_OBJECT_SCOPE": "full_bucket",
                "SMC_BACKUP_SURFACE_TOOL_ERRORS": "1",
                "RESTIC_CACHE_DIR": "/work/restic-cache",
            }
            command = [
                "docker",
                "run",
                "--rm",
                "--user",
                f"{os.getuid()}:{os.getgid()}",
                "--network",
                arguments.network,
                "--volume",
                f"{checkpoint}:/checkpoint",
                "--volume",
                f"{work_volume}:/work",
                "--volume",
                f"{database_password}:/run/secrets/database-password:ro",
                "--volume",
                f"{source_access}:/run/secrets/source-access:ro",
                "--volume",
                f"{source_secret}:/run/secrets/source-secret:ro",
                "--volume",
                f"{dummy_access}:/run/secrets/dummy-access:ro",
                "--volume",
                f"{dummy_secret}:/run/secrets/dummy-secret:ro",
            ]
            for name, value in environment.items():
                command.extend(("--env", f"{name}={value}"))
            command.extend((BACKUP_IMAGE, "backup"))
            print(
                json.dumps({"event": "freshness-checkpoint", "stage": "full-bucket-backup"}),
                flush=True,
            )
            try:
                result = json.loads(
                    _run(*command, surfaced_error_prefix="backup operation failed:")
                    .strip()
                    .splitlines()[-1]
                )
            finally:
                subprocess.run(
                    ("docker", "volume", "rm", work_volume),
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=300,
                )

        if result.get("status") != "verified" or result.get("object_scope") != "full_bucket":
            raise FreshnessError("full-bucket backup did not return verified status")
        if result.get("object_count") != arguments.expected_object_count:
            raise FreshnessError("full-bucket backup object count does not match expectation")
        if result.get("object_bytes") != arguments.expected_object_bytes:
            raise FreshnessError("full-bucket backup byte count does not match expectation")
        if result.get("alembic_revision") != arguments.expected_alembic_revision:
            raise FreshnessError("backup database revision does not match expectation")
        counts = result.get("database_counts")
        if (
            not isinstance(counts, dict)
            or counts.get("catalogue_items") != arguments.expected_catalogue_items
        ):
            raise FreshnessError("backup CatalogueItem count does not match expectation")

        _atomic_json(
            evidence / "freshness-backup.json",
            {
                **result,
                "checkpoint": str(checkpoint),
                "exclusions": [],
                "source_database_container": arguments.postgres_container,
                "source_object_container": arguments.garage_container,
            },
        )
        _protect_tree(checkpoint)
        _write_checksums(checkpoint)
        _assert_protected_tree(checkpoint)
        print(
            json.dumps(
                {
                    "status": "verified",
                    "checkpoint": str(checkpoint),
                    "backup_id": result["backup_id"],
                    "source_snapshot_id": result["snapshot_id"],
                    "object_scope": result["object_scope"],
                    "object_count": result["object_count"],
                    "object_bytes": result["object_bytes"],
                    "alembic_revision": result["alembic_revision"],
                    "application_commit": application_commit,
                    "exclusions": [],
                },
                sort_keys=True,
            )
        )
        return 0
    except (FreshnessError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"INFRA-2 freshness checkpoint failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
