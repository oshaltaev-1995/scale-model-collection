"""P5.4 authenticated Like/Unlike operations for Feed Activities."""

from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel

from scale_model_collection.auth import DBSession, UnsafeAuth, auth_error
from scale_model_collection.reactions import (
    ReactionTargetUnavailableError,
    SelfReactionError,
    like_activity,
    unlike_activity,
)

router = APIRouter(prefix="/api/v1/social/activities", tags=["reactions"])


class ActivityLikeResponse(BaseModel):
    activity_id: UUID
    viewer_liked: bool
    like_count: int


def _unavailable() -> Exception:
    return auth_error("SOCIAL_ACTIVITY_UNAVAILABLE", status.HTTP_404_NOT_FOUND)


def _response(activity_id: UUID, *, viewer_liked: bool, like_count: int) -> ActivityLikeResponse:
    return ActivityLikeResponse(
        activity_id=activity_id,
        viewer_liked=viewer_liked,
        like_count=like_count,
    )


@router.put("/{activity_id}/like", response_model=ActivityLikeResponse)
async def like_feed_activity(
    activity_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> ActivityLikeResponse:
    try:
        async with session.begin():
            summary = await like_activity(
                session,
                viewer_user_id=auth.user.id,
                activity_id=activity_id,
            )
    except ReactionTargetUnavailableError as error:
        raise _unavailable() from error
    except SelfReactionError as error:
        raise auth_error("SOCIAL_ACTIVITY_SELF_REACTION", status.HTTP_409_CONFLICT) from error
    return _response(
        activity_id,
        viewer_liked=summary.viewer_liked,
        like_count=summary.like_count,
    )


@router.delete("/{activity_id}/like", response_model=ActivityLikeResponse)
async def unlike_feed_activity(
    activity_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> ActivityLikeResponse:
    try:
        async with session.begin():
            summary = await unlike_activity(
                session,
                viewer_user_id=auth.user.id,
                activity_id=activity_id,
            )
    except ReactionTargetUnavailableError as error:
        raise _unavailable() from error
    except SelfReactionError as error:
        raise auth_error("SOCIAL_ACTIVITY_SELF_REACTION", status.HTTP_409_CONFLICT) from error
    return _response(
        activity_id,
        viewer_liked=summary.viewer_liked,
        like_count=summary.like_count,
    )
