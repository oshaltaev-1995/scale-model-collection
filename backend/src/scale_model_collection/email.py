"""Provider-neutral transactional email boundary and Phase 1 adapters."""

import json
import os
from dataclasses import dataclass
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


class EmailService(Protocol):
    async def send_verification_email(self, command: EmailCommand) -> str: ...

    async def send_password_reset_email(self, command: EmailCommand) -> str: ...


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


def build_email_service(settings: Settings) -> EmailService:
    if settings.email_provider == "file":
        return FileEmailService(settings.email_file_directory)
    if settings.email_provider == "brevo":
        return BrevoEmailService(settings)
    raise ValueError("unsupported email provider")
