"""Provider-neutral transactional email boundary and Phase 1 adapters."""

import asyncio
import html
import json
import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Protocol
from uuid import UUID

import httpx

from scale_model_collection.config import Settings


class TransientEmailError(RuntimeError):
    def __init__(self, message: str, *, retry_after_seconds: int | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class PermanentEmailError(RuntimeError):
    pass


class AmbiguousEmailError(RuntimeError):
    pass


@dataclass(frozen=True)
class EmailCommand:
    intent_id: UUID
    recipient: str
    locale: str
    link: str


@dataclass(frozen=True)
class NotificationEmailCommand:
    intent_id: UUID
    recipient: str
    locale: str
    notification_type: str
    actor_display_name: str
    actor_handle: str
    item_name: str
    link: str


class EmailService(Protocol):
    async def send_verification_email(self, command: EmailCommand) -> str: ...

    async def send_password_reset_email(self, command: EmailCommand) -> str: ...

    async def send_notification_email(self, command: NotificationEmailCommand) -> str: ...


class FileEmailService:
    """Local-only fake that writes private preview files without logging raw links."""

    def __init__(self, directory: str) -> None:
        self.directory = Path(directory)

    async def _write(self, kind: str, command: EmailCommand) -> str:
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        target = self.directory / f"{command.intent_id}.json"
        if not target.exists():
            target.write_text(
                json.dumps(
                    {
                        "kind": kind,
                        "recipient": command.recipient,
                        "locale": command.locale,
                        "link": command.link,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            os.chmod(target, 0o600)
        return f"file:{command.intent_id}"

    async def send_verification_email(self, command: EmailCommand) -> str:
        return await self._write("verification", command)

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self._write("password_reset", command)

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        target = self.directory / f"{command.intent_id}.json"
        if not target.exists():
            target.write_text(
                json.dumps(
                    {
                        "kind": "notification",
                        "recipient": command.recipient,
                        "locale": command.locale,
                        "notification_type": command.notification_type,
                        "actor_display_name": command.actor_display_name,
                        "actor_handle": command.actor_handle,
                        "item_name": command.item_name,
                        "link": command.link,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            os.chmod(target, 0o600)
        return f"file:{command.intent_id}"


class SMTPEmailService:
    """Local/test SMTP adapter for a development mail catcher such as Mailpit."""

    def __init__(self, settings: Settings) -> None:
        if settings.email_smtp_host is None or settings.email_sender_address is None:
            raise ValueError("local SMTP requires a host and sender address")
        self.host = settings.email_smtp_host
        self.port = settings.email_smtp_port
        self.timeout = settings.email_smtp_timeout_seconds
        self.sender = formataddr((settings.email_sender_name, settings.email_sender_address))

    def _message(self, kind: str, command: EmailCommand) -> EmailMessage:
        copy = {
            ("verification", "en"): (
                "Verify your Scale Model Collection email",
                "Verify your email address",
            ),
            ("verification", "ru"): (
                "Подтвердите адрес электронной почты",
                "Подтвердить адрес электронной почты",
            ),
            ("password_reset", "en"): (
                "Reset your Scale Model Collection password",
                "Reset your password",
            ),
            ("password_reset", "ru"): (
                "Сбросьте пароль Scale Model Collection",
                "Сбросить пароль",
            ),
        }
        subject, action = copy[(kind, command.locale)]
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.sender
        message["To"] = command.recipient
        message["Message-ID"] = f"<{command.intent_id}@local.scale-model-collection.invalid>"
        message.set_content(f"{action}:\n\n{command.link}\n")
        safe_link = html.escape(command.link, quote=True)
        message.add_alternative(
            f'<p><a href="{safe_link}">{html.escape(action)}</a></p>', subtype="html"
        )
        return message

    def _send_sync(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as client:
            client.send_message(message)

    async def _send(self, kind: str, command: EmailCommand) -> str:
        try:
            await asyncio.to_thread(self._send_sync, self._message(kind, command))
        except smtplib.SMTPResponseException as exc:
            if 400 <= exc.smtp_code < 500:
                raise TransientEmailError("local SMTP temporarily rejected the message") from exc
            raise PermanentEmailError("local SMTP rejected the message") from exc
        except (smtplib.SMTPException, OSError) as exc:
            raise TransientEmailError("local SMTP delivery failed") from exc
        return f"smtp:{command.intent_id}"

    async def send_verification_email(self, command: EmailCommand) -> str:
        return await self._send("verification", command)

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self._send("password_reset", command)

    def _notification_message(self, command: NotificationEmailCommand) -> EmailMessage:
        copy = {
            ("item_comment_created", "en"): (
                "New comment on your model",
                "{actor} (@{handle}) left a new comment on {item}.",
                "Open the public model",
            ),
            ("comment_reply_created", "en"): (
                "New reply to your comment",
                "{actor} (@{handle}) replied in the discussion on {item}.",
                "Open the public model",
            ),
            ("mention_created", "en"): (
                "New mention in a discussion",
                "{actor} (@{handle}) mentioned you in the discussion on {item}.",
                "Open the public model",
            ),
            ("item_comment_created", "ru"): (
                "Новый комментарий к вашей модели",
                "Новый комментарий к модели «{item}» от {actor} (@{handle}).",
                "Открыть публичную модель",
            ),
            ("comment_reply_created", "ru"): (
                "Новый ответ на ваш комментарий",
                "Новый ответ в обсуждении модели «{item}» от {actor} (@{handle}).",
                "Открыть публичную модель",
            ),
            ("mention_created", "ru"): (
                "Новое упоминание в обсуждении",
                "Новое упоминание в обсуждении модели «{item}» от {actor} (@{handle}).",
                "Открыть публичную модель",
            ),
        }
        try:
            subject, body_template, action = copy[(command.notification_type, command.locale)]
        except KeyError as exc:
            raise PermanentEmailError("unsupported notification email type or locale") from exc
        body = body_template.format(
            actor=command.actor_display_name,
            handle=command.actor_handle,
            item=command.item_name,
        )
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.sender
        message["To"] = command.recipient
        message["Message-ID"] = f"<{command.intent_id}@local.scale-model-collection.invalid>"
        message.set_content(f"{body}\n\n{action}:\n{command.link}\n")
        message.add_alternative(
            f"<p>{html.escape(body)}</p>"
            f'<p><a href="{html.escape(command.link, quote=True)}">'
            f"{html.escape(action)}</a></p>",
            subtype="html",
        )
        return message

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        try:
            await asyncio.to_thread(self._send_sync, self._notification_message(command))
        except smtplib.SMTPResponseException as exc:
            if 400 <= exc.smtp_code < 500:
                raise TransientEmailError("local SMTP temporarily rejected the message") from exc
            raise PermanentEmailError("local SMTP rejected the message") from exc
        except (smtplib.SMTPException, OSError) as exc:
            raise TransientEmailError("local SMTP delivery failed") from exc
        return f"smtp:{command.intent_id}"


class BrevoEmailService:
    """Brevo transport adapter; domain code never sees provider response types."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _template_id(self, kind: str, locale: str) -> int:
        value = getattr(self.settings, f"email_{kind}_template_{locale}", None)
        if value is None:
            raise PermanentEmailError("email template is not configured")
        return int(value)

    async def _send(self, kind: str, command: EmailCommand) -> str:
        if self.settings.email_api_key is None or self.settings.email_sender_address is None:
            raise PermanentEmailError("email provider credentials are not configured")
        payload = {
            "sender": {
                "email": self.settings.email_sender_address,
                "name": self.settings.email_sender_name,
            },
            "to": [{"email": command.recipient}],
            "templateId": self._template_id(kind, command.locale),
            "params": {"action_url": command.link},
            "headers": {"idempotencyKey": str(command.intent_id)},
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.post(
                    "https://api.brevo.com/v3/smtp/email",
                    headers={
                        "api-key": self.settings.email_api_key.get_secret_value(),
                        "accept": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise AmbiguousEmailError("provider outcome is unknown") from exc
        except httpx.NetworkError as exc:
            raise TransientEmailError("provider network failure") from exc
        if response.status_code == 429 or response.status_code >= 500:
            retry_after = response.headers.get("Retry-After", "")
            retry_after_seconds = int(retry_after) if retry_after.isdecimal() else None
            raise TransientEmailError(
                f"provider temporarily unavailable ({response.status_code})",
                retry_after_seconds=retry_after_seconds,
            )
        if response.status_code >= 400:
            raise PermanentEmailError(f"provider rejected message ({response.status_code})")
        message_id = response.json().get("messageId")
        return str(message_id or command.intent_id)

    async def send_verification_email(self, command: EmailCommand) -> str:
        return await self._send("verification", command)

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self._send("reset", command)

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        raise PermanentEmailError("production notification email delivery is not configured")


def build_email_service(settings: Settings) -> EmailService:
    if settings.email_provider == "file":
        return FileEmailService(settings.email_file_directory)
    if settings.email_provider == "smtp":
        return SMTPEmailService(settings)
    if settings.email_provider == "brevo":
        return BrevoEmailService(settings)
    raise ValueError("unsupported email provider")
