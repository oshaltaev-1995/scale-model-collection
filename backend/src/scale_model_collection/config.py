"""Typed, environment-driven application settings."""

from enum import StrEnum
from functools import lru_cache
from urllib.parse import urlparse

from pydantic import AnyHttpUrl, SecretStr, model_validator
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
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool | None = None

    # Approved Phase 1 security policy boundaries. No auth behavior is implemented here.
    session_cookie_name: str = "__Host-smc-session"
    session_idle_days: int = 14
    session_absolute_days: int = 30
    csrf_header_name: str = "X-XSRF-TOKEN"

    # Provider-neutral future boundaries. These are optional until their modules exist.
    s3_endpoint_url: AnyHttpUrl | None = None
    s3_region: str | None = None
    s3_bucket: str | None = None
    s3_access_key: SecretStr | None = None
    s3_secret_key: SecretStr | None = None
    email_provider: str | None = None
    email_api_key: SecretStr | None = None
    email_sending_domain: str | None = None

    @model_validator(mode="after")
    def validate_runtime_safety(self) -> Settings:
        """Reject production/staging settings that weaken current safety boundaries."""

        self.log_level = self.log_level.upper()
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("SMC_LOG_LEVEL must be a supported logging level")

        parsed_database = urlparse(self.database_url.get_secret_value())
        if parsed_database.scheme != "postgresql+psycopg":
            raise ValueError("SMC_DATABASE_URL must use the PostgreSQL psycopg driver")

        if self.environment in {RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION}:
            if self.debug:
                raise ValueError("debug mode is forbidden outside local/test environments")
            if self.public_app_url.scheme != "https":
                raise ValueError("staging and production public URLs must use HTTPS")
            if not parsed_database.password or "change-me" in parsed_database.password.lower():
                raise ValueError("non-local database credentials must be supplied securely")

        if self.environment is RuntimeEnvironment.PRODUCTION:
            if parsed_database.hostname in {None, "localhost", "127.0.0.1", "::1"}:
                raise ValueError("production database must not use a loopback host")

        if self.log_json is None:
            self.log_json = self.environment in {
                RuntimeEnvironment.STAGING,
                RuntimeEnvironment.PRODUCTION,
            }
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process."""

    return Settings()
