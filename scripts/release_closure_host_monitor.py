#!/usr/bin/env python3
"""Run bounded host checks and emit one privacy-safe external heartbeat."""

from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

DEFAULT_RESOURCE_CHECKER = Path(__file__).with_name("p7_12_host_status.py")
DEFAULT_TLS_CERTIFICATE = Path("/etc/omaverstas/tls/fullchain.pem")
DEFAULT_HEARTBEAT_SECRET = Path("/etc/omaverstas/secrets/monitoring_heartbeat_url")
DEFAULT_STATUS_FILE = Path("/var/lib/omaverstas/monitoring/latest.json")
DEFAULT_APPLICATION_MARKER = Path("/etc/omaverstas/monitoring/application-enabled")
DEFAULT_BACKUP_MARKER = Path("/etc/omaverstas/monitoring/backup-enabled")
DEFAULT_MAILBOX_MARKER = Path("/etc/omaverstas/monitoring/mailbox-enabled")
DEFAULT_BACKUP_STATUS = Path("/var/lib/omaverstas/backup/state/latest.json")
DEFAULT_MAILBOX_BACKUP_STATUS = Path(
    "/var/lib/omaverstas/mailbox-backup/state/latest.json"
)
CANONICAL_ORIGIN = "https://omaverstas.com"
COMMAND_TIMEOUT_SECONDS = 30
SMALL_SWAP_TOLERANCE_BYTES = 256 * 1024 * 1024
BACKUP_RPO_SECONDS = 24 * 60 * 60
MAILBOX_BACKUP_RPO_SECONDS = 48 * 60 * 60


class MonitorError(RuntimeError):
    """A safe operator-facing host-monitor failure."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        return None


def _run(
    command: list[str], *, timeout: int = COMMAND_TIMEOUT_SECONDS
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(  # noqa: S603 - fixed operator commands, no shell expansion
            command, text=True, capture_output=True, check=False, timeout=timeout
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MonitorError(f"command unavailable: {Path(command[0]).name}") from exc


def _read_secret(path: Path) -> str:
    try:
        metadata = path.stat()
        if path.is_symlink() or not stat.S_ISREG(metadata.st_mode):
            raise MonitorError("heartbeat secret must be a regular file")
        if metadata.st_uid != 0 or metadata.st_gid != 0 or stat.S_IMODE(metadata.st_mode) != 0o600:
            raise MonitorError("heartbeat secret must be root-owned mode 0600")
        raw = path.read_bytes()
    except OSError as exc:
        raise MonitorError("heartbeat secret is unavailable") from exc
    if not raw or len(raw) > 4096 or any(byte in raw for byte in b"\r\n\x00"):
        raise MonitorError("heartbeat secret has an invalid shape")
    try:
        value = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MonitorError("heartbeat secret is not UTF-8") from exc
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise MonitorError("heartbeat URL must be a credential-free HTTPS URL")
    if parsed.hostname in {"localhost", "127.0.0.1", "::1"} or parsed.fragment:
        raise MonitorError("heartbeat URL target is invalid")
    return value


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _resource_check(checker: Path) -> dict[str, Any]:
    command = [
        sys.executable,
        str(checker),
        "--path",
        "/",
        "--path",
        "/var/lib/docker",
        "--samples",
        "3",
        "--interval",
        "5",
    ]
    result = _run(command, timeout=25)
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MonitorError("resource checker returned invalid evidence") from exc
    if not isinstance(value, dict) or value.get("status") not in {
        "healthy",
        "warning",
        "critical",
        "unavailable",
    }:
        raise MonitorError("resource checker returned an unsupported status")
    return value


def _service_check(name: str) -> dict[str, object]:
    enabled = _run(["systemctl", "is-enabled", name])
    active = _run(["systemctl", "is-active", name])
    return {
        "enabled": enabled.returncode == 0 and enabled.stdout.strip() == "enabled",
        "active": active.returncode == 0 and active.stdout.strip() == "active",
    }


def _failed_units() -> list[str]:
    result = _run(["systemctl", "--failed", "--no-legend", "--plain", "--no-pager"])
    if result.returncode not in {0, 1}:
        raise MonitorError("failed-unit inventory is unavailable")
    names = []
    for line in result.stdout.splitlines():
        name = line.split(maxsplit=1)[0] if line.split() else ""
        if name and name != "omaverstas-host-monitor.service":
            names.append(name)
    return sorted(names)


def _tls_check(path: Path) -> dict[str, object]:
    result = _run(["openssl", "x509", "-checkend", "1209600", "-noout", "-in", str(path)])
    return {
        "certificate_present": path.is_file(),
        "valid_for_at_least_14_days": result.returncode == 0,
    }


def _http_ok(path: str) -> bool:
    request = Request(  # noqa: S310 - fixed canonical production origin
        CANONICAL_ORIGIN + path,
        method="GET",
        headers={"User-Agent": "oma-verstas-host-monitor/1"},
    )
    try:
        with build_opener(_NoRedirect).open(request, timeout=5) as response:
            return int(response.status) == 200
    except (HTTPError, TimeoutError, URLError) as exc:
        del exc
        return False


def _container_health(service: str) -> bool:
    result = _run(
        [
            "docker",
            "ps",
            "--filter",
            "label=com.docker.compose.project=omaverstas-production",
            "--filter",
            f"label=com.docker.compose.service={service}",
            "--format",
            "{{.ID}} {{.Status}}",
        ]
    )
    rows = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return result.returncode == 0 and len(rows) == 1 and "(healthy)" in rows[0]


def _application_check() -> dict[str, object]:
    liveness = _http_ok("/health/live")
    readiness = _http_ok("/health/ready")
    containers = {
        service: _container_health(service) for service in ("postgres", "backend", "worker")
    }
    return {
        "status": (
            "healthy" if liveness and readiness and all(containers.values()) else "unhealthy"
        ),
        "liveness": liveness,
        "readiness": readiness,
        "containers": containers,
    }


def _backup_check(path: Path) -> dict[str, object]:
    timer = _service_check("omaverstas-backup.timer")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        verified = datetime.fromisoformat(str(value["verified_at"]))
        age_seconds = max(0.0, (datetime.now(UTC) - verified).total_seconds())
        current = (
            value.get("status") == "verified"
            and value.get("object_scope") == "full_bucket"
            and age_seconds <= BACKUP_RPO_SECONDS
        )
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        del exc
        age_seconds = None
        current = False
    healthy = bool(timer["enabled"] and timer["active"] and current)
    return {
        "status": "healthy" if healthy else "unhealthy",
        "timer": timer,
        "within_rpo": current,
        "age_seconds": round(age_seconds, 3) if isinstance(age_seconds, float) else None,
    }


def _mailbox_check(path: Path, certificate: Path) -> dict[str, object]:
    services = {
        name: _service_check(name)
        for name in (
            "postfix.service",
            "dovecot.service",
            "rspamd.service",
            "redis-server.service",
            "fail2ban.service",
            "omaverstas-mailbox-backup.timer",
        )
    }
    certificate_result = _run(
        ["openssl", "x509", "-in", str(certificate), "-noout", "-ext", "subjectAltName"]
    )
    certificate_ok = (
        certificate_result.returncode == 0
        and "DNS:mail.omaverstas.com" in certificate_result.stdout
    )
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        verified = datetime.fromisoformat(str(value["verified_at"]))
        age_seconds = max(0.0, (datetime.now(UTC) - verified).total_seconds())
        backup_ok = (
            value.get("status") == "verified"
            and value.get("tag") == "omaverstas-mailbox-v1"
            and age_seconds <= MAILBOX_BACKUP_RPO_SECONDS
        )
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        del exc
        age_seconds = None
        backup_ok = False
    healthy = (
        certificate_ok
        and backup_ok
        and all(value["enabled"] and value["active"] for value in services.values())
    )
    return {
        "status": "healthy" if healthy else "unhealthy",
        "services": services,
        "certificate_has_mail_san": certificate_ok,
        "backup_within_rpo": backup_ok,
        "backup_age_seconds": round(age_seconds, 3) if isinstance(age_seconds, float) else None,
    }


def _resource_is_acceptable(value: dict[str, Any]) -> bool:
    if value.get("status") == "healthy":
        return True
    if value.get("status") != "warning":
        return False
    reasons = value.get("reasons")
    sample = value.get("sample")
    if reasons != ["swap_in_use"] or not isinstance(sample, dict):
        return False
    swap_used = sample.get("swap_used_bytes")
    return isinstance(swap_used, int | float) and swap_used < SMALL_SWAP_TOLERANCE_BYTES


def collect_status(
    *,
    resource_checker: Path,
    tls_certificate: Path,
    application_marker: Path = DEFAULT_APPLICATION_MARKER,
    backup_marker: Path = DEFAULT_BACKUP_MARKER,
    backup_status: Path = DEFAULT_BACKUP_STATUS,
    mailbox_marker: Path = DEFAULT_MAILBOX_MARKER,
    mailbox_backup_status: Path = DEFAULT_MAILBOX_BACKUP_STATUS,
) -> dict[str, Any]:
    resources = _resource_check(resource_checker)
    services = {name: _service_check(name) for name in ("docker.service", "containerd.service")}
    failed_units = _failed_units()
    tls = _tls_check(tls_certificate)
    application: dict[str, object] | str = (
        _application_check() if application_marker.is_file() else "waiting_for_release_closure_3"
    )
    backup: dict[str, object] | str = (
        _backup_check(backup_status)
        if backup_marker.is_file()
        else "waiting_for_first_production_backup"
    )
    mailbox: dict[str, object] | str = (
        _mailbox_check(mailbox_backup_status, tls_certificate)
        if mailbox_marker.is_file()
        else "not_activated"
    )
    healthy = (
        _resource_is_acceptable(resources)
        and all(value["enabled"] and value["active"] for value in services.values())
        and not failed_units
        and bool(tls["certificate_present"])
        and bool(tls["valid_for_at_least_14_days"])
        and (not isinstance(application, dict) or application["status"] == "healthy")
        and (not isinstance(backup, dict) or backup["status"] == "healthy")
        and (not isinstance(mailbox, dict) or mailbox["status"] == "healthy")
    )
    return {
        "status": "healthy" if healthy else "unhealthy",
        "checked_at": datetime.now(UTC).isoformat(),
        "resources": resources,
        "services": services,
        "failed_units": failed_units,
        "tls": tls,
        "application_checks": application,
        "backup_freshness": backup,
        "mailbox_checks": mailbox,
    }


def _send_heartbeat(url: str) -> None:
    # The protected operator URL is validated as public HTTPS before this call.
    request = Request(  # noqa: S310
        url, method="GET", headers={"User-Agent": "oma-verstas-host-monitor/1"}
    )
    try:
        with build_opener(_NoRedirect).open(request, timeout=5) as response:
            if not 200 <= int(response.status) < 300:
                raise MonitorError("heartbeat endpoint rejected the check")
    except HTTPError as exc:
        raise MonitorError("heartbeat endpoint rejected the check") from exc
    except (TimeoutError, URLError) as exc:
        raise MonitorError("heartbeat endpoint is unavailable") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resource-checker", type=Path, default=DEFAULT_RESOURCE_CHECKER)
    parser.add_argument("--tls-certificate", type=Path, default=DEFAULT_TLS_CERTIFICATE)
    parser.add_argument("--heartbeat-url-file", type=Path, default=DEFAULT_HEARTBEAT_SECRET)
    parser.add_argument("--status-file", type=Path, default=DEFAULT_STATUS_FILE)
    arguments = parser.parse_args()
    if os.geteuid() != 0:
        print("host monitor must run as root", file=sys.stderr)
        return 3
    try:
        heartbeat_url = _read_secret(arguments.heartbeat_url_file)
        status = collect_status(
            resource_checker=arguments.resource_checker,
            tls_certificate=arguments.tls_certificate,
        )
        if status["status"] == "healthy":
            try:
                _send_heartbeat(heartbeat_url)
                status["heartbeat"] = "delivered"
            except MonitorError as exc:
                status["heartbeat"] = "delivery_failed"
                _atomic_json(arguments.status_file, status)
                print(f"host monitor failed: {exc}", file=sys.stderr)
                return 3
        else:
            status["heartbeat"] = "withheld"
        _atomic_json(arguments.status_file, status)
    except (MonitorError, OSError) as exc:
        print(f"host monitor failed: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(status, sort_keys=True))
    return 0 if status["status"] == "healthy" else 2


if __name__ == "__main__":
    raise SystemExit(main())
