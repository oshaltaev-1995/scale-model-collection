"""Owner-only P4.2 visibility preferences and effective-policy inspection."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, func, or_, select

from scale_model_collection.activities import (
    record_collection_publication,
    record_item_publication,
    retire_collection_publications,
    retire_item_publications,
)
from scale_model_collection.api.closed_alpha_auth import (
    enforce_alpha_participant,
    require_community_profile,
)
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.api.exchange_offers import retire_listing
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    Media,
    MediaDerivative,
    PublicProfile,
    PublicShowcasePhoto,
    ResourceVisibility,
    ShareLink,
    User,
    UserStatus,
)
from scale_model_collection.privacy import (
    PublicAccessReason,
    VisibilityDecision,
    collection_visibility,
    item_visibility,
    public_identity_available,
    wishlist_visibility,
)
from scale_model_collection.public_profile_consent import public_profile_consent_is_current
from scale_model_collection.public_showcase import (
    SHOWCASE_CACHE_CONTROL,
    ShowcaseImageMode,
    ready_showcase_media,
    selected_showcase_media,
    showcase_derivative,
)
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])

VisibilityValue = Literal["private", "public"]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VisibilityUpdate(StrictRequest):
    visibility: VisibilityValue
    expected_updated_at: datetime


class CollectionVisibilityUpdate(VisibilityUpdate):
    image_mode: ShowcaseImageMode | None = None


VisibilityReason = Literal[
    "resource_private",
    "profile_missing",
    "profile_inactive",
    "account_inactive",
    "resource_archived",
    "resource_deleted",
    "public_eligible",
]


class VisibilityResponse(BaseModel):
    visibility: VisibilityValue
    effectively_public: bool
    reason: VisibilityReason
    updated_at: datetime


class CollectionShowcaseResponse(VisibilityResponse):
    image_mode: ShowcaseImageMode
    slug: str
    profile_handle: str | None
    public_item_count: int
    private_item_count: int
    selected_photo_item_count: int
    active_share_link_count: int


class PublicPhotosUpdate(StrictRequest):
    collection_id: UUID
    selected_media_ids: list[UUID] = Field(max_length=100)
    cover_media_id: UUID | None
    expected_updated_at: datetime

    @model_validator(mode="after")
    def validate_selection(self) -> PublicPhotosUpdate:
        selected = set(self.selected_media_ids)
        if len(selected) != len(self.selected_media_ids):
            raise ValueError("photos must be distinct")
        if (selected and self.cover_media_id not in selected) or (
            not selected and self.cover_media_id is not None
        ):
            raise ValueError("a public cover must be one of the selected photos")
        return self


class PublicPhotosResponse(BaseModel):
    collection_id: UUID
    image_mode: ShowcaseImageMode
    effectively_public: bool
    selected_media_ids: list[UUID]
    cover_media_id: UUID | None
    updated_at: datetime


class PrivacyProfileSummary(BaseModel):
    exists: bool
    status: Literal["active", "inactive"] | None
    handle: str | None
    display_name: str | None


class PrivacyCollectionSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    visibility: Literal["public"]
    effectively_public: bool
    reason: VisibilityReason
    updated_at: datetime
    archived_at: datetime | None
    public_item_count: int
    active_share_link: bool


class PrivacyItemSummary(BaseModel):
    id: UUID
    name: str
    visibility: Literal["public"]
    effectively_public: bool
    reason: VisibilityReason
    updated_at: datetime
    archived_at: datetime | None
    collection_id: UUID
    collection_name: str
    collection_visibility: VisibilityValue
    active_share_link: bool


class PrivacyShareLinkSummary(BaseModel):
    target_type: Literal["collection", "item"]
    target_id: UUID
    target_name: str
    target_visibility: VisibilityValue
    accessible: bool
    access_reason: Literal["available", "account_inactive", "target_archived", "target_deleted"]
    token_hint: str
    created_at: datetime
    updated_at: datetime


class PrivacyOverviewResponse(BaseModel):
    profile: PrivacyProfileSummary
    public_collection_count: int
    public_item_count: int
    active_share_link_count: int
    wishlist: VisibilityResponse
    public_collections: list[PrivacyCollectionSummary]
    collections_page: int
    collections_page_size: int
    public_items: list[PrivacyItemSummary]
    items_page: int
    items_page_size: int
    active_share_links: list[PrivacyShareLinkSummary]
    share_links_page: int
    share_links_page_size: int


def _response(decision: VisibilityDecision, updated_at: datetime) -> VisibilityResponse:
    return VisibilityResponse(
        visibility=cast(VisibilityValue, decision.stored_visibility),
        effectively_public=decision.effectively_public,
        reason=cast(VisibilityReason, decision.reason),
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


def _share_access_reason(
    owner: User, target: Collection | CollectionItem
) -> Literal["available", "account_inactive", "target_archived", "target_deleted"]:
    if owner.status != UserStatus.ACTIVE or owner.deleted_at is not None:
        return "account_inactive"
    if isinstance(target, CollectionItem) and target.deleted_at is not None:
        return "target_deleted"
    if target.archived_at is not None:
        return "target_archived"
    return "available"


@router.get("/overview", response_model=PrivacyOverviewResponse)
async def get_privacy_overview(
    auth: CurrentAuth,
    session: DBSession,
    collections_page: Annotated[int, Query(ge=1)] = 1,
    collections_page_size: Annotated[int, Query(ge=1, le=24)] = 8,
    items_page: Annotated[int, Query(ge=1)] = 1,
    items_page_size: Annotated[int, Query(ge=1, le=48)] = 12,
    share_links_page: Annotated[int, Query(ge=1)] = 1,
    share_links_page_size: Annotated[int, Query(ge=1, le=48)] = 12,
) -> PrivacyOverviewResponse:
    """Return the owner's bounded current exposure state, never private resource inventories."""

    owner_id = auth.user.id
    profile = await _profile(session, owner_id)
    collection_predicates = (
        Collection.owner_user_id == owner_id,
        Collection.visibility == ResourceVisibility.PUBLIC,
    )
    item_predicates = (
        CollectionItem.owner_user_id == owner_id,
        CollectionItem.visibility == ResourceVisibility.PUBLIC,
        CollectionItem.deleted_at.is_(None),
    )
    active_link_predicates = (
        ShareLink.owner_user_id == owner_id,
        ShareLink.revoked_at.is_(None),
    )

    public_collection_count = int(
        (
            await session.scalar(
                select(func.count()).select_from(Collection).where(*collection_predicates)
            )
        )
        or 0
    )
    public_item_count = int(
        (
            await session.scalar(
                select(func.count()).select_from(CollectionItem).where(*item_predicates)
            )
        )
        or 0
    )
    active_share_link_count = int(
        (
            await session.scalar(
                select(func.count()).select_from(ShareLink).where(*active_link_predicates)
            )
        )
        or 0
    )

    public_item_count_for_collection = (
        select(func.count(CollectionItem.id))
        .where(
            CollectionItem.collection_id == Collection.id,
            CollectionItem.owner_user_id == owner_id,
            CollectionItem.visibility == ResourceVisibility.PUBLIC,
            CollectionItem.archived_at.is_(None),
            CollectionItem.deleted_at.is_(None),
        )
        .correlate(Collection)
        .scalar_subquery()
    )
    collection_has_share_link = (
        select(func.count(ShareLink.id) > 0)
        .where(
            ShareLink.owner_user_id == owner_id,
            ShareLink.collection_id == Collection.id,
            ShareLink.revoked_at.is_(None),
        )
        .correlate(Collection)
        .scalar_subquery()
    )
    collection_rows = (
        await session.execute(
            select(Collection, public_item_count_for_collection, collection_has_share_link)
            .where(*collection_predicates)
            .order_by(func.lower(Collection.name), Collection.id)
            .offset((collections_page - 1) * collections_page_size)
            .limit(collections_page_size)
        )
    ).all()
    public_collections: list[PrivacyCollectionSummary] = []
    for collection, item_count, has_link in collection_rows:
        decision = collection_visibility(collection, owner=auth.user, profile=profile)
        public_collections.append(
            PrivacyCollectionSummary(
                id=collection.id,
                name=collection.name,
                slug=collection.slug,
                visibility="public",
                effectively_public=decision.effectively_public,
                reason=cast(VisibilityReason, decision.reason),
                updated_at=collection.updated_at,
                archived_at=collection.archived_at,
                public_item_count=int(item_count or 0),
                active_share_link=bool(has_link),
            )
        )

    item_has_share_link = (
        select(func.count(ShareLink.id) > 0)
        .where(
            ShareLink.owner_user_id == owner_id,
            ShareLink.collection_item_id == CollectionItem.id,
            ShareLink.revoked_at.is_(None),
        )
        .correlate(CollectionItem)
        .scalar_subquery()
    )
    item_rows = (
        await session.execute(
            select(CollectionItem, Collection, item_has_share_link)
            .join(Collection, Collection.id == CollectionItem.collection_id)
            .where(*item_predicates)
            .order_by(func.lower(CollectionItem.name), CollectionItem.id)
            .offset((items_page - 1) * items_page_size)
            .limit(items_page_size)
        )
    ).all()
    public_items: list[PrivacyItemSummary] = []
    for item, collection, has_link in item_rows:
        decision = item_visibility(item, owner=auth.user, profile=profile)
        public_items.append(
            PrivacyItemSummary(
                id=item.id,
                name=item.name,
                visibility="public",
                effectively_public=decision.effectively_public,
                reason=cast(VisibilityReason, decision.reason),
                updated_at=item.updated_at,
                archived_at=item.archived_at,
                collection_id=collection.id,
                collection_name=collection.name,
                collection_visibility=cast(VisibilityValue, collection.visibility),
                active_share_link=bool(has_link),
            )
        )

    share_rows = (
        await session.execute(
            select(ShareLink, Collection, CollectionItem)
            .outerjoin(Collection, Collection.id == ShareLink.collection_id)
            .outerjoin(CollectionItem, CollectionItem.id == ShareLink.collection_item_id)
            .where(*active_link_predicates)
            .order_by(ShareLink.created_at.desc(), ShareLink.id)
            .offset((share_links_page - 1) * share_links_page_size)
            .limit(share_links_page_size)
        )
    ).all()
    active_share_links: list[PrivacyShareLinkSummary] = []
    for link, collection, item in share_rows:
        target = collection if collection is not None else item
        if target is None:
            continue
        reason = _share_access_reason(auth.user, target)
        active_share_links.append(
            PrivacyShareLinkSummary(
                target_type="collection" if collection is not None else "item",
                target_id=target.id,
                target_name=target.name,
                target_visibility=cast(VisibilityValue, target.visibility),
                accessible=reason == "available",
                access_reason=reason,
                token_hint=link.token_hint,
                created_at=link.created_at,
                updated_at=link.updated_at,
            )
        )

    return PrivacyOverviewResponse(
        profile=PrivacyProfileSummary(
            exists=profile is not None,
            status=(
                cast(Literal["active", "inactive"], profile.status) if profile is not None else None
            ),
            handle=profile.handle if profile is not None else None,
            display_name=profile.display_name if profile is not None else None,
        ),
        public_collection_count=public_collection_count,
        public_item_count=public_item_count,
        active_share_link_count=active_share_link_count,
        wishlist=_response(wishlist_visibility(auth.user, profile=profile), auth.user.updated_at),
        public_collections=public_collections,
        collections_page=collections_page,
        collections_page_size=collections_page_size,
        public_items=public_items,
        items_page=items_page,
        items_page_size=items_page_size,
        active_share_links=active_share_links,
        share_links_page=share_links_page,
        share_links_page_size=share_links_page_size,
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


async def _public_showcase_profile(
    session: DBSession, owner: User, profile: PublicProfile | None
) -> PublicProfile | None:
    if (
        profile is not None
        and public_identity_available(owner, profile)
        and await public_profile_consent_is_current(session, profile)
    ):
        return profile
    return None


@router.get("/collections/{collection_id}/showcase", response_model=CollectionShowcaseResponse)
async def get_collection_showcase(
    collection_id: UUID, response: Response, auth: CurrentAuth, session: DBSession
) -> CollectionShowcaseResponse:
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL
    row = await _collection(session, auth.user.id, collection_id)
    profile = await _profile(session, auth.user.id)
    public_profile = await _public_showcase_profile(session, auth.user, profile)
    decision = collection_visibility(row, owner=auth.user, profile=profile)
    if decision.effectively_public and public_profile is None:
        decision = VisibilityDecision(row.visibility, False, PublicAccessReason.PROFILE_INACTIVE)
    has_photo = (
        select(PublicShowcasePhoto.id)
        .join(Media, selected_showcase_media())
        .join(MediaDerivative, MediaDerivative.media_id == Media.id)
        .where(
            PublicShowcasePhoto.collection_item_id == CollectionItem.id,
            PublicShowcasePhoto.collection_id == row.id,
            PublicShowcasePhoto.owner_user_id == row.owner_user_id,
            *ready_showcase_media(),
            *showcase_derivative("thumbnail"),
        )
        .correlate(CollectionItem)
        .exists()
    )
    public_item = CollectionItem.visibility == ResourceVisibility.PUBLIC
    items_total, public_total, photographed_total = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(public_item),
                func.count().filter(public_item, has_photo),
            ).where(
                CollectionItem.collection_id == row.id,
                CollectionItem.owner_user_id == row.owner_user_id,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            )
        )
    ).one()
    links_total = await session.scalar(
        select(func.count())
        .select_from(ShareLink)
        .outerjoin(CollectionItem, CollectionItem.id == ShareLink.collection_item_id)
        .where(
            ShareLink.owner_user_id == row.owner_user_id,
            ShareLink.revoked_at.is_(None),
            or_(
                (ShareLink.collection_id == row.id) & (row.archived_at is None),
                (CollectionItem.collection_id == row.id)
                & (CollectionItem.owner_user_id == row.owner_user_id)
                & CollectionItem.archived_at.is_(None)
                & CollectionItem.deleted_at.is_(None),
            ),
        )
    )
    return CollectionShowcaseResponse(
        **_response(decision, row.updated_at).model_dump(),
        image_mode=cast(ShowcaseImageMode, row.showcase_image_mode),
        slug=row.slug,
        profile_handle=public_profile.handle if public_profile is not None else None,
        public_item_count=public_total,
        private_item_count=items_total - public_total,
        selected_photo_item_count=photographed_total,
        active_share_link_count=int(links_total or 0),
    )


@router.put("/collections/{collection_id}", response_model=VisibilityResponse)
async def set_collection_visibility(
    collection_id: UUID,
    payload: CollectionVisibilityUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> VisibilityResponse:
    if payload.visibility == "public":
        await enforce_alpha_participant(request, auth, session)
        await require_community_profile(auth, session)
    async with session.begin():
        row = await _collection(session, auth.user.id, collection_id, lock=True)
        _stale(row.updated_at, payload.expected_updated_at)
        if payload.visibility == "public":
            require_community_text(row.name, row.description)
        previous_visibility = row.visibility
        next_visibility = ResourceVisibility(payload.visibility)
        row.visibility = next_visibility
        if payload.image_mode is not None and row.showcase_image_mode != payload.image_mode:
            row.showcase_image_mode = payload.image_mode
            audit(
                session,
                action="collection.showcase_image_mode_changed",
                target_user_id=auth.user.id,
                resource_type="collection",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
        await session.flush()
        if previous_visibility != next_visibility:
            if next_visibility == ResourceVisibility.PUBLIC:
                await record_collection_publication(
                    session,
                    collection=row,
                    idempotency_key=(
                        f"collection-published:{row.id}:{payload.expected_updated_at.isoformat()}"
                    ),
                )
            else:
                await retire_collection_publications(session, collection_id=row.id)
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


async def _public_photos_response(
    session: DBSession, item: CollectionItem, owner: User
) -> PublicPhotosResponse:
    collection = await _collection(session, owner.id, item.collection_id)
    profile = await _public_showcase_profile(session, owner, await _profile(session, owner.id))
    photos = (
        await session.execute(
            select(PublicShowcasePhoto.media_id, PublicShowcasePhoto.is_cover)
            .join(Media, selected_showcase_media())
            .join(MediaDerivative, MediaDerivative.media_id == Media.id)
            .where(
                PublicShowcasePhoto.collection_item_id == item.id,
                PublicShowcasePhoto.owner_user_id == owner.id,
                PublicShowcasePhoto.collection_id == collection.id,
                *ready_showcase_media(),
                *showcase_derivative("thumbnail"),
            )
            .order_by(
                PublicShowcasePhoto.is_cover.desc(), Media.sort_order, Media.created_at, Media.id
            )
        )
    ).all()
    return PublicPhotosResponse(
        collection_id=collection.id,
        image_mode=cast(ShowcaseImageMode, collection.showcase_image_mode),
        effectively_public=(
            collection.showcase_image_mode == "selected_photos"
            and collection_visibility(collection, owner=owner, profile=profile).effectively_public
            and item_visibility(item, owner=owner, profile=profile).effectively_public
        ),
        selected_media_ids=[media_id for media_id, _ in photos],
        cover_media_id=photos[0][0] if photos else None,
        updated_at=item.updated_at,
    )


@router.get("/items/{item_id}/public-photos", response_model=PublicPhotosResponse)
async def get_item_public_photos(
    item_id: UUID, response: Response, auth: CurrentAuth, session: DBSession
) -> PublicPhotosResponse:
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL
    item = await _item(session, auth.user.id, item_id)
    return await _public_photos_response(session, item, auth.user)


@router.put("/items/{item_id}/public-photos", response_model=PublicPhotosResponse)
async def set_item_public_photos(
    item_id: UUID,
    payload: PublicPhotosUpdate,
    request: Request,
    response: Response,
    auth: UnsafeAuth,
    session: DBSession,
) -> PublicPhotosResponse:
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL
    if payload.selected_media_ids:
        await enforce_alpha_participant(request, auth, session)
        await require_community_profile(auth, session)
    async with session.begin():
        item = await _item(session, auth.user.id, item_id, lock=True)
        if item.collection_id != payload.collection_id:
            raise auth_error("PUBLIC_PHOTO_CONTEXT_CHANGED", status.HTTP_409_CONFLICT)
        _stale(item.updated_at, payload.expected_updated_at)
        selection = set(payload.selected_media_ids)
        if selection:
            selectable = set(
                await session.scalars(
                    select(Media.id)
                    .join(MediaDerivative, MediaDerivative.media_id == Media.id)
                    .where(
                        Media.id.in_(selection),
                        Media.collection_item_id == item.id,
                        Media.owner_user_id == item.owner_user_id,
                        *ready_showcase_media(),
                        *showcase_derivative("thumbnail"),
                    )
                )
            )
            if selection != selectable:
                raise auth_error(
                    "PUBLIC_PHOTO_NOT_SELECTABLE", status.HTTP_422_UNPROCESSABLE_CONTENT
                )

        context = (
            PublicShowcasePhoto.collection_item_id == item.id,
            PublicShowcasePhoto.collection_id == item.collection_id,
            PublicShowcasePhoto.owner_user_id == item.owner_user_id,
        )
        existing = {
            photo.media_id: photo
            for photo in await session.scalars(select(PublicShowcasePhoto).where(*context))
        }
        existing_cover = next((p for p in existing.values() if p.is_cover), None)
        if (
            existing.keys() != selection
            or (existing_cover.media_id if existing_cover is not None else None)
            != payload.cover_media_id
        ):
            await session.execute(
                delete(PublicShowcasePhoto).where(
                    *context, PublicShowcasePhoto.media_id.not_in(selection)
                )
            )
            if existing_cover is not None and existing_cover.media_id in selection:
                existing_cover.is_cover = False
                await session.flush()
            for media_id in selection:
                is_cover = media_id == payload.cover_media_id
                photo = existing.get(media_id)
                if photo is not None:
                    photo.is_cover = is_cover
                else:
                    session.add(
                        PublicShowcasePhoto(
                            collection_item_id=item.id,
                            collection_id=item.collection_id,
                            owner_user_id=item.owner_user_id,
                            media_id=media_id,
                            is_cover=is_cover,
                        )
                    )
            item.updated_at = utcnow()
            await session.flush()
            audit(
                session,
                action="item.public_photos_changed",
                target_user_id=auth.user.id,
                resource_type="collection_item",
                resource_id=item.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
        return await _public_photos_response(session, item, auth.user)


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
    if payload.visibility == "public":
        await enforce_alpha_participant(request, auth, session)
        await require_community_profile(auth, session)
    async with session.begin():
        row = await _item(session, auth.user.id, item_id, lock=True)
        _stale(row.updated_at, payload.expected_updated_at)
        if payload.visibility == "public":
            require_community_text(row.name, row.condition, row.description)
        previous_visibility = row.visibility
        next_visibility = ResourceVisibility(payload.visibility)
        row.visibility = next_visibility
        await session.flush()
        if previous_visibility != next_visibility:
            if next_visibility == ResourceVisibility.PUBLIC:
                await record_item_publication(
                    session,
                    item=row,
                    idempotency_key=(
                        f"item-published:{row.id}:{payload.expected_updated_at.isoformat()}"
                    ),
                )
            else:
                await retire_listing(session, row)
                await retire_item_publications(session, item_id=row.id)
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
    if payload.visibility == "public":
        await enforce_alpha_participant(request, auth, session)
        await require_community_profile(auth, session)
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
