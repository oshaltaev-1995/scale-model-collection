"""P5.4 Activity-scoped Like mutations and bounded Feed summaries."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.activities import get_effective_activity_for_actor_profiles
from scale_model_collection.follows import effective_followed_profile_ids
from scale_model_collection.models import PublicProfile, SocialActivity, SocialActivityLike


class ReactionTargetUnavailableError(ValueError):
    """The Activity is not currently available in the viewer's Feed."""


class SelfReactionError(ValueError):
    """The viewer owns the Activity actor profile."""


@dataclass(frozen=True)
class LikeSummary:
    like_count: int
    viewer_liked: bool


async def _eligible_activity(
    session: AsyncSession, *, viewer_user_id: UUID, activity_id: UUID
) -> SocialActivity:
    actor_owner_id = await session.scalar(
        select(PublicProfile.owner_user_id)
        .join(SocialActivity, SocialActivity.actor_public_profile_id == PublicProfile.id)
        .where(SocialActivity.id == activity_id)
    )
    if actor_owner_id == viewer_user_id:
        raise SelfReactionError

    actor_ids = await effective_followed_profile_ids(
        session,
        follower_user_id=viewer_user_id,
    )
    activity = await get_effective_activity_for_actor_profiles(
        session,
        activity_id=activity_id,
        actor_public_profile_ids=actor_ids,
    )
    if activity is None:
        raise ReactionTargetUnavailableError
    return activity


async def reaction_summaries(
    session: AsyncSession,
    *,
    viewer_user_id: UUID,
    activity_ids: list[UUID],
) -> dict[UUID, LikeSummary]:
    """Batch aggregate one Feed page without exposing reactor identities."""

    unique_ids = list(dict.fromkeys(activity_ids))
    summaries = {activity_id: LikeSummary(0, False) for activity_id in unique_ids}
    if not unique_ids:
        return summaries
    rows = (
        await session.execute(
            select(
                SocialActivityLike.social_activity_id,
                func.count(SocialActivityLike.id),
                func.max(case((SocialActivityLike.user_id == viewer_user_id, 1), else_=0)),
            )
            .where(SocialActivityLike.social_activity_id.in_(unique_ids))
            .group_by(SocialActivityLike.social_activity_id)
        )
    ).all()
    for activity_id, like_count, viewer_liked in rows:
        summaries[activity_id] = LikeSummary(
            like_count=int(like_count),
            viewer_liked=bool(viewer_liked),
        )
    return summaries


async def like_activity(
    session: AsyncSession, *, viewer_user_id: UUID, activity_id: UUID
) -> LikeSummary:
    """Idempotently Like one currently viewer-feed-eligible Activity."""

    await _eligible_activity(
        session,
        viewer_user_id=viewer_user_id,
        activity_id=activity_id,
    )
    await session.execute(
        insert(SocialActivityLike)
        .values(user_id=viewer_user_id, social_activity_id=activity_id)
        .on_conflict_do_nothing(constraint="uq_social_activity_likes_user_activity")
    )
    await session.flush()
    return (
        await reaction_summaries(
            session,
            viewer_user_id=viewer_user_id,
            activity_ids=[activity_id],
        )
    )[activity_id]


async def unlike_activity(
    session: AsyncSession, *, viewer_user_id: UUID, activity_id: UUID
) -> LikeSummary:
    """Idempotently remove a Like while the Activity remains Feed-eligible."""

    await _eligible_activity(
        session,
        viewer_user_id=viewer_user_id,
        activity_id=activity_id,
    )
    await session.execute(
        delete(SocialActivityLike).where(
            SocialActivityLike.user_id == viewer_user_id,
            SocialActivityLike.social_activity_id == activity_id,
        )
    )
    await session.flush()
    return (
        await reaction_summaries(
            session,
            viewer_user_id=viewer_user_id,
            activity_ids=[activity_id],
        )
    )[activity_id]
