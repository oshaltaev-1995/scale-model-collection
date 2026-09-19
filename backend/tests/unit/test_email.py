"""Provider-neutral local email adapter tests."""

import smtplib
from email.message import EmailMessage
from typing import Self
from uuid import uuid4

import pytest
from pydantic import SecretStr

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import EmailCommand, NotificationEmailCommand, SMTPEmailService


class RecordingSMTP:
    messages: list[EmailMessage] = []

    def __init__(self, host: str, port: int, *, timeout: float) -> None:
        assert (host, port, timeout) == ("mailpit", 1025, 15)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def send_message(self, message: EmailMessage) -> None:
        self.messages.append(message)


@pytest.mark.asyncio
async def test_local_smtp_builds_clickable_verification_and_reset_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingSMTP.messages.clear()
    monkeypatch.setattr(smtplib, "SMTP", RecordingSMTP)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://smc_test:test@postgres/smc_test"),
        email_provider="smtp",
        email_smtp_host="mailpit",
        email_sender_address="no-reply@smc.test",
    )
    service = SMTPEmailService(settings)
    verification = EmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.test",
        locale="en",
        link="http://127.0.0.1:14300/en/verify-email?token=secret",
    )
    reset = EmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.test",
        locale="ru",
        link="http://127.0.0.1:14300/ru/reset-password?token=secret",
    )

    assert await service.send_verification_email(verification) == f"smtp:{verification.intent_id}"
    assert await service.send_password_reset_email(reset) == f"smtp:{reset.intent_id}"
    assert len(RecordingSMTP.messages) == 2
    assert RecordingSMTP.messages[0]["From"] == "OMA VERSTAS <no-reply@smc.test>"
    assert RecordingSMTP.messages[0]["Subject"] == "Verify your OMA VERSTAS email"
    assert RecordingSMTP.messages[1]["Subject"] == "Сбросьте пароль OMA VERSTAS"
    assert RecordingSMTP.messages[0]["To"] == "collector@example.test"
    assert (
        verification.link
        in RecordingSMTP.messages[0].get_body(preferencelist=("html",)).get_content()
    )
    assert reset.link in RecordingSMTP.messages[1].get_body(preferencelist=("plain",)).get_content()


@pytest.mark.asyncio
async def test_local_smtp_notification_email_is_localized_minimal_and_html_escaped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingSMTP.messages.clear()
    monkeypatch.setattr(smtplib, "SMTP", RecordingSMTP)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://smc_test:test@postgres/smc_test"),
        email_provider="smtp",
        email_smtp_host="mailpit",
        email_sender_address="no-reply@smc.test",
    )
    service = SMTPEmailService(settings)
    command = NotificationEmailCommand(
        intent_id=uuid4(),
        recipient="collector@example.test",
        locale="ru",
        notification_type="mention_created",
        actor_display_name='<script>alert("actor")</script>',
        actor_handle="safe-handle",
        item_name="Model <img onerror=alert(1)>",
        link="http://127.0.0.1:14300/ru/u/owner/items/00000000-0000-0000-0000-000000000001",
    )

    assert await service.send_notification_email(command) == f"smtp:{command.intent_id}"
    message = RecordingSMTP.messages[0]
    assert message["Subject"] == "Новое упоминание в обсуждении"
    plain = message.get_body(preferencelist=("plain",)).get_content()
    html_body = message.get_body(preferencelist=("html",)).get_content()
    assert command.link in plain
    assert '<script>alert("actor")</script>' in plain
    assert "<script>" not in html_body
    assert "&lt;script&gt;" in html_body
    assert "<img" not in html_body
    assert "&lt;img onerror=" in html_body


def test_non_local_configuration_rejects_local_smtp() -> None:
    with pytest.raises(ValueError, match="local email adapters"):
        Settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr("postgresql+psycopg://app:secure@db/collector_staging"),
            public_app_url="https://example.com",  # type: ignore[arg-type]
            public_app_locale_path_en="/en",
            public_app_locale_path_ru="/ru",
            session_cookie_name="__Host-smc-session",
            csrf_signing_secret=SecretStr("non-placeholder-csrf-secret-material"),
            email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
            email_provider="smtp",
            email_smtp_host="mailpit",
            email_sender_address="no-reply@example.test",
        )
