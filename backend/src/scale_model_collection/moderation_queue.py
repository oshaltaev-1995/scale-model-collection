"""Bounded, private moderation workflow over immutable discussion reports."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.community_abuse import active_restrictions_by_user_ids
from scale_model_collection.models import (
    CollectionItem,
    CommunityPostingRestriction,
    DiscussionReport,
    DiscussionReportReason,
    DiscussionReportResolution,
    DiscussionReportResolutionOutcome,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.moderation_eligibility import independent_report
from scale_model_collection.privacy import item_visibility
from scale_model_collection.security import utcnow

MODERATOR_NOTE_MAX_LENGTH = 1000
ModerationQueueStatus = Literal["open", "priority", "resolved", "all"]
# A subset of open reports. Neither the number of reports nor their
# priority changes a target's visibility or the action a moderator can take.
PRIORITY_REASONS = (
    DiscussionReportReason.PRIVACY_OR_PERSONAL_INFORMATION.value,
    DiscussionReportReason.HARASSMENT_OR_ABUSE.value,
    DiscussionReportReason.HATE_OR_DISCRIMINATION.value,
)
ModerationTargetKind = Literal["root", "reply"]
ModerationTargetState = Literal["available", "unavailable", "moderation_removed"]


class ModerationReportNotFoundError(ValueError):
    """The requested report does not exist."""


class ModerationTargetNotActionableError(ValueError):
    """The source content is not currently actionable for removal."""


class ModerationValidationError(ValueError):
    """The resolution note or filter is invalid."""


@dataclass(frozen=True)
class ModerationAuthor:
    handle: str
    display_name: str


@dataclass(frozen=True)
class ModerationCurrentTarget:
    state: ModerationTargetState
    kind: ModerationTargetKind | None
    body: str | None = None
    edited_at: datetime | None = None
    author: ModerationAuthor | None = None
    item_name: str | None = None
    item_route: str | None = None


@dataclass(frozen=True)
class ModerationResolutionEntry:
    outcome: DiscussionReportResolutionOutcome
    note: str | None
    created_at: datetime


@dataclass(frozen=True)
class ModerationReportEntry:
    report: DiscussionReport
    reporter_present: bool
    current_target: ModerationCurrentTarget
    resolution: ModerationResolutionEntry | None
    can_remove_content: bool
    author_restriction: CommunityPostingRestriction | None
    can_restrict_author: bool


@dataclass(frozen=True)
class ModerationReportPage:
    reports: list[ModerationReportEntry]
    total: int


def clean_moderator_note(value: str | None) -> str | None:
    """Normalize optional private plain text without interpreting markup."""

    if value is None:
        return None
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip() or None
    if cleaned is not None and (
        len(cleaned) > MODERATOR_NOTE_MAX_LENGTH
        or any(
            character != "\n" and unicodedata.category(character).startswith("C")
            for character in cleaned
        )
    ):
        raise ModerationValidationError
    return cleaned


@dataclass(frozen=True)
class _ModerationRow:
    report: DiscussionReport
    resolution: DiscussionReportResolution | None
    comment: PublicItemComment | None
    author: PublicProfile | None
    author_user: User | None
    item: CollectionItem | None
    item_owner: User | None
    item_owner_profile: PublicProfile | None


def _query() -> tuple[Any, ...]:
    resolution = aliased(DiscussionReportResolution)
    comment = aliased(PublicItemComment)
    author = aliased(PublicProfile)
    author_user = aliased(User)
    item = aliased(CollectionItem)
    item_owner = aliased(User)
    item_owner_profile = aliased(PublicProfile)
    statement = (
        select(
            DiscussionReport,
            resolution,
            comment,
            author,
            author_user,
            item,
            item_owner,
            item_owner_profile,
        )
        .outerjoin(
            resolution,
            resolution.discussion_report_id == DiscussionReport.id,
        )
        .outerjoin(comment, comment.id == DiscussionReport.reported_comment_id)
        .outerjoin(author, author.id == comment.author_public_profile_id)
        .outerjoin(author_user, author_user.id == author.owner_user_id)
        .outerjoin(item, item.id == comment.collection_item_id)
        .outerjoin(item_owner, item_owner.id == item.owner_user_id)
        .outerjoin(item_owner_profile, item_owner_profile.owner_user_id == item_owner.id)
    )
    return (
        statement,
        resolution,
        comment,
        author,
        author_user,
        item,
        item_owner,
        item_owner_profile,
    )


def _as_row(row: tuple[object, ...]) -> _ModerationRow:
    return _ModerationRow(*row)  # type: ignore[arg-type]


def _project(
    row: _ModerationRow,
    restriction: CommunityPostingRestriction | None = None,
) -> ModerationReportEntry:
    comment = row.comment
    target_kind: ModerationTargetKind | None = None
    if comment is not None:
        target_kind = "root" if comment.parent_comment_id is None else "reply"

    if comment is not None and comment.moderation_removed_at is not None:
        target = ModerationCurrentTarget(state="moderation_removed", kind=target_kind)
    else:
        available = bool(
            comment is not None
            and comment.deleted_at is None
            and row.author is not None
            and row.author_user is not None
            and row.author.status == PublicProfileStatus.ACTIVE
            and row.author_user.status == UserStatus.ACTIVE
            and row.author_user.deleted_at is None
            and row.item is not None
            and row.item_owner is not None
            and row.item_owner_profile is not None
            and item_visibility(
                row.item,
                owner=row.item_owner,
                profile=row.item_owner_profile,
            ).effectively_public
        )
        if available:
            comment = cast(PublicItemComment, comment)
            author = cast(PublicProfile, row.author)
            item = cast(CollectionItem, row.item)
            owner_profile = cast(PublicProfile, row.item_owner_profile)
            target = ModerationCurrentTarget(
                state="available",
                kind=target_kind,
                body=comment.body,
                edited_at=comment.edited_at,
                author=ModerationAuthor(
                    handle=author.handle,
                    display_name=author.display_name,
                ),
                item_name=item.name,
                item_route=f"/u/{owner_profile.handle}/items/{item.id}",
            )
        else:
            target = ModerationCurrentTarget(state="unavailable", kind=target_kind)

    resolution = None
    if row.resolution is not None:
        resolution = ModerationResolutionEntry(
            outcome=DiscussionReportResolutionOutcome(row.resolution.outcome),
            note=row.resolution.note,
            created_at=row.resolution.created_at,
        )
    return ModerationReportEntry(
        report=row.report,
        reporter_present=row.report.reporter_user_id is not None,
        current_target=target,
        resolution=resolution,
        can_remove_content=target.state in {"available", "moderation_removed"},
        author_restriction=restriction,
        can_restrict_author=row.author_user is not None and restriction is None,
    )


async def list_moderation_reports(
    session: AsyncSession,
    *,
    moderator_user_id: UUID,
    queue_status: ModerationQueueStatus,
    page: int,
    page_size: int,
) -> ModerationReportPage:
    """Return one deterministic, set-loaded moderation page."""

    statement, resolution, *_rest = _query()
    count_statement = (
        select(func.count())
        .select_from(DiscussionReport)
        .outerjoin(
            resolution,
            resolution.discussion_report_id == DiscussionReport.id,
        )
    )
    eligible = independent_report(DiscussionReport, moderator_user_id)
    statement = statement.where(eligible)
    count_statement = count_statement.where(eligible)
    if queue_status == "priority":
        urgent = DiscussionReport.reason.in_(PRIORITY_REASONS)
        statement = statement.where(urgent)
        count_statement = count_statement.where(urgent)
    if queue_status in {"open", "priority"}:
        statement = statement.where(resolution.id.is_(None))
        count_statement = count_statement.where(resolution.id.is_(None))
        statement = statement.order_by(DiscussionReport.created_at, DiscussionReport.id)
    elif queue_status == "resolved":
        statement = statement.where(resolution.id.is_not(None))
        count_statement = count_statement.where(resolution.id.is_not(None))
        statement = statement.order_by(resolution.created_at.desc(), resolution.id.desc())
    elif queue_status == "all":
        statement = statement.order_by(DiscussionReport.created_at, DiscussionReport.id)
    else:
        raise ModerationValidationError

    total = int((await session.scalar(count_statement)) or 0)
    rows = (await session.execute(statement.offset((page - 1) * page_size).limit(page_size))).all()
    typed_rows = [_as_row(tuple(row)) for row in rows]
    restrictions = await active_restrictions_by_user_ids(
        session,
        user_ids=[row.author_user.id for row in typed_rows if row.author_user is not None],
    )
    return ModerationReportPage(
        reports=[
            _project(
                row,
                restrictions.get(row.author_user.id) if row.author_user is not None else None,
            )
            for row in typed_rows
        ],
        total=total,
    )


async def get_moderation_report(
    session: AsyncSession,
    *,
    report_id: UUID,
    moderator_user_id: UUID,
) -> ModerationReportEntry:
    statement, *_aliases = _query()
    row = (
        await session.execute(
            statement.where(
                DiscussionReport.id == report_id,
                independent_report(DiscussionReport, moderator_user_id),
            )
        )
    ).one_or_none()
    if row is None:
        raise ModerationReportNotFoundError
    typed_row = _as_row(tuple(row))
    restrictions = await active_restrictions_by_user_ids(
        session,
        user_ids=[typed_row.author_user.id] if typed_row.author_user is not None else [],
    )
    return _project(
        typed_row,
        restrictions.get(typed_row.author_user.id) if typed_row.author_user is not None else None,
    )


async def resolve_moderation_report(
    session: AsyncSession,
    *,
    report_id: UUID,
    moderator_user_id: UUID,
    outcome: DiscussionReportResolutionOutcome,
    note: str | None,
) -> tuple[ModerationReportEntry, bool]:
    """Record one terminal decision and atomically apply any content removal."""

    cleaned_note = clean_moderator_note(note)
    report = await session.scalar(
        select(DiscussionReport)
        .where(
            DiscussionReport.id == report_id,
            independent_report(DiscussionReport, moderator_user_id),
        )
        .with_for_update()
    )
    if report is None:
        raise ModerationReportNotFoundError
    existing = await session.scalar(
        select(DiscussionReportResolution).where(
            DiscussionReportResolution.discussion_report_id == report.id
        )
    )
    if existing is not None:
        return await get_moderation_report(
            session, report_id=report.id, moderator_user_id=moderator_user_id
        ), False

    comment: PublicItemComment | None = None
    already_removed = False
    if outcome == DiscussionReportResolutionOutcome.CONTENT_REMOVED:
        if report.reported_comment_id is None:
            raise ModerationTargetNotActionableError
        comment = await session.scalar(
            select(PublicItemComment)
            .where(PublicItemComment.id == report.reported_comment_id)
            .with_for_update()
        )
        if comment is None:
            raise ModerationTargetNotActionableError
        already_removed = comment.moderation_removed_at is not None
        if not already_removed:
            current = await get_moderation_report(
                session, report_id=report.id, moderator_user_id=moderator_user_id
            )
            if current.current_target.state != "available":
                raise ModerationTargetNotActionableError

    resolution = DiscussionReportResolution(
        id=uuid4(),
        discussion_report_id=report.id,
        moderator_user_id=moderator_user_id,
        outcome=outcome.value,
        note=cleaned_note,
    )
    session.add(resolution)
    await session.flush()
    if comment is not None and not already_removed:
        comment.moderation_removed_at = utcnow()
        comment.moderation_resolution_id = resolution.id
        await session.flush()
    return await get_moderation_report(
        session, report_id=report.id, moderator_user_id=moderator_user_id
    ), True
