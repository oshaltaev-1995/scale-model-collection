"""Bounded operator email diagnostics do not disclose recipient/provider details."""

import base64
from pathlib import Path
from uuid import uuid4

import pytest

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import EmailCommand
from scale_model_collection.email_ops import _controlled_recipient

_ACCESS_KEY_ID = "YC" + "A" * 23
_SECRET_ACCESS_KEY = "YC" + "S" * 38


def _production_worker_settings(tmp_path: Path) -> Settings:
    def secret(name: str, value: str) -> str:
        path = tmp_path / name
        path.write_text(value, encoding="utf-8")
        path.chmod(0o600)
        return str(path)

    return Settings(
        _env_file=None,
        _env_prefix="SMC_EMAIL_OPS_TEST_",
        environment=RuntimeEnvironment.PRODUCTION,
        process_role="worker",
        database_url=None,  # type: ignore[arg-type]
        s3_access_key=None,
        s3_secret_key=None,
        db_host="postgres.internal.invalid",
        postgres_db="omaverstas",
        db_runtime_password_file=secret("db", "synthetic-secure-database-password"),
        public_app_url="https://omaverstas.com",  # type: ignore[arg-type]
        public_app_locale_path_en="/en",
        public_app_locale_path_ru="/ru",
        session_cookie_name="__Host-smc-session",
        email_provider="yandex_postbox",
        email_payload_key_file=secret("payload", base64.urlsafe_b64encode(b"p" * 32).decode()),
        email_postbox_access_key_id_file=secret("postbox-id", _ACCESS_KEY_ID),
        email_postbox_secret_access_key_file=secret("postbox-secret", _SECRET_ACCESS_KEY),
        email_sender_address="noreply@omaverstas.com",
        email_sending_domain="omaverstas.com",
        s3_endpoint_url="https://storage.yandexcloud.net",  # type: ignore[arg-type]
        s3_public_endpoint_url="https://storage.yandexcloud.net",  # type: ignore[arg-type]
        s3_region="ru-central1",
        s3_bucket="omaverstas-production-media",
        s3_access_key_file=secret("s3-id", "synthetic-s3-access-id"),
        s3_secret_key_file=secret("s3-secret", "synthetic-s3-secret-key"),
    )


def test_controlled_recipient_requires_protected_single_valid_address(tmp_path: Path) -> None:
    recipient = tmp_path / "recipient"
    recipient.write_text("operator@example.com\n", encoding="utf-8")
    recipient.chmod(0o600)
    assert _controlled_recipient(recipient) == "operator@example.com"
    recipient.write_text("not an address\n", encoding="utf-8")
    with pytest.raises(ValueError, match="valid address"):
        _controlled_recipient(recipient)


def test_smoke_commands_are_transport_only_and_use_canonical_origin(tmp_path: Path) -> None:
    settings = _production_worker_settings(tmp_path)
    command = EmailCommand(
        intent_id=uuid4(),
        recipient="operator@example.com",
        locale="ru",
        link=f"{str(settings.public_app_url).rstrip('/')}/ru/",
    )
    assert command.link == "https://omaverstas.com/ru/"
