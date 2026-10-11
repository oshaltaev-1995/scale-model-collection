"""Offline HTTP contract for the production-capable transactional adapter."""

import base64
import json
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
import pytest

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import (
    AmbiguousEmailError,
    BrevoEmailService,
    EmailCommand,
    NotificationEmailCommand,
    PermanentEmailError,
    TransientEmailError,
)

_SECRET_TREE = TemporaryDirectory(prefix="smc-brevo-secrets-")


def _mounted(name: str, value: str) -> str:
    path = Path(_SECRET_TREE.name) / name
    path.write_text(value, encoding="utf-8")
    path.chmod(0o600)
    return str(path)


def _production_settings() -> Settings:
    return Settings(
        # Historical adapter remains covered in staging; production now fails closed on Postbox.
        environment=RuntimeEnvironment.STAGING,
        process_role="worker",
        database_url=None,  # type: ignore[arg-type] - file-derived before model validation
        s3_access_key=None,
        s3_secret_key=None,
        db_host="db.example.invalid",
        postgres_db="collector_staging",
        db_runtime_password_file=_mounted("runtime-password", "synthetic-secure-password-long"),
        public_app_url="https://staging.example.invalid",  # type: ignore[arg-type]
        public_app_locale_path_en="/en",
        public_app_locale_path_ru="/ru",
        session_cookie_name="__Host-smc-session",
        email_provider="brevo",
        email_api_key_file=_mounted("brevo-key", "xkeysib-" + "a" * 40),
        email_sender_address="sender@staging.example.invalid",
        email_sending_domain="staging.example.invalid",
        email_payload_key_file=_mounted(
            "payload-key", base64.urlsafe_b64encode(b"x" * 32).decode()
        ),
        s3_endpoint_url="https://s3.example.invalid",  # type: ignore[arg-type]
        s3_public_endpoint_url="https://s3-public.example.invalid",  # type: ignore[arg-type]
        s3_region="ru-central1",
        s3_bucket="omaverstas-staging-media-synthetic",
        s3_access_key_file=_mounted("s3-access", "synthetic-s3-access"),
        s3_secret_key_file=_mounted("s3-secret", "synthetic-s3-secret"),
    )


def _transport(
    on_send: Callable[[httpx.Request], httpx.Response],
    *,
    verified: bool = True,
) -> httpx.MockTransport:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.brevo.com"
        assert request.headers["api-key"] == "xkeysib-" + "a" * 40
        if request.method == "GET":
            assert request.url.path == "/v3/senders/domains/staging.example.invalid"
            return httpx.Response(200, json={"verified": verified, "authenticated": verified})
        assert request.method == "POST"
        assert request.url.path == "/v3/smtp/email"
        return on_send(request)

    return httpx.MockTransport(respond)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["verification", "password_reset"])
@pytest.mark.parametrize("locale", ["en", "ru"])
async def test_brevo_account_mail_is_branded_localized_multipart_and_scoped(
    kind: str, locale: str
) -> None:
    seen: list[dict[str, object]] = []

    def accepted(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(201, json={"messageId": "provider-message-id"})

    service = BrevoEmailService(_production_settings(), transport=_transport(accepted))
    command = EmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.invalid",
        locale=locale,
        link=f'https://omaverstas.com/{locale}/action?token=private"&x=<script>',
    )
    result = (
        await service.send_verification_email(command)
        if kind == "verification"
        else await service.send_password_reset_email(command)
    )
    assert result == "provider-message-id"
    assert len(seen) == 1
    payload = seen[0]
    assert payload["sender"] == {
        "email": "sender@staging.example.invalid",
        "name": "OMA VERSTAS",
    }
    assert payload["to"] == [{"email": "collector@example.invalid"}]
    assert payload["headers"] == {"idempotencyKey": str(command.intent_id)}
    assert "templateId" not in payload and "replyTo" not in payload
    assert "OMA VERSTAS" in str(payload["subject"])
    assert command.link in str(payload["textContent"])
    assert command.link not in str(payload["htmlContent"])
    assert "&quot;" in str(payload["htmlContent"])
    assert "&lt;script&gt;" in str(payload["htmlContent"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind", ["item_comment_created", "comment_reply_created", "mention_created"]
)
@pytest.mark.parametrize("locale", ["en", "ru"])
async def test_brevo_notification_mail_uses_current_minimal_escaped_context(
    kind: str, locale: str
) -> None:
    seen: list[dict[str, object]] = []

    def accepted(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(201, json={"messageId": "notification-provider-id"})

    command = NotificationEmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.invalid",
        locale=locale,
        notification_type=kind,
        actor_display_name='<script>alert("actor")</script>',
        actor_handle="safe-handle",
        item_name="Model <img onerror=alert(1)>",
        link=f"https://omaverstas.com/{locale}/u/owner/items/00000000-0000-0000-0000-000000000001",
    )
    service = BrevoEmailService(_production_settings(), transport=_transport(accepted))
    assert await service.send_notification_email(command) == "notification-provider-id"
    payload = seen[0]
    assert payload["headers"] == {"idempotencyKey": str(command.intent_id)}
    assert command.link in str(payload["textContent"])
    assert "<script>" not in str(payload["htmlContent"])
    assert "&lt;script&gt;" in str(payload["htmlContent"])
    assert "<img" not in str(payload["htmlContent"])
    assert "&lt;img" in str(payload["htmlContent"])
    assert not any(
        field in payload for field in ("commentBody", "privateMedia", "reportEvidence", "price")
    )


@pytest.mark.asyncio
async def test_brevo_never_sends_when_sender_domain_is_not_verified() -> None:
    def unexpected_send(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("unverified sender reached send endpoint")

    service = BrevoEmailService(
        _production_settings(), transport=_transport(unexpected_send, verified=False)
    )
    with pytest.raises(PermanentEmailError, match="not verified"):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
async def test_brevo_health_check_is_read_only_and_requires_verified_domain() -> None:
    def unexpected_send(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("health check attempted to send email")

    await BrevoEmailService(
        _production_settings(), transport=_transport(unexpected_send)
    ).check_readiness()
    with pytest.raises(PermanentEmailError, match="not verified"):
        await BrevoEmailService(
            _production_settings(), transport=_transport(unexpected_send, verified=False)
        ).check_readiness()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 403, 422])
async def test_brevo_permanent_rejection_does_not_retry(status: int) -> None:
    service = BrevoEmailService(
        _production_settings(), transport=_transport(lambda _r: httpx.Response(status))
    )
    with pytest.raises(PermanentEmailError, match=str(status)):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 503])
async def test_brevo_transient_rejection_uses_existing_worker_retry(status: int) -> None:
    service = BrevoEmailService(
        _production_settings(),
        transport=_transport(lambda _r: httpx.Response(status, headers={"Retry-After": "9"})),
    )
    with pytest.raises(TransientEmailError) as captured:
        await service.send_password_reset_email(
            EmailCommand(uuid4(), "collector@example.invalid", "ru", "https://omaverstas.com/ru")
        )
    assert captured.value.retry_after_seconds == 9


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure,expected",
    [
        (httpx.ConnectError("connection unavailable"), TransientEmailError),
        (httpx.ReadTimeout("outcome unknown"), AmbiguousEmailError),
    ],
)
async def test_brevo_network_failures_are_bounded(
    failure: httpx.TransportError, expected: type[Exception]
) -> None:
    def fails(_request: httpx.Request) -> httpx.Response:
        raise failure

    service = BrevoEmailService(_production_settings(), transport=_transport(fails))
    with pytest.raises(expected):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, json={"code": "duplicate_parameter"}),
        httpx.Response(201, json={}),
        httpx.Response(201, text="invalid response"),
    ],
)
async def test_brevo_uncertain_acceptance_is_not_reported_sent(response: httpx.Response) -> None:
    service = BrevoEmailService(_production_settings(), transport=_transport(lambda _r: response))
    with pytest.raises(AmbiguousEmailError):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
async def test_brevo_error_does_not_reveal_key_or_provider_body(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "xkeysib-" + "a" * 40
    service = BrevoEmailService(
        _production_settings(),
        transport=_transport(
            lambda _r: httpx.Response(401, json={"message": "provider-private-diagnostic"})
        ),
    )
    with pytest.raises(PermanentEmailError) as captured:
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )
    visible = str(captured.value) + caplog.text
    assert secret not in visible
    assert "provider-private-diagnostic" not in visible
