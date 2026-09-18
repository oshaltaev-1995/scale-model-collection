"""Private per-User preferences for supported in-app notification types."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    NotificationEmailPreference,
    NotificationPreference,
    NotificationType,
)
from scale_model_collection.security import utcnow

PREFERENCE_CAPABLE_TYPES: tuple[NotificationType, ...] = (
    NotificationType.ITEM_COMMENT_CREATED,
    NotificationType.COMMENT_REPLY_CREATED,
    NotificationType.MENTION_CREATED,
)


@dataclass(frozen=True)
class NotificationPreferenceSettings:
    item_comment_created: bool
    comment_reply_created: bool
    mention_created: bool
    email_delivery_enabled: bool


def _supported(notification_type: NotificationType) -> None:
    if notification_type not in PREFERENCE_CAPABLE_TYPES:
        raise ValueError("notification type does not support preferences")


async def notification_enabled(
    session: AsyncSession,
    *,
    user_id: UUID,
    notification_type: NotificationType,
) -> bool:
    """Resolve one effective preference without materializing a default row."""

    _supported(notification_type)
    stored = await session.scalar(
        select(NotificationPreference.enabled).where(
            NotificationPreference.user_id == user_id,
            NotificationPreference.notification_type == notification_type.value,
        )
    )
    return True if stored is None else bool(stored)


async def get_notification_preferences(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> NotificationPreferenceSettings:
    """Return explicit effective settings for every currently supported type."""

    rows = (
        await session.execute(
            select(
                NotificationPreference.notification_type,
                NotificationPreference.enabled,
            ).where(NotificationPreference.user_id == user_id)
        )
    ).all()
    explicit = {str(notification_type): bool(enabled) for notification_type, enabled in rows}
    email_enabled = await session.scalar(
        select(NotificationEmailPreference.enabled).where(
            NotificationEmailPreference.user_id == user_id
        )
    )
    return NotificationPreferenceSettings(
        item_comment_created=explicit.get(NotificationType.ITEM_COMMENT_CREATED.value, True),
        comment_reply_created=explicit.get(NotificationType.COMMENT_REPLY_CREATED.value, True),
        mention_created=explicit.get(NotificationType.MENTION_CREATED.value, True),
        email_delivery_enabled=False if email_enabled is None else bool(email_enabled),
    )


async def set_notification_preference(
    session: AsyncSession,
    *,
    user_id: UUID,
    notification_type: NotificationType,
    enabled: bool,
) -> NotificationPreferenceSettings:
    """Persist one supported setting idempotently and return all effective settings."""

    _supported(notification_type)
    statement = (
        pg_insert(NotificationPreference)
        .values(
            id=uuid4(),
            user_id=user_id,
            notification_type=notification_type.value,
            enabled=enabled,
        )
        .on_conflict_do_update(
            constraint="uq_notification_preferences_user_type",
            set_={"enabled": enabled, "updated_at": utcnow()},
        )
    )
    await session.execute(statement)
    return await get_notification_preferences(session, user_id=user_id)


async def notification_email_enabled(session: AsyncSession, *, user_id: UUID) -> bool:
    """Resolve the opt-in email-copy channel setting without creating a default row."""

    stored = await session.scalar(
        select(NotificationEmailPreference.enabled).where(
            NotificationEmailPreference.user_id == user_id
        )
    )
    return False if stored is None else bool(stored)


async def set_notification_email_preference(
    session: AsyncSession,
    *,
    user_id: UUID,
    enabled: bool,
) -> NotificationPreferenceSettings:
    """Persist the private account-level email-copy opt-in idempotently."""

    statement = (
        pg_insert(NotificationEmailPreference)
        .values(user_id=user_id, enabled=enabled)
        .on_conflict_do_update(
            index_elements=[NotificationEmailPreference.user_id],
            set_={"enabled": enabled, "updated_at": utcnow()},
        )
    )
    await session.execute(statement)
    return await get_notification_preferences(session, user_id=user_id)
