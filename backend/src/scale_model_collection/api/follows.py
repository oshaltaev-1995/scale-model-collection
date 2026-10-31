"""Private one-way Follow and owner-only incoming relationship management."""

import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.follows import (
    FollowTargetUnavailableError,
    SelfFollowError,
    follow_profile,
    list_following,
    list_incoming_follows,
    remove_follow_relationship,
    remove_incoming_follow_relationship,
    unfollow_profile,
    viewer_follow_state,
)
from scale_model_collection.public_profiles import PUBLIC_PROFILE_HANDLE_MAX_LENGTH

router = APIRouter(prefix="/api/v1/follows", tags=["follows"])


class FollowStateResponse(BaseModel):
    is_following: bool
    may_follow: bool
    reason: Literal["available", "self", "unavailable"]


class FollowedProfileSummary(BaseModel):
    handle: str
    display_name: str
    bio: str | None
    location: str | None


class FollowingEntryResponse(BaseModel):
    relationship_id: UUID
    followed_at: datetime
    available: bool
    profile: FollowedProfileSummary | None


class FollowingPageResponse(BaseModel):
    items: list[FollowingEntryResponse]
    page: int
    page_size: int
    total: int


class IncomingFollowerSummary(BaseModel):
    handle: str
    display_name: str
    profile_path: str


class IncomingFollowerEntryResponse(BaseModel):
    relationship_id: UUID
    followed_at: datetime
    available: bool
    profile: IncomingFollowerSummary | None


class IncomingFollowersPageResponse(BaseModel):
    items: list[IncomingFollowerEntryResponse]
    total: int
    next_cursor: str | None


INCOMING_DEFAULT_PAGE_SIZE = 24
INCOMING_MAX_PAGE_SIZE = 48
INCOMING_MAX_CURSOR_LENGTH = 512
_INCOMING_CURSOR_VERSION = 1


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _target_unavailable() -> Exception:
    return auth_error("FOLLOW_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)


def _state(
    *, following: bool, self_profile: bool = False, unavailable: bool = False
) -> FollowStateResponse:
    return FollowStateResponse(
        is_following=following,
        may_follow=not self_profile and not unavailable,
        reason="self" if self_profile else "unavailable" if unavailable else "available",
    )


def _incoming_cursor_error() -> Exception:
    return auth_error("FOLLOWERS_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)


def _encode_incoming_cursor(*, followed_at: datetime, relationship_id: UUID) -> str:
    payload = json.dumps(
        {
            "v": _INCOMING_CURSOR_VERSION,
            "kind": "incoming_followers",
            "at": followed_at.isoformat(),
            "id": str(relationship_id),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_incoming_cursor(value: str) -> tuple[datetime, UUID]:
    if not value or len(value) > INCOMING_MAX_CURSOR_LENGTH:
        raise _incoming_cursor_error()
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        payload = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(payload, dict)
            or set(payload) != {"v", "kind", "at", "id"}
            or type(payload.get("v")) is not int
            or payload["v"] != _INCOMING_CURSOR_VERSION
            or payload.get("kind") != "incoming_followers"
            or not isinstance(payload.get("at"), str)
            or not isinstance(payload.get("id"), str)
        ):
            raise ValueError
        followed_at = datetime.fromisoformat(payload["at"])
        if followed_at.tzinfo is None:
            raise ValueError
        relationship_id = UUID(payload["id"])
    except (
        binascii.Error,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        json.JSONDecodeError,
    ) as error:
        raise _incoming_cursor_error() from error
    return followed_at, relationship_id


@router.get("", response_model=FollowingPageResponse)
async def get_following(
    auth: CurrentAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=48)] = 24,
) -> FollowingPageResponse:
    result = await list_following(
        session,
        follower_user_id=auth.user.id,
        page=page,
        page_size=page_size,
    )
    return FollowingPageResponse(
        items=[
            FollowingEntryResponse(
                relationship_id=entry.follow.id,
                followed_at=entry.follow.created_at,
                available=entry.profile is not None,
                profile=(
                    FollowedProfileSummary(
                        handle=entry.profile.handle,
                        display_name=entry.profile.display_name,
                        bio=entry.profile.bio,
                        location=entry.profile.location,
                    )
                    if entry.profile is not None
                    else None
                ),
            )
            for entry in result.entries
        ],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@router.get("/incoming", response_model=IncomingFollowersPageResponse)
async def get_incoming_followers(
    auth: CurrentAuth,
    session: DBSession,
    cursor: Annotated[str | None, Query(max_length=INCOMING_MAX_CURSOR_LENGTH)] = None,
    page_size: Annotated[int, Query(ge=1, le=INCOMING_MAX_PAGE_SIZE)] = INCOMING_DEFAULT_PAGE_SIZE,
) -> IncomingFollowersPageResponse:
    before_at, before_id = _decode_incoming_cursor(cursor) if cursor is not None else (None, None)
    result = await list_incoming_follows(
        session,
        target_owner_user_id=auth.user.id,
        limit=page_size,
        before_created_at=before_at,
        before_id=before_id,
    )
    next_cursor = None
    if result.has_more and result.entries:
        boundary = result.entries[-1].follow
        next_cursor = _encode_incoming_cursor(
            followed_at=boundary.created_at,
            relationship_id=boundary.id,
        )
    return IncomingFollowersPageResponse(
        items=[
            IncomingFollowerEntryResponse(
                relationship_id=entry.follow.id,
                followed_at=entry.follow.created_at,
                available=entry.profile is not None,
                profile=(
                    IncomingFollowerSummary(
                        handle=entry.profile.handle,
                        display_name=entry.profile.display_name,
                        profile_path=f"/u/{entry.profile.handle}",
                    )
                    if entry.profile is not None
                    else None
                ),
            )
            for entry in result.entries
        ],
        total=result.total,
        next_cursor=next_cursor,
    )


@router.get("/profiles/{handle}/state", response_model=FollowStateResponse)
async def get_follow_state(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    auth: CurrentAuth,
    session: DBSession,
) -> FollowStateResponse:
    try:
        state = await viewer_follow_state(session, viewer_user_id=auth.user.id, handle=handle)
    except FollowTargetUnavailableError as error:
        raise _target_unavailable() from error
    return _state(
        following=state.is_following,
        self_profile=state.self_profile,
        unavailable=state.blocked,
    )


@router.post("/profiles/{handle}", response_model=FollowStateResponse)
async def create_follow(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> FollowStateResponse:
    try:
        async with session.begin():
            result = await follow_profile(session, follower_user_id=auth.user.id, handle=handle)
            if result.created:
                audit(
                    session,
                    action="public_profile_follow.created",
                    target_user_id=result.target_owner_id,
                    resource_type="public_profile_follow",
                    resource_id=result.follow.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                )
    except FollowTargetUnavailableError as error:
        raise _target_unavailable() from error
    except SelfFollowError as error:
        raise auth_error("FOLLOW_SELF_FORBIDDEN", status.HTTP_409_CONFLICT) from error
    return _state(following=True)


@router.delete("/profiles/{handle}", response_model=FollowStateResponse)
async def delete_follow_by_handle(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> FollowStateResponse:
    try:
        async with session.begin():
            follow, target_owner_id = await unfollow_profile(
                session, follower_user_id=auth.user.id, handle=handle
            )
            if follow is not None and target_owner_id is not None:
                audit(
                    session,
                    action="public_profile_follow.removed",
                    target_user_id=target_owner_id,
                    resource_type="public_profile_follow",
                    resource_id=follow.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                )
    except FollowTargetUnavailableError as error:
        raise _target_unavailable() from error
    return _state(following=False)


@router.delete("/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_follow_relationship(
    relationship_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        follow, target_owner_id = await remove_follow_relationship(
            session,
            follower_user_id=auth.user.id,
            follow_id=relationship_id,
        )
        if follow is not None and target_owner_id is not None:
            audit(
                session,
                action="public_profile_follow.removed",
                target_user_id=target_owner_id,
                resource_type="public_profile_follow",
                resource_id=follow.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )


@router.delete("/incoming/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_incoming_follow_relationship(
    relationship_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        follow = await remove_incoming_follow_relationship(
            session,
            target_owner_user_id=auth.user.id,
            follow_id=relationship_id,
        )
        if follow is not None:
            audit(
                session,
                action="public_profile_follow.removed_by_target",
                target_user_id=follow.follower_user_id,
                resource_type="public_profile_follow",
                resource_id=follow.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
