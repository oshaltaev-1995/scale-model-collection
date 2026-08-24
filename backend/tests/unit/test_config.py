"""Configuration safety tests."""

import pytest
from pydantic import SecretStr, ValidationError

from scale_model_collection.config import RuntimeEnvironment, Settings


def test_local_defaults_are_safe_and_predictable() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.LOCAL,
        database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
    )

    assert settings.environment is RuntimeEnvironment.LOCAL
    assert settings.debug is False
    assert settings.log_json is False
    assert settings.session_idle_days == 14
    assert settings.session_absolute_days == 30
    assert settings.public_app_locale_path("en") == ""
    assert settings.public_app_locale_path("ru") == ""


def test_public_app_locale_paths_are_normalized_and_reject_urls() -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
        public_app_locale_path_en="/en/",
        public_app_locale_path_ru="/ru",
    )
    assert settings.public_app_locale_path("en") == "/en"
    assert settings.public_app_locale_path("ru") == "/ru"

    with pytest.raises(ValidationError, match="absolute URL paths"):
        Settings(
            database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            public_app_locale_path_ru="https://example.com/ru",
        )


def test_production_requires_https_public_url() -> None:
    with pytest.raises(ValidationError, match="must use HTTPS"):
        Settings(
            environment=RuntimeEnvironment.PRODUCTION,
            database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            public_app_url="http://example.com",  # type: ignore[arg-type]
        )


def test_production_rejects_placeholder_database_credentials() -> None:
    with pytest.raises(ValidationError, match="non-local database credentials"):
        Settings(
            environment=RuntimeEnvironment.PRODUCTION,
            database_url=SecretStr("postgresql+psycopg://app:change-me@postgres/app"),
            public_app_url="https://example.com",  # type: ignore[arg-type]
            public_app_locale_path_en="/en",
            public_app_locale_path_ru="/ru",
        )


def test_secret_values_are_hidden_in_validation_errors() -> None:
    secret = "must-not-appear"
    with pytest.raises(ValidationError) as captured:
        Settings(
            environment=RuntimeEnvironment.PRODUCTION,
            database_url=SecretStr(f"postgresql+psycopg://app:{secret}@localhost/app"),
            public_app_url="https://example.com",  # type: ignore[arg-type]
            public_app_locale_path_en="/en",
            public_app_locale_path_ru="/ru",
        )

    assert secret not in str(captured.value)


def test_non_local_environment_requires_explicit_locale_paths() -> None:
    with pytest.raises(ValidationError, match="explicitly configure both public app locale paths"):
        Settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            public_app_url="https://example.com",  # type: ignore[arg-type]
        )


def test_database_driver_is_explicit() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL psycopg driver"):
        Settings(database_url=SecretStr("sqlite+aiosqlite:///local.db"))
