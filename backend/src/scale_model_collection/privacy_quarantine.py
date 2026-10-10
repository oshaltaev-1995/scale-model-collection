"""Fail-closed privacy quarantine for disaster-restored application state."""

from __future__ import annotations

import errno
import json
import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from starlette.types import ASGIApp, Receive, Scope, Send


class PrivacyQuarantineError(RuntimeError):
    """The protected quarantine state cannot be used safely."""


def privacy_quarantine_active(marker: str | None) -> bool:
    """Treat an unreadable configured marker as active and therefore fail closed."""

    if marker is None:
        return False
    try:
        os.stat(marker, follow_symlinks=False)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return True


class PrivacyQuarantineMiddleware:
    """Allow only liveness while the restore quarantine marker exists."""

    def __init__(self, app: ASGIApp, *, marker: str | None) -> None:
        self.app = app
        self.marker = marker

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope.get("path") != "/health/live"
            and privacy_quarantine_active(self.marker)
        ):
            body = b'{"detail":{"code":"SERVICE_PRIVACY_QUARANTINED"}}'
            headers = [
                (b"content-type", b"application/json"),
                (b"cache-control", b"no-store"),
                (b"content-length", str(len(body)).encode("ascii")),
            ]
            await send(
                {
                    "type": "http.response.start",
                    "status": 503,
                    "headers": headers,
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def enter_privacy_quarantine(marker: Path, *, entered_at: datetime) -> dict[str, str]:
    """Create the protected marker atomically; repeated entry remains quarantined."""

    marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if marker.exists() or marker.is_symlink():
        return read_privacy_quarantine(marker)
    value = {
        "format": "omaverstas-privacy-quarantine",
        "version": "1",
        "entered_at": entered_at.isoformat(),
        "operation_id": secrets.token_hex(16),
    }
    temporary = marker.with_name(f".{marker.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    installed = False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, marker)
        installed = True
        directory = os.open(marker.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except FileExistsError:
        return read_privacy_quarantine(marker)
    except BaseException:
        if installed:
            marker.unlink(missing_ok=True)
        raise
    finally:
        temporary.unlink(missing_ok=True)
    return value


def read_privacy_quarantine(marker: Path) -> dict[str, str]:
    try:
        metadata = marker.stat(follow_symlinks=False)
        if not marker.is_file() or metadata.st_mode & 0o077:
            raise PrivacyQuarantineError("privacy quarantine marker permissions are unsafe")
        value: Any = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PrivacyQuarantineError("privacy quarantine marker is invalid") from exc
    if not isinstance(value, dict) or set(value) != {
        "format",
        "version",
        "entered_at",
        "operation_id",
    }:
        raise PrivacyQuarantineError("privacy quarantine marker shape is invalid")
    if value.get("format") != "omaverstas-privacy-quarantine" or value.get("version") != "1":
        raise PrivacyQuarantineError("privacy quarantine marker version is unsupported")
    return {str(key): str(item) for key, item in value.items()}


def release_privacy_quarantine(marker: Path) -> None:
    """Remove only the exact regular protected marker after external verification."""

    try:
        metadata = marker.stat(follow_symlinks=False)
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            raise PrivacyQuarantineError("privacy quarantine is not active") from exc
        raise PrivacyQuarantineError("privacy quarantine marker is unavailable") from exc
    if not marker.is_file() or metadata.st_mode & 0o077:
        raise PrivacyQuarantineError("privacy quarantine marker permissions are unsafe")
    marker.unlink()
    directory = os.open(marker.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
