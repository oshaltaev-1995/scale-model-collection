#!/usr/bin/env python3
"""Install the RELEASE-CLOSURE-2 host monitor and prepared backup schedule."""

from __future__ import annotations

import getpass
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from p7_9_secret_file import _write_new

ROOT = Path(__file__).resolve().parent.parent
SECRET_ROOT = Path("/etc/omaverstas/secrets")
HEARTBEAT_SECRET = "monitoring_heartbeat_url"  # noqa: S105 - filename, not secret material
RUNTIME_ROOT = Path("/usr/local/lib/omaverstas")
SYSTEMD_ROOT = Path("/etc/systemd/system")
MONITOR_STATE = Path("/var/lib/omaverstas/monitoring")
BACKUP_ROOT = Path("/var/lib/omaverstas/backup")


def _heartbeat_value(label: str) -> bytes:
    value = getpass.getpass(label)
    raw = value.encode("utf-8")
    parsed = urlsplit(value)
    if (
        len(raw) < 24
        or len(raw) > 4096
        or any(byte in raw for byte in b"\r\n\x00")
        or parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
        or parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        raise ValueError("heartbeat URL must be one bounded public HTTPS value")
    return raw


def _install_file(source: Path, target: Path, mode: int) -> None:
    target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    os.chown(target, 0, 0)
    os.chmod(target, mode)


def _assert_secret_root() -> None:
    metadata = SECRET_ROOT.stat()
    if (
        SECRET_ROOT.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise ValueError("production secret root must be root-owned mode 0700")


def main() -> int:
    if os.geteuid() != 0 or not sys.stdin.isatty():
        print("run through sudo in a trusted interactive VPS terminal", file=sys.stderr)
        return 2
    target = SECRET_ROOT / HEARTBEAT_SECRET
    if target.exists() or target.is_symlink():
        print(
            "monitoring heartbeat secret already exists; use reviewed rotation",
            file=sys.stderr,
        )
        return 1
    try:
        _assert_secret_root()
        heartbeat = _heartbeat_value("Monitoring heartbeat URL: ")
        repeated = _heartbeat_value("Repeat monitoring heartbeat URL: ")
        if heartbeat != repeated:
            raise ValueError("heartbeat URLs do not match")
        _write_new(SECRET_ROOT, HEARTBEAT_SECRET, heartbeat)

        for path in (MONITOR_STATE, BACKUP_ROOT / "state", BACKUP_ROOT / "work"):
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chown(path, 0, 0)
            os.chmod(path, 0o700)

        _install_file(
            ROOT / "scripts" / "p7_12_host_status.py",
            RUNTIME_ROOT / "scripts" / "p7_12_host_status.py",
            0o700,
        )
        _install_file(
            ROOT / "scripts" / "release_closure_host_monitor.py",
            RUNTIME_ROOT / "scripts" / "release_closure_host_monitor.py",
            0o700,
        )
        _install_file(
            ROOT / "backend" / "src" / "scale_model_collection" / "resources.py",
            RUNTIME_ROOT / "backend" / "src" / "scale_model_collection" / "resources.py",
            0o600,
        )
        _install_file(
            ROOT / "backend" / "src" / "scale_model_collection" / "__init__.py",
            RUNTIME_ROOT / "backend" / "src" / "scale_model_collection" / "__init__.py",
            0o600,
        )
        for name in (
            "omaverstas-host-monitor.service",
            "omaverstas-host-monitor.timer",
            "omaverstas-backup.service",
            "omaverstas-backup.timer",
        ):
            _install_file(ROOT / "infra" / "production" / name, SYSTEMD_ROOT / name, 0o644)

        subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True)
        subprocess.run(
            ["/usr/bin/systemctl", "reset-failed", "omaverstas-host-monitor.service"],
            check=False,
        )
        subprocess.run(
            ["/usr/bin/systemctl", "start", "omaverstas-host-monitor.service"],
            check=True,
        )
        subprocess.run(
            ["/usr/bin/systemctl", "enable", "--now", "omaverstas-host-monitor.timer"],
            check=True,
        )
        subprocess.run(["/usr/bin/systemctl", "disable", "omaverstas-backup.timer"], check=False)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        target.unlink(missing_ok=True)
        print(f"monitoring installation failed: {exc}", file=sys.stderr)
        return 1
    print("host monitoring activated; production backup timer installed but remains disabled")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
