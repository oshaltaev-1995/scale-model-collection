"""P6.1 flat public discussion attached to canonical public Items."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.saved_content import SavedTargetUnavailableError, resolve_public_item
from scale_model_collection.security import utcnow

COMMENT_BODY_MAX_LENGTH = 2000


class CommentTargetUnavailableError(ValueError):
    """The canonical Item is not currently public."""


class CommentAuthorUnavailableError(ValueError):
    """The authenticated account has no active public identity."""


class CommentValidationError(ValueError):
    """The comment body is empty, too long, or contains unsafe controls."""


@dataclass(frozen=True)
class CommentEntry:
    comment: PublicItemComment
    author: PublicProfile


@dataclass(frozen=True)
class CommentPage:
    entries: list[CommentEntry]
    total: int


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


async def list_comments(
    session: AsyncSession,
    *,
    handle: str,
    item_id: UUID,
    page: int,
    page_size: int,
) -> CommentPage:
    target_id = await _public_item(session, handle=handle, item_id=item_id)
    predicates = (
        PublicItemComment.collection_item_id == target_id,
        PublicItemComment.deleted_at.is_(None),
        PublicProfile.status == PublicProfileStatus.ACTIVE,
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
    )
    base = (
        select(PublicItemComment, PublicProfile)
        .join(PublicProfile, PublicProfile.id == PublicItemComment.author_public_profile_id)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(*predicates)
    )
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(PublicItemComment)
                .join(PublicProfile, PublicProfile.id == PublicItemComment.author_public_profile_id)
                .join(User, User.id == PublicProfile.owner_user_id)
                .where(*predicates)
            )
        )
        or 0
    )
    rows = (
        await session.execute(
            base.order_by(PublicItemComment.created_at, PublicItemComment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return CommentPage(
        entries=[CommentEntry(comment=row[0], author=row[1]) for row in rows],
        total=total,
    )


async def create_comment(
    session: AsyncSession,
    *,
    author_user_id: UUID,
    handle: str,
    item_id: UUID,
    body: str,
) -> CommentEntry:
    cleaned = clean_comment_body(body)
    target_id = await _public_item(session, handle=handle, item_id=item_id)
    author_row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(PublicProfile.owner_user_id == author_user_id)
        )
    ).one_or_none()
    if author_row is None:
        raise CommentAuthorUnavailableError
    author, owner = author_row
    if (
        author.status != PublicProfileStatus.ACTIVE
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at is not None
    ):
        raise CommentAuthorUnavailableError
    comment = PublicItemComment(
        collection_item_id=target_id,
        author_public_profile_id=author.id,
        body=cleaned,
    )
    session.add(comment)
    await session.flush()
    return CommentEntry(comment=comment, author=author)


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
