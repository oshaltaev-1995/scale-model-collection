"""Minimal anonymous runtime capabilities used by public and authenticated Angular surfaces."""

from typing import cast

from fastapi import APIRouter, Request
from pydantic import BaseModel

from scale_model_collection.config import Settings

router = APIRouter(prefix="/api/v1/runtime-capabilities", tags=["runtime"])


class RuntimeCapabilitiesResponse(BaseModel):
    """Explicit public allowlist; no general environment configuration is exposed."""

    messaging_exchange_enabled: bool
    community_network_enabled: bool


@router.get("", response_model=RuntimeCapabilitiesResponse)
async def runtime_capabilities(request: Request) -> RuntimeCapabilitiesResponse:
    settings = cast(Settings, request.app.state.settings)
    return RuntimeCapabilitiesResponse(
        messaging_exchange_enabled=settings.messaging_exchange_enabled,
        community_network_enabled=settings.community_network_enabled,
    )
