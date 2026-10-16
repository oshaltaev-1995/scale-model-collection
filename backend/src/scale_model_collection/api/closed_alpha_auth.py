"""Server-authoritative Closed Alpha participant dependencies."""

from typing import Annotated, cast

from fastapi import Depends, Request, status

from scale_model_collection.auth import (
    AuthenticatedContext,
    CurrentAuth,
    OptionalAuth,
    UnsafeAuth,
    auth_error,
)
from scale_model_collection.closed_alpha import is_alpha_participant
from scale_model_collection.config import Settings


def enforce_alpha_participant(request: Request, auth: AuthenticatedContext) -> AuthenticatedContext:
    settings = cast(Settings, request.app.state.settings)
    if settings.closed_alpha_enforced and not is_alpha_participant(auth.user):
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return auth


async def require_alpha_participant(request: Request, auth: CurrentAuth) -> AuthenticatedContext:
    return enforce_alpha_participant(request, auth)


async def require_alpha_participant_unsafe(
    request: Request, auth: UnsafeAuth
) -> AuthenticatedContext:
    return enforce_alpha_participant(request, auth)


async def optional_alpha_participant(
    request: Request, auth: OptionalAuth
) -> AuthenticatedContext | None:
    """Allow guests, but never give a non-participant authenticated social visibility."""

    if auth is None:
        return None
    return enforce_alpha_participant(request, auth)


ParticipantAuth = Annotated[AuthenticatedContext, Depends(require_alpha_participant)]
ParticipantUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_alpha_participant_unsafe)]
OptionalParticipantAuth = Annotated[
    AuthenticatedContext | None, Depends(optional_alpha_participant)
]
