"""Configuration safety tests."""

import base64
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy.engine import make_url

from scale_model_collection.config import (
    RuntimeEnvironment,
    Settings,
    safe_configuration_summary,
)

DEPLOYED_PAYLOAD_KEY = base64.urlsafe_b64encode(b"p" * 32).decode()
MAILGANER_API_KEY = "synthetic-mailganer-api-key-" + "A" * 32
DEPLOYED_SETTINGS: dict[str, object] = {
    "database_url": SecretStr(
        "postgresql+psycopg://collector:synthetic-long-enough-password@db.internal.invalid/collector"
    ),
    "public_app_url": "https://collector.example.invalid",
    "public_app_locale_path_en": "/en",
    "public_app_locale_path_ru": "/ru",
    "session_cookie_name": "__Host-smc-session",
    "privacy_quarantine_marker": "/run/omaverstas-privacy-quarantine/active",
    "csrf_signing_secret": SecretStr("synthetic-only-csrf-material-32-characters"),
    "email_provider": "mailganer",
    "email_payload_key": SecretStr(DEPLOYED_PAYLOAD_KEY),
    "s3_endpoint_url": "https://s3.internal.example.invalid",
    "s3_public_endpoint_url": "https://s3.example.invalid",
    "s3_region": "eu-example-1",
    "s3_bucket": "collector-private-media-placeholder",
    "s3_access_key": SecretStr("synthetic-non-local-access-key"),
    "s3_secret_key": SecretStr("synthetic-non-local-secret-key-material"),
}


def deployed_settings(
    *,
    environment: RuntimeEnvironment = RuntimeEnvironment.PRODUCTION,
    process_role: str = "api",
    **overrides: object,
) -> Settings:
    values = {
        **DEPLOYED_SETTINGS,
        "environment": environment,
        "process_role": process_role,
        "closed_alpha_enforced": environment is RuntimeEnvironment.PRODUCTION,
    }
    if process_role == "worker":
        values.update(
            email_api_key=SecretStr(MAILGANER_API_KEY),
            email_sender_address=(
                "sender@staging.example.invalid"
                if environment is RuntimeEnvironment.STAGING
                else "noreply@omaverstas.com"
            ),
            email_sending_domain=(
                "staging.example.invalid"
                if environment is RuntimeEnvironment.STAGING
                else "omaverstas.com"
            ),
        )
    values.update(overrides)
    with TemporaryDirectory(prefix="smc-config-secrets-") as temporary:
        root = Path(temporary)

        def mounted(name: str, value: object) -> str:
            path = root / name
            path.write_text(
                value.get_secret_value() if isinstance(value, SecretStr) else str(value),
                encoding="utf-8",
            )
            path.chmod(0o600)
            return str(path)

        direct_url = values.pop("database_url", None)
        if direct_url is not None:
            url = make_url(
                direct_url.get_secret_value()
                if isinstance(direct_url, SecretStr)
                else str(direct_url)
            )
            values["db_host"] = url.host
            values["postgres_db"] = url.database
            values["db_runtime_password_file"] = mounted("runtime-password", url.password)
        for name, file_name in (
            ("csrf_signing_secret", "csrf_signing_secret_file"),
            ("email_payload_key", "email_payload_key_file"),
            ("s3_access_key", "s3_access_key_file"),
            ("s3_secret_key", "s3_secret_key_file"),
            ("email_api_key", "email_api_key_file"),
        ):
            direct = values.pop(name, None)
            if direct is not None and (process_role == "api" or name != "csrf_signing_secret"):
                values[file_name] = mounted(name, direct)
        # The full integration runner carries isolated test DB/Garage values in
        # its environment; synthetic deployed settings must not inherit them.
        values.setdefault("database_url", None)
        values.setdefault("s3_access_key", None)
        values.setdefault("s3_secret_key", None)
        return Settings(**values)  # type: ignore[arg-type]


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
    assert settings.messaging_exchange_enabled is False
    assert settings.community_network_enabled is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(True, True), (False, False), ("true", True), ("TRUE", True), ("false", False)],
)
def test_messaging_exchange_flag_accepts_only_explicit_booleans(
    raw: object, expected: bool
) -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
        messaging_exchange_enabled=raw,  # type: ignore[arg-type]
    )
    assert settings.messaging_exchange_enabled is expected


@pytest.mark.parametrize("raw", ["1", "0", "yes", "on", "", 1, 0, None])
def test_messaging_exchange_flag_rejects_ambiguous_values(raw: object) -> None:
    with pytest.raises(ValidationError, match="must be true or false"):
        Settings(
            database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            messaging_exchange_enabled=raw,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(True, True), (False, False), ("true", True), ("TRUE", True), ("false", False)],
)
def test_community_flag_accepts_only_explicit_booleans(raw: object, expected: bool) -> None:
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
        community_network_enabled=raw,  # type: ignore[arg-type]
    )
    assert settings.community_network_enabled is expected


@pytest.mark.parametrize("raw", ["1", "0", "yes", "on", "", 1, 0, None])
def test_community_flag_rejects_ambiguous_values(raw: object) -> None:
    with pytest.raises(ValidationError, match="must be true or false"):
        Settings(
            database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            community_network_enabled=raw,  # type: ignore[arg-type]
        )


def test_deployed_social_activation_requires_closed_alpha_and_verified_contact() -> None:
    with pytest.raises(ValidationError, match="verified privacy contact"):
        deployed_settings(
            community_network_enabled=True,
            messaging_exchange_enabled=True,
        )
    with pytest.raises(ValidationError, match="verified privacy contact"):
        deployed_settings(
            community_network_enabled=True,
            messaging_exchange_enabled=True,
            closed_alpha_enforced=False,
            privacy_contact_email="privacy@omaverstas.com",
        )

    settings = deployed_settings(
        environment=RuntimeEnvironment.STAGING,
        database_url=SecretStr(
            "postgresql+psycopg://collector:synthetic-long-enough-password"
            "@db.internal.invalid/collector_staging"
        ),
        s3_bucket="collector-staging-private-media-placeholder",
        closed_alpha_enforced=True,
        community_network_enabled=True,
        messaging_exchange_enabled=True,
        privacy_contact_email=" Privacy@OMAverstas.com ",
    )

    assert settings.closed_alpha_enforced is True
    assert settings.privacy_contact_email == "privacy@omaverstas.com"


def test_blank_optional_privacy_contact_is_normalized_to_none() -> None:
    settings = deployed_settings(privacy_contact_email="   ")

    assert settings.privacy_contact_email is None


def test_intended_apex_origin_passes_production_policy_without_network_access() -> None:
    settings = deployed_settings(public_app_url="https://omaverstas.com")

    assert str(settings.public_app_url).rstrip("/") == "https://omaverstas.com"
    assert settings.email_sender_name == "OMA VERSTAS"


def test_environment_vocabulary_is_exact_and_unknown_values_fail_closed() -> None:
    assert {environment.value for environment in RuntimeEnvironment} == {
        "local",
        "test",
        "staging",
        "production",
    }
    for unknown in ("prod", "prodction", "live", "development"):
        with pytest.raises(ValidationError, match="environment"):
            Settings(
                environment=unknown,  # type: ignore[arg-type]
                database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
            )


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
        deployed_settings(public_app_url="http://example.com")


def test_production_rejects_placeholder_database_credentials() -> None:
    with pytest.raises(ValidationError, match="placeholder"):
        deployed_settings(
            database_url=SecretStr("postgresql+psycopg://app:change-me@postgres/app"),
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
        deployed_settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password"
                "@db.internal.invalid/collector_staging"
            ),
            public_app_locale_path_en=None,
            public_app_locale_path_ru=None,
        )


def test_database_driver_is_explicit() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL psycopg driver"):
        Settings(database_url=SecretStr("sqlite+aiosqlite:///local.db"))


def test_synthetic_production_and_staging_configurations_validate_without_network() -> None:
    production = deployed_settings()
    staging = deployed_settings(
        environment=RuntimeEnvironment.STAGING,
        database_url=SecretStr(
            "postgresql+psycopg://collector:synthetic-long-enough-password@db.internal.invalid/collector_staging"
        ),
        public_app_url="https://staging.example.invalid",
        s3_bucket="collector-staging-private-media-placeholder",
    )

    assert production.environment is RuntimeEnvironment.PRODUCTION
    assert staging.environment is RuntimeEnvironment.STAGING
    assert production.secure_cookies is True
    assert staging.secure_cookies is True
    assert production.log_json is True
    assert staging.log_json is True


def test_production_fails_closed_without_closed_alpha_enforcement() -> None:
    with pytest.raises(ValidationError, match="Closed Alpha access boundary"):
        deployed_settings(closed_alpha_enforced=False)


def test_staging_and_production_resource_markers_cannot_cross() -> None:
    with pytest.raises(ValidationError, match="staging database name"):
        deployed_settings(environment=RuntimeEnvironment.STAGING)
    with pytest.raises(ValidationError, match="staging bucket names"):
        deployed_settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password"
                "@db.internal.invalid/collector_staging"
            ),
        )
    with pytest.raises(ValidationError, match="production database name"):
        deployed_settings(
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password"
                "@db.internal.invalid/collector_staging"
            )
        )
    with pytest.raises(ValidationError, match="staging bucket"):
        deployed_settings(s3_bucket="collector-staging-private-media")


@pytest.mark.parametrize("database_name", ["smc_test", "smc_automation_test", "test_collector"])
@pytest.mark.parametrize("environment", [RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION])
def test_deployed_environments_reject_repository_test_database_names(
    environment: RuntimeEnvironment, database_name: str
) -> None:
    with pytest.raises(ValidationError, match="test database"):
        deployed_settings(
            environment=environment,
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password"
                f"@db.internal.invalid/{database_name}"
            ),
        )


@pytest.mark.parametrize("provider", ["file", "smtp"])
def test_deployed_environments_reject_local_email_adapters(provider: str) -> None:
    with pytest.raises(ValidationError, match="local email adapters"):
        deployed_settings(email_provider=provider)


@pytest.mark.parametrize("provider", ["brevo", "yandex_postbox"])
def test_production_rejects_retired_email_transports(provider: str) -> None:
    with pytest.raises(ValidationError, match="email_provider"):
        deployed_settings(email_provider=provider)


def test_deployed_environments_reject_mailpit_even_when_adapter_does_not_use_smtp() -> None:
    with pytest.raises(ValidationError, match="SMTP host configuration"):
        deployed_settings(email_smtp_host="mailpit")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"s3_endpoint_url": "http://garage:3900"}, "must use HTTPS"),
        ({"s3_endpoint_url": "https://garage"}, "Garage/loopback"),
        ({"s3_public_endpoint_url": "https://localhost:3900"}, "Garage/loopback"),
        ({"s3_region": "garage"}, "Garage storage region"),
        ({"s3_bucket": "smc-private-media"}, "local/test object-storage buckets"),
        ({"s3_bucket": "smc-automation-private-media-test"}, "local/test object-storage buckets"),
        (
            {"s3_access_key": SecretStr("GK0123456789abcdef0123456789abcdef")},
            "object-storage credentials",
        ),
    ],
)
def test_deployed_environments_reject_local_or_test_storage(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        deployed_settings(**overrides)


@pytest.mark.parametrize(
    "public_url",
    ["https://localhost", "https://127.0.0.1", "https://collector.localhost"],
)
def test_deployed_public_url_rejects_local_hosts(public_url: str) -> None:
    with pytest.raises(ValidationError, match="must not use localhost"):
        deployed_settings(public_app_url=public_url)


def test_deployed_database_rejects_loopback_and_repository_credentials() -> None:
    with pytest.raises(ValidationError, match="loopback"):
        deployed_settings(
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password@127.0.0.1/collector"
            )
        )
    with pytest.raises(ValidationError, match="placeholder"):
        deployed_settings(
            database_url=SecretStr(
                "postgresql+psycopg://collector:test-only-password@db.internal.invalid/collector"
            )
        )


def test_deployed_environments_reject_debug_and_repository_secret_defaults() -> None:
    with pytest.raises(ValidationError, match="debug mode"):
        deployed_settings(debug=True)
    with pytest.raises(ValidationError, match="CSRF signing secret"):
        deployed_settings(csrf_signing_secret=SecretStr("automation-only-csrf-signing-secret"))
    with pytest.raises(ValidationError, match="email payload key"):
        deployed_settings(
            email_payload_key=SecretStr("bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE=")
        )


def test_worker_uses_the_same_deployed_environment_validation() -> None:
    worker = deployed_settings(process_role="worker")
    assert worker.process_role == "worker"

    with pytest.raises(ValidationError, match="test database"):
        deployed_settings(
            process_role="worker",
            database_url=SecretStr(
                "postgresql+psycopg://collector:synthetic-long-enough-password"
                "@db.internal.invalid/smc_capacity_test"
            ),
        )
    with pytest.raises(ValidationError, match="SMTP host configuration"):
        deployed_settings(process_role="worker", email_smtp_host="mailpit")
    with pytest.raises(ValidationError, match="Garage/loopback"):
        deployed_settings(process_role="worker", s3_endpoint_url="https://garage")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        (
            {"email_api_key": None},
            "EMAIL_API_KEY_FILE is required",
        ),
        ({"email_api_key": SecretStr("x" * 15)}, "non-placeholder API key"),
        ({"email_sender_address": None}, "API key and sender"),
        ({"email_sender_address": "noreply@other.example"}, "sending domain"),
        ({"email_sending_domain": None}, "sending domain"),
        ({"email_sender_name": "Development Sender"}, "approved identity"),
    ],
)
def test_production_worker_rejects_unsafe_mailganer_configuration(
    overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        deployed_settings(process_role="worker", **overrides)


def test_production_worker_accepts_current_mailganer_key_length() -> None:
    settings = deployed_settings(
        process_role="worker",
        email_api_key=SecretStr("A1b2C3d4E5f6G7h8I9"),
    )

    assert settings.email_provider == "mailganer"


def test_staging_worker_cannot_reuse_production_sender() -> None:
    staging = {
        "environment": RuntimeEnvironment.STAGING,
        "process_role": "worker",
        "database_url": SecretStr(
            "postgresql+psycopg://collector:synthetic-long-enough-password"
            "@db.internal.invalid/collector_staging"
        ),
        "public_app_url": "https://staging.example.invalid",
        "s3_bucket": "collector-staging-private-media-placeholder",
    }
    assert deployed_settings(**staging).email_sending_domain == "staging.example.invalid"
    with pytest.raises(ValidationError, match="separate from production"):
        deployed_settings(
            **staging,
            email_sender_address="noreply@omaverstas.com",
            email_sending_domain="omaverstas.com",
        )


@pytest.mark.parametrize(
    "domain", ["https://omaverstas.com", "omaverstas.com/other", "OmaVerstas.COM"]
)
def test_sender_domain_is_not_a_url_or_uncontrolled_provider_path(domain: str) -> None:
    with pytest.raises(ValidationError, match="lowercase DNS name"):
        deployed_settings(process_role="worker", email_sending_domain=domain)


def test_local_and_automation_provider_conventions_remain_available() -> None:
    local = Settings(
        environment=RuntimeEnvironment.LOCAL,
        database_url=SecretStr(
            "postgresql+psycopg://smc_local:local-only-change-me@postgres/smc_local"
        ),
        email_provider="smtp",
        email_smtp_host="mailpit",
        email_sender_address="no-reply@smc.localhost",
        s3_endpoint_url="http://garage:3900",
        s3_public_endpoint_url="http://localhost:3900",
        s3_region="garage",
        s3_bucket="smc-private-media",
        s3_access_key=SecretStr("GK0123456789abcdef0123456789abcdef"),
        s3_secret_key=SecretStr("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"),
        s3_manage_bucket=True,
    )
    automation = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(
            "postgresql+psycopg://smc_test:test-only-password@postgres/smc_automation_test"
        ),
        email_provider="smtp",
        email_smtp_host="mailpit",
        email_sender_address="no-reply@automation.smc.test",
        s3_endpoint_url="http://garage:3900",
        s3_public_endpoint_url="http://garage:3900",
        s3_region="garage",
        s3_bucket="smc-automation-private-media-test",
        s3_access_key=SecretStr("GKtest1234567890abcdef1234567890abc"),
        s3_secret_key=SecretStr("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"),
        s3_manage_bucket=True,
    )

    assert local.storage_configured is True
    assert automation.storage_configured is True
    assert local.secure_cookies is False
    assert automation.secure_cookies is False


def test_open_registration_can_be_explicit_without_disabling_social_enforcement() -> None:
    assert deployed_settings().registration_invite_only is True
    settings = deployed_settings(registration_invite_only="false")
    assert settings.registration_invite_only is False
    assert settings.closed_alpha_enforced is True
    with pytest.raises(ValueError, match="registration_invite_only"):
        deployed_settings(registration_invite_only="open")


def test_safe_configuration_summary_contains_no_endpoint_or_secret_values() -> None:
    settings = deployed_settings(process_role="worker")
    summary = safe_configuration_summary(settings)

    assert summary == {
        "debug": False,
        "email_provider": "mailganer",
        "environment": "production",
        "log_json": True,
        "private_web_release": True,
        "messaging_exchange_enabled": False,
        "community_network_enabled": False,
        "closed_alpha_enforced": True,
        "registration_invite_only": True,
        "process_role": "worker",
        "public_url_scheme": "https",
        "storage": "s3",
        "valid": True,
    }
    encoded = str(summary)
    assert "synthetic-long-enough-password" not in encoded
    assert MAILGANER_API_KEY not in encoded


@pytest.mark.parametrize("role", ["api", "worker"])
def test_production_requires_private_release_even_with_social_consent(role: str) -> None:
    assert deployed_settings(process_role=role).private_web_release
    with pytest.raises(ValidationError, match="private web release"):
        deployed_settings(process_role=role, private_web_release="false")
    for messaging_enabled in (True, False):
        with pytest.raises(ValidationError, match="private web release"):
            deployed_settings(
                process_role=role,
                privacy_contact_email="privacy@example.com",
                messaging_exchange_enabled=messaging_enabled,
                community_network_enabled=not messaging_enabled,
            )


@pytest.mark.parametrize("ambiguous", ["", "yes", "on", 0, None])
def test_private_release_rejects_ambiguous_values(ambiguous: object) -> None:
    with pytest.raises(ValidationError, match="private_web_release"):
        deployed_settings(private_web_release=ambiguous)
