#!/usr/bin/env python3
"""Interactively install dedicated Cloud.ru erasure-journal credentials."""

from __future__ import annotations

import base64
import getpass
import grp
import os
import secrets
import stat
import sys
from pathlib import Path

SECRET_ROOT = Path("/etc/omaverstas/secrets")
CONFIG_ROOT = Path("/etc/omaverstas")
CONFIG_PATH = CONFIG_ROOT / "erasure-journal.env"
JOURNAL_STATE = Path("/var/lib/omaverstas/erasure-journal")
RECOVERY_PATH = JOURNAL_STATE / "recovery" / "integrity-key-v1.txt"
PRIVACY_STATE = Path("/var/lib/omaverstas/privacy-quarantine")
ENDPOINT = "https://s3.cloud.ru"
REGION = "ru-central-1"
BUCKET = "omaverstas-production-erasure-journal"
MAX_SECRET_BYTES = 4096
FILES = {
    "access": SECRET_ROOT / "erasure_journal_s3_access_key",
    "secret": SECRET_ROOT / "erasure_journal_s3_secret_key",
    "integrity": SECRET_ROOT / "erasure_journal_integrity_key_v1",
}


def _validate_line(value: str, *, label: str) -> bytes:
    encoded = value.encode("utf-8")
    if (
        not encoded
        or len(encoded) > MAX_SECRET_BYTES
        or any(character in value for character in "\r\n\x00")
    ):
        raise ValueError(f"{label} must be one bounded nonempty line")
    return encoded


def _assemble_access_key(tenant: str, key_id: str) -> bytes:
    tenant = tenant.strip()
    key_id = key_id.strip()
    _validate_line(tenant, label="Tenant ID")
    _validate_line(key_id, label="Key ID")
    if ":" in tenant:
        raise ValueError("Tenant ID must not contain the access-key separator")
    if key_id.startswith(f"{tenant}:") or key_id.startswith(f"{tenant}."):
        assembled = key_id
    elif ":" in key_id:
        raise ValueError("assembled Key ID does not match the entered Tenant ID")
    else:
        assembled = f"{tenant}:{key_id}"
    return _validate_line(assembled, label="assembled access key")


def _validate_directory(path: Path, *, uid: int, gid: int, mode: int) -> None:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != uid
        or metadata.st_gid != gid
        or stat.S_IMODE(metadata.st_mode) != mode
    ):
        raise ValueError(f"protected directory has unexpected owner/mode: {path}")


def _atomic_install(path: Path, value: bytes, *, uid: int, gid: int, mode: int) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError("journal activation file exists; use a reviewed rotation procedure")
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


def _install(
    *,
    access_key: bytes,
    secret_key: bytes,
    operator_gid: int,
    root_uid: int = 0,
    root_gid: int = 0,
) -> None:
    _validate_directory(SECRET_ROOT, uid=root_uid, gid=root_gid, mode=0o700)
    _validate_directory(CONFIG_ROOT, uid=root_uid, gid=operator_gid, mode=0o750)
    JOURNAL_STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chown(JOURNAL_STATE, root_uid, root_gid)
    os.chmod(JOURNAL_STATE, 0o700)
    RECOVERY_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chown(RECOVERY_PATH.parent, root_uid, root_gid)
    os.chmod(RECOVERY_PATH.parent, 0o700)
    PRIVACY_STATE.mkdir(mode=0o750, parents=True, exist_ok=True)
    os.chown(PRIVACY_STATE, root_uid, operator_gid)
    os.chmod(PRIVACY_STATE, 0o750)  # noqa: S103 - canonical root/operator state directory
    integrity_value = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=")
    config = (
        f"SMC_ERASURE_JOURNAL_ENDPOINT_URL={ENDPOINT}\n"
        f"SMC_ERASURE_JOURNAL_REGION={REGION}\n"
        f"SMC_ERASURE_JOURNAL_BUCKET={BUCKET}\n"
        "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE="
        "/etc/omaverstas/secrets/erasure_journal_s3_access_key\n"
        "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE="
        "/etc/omaverstas/secrets/erasure_journal_s3_secret_key\n"
        "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE="
        "/etc/omaverstas/secrets/erasure_journal_integrity_key_v1\n"
        "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_ID=v1\n"
        "SMC_ERASURE_JOURNAL_RETENTION_DAYS=730\n"
        "SMC_PRIVACY_STATE_DIR=/var/lib/omaverstas/privacy-quarantine\n"
    ).encode()
    targets = [*FILES.values(), CONFIG_PATH, RECOVERY_PATH]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise FileExistsError("journal activation file exists; use a reviewed rotation procedure")
    installed: list[Path] = []
    try:
        for path, value, mode in (
            (FILES["access"], access_key, 0o600),
            (FILES["secret"], secret_key, 0o600),
            (FILES["integrity"], integrity_value, 0o600),
            (CONFIG_PATH, config, 0o640),
            (RECOVERY_PATH, integrity_value, 0o400),
        ):
            gid = operator_gid if path == CONFIG_PATH else root_gid
            _atomic_install(path, value, uid=root_uid, gid=gid, mode=mode)
            installed.append(path)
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
        tenant = getpass.getpass("Cloud.ru journal Tenant ID: ")
        key_id = getpass.getpass("Cloud.ru journal Key ID: ")
        secret_key = _validate_line(
            getpass.getpass("Cloud.ru journal Key Secret: "), label="Key Secret"
        )
        if secret_key != _validate_line(
            getpass.getpass("Repeat Cloud.ru journal Key Secret: "),
            label="Key Secret confirmation",
        ):
            raise ValueError("Key Secret confirmation does not match")
        _install(
            access_key=_assemble_access_key(tenant, key_id),
            secret_key=secret_key,
            operator_gid=grp.getgrnam("omaverstas").gr_gid,
        )
    except (FileExistsError, KeyError, OSError, ValueError) as exc:
        print(f"journal credential installation failed: {exc}", file=sys.stderr)
        return 1
    print("installed dedicated journal credentials, configuration and recovery-key copy")
    print(f"offline backup required from protected file: {RECOVERY_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
