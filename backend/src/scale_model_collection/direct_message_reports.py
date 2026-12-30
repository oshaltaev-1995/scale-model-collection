"""Private direct-message reporting, moderation evidence, and retention lifecycle."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.auth import audit
from scale_model_collection.message_exchange_context import (
    EXCHANGE_CONTEXT_KIND,
    ExchangeContextState,
    current_message_exchange_context_state,
)
from scale_model_collection.messaging import participant_slot
from scale_model_collection.messaging_abuse import reserve_messaging_abuse_capacity
from scale_model_collection.models import (
    CommunityAbuseEventType,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolution,
    DirectMessageReportResolutionOutcome,
    DiscussionReportReason,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.moderation import can_moderate_community
from scale_model_collection.moderation_eligibility import independent_message, protected_owner
from scale_model_collection.moderation_queue import (
    PRIORITY_REASONS,
    ModerationQueueStatus,
    clean_moderator_note,
)
from scale_model_collection.security import utcnow

REPORT_DETAILS_MAX_LENGTH = 1000
RETENTION_HOLD_REASON_MAX_LENGTH = 1000
EVIDENCE_RETENTION_PERIOD = timedelta(days=90)
MAX_PURGE_BATCH_SIZE = 500


class DirectMessageReportNotFoundError(ValueError):
    """The requested direct-message Report does not exist."""


class DirectMessageReportTargetUnavailableError(ValueError):
    """The message is unavailable or no longer contains reportable evidence."""


class DirectMessageReportForbiddenError(ValueError):
    """The actor is not the recipient of the requested message."""


class DirectMessageModeratorForbiddenError(ValueError):
    """The User lacks the effective community moderator capability."""


class DirectMessageReportValidationError(ValueError):
    """Report, resolution, hold, or purge input is invalid."""


class DirectMessageReportHoldConflictError(ValueError):
    """A retention-hold transition conflicts with current evidence state."""


@dataclass(frozen=True)
class DirectMessageReportResult:
    report: DirectMessageReport
    created: bool


@dataclass(frozen=True)
class DirectMessageSenderEvidence:
    handle: str
    display_name: str


@dataclass(frozen=True)
class DirectMessageResolutionEvidence:
    outcome: DirectMessageReportResolutionOutcome
    note: str | None
    created_at: datetime


@dataclass(frozen=True)
class DirectMessageModerationEntry:
    report_id: UUID
    reason: DiscussionReportReason
    reporter_details: str | None
    evidence_message_body: str | None
    evidence_message_created_at: datetime
    evidence_conversation_created_at: datetime
    sender_slot: int
    sender_identity: DirectMessageSenderEvidence | None
    evidence_context_kind: Literal["exchange_offer"] | None
    evidence_context_state: ExchangeContextState | None
    reported_at: datetime
    reporter_present: bool
    resolution: DirectMessageResolutionEvidence | None
    evidence_purge_after: datetime | None
    evidence_purged_at: datetime | None
    retention_hold_active: bool


@dataclass(frozen=True)
class DirectMessageModerationPage:
    reports: list[DirectMessageModerationEntry]
    total: int


@dataclass(frozen=True)
class DirectMessageHoldResult:
    report: DirectMessageReport
    changed: bool


def clean_direct_message_report_details(
    value: str | None,
    *,
    reason: DiscussionReportReason,
) -> str | None:
    if value is None:
        cleaned = None
    else:
        normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
        cleaned = normalized.strip() or None
        if cleaned is not None and (
            len(cleaned) > REPORT_DETAILS_MAX_LENGTH
            or any(
                character != "\n" and unicodedata.category(character).startswith("C")
                for character in cleaned
            )
        ):
            raise DirectMessageReportValidationError
    if reason == DiscussionReportReason.OTHER and cleaned is None:
        raise DirectMessageReportValidationError
    return cleaned


def clean_retention_hold_reason(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > RETENTION_HOLD_REASON_MAX_LENGTH:
        raise DirectMessageReportValidationError
    if any(
        character != "\n" and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise DirectMessageReportValidationError
    return cleaned


async def _live_user(session: AsyncSession, user_id: UUID, *, lock: bool) -> User | None:
    statement = select(User).where(User.id == user_id)
    if lock:
        statement = statement.with_for_update()
    user = cast(User | None, await session.scalar(statement))
    if user is None or user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        return None
    return user


async def _require_moderator(session: AsyncSession, moderator_user_id: UUID) -> User:
    moderator = await _live_user(session, moderator_user_id, lock=False)
    if moderator is None or not can_moderate_community(moderator):
        raise DirectMessageModeratorForbiddenError
    return moderator


def _sender_user_id(conversation: DirectConversation, sender_slot: int) -> UUID | None:
    if sender_slot == 1:
        return conversation.participant_1_user_id
    if sender_slot == 2:
        return conversation.participant_2_user_id
    raise DirectMessageReportTargetUnavailableError


async def _safe_sender_identity(
    session: AsyncSession,
    *,
    sender_user_id: UUID | None,
) -> tuple[str | None, str | None]:
    if sender_user_id is None:
        return None, None
    row = (
        await session.execute(
            select(PublicProfile.handle, PublicProfile.display_name)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.owner_user_id == sender_user_id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        return None, None
    return row.handle, row.display_name


async def report_direct_message(
    session: AsyncSession,
    *,
    reporter_user_id: UUID,
    direct_message_id: UUID,
    reason: DiscussionReportReason,
    details: str | None,
) -> DirectMessageReportResult:
    """Capture one recipient-authorized immutable evidence snapshot."""

    cleaned_details = clean_direct_message_report_details(details, reason=reason)
    row = (
        await session.execute(
            select(DirectMessage, DirectConversation)
            .join(
                DirectConversation,
                DirectConversation.id == DirectMessage.conversation_id,
            )
            .where(DirectMessage.id == direct_message_id)
            .with_for_update(of=DirectMessage)
        )
    ).one_or_none()
    if row is None:
        raise DirectMessageReportTargetUnavailableError
    message, conversation = row
    try:
        reporter_slot = participant_slot(conversation, reporter_user_id)
    except ValueError as error:
        raise DirectMessageReportForbiddenError from error
    if reporter_slot == message.sender_slot or await protected_owner(
        session, _sender_user_id(conversation, message.sender_slot)
    ):
        raise DirectMessageReportForbiddenError
    if await _live_user(session, reporter_user_id, lock=True) is None:
        raise DirectMessageReportForbiddenError

    existing = cast(
        DirectMessageReport | None,
        await session.scalar(
            select(DirectMessageReport).where(
                DirectMessageReport.reporter_user_id == reporter_user_id,
                DirectMessageReport.direct_message_id == message.id,
            )
        ),
    )
    if existing is not None:
        return DirectMessageReportResult(report=existing, created=False)
    if message.body is None or message.moderation_removed_at is not None:
        raise DirectMessageReportTargetUnavailableError

    await reserve_messaging_abuse_capacity(
        session,
        user_id=reporter_user_id,
        event_types=(CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED,),
    )
    sender_handle, sender_display_name = await _safe_sender_identity(
        session,
        sender_user_id=_sender_user_id(conversation, message.sender_slot),
    )
    context_state = await current_message_exchange_context_state(
        session,
        message=message,
        conversation=conversation,
    )
    report = DirectMessageReport(
        id=uuid4(),
        reporter_user_id=reporter_user_id,
        direct_message_id=message.id,
        reporter_slot=reporter_slot,
        sender_slot=message.sender_slot,
        reason=reason.value,
        reporter_details=cleaned_details,
        evidence_message_body=message.body,
        evidence_message_created_at=message.created_at,
        evidence_conversation_created_at=conversation.created_at,
        evidence_sender_handle=sender_handle,
        evidence_sender_display_name=sender_display_name,
        evidence_context_kind=EXCHANGE_CONTEXT_KIND if context_state is not None else None,
        evidence_context_state=context_state,
        created_at=utcnow(),
    )
    session.add(report)
    await session.flush()
    return DirectMessageReportResult(report=report, created=True)


def _project(
    report: DirectMessageReport,
    resolution: DirectMessageReportResolution | None,
) -> DirectMessageModerationEntry:
    sender_identity = None
    if report.evidence_sender_handle is not None:
        sender_identity = DirectMessageSenderEvidence(
            handle=report.evidence_sender_handle,
            display_name=cast(str, report.evidence_sender_display_name),
        )
    resolution_evidence = None
    if resolution is not None:
        resolution_evidence = DirectMessageResolutionEvidence(
            outcome=DirectMessageReportResolutionOutcome(resolution.outcome),
            note=resolution.note,
            created_at=resolution.created_at,
        )
    return DirectMessageModerationEntry(
        report_id=report.id,
        reason=DiscussionReportReason(report.reason),
        reporter_details=report.reporter_details,
        evidence_message_body=report.evidence_message_body,
        evidence_message_created_at=report.evidence_message_created_at,
        evidence_conversation_created_at=report.evidence_conversation_created_at,
        sender_slot=report.sender_slot,
        sender_identity=sender_identity,
        evidence_context_kind=(
            "exchange_offer" if report.evidence_context_kind == EXCHANGE_CONTEXT_KIND else None
        ),
        evidence_context_state=(
            cast(ExchangeContextState, report.evidence_context_state)
            if report.evidence_context_state is not None
            else None
        ),
        reported_at=report.created_at,
        reporter_present=report.reporter_user_id is not None,
        resolution=resolution_evidence,
        evidence_purge_after=report.evidence_purge_after,
        evidence_purged_at=report.evidence_purged_at,
        retention_hold_active=(
            report.retention_hold_at is not None and report.retention_hold_released_at is None
        ),
    )


async def get_direct_message_moderation_report(
    session: AsyncSession,
    *,
    report_id: UUID,
    moderator_user_id: UUID,
) -> DirectMessageModerationEntry:
    """Project only submitted evidence; this never loads a Conversation or another Message."""

    await _require_moderator(session, moderator_user_id)
    row = (
        await session.execute(
            select(DirectMessageReport, DirectMessageReportResolution)
            .outerjoin(
                DirectMessageReportResolution,
                DirectMessageReportResolution.direct_message_report_id == DirectMessageReport.id,
            )
            .where(DirectMessageReport.id == report_id, independent_message(moderator_user_id))
        )
    ).one_or_none()
    if row is None:
        raise DirectMessageReportNotFoundError
    return _project(row[0], row[1])


async def list_direct_message_moderation_reports(
    session: AsyncSession,
    *,
    moderator_user_id: UUID,
    queue_status: ModerationQueueStatus,
    page: int,
    page_size: int,
) -> DirectMessageModerationPage:
    """Provide the DM target family for a future shared moderation workspace."""

    await _require_moderator(session, moderator_user_id)
    if (
        queue_status not in {"open", "priority", "resolved", "all"}
        or page < 1
        or not 1 <= page_size <= 100
    ):
        raise DirectMessageReportValidationError
    statement = select(DirectMessageReport, DirectMessageReportResolution).outerjoin(
        DirectMessageReportResolution,
        DirectMessageReportResolution.direct_message_report_id == DirectMessageReport.id,
    )
    statement = statement.where(independent_message(moderator_user_id))
    if queue_status in {"open", "priority"}:
        statement = statement.where(DirectMessageReportResolution.id.is_(None))
        if queue_status == "priority":
            statement = statement.where(DirectMessageReport.reason.in_(PRIORITY_REASONS))
    elif queue_status == "resolved":
        statement = statement.where(DirectMessageReportResolution.id.is_not(None))
    count_statement = statement.with_only_columns(func.count(), maintain_column_froms=True)
    if queue_status == "resolved":
        statement = statement.order_by(
            DirectMessageReportResolution.created_at.desc(),
            DirectMessageReportResolution.id.desc(),
        )
    else:
        statement = statement.order_by(DirectMessageReport.created_at, DirectMessageReport.id)
    rows = (await session.execute(statement.offset((page - 1) * page_size).limit(page_size))).all()
    total = int((await session.scalar(count_statement)) or 0)
    return DirectMessageModerationPage(
        reports=[_project(report, resolution) for report, resolution in rows],
        total=total,
    )


async def resolve_direct_message_report(
    session: AsyncSession,
    *,
    report_id: UUID,
    moderator_user_id: UUID,
    outcome: DirectMessageReportResolutionOutcome,
    note: str | None,
    request_id: str | None = None,
) -> tuple[DirectMessageModerationEntry, bool]:
    """Create one terminal decision, tombstone atomically, and append minimal audit."""

    await _require_moderator(session, moderator_user_id)
    try:
        cleaned_note = clean_moderator_note(note)
    except ValueError as error:
        raise DirectMessageReportValidationError from error
    report = cast(
        DirectMessageReport | None,
        await session.scalar(
            select(DirectMessageReport)
            .where(DirectMessageReport.id == report_id, independent_message(moderator_user_id))
            .with_for_update()
            .execution_options(populate_existing=True)
        ),
    )
    if report is None:
        raise DirectMessageReportNotFoundError
    existing = cast(
        DirectMessageReportResolution | None,
        await session.scalar(
            select(DirectMessageReportResolution).where(
                DirectMessageReportResolution.direct_message_report_id == report.id
            )
        ),
    )
    if existing is not None:
        return _project(report, existing), False

    message: DirectMessage | None = None
    if outcome == DirectMessageReportResolutionOutcome.MESSAGE_REMOVED:
        if report.direct_message_id is None:
            raise DirectMessageReportTargetUnavailableError
        message = cast(
            DirectMessage | None,
            await session.scalar(
                select(DirectMessage)
                .where(DirectMessage.id == report.direct_message_id)
                .with_for_update()
            ),
        )
        if message is None:
            raise DirectMessageReportTargetUnavailableError

    resolved_at = utcnow()
    resolution = DirectMessageReportResolution(
        id=uuid4(),
        direct_message_report_id=report.id,
        moderator_user_id=moderator_user_id,
        outcome=outcome.value,
        note=cleaned_note,
        created_at=resolved_at,
    )
    session.add(resolution)
    report.evidence_purge_after = resolved_at + EVIDENCE_RETENTION_PERIOD
    if message is not None and message.moderation_removed_at is None:
        message.remove_attachment()
        message.body = None
        message.moderation_removed_at = resolved_at
        message.context_kind = None
        message.exchange_offer_id = None
    audit(
        session,
        action="direct_message_report.resolved",
        actor_user_id=moderator_user_id,
        target_user_id=moderator_user_id,
        resource_type="direct_message_report",
        resource_id=report.id,
        request_id=request_id,
        metadata={"outcome": outcome.value},
    )
    await session.flush()
    return _project(report, resolution), True


async def place_direct_message_report_hold(
    session: AsyncSession,
    *,
    report_id: UUID,
    reason: str,
    now: datetime | None = None,
) -> DirectMessageHoldResult:
    """Represent a documented legal/safety hold without an end-user workflow."""

    cleaned_reason = clean_retention_hold_reason(reason)
    report = cast(
        DirectMessageReport | None,
        await session.scalar(
            select(DirectMessageReport).where(DirectMessageReport.id == report_id).with_for_update()
        ),
    )
    if report is None:
        raise DirectMessageReportNotFoundError
    if report.evidence_purged_at is not None:
        raise DirectMessageReportHoldConflictError
    if report.retention_hold_at is not None and report.retention_hold_released_at is None:
        if report.retention_hold_reason != cleaned_reason:
            raise DirectMessageReportHoldConflictError
        return DirectMessageHoldResult(report=report, changed=False)
    report.retention_hold_at = now or utcnow()
    report.retention_hold_reason = cleaned_reason
    report.retention_hold_released_at = None
    await session.flush()
    return DirectMessageHoldResult(report=report, changed=True)


async def release_direct_message_report_hold(
    session: AsyncSession,
    *,
    report_id: UUID,
    now: datetime | None = None,
) -> DirectMessageHoldResult:
    report = cast(
        DirectMessageReport | None,
        await session.scalar(
            select(DirectMessageReport).where(DirectMessageReport.id == report_id).with_for_update()
        ),
    )
    if report is None:
        raise DirectMessageReportNotFoundError
    if report.retention_hold_at is None or report.retention_hold_released_at is not None:
        return DirectMessageHoldResult(report=report, changed=False)
    released_at = now or utcnow()
    report.retention_hold_released_at = max(released_at, report.retention_hold_at)
    await session.flush()
    return DirectMessageHoldResult(report=report, changed=True)


async def purge_due_direct_message_report_evidence(
    session: AsyncSession,
    *,
    batch_size: int,
    now: datetime | None = None,
) -> int:
    """Purge a bounded, row-locked batch of resolved, due, unheld evidence."""

    if not 1 <= batch_size <= MAX_PURGE_BATCH_SIZE:
        raise DirectMessageReportValidationError
    current = now or utcnow()
    rows = (
        await session.execute(
            select(DirectMessageReport, DirectMessageReportResolution)
            .join(
                DirectMessageReportResolution,
                DirectMessageReportResolution.direct_message_report_id == DirectMessageReport.id,
            )
            .where(
                DirectMessageReport.evidence_purge_after.is_not(None),
                DirectMessageReport.evidence_purge_after <= current,
                DirectMessageReport.evidence_purged_at.is_(None),
                (
                    DirectMessageReport.retention_hold_at.is_(None)
                    | DirectMessageReport.retention_hold_released_at.is_not(None)
                ),
            )
            .order_by(DirectMessageReport.evidence_purge_after, DirectMessageReport.id)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for report, resolution in rows:
        report.evidence_message_body = None
        report.evidence_sender_handle = None
        report.evidence_sender_display_name = None
        report.evidence_context_kind = None
        report.evidence_context_state = None
        report.reporter_details = None
        report.evidence_purged_at = current
        resolution.note = None
    await session.flush()
    return len(rows)
