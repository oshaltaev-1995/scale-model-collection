"""Offline Compose/file-secret verification using disposable synthetic credentials.

No PostgreSQL, S3, Brevo, domain, or production host is contacted. The image is
built from the tracked tree; every secret exists only under a temporary root.
"""

import base64
import json
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path

from p7_9_secret_file import _write_new

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = (
    "-f",
    "compose.postgres.contract.yaml",
    "-f",
    "compose.secrets.contract.yaml",
)


def _run(*args: str, env: dict[str, str], input_text: str | None = None) -> str:
    result = subprocess.run(
        args,
        cwd=ROOT,
        env=env,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        # Never print arbitrary Docker/provider output: it may contain environment data.
        detail = re.sub(r"SMC_SENTINEL_[0-9a-f]+", "[redacted]", result.stderr)
        detail = detail.strip().splitlines()[-1] if detail.strip() else "no diagnostic"
        raise RuntimeError(
            f"offline secrets check failed at {args[0]} (exit {result.returncode}): {detail}"
        )
    return result.stdout


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="smc-p7-9-") as temporary:
        root = Path(temporary)
        secret_root = root / "secrets"
        secret_root.mkdir(mode=0o700)
        backup_root = root / "backup"
        backup_root.mkdir(mode=0o700)
        sentinel = "SMC_SENTINEL_" + secrets.token_hex(20)
        values = {
            "postgres_admin_password": "synthetic-admin-" + sentinel,
            "runtime_password": "synthetic-runtime-" + sentinel,
            "migration_password": "synthetic-migration-" + sentinel,
            "csrf_signing_secret": "synthetic-csrf-" + sentinel,
            "email_payload_key": base64.urlsafe_b64encode(
                secrets.token_bytes(32)
            ).decode(),
            "s3_access_key": "synthetic-s3-id-" + sentinel,
            "s3_secret_key": "synthetic-s3-secret-" + sentinel,
            "yandex_postbox_access_key_id": "YC" + "A" * 23,
            "yandex_postbox_secret_access_key": "YC" + "S" * 38,
            "erasure_journal_s3_access_key": "synthetic-journal-id-" + sentinel,
            "erasure_journal_s3_secret_key": "synthetic-journal-secret-" + sentinel,
            "erasure_journal_integrity_key": base64.urlsafe_b64encode(
                secrets.token_bytes(32)
            ).decode(),
        }
        for name, value in values.items():
            _write_new(secret_root, name, value.encode("utf-8"))
        environment = os.environ.copy()
        environment.update(
            {
                "UV_OFFLINE": "1",
                "SMC_HOST_DB_ADMIN_PASSWORD_FILE": str(
                    secret_root / "postgres_admin_password"
                ),
                "SMC_HOST_DB_RUNTIME_PASSWORD_FILE": str(
                    secret_root / "runtime_password"
                ),
                "SMC_HOST_DB_MIGRATION_PASSWORD_FILE": str(
                    secret_root / "migration_password"
                ),
                "SMC_HOST_CSRF_SIGNING_SECRET_FILE": str(
                    secret_root / "csrf_signing_secret"
                ),
                "SMC_HOST_EMAIL_PAYLOAD_KEY_FILE": str(
                    secret_root / "email_payload_key"
                ),
                "SMC_HOST_S3_ACCESS_KEY_FILE": str(secret_root / "s3_access_key"),
                "SMC_HOST_S3_SECRET_KEY_FILE": str(secret_root / "s3_secret_key"),
                "SMC_HOST_EMAIL_POSTBOX_ACCESS_KEY_ID_FILE": str(
                    secret_root / "yandex_postbox_access_key_id"
                ),
                "SMC_HOST_EMAIL_POSTBOX_SECRET_ACCESS_KEY_FILE": str(
                    secret_root / "yandex_postbox_secret_access_key"
                ),
                "SMC_ERASURE_JOURNAL_ENDPOINT_URL": "https://s3.cloud.ru",
                "SMC_ERASURE_JOURNAL_REGION": "ru-central-1",
                "SMC_ERASURE_JOURNAL_BUCKET": "omaverstas-production-erasure-journal",
                "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE": str(
                    secret_root / "erasure_journal_s3_access_key"
                ),
                "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE": str(
                    secret_root / "erasure_journal_s3_secret_key"
                ),
                "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE": str(
                    secret_root / "erasure_journal_integrity_key"
                ),
                "SMC_PRIVACY_STATE_DIR": str(root / "privacy-state"),
                "SMC_PRIVACY_EVIDENCE_DIR": str(root / "privacy-evidence"),
                "SMC_DB_BACKUP_DIR": str(backup_root),
                "SMC_POSTGRES_DB": "collector",
                "SMC_PUBLIC_APP_URL": "https://collector.example.invalid",
                "SMC_S3_ENDPOINT_URL": "https://s3.internal.invalid",
                "SMC_S3_PUBLIC_ENDPOINT_URL": "https://s3.example.invalid",
                "SMC_S3_REGION": "ru-central1",
                "SMC_S3_BUCKET": "collector-private",
            }
        )
        project = "smc-p7-9-" + secrets.token_hex(4)
        compose = (
            "docker",
            "compose",
            "-p",
            project,
            *COMPOSE,
            "--profile",
            "maintenance",
        )
        try:
            configuration = json.loads(
                _run(*compose, "config", "--format", "json", env=environment)
            )
            expected = {
                "backend": {
                    "runtime_password",
                    "csrf_signing_secret",
                    "email_payload_key",
                    "s3_access_key",
                    "s3_secret_key",
                },
                "worker": {
                    "runtime_password",
                    "email_payload_key",
                    "yandex_postbox_access_key_id",
                    "yandex_postbox_secret_access_key",
                    "s3_access_key",
                    "s3_secret_key",
                },
                "migration": {"migration_password"},
                "privacy-recovery": {
                    "runtime_password",
                    "csrf_signing_secret",
                    "email_payload_key",
                    "s3_access_key",
                    "s3_secret_key",
                    "erasure_journal_s3_access_key",
                    "erasure_journal_s3_secret_key",
                    "erasure_journal_integrity_key",
                },
                "postgres": {
                    "postgres_admin_password",
                    "runtime_password",
                    "migration_password",
                },
            }
            for service, required in expected.items():
                actual = {
                    entry["source"]
                    for entry in configuration["services"][service]["secrets"]
                }
                if actual != required:
                    raise RuntimeError(f"incorrect secret mount set for {service}")
            for service in ("backend", "worker", "migration"):
                configured_env = configuration["services"][service].get(
                    "environment", {}
                )
                if sentinel in json.dumps(configured_env):
                    raise RuntimeError(f"secret leaked into {service} environment")
                if service != "migration" and "SMC_DATABASE_URL" in configured_env:
                    raise RuntimeError(
                        "secret-bearing database URL entered container environment"
                    )
            _run(*compose, "build", "backend", env=environment)
            image = "scale-model-collection-backend:secrets-contract"
            metadata = _run("docker", "image", "inspect", image, env=environment)
            history = _run("docker", "history", "--no-trunc", image, env=environment)
            if sentinel in metadata or sentinel in history:
                raise RuntimeError("sentinel entered image metadata/history")
            filesystem_probe = (
                "import pathlib,sys; token=sys.stdin.buffer.read(); "
                "root=pathlib.Path('/app'); "
                "files=(p for p in root.rglob('*') if p.is_file() and '.venv' not in p.parts); "
                "assert all(token not in p.read_bytes() for p in files), 'secret in image filesystem'; "
                "print('image-filesystem-ok')"
            )
            if "image-filesystem-ok" not in _run(
                "docker",
                "run",
                "--rm",
                "-i",
                image,
                "python",
                "-c",
                filesystem_probe,
                env=environment,
                input_text=sentinel,
            ):
                raise RuntimeError("image filesystem inspection did not complete")
            for service in ("backend", "worker"):
                result = _run(
                    *compose,
                    "run",
                    "--rm",
                    "--no-deps",
                    "-e",
                    "UV_OFFLINE=1",
                    service,
                    "uv",
                    "run",
                    "python",
                    "-m",
                    "scale_model_collection.config",
                    "validate",
                    env=environment,
                )
                if sentinel in result:
                    raise RuntimeError(f"secret appeared in {service} startup log")
                summary = json.loads(result.strip().splitlines()[-1])
                if not summary["valid"] or summary["process_role"] != (
                    "api" if service == "backend" else "worker"
                ):
                    raise RuntimeError(f"invalid {service} configuration summary")
            _run(*compose, "up", "-d", "--wait", "postgres", env=environment)
            _run(
                *compose,
                "run",
                "--rm",
                "--no-deps",
                "-e",
                "UV_OFFLINE=1",
                "migration",
                env=environment,
            )
            db_probe = (
                "import asyncio; from scale_model_collection.config import Settings; "
                "from scale_model_collection.database import Database; "
                "s=Settings(); d=Database(s.database_url.get_secret_value()); "
                "asyncio.run(d.check_connection()); print('runtime-db-ok')"
            )
            if "runtime-db-ok" not in _run(
                *compose,
                "run",
                "--rm",
                "--no-deps",
                "-e",
                "UV_OFFLINE=1",
                "backend",
                "uv",
                "run",
                "python",
                "-c",
                db_probe,
                env=environment,
            ):
                raise RuntimeError("runtime database role could not connect")
            container = _run(
                *compose,
                "run",
                "-d",
                "--no-deps",
                "backend",
                "sleep",
                "30",
                env=environment,
            ).strip()
            try:
                inspected = _run("docker", "inspect", container, env=environment)
                if sentinel in inspected:
                    raise RuntimeError("sentinel appeared in docker inspect")
                data = json.loads(inspected)[0]
                secret_mounts = {
                    Path(mount["Destination"]).name: mount
                    for mount in data["Mounts"]
                    if str(mount["Destination"]).startswith("/run/secrets/")
                }
                privacy_mounts = [
                    mount
                    for mount in data["Mounts"]
                    if mount["Destination"] == "/run/omaverstas-privacy-quarantine"
                ]
                expected_destinations = {
                    *(f"/run/secrets/{name}" for name in expected["backend"]),
                    "/run/omaverstas-privacy-quarantine",
                }
                if (
                    set(secret_mounts) != expected["backend"]
                    or any(mount["RW"] for mount in secret_mounts.values())
                    or len(privacy_mounts) != 1
                    or privacy_mounts[0]["RW"]
                    or {mount["Destination"] for mount in data["Mounts"]}
                    != expected_destinations
                ):
                    raise RuntimeError(
                        "backend mounts are not least-secret and read-only"
                    )
                write_probe = subprocess.run(
                    (
                        "docker",
                        "exec",
                        container,
                        "python",
                        "-c",
                        "open('/run/secrets/runtime_password', 'a').write('x')",
                    ),
                    cwd=ROOT,
                    env=environment,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if write_probe.returncode == 0:
                    raise RuntimeError("secret mount accepted a write")
            finally:
                _run("docker", "rm", "-f", container, env=environment)
            print(
                "P7.9 offline Compose secret mounts, startup, image and environment checks passed"
            )
        finally:
            # Unique project and ephemeral fixture: remove only its named data volume.
            _run(*compose, "down", "--volumes", "--remove-orphans", env=environment)


if __name__ == "__main__":
    main()
