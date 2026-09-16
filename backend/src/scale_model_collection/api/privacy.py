"""Owner-only P4.2 visibility preferences and effective-policy inspection."""

from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    PublicProfile,
    ResourceVisibility,
    User,
)
from scale_model_collection.privacy import (
    VisibilityDecision,
    collection_visibility,
    item_visibility,
    wishlist_visibility,
)

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])

VisibilityValue = Literal["private", "public"]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VisibilityUpdate(StrictRequest):
    visibility: VisibilityValue
    expected_updated_at: datetime


class VisibilityResponse(BaseModel):
    visibility: VisibilityValue
    effectively_public: bool
    reason: Literal[
        "resource_private",
        "profile_missing",
        "profile_inactive",
        "account_inactive",
        "resource_archived",
        "resource_deleted",
        "public_eligible",
    ]
    updated_at: datetime


def _response(decision: VisibilityDecision, updated_at: datetime) -> VisibilityResponse:
    return VisibilityResponse(
        visibility=cast(VisibilityValue, decision.stored_visibility),
        effectively_public=decision.effectively_public,
        reason=decision.reason,
        updated_at=updated_at,
    )


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


async def _profile(session: DBSession, owner_user_id: UUID) -> PublicProfile | None:
    return cast(
        PublicProfile | None,
        await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_user_id)
        ),
    )


async def _collection(
    session: DBSession, owner_user_id: UUID, collection_id: UUID, *, lock: bool = False
) -> Collection:
    statement = select(Collection).where(
        Collection.id == collection_id, Collection.owner_user_id == owner_user_id
    )
    if lock:
        statement = statement.with_for_update()
    row = cast(Collection | None, await session.scalar(statement))
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


async def _item(
    session: DBSession, owner_user_id: UUID, item_id: UUID, *, lock: bool = False
) -> CollectionItem:
    statement = select(CollectionItem).where(
        CollectionItem.id == item_id,
        CollectionItem.owner_user_id == owner_user_id,
        CollectionItem.deleted_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    row = cast(CollectionItem | None, await session.scalar(statement))
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


def _stale(actual: datetime, expected: datetime) -> None:
    if actual != expected:
        raise auth_error("VISIBILITY_STALE", status.HTTP_409_CONFLICT)


@router.get("/collections/{collection_id}", response_model=VisibilityResponse)
async def get_collection_visibility(
    collection_id: UUID, auth: CurrentAuth, session: DBSession
) -> VisibilityResponse:
    row = await _collection(session, auth.user.id, collection_id)
    return _response(
        collection_visibility(row, owner=auth.user, profile=await _profile(session, auth.user.id)),
        row.updated_at,
    )


@router.put("/collections/{collection_id}", response_model=VisibilityResponse)
async def set_collection_visibility(
    collection_id: UUID,
    payload: VisibilityUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> VisibilityResponse:
    async with session.begin():
        row = await _collection(session, auth.user.id, collection_id, lock=True)
        _stale(row.updated_at, payload.expected_updated_at)
        row.visibility = ResourceVisibility(payload.visibility)
        await session.flush()
        audit(
            session,
            action="collection.visibility_changed",
            target_user_id=auth.user.id,
            resource_type="collection",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        profile = await _profile(session, auth.user.id)
    return _response(collection_visibility(row, owner=auth.user, profile=profile), row.updated_at)


@router.get("/items/{item_id}", response_model=VisibilityResponse)
async def get_item_visibility(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> VisibilityResponse:
    row = await _item(session, auth.user.id, item_id)
    return _response(
        item_visibility(row, owner=auth.user, profile=await _profile(session, auth.user.id)),
        row.updated_at,
    )


@router.put("/items/{item_id}", response_model=VisibilityResponse)
async def set_item_visibility(
    item_id: UUID,
    payload: VisibilityUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> VisibilityResponse:
    async with session.begin():
        row = await _item(session, auth.user.id, item_id, lock=True)
        _stale(row.updated_at, payload.expected_updated_at)
        row.visibility = ResourceVisibility(payload.visibility)
        await session.flush()
        audit(
            session,
            action="item.visibility_changed",
            target_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        profile = await _profile(session, auth.user.id)
    return _response(item_visibility(row, owner=auth.user, profile=profile), row.updated_at)


@router.get("/wishlist", response_model=VisibilityResponse)
async def get_wishlist_visibility(auth: CurrentAuth, session: DBSession) -> VisibilityResponse:
    return _response(
        wishlist_visibility(auth.user, profile=await _profile(session, auth.user.id)),
        auth.user.updated_at,
    )


@router.put("/wishlist", response_model=VisibilityResponse)
async def set_wishlist_visibility(
    payload: VisibilityUpdate, request: Request, auth: UnsafeAuth, session: DBSession
) -> VisibilityResponse:
    async with session.begin():
        owner = cast(
            User,
            await session.scalar(select(User).where(User.id == auth.user.id).with_for_update()),
        )
        _stale(owner.updated_at, payload.expected_updated_at)
        owner.wishlist_visibility = ResourceVisibility(payload.visibility)
        await session.flush()
        audit(
            session,
            action="wishlist.visibility_changed",
            target_user_id=auth.user.id,
            resource_type="wishlist",
            resource_id=None,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        profile = await _profile(session, auth.user.id)
    return _response(wishlist_visibility(owner, profile=profile), owner.updated_at)
