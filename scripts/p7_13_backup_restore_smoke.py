#!/usr/bin/env python3
"""Full isolated P7.13 encrypted backup and restore drill.

Uses three different Garage containers/volumes: source primary storage,
OFF-HOST SIMULATION destination, and empty restore target. Never touches manual data.
"""

# ruff: noqa: S101, S603, S607 - fail-fast assertions and fixed isolated Docker commands

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = "compose.backup-test.yaml"
CURRENT_REVISION = "20261023_0061"


def _alembic_head() -> str:
    revisions: dict[str, str | None] = {}
    for path in sorted((ROOT / "backend" / "alembic" / "versions").glob("*.py")):
        revision: str | None = None
        down_revision: str | None = None
        for node in ast.parse(path.read_text(encoding="utf-8"), filename=str(path)).body:
            name: str | None = None
            value: ast.expr | None = None
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                name, value = node.target.id, node.value
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name):
                    name, value = target.id, node.value
            if name == "revision" and isinstance(value, ast.Constant):
                revision = value.value if isinstance(value.value, str) else None
            elif name == "down_revision" and isinstance(value, ast.Constant):
                down_revision = value.value if isinstance(value.value, str) else None
        if revision is not None:
            revisions[revision] = down_revision
    heads = set(revisions) - {parent for parent in revisions.values() if parent is not None}
    if len(heads) != 1:
        raise RuntimeError("P7.13 requires exactly one repository Alembic head")
    return heads.pop()


def _validated_current_revision() -> str:
    target = _alembic_head()
    compose = (ROOT / COMPOSE_FILE).read_text(encoding="utf-8")
    anchor = re.search(r'x-current-alembic-revision: &current-alembic-revision "([^"]+)"', compose)
    restore_default = re.search(r"P713_EXPECTED_ALEMBIC_REVISION:-([^}]+)", compose)
    if anchor is None or restore_default is None:
        raise RuntimeError("P7.13 Compose revision contract is missing")
    if (
        CURRENT_REVISION != target
        or anchor.group(1) != target
        or restore_default.group(1) != target
    ):
        raise RuntimeError("P7.13 Compose revision contract does not match Alembic head")
    return target


def _run(
    *arguments: str,
    env: dict[str, str],
    expected_failure: bool = False,
    capture: bool = True,
) -> str:
    result = subprocess.run(
        arguments,
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=capture,
        check=False,
    )
    if expected_failure:
        if result.returncode == 0:
            raise RuntimeError(f"expected failure succeeded: {arguments[-1]}")
        return result.stderr
    if result.returncode:
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        safe = re.sub(
            r"p713-[A-Za-z0-9-]+",
            "[redacted-test-value]",
            " | ".join(detail[-8:]) if detail else "",
        )
        raise RuntimeError(f"P7.13 smoke failed at {arguments[-1]}: {safe}")
    return result.stdout


def _write_secret(root: Path, name: str, value: str) -> Path:
    path = root / name
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")
    return path


def main() -> None:
    started = time.monotonic()
    expected_revision = _validated_current_revision()
    with tempfile.TemporaryDirectory(prefix="smc-p713-") as temporary:
        root = Path(temporary)
        root.chmod(0o700)
        values = {
            "P713_DB_PASSWORD_FILE": ("db", "p713-test-password"),
            "P713_SOURCE_ACCESS_KEY_FILE": (
                "source-id",
                "GKsource1234567890abcdef1234567890a",
            ),
            "P713_SOURCE_SECRET_KEY_FILE": ("source-key", "1" * 64),
            "P713_BACKUP_PASSWORD_FILE": (
                "backup-password",
                "p713-restic-" + secrets.token_urlsafe(32),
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
        for variable, (filename, value) in values.items():
            environment[variable] = str(_write_secret(root, filename, value))
        environment["SMC_APPLICATION_COMMIT"] = _run(
            "git", "rev-parse", "HEAD", env=environment
        ).strip()
        project = "smc-p713-" + secrets.token_hex(4)
        compose = ("docker", "compose", "-p", project, "-f", COMPOSE_FILE)
        try:
            _run(*compose, "config", "--quiet", env=environment)
            _run(*compose, "--profile", "verify", "build", env=environment, capture=False)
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
                env=environment,
                capture=False,
            )
            _run(*compose, "--profile", "verify", "run", "--rm", "migrate-source", env=environment)
            _run(*compose, "--profile", "verify", "run", "--rm", "fixture", env=environment)
            mounted_hashes = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--entrypoint",
                    "python3",
                    "backup-tool",
                    "-c",
                    "import hashlib,json; print(json.dumps([hashlib.sha256(open(p,'rb').read().rstrip(b'\\n')).hexdigest() for p in ['/run/secrets/source_access_key','/run/secrets/source_secret_key']]))",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            expected_hashes = [
                hashlib.sha256(values["P713_SOURCE_ACCESS_KEY_FILE"][1].encode()).hexdigest(),
                hashlib.sha256(values["P713_SOURCE_SECRET_KEY_FILE"][1].encode()).hexdigest(),
            ]
            assert mounted_hashes == expected_hashes
            anonymous_check = (
                "from urllib.request import Request,urlopen; from urllib.error import HTTPError; "
                "tests=[Request('http://backup-storage:3900/p713-backup?list-type=2'),"
                "Request('http://backup-storage:3900/p713-backup/anonymous'),"
                "Request('http://backup-storage:3900/p713-backup/anonymous',data=b'x',method='PUT')]; "
                "statuses=[]; "
                "\nfor request in tests:\n"
                " try: urlopen(request,timeout=3); statuses.append(200)\n"
                " except HTTPError as error: statuses.append(error.code)\n"
                "print(statuses); raise SystemExit(0 if all(s in (401,403,404) for s in statuses) else 1)"
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--entrypoint",
                "python3",
                "backup-tool",
                "-c",
                anonymous_check,
                env=environment,
            )
            print("PASS anonymous backup list/read/write denied", flush=True)

            backup_output = _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "backup",
                env=environment,
            )
            first = json.loads(backup_output.strip().splitlines()[-1])
            assert first["status"] == "verified" and first["object_count"] == 8
            status = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "status",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            assert status["within_rpo"] is True
            repository_inventory = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "--entrypoint",
                    "python3",
                    "backup-tool",
                    "-c",
                    "import boto3,json; from botocore.client import Config; "
                    "c=boto3.client('s3',endpoint_url='http://backup-storage:3900',"
                    "region_name='garage',aws_access_key_id=open('/run/secrets/backup_access_key').read().strip(),"
                    "aws_secret_access_key=open('/run/secrets/backup_secret_key').read().strip(),"
                    "config=Config(signature_version='s3v4',s3={'addressing_style':'path'})); "
                    "pages=list(c.get_paginator('list_objects_v2').paginate(Bucket='p713-backup')); "
                    "print(json.dumps({'objects':sum(p.get('KeyCount',0) for p in pages),"
                    "'bytes':sum(x['Size'] for p in pages for x in p.get('Contents',[]))}))",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            assert repository_inventory["objects"] > 0 and repository_inventory["bytes"] > 0
            print(
                "PASS encrypted backup and freshness status "
                f"({first['duration_seconds']}s, DB {first['database_bytes']} bytes, "
                f"objects {first['object_count']}/{first['object_bytes']} bytes, "
                f"encrypted repository {repository_inventory['objects']}/"
                f"{repository_inventory['bytes']} bytes)",
                flush=True,
            )

            wrong = _write_secret(
                root, "wrong-password", "definitely-wrong-" + secrets.token_hex(12)
            )
            wrong_environment = environment | {"P713_BACKUP_PASSWORD_FILE": str(wrong)}
            error = _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "restore",
                env=wrong_environment,
                expected_failure=True,
            )
            assert "backup operation failed" in error
            print("PASS wrong encryption key fails safely", flush=True)

            restored = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "restore",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            assert restored["status"] == "restored" and restored["object_count"] == 8
            _run(
                *compose,
                "--profile",
                "restore",
                "up",
                "-d",
                "--wait",
                "restore-backend",
                "restore-worker",
                env=environment,
                capture=False,
            )
            _run(*compose, "--profile", "verify", "run", "--rm", "restore-smoke", env=environment)
            worker_health = _run(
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
                env=environment,
            )
            assert '"status": "available"' in worker_health.lower()
            print(
                "PASS empty-target restore, DB/media reconciliation, app/worker smoke; "
                f"fixture RTO DB {restored['database_seconds']}s, "
                f"media {restored['media_seconds']}s, total {restored['total_seconds']}s",
                flush=True,
            )

            extracted = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "extract-set",
                    "/work/check",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            manifest_root = extracted["path"]
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--entrypoint",
                "sh",
                "backup-tool",
                "-c",
                f'object=$(find {manifest_root}/objects -type f -print -quit); mv "$object" "$object.missing"',
                env=environment,
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "verify-set",
                manifest_root,
                env=environment,
                expected_failure=True,
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--entrypoint",
                "sh",
                "backup-tool",
                "-c",
                f'object=$(find {manifest_root}/objects -name \'*.missing\' -print -quit); mv "$object" "${{object%.missing}}"; '
                f"python3 -c \"import json,pathlib; p=pathlib.Path('{manifest_root}/manifest.json'); "
                "d=json.loads(p.read_text()); d['format_version']=999; p.write_text(json.dumps(d))\"",
                env=environment,
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "verify-set",
                manifest_root,
                env=environment,
                expected_failure=True,
            )
            print("PASS missing-object and unsupported-format rejection", flush=True)

            second = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "backup",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            assert second["status"] == "verified"
            snapshots = json.loads(
                _run(
                    *compose,
                    "--profile",
                    "verify",
                    "run",
                    "--rm",
                    "backup-tool",
                    "snapshots",
                    env=environment,
                )
                .strip()
                .splitlines()[-1]
            )
            # Restic deliberately keeps both the oldest and newest snapshot when
            # every calendar policy currently spans only one period. This proves
            # the policy was applied without asserting an unsafe custom deletion.
            assert len(snapshots) == 2
            assert all(snapshot["hostname"] == "omaverstas-production" for snapshot in snapshots)
            assert all("p7.13" in snapshot["tags"] for snapshot in snapshots)
            print("PASS retention policy grouping and bounded inventory", flush=True)

            corrupt = (
                "import boto3,os; from botocore.client import Config; "
                "c=boto3.client('s3',endpoint_url='http://backup-storage:3900',region_name='garage',"
                "aws_access_key_id=open('/run/secrets/backup_access_key').read().strip(),"
                "aws_secret_access_key=open('/run/secrets/backup_secret_key').read().strip(),"
                "config=Config(signature_version='s3v4',s3={'addressing_style':'path'})); "
                "r=c.list_objects_v2(Bucket='p713-backup',Prefix='restic/data/'); "
                "k=r['Contents'][0]['Key']; b=c.get_object(Bucket='p713-backup',Key=k)['Body'].read(); "
                "c.put_object(Bucket='p713-backup',Key=k,Body=bytes([b[0]^1])+b[1:])"
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "--entrypoint",
                "python3",
                "backup-tool",
                "-c",
                corrupt,
                env=environment,
            )
            _run(
                *compose,
                "--profile",
                "verify",
                "run",
                "--rm",
                "backup-tool",
                "repository-check",
                env=environment,
                expected_failure=True,
            )
            print("PASS encrypted repository corruption detected", flush=True)
            print(
                f"PASS P7.13 full offline drill ({time.monotonic() - started:.3f}s total)",
                flush=True,
            )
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
                env=environment,
                capture=False,
            )
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
