"""Narrow P6.9 community posting restrictions and mutation throttles."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    CommunityPostingRestriction,
    DiscussionReport,
    PublicProfile,
    User,
)
from scale_model_collection.moderation_eligibility import independent_report
from scale_model_collection.security import utcnow

COMMUNITY_RESTRICTION_REASON_MAX_LENGTH = 1000
CommunityRestrictionDuration = Literal["24h", "7d", "30d"]
RESTRICTION_DURATIONS: dict[CommunityRestrictionDuration, timedelta] = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
}


class CommunityPostingRestrictedError(ValueError):
    """The User has a currently effective community posting restriction."""

    def __init__(self, expires_at: datetime) -> None:
        self.expires_at = expires_at
        super().__init__("community posting is temporarily restricted")


class CommunityRateLimitedError(ValueError):
    """A bounded community mutation limit was reached."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__("community mutation rate limit reached")


class CommunityRestrictionTargetUnavailableError(ValueError):
    """A Report cannot resolve a current account to restrict."""


class CommunityRestrictionConflictError(ValueError):
    """The requested restriction conflicts with current state."""


class CommunityRestrictionValidationError(ValueError):
    """The restriction reason or duration is invalid."""


@dataclass(frozen=True)
class CommunityRestrictionResult:
    restriction: CommunityPostingRestriction
    changed: bool


@dataclass(frozen=True)
class CommunityRestrictionState:
    restricted: bool
    expires_at: datetime | None


@dataclass(frozen=True)
class _RateWindow:
    limit: int
    duration: timedelta


_RATE_WINDOWS: dict[CommunityAbuseEventType, tuple[_RateWindow, ...]] = {
    CommunityAbuseEventType.DISCUSSION_POST_CREATED: (
        _RateWindow(20, timedelta(minutes=10)),
        _RateWindow(100, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.DISCUSSION_COMMENT_EDITED: (_RateWindow(30, timedelta(minutes=10)),),
    CommunityAbuseEventType.DISCUSSION_REPORT_CREATED: (
        _RateWindow(10, timedelta(minutes=10)),
        _RateWindow(50, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.COMMUNITY_POST_CREATED: (
        _RateWindow(10, timedelta(minutes=10)),
        _RateWindow(50, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.COMMUNITY_POST_EDITED: (_RateWindow(30, timedelta(minutes=10)),),
    CommunityAbuseEventType.COMMUNITY_REACTION_CHANGED: (_RateWindow(60, timedelta(minutes=10)),),
    CommunityAbuseEventType.COMMUNITY_COMMENT_CREATED: (
        _RateWindow(20, timedelta(minutes=10)),
        _RateWindow(100, timedelta(hours=24)),
    ),
    CommunityAbuseEventType.COMMUNITY_COMMENT_EDITED: (_RateWindow(30, timedelta(minutes=10)),),
    CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED: (_RateWindow(60, timedelta(minutes=10)),),
    CommunityAbuseEventType.COMMUNITY_CONTENT_REPORT_CREATED: (
        _RateWindow(10, timedelta(minutes=10)),
        _RateWindow(50, timedelta(hours=24)),
    ),
}


def clean_restriction_reason(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > COMMUNITY_RESTRICTION_REASON_MAX_LENGTH:
        raise CommunityRestrictionValidationError
    if any(
        character != "\n" and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise CommunityRestrictionValidationError
    return cleaned


async def _lock_user(session: AsyncSession, user_id: UUID) -> User | None:
    return cast(
        User | None,
        await session.scalar(select(User).where(User.id == user_id).with_for_update()),
    )


async def lock_community_interaction_user(session: AsyncSession, *, user_id: UUID) -> None:
    """Serialize Community interactions for one participant before resource row locks."""

    if await _lock_user(session, user_id) is None:
        raise CommunityPostingRestrictedError(utcnow())


async def active_posting_restriction(
    session: AsyncSession,
    *,
    user_id: UUID,
    now: datetime | None = None,
) -> CommunityPostingRestriction | None:
    current = now or utcnow()
    return cast(
        CommunityPostingRestriction | None,
        await session.scalar(
            select(CommunityPostingRestriction)
            .where(
                CommunityPostingRestriction.user_id == user_id,
                CommunityPostingRestriction.starts_at <= current,
                CommunityPostingRestriction.expires_at > current,
                CommunityPostingRestriction.revoked_at.is_(None),
            )
            .order_by(
                CommunityPostingRestriction.expires_at.desc(),
                CommunityPostingRestriction.id.desc(),
            )
            .limit(1)
        ),
    )


async def posting_restriction_state(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> CommunityRestrictionState:
    restriction = await active_posting_restriction(session, user_id=user_id)
    return CommunityRestrictionState(
        restricted=restriction is not None,
        expires_at=restriction.expires_at if restriction is not None else None,
    )


async def active_restrictions_by_user_ids(
    session: AsyncSession,
    *,
    user_ids: list[UUID],
) -> dict[UUID, CommunityPostingRestriction]:
    if not user_ids:
        return {}
    now = utcnow()
    rows = (
        await session.scalars(
            select(CommunityPostingRestriction)
            .where(
                CommunityPostingRestriction.user_id.in_(tuple(dict.fromkeys(user_ids))),
                CommunityPostingRestriction.starts_at <= now,
                CommunityPostingRestriction.expires_at > now,
                CommunityPostingRestriction.revoked_at.is_(None),
            )
            .order_by(
                CommunityPostingRestriction.user_id,
                CommunityPostingRestriction.expires_at.desc(),
                CommunityPostingRestriction.id.desc(),
            )
        )
    ).all()
    result: dict[UUID, CommunityPostingRestriction] = {}
    for restriction in rows:
        result.setdefault(restriction.user_id, restriction)
    return result


async def _consume_rate_event_locked(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_type: CommunityAbuseEventType,
    now: datetime,
) -> None:
    for window in _RATE_WINDOWS[event_type]:
        cutoff = now - window.duration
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
            retry_at = (oldest or now) + window.duration
            retry_after = int(max(1, (retry_at - now).total_seconds()))
            raise CommunityRateLimitedError(retry_after)
    session.add(
        CommunityAbuseEvent(
            id=uuid4(),
            user_id=user_id,
            event_type=event_type.value,
            created_at=now,
        )
    )
    await session.flush()


async def enforce_discussion_mutation(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_type: CommunityAbuseEventType,
) -> None:
    """Fail restriction-first and consume one successful-transaction rate slot."""

    if event_type not in {
        CommunityAbuseEventType.DISCUSSION_POST_CREATED,
        CommunityAbuseEventType.DISCUSSION_COMMENT_EDITED,
    }:
        raise ValueError("unsupported discussion event type")
    if await _lock_user(session, user_id) is None:
        raise CommunityPostingRestrictedError(utcnow())
    now = utcnow()
    restriction = await active_posting_restriction(session, user_id=user_id, now=now)
    if restriction is not None:
        raise CommunityPostingRestrictedError(restriction.expires_at)
    await _consume_rate_event_locked(
        session,
        user_id=user_id,
        event_type=event_type,
        now=now,
    )


async def enforce_community_post_mutation(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_type: CommunityAbuseEventType,
) -> None:
    """Apply the shared posting restriction before bounded Post write quotas."""

    if event_type not in {
        CommunityAbuseEventType.COMMUNITY_POST_CREATED,
        CommunityAbuseEventType.COMMUNITY_POST_EDITED,
    }:
        raise ValueError("unsupported Community Post event type")
    if await _lock_user(session, user_id) is None:
        raise CommunityPostingRestrictedError(utcnow())
    now = utcnow()
    restriction = await active_posting_restriction(session, user_id=user_id, now=now)
    if restriction is not None:
        raise CommunityPostingRestrictedError(restriction.expires_at)
    await _consume_rate_event_locked(
        session,
        user_id=user_id,
        event_type=event_type,
        now=now,
    )


async def enforce_community_interaction(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_type: CommunityAbuseEventType,
    apply_posting_restriction: bool = False,
) -> None:
    allowed = {
        CommunityAbuseEventType.COMMUNITY_REACTION_CHANGED,
        CommunityAbuseEventType.COMMUNITY_COMMENT_CREATED,
        CommunityAbuseEventType.COMMUNITY_COMMENT_EDITED,
        CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED,
        CommunityAbuseEventType.COMMUNITY_CONTENT_REPORT_CREATED,
    }
    if event_type not in allowed:
        raise ValueError("unsupported Community interaction event type")
    await lock_community_interaction_user(session, user_id=user_id)
    now = utcnow()
    if apply_posting_restriction:
        restriction = await active_posting_restriction(session, user_id=user_id, now=now)
        if restriction is not None:
            raise CommunityPostingRestrictedError(restriction.expires_at)
    await _consume_rate_event_locked(session, user_id=user_id, event_type=event_type, now=now)


async def record_community_delete_event(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_type: CommunityAbuseEventType,
) -> None:
    """Record successful delete-loop evidence without ever preventing user deletion."""

    if event_type not in {
        CommunityAbuseEventType.COMMUNITY_POST_DELETED,
        CommunityAbuseEventType.COMMUNITY_COMMENT_DELETED,
    }:
        raise ValueError("unsupported Community delete event type")
    session.add(
        CommunityAbuseEvent(
            id=uuid4(),
            user_id=user_id,
            event_type=event_type.value,
            created_at=utcnow(),
        )
    )
    await session.flush()


async def consume_report_rate_event(
    session: AsyncSession,
    *,
    user_id: UUID,
    reported_comment_id: UUID,
) -> UUID | None:
    """Lock report quota, returning an existing id without consuming a slot."""

    if await _lock_user(session, user_id) is None:
        raise CommunityRateLimitedError(1)
    existing_id = await session.scalar(
        select(DiscussionReport.id).where(
            DiscussionReport.reporter_user_id == user_id,
            DiscussionReport.reported_comment_id == reported_comment_id,
        )
    )
    if existing_id is not None:
        return existing_id
    await _consume_rate_event_locked(
        session,
        user_id=user_id,
        event_type=CommunityAbuseEventType.DISCUSSION_REPORT_CREATED,
        now=utcnow(),
    )
    return None


async def impose_posting_restriction(
    session: AsyncSession,
    *,
    report_id: UUID,
    moderator_user_id: UUID,
    duration: CommunityRestrictionDuration,
    reason: str,
) -> CommunityRestrictionResult:
    cleaned_reason = clean_restriction_reason(reason)
    duration_delta = RESTRICTION_DURATIONS.get(duration)
    if duration_delta is None:
        raise CommunityRestrictionValidationError
    report = await session.scalar(
        select(DiscussionReport)
        .where(
            DiscussionReport.id == report_id,
            independent_report(DiscussionReport, moderator_user_id),
        )
        .with_for_update()
    )
    if report is None or report.reported_author_public_profile_id is None:
        raise CommunityRestrictionTargetUnavailableError
    target_user_id = await session.scalar(
        select(PublicProfile.owner_user_id).where(
            PublicProfile.id == report.reported_author_public_profile_id
        )
    )
    if target_user_id is None:
        raise CommunityRestrictionTargetUnavailableError
    if target_user_id == moderator_user_id:
        raise CommunityRestrictionConflictError
    target = await _lock_user(session, target_user_id)
    if target is None or target.is_owner_admin:
        raise CommunityRestrictionTargetUnavailableError
    now = utcnow()
    existing = await active_posting_restriction(session, user_id=target_user_id, now=now)
    if existing is not None:
        raise CommunityRestrictionConflictError
    restriction = CommunityPostingRestriction(
        id=uuid4(),
        user_id=target_user_id,
        imposed_by_user_id=moderator_user_id,
        source_discussion_report_id=report.id,
        reason=cleaned_reason,
        starts_at=now,
        expires_at=now + duration_delta,
    )
    session.add(restriction)
    await session.flush()
    return CommunityRestrictionResult(restriction=restriction, changed=True)


async def revoke_posting_restriction(
    session: AsyncSession,
    *,
    restriction_id: UUID,
    moderator_user_id: UUID | None,
) -> CommunityRestrictionResult:
    restriction = await session.scalar(
        select(CommunityPostingRestriction)
        .where(CommunityPostingRestriction.id == restriction_id)
        .with_for_update()
    )
    if restriction is None:
        raise CommunityRestrictionTargetUnavailableError
    if moderator_user_id is not None and (
        restriction.user_id == moderator_user_id
        or await session.scalar(
            select(DiscussionReport.id).where(
                DiscussionReport.id == restriction.source_discussion_report_id,
                DiscussionReport.reporter_user_id == moderator_user_id,
            )
        )
        is not None
    ):
        raise CommunityRestrictionTargetUnavailableError
    if restriction.revoked_at is not None:
        return CommunityRestrictionResult(restriction=restriction, changed=False)
    restriction.revoked_at = utcnow()
    restriction.revoked_by_user_id = moderator_user_id
    await session.flush()
    return CommunityRestrictionResult(restriction=restriction, changed=True)
