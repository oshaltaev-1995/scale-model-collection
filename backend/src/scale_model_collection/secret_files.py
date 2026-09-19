"""Bounded, non-logging reads for operator-mounted one-line secrets."""

import os
import re
import stat
from pathlib import Path

from sqlalchemy.engine import URL

MAX_SECRET_BYTES = 4096


def read_secret_file(path: str, *, name: str) -> str:
    """Read a regular, owner-only file without following a final symlink.

    A single terminal LF or CRLF is removed; other bytes are not silently stripped.
    Errors identify the configuration name, never the path or secret content.
    """

    if not Path(path).is_absolute():
        raise ValueError(f"{name} must be an absolute secret-file path")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError:
        raise ValueError(f"{name} secret file is unavailable") from None
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError(f"{name} secret file must be regular")
        if metadata.st_mode & 0o077 or not metadata.st_mode & 0o400:
            raise ValueError(f"{name} secret file must be owner-readable only")
        with os.fdopen(descriptor, "rb", closefd=False) as source:
            raw = source.read(MAX_SECRET_BYTES + 1)
    finally:
        os.close(descriptor)
    if len(raw) > MAX_SECRET_BYTES:
        raise ValueError(f"{name} secret file exceeds {MAX_SECRET_BYTES} bytes")
    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    elif raw.endswith(b"\n"):
        raw = raw[:-1]
    if not raw or b"\n" in raw or b"\r" in raw or b"\x00" in raw:
        raise ValueError(f"{name} secret file must contain one nonempty line")
    try:
        value = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{name} secret file must be UTF-8") from None
    if not value.strip() or value != value.strip():
        raise ValueError(f"{name} secret file has blank or surrounding whitespace")
    lowered = value.casefold()
    if lowered in {"password", "secret", "example", "development", "test"} or any(
        marker in lowered
        for marker in ("change-me", "changeme", "placeholder", "test-only", "<", ">")
    ):
        raise ValueError(f"{name} secret file contains a placeholder")
    return value


def deployed_database_url(
    *, host: str, database: str, role: str, password: str, environment: str | None = None
) -> str:
    """Encode a role-specific URL without string-concatenating a password."""

    if role not in {"smc_runtime", "smc_migration"}:
        raise ValueError("unsupported database role")
    if re.fullmatch(r"[a-zA-Z0-9.-]+", host) is None:
        raise ValueError("database host must be a plain hostname")
    if re.fullmatch(r"[a-z][a-z0-9_]{0,62}", database) is None:
        raise ValueError("database name must be a safe identifier")
    if environment in {"staging", "production"}:
        if host.casefold() in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("deployed database host must not be loopback")
        if database == "smc_test" or database.startswith("test_") or database.endswith("_test"):
            raise ValueError("deployed database name must not be a test database")
        has_staging_marker = "staging" in database.split("_")
        if environment == "staging" and not has_staging_marker:
            raise ValueError("staging database name must include staging marker")
        if environment == "production" and has_staging_marker:
            raise ValueError("production database name must not include staging marker")
    return URL.create(
        "postgresql+psycopg",
        username=role,
        password=password,
        host=host,
        port=5432,
        database=database,
    ).render_as_string(hide_password=False)
