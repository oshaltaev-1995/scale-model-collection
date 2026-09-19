"""Auth action links match the explicitly configured Angular locale mounts."""

from urllib.parse import parse_qs, urlparse

from pydantic import AnyHttpUrl, SecretStr

from scale_model_collection.auth import _action_link
from scale_model_collection.config import RuntimeEnvironment, Settings


def _settings(*, en_path: str | None = None, ru_path: str | None = None) -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://app:secret@postgres/app"),
        public_app_url="http://localhost:4200",  # type: ignore[arg-type]
        public_app_locale_path_en=en_path,
        public_app_locale_path_ru=ru_path,
    )


def test_local_auth_links_use_localized_mounts_for_both_locales() -> None:
    settings = _settings(en_path="/en", ru_path="/ru")

    assert _action_link(settings, "en", "/verify-email", "verify-token") == (
        "http://localhost:4200/en/verify-email?token=verify-token"
    )
    assert _action_link(settings, "ru", "/reset-password", "reset-token") == (
        "http://localhost:4200/ru/reset-password?token=reset-token"
    )


def test_localized_build_links_use_each_explicit_mount_path_and_preserve_token() -> None:
    settings = _settings(en_path="/en/", ru_path="/ru/")
    token = "raw-token_+/="

    verification = _action_link(settings, "en", "/verify-email", token)
    reset = _action_link(settings, "ru", "/reset-password", token)

    assert urlparse(verification).path == "/en/verify-email"
    assert urlparse(reset).path == "/ru/reset-password"
    assert parse_qs(urlparse(verification).query)["token"] == [token]
    assert parse_qs(urlparse(reset).query)["token"] == [token]


def test_intended_production_origin_is_configuration_not_a_hardcoded_link() -> None:
    settings = _settings(en_path="/en", ru_path="/ru")
    settings.public_app_url = AnyHttpUrl("https://omaverstas.com")

    assert _action_link(settings, "en", "/verify-email", "token") == (
        "https://omaverstas.com/en/verify-email?token=token"
    )
    assert _action_link(settings, "ru", "/reset-password", "token") == (
        "https://omaverstas.com/ru/reset-password?token=token"
    )
