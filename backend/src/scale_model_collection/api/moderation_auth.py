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


def enforce_moderation_access(auth: AuthenticatedContext) -> AuthenticatedContext:
    """Require the current live User to hold the community moderation capability."""

    if not can_moderate_community(auth.user):
        raise auth_error("COMMUNITY_MODERATION_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


async def require_moderation_access(auth: CurrentAuth) -> AuthenticatedContext:
    return enforce_moderation_access(auth)


async def require_moderation_access_unsafe(auth: UnsafeAuth) -> AuthenticatedContext:
    return enforce_moderation_access(auth)


ModerationAuth = Annotated[AuthenticatedContext, Depends(require_moderation_access)]
ModerationUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_moderation_access_unsafe)]
