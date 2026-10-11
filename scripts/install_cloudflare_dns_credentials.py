#!/usr/bin/env python3
"""Interactively install the zone-scoped Cloudflare token used only by Certbot."""

from __future__ import annotations

import getpass
import os
import re
import secrets
import stat
import sys
from pathlib import Path

SECRET_ROOT = Path("/etc/omaverstas/secrets")
CREDENTIAL_PATH = SECRET_ROOT / "cloudflare_dns.ini"
MAX_SECRET_BYTES = 4096
TOKEN = re.compile(r"[A-Za-z0-9_-]{20,512}\Z")


def _credential_payload(value: str) -> bytes:
    token = value.strip()
    encoded = token.encode("utf-8")
    if (
        not TOKEN.fullmatch(token)
        or len(encoded) > MAX_SECRET_BYTES
        or any(character in token for character in "\r\n\x00")
    ):
        raise ValueError("Cloudflare API token has an unsupported format")
    return f"dns_cloudflare_api_token = {token}\n".encode()


def _validate_secret_root(path: Path, *, uid: int, gid: int) -> None:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != uid
        or metadata.st_gid != gid
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise ValueError("production secret root must be root-owned mode 0700")


def _atomic_install(
    path: Path,
    value: bytes,
    *,
    uid: int = 0,
    gid: int = 0,
) -> None:
    _validate_secret_root(path.parent, uid=uid, gid=gid)
    if path.exists() or path.is_symlink():
        raise FileExistsError("Cloudflare credential exists; use a reviewed rotation procedure")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    installed = False
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(value)
            output.flush()
            os.fsync(output.fileno())
        os.chown(temporary, uid, gid)
        os.chmod(temporary, 0o600)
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


def main() -> int:
    if os.geteuid() != 0:
        print("run through sudo in a trusted interactive VPS terminal", file=sys.stderr)
        return 2
    if not sys.stdin.isatty():
        print("an interactive terminal is required", file=sys.stderr)
        return 2
    try:
        token = getpass.getpass("Cloudflare zone-scoped DNS API token: ")
        confirmation = getpass.getpass("Repeat Cloudflare zone-scoped DNS API token: ")
        if token != confirmation:
            raise ValueError("Cloudflare API token confirmation does not match")
        _atomic_install(CREDENTIAL_PATH, _credential_payload(token))
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"Cloudflare credential installation failed: {exc}", file=sys.stderr)
        return 1
    print(f"installed protected Certbot credential: {CREDENTIAL_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
