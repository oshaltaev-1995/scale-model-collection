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
from typing import Protocol, cast
from uuid import UUID

import boto3  # type: ignore[import-untyped]
import httpx
from botocore.config import Config as BotoConfig  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    BotoCoreError,
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    NoCredentialsError,
    ParamValidationError,
    PartialCredentialsError,
    ReadTimeoutError,
)

from scale_model_collection.config import RuntimeEnvironment, Settings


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


class PostboxClient(Protocol):
    def send_email(self, **kwargs: object) -> dict[str, object]: ...


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    text: str
    html: str


def render_account_email(kind: str, command: EmailCommand) -> RenderedEmail:
    """Keep account copy identical across local SMTP and production API delivery."""

    copy = {
        ("verification", "en"): (
            "Verify your OMA VERSTAS email",
            "Verify your email address",
        ),
        ("verification", "ru"): (
            "Подтвердите адрес электронной почты в OMA VERSTAS",
            "Подтвердить адрес электронной почты",
        ),
        ("password_reset", "en"): (
            "Reset your OMA VERSTAS password",
            "Reset your password",
        ),
        ("password_reset", "ru"): (
            "Сбросьте пароль OMA VERSTAS",
            "Сбросить пароль",
        ),
    }
    try:
        subject, action = copy[(kind, command.locale)]
    except KeyError as exc:
        raise PermanentEmailError("unsupported account email type or locale") from exc
    return RenderedEmail(
        subject=subject,
        text=f"{action}:\n\n{command.link}\n",
        html=(
            f'<p><a href="{html.escape(command.link, quote=True)}">{html.escape(action)}</a></p>'
        ),
    )


def render_notification_email(command: NotificationEmailCommand) -> RenderedEmail:
    """Render only current, public notification context; never a discussion body."""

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
    return RenderedEmail(
        subject=subject,
        text=f"{body}\n\n{action}:\n{command.link}\n",
        html=(
            f"<p>{html.escape(body)}</p>"
            f'<p><a href="{html.escape(command.link, quote=True)}">'
            f"{html.escape(action)}</a></p>"
        ),
    )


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
        rendered = render_account_email(kind, command)
        message = EmailMessage()
        message["Subject"] = rendered.subject
        message["From"] = self.sender
        message["To"] = command.recipient
        message["Message-ID"] = f"<{command.intent_id}@local.scale-model-collection.invalid>"
        message.set_content(rendered.text)
        message.add_alternative(rendered.html, subtype="html")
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
        rendered = render_notification_email(command)
        message = EmailMessage()
        message["Subject"] = rendered.subject
        message["From"] = self.sender
        message["To"] = command.recipient
        message["Message-ID"] = f"<{command.intent_id}@local.scale-model-collection.invalid>"
        message.set_content(rendered.text)
        message.add_alternative(rendered.html, subtype="html")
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

    _endpoint = "https://api.brevo.com/v3"

    def __init__(
        self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

    @staticmethod
    def _raise_for_provider_response(response: httpx.Response) -> None:
        if response.status_code == 429 or response.status_code >= 500:
            retry_after = response.headers.get("Retry-After", "")
            retry_after_seconds = int(retry_after) if retry_after.isdecimal() else None
            raise TransientEmailError(
                f"provider temporarily unavailable ({response.status_code})",
                retry_after_seconds=retry_after_seconds,
            )
        if response.status_code >= 300:
            # A retry of a possibly accepted send can return Brevo's duplicate_parameter.
            # That is not proof of delivery or application-level completion.
            try:
                code = response.json().get("code")
            except ValueError, AttributeError:
                code = None
            if code == "duplicate_parameter":
                raise AmbiguousEmailError("provider outcome is unknown")
            raise PermanentEmailError(f"provider rejected message ({response.status_code})")

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        *,
        payload: dict[str, object] | None = None,
    ) -> httpx.Response:
        if self.settings.email_api_key is None:
            raise PermanentEmailError("email provider credential is not configured")
        try:
            response = await client.request(
                method,
                f"{self._endpoint}{path}",
                headers={
                    "api-key": self.settings.email_api_key.get_secret_value(),
                    "accept": "application/json",
                },
                json=payload,
            )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise TransientEmailError("provider connection failed") from exc
        except httpx.TransportError as exc:
            if method == "POST":
                raise AmbiguousEmailError("provider outcome is unknown") from exc
            raise TransientEmailError("provider verification unavailable") from exc
        self._raise_for_provider_response(response)
        return response

    async def _assert_sender_verified(self, client: httpx.AsyncClient) -> None:
        if self.settings.environment not in {
            RuntimeEnvironment.STAGING,
            RuntimeEnvironment.PRODUCTION,
        }:
            return
        domain = self.settings.email_sending_domain
        if domain is None:
            raise PermanentEmailError("sender domain is not configured")
        response = await self._request(client, "GET", f"/senders/domains/{domain}")
        self._require_verified_sender(response)

    @staticmethod
    def _require_verified_sender(response: httpx.Response) -> None:
        try:
            state = response.json()
        except ValueError as exc:
            raise TransientEmailError("provider verification response invalid") from exc
        if not isinstance(state, dict) or not (
            state.get("verified") is True and state.get("authenticated") is True
        ):
            raise PermanentEmailError("sender domain is not verified and authenticated")

    async def check_readiness(self) -> None:
        """Read provider sender state without sending a message."""

        domain = self.settings.email_sending_domain
        if domain is None:
            raise PermanentEmailError("sender domain is not configured")
        async with httpx.AsyncClient(
            timeout=5, transport=self.transport, follow_redirects=False
        ) as client:
            response = await self._request(client, "GET", f"/senders/domains/{domain}")
            self._require_verified_sender(response)

    async def _send(
        self, rendered: RenderedEmail, command: EmailCommand | NotificationEmailCommand
    ) -> str:
        if self.settings.email_api_key is None or self.settings.email_sender_address is None:
            raise PermanentEmailError("email provider credentials are not configured")
        payload: dict[str, object] = {
            "sender": {
                "email": self.settings.email_sender_address,
                "name": self.settings.email_sender_name,
            },
            "to": [{"email": command.recipient}],
            "subject": rendered.subject,
            "textContent": rendered.text,
            "htmlContent": rendered.html,
            "headers": {"idempotencyKey": str(command.intent_id)},
        }
        async with httpx.AsyncClient(
            timeout=15, transport=self.transport, follow_redirects=False
        ) as client:
            await self._assert_sender_verified(client)
            response = await self._request(client, "POST", "/smtp/email", payload=payload)
        try:
            message_id = response.json().get("messageId")
        except (ValueError, AttributeError) as exc:
            raise AmbiguousEmailError("provider acceptance response invalid") from exc
        if not isinstance(message_id, str) or not message_id:
            raise AmbiguousEmailError("provider acceptance response missing message ID")
        return message_id

    async def send_verification_email(self, command: EmailCommand) -> str:
        return await self._send(render_account_email("verification", command), command)

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self._send(render_account_email("password_reset", command), command)

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        return await self._send(render_notification_email(command), command)


class YandexPostboxEmailService:
    """Production Postbox adapter using the SES-compatible signed HTTPS API."""

    _transient_codes = {
        "LimitExceededException",
        "SendingPausedException",
        "TooManyRequestsException",
    }

    def __init__(self, settings: Settings, *, client: PostboxClient | None = None) -> None:
        self.settings = settings
        if client is not None:
            self.client = client
            return
        if (
            settings.email_postbox_access_key_id is None
            or settings.email_postbox_secret_access_key is None
        ):
            raise ValueError("Yandex Cloud Postbox static credentials are required")
        self.client = cast(
            PostboxClient,
            boto3.client(
                "sesv2",
                region_name=settings.email_postbox_region,
                endpoint_url=str(settings.email_postbox_endpoint_url).rstrip("/"),
                aws_access_key_id=settings.email_postbox_access_key_id.get_secret_value(),
                aws_secret_access_key=settings.email_postbox_secret_access_key.get_secret_value(),
                config=BotoConfig(
                    connect_timeout=5,
                    read_timeout=15,
                    retries={"max_attempts": 0},
                    user_agent_extra="oma-verstas-transactional-email/1",
                ),
            ),
        )

    @staticmethod
    def _client_error_metadata(error: ClientError) -> tuple[str, int]:
        response = error.response
        error_data = response.get("Error", {})
        response_metadata = response.get("ResponseMetadata", {})
        code = error_data.get("Code", "") if isinstance(error_data, dict) else ""
        status = (
            response_metadata.get("HTTPStatusCode", 0) if isinstance(response_metadata, dict) else 0
        )
        return str(code), int(status) if isinstance(status, int) else 0

    @classmethod
    def _raise_client_error(cls, error: ClientError) -> None:
        code, status = cls._client_error_metadata(error)
        if code in cls._transient_codes or status == 429 or status >= 500:
            raise TransientEmailError("provider temporarily unavailable") from error
        raise PermanentEmailError("provider rejected the email operation") from error

    async def check_readiness(self) -> None:
        """Validate the sender-only runtime contract without broadening its IAM role.

        The production service account intentionally has only ``postbox.sender``. Identity
        inspection belongs to the one-time provisioning command, whose temporary editor role is
        removed before activation. The authoritative runtime provider check is therefore the
        controlled live send, not an unavailable read API hidden behind a misleading health probe.
        """

        if self.settings.email_sending_domain != "omaverstas.com":
            raise PermanentEmailError("sender domain is not configured")

    async def _send(
        self, rendered: RenderedEmail, command: EmailCommand | NotificationEmailCommand
    ) -> str:
        sender = self.settings.email_sender_address
        if sender is None:
            raise PermanentEmailError("email provider sender is not configured")
        try:
            response = await asyncio.to_thread(
                self.client.send_email,
                FromEmailAddress=formataddr((self.settings.email_sender_name, sender)),
                Destination={"ToAddresses": [command.recipient]},
                Content={
                    "Simple": {
                        "Subject": {"Data": rendered.subject, "Charset": "UTF-8"},
                        "Body": {
                            "Text": {"Data": rendered.text, "Charset": "UTF-8"},
                            "Html": {"Data": rendered.html, "Charset": "UTF-8"},
                        },
                        "Headers": [
                            {
                                "Name": "X-OMA-VERSTAS-Intent-ID",
                                "Value": str(command.intent_id),
                            }
                        ],
                    }
                },
            )
        except ClientError as exc:
            self._raise_client_error(exc)
            raise AssertionError("unreachable") from exc
        except (NoCredentialsError, PartialCredentialsError, ParamValidationError) as exc:
            raise PermanentEmailError("email provider request is invalid") from exc
        except (EndpointConnectionError, ConnectTimeoutError) as exc:
            raise TransientEmailError("provider connection failed") from exc
        except ReadTimeoutError as exc:
            raise AmbiguousEmailError("provider outcome is unknown") from exc
        except BotoCoreError as exc:
            raise AmbiguousEmailError("provider outcome is unknown") from exc
        message_id = response.get("MessageId")
        if not isinstance(message_id, str) or not message_id:
            raise AmbiguousEmailError("provider acceptance response missing message ID")
        return message_id

    async def send_verification_email(self, command: EmailCommand) -> str:
        return await self._send(render_account_email("verification", command), command)

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return await self._send(render_account_email("password_reset", command), command)

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        return await self._send(render_notification_email(command), command)


def build_email_service(settings: Settings) -> EmailService:
    if settings.email_provider == "file":
        return FileEmailService(settings.email_file_directory)
    if settings.email_provider == "smtp":
        return SMTPEmailService(settings)
    if settings.email_provider == "brevo":
        return BrevoEmailService(settings)
    if settings.email_provider == "yandex_postbox":
        return YandexPostboxEmailService(settings)
    raise ValueError("unsupported email provider")
