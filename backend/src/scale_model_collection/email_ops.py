"""Bounded operator diagnostics for the production transactional-email transport."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

from email_validator import EmailNotValidError, validate_email

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.email import (
    EmailCommand,
    MailganerEmailService,
    NotificationEmailCommand,
    build_email_service,
)
from scale_model_collection.secret_files import read_secret_file


def _controlled_recipient(path: Path) -> str:
    value = read_secret_file(str(path), name="CONTROLLED_RECIPIENT_FILE")
    try:
        return validate_email(value, check_deliverability=False).normalized
    except EmailNotValidError:
        raise ValueError("controlled recipient file does not contain one valid address") from None


async def _run(action: str, *, recipient_file: Path | None) -> dict[str, object]:
    settings = Settings()
    if (
        settings.environment is not RuntimeEnvironment.PRODUCTION
        or settings.email_provider != "mailganer"
    ):
        raise ValueError("email operations require the production Mailganer contract")
    service = build_email_service(settings)
    if not isinstance(service, MailganerEmailService):
        raise ValueError("email operations require Mailganer")
    await service.check_readiness()
    if action == "readiness":
        return {
            "provider": "mailganer",
            "provider_probe": "controlled_live_send_after_domain_verification",
            "runtime_credential": "worker_only_api_key",
            "status": "configured",
        }
    if recipient_file is None:
        raise ValueError("live smoke requires a protected controlled-recipient file")
    recipient = _controlled_recipient(recipient_file)
    accepted = 0
    for kind in ("verification", "password_reset"):
        for locale in ("en", "ru"):
            command = EmailCommand(
                intent_id=uuid4(),
                recipient=recipient,
                locale=locale,
                link=f"{str(settings.public_app_url).rstrip('/')}/{locale}/",
            )
            if kind == "verification":
                await service.send_verification_email(command)
            else:
                await service.send_password_reset_email(command)
            accepted += 1
    for notification_type in (
        "item_comment_created",
        "comment_reply_created",
        "mention_created",
    ):
        for locale in ("en", "ru"):
            await service.send_notification_email(
                NotificationEmailCommand(
                    intent_id=uuid4(),
                    recipient=recipient,
                    locale=locale,
                    notification_type=notification_type,
                    actor_display_name="OMA VERSTAS Test Collector",
                    actor_handle="transactional-smoke",
                    item_name="Transactional email smoke model",
                    link=f"{str(settings.public_app_url).rstrip('/')}/{locale}/",
                )
            )
            accepted += 1
    return {
        "accepted_messages": accepted,
        "locales": ["en", "ru"],
        "provider": "mailganer",
        "status": "accepted",
        "types": [
            "verification",
            "password_reset",
            "item_comment_created",
            "comment_reply_created",
            "mention_created",
        ],
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS Mailganer operator diagnostics")
    parser.add_argument("action", choices=("readiness", "live-smoke"))
    parser.add_argument("--recipient-file", type=Path)
    parser.add_argument("--confirm-live-send", action="store_true")
    args = parser.parse_args(argv)
    if args.action == "live-smoke" and not args.confirm_live_send:
        parser.error("live-smoke requires --confirm-live-send")
    try:
        result = asyncio.run(_run(args.action, recipient_file=args.recipient_file))
    except Exception:
        print("transactional email operation failed", file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
