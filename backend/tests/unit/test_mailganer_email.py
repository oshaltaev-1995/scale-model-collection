"""Offline HTTP contract tests for the Mailganer production adapter."""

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
    EmailCommand,
    MailganerEmailService,
    NotificationEmailCommand,
    PermanentEmailError,
    TransientEmailError,
    build_email_service,
)

_SECRET_TREE = TemporaryDirectory(prefix="smc-mailganer-secrets-")
_API_KEY = "synthetic-mailganer-api-key-" + "A" * 32


def _mounted(name: str, value: str) -> str:
    path = Path(_SECRET_TREE.name) / name
    path.write_text(value, encoding="utf-8")
    path.chmod(0o600)
    return str(path)


def _production_settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.PRODUCTION,
        process_role="worker",
        database_url=None,  # type: ignore[arg-type]
        s3_access_key=None,
        s3_secret_key=None,
        db_host="db.example.invalid",
        postgres_db="collector",
        db_runtime_password_file=_mounted("runtime-password", "synthetic-secure-password-long"),
        public_app_url="https://omaverstas.com",  # type: ignore[arg-type]
        public_app_locale_path_en="/en",
        public_app_locale_path_ru="/ru",
        session_cookie_name="__Host-smc-session",
        email_provider="mailganer",
        email_api_key_file=_mounted("mailganer-key", _API_KEY),
        email_sender_address="noreply@omaverstas.com",
        email_sending_domain="omaverstas.com",
        email_payload_key_file=_mounted(
            "payload-key", base64.urlsafe_b64encode(b"x" * 32).decode()
        ),
        s3_endpoint_url="https://s3.example.invalid",  # type: ignore[arg-type]
        s3_public_endpoint_url="https://s3-public.example.invalid",  # type: ignore[arg-type]
        s3_region="ru-central1",
        s3_bucket="omaverstas-production-media",
        s3_access_key_file=_mounted("s3-access", "synthetic-s3-access"),
        s3_secret_key_file=_mounted("s3-secret", "synthetic-s3-secret"),
    )


def _transport(
    on_send: Callable[[httpx.Request], httpx.Response],
) -> httpx.MockTransport:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url == httpx.URL("https://api.samotpravil.ru/api/v2/mail/send")
        assert request.headers["Authorization"] == _API_KEY
        assert request.headers["Accept"] == "application/json"
        return on_send(request)

    return httpx.MockTransport(respond)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["verification", "password_reset"])
@pytest.mark.parametrize("locale", ["en", "ru"])
async def test_account_mail_is_localized_multipart_and_scoped(kind: str, locale: str) -> None:
    seen: list[dict[str, object]] = []

    def accepted(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "OK", "message_id": "provider-id"})

    service = MailganerEmailService(_production_settings(), transport=_transport(accepted))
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
    assert result == "provider-id"
    payload = seen[0]
    assert payload["email_from"] == "OMA VERSTAS <noreply@omaverstas.com>"
    assert payload["email_to"] == command.recipient
    assert payload["x_track_id"] == str(command.intent_id)
    assert payload["track_open"] is False
    assert payload["track_click"] is False
    assert payload["raw"] is True
    assert command.link in str(payload["message_text_plain"])
    assert command.link not in str(payload["message_text"])
    assert "&quot;" in str(payload["message_text"])
    assert "&lt;script&gt;" in str(payload["message_text"])
    assert set(payload) == {
        "email_from",
        "email_to",
        "subject",
        "message_text",
        "message_text_plain",
        "x_track_id",
        "track_open",
        "track_click",
        "raw",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind", ["item_comment_created", "comment_reply_created", "mention_created"]
)
@pytest.mark.parametrize("locale", ["en", "ru"])
async def test_notification_uses_only_current_minimal_escaped_context(
    kind: str, locale: str
) -> None:
    seen: list[dict[str, object]] = []

    def accepted(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "OK", "message_id": "notification-id"})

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
    service = MailganerEmailService(_production_settings(), transport=_transport(accepted))
    assert await service.send_notification_email(command) == "notification-id"
    payload = seen[0]
    assert command.link in str(payload["message_text_plain"])
    assert "<script>" not in str(payload["message_text"])
    assert "&lt;script&gt;" in str(payload["message_text"])
    assert "<img" not in str(payload["message_text"])
    assert "&lt;img" in str(payload["message_text"])


@pytest.mark.asyncio
async def test_readiness_is_local_and_never_calls_provider() -> None:
    def unexpected(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("readiness contacted provider")

    await MailganerEmailService(
        _production_settings(), transport=_transport(unexpected)
    ).check_readiness()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 403, 422])
async def test_http_permanent_rejection_does_not_retry(status: int) -> None:
    service = MailganerEmailService(
        _production_settings(), transport=_transport(lambda _r: httpx.Response(status))
    )
    with pytest.raises(PermanentEmailError):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 503])
async def test_http_transient_rejection_uses_existing_worker_retry(status: int) -> None:
    service = MailganerEmailService(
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
    ("body", "expected"),
    [
        ({"status": "error", "code": 501}, PermanentEmailError),
        ({"status": "throttling", "code": 450}, TransientEmailError),
        ({"status": "OK"}, AmbiguousEmailError),
    ],
)
async def test_provider_json_status_maps_to_queue_contract(
    body: dict[str, object], expected: type[Exception]
) -> None:
    service = MailganerEmailService(
        _production_settings(),
        transport=_transport(lambda _r: httpx.Response(200, json=body)),
    )
    with pytest.raises(expected):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (httpx.ConnectError("connection unavailable"), TransientEmailError),
        (httpx.ReadTimeout("outcome unknown"), AmbiguousEmailError),
    ],
)
async def test_network_failures_are_bounded(
    failure: httpx.TransportError, expected: type[Exception]
) -> None:
    def fails(_request: httpx.Request) -> httpx.Response:
        raise failure

    service = MailganerEmailService(_production_settings(), transport=_transport(fails))
    with pytest.raises(expected):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
async def test_error_does_not_reveal_key_or_provider_body(
    caplog: pytest.LogCaptureFixture,
) -> None:
    service = MailganerEmailService(
        _production_settings(),
        transport=_transport(
            lambda _r: httpx.Response(403, json={"message": "provider-private-diagnostic"})
        ),
    )
    with pytest.raises(PermanentEmailError) as captured:
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )
    visible = str(captured.value) + caplog.text
    assert _API_KEY not in visible
    assert "provider-private-diagnostic" not in visible


def test_build_email_service_selects_mailganer_without_generic_smtp() -> None:
    assert isinstance(build_email_service(_production_settings()), MailganerEmailService)
