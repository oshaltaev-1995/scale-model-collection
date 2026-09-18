"""Authenticated private notification-preference API."""

from typing import Annotated, Literal

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict, StrictBool

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth
from scale_model_collection.models import NotificationType
from scale_model_collection.notification_preferences import (
    NotificationPreferenceSettings,
    get_notification_preferences,
    set_notification_email_preference,
    set_notification_preference,
)

router = APIRouter(
    prefix="/api/v1/notification-preferences",
    tags=["notification-preferences"],
)

PreferenceType = Literal[
    "item_comment_created",
    "comment_reply_created",
    "mention_created",
    "email_delivery",
]


class NotificationPreferencesResponse(BaseModel):
    item_comment_created: bool
    comment_reply_created: bool
    mention_created: bool
    email_delivery_enabled: bool


class NotificationPreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool


def _response(settings: NotificationPreferenceSettings) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        item_comment_created=settings.item_comment_created,
        comment_reply_created=settings.comment_reply_created,
        mention_created=settings.mention_created,
        email_delivery_enabled=settings.email_delivery_enabled,
    )


@router.get("", response_model=NotificationPreferencesResponse)
async def get_preferences(
    auth: CurrentAuth,
    session: DBSession,
) -> NotificationPreferencesResponse:
    return _response(await get_notification_preferences(session, user_id=auth.user.id))


@router.put("/{notification_type}", response_model=NotificationPreferencesResponse)
async def put_preference(
    notification_type: Annotated[PreferenceType, Path()],
    body: NotificationPreferenceUpdate,
    auth: UnsafeAuth,
    session: DBSession,
) -> NotificationPreferencesResponse:
    async with session.begin():
        if notification_type == "email_delivery":
            settings = await set_notification_email_preference(
                session,
                user_id=auth.user.id,
                enabled=body.enabled,
            )
        else:
            settings = await set_notification_preference(
                session,
                user_id=auth.user.id,
                notification_type=NotificationType(notification_type),
                enabled=body.enabled,
            )
    return _response(settings)
