"""Security primitive tests that do not require PostgreSQL."""

import base64
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException, Request, Response

from scale_model_collection.auth import set_session_cookies, validate_origin_and_content_type
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.security import (
    PasswordPolicyError,
    create_anonymous_csrf,
    decrypt_job_payload,
    encrypt_job_payload,
    normalize_email,
    normalize_password,
    token_digest,
    utcnow,
)

PRODUCTION_STORAGE = {
    "s3_endpoint_url": "https://storage.internal.example",
    "s3_public_endpoint_url": "https://storage.example",
    "s3_region": "eu-test-1",
    "s3_bucket": "private-media",
}
PRODUCTION_LOCALE_PATHS = {
    "public_app_locale_path_en": "/en",
    "public_app_locale_path_ru": "/ru",
}


def _deployed_settings(
    root: Path,
    *,
    environment: RuntimeEnvironment = RuntimeEnvironment.PRODUCTION,
    process_role: str = "api",
    **overrides: object,
) -> Settings:
    def mounted(name: str, value: str) -> str:
        path = root / name
        path.write_text(value, encoding="utf-8")
        path.chmod(0o600)
        return str(path)

    values: dict[str, object] = {
        "environment": environment,
        "process_role": process_role,
        "database_url": None,
        "s3_access_key": None,
        "s3_secret_key": None,
        "db_host": "db.internal.example",
        "postgres_db": "app_staging" if environment is RuntimeEnvironment.STAGING else "app",
        "db_runtime_password_file": mounted("runtime-password", "synthetic-secure-password-long"),
        "public_app_url": "https://collection.example",
        "session_cookie_name": "__Host-smc-session",
        "email_provider": "mailganer",
        "email_payload_key_file": mounted(
            "payload-key", base64.urlsafe_b64encode(b"x" * 32).decode()
        ),
        "s3_access_key_file": mounted("s3-access", "synthetic-storage-access"),
        "s3_secret_key_file": mounted("s3-secret", "synthetic-storage-secret"),
        **PRODUCTION_LOCALE_PATHS,
        **PRODUCTION_STORAGE,
    }
    if environment is RuntimeEnvironment.STAGING:
        values["s3_bucket"] = "private-staging-media"
    if process_role == "api":
        values["csrf_signing_secret_file"] = mounted(
            "csrf-secret", "synthetic-csrf-signing-material-32-characters"
        )
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def test_password_boundaries_and_email_normalization(settings: Settings) -> None:
    assert normalize_email("  Collector@Example.COM ") == "collector@example.com"
    assert normalize_password("fifteen-chars-ok", email="a@example.com") == "fifteen-chars-ok"
    for rejected in ("too-short", "x" * 129):
        try:
            normalize_password(rejected)
        except PasswordPolicyError:
            pass
        else:
            raise AssertionError("password outside 15-128 characters was accepted")


def test_anonymous_csrf_is_signed_and_expires(settings: Settings) -> None:
    now = utcnow()
    token = create_anonymous_csrf(settings, now=now)
    from scale_model_collection.security import validate_anonymous_csrf

    assert validate_anonymous_csrf(token, settings, now=now)
    assert not validate_anonymous_csrf(token + "x", settings, now=now)
    assert not validate_anonymous_csrf(token, settings, now=now + timedelta(hours=2))


def test_job_payload_uses_authenticated_encryption(settings: Settings) -> None:
    job_id = "9af23fc9-6de0-4e66-a4f1-b46db05e148e"
    payload = {"recipient": "private@example.com", "link": "https://example.test/?token=raw"}
    encrypted = encrypt_job_payload(payload, job_id=job_id, settings=settings)
    assert b"private@example.com" not in encrypted
    assert b"token=raw" not in encrypted
    assert decrypt_job_payload(encrypted, job_id=job_id, settings=settings) == payload


def test_non_local_rejects_unsafe_cookie_and_placeholder_secrets(tmp_path: Path) -> None:
    try:
        _deployed_settings(
            tmp_path, environment=RuntimeEnvironment.STAGING, session_cookie_name="smc-session"
        )
    except ValueError as exc:
        assert "__Host-" in str(exc)
    else:
        raise AssertionError("unsafe staging cookie was accepted")


def test_provider_credentials_can_remain_worker_only(tmp_path: Path) -> None:
    settings = _deployed_settings(tmp_path)
    assert settings.process_role == "api"
    try:
        _deployed_settings(tmp_path, process_role="worker")
    except ValueError as exc:
        assert "EMAIL_API_KEY_FILE" in str(exc)
    else:
        raise AssertionError("production worker accepted incomplete provider configuration")


def test_non_local_storage_requires_tls_and_external_bucket_provisioning(tmp_path: Path) -> None:
    unsafe_storage = {
        **PRODUCTION_STORAGE,
        "s3_endpoint_url": "http://storage.internal.example",
        "s3_manage_bucket": True,
    }
    try:
        _deployed_settings(tmp_path, **unsafe_storage)
    except ValueError as exc:
        assert "bucket creation" in str(exc) or "HTTPS" in str(exc)
    else:
        raise AssertionError("production accepted local bucket management or plaintext S3")


def test_token_digest_is_fixed_length_and_deterministic() -> None:
    assert token_digest("secret") == token_digest("secret")
    assert len(token_digest("secret")) == 32


def test_production_session_cookie_has_approved_host_attributes(tmp_path: Path) -> None:
    settings = _deployed_settings(tmp_path)
    response = Response()
    set_session_cookies(
        response,
        session_token="opaque",
        csrf_token="csrf",
        absolute_expires_at=utcnow() + timedelta(days=30),
        settings=settings,
    )
    session_cookie = next(
        value for value in response.headers.getlist("set-cookie") if value.startswith("__Host-")
    )
    assert "Secure" in session_cookie
    assert "HttpOnly" in session_cookie
    assert "SameSite=lax" in session_cookie
    assert "Path=/" in session_cookie
    assert "Domain=" not in session_cookie


def _request_with_headers(headers: dict[str, str]) -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/auth/logout",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
        }
    )


@pytest.mark.parametrize(
    "origin",
    [
        "https://collection.example.attacker.invalid",
        "https://attacker.invalid/?https://collection.example",
        "null",
        "https://collection.example/path",
        "https://user@collection.example",
    ],
)
def test_origin_validation_rejects_confusing_or_malformed_values(
    tmp_path: Path, origin: str
) -> None:
    settings = _deployed_settings(tmp_path)
    request = _request_with_headers({"Origin": origin, "Content-Type": "application/json"})

    with pytest.raises(HTTPException) as caught:
        validate_origin_and_content_type(request, settings)

    assert caught.value.status_code == 403
    assert caught.value.detail == {"code": "AUTH_ORIGIN_INVALID"}


@pytest.mark.parametrize("header", ["Origin", "Referer"])
@pytest.mark.parametrize("value", ["https://[", "https://[::1"])
def test_origin_validation_rejects_malformed_ipv6(tmp_path: Path, header: str, value: str) -> None:
    settings = _deployed_settings(tmp_path)
    request = _request_with_headers({header: value, "Content-Type": "application/json"})

    with pytest.raises(HTTPException) as caught:
        validate_origin_and_content_type(request, settings)

    assert caught.value.status_code == 403
    assert caught.value.detail == {"code": "AUTH_ORIGIN_INVALID"}


@pytest.mark.parametrize("header", ["Origin", "Referer"])
def test_origin_validation_accepts_the_exact_configured_ipv6_origin(
    tmp_path: Path, header: str
) -> None:
    settings = _deployed_settings(tmp_path, public_app_url="https://[::1]")
    value = "https://[::1]" if header == "Origin" else "https://[::1]/ru/login"
    request = _request_with_headers({header: value, "Content-Type": "application/json"})

    validate_origin_and_content_type(request, settings)


def test_origin_validation_accepts_only_the_exact_configured_origin(tmp_path: Path) -> None:
    settings = _deployed_settings(tmp_path)
    request = _request_with_headers(
        {"Origin": "https://collection.example", "Content-Type": "application/json"}
    )

    validate_origin_and_content_type(request, settings)


@pytest.mark.parametrize("environment", [RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION])
def test_deployed_application_does_not_publish_interactive_api_schema(
    tmp_path: Path, environment: RuntimeEnvironment
) -> None:
    settings = _deployed_settings(tmp_path, environment=environment)
    app = create_app(settings=settings)
    paths = {getattr(route, "path", None) for route in app.routes}

    assert "/docs" not in paths
    assert "/redoc" not in paths
    assert "/openapi.json" not in paths


def test_local_and_test_application_keep_developer_api_schema(settings: Settings) -> None:
    app = create_app(settings=settings)
    paths = {getattr(route, "path", None) for route in app.routes}

    assert {"/docs", "/redoc", "/openapi.json"} <= paths


@pytest.mark.parametrize(
    "value",
    [
        "a" * 15,
        "1234567890123456789",
        "йцукенЙЦУКЕНйцукен",
        "Password 12345678!",
        "correct horse battery staple",
        "ОлегОлегОлегОлег",
        "Oma Verstas 2026!",
        "ПАРОЛЬ-123456789",
    ],
)
def test_password_blocks_common_variants_and_repeated_sequences(value: str) -> None:
    with pytest.raises(PasswordPolicyError, match="AUTH_PASSWORD_BLOCKED"):
        normalize_password(value)


def test_password_phrases_and_exact_length_limits_preserve_user_input() -> None:
    for phrase in ("тихая синяя река", "Volga GAZ 24-02", "  Волга 1970-го!  ", "End" + "x" * 125):
        assert normalize_password(phrase) == phrase
