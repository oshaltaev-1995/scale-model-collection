"""Offline contract tests for the Yandex Cloud Postbox production adapter."""

import base64
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import (
    AmbiguousEmailError,
    EmailCommand,
    NotificationEmailCommand,
    PermanentEmailError,
    TransientEmailError,
    YandexPostboxEmailService,
    build_email_service,
)

_SECRET_TREE = TemporaryDirectory(prefix="smc-postbox-secrets-")
_ACCESS_KEY_ID = "YC" + "A" * 23
_SECRET_ACCESS_KEY = "YC" + "S" * 38


def _mounted(name: str, value: str) -> str:
    path = Path(_SECRET_TREE.name) / name
    path.write_text(value, encoding="utf-8")
    path.chmod(0o600)
    return str(path)


def _production_settings() -> Settings:
    return Settings(
        _env_file=None,
        _env_prefix="SMC_POSTBOX_TEST_",
        environment=RuntimeEnvironment.PRODUCTION,
        process_role="worker",
        database_url=None,  # type: ignore[arg-type] - file-derived before model validation
        s3_access_key=None,
        s3_secret_key=None,
        db_host="db.example.invalid",
        postgres_db="collector",
        db_runtime_password_file=_mounted("runtime-password", "synthetic-secure-password-long"),
        public_app_url="https://omaverstas.com",  # type: ignore[arg-type]
        public_app_locale_path_en="/en",
        public_app_locale_path_ru="/ru",
        session_cookie_name="__Host-smc-session",
        email_provider="yandex_postbox",
        email_postbox_access_key_id_file=_mounted("postbox-id", _ACCESS_KEY_ID),
        email_postbox_secret_access_key_file=_mounted("postbox-secret", _SECRET_ACCESS_KEY),
        email_sender_address="noreply@omaverstas.com",
        email_sending_domain="omaverstas.com",
        email_payload_key_file=_mounted(
            "payload-key", base64.urlsafe_b64encode(b"x" * 32).decode()
        ),
        s3_endpoint_url="https://s3.example.invalid",  # type: ignore[arg-type]
        s3_public_endpoint_url="https://s3-public.example.invalid",  # type: ignore[arg-type]
        s3_region="ru-central1",
        s3_bucket="omaverstas-production-media-synthetic",
        s3_access_key_file=_mounted("s3-access", "synthetic-s3-access"),
        s3_secret_key_file=_mounted("s3-secret", "synthetic-s3-secret"),
    )


class RecordingPostbox:
    def __init__(
        self,
        *,
        identity: dict[str, object] | None = None,
        on_send: Callable[[dict[str, object]], dict[str, object]] | None = None,
    ) -> None:
        self.identity = identity or {
            "VerifiedForSendingStatus": True,
            "DkimAttributes": {"SigningEnabled": True, "Status": "SUCCESS"},
        }
        self.on_send = on_send or (lambda _payload: {"MessageId": "postbox-message-id"})
        self.send_requests: list[dict[str, object]] = []

    def send_email(self, **kwargs: object) -> dict[str, object]:
        self.send_requests.append(kwargs)
        return self.on_send(kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["verification", "password_reset"])
@pytest.mark.parametrize("locale", ["en", "ru"])
async def test_postbox_account_mail_is_localized_multipart_and_scoped(
    kind: str, locale: str
) -> None:
    client = RecordingPostbox()
    service = YandexPostboxEmailService(_production_settings(), client=client)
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

    assert result == "postbox-message-id"
    assert len(client.send_requests) == 1
    payload = client.send_requests[0]
    assert payload["FromEmailAddress"] == "OMA VERSTAS <noreply@omaverstas.com>"
    assert payload["Destination"] == {"ToAddresses": ["collector@example.invalid"]}
    content = payload["Content"]
    assert isinstance(content, dict)
    simple = content["Simple"]
    assert isinstance(simple, dict)
    assert simple["Headers"] == [
        {"Name": "X-OMA-VERSTAS-Intent-ID", "Value": str(command.intent_id)}
    ]
    body = simple["Body"]
    assert isinstance(body, dict)
    assert command.link in str(body["Text"])
    assert command.link not in str(body["Html"])
    assert "&quot;" in str(body["Html"])
    assert "&lt;script&gt;" in str(body["Html"])


@pytest.mark.asyncio
async def test_postbox_notification_contains_only_current_safe_context() -> None:
    client = RecordingPostbox()
    command = NotificationEmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.invalid",
        locale="ru",
        notification_type="mention_created",
        actor_display_name='<script>alert("actor")</script>',
        actor_handle="safe-handle",
        item_name="Model <img onerror=alert(1)>",
        link="https://omaverstas.com/ru/u/owner/items/00000000-0000-0000-0000-000000000001",
    )

    result = await YandexPostboxEmailService(
        _production_settings(), client=client
    ).send_notification_email(command)

    assert result == "postbox-message-id"
    payload = client.send_requests[0]
    assert not any(
        field in payload for field in ("commentBody", "privateMedia", "reportEvidence", "price")
    )
    content = payload["Content"]
    assert isinstance(content, dict)
    simple = content["Simple"]
    assert isinstance(simple, dict)
    body = simple["Body"]
    assert isinstance(body, dict)
    html = str(body["Html"])
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<img" not in html and "&lt;img" in html


@pytest.mark.asyncio
async def test_postbox_runtime_readiness_is_local_for_sender_only_iam() -> None:
    client = RecordingPostbox()
    await YandexPostboxEmailService(_production_settings(), client=client).check_readiness()
    assert client.send_requests == []


def _client_error(code: str, status: int) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": "provider-private"},
            "ResponseMetadata": {"HTTPStatusCode": status},
        },
        "SendEmail",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (_client_error("TooManyRequestsException", 429), TransientEmailError),
        (_client_error("InternalFailure", 503), TransientEmailError),
        (_client_error("MessageRejected", 400), PermanentEmailError),
        (_client_error("MailFromDomainNotVerifiedException", 400), PermanentEmailError),
    ],
)
async def test_postbox_provider_errors_map_to_worker_retry_contract(
    error: ClientError, expected: type[Exception]
) -> None:
    def fails(_payload: dict[str, object]) -> dict[str, object]:
        raise error

    service = YandexPostboxEmailService(
        _production_settings(), client=RecordingPostbox(on_send=fails)
    )
    with pytest.raises(expected) as captured:
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )
    assert "provider-private" not in str(captured.value)


@pytest.mark.asyncio
async def test_postbox_read_timeout_is_ambiguous_not_success() -> None:
    def times_out(_payload: dict[str, object]) -> dict[str, object]:
        raise ReadTimeoutError(endpoint_url="https://postbox.cloud.yandex.net")

    service = YandexPostboxEmailService(
        _production_settings(), client=RecordingPostbox(on_send=times_out)
    )
    with pytest.raises(AmbiguousEmailError, match="unknown"):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


@pytest.mark.asyncio
async def test_postbox_missing_message_id_is_ambiguous() -> None:
    service = YandexPostboxEmailService(
        _production_settings(), client=RecordingPostbox(on_send=lambda _payload: {})
    )
    with pytest.raises(AmbiguousEmailError, match="message ID"):
        await service.send_verification_email(
            EmailCommand(uuid4(), "collector@example.invalid", "en", "https://omaverstas.com/en")
        )


def test_build_email_service_selects_postbox_without_generic_smtp() -> None:
    assert isinstance(build_email_service(_production_settings()), YandexPostboxEmailService)


def test_postbox_sdk_client_uses_fixed_sesv2_endpoint_and_static_pair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    fake = RecordingPostbox()

    def client(service: str, **kwargs: object) -> RecordingPostbox:
        captured["service"] = service
        captured.update(kwargs)
        return fake

    monkeypatch.setattr("scale_model_collection.email.boto3.client", client)
    YandexPostboxEmailService(_production_settings())

    assert captured["service"] == "sesv2"
    assert captured["endpoint_url"] == "https://postbox.cloud.yandex.net"
    assert captured["region_name"] == "ru-central1"
    assert captured["aws_access_key_id"] == _ACCESS_KEY_ID
    assert captured["aws_secret_access_key"] == _SECRET_ACCESS_KEY
