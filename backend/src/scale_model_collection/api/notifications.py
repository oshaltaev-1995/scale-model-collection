"""Authenticated private notification inbox API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, status
from pydantic import BaseModel, Field

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, auth_error
from scale_model_collection.notifications import (
    NotificationEntry,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    unread_notification_count,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


class NotificationActorResponse(BaseModel):
    handle: str
    display_name: str


class NotificationSourceResponse(BaseModel):
    item_name: str | None
    post_id: UUID | None
    route: str


class AvailableNotificationResponse(BaseModel):
    kind: Literal["notification"] = "notification"
    id: UUID
    notification_type: Literal[
        "item_comment_created",
        "comment_reply_created",
        "mention_created",
        "community_post_comment_created",
        "community_comment_reply_created",
    ]
    actor: NotificationActorResponse
    source: NotificationSourceResponse
    created_at: datetime
    read_at: datetime | None
    is_read: bool


class UnavailableNotificationResponse(BaseModel):
    kind: Literal["unavailable"] = "unavailable"
    id: UUID
    created_at: datetime
    read_at: datetime | None
    is_read: bool


NotificationResponse = Annotated[
    AvailableNotificationResponse | UnavailableNotificationResponse,
    Field(discriminator="kind"),
]


class NotificationPageResponse(BaseModel):
    notifications: list[NotificationResponse]
    page: int
    page_size: int
    total: int


class UnreadCountResponse(BaseModel):
    unread_count: int


class MarkReadResponse(BaseModel):
    notification_id: UUID
    is_read: Literal[True] = True
    read_at: datetime


class MarkAllReadResponse(BaseModel):
    marked_read: int
    unread_count: Literal[0] = 0


def _response(entry: NotificationEntry) -> NotificationResponse:
    notification = entry.notification
    if (
        not entry.available
        or entry.actor is None
        or (entry.post is None and (entry.item is None or entry.item_owner_profile is None))
    ):
        return UnavailableNotificationResponse(
            id=notification.id,
            created_at=notification.created_at,
            read_at=notification.read_at,
            is_read=notification.read_at is not None,
        )
    if entry.post is not None:
        source = NotificationSourceResponse(
            item_name=None,
            post_id=entry.post.id,
            route=f"/community/posts/{entry.post.id}#discussion",
        )
    else:
        if entry.item is None or entry.item_owner_profile is None:
            raise RuntimeError("available notification source is incomplete")
        source = NotificationSourceResponse(
            item_name=entry.item.name,
            post_id=None,
            route=f"/u/{entry.item_owner_profile.handle}/items/{entry.item.id}",
        )
    return AvailableNotificationResponse(
        id=notification.id,
        notification_type=notification.notification_type,
        actor=NotificationActorResponse(
            handle=entry.actor.handle,
            display_name=entry.actor.display_name,
        ),
        source=source,
        created_at=notification.created_at,
        read_at=notification.read_at,
        is_read=notification.read_at is not None,
    )


@router.get("", response_model=NotificationPageResponse)
async def get_notifications(
    auth: CurrentAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> NotificationPageResponse:
    result = await list_notifications(
        session,
        recipient_user_id=auth.user.id,
        page=page,
        page_size=page_size,
    )
    return NotificationPageResponse(
        notifications=[_response(entry) for entry in result.entries],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def get_notification_unread_count(
    auth: CurrentAuth,
    session: DBSession,
) -> UnreadCountResponse:
    return UnreadCountResponse(
        unread_count=await unread_notification_count(session, recipient_user_id=auth.user.id)
    )


@router.put("/read-all", response_model=MarkAllReadResponse)
async def put_all_notifications_read(
    auth: UnsafeAuth,
    session: DBSession,
) -> MarkAllReadResponse:
    async with session.begin():
        marked = await mark_all_notifications_read(session, recipient_user_id=auth.user.id)
    return MarkAllReadResponse(marked_read=marked)


@router.put("/{notification_id}/read", response_model=MarkReadResponse)
async def put_notification_read(
    notification_id: Annotated[UUID, Path()],
    auth: UnsafeAuth,
    session: DBSession,
) -> MarkReadResponse:
    async with session.begin():
        notification = await mark_notification_read(
            session,
            recipient_user_id=auth.user.id,
            notification_id=notification_id,
        )
    if notification is None:
        raise auth_error("NOTIFICATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if notification.read_at is None:
        raise RuntimeError("notification read timestamp was not persisted")
    return MarkReadResponse(
        notification_id=notification.id,
        read_at=notification.read_at,
    )
