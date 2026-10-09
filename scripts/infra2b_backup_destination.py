#!/usr/bin/env python3
"""Verify the Cloud.ru backup destination without exposing credentials or object names."""

# ruff: noqa: S603, S607 - fixed restic binary with structured arguments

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
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import boto3  # type: ignore[import-untyped]
from botocore import UNSIGNED  # type: ignore[import-untyped]
from botocore.client import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

CONFIG_PATH = Path("/etc/omaverstas/backup.env")
MAX_BYTES = 16 * 1024
SMOKE_PREFIX = "infra2b-smoke/"
REQUIRED_CONFIG = {
    "SMC_BACKUP_REPOSITORY",
    "SMC_BACKUP_S3_ENDPOINT_URL",
    "SMC_BACKUP_S3_REGION",
    "SMC_BACKUP_BUCKET",
    "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE",
    "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE",
    "SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE",
}


class ActivationError(RuntimeError):
    """Safe destination verification failure."""


def _load_config(path: Path = CONFIG_PATH) -> dict[str, str]:
    try:
        metadata = path.stat()
        if path.is_symlink() or not stat.S_ISREG(metadata.st_mode):
            raise ActivationError("backup configuration is not a regular file")
        if metadata.st_uid != 0 or stat.S_IMODE(metadata.st_mode) & 0o027:
            raise ActivationError("backup configuration permissions are too broad")
        values: dict[str, str] = {}
        for raw in path.read_text(encoding="utf-8").splitlines():
            if not raw or raw.startswith("#"):
                continue
            name, separator, value = raw.partition("=")
            if not separator or not name or not value or name in values:
                raise ActivationError("backup configuration is invalid")
            values[name] = value
    except (OSError, UnicodeDecodeError) as exc:
        raise ActivationError("backup configuration is unavailable") from exc
    missing = sorted(REQUIRED_CONFIG - values.keys())
    if missing:
        raise ActivationError("backup configuration is incomplete")
    return values


def _secret(path_value: str) -> str:
    path = Path(path_value)
    try:
        metadata = path.stat()
        if path.is_symlink() or not stat.S_ISREG(metadata.st_mode):
            raise ActivationError("backup secret is not a regular file")
        if metadata.st_uid != 0 or stat.S_IMODE(metadata.st_mode) != 0o600:
            raise ActivationError("backup secret permissions are invalid")
        value = path.read_bytes()
    except OSError as exc:
        raise ActivationError("backup secret is unavailable") from exc
    value = value.rstrip(b"\r\n")
    if not value or len(value) > MAX_BYTES:
        raise ActivationError("backup secret length is invalid")
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ActivationError("backup secret is not UTF-8 text") from exc


def _client(config: dict[str, str], *, anonymous: bool = False) -> Any:
    common: dict[str, Any] = {
        "endpoint_url": config["SMC_BACKUP_S3_ENDPOINT_URL"].rstrip("/"),
        "region_name": config["SMC_BACKUP_S3_REGION"],
        "config": Config(
            signature_version=UNSIGNED if anonymous else "s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=10,
            read_timeout=60,
            retries={"max_attempts": 4, "mode": "standard"},
        ),
    }
    if not anonymous:
        common.update(
            aws_access_key_id=_secret(config["SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE"]),
            aws_secret_access_key=_secret(config["SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE"]),
        )
    return boto3.client("s3", **common)


def _denied(operation: Any) -> bool:
    try:
        operation()
    except ClientError as exc:
        status = int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0))
        if 400 <= status < 500:
            return True
        raise ActivationError("anonymous verification returned a service error") from exc
    except BotoCoreError as exc:
        raise ActivationError("anonymous verification transport failed") from exc
    return False


def smoke(authenticated: Any, anonymous: Any, bucket: str) -> dict[str, Any]:
    key = f"{SMOKE_PREFIX}{secrets.token_hex(16)}"
    payload = secrets.token_bytes(4096)
    expected = hashlib.sha256(payload).hexdigest()
    created = False
    try:
        authenticated.head_bucket(Bucket=bucket)
        authenticated.list_objects_v2(Bucket=bucket, MaxKeys=1)
        authenticated.put_object(
            Bucket=bucket,
            Key=key,
            Body=payload,
            ContentType="application/octet-stream",
        )
        created = True
        response = authenticated.get_object(Bucket=bucket, Key=key)
        actual = hashlib.sha256(response["Body"].read()).hexdigest()
        if actual != expected:
            raise ActivationError("backup destination round-trip checksum mismatch")
        private = _denied(lambda: anonymous.get_object(Bucket=bucket, Key=key)) and _denied(
            lambda: anonymous.list_objects_v2(Bucket=bucket, MaxKeys=1)
        )
        if not private:
            raise ActivationError("backup destination anonymous access was not denied")
    finally:
        if created:
            authenticated.delete_object(Bucket=bucket, Key=key)
    if created:
        try:
            authenticated.head_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            status = int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0))
            if status != 404:
                raise ActivationError(
                    "backup destination smoke cleanup could not be verified"
                ) from exc
        else:
            raise ActivationError("backup destination smoke object was not deleted")
    return {
        "status": "verified",
        "bucket_private": True,
        "list_write_read_delete": True,
        "roundtrip_sha256": expected,
        "temporary_object_deleted": True,
    }


def _repository_parts(config: dict[str, str]) -> tuple[str, str]:
    repository = config["SMC_BACKUP_REPOSITORY"]
    if not repository.startswith("s3:"):
        raise ActivationError("backup repository is not S3")
    parsed = urlsplit(repository[3:])
    parts = parsed.path.strip("/").split("/", 1)
    if parsed.scheme != "https" or len(parts) != 2:
        raise ActivationError("backup repository URL is invalid")
    if parts[0] != config["SMC_BACKUP_BUCKET"]:
        raise ActivationError("backup repository bucket does not match configuration")
    return parts[0], parts[1].rstrip("/")


def _run(
    command: list[str], *, environment: dict[str, str], expected_failure: bool = False
) -> None:
    result = subprocess.run(
        command, env=environment, capture_output=True, check=False, timeout=1800
    )
    if expected_failure:
        if result.returncode == 0:
            raise ActivationError("intentional repository corruption was not detected")
        return
    if result.returncode:
        raise ActivationError(f"{Path(command[0]).name} failed with exit code {result.returncode}")


def _delete_prefix(client: Any, bucket: str, prefix: str) -> int:
    paginator = client.get_paginator("list_objects_v2")
    pending: list[dict[str, str]] = []
    deleted = 0

    def flush() -> None:
        nonlocal deleted
        if not pending:
            return
        response = client.delete_objects(
            Bucket=bucket,
            Delete={"Objects": pending, "Quiet": True},
        )
        if response.get("Errors"):
            raise ActivationError("temporary object cleanup was rejected")
        deleted += len(pending)
        pending.clear()

    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for item in page.get("Contents", []):
            pending.append({"Key": str(item["Key"])})
            if len(pending) == 1000:
                flush()
    flush()
    return deleted


def cleanup_smoke_objects(config: dict[str, str], client: Any) -> dict[str, Any]:
    bucket = config["SMC_BACKUP_BUCKET"]
    deleted = _delete_prefix(client, bucket, SMOKE_PREFIX)
    remaining = client.list_objects_v2(Bucket=bucket, Prefix=SMOKE_PREFIX, MaxKeys=1)
    if remaining.get("KeyCount", 0):
        raise ActivationError("temporary smoke object cleanup could not be verified")
    return {
        "status": "verified",
        "deleted_object_count": deleted,
        "temporary_prefix_empty": True,
    }


def corruption_smoke(config: dict[str, str], client: Any) -> dict[str, Any]:
    bucket, canonical_prefix = _repository_parts(config)
    test_prefix = f"{canonical_prefix}/infra2b-corruption-{secrets.token_hex(12)}"
    repository = f"s3:{config['SMC_BACKUP_S3_ENDPOINT_URL'].rstrip('/')}/{bucket}/{test_prefix}"
    environment = os.environ.copy()
    environment.update(
        RESTIC_REPOSITORY=repository,
        RESTIC_PASSWORD_FILE=config["SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE"],
        AWS_ACCESS_KEY_ID=_secret(config["SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE"]),
        AWS_SECRET_ACCESS_KEY=_secret(config["SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE"]),
        AWS_DEFAULT_REGION=config["SMC_BACKUP_S3_REGION"],
    )
    try:
        with tempfile.TemporaryDirectory(prefix="infra2b-corruption-") as temporary:
            root = Path(temporary)
            sample = root / "sample.bin"
            sample.write_bytes(secrets.token_bytes(256 * 1024))
            _run(["restic", "init", "--repository-version", "2"], environment=environment)
            _run(["restic", "backup", str(sample)], environment=environment)
            _run(["restic", "check", "--read-data"], environment=environment)
        response = client.list_objects_v2(Bucket=bucket, Prefix=f"{test_prefix}/data/", MaxKeys=1)
        contents = response.get("Contents", [])
        if len(contents) != 1:
            raise ActivationError("temporary restic data pack was not found")
        key = str(contents[0]["Key"])
        data = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        if not data:
            raise ActivationError("temporary restic data pack is empty")
        client.put_object(Bucket=bucket, Key=key, Body=bytes([data[0] ^ 1]) + data[1:])
        _run(["restic", "check", "--read-data"], environment=environment, expected_failure=True)
    finally:
        _delete_prefix(client, bucket, f"{test_prefix}/")
    remaining = client.list_objects_v2(Bucket=bucket, Prefix=f"{test_prefix}/", MaxKeys=1)
    if remaining.get("KeyCount", 0):
        raise ActivationError("temporary corruption-test repository was not deleted")
    return {
        "status": "verified",
        "corruption_detected": True,
        "temporary_repository_deleted": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("smoke", "cleanup-smoke", "corruption-smoke"))
    arguments = parser.parse_args()
    try:
        config = _load_config()
        authenticated = _client(config)
        if arguments.command == "smoke":
            result = smoke(
                authenticated,
                _client(config, anonymous=True),
                config["SMC_BACKUP_BUCKET"],
            )
        elif arguments.command == "cleanup-smoke":
            result = cleanup_smoke_objects(config, authenticated)
        else:
            result = corruption_smoke(config, authenticated)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ActivationError, BotoCoreError, ClientError, OSError, ValueError) as exc:
        if isinstance(exc, ClientError):
            response = exc.response
            error = response.get("Error", {})
            metadata = response.get("ResponseMetadata", {})
            detail = (
                f"ClientError operation={exc.operation_name} "
                f"status={int(metadata.get('HTTPStatusCode', 0))} "
                f"code={str(error.get('Code', 'Unknown'))[:64]}"
            )
        elif isinstance(exc, ActivationError):
            detail = str(exc)
        else:
            detail = type(exc).__name__
        print(f"INFRA-2B backup destination operation failed: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
