"""Private, durable reporting for currently visible public discussion content."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.community_abuse import consume_report_rate_event
from scale_model_collection.models import (
    CollectionItem,
    DiscussionReport,
    DiscussionReportReason,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.privacy import item_visibility
from scale_model_collection.public_profile_consent import public_profile_consent_is_current

REPORT_DETAILS_MAX_LENGTH = 1000
REPORT_STATE_MAX_COMMENTS = 50


class ReportTargetUnavailableError(ValueError):
    """The target is not currently renderable public discussion content."""


class ReportSelfTargetError(ValueError):
    """A User cannot report their own discussion content."""


class ReportValidationError(ValueError):
    """The reason/details pair is invalid."""


@dataclass(frozen=True)
class ReportResult:
    reported: bool
    created: bool
    report_id: UUID | None


def clean_report_details(value: str | None, *, reason: DiscussionReportReason) -> str | None:
    """Normalize bounded private plain-text context without interpreting markup."""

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
            raise ReportValidationError
    if reason == DiscussionReportReason.OTHER and cleaned is None:
        raise ReportValidationError
    return cleaned


async def _reportable_target(
    session: AsyncSession,
    *,
    comment_id: UUID,
) -> tuple[PublicItemComment, PublicProfile, CollectionItem]:
    author = aliased(PublicProfile)
    author_user = aliased(User)
    item_owner = aliased(User)
    item_owner_profile = aliased(PublicProfile)
    row = (
        await session.execute(
            select(
                PublicItemComment,
                author,
                author_user,
                CollectionItem,
                item_owner,
                item_owner_profile,
            )
            .join(
                author,
                author.id == PublicItemComment.author_public_profile_id,
            )
            .join(author_user, author_user.id == author.owner_user_id)
            .join(CollectionItem, CollectionItem.id == PublicItemComment.collection_item_id)
            .join(
                item_owner,
                item_owner.id == CollectionItem.owner_user_id,
                isouter=False,
            )
            .join(
                item_owner_profile,
                item_owner_profile.owner_user_id == CollectionItem.owner_user_id,
                isouter=False,
            )
            .where(
                PublicItemComment.id == comment_id,
                PublicItemComment.deleted_at.is_(None),
                PublicItemComment.moderation_removed_at.is_(None),
            )
            .with_for_update(of=PublicItemComment)
        )
    ).one_or_none()
    if row is None:
        raise ReportTargetUnavailableError
    comment, comment_author, comment_author_user, item, owner, owner_profile = row
    if (
        comment_author.status != PublicProfileStatus.ACTIVE
        or comment_author_user.is_owner_admin
        or comment_author_user.status != UserStatus.ACTIVE
        or comment_author_user.deleted_at is not None
        or not await public_profile_consent_is_current(session, comment_author)
        or not await public_profile_consent_is_current(session, owner_profile)
        or not item_visibility(
            item,
            owner=owner,
            profile=owner_profile,
        ).effectively_public
    ):
        raise ReportTargetUnavailableError
    return comment, comment_author, item


async def report_comment(
    session: AsyncSession,
    *,
    reporter_user_id: UUID,
    comment_id: UUID,
    reason: DiscussionReportReason,
    details: str | None,
) -> ReportResult:
    """Create one immutable evidence row without changing the target discussion."""

    cleaned_details = clean_report_details(details, reason=reason)
    comment, author, item = await _reportable_target(session, comment_id=comment_id)
    if author.owner_user_id == reporter_user_id:
        raise ReportSelfTargetError

    existing_id = await consume_report_rate_event(
        session,
        user_id=reporter_user_id,
        reported_comment_id=comment.id,
    )
    if existing_id is not None:
        return ReportResult(reported=True, created=False, report_id=existing_id)

    report_id = uuid4()
    inserted_id = await session.scalar(
        pg_insert(DiscussionReport)
        .values(
            id=report_id,
            reporter_user_id=reporter_user_id,
            reported_comment_id=comment.id,
            reported_author_public_profile_id=author.id,
            collection_item_id=item.id,
            reason=reason.value,
            details=cleaned_details,
            reported_body_snapshot=comment.body,
        )
        .on_conflict_do_nothing(
            index_elements=[
                DiscussionReport.reporter_user_id,
                DiscussionReport.reported_comment_id,
            ],
            index_where=and_(
                DiscussionReport.reporter_user_id.is_not(None),
                DiscussionReport.reported_comment_id.is_not(None),
            ),
        )
        .returning(DiscussionReport.id)
    )
    return ReportResult(
        reported=True,
        created=inserted_id is not None,
        report_id=inserted_id,
    )


async def reported_comment_ids(
    session: AsyncSession,
    *,
    reporter_user_id: UUID,
    comment_ids: list[UUID],
) -> list[UUID]:
    """Return only the session User's private state for a bounded caller-supplied page."""

    if not comment_ids or len(comment_ids) > REPORT_STATE_MAX_COMMENTS:
        raise ReportValidationError
    distinct_ids = tuple(dict.fromkeys(comment_ids))
    rows = (
        await session.scalars(
            select(DiscussionReport.reported_comment_id).where(
                DiscussionReport.reporter_user_id == reporter_user_id,
                DiscussionReport.reported_comment_id.in_(distinct_ids),
            )
        )
    ).all()
    reported = {comment_id for comment_id in rows if comment_id is not None}
    return [comment_id for comment_id in distinct_ids if comment_id in reported]
