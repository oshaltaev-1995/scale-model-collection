"""Typed, environment-driven application settings."""

import argparse
import base64
import binascii
import json
import re
from enum import StrEnum
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from scale_model_collection.secret_files import deployed_database_url, read_secret_file


class RuntimeEnvironment(StrEnum):
    """Supported runtime modes."""

    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


_DEPLOYED_ENVIRONMENTS = {RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION}
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}
_LOCAL_STORAGE_HOSTS = {*_LOOPBACK_HOSTS, "garage"}
_LOCAL_STORAGE_REGIONS = {"garage"}
_LOCAL_STORAGE_BUCKETS = {"smc-private-media"}
_LOCAL_STORAGE_ACCESS_KEYS = {
    "GK0123456789abcdef0123456789abcdef",
    "GKtest1234567890abcdef1234567890abc",
}
_LOCAL_STORAGE_SECRET_KEYS = {"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
_LOCAL_CSRF_SECRETS = {
    "local-test-only-csrf-secret-change-me",
    "automation-only-csrf-signing-secret",
}
_LOCAL_EMAIL_PAYLOAD_KEY = "bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE="
_LOCAL_DATABASE_PASSWORDS = {"local-only-change-me", "test-only-password", "change-me"}


def _validated_payload_key(value: SecretStr, *, name: str) -> bytes:
    try:
        decoded = base64.b64decode(value.get_secret_value(), altchars=b"-_", validate=True)
    except ValueError, binascii.Error:
        raise ValueError(f"{name} must be a base64url-encoded 32-byte key") from None
    if len(decoded) != 32:
        raise ValueError(f"{name} must be a base64url-encoded 32-byte key")
    return decoded


def _database_name(parsed_database: object) -> str:
    path = getattr(parsed_database, "path", "")
    return str(path).lstrip("/").casefold()


def _is_test_database_name(name: str) -> bool:
    """Match repository test naming conventions without rejecting incidental substrings."""

    return name == "smc_test" or name.startswith("test_") or name.endswith("_test")


def _is_test_bucket_name(name: str) -> bool:
    normalized = name.casefold()
    return normalized.endswith(("-test", "_test"))


def _has_resource_marker(value: str, marker: str) -> bool:
    return marker in re.split(r"[-_.]+", value.casefold())


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="SMC_",
        extra="ignore",
        hide_input_in_errors=True,
    )

    environment: RuntimeEnvironment = RuntimeEnvironment.LOCAL
    database_url: SecretStr
    db_host: str | None = None
    postgres_db: str | None = None
    db_runtime_password_file: str | None = None
    db_pool_size: int | None = Field(default=None, ge=1, le=10)
    db_max_overflow: int | None = Field(default=None, ge=0, le=10)
    db_pool_timeout_seconds: int = Field(default=5, ge=1, le=30)
    health_readiness_timeout_seconds: float = Field(default=2.0, ge=0.25, le=10)
    public_app_url: AnyHttpUrl = AnyHttpUrl("http://localhost:4200")
    public_app_locale_path_en: str | None = None
    public_app_locale_path_ru: str | None = None
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool | None = None
    messaging_exchange_enabled: bool = False
    community_network_enabled: bool = False
    privacy_quarantine_marker: str = "/run/omaverstas-privacy-quarantine/active"

    # Approved Phase 1 identity and security controls.
    session_cookie_name: str = "smc-session"
    session_idle_days: int = Field(default=14, ge=1)
    session_absolute_days: int = Field(default=30, ge=1)
    session_last_seen_throttle_seconds: int = Field(default=300, ge=0)
    csrf_header_name: str = "X-XSRF-TOKEN"
    csrf_cookie_name: str = "XSRF-TOKEN"
    csrf_signing_secret: SecretStr = SecretStr("local-test-only-csrf-secret-change-me")
    csrf_signing_secret_file: str | None = None
    verification_ttl_hours: int = Field(default=24, ge=1)
    reset_ttl_minutes: int = Field(default=60, ge=1)
    argon2_memory_kib: int = Field(default=65_536, ge=19_456)
    argon2_time_cost: int = Field(default=3, ge=2)
    argon2_parallelism: int = Field(default=4, ge=1)
    auth_rate_limit_count: int = Field(default=10, ge=1)
    auth_rate_limit_window_seconds: int = Field(default=900, ge=60)

    # Auth-email queue and provider-neutral adapter.
    process_role: Literal["api", "worker"] = "api"
    email_provider: Literal["file", "smtp", "brevo", "yandex_postbox"] = "file"
    email_api_key: SecretStr | None = None
    email_api_key_file: str | None = None
    email_postbox_access_key_id: SecretStr | None = None
    email_postbox_access_key_id_file: str | None = None
    email_postbox_secret_access_key: SecretStr | None = None
    email_postbox_secret_access_key_file: str | None = None
    email_postbox_endpoint_url: AnyHttpUrl = AnyHttpUrl("https://postbox.cloud.yandex.net")
    email_postbox_region: str = "ru-central1"
    email_sender_address: str | None = None
    email_sender_name: str = "OMA VERSTAS"
    email_sending_domain: str | None = None
    email_payload_key: SecretStr = SecretStr("bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE=")
    email_payload_key_file: str | None = None
    email_payload_previous_key: SecretStr | None = None
    email_payload_previous_key_file: str | None = None
    email_file_directory: str = "/tmp/smc-dev-emails"  # noqa: S108 - local-only fake inbox
    email_smtp_host: str | None = None
    email_smtp_port: int = Field(default=1025, ge=1, le=65_535)
    email_smtp_timeout_seconds: float = Field(default=15, ge=1, le=60)
    worker_id: str = Field(default="worker-local", min_length=1, max_length=96)
    worker_poll_seconds: float = Field(default=1.0, ge=0.05)
    worker_lease_seconds: int = Field(default=300, ge=10)
    worker_max_attempts: int = Field(default=6, ge=1, le=20)
    worker_heartbeat_seconds: int = Field(default=10, ge=1, le=60)
    worker_stale_seconds: int = Field(default=45, ge=5, le=600)
    worker_shutdown_grace_seconds: int = Field(default=60, ge=5, le=600)
    worker_succeeded_retention_days: int = Field(default=30, ge=1, le=365)
    worker_dead_retention_days: int = Field(default=90, ge=7, le=730)
    worker_instance_retention_days: int = Field(default=7, ge=1, le=90)
    worker_instance_file: str = "/tmp/smc-worker-instance-id"  # noqa: S108

    # Phase 4 provider-neutral private object storage and image pipeline.
    s3_endpoint_url: AnyHttpUrl | None = None
    s3_public_endpoint_url: AnyHttpUrl | None = None
    s3_region: str | None = None
    s3_bucket: str | None = None
    s3_access_key: SecretStr | None = None
    s3_access_key_file: str | None = None
    s3_secret_key: SecretStr | None = None
    s3_secret_key_file: str | None = None
    s3_manage_bucket: bool = False
    s3_upload_grant_seconds: int = Field(default=300, ge=30, le=900)
    s3_read_grant_seconds: int = Field(default=60, ge=15, le=300)
    media_upload_expiry_hours: int = Field(default=24, ge=1, le=168)
    media_max_input_bytes: int = Field(default=20 * 1024 * 1024, ge=1)
    media_max_pixels: int = Field(default=50_000_000, ge=1)
    media_max_dimension: int = Field(default=12_000, ge=1)
    media_max_photos_per_item: int = Field(default=10, ge=1, le=100)
    media_heif_enabled: bool = True
    # Phase 6 quarantined XLSX import and portable export boundaries.
    import_max_input_bytes: int = Field(default=20 * 1024 * 1024, ge=1)
    import_max_uncompressed_bytes: int = Field(default=100 * 1024 * 1024, ge=1)
    import_max_archive_members: int = Field(default=2_000, ge=1)
    import_max_sheets: int = Field(default=20, ge=1, le=100)
    import_max_rows_per_sheet: int = Field(default=10_000, ge=1)
    import_max_columns: int = Field(default=200, ge=1)
    import_max_cells: int = Field(default=250_000, ge=1)
    import_max_cell_text_chars: int = Field(default=32_767, ge=1)
    import_max_expanded_text_chars: int = Field(default=10_000_000, ge=1)
    import_context_rows: int = Field(default=20, ge=5, le=50)
    import_retention_days: int = Field(default=7, ge=1, le=30)
    export_retention_hours: int = Field(default=24, ge=1, le=168)
    export_max_original_bytes: int = Field(default=5 * 1024 * 1024 * 1024, ge=1)

    @model_validator(mode="before")
    @classmethod
    def resolve_secret_files(cls, raw: Any) -> Any:
        """Resolve mounted files once; deployed processes may not use direct secret values."""

        if not isinstance(raw, dict):
            return raw
        values = dict(raw)
        deployed = values.get("environment", RuntimeEnvironment.LOCAL) in _DEPLOYED_ENVIRONMENTS
        file_fields = {
            "csrf_signing_secret": "csrf_signing_secret_file",
            "email_payload_key": "email_payload_key_file",
            "email_payload_previous_key": "email_payload_previous_key_file",
            "s3_access_key": "s3_access_key_file",
            "s3_secret_key": "s3_secret_key_file",
            "email_api_key": "email_api_key_file",
            "email_postbox_access_key_id": "email_postbox_access_key_id_file",
            "email_postbox_secret_access_key": "email_postbox_secret_access_key_file",
        }
        for value_name, path_name in file_fields.items():
            path = values.get(path_name)
            direct = values.get(value_name)
            if path is not None and direct is not None:
                raise ValueError(f"{value_name} and {path_name} cannot both be supplied")
            if deployed and direct is not None:
                raise ValueError(f"deployed {value_name} must use {path_name}")
            if path is not None:
                values[value_name] = SecretStr(read_secret_file(str(path), name=path_name.upper()))

        if deployed:
            role = values.get("process_role", "api")
            required = [
                "db_runtime_password_file",
                "email_payload_key_file",
                "s3_access_key_file",
                "s3_secret_key_file",
            ]
            if role == "api":
                required.append("csrf_signing_secret_file")
                forbidden_email_files = (
                    "email_api_key_file",
                    "email_postbox_access_key_id_file",
                    "email_postbox_secret_access_key_file",
                )
                if any(values.get(name) is not None for name in forbidden_email_files):
                    raise ValueError("API process must not receive email provider credentials")
            elif values.get("email_provider") == "brevo":
                required.append("email_api_key_file")
            elif values.get("email_provider") == "yandex_postbox":
                required.extend(
                    (
                        "email_postbox_access_key_id_file",
                        "email_postbox_secret_access_key_file",
                    )
                )
            for name in required:
                if values.get(name) is None:
                    raise ValueError(f"deployed {name.upper()} is required")
            if values.get("database_url") is not None:
                raise ValueError("deployed SMC_DATABASE_URL must be built from password file")
            marker = values.get(
                "privacy_quarantine_marker",
                "/run/omaverstas-privacy-quarantine/active",
            )
            if not isinstance(marker, str) or not marker.startswith("/"):
                raise ValueError("deployed SMC_PRIVACY_QUARANTINE_MARKER must be an absolute path")
            host = values.get("db_host")
            database = values.get("postgres_db")
            if not isinstance(host, str) or not re.fullmatch(r"[a-zA-Z0-9.-]+", host):
                raise ValueError("deployed SMC_DB_HOST must be a plain private hostname")
            if not isinstance(database, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", database):
                raise ValueError("deployed SMC_POSTGRES_DB must be a safe database name")
            password = read_secret_file(
                str(values["db_runtime_password_file"]), name="SMC_DB_RUNTIME_PASSWORD_FILE"
            )
            values["database_url"] = SecretStr(
                deployed_database_url(
                    host=host,
                    database=database,
                    role="smc_runtime",
                    password=password,
                    environment=str(values.get("environment")),
                )
            )
        return values

    @field_validator("public_app_locale_path_en", "public_app_locale_path_ru")
    @classmethod
    def validate_public_app_locale_path(cls, value: str | None) -> str | None:
        """Accept only an explicit URL path prefix, never a second URL or query."""

        if value is None:
            return None
        if value == "":
            return ""
        parsed = urlparse(value)
        if (
            not value.startswith("/")
            or parsed.scheme
            or parsed.netloc
            or parsed.params
            or parsed.query
            or parsed.fragment
            or any(segment in {".", ".."} for segment in parsed.path.split("/"))
        ):
            raise ValueError("public app locale paths must be empty or absolute URL paths")
        return "/" + parsed.path.strip("/")

    @field_validator("messaging_exchange_enabled", "community_network_enabled", mode="before")
    @classmethod
    def validate_feature_gate(cls, value: object) -> bool:
        """Accept only explicit true/false values; ambiguous spellings must fail closed."""

        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().casefold()
            if normalized == "true":
                return True
            if normalized == "false":
                return False
        raise ValueError("feature gates must be true or false")

    @field_validator("email_sending_domain")
    @classmethod
    def validate_email_sending_domain(cls, value: str | None) -> str | None:
        """Keep the provider-status path an operator-supplied DNS name, never URL syntax."""

        if value is None:
            return None
        label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if len(value) > 253 or re.fullmatch(rf"{label}(?:\.{label})+", value) is None:
            raise ValueError("SMC_EMAIL_SENDING_DOMAIN must be a lowercase DNS name")
        return value

    @model_validator(mode="after")
    def validate_runtime_safety(self) -> Settings:
        """Reject production/staging settings that weaken current safety boundaries."""

        self.log_level = self.log_level.upper()
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("SMC_LOG_LEVEL must be a supported logging level")
        if self.worker_stale_seconds < self.worker_heartbeat_seconds * 3:
            raise ValueError("worker stale threshold must be at least three heartbeat intervals")

        parsed_database = urlparse(self.database_url.get_secret_value())
        if parsed_database.scheme != "postgresql+psycopg":
            raise ValueError("SMC_DATABASE_URL must use the PostgreSQL psycopg driver")

        storage_configured = self.storage_configured
        if self.environment in _DEPLOYED_ENVIRONMENTS:
            default_pool, default_overflow, pool_cap = (
                (3, 2, 5) if self.process_role == "worker" else (5, 5, 10)
            )
            if (self.db_pool_size if self.db_pool_size is not None else default_pool) + (
                self.db_max_overflow if self.db_max_overflow is not None else default_overflow
            ) > pool_cap:
                raise ValueError("deployed database pool exceeds its process connection budget")
            if self.debug:
                raise ValueError("debug mode is forbidden outside local/test environments")
            if self.public_app_url.scheme != "https":
                raise ValueError("staging and production public URLs must use HTTPS")
            if self.public_app_url.host in _LOOPBACK_HOSTS or (
                self.public_app_url.host and self.public_app_url.host.endswith(".localhost")
            ):
                raise ValueError("staging and production public URLs must not use localhost")
            if self.public_app_locale_path_en is None or self.public_app_locale_path_ru is None:
                raise ValueError(
                    "staging and production must explicitly configure both public app locale paths"
                )
            database_name = _database_name(parsed_database)
            if _is_test_database_name(database_name):
                raise ValueError("staging and production must not use a test database name")
            if self.environment is RuntimeEnvironment.STAGING and not _has_resource_marker(
                database_name, "staging"
            ):
                raise ValueError("staging database names must include a staging marker")
            if self.environment is RuntimeEnvironment.PRODUCTION and _has_resource_marker(
                database_name, "staging"
            ):
                raise ValueError("production must not use a staging database name")
            if parsed_database.hostname in _LOOPBACK_HOSTS:
                raise ValueError("staging and production databases must not use a loopback host")
            if (
                not parsed_database.password
                or len(parsed_database.password) < 24
                or (
                    parsed_database.password in _LOCAL_DATABASE_PASSWORDS
                    or "change-me" in parsed_database.password.lower()
                )
            ):
                raise ValueError("non-local database credentials must be supplied securely")
            if parsed_database.username in {"postgres", "smc_migration"}:
                raise ValueError(
                    "runtime database connections must not use an admin or migration role"
                )
            if not self.session_cookie_name.startswith("__Host-"):
                raise ValueError("staging and production session cookies must use __Host-")
            if self.process_role == "api":
                csrf_secret = self.csrf_signing_secret.get_secret_value()
                if len(csrf_secret) < 32 or csrf_secret in _LOCAL_CSRF_SECRETS:
                    raise ValueError("a non-placeholder CSRF signing secret is required")
            payload_key = self.email_payload_key.get_secret_value()
            if payload_key == _LOCAL_EMAIL_PAYLOAD_KEY:
                raise ValueError("a non-placeholder email payload key is required")
            active_key = _validated_payload_key(
                self.email_payload_key, name="SMC_EMAIL_PAYLOAD_KEY"
            )
            if (
                self.email_payload_previous_key is not None
                and _validated_payload_key(
                    self.email_payload_previous_key, name="SMC_EMAIL_PAYLOAD_PREVIOUS_KEY"
                )
                == active_key
            ):
                raise ValueError("previous job-payload key must differ from active key")
            if self.email_provider in {"file", "smtp"}:
                raise ValueError("local email adapters are forbidden outside local/test")
            if self.email_smtp_host is not None:
                raise ValueError("SMTP host configuration is local/test only")
            if (
                self.environment is RuntimeEnvironment.PRODUCTION
                and self.email_provider != "yandex_postbox"
            ):
                raise ValueError("production email provider must be yandex_postbox")
            if self.process_role == "worker" and self.email_provider == "brevo":
                if self.email_api_key is None or self.email_sender_address is None:
                    raise ValueError("deployed Brevo worker requires an API key and sender")
                key = self.email_api_key.get_secret_value()
                if len(key) < 24 or any(
                    marker in key.casefold() for marker in ("change-me", "placeholder", "test-only")
                ):
                    raise ValueError("deployed Brevo worker requires a non-placeholder API key")
                if (
                    not self.email_sending_domain
                    or self.email_sender_address.count("@") != 1
                    or not self.email_sender_address.split("@", 1)[0]
                    or self.email_sender_address.rsplit("@", 1)[-1].casefold()
                    != self.email_sending_domain.casefold()
                ):
                    raise ValueError("Brevo sender must match the configured sending domain")
                if self.environment is RuntimeEnvironment.PRODUCTION and (
                    self.email_sender_address != "noreply@omaverstas.com"
                    or self.email_sending_domain != "omaverstas.com"
                    or self.email_sender_name != "OMA VERSTAS"
                ):
                    raise ValueError("production Brevo sender must use the approved identity")
                if self.environment is RuntimeEnvironment.STAGING and (
                    self.email_sending_domain == "omaverstas.com"
                    or self.email_sender_address == "noreply@omaverstas.com"
                ):
                    raise ValueError("staging Brevo sender must be separate from production")
            if self.process_role == "worker" and self.email_provider == "yandex_postbox":
                if (
                    self.email_postbox_access_key_id is None
                    or self.email_postbox_secret_access_key is None
                    or self.email_sender_address is None
                ):
                    raise ValueError(
                        "deployed Yandex Cloud Postbox worker requires static credentials and sender"
                    )
                credentials = (
                    self.email_postbox_access_key_id.get_secret_value(),
                    self.email_postbox_secret_access_key.get_secret_value(),
                )
                if (
                    re.fullmatch(r"YC[a-zA-Z0-9_-]{23}", credentials[0]) is None
                    or re.fullmatch(r"YC[a-zA-Z0-9_-]{38}", credentials[1]) is None
                ):
                    raise ValueError(
                        "deployed Yandex Cloud Postbox worker requires a valid static-key pair"
                    )
                if (
                    not self.email_sending_domain
                    or self.email_sender_address.count("@") != 1
                    or not self.email_sender_address.split("@", 1)[0]
                    or self.email_sender_address.rsplit("@", 1)[-1].casefold()
                    != self.email_sending_domain.casefold()
                ):
                    raise ValueError(
                        "Yandex Cloud Postbox sender must match the configured sending domain"
                    )
                if str(self.email_postbox_endpoint_url).rstrip("/") != (
                    "https://postbox.cloud.yandex.net"
                ):
                    raise ValueError("deployed Yandex Cloud Postbox endpoint is fixed")
                if self.email_postbox_region != "ru-central1":
                    raise ValueError("deployed Yandex Cloud Postbox region must be ru-central1")
                if self.environment is RuntimeEnvironment.PRODUCTION and (
                    self.email_sender_address != "noreply@omaverstas.com"
                    or self.email_sending_domain != "omaverstas.com"
                    or self.email_sender_name != "OMA VERSTAS"
                ):
                    raise ValueError(
                        "production Yandex Cloud Postbox sender must use the approved identity"
                    )
                if self.environment is RuntimeEnvironment.STAGING and (
                    self.email_sending_domain == "omaverstas.com"
                    or self.email_sender_address == "noreply@omaverstas.com"
                ):
                    raise ValueError(
                        "staging Yandex Cloud Postbox sender must be separate from production"
                    )

            if not storage_configured:
                raise ValueError("private S3-compatible storage settings are required")
            if self.s3_manage_bucket:
                raise ValueError("bucket creation/CORS management is local/test only")
            if self.s3_endpoint_url is not None and self.s3_endpoint_url.scheme != "https":
                raise ValueError("non-local object storage endpoints must use HTTPS")
            if (
                self.s3_public_endpoint_url is not None
                and self.s3_public_endpoint_url.scheme != "https"
            ):
                raise ValueError("non-local public object storage endpoints must use HTTPS")
            if self.s3_secret_key is not None and "change-me" in (
                self.s3_secret_key.get_secret_value().lower()
            ):
                raise ValueError("non-local object storage credentials must not be placeholders")
            storage_hosts = {
                self.s3_endpoint_url.host if self.s3_endpoint_url is not None else None,
                self.s3_public_endpoint_url.host
                if self.s3_public_endpoint_url is not None
                else None,
            }
            if storage_hosts & _LOCAL_STORAGE_HOSTS:
                raise ValueError("local Garage/loopback object storage is forbidden")
            if self.s3_region is not None and self.s3_region.casefold() in _LOCAL_STORAGE_REGIONS:
                raise ValueError("the local Garage storage region is forbidden")
            if self.s3_bucket is not None and (
                self.s3_bucket.casefold() in _LOCAL_STORAGE_BUCKETS
                or _is_test_bucket_name(self.s3_bucket)
            ):
                raise ValueError("local/test object-storage buckets are forbidden")
            if (
                self.environment is RuntimeEnvironment.STAGING
                and self.s3_bucket is not None
                and not _has_resource_marker(self.s3_bucket, "staging")
            ):
                raise ValueError("staging bucket names must include a staging marker")
            if (
                self.environment is RuntimeEnvironment.PRODUCTION
                and self.s3_bucket is not None
                and _has_resource_marker(self.s3_bucket, "staging")
            ):
                raise ValueError("production must not use a staging bucket")
            if self.s3_access_key is not None and (
                self.s3_access_key.get_secret_value() in _LOCAL_STORAGE_ACCESS_KEYS
            ):
                raise ValueError("local/test object-storage credentials are forbidden")
            if self.s3_secret_key is not None and (
                self.s3_secret_key.get_secret_value() in _LOCAL_STORAGE_SECRET_KEYS
            ):
                raise ValueError("local/test object-storage credentials are forbidden")

        if self.process_role == "worker" and self.email_provider == "smtp":
            if not self.email_smtp_host or not self.email_sender_address:
                raise ValueError("local SMTP requires a host and sender address")

        if self.log_json is None:
            self.log_json = self.environment in _DEPLOYED_ENVIRONMENTS
        return self

    @property
    def storage_configured(self) -> bool:
        values = (
            self.s3_endpoint_url,
            self.s3_public_endpoint_url,
            self.s3_region,
            self.s3_bucket,
            self.s3_access_key,
            self.s3_secret_key,
        )
        supplied = [value is not None for value in values]
        if any(supplied) and not all(supplied):
            raise ValueError("all private S3-compatible storage settings must be supplied together")
        return all(supplied)

    @property
    def secure_cookies(self) -> bool:
        return self.environment in _DEPLOYED_ENVIRONMENTS

    def public_app_locale_path(self, locale: str) -> str:
        """Return the configured mount path for one supported Angular locale."""

        paths = {
            "en": self.public_app_locale_path_en or "",
            "ru": self.public_app_locale_path_ru or "",
        }
        try:
            return paths[locale]
        except KeyError as exc:
            raise ValueError("unsupported public app locale") from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process."""

    return Settings()


def safe_configuration_summary(settings: Settings) -> dict[str, object]:
    """Return allowlisted operator metadata without endpoints, identities, or secrets."""

    return {
        "debug": settings.debug,
        "email_provider": settings.email_provider,
        "environment": settings.environment.value,
        "log_json": bool(settings.log_json),
        "messaging_exchange_enabled": settings.messaging_exchange_enabled,
        "community_network_enabled": settings.community_network_enabled,
        "process_role": settings.process_role,
        "public_url_scheme": settings.public_app_url.scheme,
        "storage": "s3" if settings.storage_configured else "unavailable",
        "valid": True,
    }


def main(argv: list[str] | None = None) -> None:
    """Validate configuration without contacting configured providers."""

    parser = argparse.ArgumentParser(description="Scale Model Collection configuration policy")
    parser.add_argument("command", choices=("validate",))
    args = parser.parse_args(argv)
    if args.command == "validate":
        print(json.dumps(safe_configuration_summary(Settings()), sort_keys=True))


if __name__ == "__main__":
    main()
