#!/usr/bin/env python3
"""Install the isolated OMA VERSTAS production mailbox host contract."""

from __future__ import annotations

import os
import pwd
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIL_ROOT = ROOT / "infra" / "mail"
SECRET_ROOT = Path("/etc/omaverstas/secrets")
MAIL_STATE_ROOT = Path("/var/lib/omaverstas-mail")
BACKUP_STATE_ROOT = Path("/var/lib/omaverstas/mailbox-backup")
CLIENT_SECRET = SECRET_ROOT / "mailbox_client_password"  # noqa: S105 - file path
RELAY_LOGIN = SECRET_ROOT / "mailganer_mailbox_smtp_login"  # noqa: S105 - file path
RELAY_PASSWORD = SECRET_ROOT / "mailganer_mailbox_smtp_password"  # noqa: S105
CERTIFICATE = Path("/etc/letsencrypt/live/omaverstas.com/cert.pem")
MAILBOX = "support@omaverstas.com"
PACKAGES = (
    "postfix",
    "dovecot-core",
    "dovecot-imapd",
    "dovecot-lmtpd",
    "rspamd",
    "redis-server",
    "fail2ban",
    "libsasl2-modules",
    "restic",
)


class InstallError(RuntimeError):
    """A safe operator-facing install error."""


def _run(command: list[str], *, input_text: str | None = None) -> str:
    try:
        result = subprocess.run(  # noqa: S603 - fixed root operator commands
            command,
            input=input_text,
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise InstallError(f"command unavailable: {Path(command[0]).name}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        suffix = f": {detail[-1]}" if detail else ""
        raise InstallError(f"{Path(command[0]).name} failed{suffix}")
    return result.stdout


def _read_secret(
    path: Path,
    *,
    minimum: int,
    maximum: int,
    required_uid: int = 0,
    required_gid: int = 0,
) -> str:
    try:
        metadata = path.stat()
        raw = path.read_bytes()
    except OSError as exc:
        raise InstallError(f"required secret is unavailable: {path.name}") from exc
    if (
        path.is_symlink()
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != required_uid
        or metadata.st_gid != required_gid
        or stat.S_IMODE(metadata.st_mode) != 0o600
    ):
        raise InstallError(f"secret must be root-owned mode 0600: {path.name}")
    raw = raw.rstrip(b"\r\n")
    if not minimum <= len(raw) <= maximum or any(byte in raw for byte in b"\r\n\x00"):
        raise InstallError(f"secret has an invalid shape: {path.name}")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InstallError(f"secret is not UTF-8: {path.name}") from exc


def _atomic_private(path: Path, payload: bytes) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        os.write(descriptor, payload)
        os.fsync(descriptor)
        os.close(descriptor)
        os.chown(temporary, 0, 0)
        temporary.replace(path)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise


def _install(source: Path, target: Path, mode: int) -> None:
    target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    os.chown(target, 0, 0)
    os.chmod(target, mode)


def _certificate_has_mail_san() -> bool:
    if not CERTIFICATE.is_file():
        return False
    output = _run(["/usr/bin/openssl", "x509", "-in", str(CERTIFICATE), "-noout", "-ext", "subjectAltName"])
    return "DNS:mail.omaverstas.com" in output


def _configure_master_service() -> None:
    _run(["/usr/sbin/postconf", "-M", "submission/inet=submission inet n - y - - smtpd"])
    settings = {
        "syslog_name": "postfix/submission",
        "smtpd_tls_security_level": "encrypt",
        "smtpd_sasl_auth_enable": "yes",
        "smtpd_client_restrictions": "permit_sasl_authenticated,reject",
        "smtpd_relay_restrictions": "permit_sasl_authenticated,reject",
        "smtpd_recipient_restrictions": "permit_sasl_authenticated,reject",
        "smtpd_sender_restrictions": "reject_sender_login_mismatch",
        "smtpd_milters": "",
    }
    for name, value in settings.items():
        _run(["/usr/sbin/postconf", "-P", f"submission/inet/{name}={value}"])


def main() -> int:
    if os.geteuid() != 0:
        print("run as root on the production VPS", file=sys.stderr)
        return 2
    try:
        if not Path("/etc/omaverstas/backup.env").is_file():
            raise InstallError("protected production backup configuration is missing")
        if not _certificate_has_mail_san():
            raise InstallError("TLS certificate does not cover mail.omaverstas.com")
        relay_login = _read_secret(RELAY_LOGIN, minimum=1, maximum=128)
        relay_password = _read_secret(RELAY_PASSWORD, minimum=12, maximum=512)

        os.environ["DEBIAN_FRONTEND"] = "noninteractive"
        _run(["/usr/bin/apt-get", "update"])
        _run(["/usr/bin/apt-get", "install", "-y", "--no-install-recommends", *PACKAGES])

        try:
            pwd.getpwnam("omaverstas-mail")
        except KeyError:
            _run(
                [
                    "/usr/sbin/useradd",
                    "--system",
                    "--user-group",
                    "--home-dir",
                    str(MAIL_STATE_ROOT / "vmail"),
                    "--no-create-home",
                    "--shell",
                    "/usr/sbin/nologin",
                    "omaverstas-mail",
                ]
            )

        for path, owner in (
            (MAIL_STATE_ROOT, "omaverstas-mail:omaverstas-mail"),
            (MAIL_STATE_ROOT / "vmail", "omaverstas-mail:omaverstas-mail"),
            (BACKUP_STATE_ROOT, "root:root"),
            (BACKUP_STATE_ROOT / "state", "root:root"),
        ):
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            _run(["/usr/bin/chown", owner, str(path)])
            os.chmod(path, 0o700)

        if not CLIENT_SECRET.exists():
            _atomic_private(CLIENT_SECRET, secrets.token_urlsafe(32).encode("ascii") + b"\n")
        client_password = _read_secret(CLIENT_SECRET, minimum=32, maximum=128)
        password_hash = _run(
            ["/usr/bin/doveadm", "pw", "-s", "SHA512-CRYPT"],
            input_text=f"{client_password}\n{client_password}\n",
        ).strip()
        if not password_hash.startswith("{SHA512-CRYPT}$6$"):
            raise InstallError("Dovecot did not return the expected password scheme")

        _install(MAIL_ROOT / "postfix-main.cf", Path("/etc/postfix/main.cf"), 0o644)
        _configure_master_service()
        _atomic_private(
            Path("/etc/postfix/omaverstas-relay-auth"),
            f"[api.samotpravil.ru]:1127 {relay_login}:{relay_password}\n".encode(),
        )
        _atomic_private(
            Path("/etc/postfix/omaverstas-vmailbox"),
            b"support@omaverstas.com omaverstas.com/support/Maildir/\n",
        )
        _atomic_private(
            Path("/etc/postfix/omaverstas-virtual"),
            b"privacy@omaverstas.com support@omaverstas.com\n",
        )
        _atomic_private(
            Path("/etc/postfix/omaverstas-sender-login"),
            b"support@omaverstas.com support@omaverstas.com\n"
            b"privacy@omaverstas.com support@omaverstas.com\n",
        )
        for name in (
            "omaverstas-relay-auth",
            "omaverstas-vmailbox",
            "omaverstas-virtual",
            "omaverstas-sender-login",
        ):
            _run(["/usr/sbin/postmap", f"/etc/postfix/{name}"])
        _run(["/usr/bin/newaliases"])

        _install(
            MAIL_ROOT / "dovecot-10-auth.conf",
            Path("/etc/dovecot/conf.d/10-auth.conf"),
            0o644,
        )
        _install(
            MAIL_ROOT / "dovecot-99-omaverstas.conf",
            Path("/etc/dovecot/conf.d/99-omaverstas.conf"),
            0o644,
        )
        _atomic_private(
            Path("/etc/dovecot/omaverstas-users"), f"{MAILBOX}:{password_hash}\n".encode()
        )
        _run(["/usr/bin/chgrp", "dovecot", "/etc/dovecot/omaverstas-users"])
        os.chmod("/etc/dovecot/omaverstas-users", 0o640)

        _install(
            MAIL_ROOT / "rspamd-worker-proxy.inc",
            Path("/etc/rspamd/local.d/worker-proxy.inc"),
            0o644,
        )
        _install(
            MAIL_ROOT / "rspamd-redis.conf",
            Path("/etc/rspamd/local.d/redis.conf"),
            0o644,
        )
        _install(
            MAIL_ROOT / "rspamd-mime-types.conf",
            Path("/etc/rspamd/local.d/mime_types.conf"),
            0o644,
        )
        _install(
            MAIL_ROOT / "fail2ban-jail.local",
            Path("/etc/fail2ban/jail.d/omaverstas-mail.conf"),
            0o644,
        )
        _install(
            MAIL_ROOT / "omaverstas-mailbox-backup.sh",
            Path("/usr/local/sbin/omaverstas-mailbox-backup"),
            0o700,
        )
        _install(
            MAIL_ROOT / "omaverstas-mailbox-backup.service",
            Path("/etc/systemd/system/omaverstas-mailbox-backup.service"),
            0o644,
        )
        _install(
            MAIL_ROOT / "omaverstas-mailbox-backup.timer",
            Path("/etc/systemd/system/omaverstas-mailbox-backup.timer"),
            0o644,
        )
        _install(
            MAIL_ROOT / "omaverstas-mailbox-tmpfiles.conf",
            Path("/etc/tmpfiles.d/omaverstas-mailbox.conf"),
            0o644,
        )
        _install(
            MAIL_ROOT / "omaverstas-mail-logrotate",
            Path("/etc/logrotate.d/omaverstas-mail"),
            0o644,
        )
        _install(
            ROOT / "scripts" / "release_closure_host_monitor.py",
            Path("/usr/local/lib/omaverstas/scripts/release_closure_host_monitor.py"),
            0o700,
        )

        _run(["/usr/sbin/postfix", "check"])
        _run(["/usr/bin/doveconf", "-n"])
        _run(["/usr/bin/rspamadm", "configtest"])
        _run(["/usr/bin/systemctl", "daemon-reload"])
        _run(
            [
                "/usr/bin/systemctl",
                "enable",
                "--now",
                "redis-server.service",
                "rspamd.service",
                "dovecot.service",
                "postfix.service",
                "fail2ban.service",
                "omaverstas-mailbox-backup.timer",
            ]
        )
        _run(
            [
                "/usr/bin/systemctl",
                "restart",
                "redis-server.service",
                "rspamd.service",
                "dovecot.service",
                "postfix.service",
                "fail2ban.service",
            ]
        )
        _run(["/usr/bin/doveadm", "auth", "test", MAILBOX], input_text=f"{client_password}\n")
        _run(["/usr/bin/systemctl", "is-active", "postfix", "dovecot", "rspamd", "fail2ban"])
    except (InstallError, OSError) as exc:
        print(f"mailbox installation failed: {exc}", file=sys.stderr)
        return 1
    print("mailbox installed behind the existing firewall; DNS MX is not activated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

