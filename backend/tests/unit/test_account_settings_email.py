"""Both account-management messages use the established local SMTP rendering boundary."""

import smtplib
from uuid import uuid4

import pytest
from pydantic import SecretStr
from tests.unit.test_email import RecordingSMTP

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import EmailCommand, SMTPEmailService


@pytest.mark.parametrize("locale", ["en", "ru"])
@pytest.mark.parametrize("kind", ["email_change", "account_deletion"])
async def test_account_action_email_is_localized_and_clickable(monkeypatch, locale, kind):
    RecordingSMTP.messages.clear()
    monkeypatch.setattr(smtplib, "SMTP", RecordingSMTP)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/test"),
        email_provider="smtp",
        email_smtp_host="mailpit",
        email_sender_address="no-reply@smc.test",
    )
    command = EmailCommand(
        intent_id=uuid4(),
        recipient="synthetic@example.test",
        locale=locale,
        link=f"http://127.0.0.1:14300/{locale}/account/recover?token=synthetic-token&safe=1",
    )
    await SMTPEmailService(settings).send_account_email(kind, command)
    message = RecordingSMTP.messages[0]
    assert message["To"] == command.recipient
    assert command.link in message.get_body(preferencelist=("plain",)).get_content()
    assert "&amp;safe=1" in message.get_body(preferencelist=("html",)).get_content()
    expected = {
        ("email_change", "en"): "Confirm your new email address",
        ("email_change", "ru"): "Подтвердить новый адрес электронной почты",
        ("account_deletion", "en"): "Cancel account deletion within 30 days",
        ("account_deletion", "ru"): "Отменить удаление аккаунта в течение 30 дней",
    }
    assert expected[(kind, locale)] in message.get_body(preferencelist=("plain",)).get_content()
