#!/usr/bin/env python3
"""Install the dedicated Postbox static key pair through hidden operator prompts."""

from __future__ import annotations

import getpass
import os
import re
import sys
from pathlib import Path

from p7_9_secret_file import _write_new

SECRET_ROOT = Path("/etc/omaverstas/secrets")
ACCESS_KEY_NAME = "yandex_postbox_access_key_id"
SECRET_KEY_NAME = "yandex_postbox_secret_access_key"


def _prompt(label: str) -> bytes:
    value = getpass.getpass(label).encode()
    if (
        len(value) < 16
        or len(value) > 4096
        or any(byte in value for byte in b"\r\n\x00")
    ):
        raise ValueError("credential must be one bounded nonempty value")
    if any(
        marker in value.lower()
        for marker in (b"placeholder", b"change-me", b"test-only")
    ):
        raise ValueError("credential must not be a placeholder")
    return value


def main() -> int:
    if os.geteuid() != 0:
        print("credential installation must run as root", file=sys.stderr)
        return 1
    targets = (SECRET_ROOT / ACCESS_KEY_NAME, SECRET_ROOT / SECRET_KEY_NAME)
    if any(target.exists() or target.is_symlink() for target in targets):
        print(
            "Postbox credential file already exists; use reviewed rotation",
            file=sys.stderr,
        )
        return 1
    try:
        access_key = _prompt("Yandex Cloud Postbox static Access Key ID: ")
        secret_key = _prompt("Yandex Cloud Postbox static Secret Access Key: ")
        repeated = _prompt("Repeat Yandex Cloud Postbox static Secret Access Key: ")
        if re.fullmatch(rb"YC[a-zA-Z0-9_-]{23}", access_key) is None:
            raise ValueError("Access Key ID has an unsupported format")
        if re.fullmatch(rb"YC[a-zA-Z0-9_-]{38}", secret_key) is None:
            raise ValueError("Secret Access Key has an unsupported format")
        if secret_key != repeated:
            raise ValueError("secret access keys do not match")
        _write_new(SECRET_ROOT, ACCESS_KEY_NAME, access_key)
        _write_new(SECRET_ROOT, SECRET_KEY_NAME, secret_key)
    except (EOFError, KeyboardInterrupt, OSError, ValueError) as exc:
        print(f"Postbox credential installation failed: {exc}", file=sys.stderr)
        return 1
    print(
        "installed dedicated Yandex Cloud Postbox credentials as root-owned 0600 files"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
