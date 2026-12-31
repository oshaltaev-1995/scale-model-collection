#!/usr/bin/env python3
"""Encrypted coherent PostgreSQL/object backup and isolated restore operator tool."""

# ruff: noqa: S603, S607 - fixed operator binaries; arguments are structured, never shell text

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import boto3  # type: ignore[import-untyped]
import psycopg
from botocore.client import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

FORMAT_VERSION = 1
MAX_SECRET_BYTES = 16 * 1024
RPO_SECONDS = 24 * 60 * 60
OBJECT_SCOPES = {"database_references", "full_bucket"}
OBJECT_QUERY = """
SELECT logical_class, object_key FROM (
    SELECT 'private_original' AS logical_class, original_storage_key AS object_key
      FROM media
     WHERE original_storage_key IS NOT NULL AND objects_deleted_at IS NULL
    UNION ALL
    SELECT 'private_derivative', d.storage_key
      FROM media_derivatives d JOIN media m ON m.id = d.media_id
     WHERE m.objects_deleted_at IS NULL
    UNION ALL
    SELECT 'catalogue_original', original_storage_key
      FROM catalogue_media
     WHERE original_storage_key IS NOT NULL AND objects_deleted_at IS NULL
    UNION ALL
    SELECT 'catalogue_derivative', d.storage_key
      FROM catalogue_media_derivatives d
      JOIN catalogue_media m ON m.id = d.catalogue_media_id
     WHERE m.objects_deleted_at IS NULL
) protected
ORDER BY logical_class, object_key
"""
COUNT_QUERY = """
SELECT jsonb_build_object(
    'users', (SELECT count(*) FROM users),
    'collections', (SELECT count(*) FROM collections),
    'collection_items', (SELECT count(*) FROM collection_items),
    'catalogue_items', (SELECT count(*) FROM catalogue_items),
    'media', (SELECT count(*) FROM media),
    'media_derivatives', (SELECT count(*) FROM media_derivatives),
    'catalogue_media', (SELECT count(*) FROM catalogue_media),
    'catalogue_media_derivatives', (SELECT count(*) FROM catalogue_media_derivatives),
    'background_jobs', (SELECT count(*) FROM background_jobs)
)
"""


class BackupError(RuntimeError):
    """A safe operator-facing backup or restore failure."""


def _one(cursor: Any) -> tuple[Any, ...]:
    row = cursor.fetchone()
    if row is None:
        raise BackupError("required database metadata is missing")
    return cast(tuple[Any, ...], row)


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise BackupError(f"missing required configuration: {name}")
    return value


def _secret(name: str) -> str:
    path = Path(_required(name))
    try:
        mode = path.stat().st_mode
        if not stat.S_ISREG(mode):
            raise BackupError(f"secret file is not a regular file: {name}")
        if mode & 0o077:
            raise BackupError(f"secret file permissions are too broad: {name}")
        raw = path.read_bytes()
    except OSError as exc:
        raise BackupError(f"secret file is unavailable: {name}") from exc
    if len(raw) > MAX_SECRET_BYTES:
        raise BackupError(f"secret file is too large: {name}")
    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    elif raw.endswith(b"\n"):
        raw = raw[:-1]
    if not raw:
        raise BackupError(f"secret file is empty: {name}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BackupError(f"secret file is not UTF-8 text: {name}") from exc


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".partial", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _run(command: list[str], *, env: dict[str, str] | None = None) -> str:
    try:
        timeout = int(os.environ.get("SMC_BACKUP_COMMAND_TIMEOUT_SECONDS", "14400"))
    except ValueError as exc:
        raise BackupError("backup command timeout is invalid") from exc
    if timeout <= 0:
        raise BackupError("backup command timeout must be positive")
    try:
        result = subprocess.run(
            command,
            text=True,
            capture_output=True,
            env=env,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise BackupError(f"{Path(command[0]).name} exceeded the operator timeout") from exc
    if result.returncode:
        if os.environ.get("SMC_BACKUP_SURFACE_TOOL_ERRORS") == "1":
            detail = " | ".join(result.stderr.strip().splitlines()[-8:])
            if detail:
                raise BackupError(
                    f"{Path(command[0]).name} failed with exit code {result.returncode}: "
                    f"{detail[:1024]}"
                )
        raise BackupError(f"{Path(command[0]).name} failed with exit code {result.returncode}")
    return result.stdout


def _db_connection(*, restore: bool = False) -> psycopg.Connection[Any]:
    prefix = "SMC_RESTORE_DB_" if restore else "SMC_DB_"
    password_name = "SMC_RESTORE_DB_PASSWORD_FILE" if restore else "SMC_DB_MIGRATION_PASSWORD_FILE"
    return psycopg.connect(
        host=_required(prefix + "HOST"),
        port=int(os.environ.get(prefix + "PORT", "5432")),
        dbname=_required(prefix + "NAME"),
        user=_required(prefix + "USER"),
        password=_secret(password_name),
        connect_timeout=10,
    )


def _s3(*, restore: bool = False) -> tuple[Any, str]:
    prefix = "SMC_RESTORE_S3_" if restore else "SMC_S3_"
    return (
        boto3.client(
            "s3",
            endpoint_url=_required(prefix + "ENDPOINT_URL").rstrip("/"),
            region_name=_required(prefix + "REGION"),
            aws_access_key_id=_secret(prefix + "ACCESS_KEY_FILE"),
            aws_secret_access_key=_secret(prefix + "SECRET_KEY_FILE"),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                response_checksum_validation="when_required",
                connect_timeout=10,
                read_timeout=60,
                retries={"max_attempts": 4, "mode": "standard"},
            ),
        ),
        _required(prefix + "BUCKET"),
    )


def _object_scope() -> str:
    scope = os.environ.get("SMC_BACKUP_OBJECT_SCOPE", "database_references")
    if scope not in OBJECT_SCOPES:
        raise BackupError("backup object scope is invalid")
    return scope


def _list_bucket_keys(client: Any, bucket: str) -> list[str]:
    keys: list[str] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket):
            for item in page.get("Contents", []):
                key = item.get("Key")
                if not isinstance(key, str) or not key:
                    raise BackupError("source bucket inventory is invalid")
                keys.append(key)
    except (BotoCoreError, ClientError) as exc:
        raise BackupError("source bucket listing failed") from exc
    if len(keys) != len(set(keys)):
        raise BackupError("source bucket inventory contains duplicate keys")
    return sorted(keys)


def _restic_env() -> dict[str, str]:
    environment = os.environ.copy()
    environment["RESTIC_REPOSITORY"] = _required("SMC_BACKUP_REPOSITORY")
    environment["RESTIC_PASSWORD_FILE"] = _required("SMC_BACKUP_PASSWORD_FILE")
    environment["AWS_ACCESS_KEY_ID"] = _secret("SMC_BACKUP_S3_ACCESS_KEY_FILE")
    environment["AWS_SECRET_ACCESS_KEY"] = _secret("SMC_BACKUP_S3_SECRET_KEY_FILE")
    environment["AWS_DEFAULT_REGION"] = _required("SMC_BACKUP_S3_REGION")
    return environment


@contextlib.contextmanager
def _exclusive_lock() -> Iterator[None]:
    lock_path = Path(os.environ.get("SMC_BACKUP_LOCK_FILE", "/state/backup.lock"))
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BackupError("another backup or restore operation is already running") from exc
        yield


def _restic_init(environment: dict[str, str]) -> None:
    result = subprocess.run(
        ["restic", "cat", "config"], env=environment, capture_output=True, check=False
    )
    if result.returncode == 0:
        return
    _run(["restic", "init", "--repository-version", "2"], env=environment)


def _restic_snapshots(environment: dict[str, str]) -> list[dict[str, Any]]:
    value = json.loads(_run(["restic", "snapshots", "--json"], env=environment))
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise BackupError("restic snapshot inventory is invalid")
    return [dict(item) for item in value]


def _snapshot_for_backup_id(environment: dict[str, str], backup_id: str) -> dict[str, Any]:
    tag = f"backup-id={backup_id}"
    matches = [item for item in _restic_snapshots(environment) if tag in item.get("tags", [])]
    if len(matches) != 1 or not isinstance(matches[0].get("id"), str):
        raise BackupError("backup snapshot identity is ambiguous")
    return matches[0]


def _download_object(
    client: Any,
    bucket: str,
    key: str,
    destination: Path,
    *,
    expected: dict[str, Any] | None = None,
) -> tuple[int, str, str]:
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = destination.with_suffix(".partial")
    last_error: BotoCoreError | ClientError | OSError | None = None
    for attempt in range(5):
        digest = hashlib.sha256()
        size = 0
        try:
            options = {"IfMatch": expected["etag"]} if expected else {}
            response = client.get_object(Bucket=bucket, Key=key, **options)
            with temporary.open("xb") as output:
                while block := response["Body"].read(1024 * 1024):
                    output.write(block)
                    digest.update(block)
                    size += len(block)
            # HTTP Last-Modified has second precision, LIST preserves milliseconds.
            # Both inventories still have to match at their full precision.
            if expected and (
                size != expected["size"]
                or response.get("ETag") != expected["etag"]
                or response["LastModified"].astimezone(UTC).replace(microsecond=0)
                != datetime.fromisoformat(expected["modified"]).replace(microsecond=0)
            ):
                temporary.unlink(missing_ok=True)
                raise BackupError("source changed during download")
            temporary.chmod(0o600)
            temporary.replace(destination)
            content_type = str(response.get("ContentType") or "application/octet-stream")
            return size, digest.hexdigest(), content_type
        except (BotoCoreError, ClientError, OSError) as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            if attempt < 4:
                time.sleep(0.5 * (attempt + 1))
    if last_error is None:  # pragma: no cover - defensive only
        raise BackupError("object download failed without an SDK error")
    category = (
        str(last_error.response.get("Error", {}).get("Code", "s3-error"))
        if isinstance(last_error, ClientError)
        else type(last_error).__name__
    )
    raise BackupError(f"required source object could not be copied ({category})") from last_error


def _pg_environment(password: str, *, restore: bool = False) -> tuple[dict[str, str], Path]:
    descriptor, name = tempfile.mkstemp(prefix="pgpass-", dir="/work")
    path = Path(name)
    try:
        os.fchmod(descriptor, 0o600)
        prefix = "SMC_RESTORE_DB_" if restore else "SMC_DB_"
        line = ":".join(
            (
                _required(prefix + "HOST"),
                os.environ.get(prefix + "PORT", "5432"),
                _required(prefix + "NAME"),
                _required(prefix + "USER"),
                password.replace("\\", "\\\\").replace(":", "\\:"),
            )
        )
        os.write(descriptor, (line + "\n").encode())
    finally:
        os.close(descriptor)
    environment = os.environ.copy()
    environment["PGPASSFILE"] = str(path)
    return environment, path


def _remove_abandoned_plaintext(work_root: Path) -> None:
    """Remove crash-left staging owned by this tool while its exclusive lock is held."""
    for candidate in work_root.iterdir():
        if candidate.name.startswith("20") or candidate.name.startswith("restore-"):
            if candidate.is_symlink() or candidate.is_file():
                candidate.unlink()
            elif candidate.is_dir():
                shutil.rmtree(candidate)


def _blob_name(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest() + ".blob"


def _inventory(client: Any, bucket: str) -> dict[str, dict[str, Any]]:
    """An ETag is an opaque change token, never a substitute for our SHA-256."""
    result: dict[str, dict[str, Any]] = {}
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    complete = False
    for page in pages:
        if complete:
            raise BackupError("unexpected page after end of source inventory")
        complete = page.get("IsTruncated") is False
        for item in page.get("Contents", []):
            key, tag = item.get("Key"), item.get("ETag")
            size, modified = item.get("Size"), item.get("LastModified")
            if (
                not isinstance(key, str)
                or not key
                or key in result
                or not isinstance(tag, str)
                or not tag.strip('"')
                or not isinstance(size, int)
                or size < 0
                or not isinstance(modified, datetime)
                or modified.tzinfo is None
            ):
                raise BackupError("invalid or duplicate source inventory entry")
            result[key] = {
                "etag": tag,
                "size": size,
                "modified": modified.astimezone(UTC).isoformat(),
            }
    if not complete:
        raise BackupError("incomplete source inventory")
    return result


def _verified_parent(
    env: dict[str, str], stage: Path, source: str
) -> tuple[str | None, dict[str, dict[str, Any]], int]:
    status_path = Path(_required("SMC_BACKUP_STATUS_FILE"))
    if not status_path.exists():
        return None, {}, 0
    status = json.loads(status_path.read_text(encoding="utf-8"))
    if "incremental" not in status:
        return None, {}, 0
    parent = _snapshot_for_backup_id(env, status["backup_id"])
    if (
        status.get("status") not in {"verified", "rotation_pending", "review_pending"}
        or parent["id"] != status["snapshot_id"]
        or "p7.13" not in parent["tags"]
        or "oma-pending" in parent["tags"]
        or parent.get("hostname") != "omaverstas-production"
        or parent["paths"] != [str(stage)]
    ):
        raise BackupError("cannot identify the last verified snapshot")
    raw = _run(["restic", "dump", parent["id"], str(stage / "manifest.json")], env=env)
    if hashlib.sha256(raw.encode()).hexdigest() != status["incremental"]["manifest_sha256"]:
        raise BackupError("parent manifest checksum mismatch")
    manifest = json.loads(raw)
    if (
        manifest.get("format_version") != FORMAT_VERSION
        or manifest.get("object_scope") != "full_bucket"
        or manifest["backup_id"] != status["backup_id"]
        or manifest.get("source_id") != source
        or len(manifest["objects"]) != status["object_count"]
    ):
        raise BackupError("parent manifest is inconsistent")
    entries: dict[str, dict[str, Any]] = {}
    for item in manifest["objects"]:
        key = item["object_key"]
        if (
            key in entries
            or item["path"] != f"objects/{_blob_name(key)}"
            or item["logical_class"] != "bucket_object"
            or item["byte_size"] != item["source"]["size"]
            or item["mtime"] not in (1600000000, 1600000001)
            or len(item["sha256"]) != 64
        ):
            raise BackupError("invalid parent object metadata")
        entries[key] = item
    cycle = int(status["incremental"]["cycle"])
    if cycle not in range(1, 31):
        raise BackupError("invalid verification cycle")
    return parent["id"], entries, cycle % 30


def _stage_increment(
    client: Any,
    bucket: str,
    stage: Path,
    backup_id: str,
    previous: dict[str, dict[str, Any]],
    references: list[tuple[str, str]],
) -> tuple[list[dict[str, Any]], set[str]]:
    inventory = _inventory(client, bucket)
    if (previous and not inventory) or any(key not in inventory for _, key in references):
        raise BackupError("source inventory is empty or missing database references")
    reused = {
        key for key, token in inventory.items() if previous.get(key, {}).get("source") == token
    }
    needed = sum(token["size"] for key, token in inventory.items() if key not in reused)
    if shutil.disk_usage(stage).free < needed + 1024**3 + 8192 * len(inventory):
        raise BackupError("insufficient free scratch space for changed objects")
    (stage / "objects").mkdir(mode=0o700)

    def prepare(key: str) -> dict[str, Any]:
        relative = f"objects/{_blob_name(key)}"
        path = stage / relative
        token = inventory[key]
        old = previous.get(key)
        if old is not None and key in reused:
            # Sparse files supply only metadata. Require affirmative proof that
            # restic reused every one and compare both trees before promotion.
            with path.open("xb") as file:
                file.truncate(old["byte_size"])
            path.chmod(0o600)
            entry = {**old, "backup_id": backup_id}
        else:
            size, digest, mime = _download_object(client, bucket, key, path, expected=token)
            entry = {
                "backup_id": backup_id,
                "logical_class": "bucket_object",
                "object_key": key,
                "path": relative,
                "byte_size": size,
                "sha256": digest,
                "content_type": mime,
                "source": token,
                "mtime": 1600000001 if old and old["mtime"] == 1600000000 else 1600000000,
            }
        os.utime(path, (entry["mtime"], entry["mtime"]))
        return entry

    objects: list[dict[str, Any]] = []
    keys = sorted(inventory)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i in range(0, len(keys), 1000):
            objects.extend(pool.map(prepare, keys[i : i + 1000]))
    # New keys after the initial inventory belong to the next backup.
    final = _inventory(client, bucket)
    if any(final.get(key) != token for key, token in inventory.items()):
        raise BackupError("source changed or lost an object during backup")
    return objects, {str(stage / "objects" / _blob_name(key)) for key in reused}


def _verify_reuse(
    output: str,
    reused: set[str],
    total: int,
    parent: str | None,
    snapshot: str,
    env: dict[str, str],
) -> None:
    unchanged = set()
    summary = {}
    for line in output.splitlines():
        event = json.loads(line)
        if event.get("message_type") == "summary":
            summary = event
        elif event.get("action") == "unchanged" and not event["item"].endswith("/"):
            unchanged.add(event["item"])
    if (
        summary.get("snapshot_id") != snapshot
        or summary.get("total_files_processed") != total
        or summary.get("files_unmodified") != len(reused)
        or unchanged != reused
    ):
        raise BackupError("restic did not confirm the expected file inventory and reuse")
    if parent is None:
        if reused:
            raise BackupError("cannot reuse files without a parent")
        return
    diff = _run(["restic", "diff", "--json", parent, snapshot], env=env)
    stats = {}
    for line in diff.splitlines():
        event = json.loads(line)
        if event.get("message_type") == "statistics":
            stats = event
        elif event.get("message_type") != "change" or event.get("path") in reused:
            raise BackupError("restic changed a reused file")
    if stats.get("source_snapshot") != parent or stats.get("target_snapshot") != snapshot:
        raise BackupError("incomplete snapshot comparison")


def _check_increment(
    stage: Path,
    manifest: dict[str, Any],
    reused: set[str],
    parent: str | None,
    cycle: int,
    env: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    backup_id = manifest["backup_id"]
    # Changed database and metadata must be read even on two runs within a second.
    for name in ("database.dump", "manifest.json", "COMPLETE"):
        os.utime(stage / name, (1600000000 + cycle, 1600000000 + cycle))
    output = _run(
        [
            "restic",
            "backup",
            "--json",
            "-vv",
            "--host",
            "omaverstas-production",
            "--tag",
            "oma-pending",
            "--tag",
            f"backup-id={backup_id}",
            *(["--parent", parent, "--ignore-inode"] if parent else ["--force"]),
            str(stage),
        ],
        env=env,
    )
    candidate = _snapshot_for_backup_id(env, backup_id)
    snapshot = candidate["id"]
    if candidate.get("paths") != [str(stage)] or (parent and candidate.get("parent") != parent):
        raise BackupError("unexpected restic parent or backup path")
    _verify_reuse(output, reused, len(manifest["objects"]) + 3, parent, snapshot, env)
    changed = [item for item in manifest["objects"] if str(stage / item["path"]) not in reused]
    check = "--read-data" if cycle == 0 else f"--read-data-subset={cycle}/29"
    _run(["restic", "check", check], env=env)
    # Restore the database, metadata and every changed payload. Include files
    # avoid argv size limits on bulk uploads. The first run restores everything.
    manifest_sha = _sha256(stage / "manifest.json")
    filters = []
    if reused:
        selector = stage / "selected.txt"
        with selector.open("x", encoding="utf-8") as handle:
            for name in ("database.dump", "manifest.json", "COMPLETE"):
                print(stage / name, file=handle)
            for item in changed:
                print(stage / item["path"], file=handle)
        filters = ["--include-file", str(selector)]
    shutil.rmtree(stage / "objects")
    with tempfile.TemporaryDirectory(prefix="restore-", dir=stage.parent) as temp:
        _run(
            ["restic", "restore", snapshot, "--target", temp, "--verify", *filters],
            env=env,
        )
        root = Path(temp) / stage.relative_to("/")
        if _sha256(root / "manifest.json") != manifest_sha:
            raise BackupError("snapshot manifest did not round-trip")
        _verify_files(root, {**manifest, "objects": changed})
    promoted = _promote(env, candidate, backup_id)
    return promoted, {
        "cycle": cycle + 1,
        "manifest_sha256": manifest_sha,
        "reused": len(reused),
        "downloaded": len(changed),
        "downloaded_bytes": sum(o["byte_size"] for o in changed),
        "restored_objects": len(changed),
        "repository_check": check,
    }


def _promote(env: dict[str, str], candidate: dict[str, Any], backup_id: str) -> dict[str, Any]:
    if "oma-pending" not in candidate["tags"] or "p7.13" in candidate["tags"]:
        raise BackupError("unexpected snapshot verification state")
    snapshot = candidate["id"]
    _run(
        ["restic", "tag", "--add", "p7.13", "--remove", "oma-pending", snapshot],
        env=env,
    )
    promoted = _snapshot_for_backup_id(env, backup_id)
    if (
        "p7.13" not in promoted["tags"]
        or "oma-pending" in promoted["tags"]
        or promoted["tree"] != candidate["tree"]
    ):
        raise BackupError("snapshot promotion did not retain the verified tree")
    return promoted


def _retain(env: dict[str, str], *, prune: bool) -> None:
    _run(
        [
            "restic",
            "forget",
            "--host",
            "omaverstas-production",
            "--tag",
            "p7.13",
            "--group-by",
            "host",
            "--keep-daily",
            "7",
            "--keep-weekly",
            "4",
            "--keep-monthly",
            "6",
            *(["--prune"] if prune else []),
        ],
        env=env,
    )


def _publish_status(env: dict[str, str], status: dict[str, Any], *, prune: bool) -> None:
    path = Path(_required("SMC_BACKUP_STATUS_FILE"))
    if os.environ.get("SMC_BACKUP_DEFER_RETENTION") != "1":
        # Record the checked parent before rotation can retire the previous one.
        # The monitor must not go green until repository maintenance also succeeds.
        _atomic_json(path, {**status, "status": "rotation_pending"})
        _retain(env, prune=prune)
        snapshots = _restic_snapshots(env)
        if not any(item["id"] == status["snapshot_id"] for item in snapshots):
            raise BackupError("rotation did not retain the current snapshot")
        pending = sum(
            1
            for item in snapshots
            if "oma-pending" in (item.get("tags") or [])
            and item.get("hostname") == "omaverstas-production"
        )
        if pending:
            _atomic_json(path, {**status, "status": "review_pending", "pending_count": pending})
            raise BackupError("unverified snapshots require operator review")
    _atomic_json(path, status)


def create_backup() -> dict[str, Any]:
    started = time.monotonic()
    now = datetime.now(UTC)
    backup_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
    work_root = Path(_required("SMC_BACKUP_WORK_ROOT"))
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _remove_abandoned_plaintext(work_root)
    incremental = os.environ.get("SMC_BACKUP_INCREMENTAL") == "1"
    if incremental:
        if _object_scope() != "full_bucket" or not work_root.is_absolute():
            raise BackupError("incremental backup requires full_bucket and an absolute work root")
        stage = work_root / "20-objects-v1"
        stage.mkdir(mode=0o700)
    else:
        stage = Path(tempfile.mkdtemp(prefix=f"{backup_id}-", dir=work_root))
    stage.chmod(0o700)
    dump = stage / "database.dump"
    manifest_path = stage / "manifest.json"
    password = _secret("SMC_DB_MIGRATION_PASSWORD_FILE")
    pg_env, pgpass = _pg_environment(password)
    try:
        client, bucket = _s3()
        object_scope = _object_scope()
        with _db_connection() as connection:
            connection.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
            snapshot = str(_one(connection.execute("SELECT pg_export_snapshot()"))[0])
            revision = str(_one(connection.execute("SELECT version_num FROM alembic_version"))[0])
            counts = dict(_one(connection.execute(COUNT_QUERY))[0])
            database_references = [
                (str(row[0]), str(row[1])) for row in connection.execute(OBJECT_QUERY)
            ]
            _run(
                [
                    "pg_dump",
                    "--format=custom",
                    "--compress=6",
                    "--no-owner",
                    "--no-acl",
                    "--snapshot",
                    snapshot,
                    "--host",
                    _required("SMC_DB_HOST"),
                    "--port",
                    os.environ.get("SMC_DB_PORT", "5432"),
                    "--username",
                    _required("SMC_DB_USER"),
                    "--file",
                    str(dump),
                    _required("SMC_DB_NAME"),
                ],
                env=pg_env,
            )
            connection.commit()
        if incremental:
            rows, source_keys = [], []
        elif object_scope == "full_bucket":
            source_keys = _list_bucket_keys(client, bucket)
            rows = [("bucket_object", key) for key in source_keys]
        else:
            source_keys = []
            rows = database_references
        dump.chmod(0o600)
        if dump.stat().st_size == 0:
            raise BackupError("database dump is empty")
        _run(["pg_restore", "--list", str(dump)])
        objects: list[dict[str, Any]] = []
        for logical_class, key in rows:
            relative = f"objects/{_blob_name(key)}"
            destination = stage / relative
            try:
                byte_size, checksum, content_type = _download_object(
                    client, bucket, key, destination
                )
            except BackupError as exc:
                key_id = hashlib.sha256(key.encode()).hexdigest()[:12]
                raise BackupError(
                    f"{logical_class} source object {key_id} could not be copied"
                ) from exc
            objects.append(
                {
                    "backup_id": backup_id,
                    "logical_class": logical_class,
                    "object_key": key,
                    "path": relative,
                    "byte_size": byte_size,
                    "sha256": checksum,
                    "content_type": content_type,
                }
            )
        restic_env = _restic_env()
        if incremental:
            source_id = hashlib.sha256(
                json.dumps([_required("SMC_S3_ENDPOINT_URL"), bucket]).encode()
            ).hexdigest()
            _restic_init(restic_env)
            parent, previous, cycle = _verified_parent(restic_env, stage, source_id)
            objects, reused = _stage_increment(
                client, bucket, stage, backup_id, previous, database_references
            )
        elif object_scope == "full_bucket" and _list_bucket_keys(client, bucket) != source_keys:
            raise BackupError("source bucket inventory changed while backup was running")
        manifest: dict[str, Any] = {
            "format_version": FORMAT_VERSION,
            "backup_id": backup_id,
            "created_at": now.isoformat(),
            "application_commit": _required("SMC_APPLICATION_COMMIT"),
            "alembic_revision": revision,
            "object_scope": object_scope,
            "database_reference_count": len(database_references),
            "database": {
                "path": "database.dump",
                "byte_size": dump.stat().st_size,
                "sha256": _sha256(dump),
                "counts": counts,
            },
            "objects": objects,
            "object_count": len(objects),
            "object_bytes": sum(int(item["byte_size"]) for item in objects),
        }
        if incremental:
            manifest["source_id"] = source_id
            _reconcile_database_references(manifest, set(database_references))
        _atomic_json(manifest_path, manifest)
        (stage / "COMPLETE").write_text(backup_id + "\n", encoding="utf-8")
        (stage / "COMPLETE").chmod(0o600)
        details: dict[str, Any] = {}
        if incremental:
            restic_snapshot, details = _check_increment(
                stage, manifest, reused, parent, cycle, restic_env
            )
        else:
            _restic_init(restic_env)
            _run(
                [
                    "restic",
                    "backup",
                    str(stage),
                    "--host",
                    "omaverstas-production",
                    "--tag",
                    "oma-pending",
                    "--tag",
                    f"backup-id={backup_id}",
                ],
                env=restic_env,
            )
            candidate = _snapshot_for_backup_id(restic_env, backup_id)
            _run(["restic", "check", "--read-data"], env=restic_env)
            restic_snapshot = _promote(restic_env, candidate, backup_id)
        status = {
            "status": "verified",
            "backup_id": backup_id,
            "snapshot_id": restic_snapshot["id"],
            "verified_at": datetime.now(UTC).isoformat(),
            "duration_seconds": round(time.monotonic() - started, 3),
            "database_bytes": dump.stat().st_size,
            "alembic_revision": revision,
            "database_counts": counts,
            "object_scope": object_scope,
            "object_count": len(objects),
            "object_bytes": manifest["object_bytes"],
        }
        if incremental:
            status["incremental"] = details
        _publish_status(restic_env, status, prune=not incremental or details["cycle"] == 1)
        return status
    finally:
        pgpass.unlink(missing_ok=True)
        shutil.rmtree(stage, ignore_errors=True)


def _read_manifest(root: Path) -> dict[str, Any]:
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError("backup manifest is missing or invalid") from exc
    if manifest.get("format_version") != FORMAT_VERSION:
        raise BackupError("backup manifest format is unsupported")
    if not isinstance(manifest.get("objects"), list):
        raise BackupError("backup manifest object inventory is invalid")
    scope = manifest.get("object_scope", "database_references")
    if scope not in OBJECT_SCOPES:
        raise BackupError("backup manifest object scope is invalid")
    manifest["object_scope"] = scope
    return dict(manifest)


def _reconcile_database_references(
    manifest: dict[str, Any], references: set[tuple[str, str]]
) -> None:
    inventory = {(item["logical_class"], item["object_key"]) for item in manifest["objects"]}
    if len(inventory) != len(manifest["objects"]):
        raise BackupError("backup object inventory contains duplicate entries")
    if manifest["object_scope"] == "database_references":
        if references != inventory:
            raise BackupError("restored database and object inventory do not reconcile")
        return
    inventory_keys = {key for _, key in inventory}
    reference_keys = {key for _, key in references}
    if not reference_keys.issubset(inventory_keys):
        raise BackupError("restored database references are missing from full bucket backup")
    expected_count = manifest.get("database_reference_count")
    if expected_count is not None and int(expected_count) != len(references):
        raise BackupError("restored database reference count does not match manifest")


def _verify_files(root: Path, manifest: dict[str, Any]) -> None:
    complete = root / "COMPLETE"
    if complete.read_text(encoding="utf-8").strip() != manifest["backup_id"]:
        raise BackupError("backup completion marker is invalid")
    database = manifest["database"]
    dump = root / str(database["path"])
    if dump.stat().st_size != int(database["byte_size"]) or _sha256(dump) != database["sha256"]:
        raise BackupError("database dump checksum mismatch")
    _run(["pg_restore", "--list", str(dump)])
    _verify_blobs(root, manifest["objects"])


def _verify_blobs(root: Path, objects: list[dict[str, Any]]) -> None:
    if (root / "objects").is_symlink():
        raise BackupError("backup object directory must not be a symbolic link")
    for item in objects:
        if not isinstance(item, dict) or not isinstance(item.get("content_type"), str):
            raise BackupError("backup object metadata is invalid")
        key = item.get("object_key")
        if not isinstance(key, str) or item.get("path") != f"objects/{_blob_name(key)}":
            raise BackupError("backup object path is invalid")
        path = root / item["path"]
        if path.is_symlink() or not path.is_file():
            raise BackupError("required backup object is missing")
        if path.stat().st_size != int(item["byte_size"]) or _sha256(path) != item["sha256"]:
            raise BackupError("backup object checksum mismatch")


def _upload_verified_blobs(
    root: Path, objects: list[dict[str, Any]], target: Any, bucket: str
) -> None:
    """Release each temporary plaintext blob after its last successful transfer."""
    if not objects:
        return
    remaining = Counter(item["object_key"] for item in objects)
    # Pin the scratch directory. Never use a manifest path as an unlink argument.
    directory = os.open(root / "objects", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for item in objects:
            key = item["object_key"]
            name = _blob_name(key)
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
            with os.fdopen(fd, "rb") as source:
                target.upload_fileobj(
                    source,
                    bucket,
                    key,
                    ExtraArgs={"ContentType": item["content_type"]},
                )
            remaining[key] -= 1
            if not remaining[key]:
                os.unlink(name, dir_fd=directory)
    finally:
        os.close(directory)


def _restore_groups(
    items: list[dict[str, Any]], limit: int, prefix: str = ""
) -> Iterator[tuple[str, list[dict[str, Any]]]]:
    """Partition canonical SHA-256 filenames into non-overlapping restore filters."""
    if not items:
        return
    if (
        sum(int(item["byte_size"]) for item in items) <= limit
        or len(items) == 1
        or len(prefix) == 64
    ):
        yield prefix, items
        return
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        name = _blob_name(item["object_key"])
        groups.setdefault(name[: len(prefix) + 1], []).append(item)
    for partial, group in sorted(groups.items()):
        yield from _restore_groups(group, limit, partial)


def _latest_verified(environment: dict[str, str]) -> str:
    candidates = [
        item
        for item in _restic_snapshots(environment)
        if "p7.13" in (item.get("tags") or [])
        and "oma-pending" not in item["tags"]
        and item.get("hostname") == "omaverstas-production"
    ]
    if not candidates:
        raise BackupError("no verified production snapshot is available")
    latest = max(candidates, key=lambda item: datetime.fromisoformat(item["time"]))
    return str(latest["id"])


def _restore_media_batches(
    environment: dict[str, str],
    snapshot: str,
    destination: Path,
    root: Path,
    objects: list[dict[str, Any]],
    target: Any,
    bucket: str,
    limit: int,
) -> None:
    for prefix, batch in _restore_groups(objects, limit):
        if shutil.disk_usage(destination).free < sum(o["byte_size"] for o in batch) + 8192 * len(
            batch
        ):
            raise BackupError("insufficient free scratch space for a restore batch")
        _run(
            [
                "restic",
                "restore",
                snapshot,
                "--target",
                str(destination),
                "--verify",
                "--include",
                f"**/objects/{prefix}*.blob",
            ],
            env=environment,
        )
        _verify_blobs(root, batch)
        _upload_verified_blobs(root, batch, target, bucket)


def restore_backup(snapshot: str) -> dict[str, Any]:
    restore_database = _required("SMC_RESTORE_DB_NAME")
    restore_bucket = _required("SMC_RESTORE_S3_BUCKET")
    expected_confirmation = f"RESTORE:{restore_database}:{restore_bucket}"
    if _required("SMC_RESTORE_CONFIRM") != expected_confirmation:
        raise BackupError("restore confirmation does not match the isolated targets")
    if restore_database == _required("SMC_DB_NAME") or restore_bucket == _required("SMC_S3_BUCKET"):
        raise BackupError("restore targets must be separate from source production resources")
    started = time.monotonic()
    work_root = Path(_required("SMC_BACKUP_WORK_ROOT"))
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _remove_abandoned_plaintext(work_root)
    restore_root = Path(tempfile.mkdtemp(prefix="restore-", dir=work_root))
    try:
        restic_env = _restic_env()
        _run(["restic", "check", "--read-data"], env=restic_env)
        if snapshot == "latest":
            snapshot = _latest_verified(restic_env)
        batch_bytes = int(os.environ.get("SMC_RESTORE_BATCH_BYTES", "0"))
        if batch_bytes < 0:
            raise BackupError("invalid restore batch limit")
        _run(
            [
                "restic",
                "restore",
                snapshot,
                "--target",
                str(restore_root),
                "--verify",
                *(["--exclude", "*.blob"] if batch_bytes else []),
            ],
            env=restic_env,
        )
        candidates = list(restore_root.glob("**/manifest.json"))
        if len(candidates) != 1:
            raise BackupError("restored backup does not contain exactly one manifest")
        root = candidates[0].parent
        if not root.resolve().is_relative_to(restore_root.resolve()):
            raise BackupError("restored backup is outside the temporary directory")
        manifest = _read_manifest(root)
        _verify_files(root, {**manifest, "objects": []} if batch_bytes else manifest)
        expected_revision = _required("SMC_EXPECTED_ALEMBIC_REVISION")
        if manifest["alembic_revision"] != expected_revision:
            raise BackupError("backup schema revision is unsupported")
        with _db_connection(restore=True) as connection:
            public_tables = _one(
                connection.execute("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
            )[0]
            if public_tables:
                raise BackupError("restore database is not empty")
        target, bucket = _s3(restore=True)
        listed = target.list_objects_v2(Bucket=bucket, MaxKeys=1)
        if listed.get("KeyCount", 0):
            raise BackupError("restore object-storage target is not empty")
        password = _secret("SMC_RESTORE_DB_PASSWORD_FILE")
        environment, pgpass = _pg_environment(password, restore=True)
        try:
            _run(
                [
                    "pg_restore",
                    "--exit-on-error",
                    "--no-owner",
                    "--no-acl",
                    "--host",
                    _required("SMC_RESTORE_DB_HOST"),
                    "--port",
                    os.environ.get("SMC_RESTORE_DB_PORT", "5432"),
                    "--username",
                    _required("SMC_RESTORE_DB_USER"),
                    "--dbname",
                    restore_database,
                    str(root / manifest["database"]["path"]),
                ],
                env=environment,
            )
        finally:
            pgpass.unlink(missing_ok=True)
        db_done = time.monotonic()
        if batch_bytes:
            _restore_media_batches(
                restic_env,
                snapshot,
                restore_root,
                root,
                manifest["objects"],
                target,
                bucket,
                batch_bytes,
            )
        else:
            _upload_verified_blobs(root, manifest["objects"], target, bucket)
        media_done = time.monotonic()
        with _db_connection(restore=True) as connection:
            revision = str(_one(connection.execute("SELECT version_num FROM alembic_version"))[0])
            counts = dict(_one(connection.execute(COUNT_QUERY))[0])
            references = {(str(row[0]), str(row[1])) for row in connection.execute(OBJECT_QUERY)}
        if revision != expected_revision or counts != manifest["database"]["counts"]:
            raise BackupError("restored database metadata does not match manifest")
        _reconcile_database_references(manifest, references)
        for item in manifest["objects"]:
            response = target.get_object(Bucket=bucket, Key=item["object_key"])
            digest = hashlib.sha256()
            size = 0
            while block := response["Body"].read(1024 * 1024):
                digest.update(block)
                size += len(block)
            if digest.hexdigest() != item["sha256"] or size != item["byte_size"]:
                raise BackupError("restored object integrity check failed")
            if response.get("ContentType") != item["content_type"]:
                raise BackupError("restored object content type does not match manifest")
        finished = time.monotonic()
        return {
            "status": "restored",
            "backup_id": manifest["backup_id"],
            "alembic_revision": revision,
            "database_counts": counts,
            "database_seconds": round(db_done - started, 3),
            "media_seconds": round(media_done - db_done, 3),
            "total_seconds": round(finished - started, 3),
            "object_count": len(manifest["objects"]),
            "object_bytes": int(manifest["object_bytes"]),
            "object_scope": manifest["object_scope"],
        }
    except (BotoCoreError, ClientError, OSError) as exc:
        raise BackupError("restore storage operation failed") from exc
    finally:
        shutil.rmtree(restore_root, ignore_errors=True)


def backup_status() -> dict[str, Any]:
    path = Path(_required("SMC_BACKUP_STATUS_FILE"))
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        verified = datetime.fromisoformat(str(value["verified_at"]))
    except (OSError, KeyError, ValueError, json.JSONDecodeError) as exc:
        raise BackupError("no valid verified-backup status exists") from exc
    age = max(0.0, (datetime.now(UTC) - verified).total_seconds())
    return {
        "status": value.get("status"),
        "backup_id": value.get("backup_id"),
        "age_seconds": round(age, 3),
        "within_rpo": age <= RPO_SECONDS and value.get("status") == "verified",
    }


def verify_set(path: Path) -> dict[str, Any]:
    manifest = _read_manifest(path)
    _verify_files(path, manifest)
    return {
        "status": "verified",
        "backup_id": manifest["backup_id"],
        "object_count": len(manifest["objects"]),
    }


def extract_set(path: Path) -> dict[str, Any]:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(mode=0o700, parents=True)
    env = _restic_env()
    _run(["restic", "restore", _latest_verified(env), "--target", str(path), "--verify"], env=env)
    candidates = list(path.glob("**/manifest.json"))
    if len(candidates) != 1:
        raise BackupError("extracted backup does not contain exactly one manifest")
    return {"status": "extracted", "path": str(candidates[0].parent)}


def repository_snapshots() -> list[dict[str, Any]]:
    return _restic_snapshots(_restic_env())


def import_snapshot(
    source_repository: Path, source_password_file: Path, snapshot: str
) -> dict[str, Any]:
    for path, label in (
        (source_repository, "source repository"),
        (source_password_file, "source repository password file"),
    ):
        try:
            metadata = path.stat()
        except OSError as exc:
            raise BackupError(f"{label} is unavailable") from exc
        if path.is_symlink():
            raise BackupError(f"{label} must not be a symlink")
        if label.endswith("password file"):
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
                raise BackupError(f"{label} permissions are too broad")
        elif not stat.S_ISDIR(metadata.st_mode):
            raise BackupError(f"{label} is not a directory")
    work_root = Path(_required("SMC_BACKUP_WORK_ROOT"))
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="import-source-", dir=work_root) as temporary:
        writable_source = Path(temporary) / "repository"
        try:
            shutil.copytree(source_repository, writable_source)
        except OSError as exc:
            raise BackupError("read-only source repository staging failed") from exc
        try:
            source_output = _run(
                [
                    "restic",
                    "snapshots",
                    "--repo",
                    str(writable_source),
                    "--password-file",
                    str(source_password_file),
                    "--json",
                    snapshot,
                ]
            )
        except BackupError as exc:
            raise BackupError("source snapshot validation failed") from exc
        source_value = json.loads(source_output)
        if (
            not isinstance(source_value, list)
            or len(source_value) != 1
            or not isinstance(source_value[0], dict)
        ):
            raise BackupError("source snapshot identity is ambiguous")
        source = dict(source_value[0])
        environment = _restic_env()
        try:
            _restic_init(environment)
        except BackupError as exc:
            raise BackupError("destination repository initialization failed") from exc
        try:
            _run(
                [
                    "restic",
                    "copy",
                    "--from-repo",
                    str(writable_source),
                    "--from-password-file",
                    str(source_password_file),
                    snapshot,
                ],
                env=environment,
            )
        except BackupError as exc:
            raise BackupError("snapshot copy to destination failed") from exc
    try:
        _run(["restic", "check", "--read-data"], env=environment)
    except BackupError as exc:
        raise BackupError("destination repository read-data check failed") from exc
    identity = (
        source.get("tree"),
        source.get("time"),
        source.get("hostname"),
        source.get("paths"),
    )
    matches = [
        item
        for item in _restic_snapshots(environment)
        if (item.get("tree"), item.get("time"), item.get("hostname"), item.get("paths")) == identity
    ]
    if len(matches) != 1 or not isinstance(matches[0].get("id"), str):
        raise BackupError("imported snapshot identity is ambiguous")
    return {
        "status": "imported-verified",
        "source_snapshot_id": source.get("id"),
        "snapshot_id": matches[0]["id"],
        "tree": source.get("tree"),
    }


def repository_check() -> dict[str, Any]:
    _run(["restic", "check", "--read-data"], env=_restic_env())
    return {"status": "verified"}


def retention_check() -> dict[str, Any]:
    _run(
        [
            "restic",
            "forget",
            "--host",
            "omaverstas-production",
            "--tag",
            "p7.13",
            "--group-by",
            "host",
            "--keep-daily",
            "7",
            "--keep-weekly",
            "4",
            "--keep-monthly",
            "6",
            "--dry-run",
        ],
        env=_restic_env(),
    )
    return {"status": "verified", "destructive_changes": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("backup")
    restore = subcommands.add_parser("restore")
    restore.add_argument("--snapshot", default="latest")
    subcommands.add_parser("status")
    verify = subcommands.add_parser("verify-set")
    verify.add_argument("path", type=Path)
    extract = subcommands.add_parser("extract-set")
    extract.add_argument("path", type=Path)
    subcommands.add_parser("snapshots")
    subcommands.add_parser("repository-check")
    subcommands.add_parser("retention-check")
    imported = subcommands.add_parser("import-snapshot")
    imported.add_argument("--source-repository", required=True, type=Path)
    imported.add_argument("--source-password-file", required=True, type=Path)
    imported.add_argument("--snapshot", required=True)
    arguments = parser.parse_args()
    try:
        result: dict[str, Any] | list[dict[str, Any]]
        with _exclusive_lock():
            if arguments.command == "backup":
                result = create_backup()
            elif arguments.command == "restore":
                result = restore_backup(arguments.snapshot)
            elif arguments.command == "verify-set":
                result = verify_set(arguments.path)
            elif arguments.command == "extract-set":
                result = extract_set(arguments.path)
            elif arguments.command == "snapshots":
                result = repository_snapshots()
            elif arguments.command == "repository-check":
                result = repository_check()
            elif arguments.command == "retention-check":
                result = retention_check()
            elif arguments.command == "import-snapshot":
                result = import_snapshot(
                    arguments.source_repository,
                    arguments.source_password_file,
                    arguments.snapshot,
                )
            else:
                result = backup_status()
        print(json.dumps(result, sort_keys=True))
        if arguments.command == "status" and isinstance(result, dict) and not result["within_rpo"]:
            return 2
        return 0
    except (BotoCoreError, ClientError, KeyError, ValueError, OSError) as exc:
        print(f"backup operation failed ({type(exc).__name__})", file=sys.stderr)
        return 1
    except BackupError as exc:
        print(f"backup operation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
