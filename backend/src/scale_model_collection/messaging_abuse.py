"""PostgreSQL-backed account budgets for future messaging mutations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import CommunityAbuseEvent, CommunityAbuseEventType, User
from scale_model_collection.security import utcnow


class MessagingRateLimitedError(ValueError):
    """A bounded messaging mutation limit was reached."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__("messaging mutation rate limit reached")


class MessagingAbusePolicyError(ValueError):
    """An unsupported or malformed messaging reservation was requested."""


@dataclass(frozen=True)
class MessagingRateWindow:
    limit: int
    duration: timedelta


MESSAGING_RATE_WINDOWS: dict[CommunityAbuseEventType, tuple[MessagingRateWindow, ...]] = {
    CommunityAbuseEventType.DIRECT_MESSAGE_SENT: (
        MessagingRateWindow(30, timedelta(minutes=10)),
        MessagingRateWindow(200, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.NEW_DIRECT_CONVERSATION: (
        MessagingRateWindow(5, timedelta(minutes=10)),
        MessagingRateWindow(20, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED: (
        MessagingRateWindow(10, timedelta(minutes=10)),
        MessagingRateWindow(50, timedelta(hours=24)),
    ),
}


def persistence_events_for_send(
    *,
    message_created: bool,
    conversation_created: bool,
) -> tuple[CommunityAbuseEventType, ...]:
    """Map authoritative M1 outcomes to slots without charging idempotent retries."""

    if conversation_created and not message_created:
        raise MessagingAbusePolicyError("a new conversation must contain a new first message")
    if not message_created:
        return ()
    if conversation_created:
        return (
            CommunityAbuseEventType.DIRECT_MESSAGE_SENT,
            CommunityAbuseEventType.NEW_DIRECT_CONVERSATION,
        )
    return (CommunityAbuseEventType.DIRECT_MESSAGE_SENT,)


async def reserve_messaging_abuse_capacity(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_types: tuple[CommunityAbuseEventType, ...],
    now: datetime | None = None,
) -> None:
    """Atomically reserve all requested account slots under one User-row lock.

    Callers must derive ``event_types`` from authoritative idempotency/persistence state. Empty
    reservations are intentional no-ops for duplicate messages and reports.
    """

    if not event_types:
        return
    if len(set(event_types)) != len(event_types) or any(
        event_type not in MESSAGING_RATE_WINDOWS for event_type in event_types
    ):
        raise MessagingAbusePolicyError("unsupported messaging abuse reservation")
    user_exists = await session.scalar(select(User.id).where(User.id == user_id).with_for_update())
    if user_exists is None:
        raise MessagingAbusePolicyError("messaging actor is unavailable")

    current = now or utcnow()
    for event_type in event_types:
        for window in MESSAGING_RATE_WINDOWS[event_type]:
            cutoff = current - window.duration
            count, oldest = (
                await session.execute(
                    select(func.count(), func.min(CommunityAbuseEvent.created_at)).where(
                        CommunityAbuseEvent.user_id == user_id,
                        CommunityAbuseEvent.event_type == event_type.value,
                        CommunityAbuseEvent.created_at > cutoff,
                    )
                )
            ).one()
            if int(count) >= window.limit:
                retry_at = (oldest or current) + window.duration
                retry_after = int(max(1, (retry_at - current).total_seconds()))
                raise MessagingRateLimitedError(retry_after)

    session.add_all(
        [
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=user_id,
                event_type=event_type.value,
                created_at=current,
            )
            for event_type in event_types
        ]
    )
    await session.flush()
