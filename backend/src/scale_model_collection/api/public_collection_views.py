"""Privacy-safe anonymous Collection and CollectionItem read projections."""

from datetime import date
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    primary_image_projections,
)
from scale_model_collection.auth import DBSession, OptionalAuth
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    Media,
    PublicProfile,
    PublicProfileStatus,
    PublicShowcasePhoto,
    ResourceVisibility,
    User,
    UserStatus,
)
from scale_model_collection.privacy import (
    collection_visibility,
    item_visibility,
    public_identity_available,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
    public_profile_consent_is_current,
)
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PublicProfileValidationError,
    normalize_public_handle,
)
from scale_model_collection.public_showcase import (
    SHOWCASE_CACHE_CONTROL,
    ShowcasePhotoVariant,
    is_metadata_free_webp,
    public_showcase_photo_query,
)
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/public-profiles", tags=["public-collection-views"])


class PublicOwnerSummary(BaseModel):
    handle: str
    display_name: str


class PublicCollectionSummary(BaseModel):
    slug: str
    name: str


class PublicHistoricalDate(BaseModel):
    start: date | None
    end: date | None
    precision: Literal["exact_day", "month", "year", "range", "approximate", "unknown"]
    display_text: str | None


class PublicCatalogueIdentity(BaseModel):
    name: str
    manufacturer: str
    brand: str | None
    series: str | None
    scale: str | None
    primary_image: CataloguePrimaryImageResponse | None = None


class SafeCollectionItemProjection(BaseModel):
    name: str
    description: str | None
    vehicle_type: str | None
    prototype_brand: str | None
    prototype_model: str | None
    model_manufacturer: str | None
    model_number: str | None
    article_number: str | None
    series: str | None
    scale: str | None
    colour: str | None
    colour_hex: str | None
    production_date: PublicHistoricalDate | None
    condition: str | None
    catalogue: PublicCatalogueIdentity | None


class PublicCollectionItemProjection(SafeCollectionItemProjection):
    public_id: UUID


class SelectedPublicPhoto(BaseModel):
    url: str
    width: int
    height: int


class PublicShowcaseItemProjection(PublicCollectionItemProjection):
    selected_photo: SelectedPublicPhoto | None = None


class PublicCollectionResponse(BaseModel):
    slug: str
    name: str
    description: str | None
    owner: PublicOwnerSummary
    items: list[PublicShowcaseItemProjection]
    page: int
    page_size: int
    total: int


class PublicCollectionItemResponse(PublicShowcaseItemProjection):
    can_report: bool = Field(default=True, exclude_if=lambda value: value)
    owner: PublicOwnerSummary
    collection: PublicCollectionSummary | None
    selected_photos: list[SelectedPublicPhoto]


class PublicProfileCollectionSummary(BaseModel):
    slug: str
    name: str
    description: str | None
    public_item_count: int
    hero_image: CataloguePrimaryImageResponse | None


class PublicProfileItemSummary(PublicShowcaseItemProjection):
    collection: PublicCollectionSummary | None


class PublicProfileContentResponse(BaseModel):
    collections: list[PublicProfileCollectionSummary]
    collections_page: int
    collections_page_size: int
    collections_total: int
    items: list[PublicProfileItemSummary]
    items_page: int
    items_page_size: int
    items_total: int


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "PUBLIC_RESOURCE_NOT_FOUND"},
        headers={"Cache-Control": SHOWCASE_CACHE_CONTROL},
    )


def _parsed_item_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise _not_found() from error


async def _public_identity(session: DBSession, handle: str) -> tuple[PublicProfile, User]:
    try:
        _, normalized_handle = normalize_public_handle(handle)
    except PublicProfileValidationError as error:
        raise _not_found() from error
    row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(PublicProfile.normalized_handle == normalized_handle)
        )
    ).one_or_none()
    if row is None:
        raise _not_found()
    profile, owner = row
    if not await public_profile_consent_is_current(session, profile):
        raise _not_found()
    return profile, owner


def _owner_summary(profile: PublicProfile) -> PublicOwnerSummary:
    return PublicOwnerSummary(handle=profile.handle, display_name=profile.display_name)


def _historical_date(item: CollectionItem) -> PublicHistoricalDate | None:
    if item.production_precision is None:
        return None
    return PublicHistoricalDate(
        start=item.production_start,
        end=item.production_end,
        precision=cast(
            Literal["exact_day", "month", "year", "range", "approximate", "unknown"],
            item.production_precision,
        ),
        display_text=item.production_display_text,
    )


async def _catalogue_projections(
    request: Request,
    session: DBSession,
    storage: ObjectStorage,
    items: list[CollectionItem],
    *,
    derivative_kind: Literal["thumbnail", "gallery", "detail"] = "thumbnail",
) -> dict[UUID, PublicCatalogueIdentity]:
    locale = requested_locale(request)
    catalogue_ids = list(
        dict.fromkeys(
            item.catalogue_item_id for item in items if item.catalogue_item_id is not None
        )
    )
    if not catalogue_ids:
        return {}
    rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer,
                CatalogueBrand,
                CatalogueSeries,
                CatalogueScale,
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
            .where(
                CatalogueItem.id.in_(catalogue_ids),
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.editorial_state != "deleted",
            )
        )
    ).all()
    settings = cast(Settings, request.app.state.settings)
    images = await primary_image_projections(
        session,
        storage,
        settings,
        [(row[0], row[1]) for row in rows],
        derivative_kind=derivative_kind,
        locale=locale,
    )
    return {
        catalogue.id: PublicCatalogueIdentity(
            name=catalogue_item_display_name(catalogue, locale),
            manufacturer=manufacturer.name,
            brand=brand.name if brand else None,
            series=series.name if series else None,
            scale=scale.display_name if scale else None,
            primary_image=images.get(catalogue.id),
        )
        for catalogue, manufacturer, brand, series, scale in rows
    }


def safe_item_projection(
    item: CollectionItem, catalogue: PublicCatalogueIdentity | None
) -> SafeCollectionItemProjection:
    return SafeCollectionItemProjection(
        name=item.name,
        description=item.description,
        vehicle_type=item.vehicle_type,
        prototype_brand=item.prototype_brand,
        prototype_model=item.prototype_model,
        model_manufacturer=item.model_manufacturer,
        model_number=item.model_number,
        article_number=item.article_number,
        series=item.series,
        scale=item.scale,
        colour=item.colour,
        colour_hex=item.colour_hex,
        production_date=_historical_date(item),
        condition=item.condition,
        catalogue=catalogue,
    )


def _item_projection(
    item: CollectionItem, catalogue: PublicCatalogueIdentity | None
) -> PublicCollectionItemProjection:
    return PublicCollectionItemProjection(
        public_id=item.id,
        **safe_item_projection(item, catalogue).model_dump(),
    )


async def _showcase_photos(
    session: DBSession,
    profile: PublicProfile,
    items: list[CollectionItem],
    *,
    variant: ShowcasePhotoVariant,
) -> dict[UUID, list[SelectedPublicPhoto]]:
    """Return only authorization-checked routes and dimensions in canonical public DTOs."""
    if not items:
        return {}
    query = (
        public_showcase_photo_query(variant)
        .where(
            CollectionItem.owner_user_id == profile.owner_user_id,
            CollectionItem.id.in_([item.id for item in items]),
        )
        .order_by(
            PublicShowcasePhoto.collection_item_id,
            PublicShowcasePhoto.is_cover.desc(),
            Media.sort_order,
            Media.created_at,
            Media.id,
        )
    )
    if variant == "thumbnail":
        # A paginated list projects just one cover per item, even with large selections.
        query = query.distinct(PublicShowcasePhoto.collection_item_id)
    grouped: dict[UUID, list[SelectedPublicPhoto]] = {}
    for item_id, photo_id, width, height, _key, _size in (await session.execute(query)).all():
        grouped.setdefault(item_id, []).append(
            SelectedPublicPhoto(
                url=f"/api/v1/public-profiles/{profile.handle}/items/{item_id}/photos/{photo_id}/{variant}",
                width=width,
                height=height,
            )
        )
    return grouped


def _showcase_cover(
    photos: dict[UUID, list[SelectedPublicPhoto]], item_id: UUID
) -> SelectedPublicPhoto | None:
    selected = photos.get(item_id)
    return selected[0] if selected else None


def _catalogue_for(
    item: CollectionItem, catalogue: dict[UUID, PublicCatalogueIdentity]
) -> PublicCatalogueIdentity | None:
    return catalogue.get(item.catalogue_item_id) if item.catalogue_item_id is not None else None


def _public_item_predicates(owner_id: UUID) -> tuple[ColumnElement[bool], ...]:
    return (
        CollectionItem.owner_user_id == owner_id,
        CollectionItem.visibility == ResourceVisibility.PUBLIC,
        CollectionItem.archived_at.is_(None),
        CollectionItem.deleted_at.is_(None),
    )


async def _profile_collection_heroes(
    request: Request,
    session: DBSession,
    storage: ObjectStorage,
    owner_id: UUID,
    collection_ids: list[UUID],
) -> dict[UUID, CataloguePrimaryImageResponse]:
    if not collection_ids:
        return {}
    ranked = (
        select(
            CollectionItem.id.label("item_id"),
            CollectionItem.collection_id.label("collection_id"),
            func.row_number()
            .over(
                partition_by=CollectionItem.collection_id,
                order_by=(func.lower(CollectionItem.name), CollectionItem.id),
            )
            .label("item_rank"),
        )
        .where(
            *_public_item_predicates(owner_id),
            CollectionItem.collection_id.in_(collection_ids),
            CollectionItem.catalogue_item_id.is_not(None),
        )
        .subquery()
    )
    rows = (
        await session.execute(
            select(ranked.c.collection_id, CollectionItem)
            .join(CollectionItem, CollectionItem.id == ranked.c.item_id)
            .where(ranked.c.item_rank <= 6)
            .order_by(ranked.c.collection_id, ranked.c.item_rank)
        )
    ).all()
    candidates = [item for _collection_id, item in rows]
    catalogue = await _catalogue_projections(request, session, storage, candidates)
    result: dict[UUID, CataloguePrimaryImageResponse] = {}
    for collection_id, item in rows:
        identity = _catalogue_for(item, catalogue)
        if collection_id not in result and identity and identity.primary_image:
            result[collection_id] = identity.primary_image
    return result


@router.get("/{handle}/content", response_model=PublicProfileContentResponse)
async def get_public_profile_content(
    request: Request,
    response: Response,
    session: DBSession,
    storage: Storage,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    collections_page: Annotated[int, Query(ge=1)] = 1,
    collections_page_size: Annotated[int, Query(ge=1, le=12)] = 6,
    items_page: Annotated[int, Query(ge=1)] = 1,
    items_page_size: Annotated[int, Query(ge=1, le=24)] = 12,
) -> PublicProfileContentResponse:
    profile, owner = await _public_identity(session, handle)
    if not public_identity_available(owner, profile):
        raise _not_found()
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL

    collection_predicates = (
        Collection.owner_user_id == owner.id,
        Collection.visibility == ResourceVisibility.PUBLIC,
        Collection.archived_at.is_(None),
    )
    collections_total = int(
        (
            await session.scalar(
                select(func.count()).select_from(Collection).where(*collection_predicates)
            )
        )
        or 0
    )
    collections = list(
        await session.scalars(
            select(Collection)
            .where(*collection_predicates)
            .order_by(func.lower(Collection.name), Collection.id)
            .offset((collections_page - 1) * collections_page_size)
            .limit(collections_page_size)
        )
    )
    collections = [
        collection
        for collection in collections
        if collection_visibility(collection, owner=owner, profile=profile).effectively_public
    ]
    collection_ids = [collection.id for collection in collections]
    count_rows = (
        await session.execute(
            select(CollectionItem.collection_id, func.count(CollectionItem.id))
            .where(
                *_public_item_predicates(owner.id),
                CollectionItem.collection_id.in_(collection_ids),
            )
            .group_by(CollectionItem.collection_id)
        )
    ).all()
    public_item_counts = {collection_id: int(count) for collection_id, count in count_rows}
    heroes = await _profile_collection_heroes(request, session, storage, owner.id, collection_ids)

    item_predicates = _public_item_predicates(owner.id)
    items_total = int(
        (
            await session.scalar(
                select(func.count()).select_from(CollectionItem).where(*item_predicates)
            )
        )
        or 0
    )
    items = list(
        await session.scalars(
            select(CollectionItem)
            .where(*item_predicates)
            .order_by(func.lower(CollectionItem.name), CollectionItem.id)
            .offset((items_page - 1) * items_page_size)
            .limit(items_page_size)
        )
    )
    items = [
        item
        for item in items
        if item_visibility(item, owner=owner, profile=profile).effectively_public
    ]
    catalogue = await _catalogue_projections(request, session, storage, items)
    photos = await _showcase_photos(session, profile, items, variant="thumbnail")
    parent_ids = list(dict.fromkeys(item.collection_id for item in items))
    parent_rows = list(
        await session.scalars(
            select(Collection).where(
                Collection.id.in_(parent_ids),
                Collection.owner_user_id == owner.id,
                Collection.visibility == ResourceVisibility.PUBLIC,
                Collection.archived_at.is_(None),
            )
        )
    )
    public_parents = {
        parent.id: parent
        for parent in parent_rows
        if collection_visibility(parent, owner=owner, profile=profile).effectively_public
    }
    return PublicProfileContentResponse(
        collections=[
            PublicProfileCollectionSummary(
                slug=collection.slug,
                name=collection.name,
                description=collection.description,
                public_item_count=public_item_counts.get(collection.id, 0),
                hero_image=heroes.get(collection.id),
            )
            for collection in collections
        ],
        collections_page=collections_page,
        collections_page_size=collections_page_size,
        collections_total=collections_total,
        items=[
            PublicProfileItemSummary(
                **_item_projection(item, _catalogue_for(item, catalogue)).model_dump(),
                selected_photo=_showcase_cover(photos, item.id),
                collection=(
                    PublicCollectionSummary(
                        slug=public_parents[item.collection_id].slug,
                        name=public_parents[item.collection_id].name,
                    )
                    if item.collection_id in public_parents
                    else None
                ),
            )
            for item in items
        ],
        items_page=items_page,
        items_page_size=items_page_size,
        items_total=items_total,
    )


@router.get("/{handle}/collections/{collection_slug}", response_model=PublicCollectionResponse)
async def get_public_collection(
    request: Request,
    response: Response,
    session: DBSession,
    storage: Storage,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    collection_slug: Annotated[str, Path(min_length=1, max_length=160)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=48)] = 24,
) -> PublicCollectionResponse:
    profile, owner = await _public_identity(session, handle)
    collection = await session.scalar(
        select(Collection).where(
            Collection.owner_user_id == owner.id,
            Collection.slug == collection_slug,
        )
    )
    if (
        collection is None
        or not collection_visibility(collection, owner=owner, profile=profile).effectively_public
    ):
        raise _not_found()
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL

    predicates = (
        CollectionItem.owner_user_id == owner.id,
        CollectionItem.collection_id == collection.id,
        CollectionItem.visibility == ResourceVisibility.PUBLIC,
        CollectionItem.archived_at.is_(None),
        CollectionItem.deleted_at.is_(None),
    )
    total = int(
        (await session.scalar(select(func.count()).select_from(CollectionItem).where(*predicates)))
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
    visible_items = [
        item
        for item in items
        if item_visibility(item, owner=owner, profile=profile).effectively_public
    ]
    catalogue = await _catalogue_projections(request, session, storage, visible_items)
    photos = await _showcase_photos(session, profile, visible_items, variant="thumbnail")
    return PublicCollectionResponse(
        slug=collection.slug,
        name=collection.name,
        description=collection.description,
        owner=_owner_summary(profile),
        items=[
            PublicShowcaseItemProjection(
                **_item_projection(item, _catalogue_for(item, catalogue)).model_dump(),
                selected_photo=_showcase_cover(photos, item.id),
            )
            for item in visible_items
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{handle}/items/{public_item_id}", response_model=PublicCollectionItemResponse)
async def get_public_item(
    auth: OptionalAuth,
    request: Request,
    response: Response,
    session: DBSession,
    storage: Storage,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
) -> PublicCollectionItemResponse:
    profile, owner = await _public_identity(session, handle)
    item = await session.scalar(
        select(CollectionItem).where(
            CollectionItem.id == _parsed_item_id(public_item_id),
            CollectionItem.owner_user_id == owner.id,
        )
    )
    if item is None or not item_visibility(item, owner=owner, profile=profile).effectively_public:
        raise _not_found()
    response.headers["Cache-Control"] = SHOWCASE_CACHE_CONTROL

    parent = await session.get(Collection, item.collection_id)
    public_parent = (
        parent
        if parent is not None
        and collection_visibility(parent, owner=owner, profile=profile).effectively_public
        else None
    )
    catalogue = await _catalogue_projections(
        request, session, storage, [item], derivative_kind="detail"
    )
    projection = _item_projection(item, _catalogue_for(item, catalogue))
    photos = await _showcase_photos(session, profile, [item], variant="detail")
    return PublicCollectionItemResponse(
        can_report=auth is None or not owner.is_owner_admin,
        **projection.model_dump(),
        selected_photo=_showcase_cover(photos, item.id),
        selected_photos=photos.get(item.id, []),
        owner=_owner_summary(profile),
        collection=(
            PublicCollectionSummary(slug=public_parent.slug, name=public_parent.name)
            if public_parent
            else None
        ),
    )


@router.get(
    "/{handle}/items/{public_item_id}/photos/{public_photo_id}/{variant}", response_class=Response
)
async def get_public_showcase_photo(
    session: DBSession,
    storage: Storage,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
    public_photo_id: Annotated[str, Path(min_length=1, max_length=64)],
    variant: Annotated[str, Path(min_length=1, max_length=16)],
) -> Response:
    if variant not in {"thumbnail", "detail"}:
        raise _not_found()
    try:
        _, normalized_handle = normalize_public_handle(handle)
    except PublicProfileValidationError as error:
        raise _not_found() from error
    query = (
        public_showcase_photo_query(cast(ShowcasePhotoVariant, variant))
        .join(PublicProfile, PublicProfile.owner_user_id == CollectionItem.owner_user_id)
        .join(User, User.id == PublicProfile.owner_user_id)
        .where(
            PublicProfile.normalized_handle == normalized_handle,
            PublicProfile.status == PublicProfileStatus.ACTIVE,
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            current_public_profile_consent_predicate(PublicProfile),
            PublicShowcasePhoto.collection_item_id == _parsed_item_id(public_item_id),
            PublicShowcasePhoto.id == _parsed_item_id(public_photo_id),
        )
    )
    source = (await session.execute(query)).one_or_none()
    if source is None:
        raise _not_found()
    _, _, _, _, key, size = source
    # Do not hold a pooled database connection during a storage read.
    await session.rollback()
    try:
        body = await storage.get(key=key)
    except StorageError:
        raise _not_found() from None
    if len(body) != size or not is_metadata_free_webp(body):
        raise _not_found()
    # A revocation committed during the storage read wins before any bytes are sent.
    if (await session.execute(query)).one_or_none() != source:
        raise _not_found()
    return Response(
        body,
        media_type="image/webp",
        headers={"Cache-Control": SHOWCASE_CACHE_CONTROL, "X-Content-Type-Options": "nosniff"},
    )
