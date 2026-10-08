#!/usr/bin/env python3
"""Inventory, migrate, and verify private S3-compatible object storage."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import stat
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import boto3  # type: ignore[import-untyped]
import urllib3
from botocore import UNSIGNED  # type: ignore[import-untyped]
from botocore.client import Config  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    BotoCoreError,
    ClientError,
)

FORMAT_VERSION = 1
BLOCK_SIZE = 1024 * 1024
MAX_SECRET_BYTES = 16 * 1024
MAX_SINGLE_PUT_BYTES = 5 * 1024 * 1024 * 1024
DEFAULT_WORKERS = 4
CLEANUP_ERRORS = (BotoCoreError, ClientError, OSError)


class MigrationError(RuntimeError):
    """A storage operation could not be proven safe."""


class _Progress:
    def __init__(self, *, label: str, total: int) -> None:
        self.label = label
        self.total = total
        self.completed = 0
        self.completed_bytes = 0
        self.lock = Lock()

    def tick(self, byte_size: int) -> None:
        with self.lock:
            self.completed += 1
            self.completed_bytes += byte_size
            if self.completed % 100 == 0 or self.completed == self.total:
                print(
                    json.dumps(
                        {
                            "completed": self.completed,
                            "completed_bytes": self.completed_bytes,
                            "event": "progress",
                            "operation": self.label,
                            "total": self.total,
                        },
                        sort_keys=True,
                    ),
                    file=sys.stderr,
                    flush=True,
                )


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise MigrationError(f"missing required configuration: {name}")
    return value


def _secret(path_value: str, *, name: str) -> str:
    path = Path(path_value)
    try:
        metadata = path.stat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
            raise MigrationError(f"secret file permissions are invalid: {name}")
        value = path.read_bytes()
    except OSError as exc:
        raise MigrationError(f"secret file is unavailable: {name}") from exc
    if not value or len(value) > MAX_SECRET_BYTES or b"\x00" in value:
        raise MigrationError(f"secret file content is invalid: {name}")
    value = value.rstrip(b"\r\n")
    if not value or b"\n" in value or b"\r" in value:
        raise MigrationError(f"secret file must contain one line: {name}")
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MigrationError(f"secret file is not UTF-8: {name}") from exc


@dataclass(frozen=True)
class StorageConfig:
    endpoint_url: str
    region: str
    bucket: str
    access_key: str
    secret_key: str

    @classmethod
    def from_environment(cls, prefix: str, *, require_https: bool) -> StorageConfig:
        endpoint = _required(prefix + "_ENDPOINT_URL").rstrip("/")
        parsed = urlparse(endpoint)
        if parsed.scheme not in ({"https"} if require_https else {"http", "https"}):
            raise MigrationError(f"invalid endpoint transport: {prefix}_ENDPOINT_URL")
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise MigrationError(f"invalid endpoint URL: {prefix}_ENDPOINT_URL")
        return cls(
            endpoint_url=endpoint,
            region=_required(prefix + "_REGION"),
            bucket=_required(prefix + "_BUCKET"),
            access_key=_secret(
                _required(prefix + "_ACCESS_KEY_FILE"), name=prefix + "_ACCESS_KEY_FILE"
            ),
            secret_key=_secret(
                _required(prefix + "_SECRET_KEY_FILE"), name=prefix + "_SECRET_KEY_FILE"
            ),
        )

    def client(self) -> Any:
        return boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            region_name=self.region,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=120,
                retries={"mode": "standard", "total_max_attempts": 6},
                response_checksum_validation="when_required",
            ),
        )

    def anonymous_client(self) -> Any:
        return boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            region_name=self.region,
            config=Config(
                signature_version=UNSIGNED,
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=30,
                retries={"mode": "standard", "total_max_attempts": 2},
            ),
        )


def _error_status(error: ClientError) -> int | None:
    value = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return int(value) if isinstance(value, int) else None


def _not_found(error: ClientError) -> bool:
    code = str(error.response.get("Error", {}).get("Code", ""))
    return _error_status(error) == 404 or code in {"404", "NoSuchKey", "NotFound"}


def _key_id(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.stat().st_mode & 0o077:
        raise MigrationError("evidence directory must be owner-only")
    temporary = path.with_name(path.name + ".partial")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _hash_response(
    response: dict[str, Any],
) -> tuple[int, str, str, str | None, str | None]:
    digest = hashlib.sha256()
    size = 0
    body = response["Body"]
    try:
        while block := body.read(BLOCK_SIZE):
            digest.update(block)
            size += len(block)
    finally:
        body.close()
    return (
        size,
        digest.hexdigest(),
        str(response.get("ContentType") or "application/octet-stream"),
        str(response["ServerSideEncryption"]) if response.get("ServerSideEncryption") else None,
        str(response["SSEKMSKeyId"]) if response.get("SSEKMSKeyId") else None,
    )


def _hash_object(
    client: Any, bucket: str, key: str
) -> tuple[int, str, str, str | None, str | None]:
    last_error: Exception | None = None
    for attempt in range(5):
        try:
            return _hash_response(client.get_object(Bucket=bucket, Key=key))
        except (BotoCoreError, ClientError, OSError) as exc:
            last_error = exc
            if attempt < 4:
                time.sleep(0.5 * (attempt + 1))
    raise MigrationError(f"object read failed: key-id={_key_id(key)}") from last_error


def _list_objects(client: Any, bucket: str) -> list[tuple[str, int]]:
    objects: list[tuple[str, int]] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket):
            for item in page.get("Contents", []):
                objects.append((str(item["Key"]), int(item["Size"])))
    except (BotoCoreError, ClientError, OSError) as exc:
        raise MigrationError("bucket inventory listing failed") from exc
    objects.sort(key=lambda item: item[0])
    if len({key for key, _ in objects}) != len(objects):
        raise MigrationError("bucket listing contains duplicate keys")
    return objects


def inventory(config: StorageConfig, manifest_path: Path, *, workers: int) -> dict[str, Any]:
    client = config.client()
    try:
        client.head_bucket(Bucket=config.bucket)
    except (BotoCoreError, ClientError, OSError) as exc:
        raise MigrationError("bucket metadata request failed") from exc
    listed = _list_objects(client, config.bucket)
    progress = _Progress(label="inventory", total=len(listed))

    def inspect(item: tuple[str, int]) -> dict[str, object]:
        key, listed_size = item
        size, checksum, content_type, encryption, kms_key_id = _hash_object(
            client, config.bucket, key
        )
        if size != listed_size:
            raise MigrationError(f"object changed during inventory: key-id={_key_id(key)}")
        progress.tick(size)
        return {
            "key": key,
            "byte_size": size,
            "sha256": checksum,
            "content_type": content_type,
            "server_side_encryption": encryption,
            "kms_key_id": kms_key_id,
        }

    with ThreadPoolExecutor(max_workers=workers) as executor:
        objects = list(executor.map(inspect, listed))
    objects.sort(key=lambda item: str(item["key"]))
    manifest = {
        "format_version": FORMAT_VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "bucket": config.bucket,
        "object_count": len(objects),
        "object_bytes": sum(int(item["byte_size"]) for item in objects),
        "objects": objects,
    }
    _atomic_json(manifest_path, manifest)
    return {
        "status": "inventoried",
        "object_count": manifest["object_count"],
        "object_bytes": manifest["object_bytes"],
        "manifest": str(manifest_path),
    }


def _load_manifest(path: Path) -> dict[str, Any]:
    try:
        if path.stat().st_mode & 0o077:
            raise MigrationError("manifest file must be owner-only")
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MigrationError("manifest is missing or invalid") from exc
    if value.get("format_version") != FORMAT_VERSION or not isinstance(value.get("objects"), list):
        raise MigrationError("manifest format is unsupported")
    keys: list[str] = []
    for item in value["objects"]:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("key"), str)
            or not isinstance(item.get("byte_size"), int)
            or int(item["byte_size"]) < 0
            or not isinstance(item.get("sha256"), str)
            or len(str(item["sha256"])) != 64
            or any(character not in "0123456789abcdef" for character in str(item["sha256"]))
            or not isinstance(item.get("content_type"), str)
            or not item["content_type"]
        ):
            raise MigrationError("manifest object entry is invalid")
        keys.append(item["key"])
    if keys != sorted(keys) or len(keys) != len(set(keys)):
        raise MigrationError("manifest keys must be sorted and unique")
    if value.get("object_count") != len(keys) or value.get("object_bytes") != sum(
        int(item["byte_size"]) for item in value["objects"]
    ):
        raise MigrationError("manifest aggregate does not match object entries")
    return dict(value)


def _download_to_path(client: Any, bucket: str, key: str, destination: Path) -> tuple[int, str]:
    last_error: Exception | None = None
    for attempt in range(5):
        digest = hashlib.sha256()
        size = 0
        try:
            response = client.get_object(Bucket=bucket, Key=key)
            body = response["Body"]
            try:
                with destination.open("xb") as output:
                    while block := body.read(BLOCK_SIZE):
                        output.write(block)
                        digest.update(block)
                        size += len(block)
            finally:
                body.close()
            destination.chmod(0o600)
            return size, digest.hexdigest()
        except (BotoCoreError, ClientError, OSError) as exc:
            last_error = exc
            destination.unlink(missing_ok=True)
            if attempt < 4:
                time.sleep(0.5 * (attempt + 1))
    raise MigrationError(f"source download failed: key-id={_key_id(key)}") from last_error


def _target_matches(client: Any, bucket: str, item: dict[str, Any]) -> bool | None:
    key = str(item["key"])
    try:
        metadata = client.head_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        if _not_found(exc):
            return None
        raise MigrationError(f"target metadata failed: key-id={_key_id(key)}") from exc
    except (BotoCoreError, OSError) as exc:
        raise MigrationError(f"target metadata failed: key-id={_key_id(key)}") from exc
    if int(metadata.get("ContentLength", -1)) != int(item["byte_size"]):
        return False
    size, checksum, content_type, _, _ = _hash_object(client, bucket, key)
    return (
        size == item["byte_size"]
        and checksum == item["sha256"]
        and content_type == item["content_type"]
    )


def migrate(
    source: StorageConfig,
    target: StorageConfig,
    source_manifest_path: Path,
    result_path: Path,
    work_root: Path,
    *,
    workers: int,
) -> dict[str, Any]:
    manifest = _load_manifest(source_manifest_path)
    source_client = source.client()
    target_client = target.client()
    work_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if work_root.stat().st_mode & 0o077:
        raise MigrationError("migration work directory must be owner-only")
    progress = _Progress(label="migrate", total=int(manifest["object_count"]))

    def transfer(raw_item: dict[str, Any]) -> dict[str, str]:
        item = dict(raw_item)
        key = str(item["key"])
        existing = _target_matches(target_client, target.bucket, item)
        if existing is True:
            return {"key": key, "status": "verified-existing"}
        if existing is False:
            raise MigrationError(f"target conflict: key-id={_key_id(key)}")
        if int(item["byte_size"]) > MAX_SINGLE_PUT_BYTES:
            raise MigrationError(f"object exceeds safe single-PUT limit: key-id={_key_id(key)}")
        descriptor, name = tempfile.mkstemp(prefix="infra2-", dir=work_root)
        os.close(descriptor)
        path = Path(name)
        path.unlink()
        try:
            size, checksum = _download_to_path(source_client, source.bucket, key, path)
            if size != item["byte_size"] or checksum != item["sha256"]:
                raise MigrationError(f"source drift detected: key-id={_key_id(key)}")
            try:
                with path.open("rb") as body:
                    target_client.put_object(
                        Bucket=target.bucket,
                        Key=key,
                        Body=body,
                        ContentType=item["content_type"],
                        IfNoneMatch="*",
                    )
            except ClientError as exc:
                if _error_status(exc) not in {409, 412}:
                    raise MigrationError(f"target write failed: key-id={_key_id(key)}") from exc
                if _target_matches(target_client, target.bucket, item) is not True:
                    raise MigrationError(f"target write conflict: key-id={_key_id(key)}") from exc
                return {"key": key, "status": "verified-race"}
            if _target_matches(target_client, target.bucket, item) is not True:
                raise MigrationError(f"target verification failed: key-id={_key_id(key)}")
            return {"key": key, "status": "copied-verified"}
        finally:
            path.unlink(missing_ok=True)

    def transfer_with_progress(raw_item: dict[str, Any]) -> dict[str, str]:
        row = transfer(raw_item)
        progress.tick(int(raw_item["byte_size"]))
        return row

    with ThreadPoolExecutor(max_workers=workers) as executor:
        rows = list(executor.map(transfer_with_progress, manifest["objects"]))
    rows.sort(key=lambda item: item["key"])
    counts = {
        state: sum(row["status"] == state for row in rows)
        for state in ("copied-verified", "verified-existing", "verified-race")
    }
    result = {
        "format_version": FORMAT_VERSION,
        "completed_at": datetime.now(UTC).isoformat(),
        "status": "migrated-verified",
        "object_count": len(rows),
        "object_bytes": manifest["object_bytes"],
        "counts": counts,
        "objects": rows,
    }
    _atomic_json(result_path, result)
    return {key: value for key, value in result.items() if key != "objects"}


def compare_manifests(source_path: Path, target_path: Path, result_path: Path) -> dict[str, Any]:
    source = _load_manifest(source_path)
    target = _load_manifest(target_path)
    source_items = {
        item["key"]: (item["byte_size"], item["sha256"], item["content_type"])
        for item in source["objects"]
    }
    target_items = {
        item["key"]: (item["byte_size"], item["sha256"], item["content_type"])
        for item in target["objects"]
    }
    missing = sorted(set(source_items) - set(target_items))
    extra = sorted(set(target_items) - set(source_items))
    mismatched = sorted(
        key
        for key in set(source_items) & set(target_items)
        if source_items[key] != target_items[key]
    )
    result = {
        "format_version": FORMAT_VERSION,
        "verified_at": datetime.now(UTC).isoformat(),
        "status": "verified" if not (missing or extra or mismatched) else "mismatch",
        "source_object_count": source["object_count"],
        "source_object_bytes": source["object_bytes"],
        "target_object_count": target["object_count"],
        "target_object_bytes": target["object_bytes"],
        "missing_key_ids": [_key_id(key) for key in missing],
        "extra_key_ids": [_key_id(key) for key in extra],
        "mismatched_key_ids": [_key_id(key) for key in mismatched],
    }
    _atomic_json(result_path, result)
    if result["status"] != "verified":
        raise MigrationError("source and target manifests do not match")
    return result


def summarize_manifest(path: Path) -> dict[str, Any]:
    manifest = _load_manifest(path)
    known = (
        "catalogue-illustration/candidates/",
        "catalogue-media/derivatives/",
        "catalogue-media/originals/",
        "catalogue-media/quarantine/",
        "derivatives/",
        "exports/",
        "imports/",
        "originals/",
        "quarantine/",
    )
    totals: dict[str, dict[str, int]] = {}
    for item in manifest["objects"]:
        key = str(item["key"])
        namespace = next(
            (prefix.removesuffix("/") for prefix in known if key.startswith(prefix)),
            "other",
        )
        row = totals.setdefault(namespace, {"object_bytes": 0, "object_count": 0})
        row["object_count"] += 1
        row["object_bytes"] += int(item["byte_size"])
    return {
        "object_bytes": manifest["object_bytes"],
        "object_count": manifest["object_count"],
        "status": "summarized",
        "namespaces": [{"name": name, **totals[name]} for name in sorted(totals)],
    }


def reconcile_listing(config: StorageConfig, manifest_path: Path) -> dict[str, Any]:
    manifest = _load_manifest(manifest_path)
    client = config.client()
    current = dict(_list_objects(client, config.bucket))
    expected = {str(item["key"]): int(item["byte_size"]) for item in manifest["objects"]}
    missing = sorted(set(expected) - set(current))
    extra = sorted(set(current) - set(expected))
    size_mismatch = sorted(
        key for key in set(expected) & set(current) if expected[key] != current[key]
    )
    if missing or extra or size_mismatch:
        raise MigrationError(
            "source listing changed after inventory: "
            f"missing={len(missing)} extra={len(extra)} size-mismatch={len(size_mismatch)}"
        )
    return {
        "object_bytes": sum(current.values()),
        "object_count": len(current),
        "status": "listing-reconciled",
    }


def _signed_roundtrip(client: Any, config: StorageConfig, key: str, payload: bytes) -> None:
    try:
        grant = client.generate_presigned_post(
            Bucket=config.bucket,
            Key=key,
            Fields={"success_action_status": "204"},
            Conditions=[
                {"success_action_status": "204"},
                ["content-length-range", 1, len(payload)],
            ],
            ExpiresIn=300,
        )
        fields: dict[str, object] = {
            str(name): str(value) for name, value in grant["fields"].items()
        }
        fields["file"] = ("infra2-smoke.bin", payload, "application/octet-stream")
        http = urllib3.PoolManager(cert_reqs="CERT_REQUIRED")
        upload = http.request_encode_body(
            "POST",
            str(grant["url"]),
            fields=fields,
            encode_multipart=True,
            timeout=urllib3.Timeout(connect=10, read=120),
            retries=False,
        )
        try:
            if upload.status != 204:
                raise MigrationError("signed upload returned an unexpected status")
        finally:
            upload.release_conn()
        read_url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": config.bucket, "Key": key},
            ExpiresIn=60,
            HttpMethod="GET",
        )
        download = http.request(
            "GET",
            read_url,
            timeout=urllib3.Timeout(connect=10, read=120),
            retries=False,
        )
        try:
            if download.status != 200 or download.data != payload:
                raise MigrationError("signed read integrity check failed")
        finally:
            download.release_conn()
    except (BotoCoreError, ClientError, OSError, urllib3.exceptions.HTTPError) as exc:
        raise MigrationError("signed upload/read compatibility smoke failed") from exc


def smoke(config: StorageConfig, *, require_kms: bool = True) -> dict[str, Any]:
    client = config.client()
    anonymous = config.anonymous_client()
    prefix = f"infra2-smoke/{uuid4()}"
    key = f"{prefix}/roundtrip.bin"
    copied_key = f"{prefix}/copied.bin"
    signed_key = f"{prefix}/signed.bin"
    payload = secrets.token_bytes(64 * 1024)
    checksum = hashlib.sha256(payload).hexdigest()
    written: set[str] = set()
    try:
        client.head_bucket(Bucket=config.bucket)
        client.list_objects_v2(Bucket=config.bucket, Prefix="infra2-smoke/", MaxKeys=1)
        for operation in (
            lambda: anonymous.list_objects_v2(Bucket=config.bucket, MaxKeys=1),
            lambda: anonymous.get_object(Bucket=config.bucket, Key=key),
        ):
            try:
                operation()
            except ClientError as exc:
                if _error_status(exc) not in {401, 403, 404}:
                    raise MigrationError("anonymous access failed unexpectedly") from exc
            else:
                raise MigrationError("bucket/object unexpectedly permits anonymous access")
        client.put_object(
            Bucket=config.bucket,
            Key=key,
            Body=payload,
            ContentType="application/octet-stream",
            IfNoneMatch="*",
        )
        written.add(key)
        size, actual, content_type, encryption, kms_key_id = _hash_object(
            client, config.bucket, key
        )
        if size != len(payload) or actual != checksum or content_type != "application/octet-stream":
            raise MigrationError("smoke object integrity mismatch")
        if require_kms and (encryption != "aws:kms" or not kms_key_id):
            raise MigrationError("smoke object did not report KMS-backed encryption")
        client.copy_object(
            Bucket=config.bucket,
            Key=copied_key,
            CopySource={"Bucket": config.bucket, "Key": key},
        )
        written.add(copied_key)
        copied_size, copied_checksum, _, copied_encryption, copied_kms_key = _hash_object(
            client, config.bucket, copied_key
        )
        if (
            copied_size != len(payload)
            or copied_checksum != checksum
            or (require_kms and (copied_encryption != "aws:kms" or not copied_kms_key))
        ):
            raise MigrationError("server-side copy integrity/encryption check failed")
        _signed_roundtrip(client, config, signed_key, payload)
        written.add(signed_key)
        signed_size, signed_checksum, _, signed_encryption, signed_kms_key = _hash_object(
            client, config.bucket, signed_key
        )
        if (
            signed_size != len(payload)
            or signed_checksum != checksum
            or (require_kms and (signed_encryption != "aws:kms" or not signed_kms_key))
        ):
            raise MigrationError("signed object integrity/encryption check failed")
        try:
            anonymous.get_object(Bucket=config.bucket, Key=key)
        except ClientError as exc:
            if _error_status(exc) not in {401, 403}:
                raise MigrationError(
                    "anonymous object denial returned an unexpected status"
                ) from exc
        else:
            raise MigrationError("smoke object is anonymously readable")
        for temporary_key in sorted(written):
            client.delete_object(Bucket=config.bucket, Key=temporary_key)
            try:
                client.head_object(Bucket=config.bucket, Key=temporary_key)
            except ClientError as exc:
                if not _not_found(exc):
                    raise MigrationError("smoke object deletion could not be verified") from exc
            else:
                raise MigrationError("smoke object still exists after deletion")
        written.clear()
        return {
            "status": "verified",
            "bucket_private": True,
            "copy_roundtrip": True,
            "kms_encryption": require_kms,
            "roundtrip_sha256": checksum,
            "signed_post_get": True,
            "temporary_object_deleted": True,
        }
    except (BotoCoreError, ClientError, OSError) as exc:
        raise MigrationError("storage smoke failed") from exc
    finally:
        for temporary_key in written:
            try:
                client.delete_object(Bucket=config.bucket, Key=temporary_key)
            except CLEANUP_ERRORS:
                pass


def _workers(value: str) -> int:
    parsed = int(value)
    if parsed < 1 or parsed > 8:
        raise argparse.ArgumentTypeError("workers must be between 1 and 8")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    smoke_parser = subcommands.add_parser("smoke")
    smoke_parser.add_argument("--side", choices=("source", "target"), required=True)
    inventory_parser = subcommands.add_parser("inventory")
    inventory_parser.add_argument("--side", choices=("source", "target"), required=True)
    inventory_parser.add_argument("--manifest", type=Path, required=True)
    inventory_parser.add_argument("--workers", type=_workers, default=DEFAULT_WORKERS)
    migrate_parser = subcommands.add_parser("migrate")
    migrate_parser.add_argument("--source-manifest", type=Path, required=True)
    migrate_parser.add_argument("--result", type=Path, required=True)
    migrate_parser.add_argument("--work-root", type=Path, required=True)
    migrate_parser.add_argument("--workers", type=_workers, default=DEFAULT_WORKERS)
    compare_parser = subcommands.add_parser("compare")
    compare_parser.add_argument("--source-manifest", type=Path, required=True)
    compare_parser.add_argument("--target-manifest", type=Path, required=True)
    compare_parser.add_argument("--result", type=Path, required=True)
    summarize_parser = subcommands.add_parser("summarize")
    summarize_parser.add_argument("--manifest", type=Path, required=True)
    reconcile_parser = subcommands.add_parser("reconcile-listing")
    reconcile_parser.add_argument("--side", choices=("source", "target"), required=True)
    reconcile_parser.add_argument("--manifest", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        if arguments.command == "smoke":
            prefix = "SMC_INFRA2_SOURCE_S3" if arguments.side == "source" else "SMC_S3"
            result = smoke(
                StorageConfig.from_environment(prefix, require_https=arguments.side == "target"),
                require_kms=arguments.side == "target",
            )
        elif arguments.command == "inventory":
            prefix = "SMC_INFRA2_SOURCE_S3" if arguments.side == "source" else "SMC_S3"
            result = inventory(
                StorageConfig.from_environment(prefix, require_https=arguments.side == "target"),
                arguments.manifest,
                workers=arguments.workers,
            )
        elif arguments.command == "migrate":
            result = migrate(
                StorageConfig.from_environment("SMC_INFRA2_SOURCE_S3", require_https=False),
                StorageConfig.from_environment("SMC_S3", require_https=True),
                arguments.source_manifest,
                arguments.result,
                arguments.work_root,
                workers=arguments.workers,
            )
        elif arguments.command == "compare":
            result = compare_manifests(
                arguments.source_manifest, arguments.target_manifest, arguments.result
            )
        elif arguments.command == "summarize":
            result = summarize_manifest(arguments.manifest)
        else:
            prefix = "SMC_INFRA2_SOURCE_S3" if arguments.side == "source" else "SMC_S3"
            result = reconcile_listing(
                StorageConfig.from_environment(prefix, require_https=arguments.side == "target"),
                arguments.manifest,
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (MigrationError, ValueError) as exc:
        print(f"INFRA-2 storage operation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
