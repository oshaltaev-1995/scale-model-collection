"""P5.3 personalized Feed composition over effective follows and Activities."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.activities import list_effective_activities_for_actor_profiles
from scale_model_collection.follows import effective_followed_profile_ids
from scale_model_collection.models import SocialActivity


@dataclass(frozen=True)
class FeedActivityPage:
    activities: list[SocialActivity]
    has_more: bool


async def list_feed_activities(
    session: AsyncSession,
    *,
    viewer_user_id: UUID,
    limit: int,
    before_created_at: datetime | None = None,
    before_id: UUID | None = None,
) -> FeedActivityPage:
    """Compose P5.1 effective targets with P5.2 currently eligible Activities."""

    actor_ids = await effective_followed_profile_ids(
        session,
        follower_user_id=viewer_user_id,
    )
    rows = await list_effective_activities_for_actor_profiles(
        session,
        actor_public_profile_ids=actor_ids,
        limit=limit + 1,
        before_created_at=before_created_at,
        before_id=before_id,
    )
    return FeedActivityPage(activities=rows[:limit], has_more=len(rows) > limit)
