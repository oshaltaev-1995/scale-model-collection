#!/usr/bin/env python3
"""Interactively install the Yandex S3 key pair without echo or argv exposure."""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import stat
import sys
from pathlib import Path

ROOT = Path("/etc/omaverstas/secrets")
MAX_BYTES = 4096
PAIRS = {
    "target": ("s3_access_key", "s3_secret_key"),
    "source": ("infra2_source_s3_access_key", "infra2_source_s3_secret_key"),
}


def _validate(value: str, *, label: str) -> bytes:
    encoded = value.encode("utf-8")
    if (
        not encoded
        or len(encoded) > MAX_BYTES
        or any(character in value for character in "\r\n\x00")
    ):
        raise ValueError(f"{label} must be one bounded nonempty line")
    return encoded


def _install_pair(
    root: Path,
    access_key: bytes,
    secret_key: bytes,
    *,
    names: tuple[str, str] = PAIRS["target"],
    owner_uid: int = 0,
    owner_gid: int = 0,
) -> None:
    metadata = root.stat()
    if (
        root.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != owner_uid
        or metadata.st_gid != owner_gid
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise ValueError("production secret root must be root:root 0700")
    targets = [root / name for name in names]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise FileExistsError("storage credential already exists; use reviewed rotation procedure")
    temporary: list[Path] = []
    installed: list[Path] = []
    try:
        for name, value in zip(names, (access_key, secret_key), strict=True):
            path = root / f".{name}.{secrets.token_hex(8)}.tmp"
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as output:
                output.write(value)
                output.flush()
                os.fsync(output.fileno())
            os.chown(path, owner_uid, owner_gid)
            os.chmod(path, 0o600)
            temporary.append(path)
        for source, target in zip(temporary, targets, strict=True):
            os.link(source, target)
            installed.append(target)
        directory = os.open(root, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        for path in installed:
            path.unlink(missing_ok=True)
        raise
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", choices=sorted(PAIRS), default="target")
    arguments = parser.parse_args()
    if os.geteuid() != 0:
        print("run through sudo in a trusted interactive VPS terminal", file=sys.stderr)
        return 2
    if not sys.stdin.isatty():
        print("an interactive terminal is required", file=sys.stderr)
        return 2
    try:
        label = "Yandex target" if arguments.pair == "target" else "Garage source"
        access_key = _validate(getpass.getpass(f"{label} S3 Access Key ID: "), label="access key")
        secret_key = _validate(
            getpass.getpass(f"{label} S3 Secret Access Key: "), label="secret key"
        )
        confirmation = getpass.getpass(f"Repeat {label} S3 Secret Access Key: ")
        if secret_key != _validate(confirmation, label="secret confirmation"):
            raise ValueError("secret key confirmation does not match")
        _install_pair(ROOT, access_key, secret_key, names=PAIRS[arguments.pair])
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"credential installation failed: {exc}", file=sys.stderr)
        return 1
    print("installed storage credential pair as root-owned 0600 files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
