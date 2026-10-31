"""Shared policy helpers for private Saved Post relationships."""

from __future__ import annotations

from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import and_, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.community_abuse import (
    enforce_community_interaction,
    lock_community_interaction_user,
)
from scale_model_collection.models import (
    CommunityAbuseEventType,
    Post,
    PostAudience,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    SavedPost,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)

SavedPostContext = tuple[Post, PublicProfile | None, User | None]


async def saved_post_contexts(
    session: AsyncSession,
    *,
    post_ids: list[UUID],
) -> dict[UUID, SavedPostContext]:
    """Load current projection inputs for one bounded relationship page."""

    if not post_ids:
        return {}
    rows = (
        await session.execute(
            select(Post, PublicProfile, User)
            .select_from(Post)
            .outerjoin(
                PublicProfile,
                and_(
                    PublicProfile.id == Post.author_public_profile_id,
                    current_public_profile_consent_predicate(PublicProfile),
                ),
            )
            .outerjoin(User, User.id == Post.author_user_id)
            .where(Post.id.in_(post_ids))
        )
    ).all()
    return {post.id: (post, profile, author) for post, profile, author in rows}


async def readable_saved_post_contexts(
    session: AsyncSession,
    *,
    viewer_user_id: UUID,
    contexts: list[SavedPostContext],
) -> list[SavedPostContext]:
    """Apply the existing current Post audience/block/account policy set-wise."""

    author_ids = {
        post.author_user_id for post, _profile, _author in contexts if post.author_user_id
    }
    blocked_ids: set[UUID] = set()
    if author_ids:
        blocked_ids = set(
            await session.scalars(
                select(UserBlock.blocked_user_id).where(
                    UserBlock.blocker_user_id == viewer_user_id,
                    UserBlock.blocked_user_id.in_(author_ids),
                )
            )
        ) | set(
            await session.scalars(
                select(UserBlock.blocker_user_id).where(
                    UserBlock.blocked_user_id == viewer_user_id,
                    UserBlock.blocker_user_id.in_(author_ids),
                )
            )
        )
    profile_ids = {profile.id for _post, profile, _author in contexts if profile is not None}
    followed_profiles = (
        set(
            await session.scalars(
                select(PublicProfileFollow.followed_public_profile_id).where(
                    PublicProfileFollow.follower_user_id == viewer_user_id,
                    PublicProfileFollow.followed_public_profile_id.in_(profile_ids),
                )
            )
        )
        if profile_ids
        else set()
    )
    return [
        context
        for context in contexts
        if context[0].deleted_at is None
        and context[0].moderation_removed_at is None
        and context[0].body is not None
        and context[0].author_user_id not in blocked_ids
        and (
            context[0].author_user_id == viewer_user_id
            or (
                context[1] is not None
                and context[2] is not None
                and context[1].status == PublicProfileStatus.ACTIVE
                and context[2].status == UserStatus.ACTIVE
                and context[2].deleted_at is None
                and (
                    context[0].audience == PostAudience.PUBLIC or context[1].id in followed_profiles
                )
            )
            or (
                context[0].author_erased_at is not None
                and context[0].audience == PostAudience.PUBLIC
            )
        )
    ]


async def remove_saved_post(
    session: AsyncSession,
    *,
    user_id: UUID,
    saved_id: UUID,
) -> bool:
    """Remove an exact owner relationship using the shared Community save quota."""

    await lock_community_interaction_user(session, user_id=user_id)
    existing = await session.scalar(
        select(SavedPost)
        .where(SavedPost.id == saved_id, SavedPost.user_id == user_id)
        .with_for_update()
    )
    if existing is None:
        return False
    await enforce_community_interaction(
        session,
        user_id=user_id,
        event_type=CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED,
    )
    await session.execute(delete(SavedPost).where(SavedPost.id == existing.id))
    await session.flush()
    return True


async def remove_saved_post_for_post(
    session: AsyncSession,
    *,
    user_id: UUID,
    post_id: UUID,
) -> bool:
    """Remove the current Post relationship after the shared owner serialization lock."""

    await lock_community_interaction_user(session, user_id=user_id)
    existing = cast(
        SavedPost | None,
        await session.scalar(
            select(SavedPost)
            .where(SavedPost.user_id == user_id, SavedPost.post_id == post_id)
            .with_for_update()
        ),
    )
    if existing is None:
        return False
    await enforce_community_interaction(
        session,
        user_id=user_id,
        event_type=CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED,
    )
    await session.execute(
        delete(SavedPost).where(SavedPost.id == existing.id, SavedPost.user_id == user_id)
    )
    await session.flush()
    return True


async def save_saved_post(
    session: AsyncSession,
    *,
    user_id: UUID,
    post_id: UUID,
) -> SavedPost:
    """Idempotently save one Post with User -> SavedPost lock ordering."""

    await lock_community_interaction_user(session, user_id=user_id)
    existing = cast(
        SavedPost | None,
        await session.scalar(
            select(SavedPost)
            .where(SavedPost.user_id == user_id, SavedPost.post_id == post_id)
            .with_for_update()
        ),
    )
    if existing is not None:
        return existing
    await enforce_community_interaction(
        session,
        user_id=user_id,
        event_type=CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED,
    )
    await session.execute(
        pg_insert(SavedPost)
        .values(id=uuid4(), user_id=user_id, post_id=post_id)
        .on_conflict_do_nothing(constraint="uq_saved_posts_user_post")
    )
    existing = cast(
        SavedPost | None,
        await session.scalar(
            select(SavedPost)
            .where(SavedPost.user_id == user_id, SavedPost.post_id == post_id)
            .with_for_update()
        ),
    )
    if existing is None:
        raise RuntimeError("SavedPost upsert did not resolve")
    return existing
