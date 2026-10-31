"""P5.5 authenticated private Saved-content API."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Path, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select

from scale_model_collection.api.community_posts import PostResponse, _project_posts, _write_error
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
from scale_model_collection.community_abuse import (
    CommunityPostingRestrictedError,
    CommunityRateLimitedError,
)
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    ResourceVisibility,
    SavedPublicContent,
)
from scale_model_collection.privacy import collection_visibility
from scale_model_collection.public_profiles import PUBLIC_PROFILE_HANDLE_MAX_LENGTH
from scale_model_collection.saved_content import (
    SavedEntry,
    SavedState,
    SavedTargetUnavailableError,
    SelfSaveError,
    collection_saved_state,
    item_saved_state,
    list_saved,
    remove_saved,
    save_collection,
    save_item,
    saved_entries_for_relationships,
)
from scale_model_collection.saved_posts import (
    readable_saved_post_contexts,
    remove_saved_post,
    saved_post_contexts,
)
from scale_model_collection.unified_saved import (
    UnifiedSavedCursorError,
    UnifiedSavedFilter,
    UnifiedSavedSource,
    UnifiedSavedTargetKind,
    list_unified_saved,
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


class UnifiedSavedEntryResponse(BaseModel):
    source: UnifiedSavedSource
    saved_id: UUID
    saved_at: datetime
    target_kind: UnifiedSavedTargetKind
    available: bool
    can_remove: Literal[True] = True
    owner: PublicOwnerSummary | None = None
    collection: SavedCollectionResponse | None = None
    item: SavedItemResponse | None = None
    post: PostResponse | None = None


class UnifiedSavedPageResponse(BaseModel):
    items: list[UnifiedSavedEntryResponse]
    next_cursor: str | None
    total: int
    kind: UnifiedSavedFilter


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


async def _public_entry_responses(
    request: Request,
    session: DBSession,
    storage: Storage,
    *,
    entries: list[SavedEntry],
) -> dict[UUID, SavedEntryResponse]:
    available_items = [entry.item for entry in entries if entry.item is not None]
    catalogue = await _catalogue_projections(request, session, storage, available_items)
    available_collections = [entry.collection for entry in entries if entry.collection is not None]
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
    responses: dict[UUID, SavedEntryResponse] = {}
    for entry in entries:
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
        responses[relationship.id] = SavedEntryResponse(
            saved_id=relationship.id,
            saved_at=relationship.created_at,
            target_kind=target_kind,
            available=entry.available,
            owner=owner_summary,
            collection=collection_response,
            item=item_response,
        )
    return responses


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
    responses = await _public_entry_responses(request, session, storage, entries=result.entries)
    return SavedPageResponse(
        items=[responses[entry.relationship.id] for entry in result.entries],
        page=page,
        page_size=page_size,
        total=result.total,
    )


@router.get("/unified", response_model=UnifiedSavedPageResponse)
async def get_unified_saved_content(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    kind: Annotated[str, Query(max_length=16)] = "all",
    cursor: Annotated[str | None, Query(max_length=768)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 24,
) -> UnifiedSavedPageResponse:
    if kind not in {"all", "items", "collections", "posts"}:
        raise auth_error("SAVED_FILTER_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    applied_kind = cast(UnifiedSavedFilter, kind)
    try:
        page = await list_unified_saved(
            session,
            user_id=auth.user.id,
            kind=applied_kind,
            cursor=cursor,
            limit=limit,
        )
        public_ids = [row.saved_id for row in page.relationships if row.source == "public_content"]
        public_relationships = (
            list(
                await session.scalars(
                    select(SavedPublicContent).where(
                        SavedPublicContent.user_id == auth.user.id,
                        SavedPublicContent.id.in_(public_ids),
                    )
                )
            )
            if public_ids
            else []
        )
        public_entries = await saved_entries_for_relationships(
            session, relationships=public_relationships
        )
        public_responses = await _public_entry_responses(
            request, session, storage, entries=public_entries
        )

        post_rows = [row for row in page.relationships if row.source == "post"]
        projected_posts: dict[UUID, PostResponse] = {}
        if post_rows and request.app.state.settings.community_network_enabled:
            contexts_by_id = await saved_post_contexts(
                session,
                post_ids=[row.target_id for row in post_rows],
            )
            readable_contexts = await readable_saved_post_contexts(
                session,
                viewer_user_id=auth.user.id,
                contexts=[
                    contexts_by_id[row.target_id]
                    for row in post_rows
                    if row.target_id in contexts_by_id
                ],
            )
            projections = await _project_posts(
                request, session, storage, readable_contexts, auth.user.id
            )
            projected_posts = {
                context[0].id: projection
                for context, projection in zip(readable_contexts, projections, strict=True)
            }

        items: list[UnifiedSavedEntryResponse] = []
        for row in page.relationships:
            if row.source == "public_content":
                public_projection = public_responses.get(row.saved_id)
                items.append(
                    UnifiedSavedEntryResponse(
                        source=row.source,
                        saved_id=row.saved_id,
                        saved_at=row.saved_at,
                        target_kind=row.target_kind,
                        available=(
                            public_projection.available if public_projection is not None else False
                        ),
                        owner=public_projection.owner if public_projection is not None else None,
                        collection=(
                            public_projection.collection if public_projection is not None else None
                        ),
                        item=public_projection.item if public_projection is not None else None,
                    )
                )
            else:
                post_projection = projected_posts.get(row.target_id)
                items.append(
                    UnifiedSavedEntryResponse(
                        source=row.source,
                        saved_id=row.saved_id,
                        saved_at=row.saved_at,
                        target_kind=row.target_kind,
                        available=post_projection is not None,
                        post=post_projection,
                    )
                )
        return UnifiedSavedPageResponse(
            items=items,
            next_cursor=page.next_cursor,
            total=page.total,
            kind=applied_kind,
        )
    except UnifiedSavedCursorError as error:
        raise auth_error("SAVED_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT) from error
    except HTTPException:
        raise
    except Exception as error:
        request.app.state.logger.exception(
            "unified Saved projection failed",
            extra={"event": "unified_saved_read_failed"},
        )
        raise auth_error("SAVED_READ_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from error


@router.delete("/unified/{source}/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_unified_saved_content(
    source: UnifiedSavedSource,
    saved_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    try:
        async with session.begin():
            if source == "public_content":
                await remove_saved(session, user_id=auth.user.id, saved_id=saved_id)
            else:
                await remove_saved_post(session, user_id=auth.user.id, saved_id=saved_id)
    except (CommunityPostingRestrictedError, CommunityRateLimitedError) as error:
        raise _write_error(error) from error


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_content(
    saved_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    async with session.begin():
        await remove_saved(session, user_id=auth.user.id, saved_id=saved_id)
