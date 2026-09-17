"""Private self-capability surface for future community moderation UI."""

from fastapi import APIRouter
from pydantic import BaseModel

from scale_model_collection.auth import CurrentAuth
from scale_model_collection.moderation import can_moderate_community

router = APIRouter(prefix="/api/v1/moderation", tags=["moderation"])


class ModerationCapabilitiesResponse(BaseModel):
    can_moderate_community: bool


@router.get("/capabilities", response_model=ModerationCapabilitiesResponse)
async def get_moderation_capabilities(auth: CurrentAuth) -> ModerationCapabilitiesResponse:
    return ModerationCapabilitiesResponse(can_moderate_community=can_moderate_community(auth.user))
