"""Server-authoritative Closed Alpha participant dependencies."""

from typing import Annotated, cast

from fastapi import Depends, Request, status
from sqlalchemy import select

from scale_model_collection.auth import (
    AuthenticatedContext,
    CurrentAuth,
    DBSession,
    OptionalAuth,
    UnsafeAuth,
    auth_error,
)
from scale_model_collection.closed_alpha import is_alpha_participant
from scale_model_collection.config import Settings
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import LegalAcceptance, PublicProfile, PublicProfileStatus
from scale_model_collection.public_profile_consent import current_public_profile_consent_predicate


async def enforce_alpha_participant(
    request: Request, auth: AuthenticatedContext, session: DBSession
) -> AuthenticatedContext:
    settings = cast(Settings, request.app.state.settings)
    if settings.closed_alpha_enforced and not is_alpha_participant(auth.user):
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if settings.closed_alpha_enforced:
        accepted = set(
            (
                await session.execute(
                    select(
                        LegalAcceptance.document_type,
                        LegalAcceptance.document_version,
                    ).where(LegalAcceptance.user_id == auth.user.id)
                )
            ).all()
        )
        required = {
            ("terms", TERMS_VERSION),
            ("privacy_notice", PRIVACY_POLICY_VERSION),
        }
        if not required <= accepted:
            raise auth_error("LEGAL_ACCEPTANCE_REQUIRED", status.HTTP_403_FORBIDDEN)
        # The participant check is also installed as a router dependency on endpoints
        # that open their own explicit write transaction. End this dependency's
        # implicit read transaction so those endpoints can establish one atomic domain
        # transaction instead of failing with a nested-session transaction error.
        await session.commit()
    return auth


async def require_alpha_participant(
    request: Request, auth: CurrentAuth, session: DBSession
) -> AuthenticatedContext:
    return await enforce_alpha_participant(request, auth, session)


async def require_alpha_participant_unsafe(
    request: Request, auth: UnsafeAuth, session: DBSession
) -> AuthenticatedContext:
    return await enforce_alpha_participant(request, auth, session)


async def optional_alpha_participant(
    request: Request, auth: OptionalAuth, session: DBSession
) -> AuthenticatedContext | None:
    """Allow guests, but never give a non-participant authenticated social visibility."""

    if auth is None:
        return None
    return await enforce_alpha_participant(request, auth, session)


ParticipantAuth = Annotated[AuthenticatedContext, Depends(require_alpha_participant)]
ParticipantUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_alpha_participant_unsafe)]
OptionalParticipantAuth = Annotated[
    AuthenticatedContext | None, Depends(optional_alpha_participant)
]


async def require_community_profile(auth: ParticipantAuth, session: DBSession) -> None:
    """Check the viewer's live grant before resolving a social resource or its owner."""
    # Do not leave an implicit transaction open for the endpoint's writes.
    async with session.begin():
        active = await session.scalar(
            select(PublicProfile.id).where(
                PublicProfile.owner_user_id == auth.user.id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
        if active is None:
            raise auth_error("COMMUNITY_PROFILE_REQUIRED", status.HTTP_403_FORBIDDEN)
