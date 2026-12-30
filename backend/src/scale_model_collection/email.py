"""Provider-neutral transactional email boundary and Phase 1 adapters."""

import asyncio
import html
import json
import os
import smtplib
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr
from enum import StrEnum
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

    async def send_account_email(self, kind: str, command: EmailCommand) -> str: ...


@dataclass(frozen=True)
class RenderedEmail:
    subject: str
    text: str
    html: str


class ModerationNotice(StrEnum):
    DISABLED = "account_disabled"
    RESTORED = "account_restored"
    RESTRICTED = "posting_restricted"
    REVOKED = "posting_restored"
    REMOVED = "moderation_warning"
    REMOVED_ON_REVIEW = "moderation_warning_on_review"
    UPHELD = "review_upheld"
    OVERTURNED = "review_overturned"
    LIFTED = "review_lifted"
    INSUFFICIENT = "review_insufficient_evidence"


@dataclass(frozen=True)
class ModerationEmailCommand(EmailCommand):
    expires_at: datetime | None = None
    use_support: bool = False


def render_moderation_email(kind: str, command: ModerationEmailCommand) -> RenderedEmail:
    """Only application-owned copy, a verified expiry and a canonical link may appear."""
    try:
        notice = ModerationNotice(kind)
    except ValueError as exc:
        raise PermanentEmailError("unsupported moderation notice") from exc
    if command.locale not in ("ru", "en"):
        raise PermanentEmailError("unsupported moderation locale")
    ru = command.locale == "ru"
    end = ""
    if notice == ModerationNotice.RESTRICTED:
        if command.expires_at is None or command.expires_at.tzinfo is None:
            raise PermanentEmailError("missing restriction expiry")
        end = command.expires_at.astimezone(UTC).strftime(
            "%d.%m.%Y %H:%M UTC" if ru else "%Y-%m-%d %H:%M UTC"
        )
    access = "Связаться с поддержкой" if ru else "Contact support"
    details = "Посмотреть решение" if ru else "View decision"
    copy = {
        ModerationNotice.DISABLED: (
            "Доступ к аккаунту приостановлен" if ru else "Account access suspended",
            "Вход в аккаунт закрыт. Чтобы уточнить причину или попросить пересмотр, напишите в поддержку."
            if ru
            else "You can no longer sign in. Contact support to ask why or request a review.",
            access,
        ),
        ModerationNotice.RESTORED: (
            "Доступ к аккаунту восстановлен" if ru else "Account access restored",
            "Вы снова можете войти в свой аккаунт."
            if ru
            else "You can sign in to your account again.",
            "Войти" if ru else "Sign in",
        ),
        ModerationNotice.RESTRICTED: (
            "Публикации временно ограничены" if ru else "Posting temporarily restricted",
            f"До {end} нельзя создавать и редактировать публикации и комментарии. Читать и вести коллекцию можно. В разделе «Ограничения» можно попросить пересмотр."
            if ru
            else f"You cannot create or edit posts or comments until {end}. You can still read and manage your collection. To request a review, open Restrictions.",
            "Открыть ограничения" if ru else "Open restrictions",
        ),
        ModerationNotice.REVOKED: (
            "Ограничение снято" if ru else "Posting restriction lifted",
            "Модератор снял временное ограничение на публикации и комментарии."
            if ru
            else "A moderator lifted the temporary restriction on posts and comments.",
            "Открыть ограничения" if ru else "Open restrictions",
        ),
        ModerationNotice.REMOVED: (
            "Предупреждение модератора" if ru else "Moderation warning",
            "Модератор убрал ваш материал. Пожалуйста, соблюдайте правила сообщества. В разделе «Мои обращения и решения» можно запросить пересмотр."
            if ru
            else "A moderator removed your content. Please follow the community rules. You can request a review under My moderation decisions.",
            details,
        ),
        ModerationNotice.REMOVED_ON_REVIEW: (
            "Предупреждение модератора" if ru else "Moderation warning",
            "После пересмотра модератор убрал ваш материал. Пожалуйста, соблюдайте правила сообщества. Если вы не согласны, напишите в поддержку."
            if ru
            else "A moderator removed your content after review. Please follow the community rules. Contact support if you disagree.",
            access,
        ),
        ModerationNotice.UPHELD: (
            "Решение оставлено в силе" if ru else "Decision upheld",
            "Мы рассмотрели ваше обращение. Первоначальное решение осталось в силе."
            if ru
            else "We reviewed your appeal and upheld the original decision.",
            details,
        ),
        ModerationNotice.OVERTURNED: (
            "Решение пересмотрено" if ru else "Decision overturned",
            "Мы отменили первоначальное решение. Удалённые материалы автоматически не восстанавливаются."
            if ru
            else "We overturned the original decision. Removed content is not automatically restored.",
            details,
        ),
        ModerationNotice.LIFTED: (
            "Ограничение снято после пересмотра"
            if ru
            else "Posting restriction lifted after review",
            "Мы рассмотрели ваше обращение и сняли ограничение на публикации и комментарии."
            if ru
            else "We reviewed your appeal and lifted the restriction on posts and comments.",
            details,
        ),
        ModerationNotice.INSUFFICIENT: (
            "Пересмотр завершён" if ru else "Review complete",
            "Мы рассмотрели ваше обращение. Для изменения решения не хватило данных."
            if ru
            else "We reviewed your appeal. There was not enough evidence to change the decision.",
            details,
        ),
    }
    subject, body, action = copy[notice]
    if command.use_support:
        action = access
        if notice == ModerationNotice.REMOVED:
            body = (
                "Модератор убрал ваш материал. Если вы не согласны с решением, напишите в поддержку."
                if ru
                else "A moderator removed your content. If you disagree with the decision, contact support."
            )
        elif notice == ModerationNotice.RESTRICTED:
            body = (
                f"До {end} нельзя создавать и редактировать публикации и комментарии. Чтобы попросить пересмотр, напишите в поддержку."
                if ru
                else f"You cannot create or edit posts or comments until {end}. Contact support to request a review."
            )
    # Inline styles and system fallbacks keep the letter self-contained in mail clients.
    return RenderedEmail(
        subject=f"OMA VERSTAS · {subject}",
        text=f"{body}\n\n{action}\n{command.link}\n",
        html=(
            f'<div lang="{command.locale}" style="background:#f5efe8;color:#192431;'
            "font-family:'IBM Plex Sans',Arial,sans-serif;padding:24px 12px;line-height:1.55;\">"
            '<div style="max-width:560px;margin:0 auto;border-radius:16px;background:#fffefa;">'
            '<div style="background:#192431;color:#fffefa;font-weight:bold;font-size:18px;'
            "font-family:'Russo One',Arial,sans-serif;padding:16px 24px;"
            'border-radius:16px 16px 0 0;">OMA VERSTAS</div>'
            '<div style="padding:24px;">'
            f'<h1 style="font-size:23px;line-height:1.2;margin:0 0 16px;overflow-wrap:anywhere;">{html.escape(subject)}</h1>'
            f'<p style="font-size:16px;margin:0 0 24px;">{html.escape(body)}</p>'
            f'<a href="{html.escape(command.link, quote=True)}" style="display:inline-block;'
            "padding:12px 20px;background:#a8393c;color:#fffefa;border-radius:28px;"
            "line-height:1.3;text-decoration:none;text-align:center;font-size:16px;"
            f'font-weight:bold;">{html.escape(action)}</a></div></div></div>'
        ),
    )


def render_account_email(kind: str, command: EmailCommand) -> RenderedEmail:
    """Keep account copy identical across local SMTP and production API delivery."""

    if isinstance(command, ModerationEmailCommand):
        return render_moderation_email(kind, command)

    copy = {
        ("email_change", "en"): (
            "Confirm your new OMA VERSTAS email",
            "Confirm your new email address",
        ),
        ("email_change", "ru"): (
            "Подтвердите новый адрес OMA VERSTAS",
            "Подтвердить новый адрес электронной почты",
        ),
        ("account_deletion", "en"): (
            "OMA VERSTAS account deletion requested",
            "Cancel account deletion within 30 days",
        ),
        ("account_deletion", "ru"): (
            "Запрошено удаление аккаунта OMA VERSTAS",
            "Отменить удаление аккаунта в течение 30 дней",
        ),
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
    if kind == "verification":
        instructions = (
            "Чтобы завершить создание аккаунта OMA VERSTAS, перейдите по ссылке "
            "и подтвердите адрес электронной почты."
            if command.locale == "ru"
            else "To finish creating your OMA VERSTAS account, follow the link "
            "and confirm your email address."
        )
        return RenderedEmail(
            subject=subject,
            text=f"{instructions}\n\n{command.link}\n",
            html=(
                f"<p>{html.escape(instructions)}</p>"
                f'<p><a href="{html.escape(command.link, quote=True)}">{html.escape(action)}</a></p>'
            ),
        )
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
            preview: dict[str, str] = {}
            if isinstance(command, ModerationEmailCommand):
                rendered = render_moderation_email(kind, command)
                preview = {
                    "subject": rendered.subject,
                    "body": rendered.text,
                    "html": rendered.html,
                }
            target.write_text(
                json.dumps(
                    {
                        "kind": kind,
                        **preview,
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

    async def send_account_email(self, kind: str, command: EmailCommand) -> str:
        return await self._write(kind, command)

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

    async def send_account_email(self, kind: str, command: EmailCommand) -> str:
        return await self._send(kind, command)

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


class MailganerEmailService:
    """Production Mailganer adapter using its direct transactional HTTPS API."""

    _endpoint = "https://api.samotpravil.ru/api/v2/mail/send"

    def __init__(
        self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport

    async def check_readiness(self) -> None:
        """Validate the local provider contract; live domain proof is an operator gate."""

        if (
            self.settings.email_api_key is None
            or self.settings.email_sender_address is None
            or self.settings.email_sending_domain is None
        ):
            raise PermanentEmailError("email provider is not configured")

    @staticmethod
    def _retry_after(response: httpx.Response) -> int | None:
        value = response.headers.get("Retry-After", "")
        return int(value) if value.isdecimal() else None

    @classmethod
    def _raise_for_http_status(cls, response: httpx.Response) -> None:
        if response.status_code == 429 or response.status_code >= 500:
            raise TransientEmailError(
                "provider temporarily unavailable",
                retry_after_seconds=cls._retry_after(response),
            )
        if response.status_code in {408, 425}:
            raise AmbiguousEmailError("provider outcome is unknown")
        if response.status_code >= 300:
            raise PermanentEmailError("provider rejected the email operation")

    @staticmethod
    def _accepted_message_id(response: httpx.Response) -> str:
        try:
            result = response.json()
        except ValueError as exc:
            raise AmbiguousEmailError("provider acceptance response invalid") from exc
        if not isinstance(result, dict):
            raise AmbiguousEmailError("provider acceptance response invalid")
        status = result.get("status")
        message_id = result.get("message_id")
        if status == "OK" and isinstance(message_id, str) and message_id:
            return message_id
        code = result.get("code")
        if status == "throttling" or code in {429, 450, "429", "450", "E429"}:
            raise TransientEmailError("provider temporarily unavailable")
        if status == "error" or code is not None:
            raise PermanentEmailError("provider rejected the email operation")
        raise AmbiguousEmailError("provider acceptance response missing message ID")

    async def _send(
        self, rendered: RenderedEmail, command: EmailCommand | NotificationEmailCommand
    ) -> str:
        api_key = self.settings.email_api_key
        sender = self.settings.email_sender_address
        if api_key is None or sender is None:
            raise PermanentEmailError("email provider credentials are not configured")
        payload: dict[str, object] = {
            "email_from": formataddr((self.settings.email_sender_name, sender)),
            "email_to": command.recipient,
            "subject": rendered.subject,
            "message_text": rendered.html,
            "message_text_plain": rendered.text,
            "x_track_id": str(command.intent_id),
            "track_open": False,
            "track_click": False,
            "raw": True,
        }
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(15, connect=5),
                transport=self.transport,
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    self._endpoint,
                    headers={
                        "Authorization": api_key.get_secret_value(),
                        "Accept": "application/json",
                    },
                    json=payload,
                )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise TransientEmailError("provider connection failed") from exc
        except httpx.TransportError as exc:
            raise AmbiguousEmailError("provider outcome is unknown") from exc
        self._raise_for_http_status(response)
        return self._accepted_message_id(response)

    async def send_account_email(self, kind: str, command: EmailCommand) -> str:
        return await self._send(render_account_email(kind, command), command)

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
    if settings.email_provider == "mailganer":
        return MailganerEmailService(settings)
    raise ValueError("unsupported email provider")
