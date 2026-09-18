"""Security primitive tests that do not require PostgreSQL."""

from datetime import timedelta

from fastapi import Response
from pydantic import SecretStr

from scale_model_collection.auth import set_session_cookies
from scale_model_collection.config import RuntimeEnvironment, Settings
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
    "s3_access_key": SecretStr("storage-access-key"),
    "s3_secret_key": SecretStr("storage-secret-key"),
}
PRODUCTION_LOCALE_PATHS = {
    "public_app_locale_path_en": "/en",
    "public_app_locale_path_ru": "/ru",
}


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


def test_non_local_rejects_unsafe_cookie_and_placeholder_secrets() -> None:
    try:
        Settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr("postgresql+psycopg://app:secure@db/app_staging"),
            public_app_url="https://example.com",
            session_cookie_name="smc-session",
            **PRODUCTION_LOCALE_PATHS,
        )
    except ValueError as exc:
        assert "__Host-" in str(exc)
    else:
        raise AssertionError("unsafe staging cookie was accepted")


def test_provider_credentials_can_remain_worker_only() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.PRODUCTION,
        database_url=SecretStr("postgresql+psycopg://app:secure@db/app"),
        public_app_url="https://collection.example",
        session_cookie_name="__Host-smc-session",
        csrf_signing_secret=SecretStr("a-real-non-placeholder-csrf-signing-secret"),
        email_provider="brevo",
        email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
        **PRODUCTION_LOCALE_PATHS,
        **PRODUCTION_STORAGE,
    )
    assert settings.process_role == "api"

    try:
        Settings(
            environment=RuntimeEnvironment.PRODUCTION,
            process_role="worker",
            database_url=SecretStr("postgresql+psycopg://app:secure@db/app"),
            public_app_url="https://collection.example",
            session_cookie_name="__Host-smc-session",
            csrf_signing_secret=SecretStr("a-real-non-placeholder-csrf-signing-secret"),
            email_provider="brevo",
            email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
            **PRODUCTION_LOCALE_PATHS,
            **PRODUCTION_STORAGE,
        )
    except ValueError as exc:
        assert "Brevo" in str(exc)
    else:
        raise AssertionError("production worker accepted incomplete provider configuration")


def test_non_local_storage_requires_tls_and_external_bucket_provisioning() -> None:
    unsafe_storage = {
        **PRODUCTION_STORAGE,
        "s3_endpoint_url": "http://storage.internal.example",
        "s3_manage_bucket": True,
    }
    try:
        Settings(
            environment=RuntimeEnvironment.PRODUCTION,
            database_url=SecretStr("postgresql+psycopg://app:secure@db/app"),
            public_app_url="https://collection.example",
            session_cookie_name="__Host-smc-session",
            csrf_signing_secret=SecretStr("a-real-non-placeholder-csrf-signing-secret"),
            email_provider="brevo",
            email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
            **PRODUCTION_LOCALE_PATHS,
            **unsafe_storage,
        )
    except ValueError as exc:
        assert "bucket creation" in str(exc) or "HTTPS" in str(exc)
    else:
        raise AssertionError("production accepted local bucket management or plaintext S3")


def test_token_digest_is_fixed_length_and_deterministic() -> None:
    assert token_digest("secret") == token_digest("secret")
    assert len(token_digest("secret")) == 32


def test_production_session_cookie_has_approved_host_attributes() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.PRODUCTION,
        database_url=SecretStr("postgresql+psycopg://app:secure@db/app"),
        public_app_url="https://collection.example",
        session_cookie_name="__Host-smc-session",
        csrf_signing_secret=SecretStr("a-real-non-placeholder-csrf-signing-secret"),
        email_provider="brevo",
        email_api_key=SecretStr("provider-secret"),
        email_sender_address="mail@collection.example",
        email_verification_template_en=1,
        email_verification_template_ru=2,
        email_reset_template_en=3,
        email_reset_template_ru=4,
        email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
        **PRODUCTION_LOCALE_PATHS,
        **PRODUCTION_STORAGE,
    )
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
