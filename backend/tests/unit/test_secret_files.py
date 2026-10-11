"""File-backed deployed-secret boundaries without external providers."""

import base64
import os
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag
from pydantic import ValidationError

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.secret_files import deployed_database_url, read_secret_file
from scale_model_collection.security import decrypt_job_payload, encrypt_job_payload

POSTBOX_ACCESS_KEY_ID = "YC" + "A" * 23
POSTBOX_SECRET_ACCESS_KEY = "YC" + "S" * 38


def _file(root: Path, name: str, value: str, mode: int = 0o600) -> str:
    path = root / name
    path.write_text(value, encoding="utf-8")
    path.chmod(mode)
    return str(path)


def _config(root: Path, *, role: str = "api", **overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": RuntimeEnvironment.PRODUCTION,
        "process_role": role,
        "database_url": None,
        "s3_access_key": None,
        "s3_secret_key": None,
        "db_host": "postgres.internal.invalid",
        "postgres_db": "collector",
        "db_runtime_password_file": _file(root, "db", "synthetic-secure-db-password\n"),
        "public_app_url": "https://collector.example.invalid",
        "public_app_locale_path_en": "/en",
        "public_app_locale_path_ru": "/ru",
        "session_cookie_name": "__Host-smc-session",
        "email_provider": "yandex_postbox",
        "email_payload_key_file": _file(root, "job", base64.urlsafe_b64encode(b"a" * 32).decode()),
        "s3_endpoint_url": "https://s3.internal.invalid",
        "s3_public_endpoint_url": "https://s3.example.invalid",
        "s3_region": "ru-central1",
        "s3_bucket": "collector-private",
        "s3_access_key_file": _file(root, "s3-id", "synthetic-access-id"),
        "s3_secret_key_file": _file(root, "s3-key", "synthetic-access-secret"),
    }
    if role == "api":
        values["csrf_signing_secret_file"] = _file(root, "csrf", "c" * 48)
    else:
        postbox_id = root / "postbox-id"
        postbox_secret = root / "postbox-secret"
        if not postbox_id.exists():
            _file(root, "postbox-id", POSTBOX_ACCESS_KEY_ID)
        if not postbox_secret.exists():
            _file(root, "postbox-secret", POSTBOX_SECRET_ACCESS_KEY)
        values["email_postbox_access_key_id_file"] = str(postbox_id)
        values["email_postbox_secret_access_key_file"] = str(postbox_secret)
        values["email_sender_address"] = "noreply@omaverstas.com"
        values["email_sending_domain"] = "omaverstas.com"
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("name", "value", "mode", "message"),
    [
        ("empty", "", 0o600, "nonempty"),
        ("newline", "\n", 0o600, "nonempty"),
        ("multi", "first\nsecond", 0o600, "one nonempty line"),
        ("placeholder", "change-me", 0o600, "placeholder"),
        ("public", "long-random-like-value", 0o644, "owner-readable only"),
        ("large", "x" * 4097, 0o600, "exceeds"),
    ],
)
def test_reject_bad_secret_files(
    tmp_path: Path, name: str, value: str, mode: int, message: str
) -> None:
    path = _file(tmp_path, name, value, mode)
    with pytest.raises(ValueError, match=message) as failure:
        read_secret_file(path, name="SYNTHETIC_FILE")
    assert value not in str(failure.value) if value else True


def test_file_path_and_type_checks(tmp_path: Path) -> None:
    target = _file(tmp_path, "target", "synthetic-value")
    (tmp_path / "link").symlink_to(target)
    for invalid in ("relative", str(tmp_path / "missing"), str(tmp_path), str(tmp_path / "link")):
        with pytest.raises(ValueError, match="SYNTHETIC_FILE"):
            read_secret_file(invalid, name="SYNTHETIC_FILE")
    assert (
        read_secret_file(_file(tmp_path, "crlf", "synthetic-value\r\n"), name="TEST")
        == "synthetic-value"
    )


def test_deployed_file_config_is_secret_safe(tmp_path: Path) -> None:
    settings = _config(tmp_path)
    assert settings.database_url.get_secret_value().startswith("postgresql+psycopg://smc_runtime:")
    assert "synthetic-secure-db-password" not in repr(settings)
    assert settings.s3_access_key is not None
    assert settings.s3_access_key.get_secret_value() == "synthetic-access-id"
    worker = _config(tmp_path, role="worker")
    assert worker.email_postbox_access_key_id is not None
    assert worker.email_postbox_secret_access_key is not None


def test_deployed_direct_secret_and_ambiguity_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="must use csrf_signing_secret_file"):
        _config(tmp_path, csrf_signing_secret="direct-secret-value", csrf_signing_secret_file=None)
    with pytest.raises(ValidationError, match="cannot both be supplied"):
        _config(tmp_path, s3_access_key="direct", s3_access_key_file=str(tmp_path / "s3-id"))


def test_missing_file_does_not_echo_path_or_value(tmp_path: Path) -> None:
    missing = str(tmp_path / "private-operator-path")
    with pytest.raises(ValidationError, match="SMC_DB_RUNTIME_PASSWORD_FILE") as failure:
        _config(tmp_path, db_runtime_password_file=missing)
    assert missing not in str(failure.value)


@pytest.mark.parametrize(
    ("role", "setting"),
    [
        ("api", "db_runtime_password_file"),
        ("api", "csrf_signing_secret_file"),
        ("api", "email_payload_key_file"),
        ("api", "s3_access_key_file"),
        ("api", "s3_secret_key_file"),
        ("worker", "email_postbox_access_key_id_file"),
        ("worker", "email_postbox_secret_access_key_file"),
    ],
)
def test_each_required_deployed_secret_fails_closed(
    tmp_path: Path, role: str, setting: str
) -> None:
    with pytest.raises(ValidationError, match=setting.upper()):
        _config(tmp_path, role=role, **{setting: None})


def test_payload_key_rotation_keeps_pending_jobs_readable(tmp_path: Path) -> None:
    old_path = _file(tmp_path, "old-key", base64.urlsafe_b64encode(b"z" * 32).decode())
    original = _config(tmp_path, email_payload_key_file=old_path)
    job_id = "f883c269-d010-48d0-80bd-028f11fb58b6"
    encrypted = encrypt_job_payload({"n": 1}, job_id=job_id, settings=original)
    restarted_with_same_key = _config(tmp_path, email_payload_key_file=old_path)
    assert decrypt_job_payload(encrypted, job_id=job_id, settings=restarted_with_same_key) == {
        "n": 1
    }
    rotated = _config(tmp_path, email_payload_previous_key_file=old_path)
    assert decrypt_job_payload(encrypted, job_id=job_id, settings=rotated) == {"n": 1}
    current = encrypt_job_payload({"n": 2}, job_id=job_id, settings=rotated)
    assert decrypt_job_payload(current, job_id=job_id, settings=rotated) == {"n": 2}
    with pytest.raises(InvalidTag):
        decrypt_job_payload(encrypted, job_id=job_id, settings=_config(tmp_path))


def test_provider_credential_rotation_requires_new_settings_instance(tmp_path: Path) -> None:
    before = _config(tmp_path, role="worker")
    assert before.email_postbox_secret_access_key is not None
    old_value = before.email_postbox_secret_access_key.get_secret_value()
    mounted = tmp_path / "postbox-secret"
    replacement = _file(tmp_path, "postbox-secret.new", "YC" + "R" * 38)
    os.replace(replacement, mounted)
    after = _config(tmp_path, role="worker")
    assert after.email_postbox_secret_access_key is not None
    assert after.email_postbox_secret_access_key.get_secret_value() != old_value
    assert before.email_postbox_secret_access_key.get_secret_value() == old_value


def test_deployed_migration_target_cannot_point_to_test_or_staging_database() -> None:
    for database in ("smc_automation_test", "collector_staging"):
        with pytest.raises(ValueError, match="database name"):
            deployed_database_url(
                host="postgres",
                database=database,
                role="smc_migration",
                password="synthetic-password",
                environment="production",
            )
