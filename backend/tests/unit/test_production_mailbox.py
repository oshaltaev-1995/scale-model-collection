"""Production mailbox host-contract tests."""

from __future__ import annotations

import ast
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MAIL = ROOT / "infra" / "mail"
INSTALLER = ROOT / "scripts" / "install_production_mailbox.py"


def test_postfix_is_closed_relay_and_uses_dedicated_tls_relay() -> None:
    config = (MAIL / "postfix-main.cf").read_text(encoding="utf-8")

    assert "defer_unauth_destination" in config
    assert "reject_unauth_destination" in config
    assert "virtual_mailbox_domains = omaverstas.com" in config
    assert "relayhost = [api.samotpravil.ru]:1127" in config
    assert "smtp_tls_wrappermode = yes" in config
    assert "smtp_tls_security_level = encrypt" in config
    assert "smtp_sasl_password_maps = hash:/etc/postfix/omaverstas-relay-auth" in config
    assert "mailganer_api_key" not in config


def test_dovecot_exposes_only_tls_imap_and_has_a_quota() -> None:
    config = (MAIL / "dovecot-99-omaverstas.conf").read_text(encoding="utf-8")
    auth = (MAIL / "dovecot-10-auth.conf").read_text(encoding="utf-8")

    assert "port = 0" in config
    assert "port = 993" in config
    assert "ssl = required" in config
    assert "ssl_min_protocol = TLSv1.2" in config
    assert "first_valid_uid = 100" in config
    assert "last_valid_uid = 999" in config
    assert "quota_rule = *:storage=5G" in config
    assert "/etc/dovecot/omaverstas-users" in config
    assert "auth-system.conf.ext" not in auth
    assert '"dovecot-lmtpd"' in INSTALLER.read_text(encoding="utf-8")


def test_mailbox_backup_is_encrypted_off_host_and_separate_from_app_backup() -> None:
    script = (MAIL / "omaverstas-mailbox-backup.sh").read_text(encoding="utf-8")
    service = (MAIL / "omaverstas-mailbox-backup.service").read_text(encoding="utf-8")
    timer = (MAIL / "omaverstas-mailbox-backup.timer").read_text(encoding="utf-8")

    assert "SMC_BACKUP_REPOSITORY" in script
    assert "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE" in script
    assert "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE" in script
    assert "doveadm backup -f" in script
    assert "staging=/var/lib/omaverstas-mail/backup-staging" in script
    assert "restic backup" in script
    assert "omaverstas-mailbox-v1" in script
    assert "03:15:00" in timer
    assert "ReadWritePaths=/var/lib/omaverstas-mail " in service


def test_abuse_attachment_and_log_controls_are_bounded() -> None:
    jail = (MAIL / "fail2ban-jail.local").read_text(encoding="utf-8")
    mime = (MAIL / "rspamd-mime-types.conf").read_text(encoding="utf-8")
    logrotate = (MAIL / "omaverstas-mail-logrotate").read_text(encoding="utf-8")

    assert "[postfix-sasl]" in jail
    assert "journalmatch = SYSLOG_IDENTIFIER=postfix/submission/smtpd" in jail
    assert "[dovecot]" in jail
    assert "maxretry = 5" in jail
    assert "exe = 20;" in mime
    assert "scr = 20;" in mime
    assert "daily" in logrotate
    assert "rotate 14" in logrotate
    assert logrotate.startswith("/var/log/mail.err /var/log/mail.warn {")
    assert "/var/log/mail.log" not in logrotate


def test_installer_preserves_worker_secret_and_generates_independent_client_secret() -> None:
    source = INSTALLER.read_text(encoding="utf-8")

    assert "mailganer_mailbox_smtp_login" in source
    assert "mailganer_mailbox_smtp_password" in source
    assert "mailbox_client_password" in source
    assert '"libsasl2-modules"' in source
    assert 'mailganer_api_key"' not in source
    assert "secrets.token_urlsafe(32)" in source
    assert '_run(["/usr/bin/newaliases"])' in source
    assert "TLS certificate does not cover mail.omaverstas.com" in source


def test_secret_reader_rejects_non_private_or_malformed_material(tmp_path: Path) -> None:
    module = runpy.run_path(str(INSTALLER), run_name="mailbox_installer_test")
    reader = module["_read_secret"]
    error = module["InstallError"]
    path = tmp_path / "secret"
    path.write_text("bounded-secret-value\n", encoding="utf-8")
    path.chmod(0o644)

    with pytest.raises(error, match="root-owned mode 0600"):
        reader(path, minimum=3, maximum=64)

    path.chmod(0o600)
    assert (
        reader(
            path,
            minimum=3,
            maximum=64,
            required_uid=path.stat().st_uid,
            required_gid=path.stat().st_gid,
        )
        == "bounded-secret-value"
    )
    path.write_bytes(b"bad\x00value")
    with pytest.raises(error, match="invalid shape"):
        reader(
            path,
            minimum=3,
            maximum=64,
            required_uid=path.stat().st_uid,
            required_gid=path.stat().st_gid,
        )


def test_host_scripts_parse_on_production_python() -> None:
    for path in (INSTALLER,):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 12))
