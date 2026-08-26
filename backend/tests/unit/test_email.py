"""Provider-neutral local email adapter tests."""

import smtplib
from email.message import EmailMessage
from typing import Self
from uuid import uuid4

import pytest
from pydantic import SecretStr

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import EmailCommand, SMTPEmailService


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
    assert RecordingSMTP.messages[0]["To"] == "collector@example.test"
    assert (
        verification.link
        in RecordingSMTP.messages[0].get_body(preferencelist=("html",)).get_content()
    )
    assert reset.link in RecordingSMTP.messages[1].get_body(preferencelist=("plain",)).get_content()


def test_non_local_configuration_rejects_local_smtp() -> None:
    with pytest.raises(ValueError, match="local email adapters"):
        Settings(
            environment=RuntimeEnvironment.STAGING,
            database_url=SecretStr("postgresql+psycopg://app:secure@db/app"),
            public_app_url="https://example.com",  # type: ignore[arg-type]
            public_app_locale_path_en="/en",
            public_app_locale_path_ru="/ru",
            session_cookie_name="__Host-smc-session",
            csrf_signing_secret=SecretStr("non-placeholder-csrf-secret"),
            email_payload_key=SecretStr("eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg="),
            email_provider="smtp",
            email_smtp_host="mailpit",
            email_sender_address="no-reply@example.test",
        )
