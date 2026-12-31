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
    temporary = path.with_name(path.name + ".partial")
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
            command, text=True, capture_output=True, env=env, check=False, timeout=timeout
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


def _download_object(client: Any, bucket: str, key: str, destination: Path) -> tuple[int, str, str]:
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = destination.with_suffix(".partial")
    last_error: BotoCoreError | ClientError | OSError | None = None
    for attempt in range(5):
        digest = hashlib.sha256()
        size = 0
        try:
            response = client.get_object(Bucket=bucket, Key=key)
            with temporary.open("xb") as output:
                while block := response["Body"].read(1024 * 1024):
                    output.write(block)
                    digest.update(block)
                    size += len(block)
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


def create_backup() -> dict[str, Any]:
    started = time.monotonic()
    now = datetime.now(UTC)
    backup_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)
    work_root = Path(_required("SMC_BACKUP_WORK_ROOT"))
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _remove_abandoned_plaintext(work_root)
    stage = Path(tempfile.mkdtemp(prefix=f"{backup_id}-", dir=work_root))
    stage.chmod(0o700)
    dump = stage / "database.dump"
    manifest_path = stage / "manifest.json"
    password = _secret("SMC_DB_MIGRATION_PASSWORD_FILE")
    pg_env, pgpass = _pg_environment(password)
    client, bucket = _s3()
    object_scope = _object_scope()
    try:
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
        if object_scope == "full_bucket":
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
        if object_scope == "full_bucket" and _list_bucket_keys(client, bucket) != source_keys:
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
        _atomic_json(manifest_path, manifest)
        (stage / "COMPLETE").write_text(backup_id + "\n", encoding="utf-8")
        (stage / "COMPLETE").chmod(0o600)
        restic_env = _restic_env()
        _restic_init(restic_env)
        _run(
            [
                "restic",
                "backup",
                str(stage),
                "--host",
                "omaverstas-production",
                "--tag",
                "p7.13",
                "--tag",
                f"backup-id={backup_id}",
            ],
            env=restic_env,
        )
        restic_snapshot = _snapshot_for_backup_id(restic_env, backup_id)
        _run(["restic", "check", "--read-data"], env=restic_env)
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
                "--prune",
            ],
            env=restic_env,
        )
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
        _atomic_json(Path(_required("SMC_BACKUP_STATUS_FILE")), status)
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
    if (root / "objects").is_symlink():
        raise BackupError("backup object directory must not be a symbolic link")
    for item in manifest["objects"]:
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
        _run(
            ["restic", "restore", snapshot, "--target", str(restore_root), "--verify"],
            env=restic_env,
        )
        candidates = list(restore_root.glob("**/manifest.json"))
        if len(candidates) != 1:
            raise BackupError("restored backup does not contain exactly one manifest")
        root = candidates[0].parent
        if not root.resolve().is_relative_to(restore_root.resolve()):
            raise BackupError("restored backup is outside the temporary directory")
        manifest = _read_manifest(root)
        _verify_files(root, manifest)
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
    _run(["restic", "restore", "latest", "--target", str(path)], env=_restic_env())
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
    identity = (source.get("tree"), source.get("time"), source.get("hostname"), source.get("paths"))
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
    except BackupError as exc:
        print(f"backup operation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
