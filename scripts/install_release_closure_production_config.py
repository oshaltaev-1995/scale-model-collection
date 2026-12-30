#!/usr/bin/env python3
"""Install the fail-closed production environment contract without starting services."""

from __future__ import annotations

import argparse
import base64
import grp
import os
import re
import secrets
import stat
import subprocess
import sys
from pathlib import Path

from p7_9_secret_file import _write_new

ROOT = Path(__file__).resolve().parent.parent
SECRET_ROOT = Path("/etc/omaverstas/secrets")
ENV_ROOT = Path("/etc/omaverstas/env")
ENV_PATH = ENV_ROOT / "production.env"
BACKUP_CONFIG = Path("/etc/omaverstas/backup.env")
JOURNAL_CONFIG = Path("/etc/omaverstas/erasure-journal.env")
BACKEND_IMAGE = (
    "ghcr.io/oshaltaev-1995/oma-verstas-backend@"
    "sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d"
)
EDGE_IMAGE = (
    "ghcr.io/oshaltaev-1995/oma-verstas-edge@"
    "sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847"
)
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
COMPOSE_ERRORS = (OSError, subprocess.CalledProcessError)
INSTALL_ERRORS = (FileExistsError, KeyError, OSError, subprocess.CalledProcessError, ValueError)
GENERATED_SECRETS = (
    "postgres_admin_password",
    "runtime_password",
    "migration_password",
    "csrf_signing_secret",
    "email_payload_key",
)
PROVIDER_SECRETS = (
    "s3_access_key",
    "s3_secret_key",
    "mailganer_api_key",
    "backup_repository_password",
    "backup_destination_s3_access_key",
    "backup_destination_s3_secret_key",
    "erasure_journal_s3_access_key",
    "erasure_journal_s3_secret_key",
    "erasure_journal_integrity_key_v1",
)
BACKUP_KEYS = {
    "SMC_BACKUP_REPOSITORY",
    "SMC_BACKUP_S3_REGION",
    "SMC_HOST_BACKUP_REPOSITORY_PASSWORD_FILE",
    "SMC_HOST_BACKUP_SOURCE_S3_ACCESS_KEY_FILE",
    "SMC_HOST_BACKUP_SOURCE_S3_SECRET_KEY_FILE",
    "SMC_HOST_BACKUP_DESTINATION_S3_ACCESS_KEY_FILE",
    "SMC_HOST_BACKUP_DESTINATION_S3_SECRET_KEY_FILE",
}
JOURNAL_KEYS = {
    "SMC_ERASURE_JOURNAL_ENDPOINT_URL",
    "SMC_ERASURE_JOURNAL_REGION",
    "SMC_ERASURE_JOURNAL_BUCKET",
    "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE",
    "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE",
    "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE",
    "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_ID",
    "SMC_ERASURE_JOURNAL_RETENTION_DAYS",
    "SMC_PRIVACY_STATE_DIR",
}


def _validate_directory(path: Path, *, uid: int, gid: int, mode: int) -> None:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != uid
        or metadata.st_gid != gid
        or stat.S_IMODE(metadata.st_mode) != mode
    ):
        raise ValueError(f"protected directory has unexpected owner/mode: {path}")


def _load_config(path: Path, required: set[str], *, gid: int) -> dict[str, str]:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != gid
        or stat.S_IMODE(metadata.st_mode) not in {0o600, 0o640}
    ):
        raise ValueError(f"protected configuration has unexpected owner/mode: {path}")
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if not separator or not name or not value or name in values or "\x00" in value:
            raise ValueError(f"protected configuration is malformed: {path}")
        values[name] = value
    if not required <= values.keys():
        raise ValueError(f"protected configuration is incomplete: {path}")
    return values


def _verify_secret(path: Path) -> None:
    metadata = path.stat()
    if (
        path.is_symlink()
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o600
        or metadata.st_size < 1
        or metadata.st_size > 4096
    ):
        raise ValueError(f"production secret has unexpected owner/mode/size: {path.name}")


def _generate_secret(name: str) -> None:
    path = SECRET_ROOT / name
    if path.exists() and not path.is_symlink():
        _verify_secret(path)
        return
    raw = secrets.token_bytes(32)
    value = base64.urlsafe_b64encode(raw)
    if name != "email_payload_key":
        value = value.rstrip(b"=")
    _write_new(SECRET_ROOT, name, value)


def _render_environment(
    application_commit: str,
    backup: dict[str, str],
    journal: dict[str, str],
    *,
    social_enabled: bool = False,
    privacy_contact_email: str | None = None,
) -> bytes:
    values = {
        "SMC_BACKEND_IMAGE": BACKEND_IMAGE,
        "SMC_EDGE_IMAGE": EDGE_IMAGE,
        "SMC_APPLICATION_COMMIT": application_commit,
        "SMC_TLS_CERT_DIR": "/etc/omaverstas/tls",
        "SMC_ENVIRONMENT": "production",
        "SMC_PROCESS_ROLE": "api",
        "SMC_DEBUG": "false",
        "SMC_LOG_LEVEL": "INFO",
        "SMC_LOG_JSON": "true",
        "SMC_MESSAGING_EXCHANGE_ENABLED": str(social_enabled).lower(),
        "SMC_COMMUNITY_NETWORK_ENABLED": str(social_enabled).lower(),
        "SMC_CLOSED_ALPHA_ENFORCED": "true",
        "SMC_REGISTRATION_INVITE_ONLY": "true",
        "SMC_TRUSTED_PROXY_IP": "172.29.77.2",
        "SMC_DB_HOST": "postgres",
        "SMC_POSTGRES_DB": "omaverstas_production",
        "SMC_DB_BACKUP_DIR": "/var/lib/omaverstas/backup",
        "SMC_PUBLIC_APP_URL": "https://omaverstas.com",
        "SMC_PUBLIC_APP_LOCALE_PATH_EN": "/en",
        "SMC_PUBLIC_APP_LOCALE_PATH_RU": "/ru",
        "SMC_SESSION_COOKIE_NAME": "__Host-smc-session",
        "SMC_EMAIL_PROVIDER": "mailganer",
        "SMC_EMAIL_SENDER_NAME": "OMA VERSTAS",
        "SMC_EMAIL_SENDER_ADDRESS": "noreply@omaverstas.com",
        "SMC_EMAIL_SENDING_DOMAIN": "omaverstas.com",
        "SMC_S3_ENDPOINT_URL": "https://storage.yandexcloud.net",
        "SMC_S3_PUBLIC_ENDPOINT_URL": "https://storage.yandexcloud.net",
        "SMC_S3_REGION": "ru-central1",
        "SMC_S3_BUCKET": "omaverstas-production-media",
        "SMC_S3_MANAGE_BUCKET": "false",
        "SMC_HOST_DB_ADMIN_PASSWORD_FILE": str(SECRET_ROOT / "postgres_admin_password"),
        "SMC_HOST_DB_RUNTIME_PASSWORD_FILE": str(SECRET_ROOT / "runtime_password"),
        "SMC_HOST_DB_MIGRATION_PASSWORD_FILE": str(SECRET_ROOT / "migration_password"),
        "SMC_HOST_CSRF_SIGNING_SECRET_FILE": str(SECRET_ROOT / "csrf_signing_secret"),
        "SMC_HOST_EMAIL_PAYLOAD_KEY_FILE": str(SECRET_ROOT / "email_payload_key"),
        "SMC_HOST_EMAIL_API_KEY_FILE": str(SECRET_ROOT / "mailganer_api_key"),
        "SMC_HOST_S3_ACCESS_KEY_FILE": str(SECRET_ROOT / "s3_access_key"),
        "SMC_HOST_S3_SECRET_KEY_FILE": str(SECRET_ROOT / "s3_secret_key"),
        "SMC_PRIVACY_EVIDENCE_DIR": "/var/lib/omaverstas/erasure-journal/evidence",
    }
    if privacy_contact_email is not None:
        values["SMC_PRIVACY_CONTACT_EMAIL"] = privacy_contact_email
    values.update({name: backup[name] for name in sorted(BACKUP_KEYS)})
    values.update({name: journal[name] for name in sorted(JOURNAL_KEYS)})
    return "".join(f"{name}={value}\n" for name, value in values.items()).encode()


def _atomic_install(path: Path, value: bytes, *, gid: int) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError("production environment already exists; use reviewed rotation")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    installed = False
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(value)
            output.flush()
            os.fsync(output.fileno())
        os.chown(temporary, 0, gid)
        os.chmod(temporary, 0o640)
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


def _validate_compose() -> None:
    subprocess.run(  # noqa: S603 - fixed interpreter and repository-owned preflight
        [
            sys.executable,
            str(ROOT / "scripts" / "infra1_compose_preflight.py"),
            "--env-file",
            str(ENV_PATH),
        ],
        check=True,
    )
    subprocess.run(  # noqa: S603 - fixed Docker binary and repository-owned Compose files
        [
            "/usr/bin/docker",
            "compose",
            "--project-name",
            "omaverstas-production",
            "--env-file",
            str(ENV_PATH),
            "--file",
            str(ROOT / "compose.postgres.contract.yaml"),
            "--file",
            str(ROOT / "compose.secrets.contract.yaml"),
            "--file",
            str(ROOT / "compose.production.yaml"),
            "--file",
            str(ROOT / "compose.backup.contract.yaml"),
            "--profile",
            "*",
            "config",
            "--quiet",
        ],
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--application-commit", required=True)
    parser.add_argument("--activate-closed-alpha-social", action="store_true")
    parser.add_argument("--privacy-contact-email")
    arguments = parser.parse_args()
    if os.geteuid() != 0:
        print("run through sudo in a trusted interactive VPS terminal", file=sys.stderr)
        return 2
    if COMMIT_PATTERN.fullmatch(arguments.application_commit) is None:
        print("application commit must be one full lowercase Git SHA", file=sys.stderr)
        return 2
    if arguments.activate_closed_alpha_social and not arguments.privacy_contact_email:
        print(
            "social activation requires --privacy-contact-email for a verified inbound mailbox",
            file=sys.stderr,
        )
        return 2
    if arguments.privacy_contact_email and (
        arguments.privacy_contact_email.count("@") != 1
        or "." not in arguments.privacy_contact_email.rsplit("@", 1)[-1]
    ):
        print("privacy contact email is malformed", file=sys.stderr)
        return 2
    try:
        operator_gid = grp.getgrnam("omaverstas").gr_gid
        _validate_directory(SECRET_ROOT, uid=0, gid=0, mode=0o700)
        _validate_directory(ENV_ROOT, uid=0, gid=operator_gid, mode=0o750)
        backup = _load_config(BACKUP_CONFIG, BACKUP_KEYS, gid=operator_gid)
        journal = _load_config(JOURNAL_CONFIG, JOURNAL_KEYS, gid=operator_gid)
        for name in PROVIDER_SECRETS:
            _verify_secret(SECRET_ROOT / name)
        for name in GENERATED_SECRETS:
            _generate_secret(name)
        environment = _render_environment(
            arguments.application_commit,
            backup,
            journal,
            social_enabled=arguments.activate_closed_alpha_social,
            privacy_contact_email=arguments.privacy_contact_email,
        )
        _atomic_install(ENV_PATH, environment, gid=operator_gid)
        try:
            _validate_compose()
        except COMPOSE_ERRORS:
            ENV_PATH.unlink(missing_ok=True)
            raise
    except INSTALL_ERRORS as exc:
        print(f"production configuration installation failed: {exc}", file=sys.stderr)
        return 1
    print("production configuration installed and validated; no service was started")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
