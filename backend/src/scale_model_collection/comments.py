"""P6.2 shallow public discussion attached to canonical public Items."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from typing import Any, cast
from uuid import UUID

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.community_abuse import enforce_discussion_mutation
from scale_model_collection.config import Settings
from scale_model_collection.mentions import (
    active_mentions_for_comments,
    parse_mention_handles,
    reconcile_comment_mentions,
)
from scale_model_collection.models import (
    CollectionItem,
    CommunityAbuseEventType,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.moderation_text import explicit_attack
from scale_model_collection.notifications import (
    emit_comment_reply_created,
    emit_item_comment_created,
    emit_mentions_created,
)
from scale_model_collection.privacy import item_visibility
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
    public_profile_consent_is_current,
)
from scale_model_collection.saved_content import SavedTargetUnavailableError, resolve_public_item
from scale_model_collection.security import utcnow

COMMENT_BODY_MAX_LENGTH = 2000
COMMENT_REPLY_PREVIEW_SIZE = 3


class CommentTargetUnavailableError(ValueError):
    """The canonical Item is not currently public."""


class CommentAuthorUnavailableError(ValueError):
    """The authenticated account has no active public identity."""


class CommentValidationError(ValueError):
    """The comment body is empty, too long, or contains unsafe controls."""


class CommentReplyTargetInvalidError(ValueError):
    """The requested reply parent is not an active root comment."""


class CommentUnavailableError(ValueError):
    """The requested author-owned comment is unavailable."""


@dataclass(frozen=True)
class CommentEntry:
    comment: PublicItemComment
    author: PublicProfile
    mentions: tuple[PublicProfile, ...] = ()
    can_report: bool = True


@dataclass(frozen=True)
class RootThreadEntry:
    root_id: UUID
    root: CommentEntry | None
    replies: list[CommentEntry]
    reply_count: int


@dataclass(frozen=True)
class CommentPage:
    entries: list[RootThreadEntry]
    total: int
    comment_count: int


@dataclass(frozen=True)
class ReplyPage:
    entries: list[CommentEntry]
    total: int


class CommentWordingRejected(CommentValidationError):
    pass


def clean_comment_body(value: str) -> str:
    """Normalize bounded plain text without interpreting markup or links."""

    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned or len(cleaned) > COMMENT_BODY_MAX_LENGTH:
        raise CommentValidationError
    if any(
        character != "\n" and unicodedata.category(character).startswith("C")
        for character in cleaned
    ):
        raise CommentValidationError
    return cleaned


def _validate_mention_bound(body: str) -> None:
    parse_mention_handles(body)


async def _with_active_mentions(
    session: AsyncSession,
    entries: list[CommentEntry],
) -> list[CommentEntry]:
    mentions = await active_mentions_for_comments(
        session,
        [entry.comment.id for entry in entries],
    )
    return [replace(entry, mentions=mentions.get(entry.comment.id, ())) for entry in entries]


async def _public_item(session: AsyncSession, *, handle: str, item_id: UUID) -> UUID:
    try:
        _profile, _owner, item = await resolve_public_item(
            session,
            handle=handle,
            item_id=item_id,
        )
    except SavedTargetUnavailableError as error:
        raise CommentTargetUnavailableError from error
    return item.id


async def _active_author(session: AsyncSession, user_id: UUID) -> PublicProfile:
    row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(PublicProfile.owner_user_id == user_id)
        )
    ).one_or_none()
    if row is None:
        raise CommentAuthorUnavailableError
    profile, owner = row
    if (
        profile.status != PublicProfileStatus.ACTIVE
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at is not None
        or not await public_profile_consent_is_current(session, profile)
    ):
        raise CommentAuthorUnavailableError
    return cast(PublicProfile, profile)


async def _ensure_comment_target_public(
    session: AsyncSession,
    comment: PublicItemComment,
) -> None:
    row = (
        await session.execute(
            select(CollectionItem, PublicProfile, User)
            .join(User, User.id == CollectionItem.owner_user_id)
            .join(PublicProfile, PublicProfile.owner_user_id == User.id)
            .where(CollectionItem.id == comment.collection_item_id)
        )
    ).one_or_none()
    if row is None:
        raise CommentTargetUnavailableError
    item, profile, owner = row
    if not item_visibility(
        item, owner=owner, profile=profile
    ).effectively_public or not await public_profile_consent_is_current(session, profile):
        raise CommentTargetUnavailableError


def _active_author_predicate(profile: Any, user: Any) -> ColumnElement[bool]:
    return and_(
        profile.status == PublicProfileStatus.ACTIVE,
        current_public_profile_consent_predicate(profile),
        user.status == UserStatus.ACTIVE,
        user.deleted_at.is_(None),
    )


def _visible_reply_exists(root: Any) -> ColumnElement[bool]:
    reply = aliased(PublicItemComment)
    profile = aliased(PublicProfile)
    user = aliased(User)
    return exists(
        select(reply.id)
        .join(profile, profile.id == reply.author_public_profile_id)
        .join(user, user.id == profile.owner_user_id)
        .where(
            reply.parent_comment_id == root.id,
            reply.deleted_at.is_(None),
            reply.moderation_removed_at.is_(None),
            _active_author_predicate(profile, user),
        )
    )


async def _reply_summaries(
    session: AsyncSession,
    root_ids: list[UUID],
) -> tuple[dict[UUID, int], dict[UUID, list[CommentEntry]]]:
    if not root_ids:
        return {}, {}
    reply = aliased(PublicItemComment)
    profile = aliased(PublicProfile)
    user = aliased(User)
    visible = (
        reply.parent_comment_id.in_(root_ids),
        reply.deleted_at.is_(None),
        reply.moderation_removed_at.is_(None),
        _active_author_predicate(profile, user),
    )
    count_rows = (
        await session.execute(
            select(reply.parent_comment_id, func.count())
            .join(profile, profile.id == reply.author_public_profile_id)
            .join(user, user.id == profile.owner_user_id)
            .where(*visible)
            .group_by(reply.parent_comment_id)
        )
    ).all()
    counts = {row[0]: int(row[1]) for row in count_rows if row[0] is not None}

    ranked = (
        select(
            reply.id.label("comment_id"),
            user.is_owner_admin.label("protected_author"),
            func.row_number()
            .over(
                partition_by=reply.parent_comment_id,
                order_by=(reply.created_at, reply.id),
            )
            .label("reply_number"),
        )
        .join(profile, profile.id == reply.author_public_profile_id)
        .join(user, user.id == profile.owner_user_id)
        .where(*visible)
        .subquery()
    )
    preview_rows = (
        await session.execute(
            select(PublicItemComment, PublicProfile, ranked.c.protected_author)
            .join(ranked, ranked.c.comment_id == PublicItemComment.id)
            .join(PublicProfile, PublicProfile.id == PublicItemComment.author_public_profile_id)
            .where(ranked.c.reply_number <= COMMENT_REPLY_PREVIEW_SIZE)
            .order_by(
                PublicItemComment.parent_comment_id,
                PublicItemComment.created_at,
                PublicItemComment.id,
            )
        )
    ).all()
    previews: dict[UUID, list[CommentEntry]] = {}
    for comment, author, protected in preview_rows:
        if comment.parent_comment_id is None:
            raise RuntimeError("reply preview lost its root reference")
        previews.setdefault(comment.parent_comment_id, []).append(
            CommentEntry(comment, author, can_report=not protected)
        )
    preview_entries = [entry for entries in previews.values() for entry in entries]
    enriched = {
        entry.comment.id: entry for entry in await _with_active_mentions(session, preview_entries)
    }
    previews = {
        root_id: [enriched[entry.comment.id] for entry in entries]
        for root_id, entries in previews.items()
    }
    return counts, previews


async def list_comments(
    session: AsyncSession,
    *,
    handle: str,
    item_id: UUID,
    page: int,
    page_size: int,
) -> CommentPage:
    target_id = await _public_item(session, handle=handle, item_id=item_id)
    root_profile = aliased(PublicProfile)
    root_user = aliased(User)
    root_active = and_(
        PublicItemComment.deleted_at.is_(None),
        PublicItemComment.moderation_removed_at.is_(None),
        PublicItemComment.author_public_profile_id.is_not(None),
        _active_author_predicate(root_profile, root_user),
    )
    root_filter = (
        PublicItemComment.collection_item_id == target_id,
        PublicItemComment.parent_comment_id.is_(None),
        or_(root_active, _visible_reply_exists(PublicItemComment)),
    )
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(PublicItemComment)
                .outerjoin(
                    root_profile, root_profile.id == PublicItemComment.author_public_profile_id
                )
                .outerjoin(root_user, root_user.id == root_profile.owner_user_id)
                .where(*root_filter)
            )
        )
        or 0
    )
    rows = (
        await session.execute(
            select(PublicItemComment, root_profile, root_user)
            .outerjoin(root_profile, root_profile.id == PublicItemComment.author_public_profile_id)
            .outerjoin(root_user, root_user.id == root_profile.owner_user_id)
            .where(*root_filter)
            .order_by(PublicItemComment.created_at, PublicItemComment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    root_ids = [row[0].id for row in rows]
    reply_counts, previews = await _reply_summaries(session, root_ids)
    root_mentions = await active_mentions_for_comments(session, root_ids)
    entries: list[RootThreadEntry] = []
    for comment, author, author_user in rows:
        normal = (
            comment.deleted_at is None
            and comment.moderation_removed_at is None
            and author is not None
            and author_user is not None
            and author.status == PublicProfileStatus.ACTIVE
            and author_user.status == UserStatus.ACTIVE
            and author_user.deleted_at is None
            and await public_profile_consent_is_current(session, author)
        )
        entries.append(
            RootThreadEntry(
                root_id=comment.id,
                root=(
                    CommentEntry(
                        comment,
                        author,
                        root_mentions.get(comment.id, ()),
                        can_report=not author_user.is_owner_admin,
                    )
                    if normal
                    else None
                ),
                replies=previews.get(comment.id, []),
                reply_count=reply_counts.get(comment.id, 0),
            )
        )

    author_profile = aliased(PublicProfile)
    author_user = aliased(User)
    comment_count = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(PublicItemComment)
                .join(
                    author_profile, author_profile.id == PublicItemComment.author_public_profile_id
                )
                .join(author_user, author_user.id == author_profile.owner_user_id)
                .where(
                    PublicItemComment.collection_item_id == target_id,
                    PublicItemComment.deleted_at.is_(None),
                    PublicItemComment.moderation_removed_at.is_(None),
                    _active_author_predicate(author_profile, author_user),
                )
            )
        )
        or 0
    )
    return CommentPage(entries=entries, total=total, comment_count=comment_count)


async def list_replies(
    session: AsyncSession,
    *,
    root_id: UUID,
    page: int,
    page_size: int,
) -> ReplyPage:
    root = await session.get(PublicItemComment, root_id)
    if root is None or root.parent_comment_id is not None:
        raise CommentTargetUnavailableError
    await _ensure_comment_target_public(session, root)
    profile = aliased(PublicProfile)
    user = aliased(User)
    predicates = (
        PublicItemComment.parent_comment_id == root.id,
        PublicItemComment.deleted_at.is_(None),
        PublicItemComment.moderation_removed_at.is_(None),
        _active_author_predicate(profile, user),
    )
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(PublicItemComment)
                .join(profile, profile.id == PublicItemComment.author_public_profile_id)
                .join(user, user.id == profile.owner_user_id)
                .where(*predicates)
            )
        )
        or 0
    )
    rows = (
        await session.execute(
            select(PublicItemComment, profile, user.is_owner_admin)
            .join(profile, profile.id == PublicItemComment.author_public_profile_id)
            .join(user, user.id == profile.owner_user_id)
            .where(*predicates)
            .order_by(PublicItemComment.created_at, PublicItemComment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    entries = [CommentEntry(row[0], row[1], can_report=not row[2]) for row in rows]
    return ReplyPage(await _with_active_mentions(session, entries), total)


async def create_comment(
    session: AsyncSession,
    *,
    author_user_id: UUID,
    handle: str,
    item_id: UUID,
    body: str,
    settings: Settings | None = None,
) -> CommentEntry:
    cleaned = clean_comment_body(body)
    _validate_mention_bound(cleaned)
    if explicit_attack(cleaned):
        raise CommentWordingRejected
    target_id = await _public_item(session, handle=handle, item_id=item_id)
    author = await _active_author(session, author_user_id)
    await enforce_discussion_mutation(
        session,
        user_id=author_user_id,
        event_type=CommunityAbuseEventType.DISCUSSION_POST_CREATED,
    )
    comment = PublicItemComment(
        collection_item_id=target_id,
        author_public_profile_id=author.id,
        body=cleaned,
    )
    session.add(comment)
    await session.flush()
    mentions, new_mentions = await reconcile_comment_mentions(
        session,
        comment=comment,
        body=cleaned,
    )
    await emit_item_comment_created(
        session,
        actor=author,
        source_comment=comment,
        mentions=new_mentions,
        settings=settings,
    )
    return CommentEntry(comment=comment, author=author, mentions=mentions)


async def create_reply(
    session: AsyncSession,
    *,
    author_user_id: UUID,
    root_id: UUID,
    body: str,
    settings: Settings | None = None,
) -> CommentEntry:
    cleaned = clean_comment_body(body)
    _validate_mention_bound(cleaned)
    if explicit_attack(cleaned):
        raise CommentWordingRejected
    root = await session.scalar(
        select(PublicItemComment).where(PublicItemComment.id == root_id).with_for_update()
    )
    if root is None:
        raise CommentTargetUnavailableError
    if root.parent_comment_id is not None:
        raise CommentReplyTargetInvalidError
    await _ensure_comment_target_public(session, root)
    if (
        root.deleted_at is not None
        or root.moderation_removed_at is not None
        or root.author_public_profile_id is None
    ):
        raise CommentReplyTargetInvalidError
    root_author_row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(PublicProfile.id == root.author_public_profile_id)
        )
    ).one_or_none()
    if root_author_row is None or (
        root_author_row[0].status != PublicProfileStatus.ACTIVE
        or root_author_row[1].status != UserStatus.ACTIVE
        or root_author_row[1].deleted_at is not None
        or not await public_profile_consent_is_current(session, root_author_row[0])
    ):
        raise CommentReplyTargetInvalidError
    author = await _active_author(session, author_user_id)
    await enforce_discussion_mutation(
        session,
        user_id=author_user_id,
        event_type=CommunityAbuseEventType.DISCUSSION_POST_CREATED,
    )
    reply = PublicItemComment(
        collection_item_id=root.collection_item_id,
        author_public_profile_id=author.id,
        parent_comment_id=root.id,
        body=cleaned,
    )
    session.add(reply)
    await session.flush()
    mentions, new_mentions = await reconcile_comment_mentions(
        session,
        comment=reply,
        body=cleaned,
    )
    await emit_comment_reply_created(
        session,
        recipient_user_id=root_author_row[1].id,
        actor=author,
        source_comment=reply,
        mentions=new_mentions,
        settings=settings,
    )
    return CommentEntry(reply, author, mentions)


async def edit_own_comment(
    session: AsyncSession,
    *,
    author_user_id: UUID,
    comment_id: UUID,
    body: str,
    settings: Settings | None = None,
) -> CommentEntry:
    cleaned = clean_comment_body(body)
    _validate_mention_bound(cleaned)
    if explicit_attack(cleaned):
        raise CommentWordingRejected
    row = (
        await session.execute(
            select(PublicItemComment, PublicProfile)
            .join(PublicProfile, PublicProfile.id == PublicItemComment.author_public_profile_id)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicItemComment.id == comment_id,
                PublicItemComment.deleted_at.is_(None),
                PublicItemComment.moderation_removed_at.is_(None),
                PublicProfile.owner_user_id == author_user_id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
            .with_for_update()
        )
    ).one_or_none()
    if row is None:
        raise CommentUnavailableError
    comment, author = row
    await _ensure_comment_target_public(session, comment)
    await enforce_discussion_mutation(
        session,
        user_id=author_user_id,
        event_type=CommunityAbuseEventType.DISCUSSION_COMMENT_EDITED,
    )
    comment.body = cleaned
    comment.edited_at = utcnow()
    mentions, new_mentions = await reconcile_comment_mentions(
        session,
        comment=comment,
        body=cleaned,
    )
    await emit_mentions_created(
        session,
        actor=author,
        source_comment=comment,
        mentions=new_mentions,
        settings=settings,
    )
    await session.flush()
    return CommentEntry(comment, author, mentions)


async def delete_own_comment(
    session: AsyncSession,
    *,
    author_user_id: UUID,
    comment_id: UUID,
) -> PublicItemComment | None:
    comment = await session.scalar(
        select(PublicItemComment)
        .join(PublicProfile, PublicProfile.id == PublicItemComment.author_public_profile_id)
        .where(
            PublicItemComment.id == comment_id,
            PublicItemComment.deleted_at.is_(None),
            PublicProfile.owner_user_id == author_user_id,
        )
        .with_for_update()
    )
    if comment is None:
        return None
    comment.deleted_at = utcnow()
    await session.flush()
    return comment
