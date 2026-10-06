"""Single runtime activation boundary for Messaging and Exchange interactions."""

from typing import cast

from fastapi import Request, status

from scale_model_collection.auth import auth_error
from scale_model_collection.config import Settings


def require_messaging_exchange_enabled(request: Request) -> None:
    """Fail closed without disclosing whether an interactive capability is deployed."""

    settings = cast(Settings, request.app.state.settings)
    if not settings.messaging_exchange_enabled:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
