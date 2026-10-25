"""Durable, bounded @handle mentions for public Item discussions."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CommentMention,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.security import utcnow

COMMENT_MENTION_MAX_DISTINCT_HANDLES = 10

# The token itself is the P4.1 ASCII handle grammar. Unicode word characters, underscores,
# hyphens and another @ are excluded at the edges so emails and identifier substrings do not match.
_MENTION_PATTERN = re.compile(r"(?<![\w@-])@([A-Za-z0-9][A-Za-z0-9-]{1,30}[A-Za-z0-9])(?![\w-])")


class CommentMentionLimitError(ValueError):
    """The body contains too many distinct syntactically valid mention handles."""


@dataclass(frozen=True)
class MentionNotificationTarget:
    mention: CommentMention
    profile: PublicProfile


def parse_mention_handles(body: str) -> tuple[str, ...]:
    """Return distinct canonical handles in first-occurrence order."""

    handles: list[str] = []
    seen: set[str] = set()
    for match in _MENTION_PATTERN.finditer(body):
        handle = match.group(1).lower()
        if "--" in handle or handle in seen:
            continue
        seen.add(handle)
        handles.append(handle)
    if len(handles) > COMMENT_MENTION_MAX_DISTINCT_HANDLES:
        raise CommentMentionLimitError
    return tuple(handles)


async def _active_profiles_by_handle(
    session: AsyncSession,
    handles: tuple[str, ...],
) -> dict[str, PublicProfile]:
    if not handles:
        return {}
    rows = (
        await session.execute(
            select(PublicProfile)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.normalized_handle.in_(handles),
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
        )
    ).scalars()
    return {profile.normalized_handle: profile for profile in rows}


async def reconcile_comment_mentions(
    session: AsyncSession,
    *,
    comment: PublicItemComment,
    body: str,
) -> tuple[tuple[PublicProfile, ...], tuple[MentionNotificationTarget, ...]]:
    """Reconcile one comment's durable mention history with its submitted plain text."""

    handles = parse_mention_handles(body)
    existing_mentions = (
        (
            await session.execute(
                select(CommentMention)
                .where(CommentMention.comment_id == comment.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    profile_ids = {
        mention.mentioned_public_profile_id
        for mention in existing_mentions
        if mention.mentioned_public_profile_id is not None
    }
    profiles = (
        (await session.execute(select(PublicProfile).where(PublicProfile.id.in_(profile_ids))))
        .scalars()
        .all()
        if profile_ids
        else []
    )
    profiles_by_id = {profile.id: profile for profile in profiles}
    rows = [
        (
            mention,
            profiles_by_id.get(mention.mentioned_public_profile_id)
            if mention.mentioned_public_profile_id is not None
            else None,
        )
        for mention in existing_mentions
    ]
    existing_by_handle = {
        profile.normalized_handle: (mention, profile)
        for mention, profile in rows
        if profile is not None
    }
    active_resolved = await _active_profiles_by_handle(session, handles)
    now = utcnow()
    newly_created: list[MentionNotificationTarget] = []

    for mention, profile in rows:
        if profile is None:
            if mention.removed_at is None:
                mention.removed_at = now
            continue
        present = profile.normalized_handle in handles
        if not present and mention.removed_at is None:
            mention.removed_at = now
        elif (
            present
            and mention.removed_at is not None
            and profile.normalized_handle in active_resolved
        ):
            mention.removed_at = None

    for handle in handles:
        if handle in existing_by_handle:
            continue
        profile = active_resolved.get(handle)
        if profile is None:
            continue
        mention = CommentMention(
            comment_id=comment.id,
            mentioned_public_profile_id=profile.id,
        )
        session.add(mention)
        newly_created.append(MentionNotificationTarget(mention=mention, profile=profile))

    await session.flush()
    renderable = tuple(
        active_resolved[handle]
        for handle in handles
        if handle in active_resolved
        and (handle not in existing_by_handle or existing_by_handle[handle][0].removed_at is None)
    )
    return renderable, tuple(newly_created)


async def active_mentions_for_comments(
    session: AsyncSession,
    comment_ids: list[UUID],
) -> dict[UUID, tuple[PublicProfile, ...]]:
    """Batch-load only current active public identities for durable active relations."""

    if not comment_ids:
        return {}
    rows = (
        await session.execute(
            select(CommentMention.comment_id, PublicProfile)
            .join(PublicProfile, PublicProfile.id == CommentMention.mentioned_public_profile_id)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                CommentMention.comment_id.in_(comment_ids),
                CommentMention.removed_at.is_(None),
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
            )
            .order_by(CommentMention.created_at, CommentMention.id)
        )
    ).all()
    result: dict[UUID, list[PublicProfile]] = {}
    for comment_id, profile in rows:
        result.setdefault(comment_id, []).append(profile)
    return {comment_id: tuple(profiles) for comment_id, profiles in result.items()}
