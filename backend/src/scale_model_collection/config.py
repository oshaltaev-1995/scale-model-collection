"""Typed, environment-driven application settings."""

from enum import StrEnum
from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RuntimeEnvironment(StrEnum):
    """Supported runtime modes."""

    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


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
    public_app_url: AnyHttpUrl = AnyHttpUrl("http://localhost:4200")
    public_app_locale_path_en: str | None = None
    public_app_locale_path_ru: str | None = None
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool | None = None

    # Approved Phase 1 identity and security controls.
    session_cookie_name: str = "smc-session"
    session_idle_days: int = Field(default=14, ge=1)
    session_absolute_days: int = Field(default=30, ge=1)
    session_last_seen_throttle_seconds: int = Field(default=300, ge=0)
    csrf_header_name: str = "X-XSRF-TOKEN"
    csrf_cookie_name: str = "XSRF-TOKEN"
    csrf_signing_secret: SecretStr = SecretStr("local-test-only-csrf-secret-change-me")
    verification_ttl_hours: int = Field(default=24, ge=1)
    reset_ttl_minutes: int = Field(default=60, ge=1)
    argon2_memory_kib: int = Field(default=65_536, ge=19_456)
    argon2_time_cost: int = Field(default=3, ge=2)
    argon2_parallelism: int = Field(default=4, ge=1)
    auth_rate_limit_count: int = Field(default=10, ge=1)
    auth_rate_limit_window_seconds: int = Field(default=900, ge=60)

    # Auth-email queue and provider-neutral adapter.
    process_role: Literal["api", "worker"] = "api"
    email_provider: Literal["file", "smtp", "brevo"] = "file"
    email_api_key: SecretStr | None = None
    email_sender_address: str | None = None
    email_sender_name: str = "Scale Model Collection"
    email_verification_template_en: int | None = None
    email_verification_template_ru: int | None = None
    email_reset_template_en: int | None = None
    email_reset_template_ru: int | None = None
    email_payload_key: SecretStr = SecretStr("bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE=")
    email_file_directory: str = "/tmp/smc-dev-emails"  # noqa: S108 - local-only fake inbox
    email_smtp_host: str | None = None
    email_smtp_port: int = Field(default=1025, ge=1, le=65_535)
    email_smtp_timeout_seconds: float = Field(default=15, ge=1, le=60)
    worker_id: str = "worker-local"
    worker_poll_seconds: float = Field(default=1.0, ge=0.05)
    worker_lease_seconds: int = Field(default=300, ge=10)
    worker_max_attempts: int = Field(default=6, ge=1, le=20)

    # Phase 4 provider-neutral private object storage and image pipeline.
    s3_endpoint_url: AnyHttpUrl | None = None
    s3_public_endpoint_url: AnyHttpUrl | None = None
    s3_region: str | None = None
    s3_bucket: str | None = None
    s3_access_key: SecretStr | None = None
    s3_secret_key: SecretStr | None = None
    s3_manage_bucket: bool = False
    s3_upload_grant_seconds: int = Field(default=300, ge=30, le=900)
    s3_read_grant_seconds: int = Field(default=60, ge=15, le=300)
    media_upload_expiry_hours: int = Field(default=24, ge=1, le=168)
    media_max_input_bytes: int = Field(default=20 * 1024 * 1024, ge=1)
    media_max_pixels: int = Field(default=50_000_000, ge=1)
    media_max_dimension: int = Field(default=12_000, ge=1)
    media_max_photos_per_item: int = Field(default=10, ge=1, le=100)
    media_heif_enabled: bool = True
    email_sending_domain: str | None = None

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

    @model_validator(mode="after")
    def validate_runtime_safety(self) -> Settings:
        """Reject production/staging settings that weaken current safety boundaries."""

        self.log_level = self.log_level.upper()
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("SMC_LOG_LEVEL must be a supported logging level")

        parsed_database = urlparse(self.database_url.get_secret_value())
        if parsed_database.scheme != "postgresql+psycopg":
            raise ValueError("SMC_DATABASE_URL must use the PostgreSQL psycopg driver")

        storage_configured = self.storage_configured
        if self.environment in {RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION}:
            if self.debug:
                raise ValueError("debug mode is forbidden outside local/test environments")
            if self.public_app_url.scheme != "https":
                raise ValueError("staging and production public URLs must use HTTPS")
            if self.public_app_locale_path_en is None or self.public_app_locale_path_ru is None:
                raise ValueError(
                    "staging and production must explicitly configure both public app locale paths"
                )
            if not parsed_database.password or "change-me" in parsed_database.password.lower():
                raise ValueError("non-local database credentials must be supplied securely")
            if not self.session_cookie_name.startswith("__Host-"):
                raise ValueError("staging and production session cookies must use __Host-")
            if "change-me" in self.csrf_signing_secret.get_secret_value():
                raise ValueError("a non-placeholder CSRF signing secret is required")
            if self.email_payload_key.get_secret_value() == (
                "bG9jYWwtdGVzdC1vbmx5LTMyLWJ5dGUta2V5ISEhISE="
            ):
                raise ValueError("a non-placeholder email payload key is required")
            if self.email_provider in {"file", "smtp"}:
                raise ValueError("local email adapters are forbidden outside local/test")
            if self.process_role == "worker" and self.email_provider == "brevo":
                brevo_required = (
                    self.email_api_key,
                    self.email_sender_address,
                    self.email_verification_template_en,
                    self.email_verification_template_ru,
                    self.email_reset_template_en,
                    self.email_reset_template_ru,
                )
                if any(value is None for value in brevo_required):
                    raise ValueError("Brevo key, sender, and RU/EN templates are required")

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

        if self.process_role == "worker" and self.email_provider == "smtp":
            if not self.email_smtp_host or not self.email_sender_address:
                raise ValueError("local SMTP requires a host and sender address")

        if self.environment is RuntimeEnvironment.PRODUCTION:
            if parsed_database.hostname in {None, "localhost", "127.0.0.1", "::1"}:
                raise ValueError("production database must not use a loopback host")

        if self.log_json is None:
            self.log_json = self.environment in {
                RuntimeEnvironment.STAGING,
                RuntimeEnvironment.PRODUCTION,
            }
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
        return self.environment in {RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION}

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
