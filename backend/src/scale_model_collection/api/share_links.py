"""P4.4 owner-managed bearer links and privacy-safe anonymous projections."""

import re
from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.closed_alpha_auth import require_community_profile
from scale_model_collection.api.public_collection_views import (
    PublicCollectionSummary,
    PublicOwnerSummary,
    SafeCollectionItemProjection,
    _catalogue_for,
    _catalogue_projections,
    safe_item_projection,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    PublicProfile,
    PublicProfileStatus,
    ShareLink,
    User,
    UserStatus,
)
from scale_model_collection.privacy import collection_visibility
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.security import generate_token, token_digest, utcnow
from scale_model_collection.storage import ObjectStorage

owner_router = APIRouter(prefix="/api/v1/share-links", tags=["share-links"])
public_router = APIRouter(prefix="/api/v1/shared", tags=["shared-resources"])

TargetPath = Literal["collections", "items"]
TargetType = Literal["collection", "item"]
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ShareLinkMutation(StrictRequest):
    expected_updated_at: datetime


class ShareLinkState(BaseModel):
    target_type: TargetType
    active: bool
    token_hint: str | None
    created_at: datetime | None
    updated_at: datetime | None


class ShareLinkCreated(ShareLinkState):
    share_path: str


class SharedCollectionProjection(BaseModel):
    name: str
    description: str | None
    items: list[SafeCollectionItemProjection]
    page: int
    page_size: int
    total: int


class SharedItemProjection(SafeCollectionItemProjection):
    collection: PublicCollectionSummary | None


class SharedResourceResponse(BaseModel):
    target_type: TargetType
    owner: PublicOwnerSummary | None
    collection: SharedCollectionProjection | None
    item: SharedItemProjection | None


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _not_found() -> Exception:
    return auth_error("SHARED_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)


def _target_type(path: TargetPath) -> TargetType:
    return "collection" if path == "collections" else "item"


async def _owned_target(
    session: DBSession,
    *,
    owner_user_id: UUID,
    target_path: TargetPath,
    target_id: UUID,
    lock: bool = False,
) -> Collection | CollectionItem:
    model = Collection if target_path == "collections" else CollectionItem
    statement = select(model).where(model.id == target_id, model.owner_user_id == owner_user_id)
    if lock:
        statement = statement.with_for_update()
    target = await session.scalar(statement)
    if target is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return cast(Collection | CollectionItem, target)


def _target_available(target: Collection | CollectionItem) -> bool:
    if target.archived_at is not None:
        return False
    return not isinstance(target, CollectionItem) or target.deleted_at is None


def _link_predicate(target_path: TargetPath, target_id: UUID) -> ColumnElement[bool]:
    if target_path == "collections":
        return ShareLink.collection_id == target_id
    return ShareLink.collection_item_id == target_id


async def _active_link(
    session: DBSession,
    *,
    owner_user_id: UUID,
    target_path: TargetPath,
    target_id: UUID,
    lock: bool = False,
) -> ShareLink | None:
    statement = select(ShareLink).where(
        ShareLink.owner_user_id == owner_user_id,
        _link_predicate(target_path, target_id),
        ShareLink.revoked_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    return cast(ShareLink | None, await session.scalar(statement))


def _state(target_path: TargetPath, link: ShareLink | None) -> ShareLinkState:
    return ShareLinkState(
        target_type=_target_type(target_path),
        active=link is not None,
        token_hint=link.token_hint if link else None,
        created_at=link.created_at if link else None,
        updated_at=link.updated_at if link else None,
    )


def _new_link(
    *, owner_user_id: UUID, target_path: TargetPath, target_id: UUID
) -> tuple[ShareLink, str]:
    raw = generate_token()
    link = ShareLink(
        owner_user_id=owner_user_id,
        collection_id=target_id if target_path == "collections" else None,
        collection_item_id=target_id if target_path == "items" else None,
        token_hash=token_digest(raw),
        token_hint=raw[-8:],
    )
    return link, raw


def _created(target_path: TargetPath, link: ShareLink, raw: str) -> ShareLinkCreated:
    return ShareLinkCreated(
        **_state(target_path, link).model_dump(),
        share_path=f"/s/{raw}",
    )


def _stale(link: ShareLink, expected: datetime) -> None:
    if link.updated_at != expected:
        raise auth_error("SHARE_LINK_STALE", status.HTTP_409_CONFLICT)


@owner_router.get("/{target_path}/{target_id}", response_model=ShareLinkState)
async def get_share_link_state(
    target_path: TargetPath,
    target_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
) -> ShareLinkState:
    await _owned_target(
        session,
        owner_user_id=auth.user.id,
        target_path=target_path,
        target_id=target_id,
    )
    link = await _active_link(
        session,
        owner_user_id=auth.user.id,
        target_path=target_path,
        target_id=target_id,
    )
    return _state(target_path, link)


@owner_router.post(
    "/{target_path}/{target_id}",
    response_model=ShareLinkCreated,
    dependencies=[Depends(require_community_profile)],
    status_code=status.HTTP_201_CREATED,
)
async def create_share_link(
    target_path: TargetPath,
    target_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ShareLinkCreated:
    async with session.begin():
        target = await _owned_target(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
            lock=True,
        )
        if not _target_available(target):
            raise auth_error("SHARE_TARGET_UNAVAILABLE", status.HTTP_409_CONFLICT)
        if await _active_link(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
        ):
            raise auth_error("SHARE_LINK_ACTIVE", status.HTTP_409_CONFLICT)
        link, raw = _new_link(
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
        )
        session.add(link)
        await session.flush()
        audit(
            session,
            action="share_link.created",
            target_user_id=auth.user.id,
            resource_type="share_link",
            resource_id=link.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
            metadata={"target_type": _target_type(target_path)},
        )
    return _created(target_path, link, raw)


@owner_router.post(
    "/{target_path}/{target_id}/revoke",
    response_model=ShareLinkState,
)
async def revoke_share_link(
    target_path: TargetPath,
    target_id: UUID,
    payload: ShareLinkMutation,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ShareLinkState:
    async with session.begin():
        await _owned_target(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
            lock=True,
        )
        link = await _active_link(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
            lock=True,
        )
        if link is None:
            raise auth_error("SHARE_LINK_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        _stale(link, payload.expected_updated_at)
        link.revoked_at = utcnow()
        await session.flush()
        audit(
            session,
            action="share_link.revoked",
            target_user_id=auth.user.id,
            resource_type="share_link",
            resource_id=link.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
            metadata={"target_type": _target_type(target_path)},
        )
    return _state(target_path, None)


@owner_router.post(
    "/{target_path}/{target_id}/regenerate",
    response_model=ShareLinkCreated,
    dependencies=[Depends(require_community_profile)],
)
async def regenerate_share_link(
    target_path: TargetPath,
    target_id: UUID,
    payload: ShareLinkMutation,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ShareLinkCreated:
    async with session.begin():
        target = await _owned_target(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
            lock=True,
        )
        if not _target_available(target):
            raise auth_error("SHARE_TARGET_UNAVAILABLE", status.HTTP_409_CONFLICT)
        previous = await _active_link(
            session,
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
            lock=True,
        )
        if previous is None:
            raise auth_error("SHARE_LINK_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        _stale(previous, payload.expected_updated_at)
        previous.revoked_at = utcnow()
        await session.flush()
        link, raw = _new_link(
            owner_user_id=auth.user.id,
            target_path=target_path,
            target_id=target_id,
        )
        session.add(link)
        await session.flush()
        audit(
            session,
            action="share_link.regenerated",
            target_user_id=auth.user.id,
            resource_type="share_link",
            resource_id=link.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
            metadata={
                "target_type": _target_type(target_path),
                "replaced_link_id": str(previous.id),
            },
        )
    return _created(target_path, link, raw)


async def _optional_public_owner(
    session: DBSession, owner_user_id: UUID
) -> tuple[PublicProfile | None, PublicOwnerSummary | None]:
    profile = cast(
        PublicProfile | None,
        await session.scalar(
            select(PublicProfile).where(
                PublicProfile.owner_user_id == owner_user_id,
                PublicProfile.status == PublicProfileStatus.ACTIVE,
                current_public_profile_consent_predicate(PublicProfile),
            )
        ),
    )
    if profile is None:
        return None, None
    return profile, PublicOwnerSummary(handle=profile.handle, display_name=profile.display_name)


@public_router.get("/{token}", response_model=SharedResourceResponse)
async def get_shared_resource(
    request: Request,
    session: DBSession,
    storage: Storage,
    token: Annotated[str, Path(min_length=1, max_length=128)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=48)] = 24,
) -> SharedResourceResponse:
    if not TOKEN_PATTERN.fullmatch(token):
        raise _not_found()
    row = (
        await session.execute(
            select(ShareLink, User)
            .join(User, User.id == ShareLink.owner_user_id)
            .where(ShareLink.token_hash == token_digest(token), ShareLink.revoked_at.is_(None))
        )
    ).one_or_none()
    if row is None:
        raise _not_found()
    link, owner = row
    if owner.status != UserStatus.ACTIVE or owner.deleted_at is not None:
        raise _not_found()
    profile, owner_summary = await _optional_public_owner(session, owner.id)

    if link.collection_id is not None:
        collection = await session.scalar(
            select(Collection).where(
                Collection.id == link.collection_id,
                Collection.owner_user_id == owner.id,
            )
        )
        if collection is None or collection.archived_at is not None:
            raise _not_found()
        predicates = (
            CollectionItem.collection_id == collection.id,
            CollectionItem.owner_user_id == owner.id,
            CollectionItem.archived_at.is_(None),
            CollectionItem.deleted_at.is_(None),
        )
        total = int(
            (
                await session.scalar(
                    select(func.count()).select_from(CollectionItem).where(*predicates)
                )
            )
            or 0
        )
        items = list(
            await session.scalars(
                select(CollectionItem)
                .where(*predicates)
                .order_by(func.lower(CollectionItem.name), CollectionItem.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        catalogue = await _catalogue_projections(request, session, storage, items)
        return SharedResourceResponse(
            target_type="collection",
            owner=owner_summary,
            collection=SharedCollectionProjection(
                name=collection.name,
                description=collection.description,
                items=[
                    safe_item_projection(item, _catalogue_for(item, catalogue)) for item in items
                ],
                page=page,
                page_size=page_size,
                total=total,
            ),
            item=None,
        )

    if link.collection_item_id is None:
        raise _not_found()
    item = await session.scalar(
        select(CollectionItem).where(
            CollectionItem.id == link.collection_item_id,
            CollectionItem.owner_user_id == owner.id,
        )
    )
    if item is None or item.archived_at is not None or item.deleted_at is not None:
        raise _not_found()
    parent = await session.get(Collection, item.collection_id)
    public_parent = (
        parent
        if profile is not None
        and parent is not None
        and collection_visibility(parent, owner=owner, profile=profile).effectively_public
        else None
    )
    catalogue = await _catalogue_projections(request, session, storage, [item])
    projection = safe_item_projection(item, _catalogue_for(item, catalogue))
    return SharedResourceResponse(
        target_type="item",
        owner=owner_summary,
        collection=None,
        item=SharedItemProjection(
            **projection.model_dump(),
            collection=(
                PublicCollectionSummary(slug=public_parent.slug, name=public_parent.name)
                if public_parent
                else None
            ),
        ),
    )
