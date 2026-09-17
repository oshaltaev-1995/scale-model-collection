"""Server-authoritative community-moderation dependencies."""

from typing import Annotated

from fastapi import Depends, status

from scale_model_collection.auth import (
    AuthenticatedContext,
    CurrentAuth,
    UnsafeAuth,
    auth_error,
)
from scale_model_collection.moderation import can_moderate_community


def enforce_community_moderator(auth: AuthenticatedContext) -> AuthenticatedContext:
    """Require the current live User to hold the community moderation capability."""

    if not can_moderate_community(auth.user):
        raise auth_error("COMMUNITY_MODERATION_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


async def require_community_moderator(auth: CurrentAuth) -> AuthenticatedContext:
    return enforce_community_moderator(auth)


async def require_community_moderator_unsafe(auth: UnsafeAuth) -> AuthenticatedContext:
    return enforce_community_moderator(auth)


CommunityModeratorAuth = Annotated[AuthenticatedContext, Depends(require_community_moderator)]
CommunityModeratorUnsafeAuth = Annotated[
    AuthenticatedContext, Depends(require_community_moderator_unsafe)
]
