"""Authenticated account-level preferences shared across browser sessions."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit
from scale_model_collection.models import User
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/account", tags=["account"])

ONBOARDING_STATE_VERSION = 1


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OnboardingStateRequest(StrictRequest):
    version: Literal[1]
    outcome: Literal["completed", "skipped"]


class OnboardingStateResponse(BaseModel):
    version: int
    outcome: Literal["completed", "skipped"] | None
    completed_at: datetime | None


def _response(user: User) -> OnboardingStateResponse:
    return OnboardingStateResponse(
        version=user.onboarding_version or ONBOARDING_STATE_VERSION,
        outcome=user.onboarding_outcome,
        completed_at=user.onboarding_completed_at,
    )


@router.get("/onboarding", response_model=OnboardingStateResponse)
async def get_onboarding_state(auth: CurrentAuth) -> OnboardingStateResponse:
    """Return the account-backed first-run state without consulting browser storage."""

    return _response(auth.user)


@router.put("/onboarding", response_model=OnboardingStateResponse)
async def put_onboarding_state(
    payload: OnboardingStateRequest,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> OnboardingStateResponse:
    """Persist completion/skip idempotently and independently of legal acceptance."""

    now = utcnow()
    async with session.begin():
        user = await session.get(User, auth.user.id, with_for_update=True)
        if user is None:  # The authenticated user cannot normally disappear mid-request.
            return _response(auth.user)
        changed = (
            user.onboarding_version != payload.version
            or user.onboarding_outcome != payload.outcome
            or user.onboarding_completed_at is None
        )
        if changed:
            user.onboarding_version = payload.version
            user.onboarding_outcome = payload.outcome
            user.onboarding_completed_at = now
            audit(
                session,
                action="account.onboarding_updated",
                target_user_id=user.id,
                resource_type="user",
                resource_id=user.id,
                request_id=getattr(request.state, "request_id", None),
                actor_user_id=user.id,
                metadata={"version": payload.version, "outcome": payload.outcome},
            )
    return _response(user)
