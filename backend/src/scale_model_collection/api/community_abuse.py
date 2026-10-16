"""Private affected-user view of the current community posting restriction."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from scale_model_collection.api.closed_alpha_auth import ParticipantAuth
from scale_model_collection.auth import DBSession
from scale_model_collection.community_abuse import posting_restriction_state

router = APIRouter(prefix="/api/v1/community", tags=["community-abuse"])


class CommunityPostingRestrictionStateResponse(BaseModel):
    restricted: bool
    expires_at: datetime | None


@router.get(
    "/posting-restriction",
    response_model=CommunityPostingRestrictionStateResponse,
)
async def get_own_posting_restriction(
    auth: ParticipantAuth,
    session: DBSession,
) -> CommunityPostingRestrictionStateResponse:
    state = await posting_restriction_state(session, user_id=auth.user.id)
    return CommunityPostingRestrictionStateResponse(
        restricted=state.restricted,
        expires_at=state.expires_at,
    )
