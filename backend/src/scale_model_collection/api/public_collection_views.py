"""Privacy-safe anonymous Collection and CollectionItem read projections."""

from datetime import date
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    primary_image_projections,
)
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    PublicProfile,
    ResourceVisibility,
    User,
)
from scale_model_collection.privacy import collection_visibility, item_visibility
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PublicProfileValidationError,
    normalize_public_handle,
)
from scale_model_collection.storage import ObjectStorage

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


class PublicCollectionResponse(BaseModel):
    slug: str
    name: str
    description: str | None
    owner: PublicOwnerSummary
    items: list[PublicCollectionItemProjection]
    page: int
    page_size: int
    total: int


class PublicCollectionItemResponse(PublicCollectionItemProjection):
    owner: PublicOwnerSummary
    collection: PublicCollectionSummary | None


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


def _not_found() -> Exception:
    return auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)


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
) -> dict[UUID, PublicCatalogueIdentity]:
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
            .where(CatalogueItem.id.in_(catalogue_ids), CatalogueItem.merged_into_id.is_(None))
        )
    ).all()
    settings = cast(Settings, request.app.state.settings)
    images = await primary_image_projections(
        session, storage, settings, [(row[0], row[1]) for row in rows]
    )
    return {
        catalogue.id: PublicCatalogueIdentity(
            name=catalogue.name,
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


def _catalogue_for(
    item: CollectionItem, catalogue: dict[UUID, PublicCatalogueIdentity]
) -> PublicCatalogueIdentity | None:
    return catalogue.get(item.catalogue_item_id) if item.catalogue_item_id is not None else None


@router.get("/{handle}/collections/{collection_slug}", response_model=PublicCollectionResponse)
async def get_public_collection(
    request: Request,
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
    return PublicCollectionResponse(
        slug=collection.slug,
        name=collection.name,
        description=collection.description,
        owner=_owner_summary(profile),
        items=[_item_projection(item, _catalogue_for(item, catalogue)) for item in visible_items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/{handle}/items/{public_item_id}", response_model=PublicCollectionItemResponse)
async def get_public_item(
    request: Request,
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

    parent = await session.get(Collection, item.collection_id)
    public_parent = (
        parent
        if parent is not None
        and collection_visibility(parent, owner=owner, profile=profile).effectively_public
        else None
    )
    catalogue = await _catalogue_projections(request, session, storage, [item])
    projection = _item_projection(item, _catalogue_for(item, catalogue))
    return PublicCollectionItemResponse(
        **projection.model_dump(),
        owner=_owner_summary(profile),
        collection=(
            PublicCollectionSummary(slug=public_parent.slug, name=public_parent.name)
            if public_parent
            else None
        ),
    )
