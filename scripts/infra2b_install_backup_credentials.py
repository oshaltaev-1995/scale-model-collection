#!/usr/bin/env python3
"""Interactively install Cloud.ru backup credentials and nonsecret configuration."""

from __future__ import annotations

import getpass
import grp
import os
import re
import secrets
import stat
import sys
from pathlib import Path

SECRET_ROOT = Path("/etc/omaverstas/secrets")
CONFIG_ROOT = Path("/etc/omaverstas")
CONFIG_PATH = CONFIG_ROOT / "backup.env"
ENDPOINT = "https://s3.cloud.ru"
REGION = "ru-central-1"
MAX_SECRET_BYTES = 4096
BUCKET = re.compile(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]\Z")
SECRET_FILES = {
    "access": "backup_destination_s3_access_key",
    "secret": "backup_destination_s3_secret_key",
    "password": "backup_repository_password",
}


def _validate_secret(value: str, *, label: str) -> bytes:
    encoded = value.encode("utf-8")
    if (
        not encoded
        or len(encoded) > MAX_SECRET_BYTES
        or any(character in value for character in "\r\n\x00")
    ):
        raise ValueError(f"{label} must be one bounded nonempty line")
    return encoded


def _validate_identifier(value: str, *, label: str) -> str:
    stripped = value.strip()
    _validate_secret(stripped, label=label)
    return stripped


def _assemble_access_key(tenant: str, key_id: str) -> bytes:
    if ":" in tenant:
        raise ValueError("Tenant ID must not contain the access-key separator")
    if key_id.startswith(f"{tenant}:") or key_id.startswith(f"{tenant}."):
        assembled = key_id
    elif ":" in key_id:
        raise ValueError("assembled Key ID does not match the entered Tenant ID")
    else:
        assembled = f"{tenant}:{key_id}"
    return _validate_secret(assembled, label="assembled access key")


def _validate_bucket(value: str) -> str:
    if not BUCKET.fullmatch(value) or ".." in value:
        raise ValueError("bucket name has an unsupported format")
    return value


def _validate_directory(path: Path, *, uid: int, gid: int, mode: int, label: str) -> None:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != uid
        or metadata.st_gid != gid
        or stat.S_IMODE(metadata.st_mode) != mode
    ):
        raise ValueError(f"{label} must have the expected owner and mode")


def _atomic_install(
    path: Path,
    value: bytes,
    *,
    uid: int,
    gid: int,
    mode: int,
) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError("backup activation file exists; use reviewed rotation procedure")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    installed = False
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(value)
            output.flush()
            os.fsync(output.fileno())
        os.chown(temporary, uid, gid)
        os.chmod(temporary, mode)
        os.link(temporary, path)
        installed = True
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        if installed:
            path.unlink(missing_ok=True)
        raise
    finally:
        temporary.unlink(missing_ok=True)


def _install_activation(
    *,
    secret_root: Path,
    config_path: Path,
    access_key: bytes,
    secret_key: bytes,
    repository_password: bytes,
    bucket: str,
    root_uid: int = 0,
    root_gid: int = 0,
    operator_gid: int,
) -> None:
    _validate_directory(
        secret_root, uid=root_uid, gid=root_gid, mode=0o700, label="production secret root"
    )
    _validate_directory(
        config_path.parent,
        uid=root_uid,
        gid=operator_gid,
        mode=0o750,
        label="production configuration root",
    )
    targets = [secret_root / name for name in SECRET_FILES.values()] + [config_path]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise FileExistsError("backup activation file exists; use reviewed rotation procedure")
    installed: list[Path] = []
    try:
        for name, value in (
            (SECRET_FILES["access"], access_key),
            (SECRET_FILES["secret"], secret_key),
            (SECRET_FILES["password"], repository_password),
        ):
            path = secret_root / name
            _atomic_install(path, value, uid=root_uid, gid=root_gid, mode=0o600)
            installed.append(path)
        config = (
            f"SMC_BACKUP_REPOSITORY=s3:{ENDPOINT}/{bucket}/restic\n"
            f"SMC_BACKUP_S3_ENDPOINT_URL={ENDPOINT}\n"
            f"SMC_BACKUP_S3_REGION={REGION}\n"
            f"SMC_BACKUP_BUCKET={bucket}\n"
            "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE="
            "/etc/omaverstas/secrets/backup_repository_password\n"
            "SMC_HOST_BACKUP_SOURCE_S3_ACCESS_KEY_FILE="
            "/etc/omaverstas/secrets/s3_access_key\n"
            "SMC_HOST_BACKUP_SOURCE_S3_SECRET_KEY_FILE="
            "/etc/omaverstas/secrets/s3_secret_key\n"
            "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE="
            "/etc/omaverstas/secrets/backup_destination_s3_access_key\n"
            "SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE="
            "/etc/omaverstas/secrets/backup_destination_s3_secret_key\n"
        ).encode()
        _atomic_install(config_path, config, uid=root_uid, gid=operator_gid, mode=0o640)
        installed.append(config_path)
    except BaseException:
        for path in reversed(installed):
            path.unlink(missing_ok=True)
        raise


def main() -> int:
    if os.geteuid() != 0:
        print("run through sudo in a trusted interactive VPS terminal", file=sys.stderr)
        return 2
    if not sys.stdin.isatty():
        print("an interactive terminal is required", file=sys.stderr)
        return 2
    try:
        tenant = _validate_identifier(getpass.getpass("Cloud.ru Tenant ID: "), label="Tenant ID")
        key_id = _validate_identifier(getpass.getpass("Cloud.ru Key ID: "), label="Key ID")
        key_secret = _validate_secret(getpass.getpass("Cloud.ru Key Secret: "), label="Key Secret")
        if key_secret != _validate_secret(
            getpass.getpass("Repeat Cloud.ru Key Secret: "), label="Key Secret confirmation"
        ):
            raise ValueError("Key Secret confirmation does not match")
        repository_password = _validate_secret(
            getpass.getpass("New restic repository password: "),
            label="restic repository password",
        )
        if len(repository_password) < 32:
            raise ValueError("restic repository password must contain at least 32 UTF-8 bytes")
        if repository_password != _validate_secret(
            getpass.getpass("Repeat restic repository password: "),
            label="restic repository password confirmation",
        ):
            raise ValueError("restic repository password confirmation does not match")
        bucket = _validate_bucket(input("Cloud.ru private backup bucket name: ").strip())
        operator_gid = grp.getgrnam("omaverstas").gr_gid
        _install_activation(
            secret_root=SECRET_ROOT,
            config_path=CONFIG_PATH,
            access_key=_assemble_access_key(tenant, key_id),
            secret_key=key_secret,
            repository_password=repository_password,
            bucket=bucket,
            operator_gid=operator_gid,
        )
    except (FileExistsError, KeyError, OSError, ValueError) as exc:
        print(f"backup credential installation failed: {exc}", file=sys.stderr)
        return 1
    print("installed Cloud.ru backup credentials and nonsecret configuration")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
