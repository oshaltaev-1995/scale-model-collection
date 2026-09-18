"""Opt-in asynchronous email copies of durable discussion notifications."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings
from scale_model_collection.email import EmailService, NotificationEmailCommand
from scale_model_collection.models import (
    BackgroundJob,
    Notification,
    NotificationEmailDelivery,
    User,
    UserStatus,
)
from scale_model_collection.notification_preferences import notification_email_enabled
from scale_model_collection.notifications import get_notification_entry
from scale_model_collection.security import encrypt_job_payload, utcnow

NOTIFICATION_EMAIL_JOB_KIND = "send_notification_email"


@dataclass(frozen=True)
class NotificationEmailOutcome:
    provider_message_id: str
    sent: bool


async def enqueue_notification_email(
    session: AsyncSession,
    *,
    notification_id: UUID,
    recipient_user_id: UUID,
    settings: Settings,
) -> UUID | None:
    """Create one delivery and encrypted worker job in the Notification transaction."""

    if not await notification_email_enabled(session, user_id=recipient_user_id):
        return None
    delivery_id = uuid4()
    inserted = await session.scalar(
        pg_insert(NotificationEmailDelivery)
        .values(id=delivery_id, notification_id=notification_id)
        .on_conflict_do_nothing(constraint="uq_notification_email_deliveries_notification")
        .returning(NotificationEmailDelivery.id)
    )
    if inserted is None:
        return None
    job_id = uuid4()
    session.add(
        BackgroundJob(
            id=job_id,
            kind=NOTIFICATION_EMAIL_JOB_KIND,
            payload_encrypted=encrypt_job_payload(
                {"delivery_id": str(delivery_id)},
                job_id=str(job_id),
                settings=settings,
            ),
            idempotency_key=f"notification:{notification_id}",
            max_attempts=settings.worker_max_attempts,
            run_after=utcnow(),
        )
    )
    return delivery_id


async def _suppress(
    session: AsyncSession,
    delivery: NotificationEmailDelivery,
    reason: str,
) -> NotificationEmailOutcome:
    delivery.suppressed_at = utcnow()
    delivery.suppression_reason = reason
    await session.flush()
    return NotificationEmailOutcome(
        provider_message_id=f"notification-email:suppressed:{delivery.id}",
        sent=False,
    )


async def process_notification_email(
    sessions: async_sessionmaker[AsyncSession],
    *,
    delivery_id: UUID,
    email_service: EmailService,
    settings: Settings,
) -> NotificationEmailOutcome:
    """Re-evaluate current eligibility, then deliver or terminally suppress one email."""

    async with sessions.begin() as session:
        delivery = await session.scalar(
            select(NotificationEmailDelivery)
            .where(NotificationEmailDelivery.id == delivery_id)
            .with_for_update()
        )
        if delivery is None:
            return NotificationEmailOutcome(
                provider_message_id=f"notification-email:missing:{delivery_id}",
                sent=False,
            )
        if delivery.sent_at is not None:
            return NotificationEmailOutcome(
                provider_message_id=f"notification-email:sent:{delivery.id}",
                sent=True,
            )
        if delivery.suppressed_at is not None:
            return NotificationEmailOutcome(
                provider_message_id=f"notification-email:suppressed:{delivery.id}",
                sent=False,
            )
        notification = await session.scalar(
            select(Notification).where(Notification.id == delivery.notification_id)
        )
        if notification is None:
            return await _suppress(session, delivery, "notification_unavailable")
        recipient = await session.scalar(
            select(User).where(User.id == notification.recipient_user_id)
        )
        if (
            recipient is None
            or recipient.status != UserStatus.ACTIVE
            or recipient.deleted_at is not None
        ):
            return await _suppress(session, delivery, "recipient_unavailable")
        if not await notification_email_enabled(session, user_id=recipient.id):
            return await _suppress(session, delivery, "email_disabled")
        if recipient.email_verified_at is None:
            return await _suppress(session, delivery, "email_unverified")
        entry = await get_notification_entry(
            session,
            notification_id=notification.id,
            recipient_user_id=recipient.id,
        )
        if (
            entry is None
            or not entry.available
            or entry.actor is None
            or entry.item is None
            or entry.item_owner_profile is None
        ):
            return await _suppress(session, delivery, "notification_unavailable")
        locale = recipient.preferred_locale if recipient.preferred_locale in {"en", "ru"} else "en"
        public_route = f"/u/{entry.item_owner_profile.handle}/items/{entry.item.id}"
        public_root = str(settings.public_app_url).rstrip("/")
        link = f"{public_root}{settings.public_app_locale_path(locale)}{public_route}"
        command = NotificationEmailCommand(
            intent_id=delivery.id,
            recipient=recipient.email,
            locale=locale,
            notification_type=notification.notification_type,
            actor_display_name=entry.actor.display_name,
            actor_handle=entry.actor.handle,
            item_name=entry.item.name,
            link=link,
        )

    provider_message_id = await email_service.send_notification_email(command)

    async with sessions.begin() as session:
        delivery = await session.scalar(
            select(NotificationEmailDelivery)
            .where(NotificationEmailDelivery.id == delivery_id)
            .with_for_update()
        )
        if delivery is None:
            return NotificationEmailOutcome(
                provider_message_id=provider_message_id,
                sent=True,
            )
        if delivery.sent_at is None and delivery.suppressed_at is None:
            delivery.sent_at = utcnow()
            await session.flush()
    return NotificationEmailOutcome(provider_message_id=provider_message_id, sent=True)
