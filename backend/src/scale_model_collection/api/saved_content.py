"""P5.5 authenticated private Saved-content API."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select

from scale_model_collection.api.public_collection_views import (
    PublicCollectionItemProjection,
    PublicCollectionSummary,
    PublicOwnerSummary,
    Storage,
    _catalogue_for,
    _catalogue_projections,
    _item_projection,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, auth_error
from scale_model_collection.models import Collection, CollectionItem, ResourceVisibility
from scale_model_collection.privacy import collection_visibility
from scale_model_collection.public_profiles import PUBLIC_PROFILE_HANDLE_MAX_LENGTH
from scale_model_collection.saved_content import (
    SavedState,
    SavedTargetUnavailableError,
    SelfSaveError,
    collection_saved_state,
    item_saved_state,
    list_saved,
    remove_saved,
    save_collection,
    save_item,
)

router = APIRouter(prefix="/api/v1/saved", tags=["saved-content"])


class SavedStateResponse(BaseModel):
    can_save: bool
    viewer_saved: bool
    saved_id: UUID | None
    reason: Literal["available", "self"]


class SavedMutationResponse(BaseModel):
    saved_id: UUID
    target_kind: Literal["collection", "item"]
    viewer_saved: Literal[True] = True


class SavedCollectionResponse(BaseModel):
    slug: str
    name: str
    description: str | None
    public_item_count: int


class SavedItemResponse(PublicCollectionItemProjection):
    collection: PublicCollectionSummary | None


class SavedEntryResponse(BaseModel):
    saved_id: UUID
    saved_at: datetime
    target_kind: Literal["collection", "item"]
    available: bool
    owner: PublicOwnerSummary | None
    collection: SavedCollectionResponse | None
    item: SavedItemResponse | None


class SavedPageResponse(BaseModel):
    items: list[SavedEntryResponse]
    page: int
    page_size: int
    total: int


def _unavailable() -> Exception:
    return auth_error("SAVED_TARGET_UNAVAILABLE", status.HTTP_404_NOT_FOUND)


def _state_response(state: SavedState) -> SavedStateResponse:
    relationship = state.relationship
    self_target = state.self_target
    return SavedStateResponse(
        can_save=not self_target,
        viewer_saved=relationship is not None,
        saved_id=relationship.id if relationship is not None else None,
        reason="self" if self_target else "available",
    )


@router.get(
    "/collections/{handle}/{collection_slug}/state",
    response_model=SavedStateResponse,
)
async def get_collection_saved_state(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    collection_slug: Annotated[str, Path(min_length=1, max_length=160)],
    auth: CurrentAuth,
    session: DBSession,
) -> SavedStateResponse:
    try:
        state = await collection_saved_state(
            session,
            user_id=auth.user.id,
            handle=handle,
            slug=collection_slug,
        )
    except SavedTargetUnavailableError as error:
        raise _unavailable() from error
    return _state_response(state)


@router.get("/items/{handle}/{item_id}/state", response_model=SavedStateResponse)
async def get_item_saved_state(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    item_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
) -> SavedStateResponse:
    try:
        state = await item_saved_state(
            session,
            user_id=auth.user.id,
            handle=handle,
            item_id=item_id,
        )
    except SavedTargetUnavailableError as error:
        raise _unavailable() from error
    return _state_response(state)


@router.put(
    "/collections/{handle}/{collection_slug}",
    response_model=SavedMutationResponse,
)
async def save_public_collection(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    collection_slug: Annotated[str, Path(min_length=1, max_length=160)],
    auth: UnsafeAuth,
    session: DBSession,
) -> SavedMutationResponse:
    try:
        async with session.begin():
            relationship = await save_collection(
                session,
                user_id=auth.user.id,
                handle=handle,
                slug=collection_slug,
            )
    except SavedTargetUnavailableError as error:
        raise _unavailable() from error
    except SelfSaveError as error:
        raise auth_error("SAVED_SELF_FORBIDDEN", status.HTTP_409_CONFLICT) from error
    return SavedMutationResponse(saved_id=relationship.id, target_kind="collection")


@router.put("/items/{handle}/{item_id}", response_model=SavedMutationResponse)
async def save_public_item(
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    item_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> SavedMutationResponse:
    try:
        async with session.begin():
            relationship = await save_item(
                session,
                user_id=auth.user.id,
                handle=handle,
                item_id=item_id,
            )
    except SavedTargetUnavailableError as error:
        raise _unavailable() from error
    except SelfSaveError as error:
        raise auth_error("SAVED_SELF_FORBIDDEN", status.HTTP_409_CONFLICT) from error
    return SavedMutationResponse(saved_id=relationship.id, target_kind="item")


@router.get("", response_model=SavedPageResponse)
async def get_saved_content(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    kind: Annotated[Literal["all", "collection", "item"], Query()] = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=48)] = 24,
) -> SavedPageResponse:
    result = await list_saved(
        session,
        user_id=auth.user.id,
        kind=kind,
        page=page,
        page_size=page_size,
    )
    available_items = [entry.item for entry in result.entries if entry.item is not None]
    catalogue = await _catalogue_projections(request, session, storage, available_items)
    available_collections = [
        entry.collection for entry in result.entries if entry.collection is not None
    ]
    collection_ids = [collection.id for collection in available_collections]
    count_rows = (
        await session.execute(
            select(CollectionItem.collection_id, func.count(CollectionItem.id))
            .where(
                CollectionItem.collection_id.in_(collection_ids),
                CollectionItem.visibility == ResourceVisibility.PUBLIC,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            )
            .group_by(CollectionItem.collection_id)
        )
    ).all()
    public_item_counts = {collection_id: int(count) for collection_id, count in count_rows}
    parent_ids = [item.collection_id for item in available_items]
    parents = {
        parent.id: parent
        for parent in await session.scalars(select(Collection).where(Collection.id.in_(parent_ids)))
    }
    responses: list[SavedEntryResponse] = []
    for entry in result.entries:
        relationship = entry.relationship
        target_kind: Literal["collection", "item"] = (
            "collection" if relationship.collection_id is not None else "item"
        )
        owner_summary = (
            PublicOwnerSummary(
                handle=entry.profile.handle,
                display_name=entry.profile.display_name,
            )
            if entry.available and entry.profile is not None
            else None
        )
        collection_response = None
        if entry.collection is not None:
            collection_response = SavedCollectionResponse(
                slug=entry.collection.slug,
                name=entry.collection.name,
                description=entry.collection.description,
                public_item_count=public_item_counts.get(entry.collection.id, 0),
            )
        item_response = None
        if entry.item is not None:
            parent = parents.get(entry.item.collection_id)
            public_parent = (
                parent
                if parent is not None
                and entry.owner is not None
                and collection_visibility(
                    parent,
                    owner=entry.owner,
                    profile=entry.profile,
                ).effectively_public
                else None
            )
            item_response = SavedItemResponse(
                **_item_projection(
                    entry.item,
                    _catalogue_for(entry.item, catalogue),
                ).model_dump(),
                collection=(
                    PublicCollectionSummary(
                        slug=public_parent.slug,
                        name=public_parent.name,
                    )
                    if public_parent is not None
                    else None
                ),
            )
        responses.append(
            SavedEntryResponse(
                saved_id=relationship.id,
                saved_at=relationship.created_at,
                target_kind=target_kind,
                available=entry.available,
                owner=owner_summary,
                collection=collection_response,
                item=item_response,
            )
        )
    return SavedPageResponse(
        items=responses,
        page=page,
        page_size=page_size,
        total=result.total,
    )


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_content(
    saved_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        await remove_saved(session, user_id=auth.user.id, saved_id=saved_id)
