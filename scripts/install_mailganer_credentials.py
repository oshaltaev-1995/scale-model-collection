#!/usr/bin/env python3
"""Install the dedicated Mailganer API key through hidden operator prompts."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

from p7_9_secret_file import _write_new

SECRET_ROOT = Path("/etc/omaverstas/secrets")
SECRET_NAME = "mailganer_api_key"  # noqa: S105 - filename, never credential material
MIN_API_KEY_BYTES = 16


def _prompt(label: str) -> bytes:
    value = getpass.getpass(label).encode()
    if (
        len(value) < MIN_API_KEY_BYTES
        or len(value) > 4096
        or any(byte in value for byte in b"\r\n\x00")
    ):
        raise ValueError(
            f"API key must be one bounded value of at least {MIN_API_KEY_BYTES} UTF-8 bytes"
        )
    if any(marker in value.lower() for marker in (b"placeholder", b"change-me", b"test-only")):
        raise ValueError("API key must not be a placeholder")
    return value


def main() -> int:
    if os.geteuid() != 0:
        print("credential installation must run as root", file=sys.stderr)
        return 1
    target = SECRET_ROOT / SECRET_NAME
    if target.exists() or target.is_symlink():
        print("Mailganer credential file already exists; use reviewed rotation", file=sys.stderr)
        return 1
    try:
        api_key = _prompt("Mailganer SMTP API key: ")
        repeated = _prompt("Repeat Mailganer SMTP API key: ")
        if api_key != repeated:
            raise ValueError("API keys do not match")
        _write_new(SECRET_ROOT, SECRET_NAME, api_key)
    except (EOFError, KeyboardInterrupt, OSError, ValueError) as exc:
        print(f"Mailganer credential installation failed: {exc}", file=sys.stderr)
        return 1
    print("installed dedicated Mailganer credential as a root-owned 0600 file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
