"""Tenant-safe Wishlist and daily personal-search API."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    Storage,
    primary_image_projections,
)
from scale_model_collection.api.collections import (
    AcquisitionWrite,
    ConditionValue,
    HistoricalDate,
    ItemResponse,
    _date_values,
    _item_response,
    _owned_collection,
    _owner_item_response,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    public_saratov_item_ids,
    saratov_copy_ids,
    saratov_label,
    saratov_snapshot_labels,
)
from scale_model_collection.catalogue_search import vehicle_text_predicate
from scale_model_collection.catalogue_selection import CatalogueSelection, saved_selection
from scale_model_collection.models import (
    Acquisition,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    LifecycleStatus,
    WishlistItem,
    WishlistPriority,
)
from scale_model_collection.personal_image_projection import (
    OwnerDisplayImageResponse,
    OwnerPersonalMediaSummaryResponse,
    owner_image_projections,
)
from scale_model_collection.personal_item_query import (
    OwnerItemFilters,
    query_owner_items,
    resolve_collection_scope,
)
from scale_model_collection.security import utcnow
from scale_model_collection.shelf_query import ShelfOrder, ShelfView, query_shelf
from scale_model_collection.storage import ObjectStorage
from scale_model_collection.tag_domain import TAG_FILTER_MAX_COUNT

router = APIRouter(prefix="/api/v1", tags=["wishlist", "daily-use"])

Priority = Literal["low", "normal", "high"]
WishlistState = Literal["active", "fulfilled", "dismissed"]
HoldingRoleValue = Literal["collection", "duplicate"]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clean_required(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    return cleaned


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


class WishlistWriteFields(StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=240)
    manufacturer: str | None = Field(default=None, max_length=160)
    model_number: str | None = Field(default=None, max_length=100)
    article_number: str | None = Field(default=None, max_length=100)
    series: str | None = Field(default=None, max_length=160)
    scale: str | None = Field(default=None, max_length=32)
    desired_variant: str | None = Field(default=None, max_length=500)
    desired_condition: str | None = Field(default=None, max_length=100)
    maximum_price: Decimal | None = Field(default=None, ge=0, max_digits=20, decimal_places=4)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    priority: Priority | None = None
    notes: str | None = Field(default=None, max_length=100_000)
    target_collection_id: UUID | None = None

    @field_validator(
        "name",
        "manufacturer",
        "model_number",
        "article_number",
        "series",
        "scale",
        "desired_variant",
        "desired_condition",
        "notes",
    )
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("currency")
    @classmethod
    def clean_currency(cls, value: str | None) -> str | None:
        cleaned = _clean_optional(value)
        return cleaned.upper() if cleaned else None

    @model_validator(mode="after")
    def validate_money(self) -> WishlistWriteFields:
        price_set = "maximum_price" in self.model_fields_set
        currency_set = "currency" in self.model_fields_set
        if price_set != currency_set or (
            price_set and ((self.maximum_price is None) != (self.currency is None))
        ):
            raise ValueError("maximum price and currency must be supplied together")
        return self


class WishlistCreate(WishlistWriteFields):
    name: str = Field(min_length=1, max_length=240)
    priority: Priority = "normal"

    @field_validator("name")
    @classmethod
    def required_name(cls, value: str) -> str:
        return _clean_required(value)


class WishlistUpdate(WishlistWriteFields):
    @model_validator(mode="after")
    def reject_null_name(self) -> WishlistUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class WishlistResponse(BaseModel):
    id: UUID
    name: str
    manufacturer: str | None
    model_number: str | None
    article_number: str | None
    series: str | None
    scale: str | None
    desired_variant: str | None
    desired_condition: str | None
    maximum_price: Decimal | None
    currency: str | None
    priority: str
    notes: str | None
    target_collection_id: UUID | None
    catalogue_item_id: UUID | None
    # Current public Catalogue labels are a read projection, never private snapshot updates.
    catalogue_display_name: str | None = None
    catalogue_manufacturer: str | None = None
    catalogue_series: str | None = None
    state: WishlistState
    fulfilled_at: datetime | None
    fulfilled_collection_item_id: UUID | None
    dismissed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WishlistCataloguePreview(BaseModel):
    issue_number: str | None
    image: CataloguePrimaryImageResponse | None


class WishlistListItemResponse(WishlistResponse):
    catalogue_preview: WishlistCataloguePreview | None


class WishlistPage(BaseModel):
    items: list[WishlistListItemResponse]
    page: int
    page_size: int
    total: int


class ConversionAcquisition(AcquisitionWrite):
    pass


class WishlistConvert(StrictRequest):
    existing_collection_item_id: UUID | None = None
    target_collection_id: UUID | None = None
    holding_role: HoldingRoleValue | None = None
    condition: (
        Literal["mint", "excellent", "good", "fair", "poor", "damaged", "unknown", "other"] | None
    ) = None
    acquisition: ConversionAcquisition | None = None

    @model_validator(mode="after")
    def validate_conversion_mode(self) -> WishlistConvert:
        if self.existing_collection_item_id is not None:
            incompatible = {
                "target_collection_id",
                "holding_role",
                "condition",
                "acquisition",
            } & self.model_fields_set
            if incompatible:
                raise ValueError("existing item linking cannot include item-creation fields")
        return self


class CatalogueWishlistCreate(StrictRequest):
    priority: Priority = "normal"
    notes: str | None = Field(default=None, max_length=100_000)
    target_collection_id: UUID | None = None

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class WishlistConversionResponse(BaseModel):
    wishlist: WishlistResponse
    collection_item: ItemResponse
    already_fulfilled: bool


class PersonalSearchResult(BaseModel):
    id: UUID
    collection_id: UUID
    catalogue_item_id: UUID | None
    collection_name: str
    name: str
    model_manufacturer: str | None
    model_number: str | None
    article_number: str | None
    scale: str | None
    colour: str | None
    colour_hex: str | None
    production_date: HistoricalDate | None
    holding_role: str
    lifecycle_status: str
    archived_at: datetime | None
    deleted_at: datetime | None
    primary_thumbnail_url: str | None
    primary_thumbnail_expires_at: datetime | None
    display_image: OwnerDisplayImageResponse | None
    display_delivery_state: Literal["ready", "unavailable", "none"]
    personal_media_state: Literal["ready", "processing", "failed", "none"]
    personal_media_summary: OwnerPersonalMediaSummaryResponse


class PersonalSearchPage(BaseModel):
    items: list[PersonalSearchResult]
    page: int
    page_size: int
    total: int
    collection_count: int = 0
    duplicate_count: int = 0


def _personal_search_values(
    item: CollectionItem, collection_name: str, projection: ItemResponse, locale: str
) -> dict[str, object]:
    return {
        "id": item.id,
        "collection_id": item.collection_id,
        "catalogue_item_id": item.catalogue_item_id,
        "collection_name": collection_name,
        "name": item.name,
        "model_manufacturer": saratov_label(locale)
        if projection.catalogue_section_key == PUBLIC_MANUFACTURER_GROUP_SARATOV
        else item.model_manufacturer,
        "model_number": item.model_number,
        "article_number": item.article_number,
        "scale": item.scale,
        "colour": item.colour,
        "colour_hex": item.colour_hex,
        "production_date": projection.production_date,
        "holding_role": item.holding_role,
        "lifecycle_status": item.lifecycle_status,
        "archived_at": item.archived_at,
        "deleted_at": item.deleted_at,
        "primary_thumbnail_url": projection.primary_thumbnail_url,
        "primary_thumbnail_expires_at": projection.primary_thumbnail_expires_at,
        "display_image": projection.display_image,
        "display_delivery_state": projection.display_delivery_state,
        "personal_media_state": projection.personal_media_state,
        "personal_media_summary": projection.personal_media_summary,
    }


def _wishlist_state(row: WishlistItem) -> WishlistState:
    if row.fulfilled_at is not None:
        return "fulfilled"
    if row.dismissed_at is not None:
        return "dismissed"
    return "active"


def _catalogue_context_label(row: CatalogueManufacturer | CatalogueSeries, locale: str) -> str:
    display = row.display_name_ru if locale == "ru" else row.display_name_en
    return display.strip() if display and display.strip() else row.name


def _wishlist_snapshot_context_label(
    row: CatalogueManufacturer | CatalogueSeries, locale: str
) -> str:
    # Generated historical labels fit the existing Wishlist columns. The exact UUID and
    # full current Catalogue read projection retain the complete identity and display text.
    label = _catalogue_context_label(row, locale)
    return label if len(label) <= 160 else label[:159] + "…"


CatalogueWishlistLabels = tuple[CatalogueItem, CatalogueManufacturer, CatalogueSeries | None]


def _wishlist_response(
    row: WishlistItem,
    *,
    catalogue: CatalogueWishlistLabels | None = None,
    locale: str = "en",
    saratov: bool = False,
) -> WishlistResponse:
    item, manufacturer, series = catalogue if catalogue else (None, None, None)
    return WishlistResponse(
        id=row.id,
        name=row.name,
        manufacturer=row.manufacturer,
        model_number=row.model_number,
        article_number=row.article_number,
        series=row.series,
        scale=row.scale,
        desired_variant=row.desired_variant,
        desired_condition=row.desired_condition,
        maximum_price=row.maximum_price,
        currency=row.currency,
        priority=row.priority,
        notes=row.notes,
        target_collection_id=row.target_collection_id,
        catalogue_item_id=row.catalogue_item_id,
        catalogue_display_name=catalogue_item_display_name(item, locale) if item else None,
        catalogue_manufacturer=saratov_label(locale)
        if saratov and item
        else _catalogue_context_label(manufacturer, locale)
        if manufacturer
        else None,
        catalogue_series=_catalogue_context_label(series, locale)
        if series and series.editorial_state == "published"
        else None,
        state=_wishlist_state(row),
        fulfilled_at=row.fulfilled_at,
        fulfilled_collection_item_id=row.fulfilled_collection_item_id,
        dismissed_at=row.dismissed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _wishlist_catalogue_labels(
    session: AsyncSession, catalogue_ids: set[UUID]
) -> dict[UUID, CatalogueWishlistLabels]:
    if not catalogue_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogueItem, CatalogueManufacturer, CatalogueSeries)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(
                CatalogueSeries,
                and_(
                    CatalogueSeries.id == CatalogueItem.series_id,
                    CatalogueSeries.manufacturer_id == CatalogueItem.manufacturer_id,
                    CatalogueSeries.editorial_state == "published",
                ),
            )
            .where(
                CatalogueItem.id.in_(catalogue_ids),
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    ).tuples()
    return {item.id: (item, maker, series) for item, maker, series in rows}


async def _owned_wishlist(
    session: AsyncSession, *, owner_user_id: UUID, wishlist_id: UUID, lock: bool = False
) -> WishlistItem:
    statement = select(WishlistItem).where(
        WishlistItem.id == wishlist_id,
        WishlistItem.user_id == owner_user_id,
        WishlistItem.deleted_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


async def _validate_target(
    session: AsyncSession, owner_user_id: UUID, collection_id: UUID | None
) -> None:
    if collection_id is not None:
        await _owned_collection(
            session, owner_user_id, collection_id, lock=True, active_required=True
        )


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


@router.get("/wishlist", response_model=WishlistPage)
async def list_wishlist(
    request: Request,
    response: Response,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    state: WishlistState = "active",
    catalogue_only: bool = False,
    q: Annotated[str | None, Query(max_length=200)] = None,
    priority: Priority | None = None,
    target_collection_id: UUID | None = None,
    scale: Annotated[str | None, Query(max_length=32)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> WishlistPage:
    predicates: list[ColumnElement[bool]] = [
        WishlistItem.user_id == auth.user.id,
        WishlistItem.deleted_at.is_(None),
    ]
    if catalogue_only:
        predicates.append(WishlistItem.catalogue_item_id.is_not(None))
    if state == "active":
        predicates.extend(
            [WishlistItem.fulfilled_at.is_(None), WishlistItem.dismissed_at.is_(None)]
        )
    elif state == "fulfilled":
        predicates.append(WishlistItem.fulfilled_at.is_not(None))
    else:
        predicates.extend(
            [WishlistItem.fulfilled_at.is_(None), WishlistItem.dismissed_at.is_not(None)]
        )
    if priority:
        predicates.append(WishlistItem.priority == priority)
    if target_collection_id:
        await _owned_collection(session, auth.user.id, target_collection_id)
        predicates.append(WishlistItem.target_collection_id == target_collection_id)
    if scale:
        predicates.append(WishlistItem.scale == scale)
    if q and (term := q.strip()):
        matches = vehicle_text_predicate(term)
        predicates.append(
            or_(
                matches(WishlistItem.name),
                matches(WishlistItem.manufacturer),
                matches(WishlistItem.model_number),
                matches(WishlistItem.article_number),
                matches(WishlistItem.series),
                matches(WishlistItem.notes),
            )
        )
    total = int(
        (await session.scalar(select(func.count()).select_from(WishlistItem).where(*predicates)))
        or 0
    )
    rows = (
        (
            await session.execute(
                select(WishlistItem)
                .where(*predicates)
                .order_by(
                    case(
                        (WishlistItem.priority == WishlistPriority.HIGH, 0),
                        (WishlistItem.priority == WishlistPriority.NORMAL, 1),
                        else_=2,
                    ),
                    WishlistItem.updated_at.desc(),
                    WishlistItem.id,
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    previews: dict[UUID, WishlistCataloguePreview] = {}
    locale = requested_locale(request, auth.user.preferred_locale or "en")
    catalogue_ids = {row.catalogue_item_id for row in rows if row.catalogue_item_id is not None}
    catalogue_labels = await _wishlist_catalogue_labels(session, catalogue_ids)
    saratov = await saratov_snapshot_labels(session, set(catalogue_labels))
    if catalogue_labels:
        images = await primary_image_projections(
            session,
            storage,
            request.app.state.settings,
            [(item, maker) for item, maker, _series in catalogue_labels.values()],
            derivative_kind="gallery",
            locale=locale,
            skip_unavailable=True,
        )
        previews = {
            item.id: WishlistCataloguePreview(
                issue_number=item.issue_number, image=images.get(item.id)
            )
            for item, _manufacturer, _series in catalogue_labels.values()
        }
    response.headers["Cache-Control"] = "private, no-store"
    return WishlistPage(
        items=[
            WishlistListItemResponse(
                **_wishlist_response(
                    row,
                    saratov=row.catalogue_item_id in saratov,
                    catalogue=catalogue_labels.get(row.catalogue_item_id)
                    if row.catalogue_item_id
                    else None,
                    locale=locale,
                ).model_dump(),
                catalogue_preview=previews.get(row.catalogue_item_id)
                if row.catalogue_item_id
                else None,
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post("/wishlist", status_code=status.HTTP_201_CREATED, response_model=WishlistResponse)
async def create_wishlist_item(
    payload: WishlistCreate, request: Request, auth: UnsafeAuth, session: DBSession
) -> WishlistResponse:
    async with session.begin():
        await _validate_target(session, auth.user.id, payload.target_collection_id)
        values = payload.model_dump()
        row = WishlistItem(user_id=auth.user.id, **values)
        session.add(row)
        await session.flush()
    return _wishlist_response(row)


@router.put("/wishlist/catalogue/{catalogue_item_id}", response_model=WishlistResponse)
async def add_catalogue_wishlist_item(
    catalogue_item_id: UUID,
    payload: CatalogueWishlistCreate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> WishlistResponse:
    """Idempotently add one exact published Catalogue identity to the active Wishlist."""

    async with session.begin():
        await _validate_target(session, auth.user.id, payload.target_collection_id)
        catalogue_row = (
            await session.execute(
                select(
                    CatalogueItem,
                    CatalogueManufacturer,
                    CatalogueSeries,
                    CatalogueScale,
                    CatalogueItem.id.in_(public_saratov_item_ids()),
                )
                .join(
                    CatalogueManufacturer,
                    CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                )
                .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
                .where(
                    CatalogueItem.id == catalogue_item_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                    CatalogueManufacturer.editorial_state == "published",
                )
            )
        ).one_or_none()
        if catalogue_row is None:
            raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        item, manufacturer, _series, scale, saratov = catalogue_row
        locale = requested_locale(request, auth.user.preferred_locale or "en")
        active_predicate = and_(
            WishlistItem.catalogue_item_id.is_not(None),
            WishlistItem.fulfilled_at.is_(None),
            WishlistItem.dismissed_at.is_(None),
            WishlistItem.deleted_at.is_(None),
        )
        statement = (
            pg_insert(WishlistItem)
            .values(
                user_id=auth.user.id,
                catalogue_item_id=item.id,
                name=catalogue_item_display_name(item, locale),
                manufacturer=_wishlist_snapshot_context_label(manufacturer, locale),
                model_number=item.issue_number,
                article_number=item.article_number,
                series=_wishlist_snapshot_context_label(_series, locale) if _series else None,
                scale=scale.display_name if scale else None,
                desired_variant=item.colour_name,
                priority=payload.priority,
                notes=payload.notes,
                target_collection_id=payload.target_collection_id,
            )
            .on_conflict_do_nothing(
                index_elements=[WishlistItem.user_id, WishlistItem.catalogue_item_id],
                index_where=active_predicate,
            )
            .returning(WishlistItem.id)
        )
        created_id = await session.scalar(statement)
        row = await session.scalar(
            select(WishlistItem).where(
                WishlistItem.id == created_id
                if created_id is not None
                else and_(
                    WishlistItem.user_id == auth.user.id,
                    WishlistItem.catalogue_item_id == item.id,
                    WishlistItem.fulfilled_at.is_(None),
                    WishlistItem.dismissed_at.is_(None),
                    WishlistItem.deleted_at.is_(None),
                )
            )
        )
        if row is None:
            raise auth_error("WISHLIST_CONCURRENT_UPDATE", status.HTTP_409_CONFLICT)
        if created_id is not None:
            audit(
                session,
                action="wishlist.catalogue_added",
                target_user_id=auth.user.id,
                resource_type="wishlist_item",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return _wishlist_response(
        row, catalogue=(item, manufacturer, _series), locale=locale, saratov=saratov
    )


@router.get("/wishlist/{wishlist_id}", response_model=WishlistResponse)
async def get_wishlist_item(
    wishlist_id: UUID, request: Request, response: Response, auth: CurrentAuth, session: DBSession
) -> WishlistResponse:
    row = await _owned_wishlist(session, owner_user_id=auth.user.id, wishlist_id=wishlist_id)
    labels = await _wishlist_catalogue_labels(
        session, {row.catalogue_item_id} if row.catalogue_item_id else set()
    )
    response.headers["Cache-Control"] = "private, no-store"
    return _wishlist_response(
        row,
        catalogue=labels.get(row.catalogue_item_id) if row.catalogue_item_id else None,
        saratov=row.catalogue_item_id in await saratov_snapshot_labels(session, set(labels)),
        locale=requested_locale(request, auth.user.preferred_locale or "en"),
    )


@router.patch("/wishlist/{wishlist_id}", response_model=WishlistResponse)
async def update_wishlist_item(
    wishlist_id: UUID, payload: WishlistUpdate, auth: UnsafeAuth, session: DBSession
) -> WishlistResponse:
    async with session.begin():
        row = await _owned_wishlist(
            session, owner_user_id=auth.user.id, wishlist_id=wishlist_id, lock=True
        )
        if row.fulfilled_at is not None:
            raise auth_error("WISHLIST_ALREADY_FULFILLED", status.HTTP_409_CONFLICT)
        values = payload.model_dump(exclude_unset=True)
        if row.catalogue_item_id is not None:
            immutable_snapshot_fields = {
                "name",
                "manufacturer",
                "model_number",
                "article_number",
                "series",
                "scale",
            }
            if immutable_snapshot_fields & values.keys():
                raise auth_error(
                    "WISHLIST_CATALOGUE_IDENTITY_IMMUTABLE",
                    status.HTTP_409_CONFLICT,
                )
        if "target_collection_id" in values:
            await _validate_target(session, auth.user.id, values["target_collection_id"])
        for key, value in values.items():
            setattr(row, key, value)
    return _wishlist_response(row)


@router.post("/wishlist/{wishlist_id}/dismiss", response_model=WishlistResponse)
async def dismiss_wishlist_item(
    wishlist_id: UUID, auth: UnsafeAuth, session: DBSession
) -> WishlistResponse:
    async with session.begin():
        row = await _owned_wishlist(
            session, owner_user_id=auth.user.id, wishlist_id=wishlist_id, lock=True
        )
        if row.fulfilled_at is not None:
            raise auth_error("WISHLIST_ALREADY_FULFILLED", status.HTTP_409_CONFLICT)
        row.dismissed_at = row.dismissed_at or utcnow()
    return _wishlist_response(row)


@router.post("/wishlist/{wishlist_id}/reactivate", response_model=WishlistResponse)
async def reactivate_wishlist_item(
    wishlist_id: UUID, auth: UnsafeAuth, session: DBSession
) -> WishlistResponse:
    async with session.begin():
        row = await _owned_wishlist(
            session, owner_user_id=auth.user.id, wishlist_id=wishlist_id, lock=True
        )
        if row.fulfilled_at is not None:
            raise auth_error(
                "WISHLIST_CORRECTION_REQUIRES_ITEM_RESOLUTION", status.HTTP_409_CONFLICT
            )
        if row.catalogue_item_id is not None and await session.scalar(
            select(WishlistItem.id).where(
                WishlistItem.user_id == auth.user.id,
                WishlistItem.catalogue_item_id == row.catalogue_item_id,
                WishlistItem.id != row.id,
                WishlistItem.fulfilled_at.is_(None),
                WishlistItem.dismissed_at.is_(None),
                WishlistItem.deleted_at.is_(None),
            )
        ):
            raise auth_error("WISHLIST_CATALOGUE_ALREADY_ACTIVE", status.HTTP_409_CONFLICT)
        row.dismissed_at = None
    return _wishlist_response(row)


@router.delete("/wishlist/{wishlist_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wishlist_item(wishlist_id: UUID, auth: UnsafeAuth, session: DBSession) -> None:
    async with session.begin():
        row = await _owned_wishlist(
            session, owner_user_id=auth.user.id, wishlist_id=wishlist_id, lock=True
        )
        if row.fulfilled_at is not None:
            raise auth_error("WISHLIST_FULFILLED_DELETE_FORBIDDEN", status.HTTP_409_CONFLICT)
        row.deleted_at = row.deleted_at or utcnow()


async def _catalogue_id_for_conversion(
    session: DBSession, catalogue_item_id: UUID | None
) -> UUID | None:
    if catalogue_item_id is None:
        return None
    catalogue_state = await session.scalar(
        select(CatalogueItem.editorial_state)
        .where(CatalogueItem.id == catalogue_item_id)
        .with_for_update(read=True)
    )
    return None if catalogue_state == "deleted" else catalogue_item_id


@router.post("/wishlist/{wishlist_id}/convert", response_model=WishlistConversionResponse)
async def convert_wishlist_item(
    wishlist_id: UUID,
    payload: WishlistConvert,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> WishlistConversionResponse:
    already_fulfilled = False
    async with session.begin():
        row = await _owned_wishlist(
            session, owner_user_id=auth.user.id, wishlist_id=wishlist_id, lock=True
        )
        if row.fulfilled_at is not None and row.fulfilled_collection_item_id is None:
            raise auth_error("WISHLIST_FULFILLED_ITEM_PURGED", status.HTTP_409_CONFLICT)
        if row.fulfilled_at is not None and row.fulfilled_collection_item_id is not None:
            item = (
                await session.execute(
                    select(CollectionItem).where(
                        CollectionItem.id == row.fulfilled_collection_item_id,
                        CollectionItem.owner_user_id == auth.user.id,
                    )
                )
            ).scalar_one()
            already_fulfilled = True
        else:
            if row.dismissed_at is not None:
                raise auth_error("WISHLIST_DISMISSED", status.HTTP_409_CONFLICT)
            if payload.existing_collection_item_id is not None:
                existing_item = (
                    await session.execute(
                        select(CollectionItem)
                        .where(
                            CollectionItem.id == payload.existing_collection_item_id,
                            CollectionItem.owner_user_id == auth.user.id,
                            CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                            CollectionItem.deleted_at.is_(None),
                        )
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if existing_item is None:
                    raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
                catalogue_item_id = await _catalogue_id_for_conversion(
                    session, row.catalogue_item_id
                )
                if catalogue_item_id is not None:
                    if existing_item.catalogue_item_id not in (None, catalogue_item_id):
                        raise auth_error(
                            "WISHLIST_CATALOGUE_ITEM_MISMATCH", status.HTTP_409_CONFLICT
                        )
                    existing_item.catalogue_item_id = catalogue_item_id
                row.fulfilled_at = utcnow()
                row.fulfilled_collection_item_id = existing_item.id
                audit(
                    session,
                    action="wishlist.fulfilled_existing",
                    target_user_id=auth.user.id,
                    resource_type="wishlist_item",
                    resource_id=row.id,
                    request_id=_request_id(request),
                    actor_user_id=auth.user.id,
                )
                await session.flush()
                return WishlistConversionResponse(
                    wishlist=_wishlist_response(row),
                    collection_item=await _owner_item_response(
                        request, session, auth.user.id, existing_item
                    ),
                    already_fulfilled=False,
                )
            target: Collection
            if payload.target_collection_id is not None:
                target = await _owned_collection(
                    session,
                    auth.user.id,
                    payload.target_collection_id,
                    lock=True,
                    active_required=True,
                )
            elif row.target_collection_id is not None:
                preferred_target = (
                    await session.execute(
                        select(Collection)
                        .where(
                            Collection.id == row.target_collection_id,
                            Collection.owner_user_id == auth.user.id,
                            Collection.archived_at.is_(None),
                        )
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if preferred_target is None:
                    target = await _owned_collection(
                        session,
                        auth.user.id,
                        auth.user.default_collection_id,
                        lock=True,
                        active_required=True,
                    )
                else:
                    target = preferred_target
            else:
                target = await _owned_collection(
                    session,
                    auth.user.id,
                    auth.user.default_collection_id,
                    lock=True,
                    active_required=True,
                )
            item = CollectionItem(
                owner_user_id=auth.user.id,
                collection_id=target.id,
                catalogue_item_id=await _catalogue_id_for_conversion(
                    session, row.catalogue_item_id
                ),
                name=row.name,
                lifecycle_status=LifecycleStatus.OWNED,
                holding_role=payload.holding_role or "collection",
                model_manufacturer=row.manufacturer,
                model_number=row.model_number,
                article_number=row.article_number,
                series=row.series,
                scale=row.scale,
                condition=payload.condition,
            )
            session.add(item)
            await session.flush()
            if payload.acquisition is not None:
                values = payload.acquisition.model_dump(exclude={"date"})
                values.update(_date_values(payload.acquisition.date, "date"))
                session.add(
                    Acquisition(collection_item_id=item.id, owner_user_id=auth.user.id, **values)
                )
            row.fulfilled_at = utcnow()
            row.fulfilled_collection_item_id = item.id
            audit(
                session,
                action="wishlist.fulfilled",
                target_user_id=auth.user.id,
                resource_type="wishlist_item",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
            await session.flush()
    return WishlistConversionResponse(
        wishlist=_wishlist_response(row),
        collection_item=await _owner_item_response(request, session, auth.user.id, item),
        already_fulfilled=already_fulfilled,
    )


@router.get("/search/items", response_model=PersonalSearchPage)
async def search_personal_items(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    scope: Literal["all", "selected"] | None = None,
    collection_id: Annotated[list[str] | None, Query(max_length=100)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    view: Literal["all", "current", "former", "archive", "deleted"] = "all",
    role: HoldingRoleValue | None = None,
    lifecycle: Literal["owned", "sold", "exchanged", "gifted", "lost", "disposed"] | None = None,
    disposition_type: Literal["sale", "exchange", "gift", "lost", "disposed", "other"]
    | None = None,
    has_valuation: bool | None = None,
    condition: ConditionValue | None = None,
    manufacturer: Annotated[str | None, Query(max_length=160)] = None,
    brand: Annotated[str | None, Query(max_length=160)] = None,
    series: Annotated[str | None, Query(max_length=160)] = None,
    scale: Annotated[str | None, Query(max_length=32)] = None,
    vehicle_type: Annotated[str | None, Query(max_length=100)] = None,
    category_id: UUID | None = None,
    tag_ids: Annotated[list[UUID] | None, Query(max_length=TAG_FILTER_MAX_COUNT)] = None,
    acquired_from: date | None = None,
    acquired_to: date | None = None,
    produced_from: date | None = None,
    produced_to: date | None = None,
    acquisition_date_state: Literal["known", "unknown", "missing"] | None = None,
    production_date_state: Literal["known", "unknown", "missing"] | None = None,
    model_number_exact: Annotated[str | None, Query(max_length=100)] = None,
    issue_number_exact: Annotated[str | None, Query(max_length=64)] = None,
    seller: Annotated[str | None, Query(max_length=200)] = None,
    seller_state: Literal["present", "missing"] | None = None,
    price_min: Annotated[Decimal | None, Query(ge=0)] = None,
    price_max: Annotated[Decimal | None, Query(ge=0)] = None,
    price_currency: Annotated[
        str | None, Query(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    ] = None,
    price_state: Literal["present", "missing"] | None = None,
    acquisition_state: Literal["present", "missing"] | None = None,
    sort: Literal["updated", "created"] = "updated",
    sort_by: Literal[
        "name",
        "created_at",
        "manufacturer",
        "model_number",
        "production_date",
        "acquisition_date",
        "acquisition_price",
        "seller",
    ]
    | None = None,
    sort_direction: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 24,
) -> PersonalSearchPage:
    if sort_by is not None and "sort" in request.query_params:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "PERSONAL_SEARCH_SORT_CONFLICT"},
        )
    collection_ids = await resolve_collection_scope(
        session,
        auth.user.id,
        scope=scope,
        raw_collection_ids=collection_id,
    )
    effective_sort = sort_by or ("created_at" if sort == "created" else "updated_at")
    result = await query_owner_items(
        session,
        auth.user.id,
        collection_ids=collection_ids,
        filters=OwnerItemFilters(
            view=view,
            role=role,
            lifecycle=lifecycle,
            disposition_type=disposition_type,
            has_valuation=has_valuation,
            q=q,
            condition=condition,
            manufacturer=manufacturer,
            brand=brand,
            series=series,
            scale=scale,
            vehicle_type=vehicle_type,
            category_id=category_id,
            tag_ids=tuple(tag_ids or ()),
            acquired_from=acquired_from,
            acquired_to=acquired_to,
            produced_from=produced_from,
            produced_to=produced_to,
            acquisition_date_state=acquisition_date_state,
            production_date_state=production_date_state,
            model_number_exact=model_number_exact,
            issue_number_exact=issue_number_exact,
            seller=seller,
            seller_state=seller_state,
            price_min=price_min,
            price_max=price_max,
            price_currency=price_currency,
            price_state=price_state,
            acquisition_state=acquisition_state,
            sort_by=effective_sort,
            sort_direction=sort_direction,
        ),
        page=page,
        page_size=page_size,
    )
    items = [item for item, _collection_name in result.rows]
    projections = await owner_image_projections(
        session,
        cast(ObjectStorage, request.app.state.storage),
        request.app.state.settings,
        owner_user_id=auth.user.id,
        items=items,
        derivative_kind="thumbnail",
    )
    locale = requested_locale(request, auth.user.preferred_locale or "en")
    saratov_ids = await saratov_copy_ids(session, items)
    return PersonalSearchPage(
        items=[
            PersonalSearchResult.model_validate(
                _personal_search_values(
                    item,
                    collection_name,
                    _item_response(
                        item,
                        image_projection=projections[item.id],
                        include_legacy_thumbnail=True,
                        saratov_ids=saratov_ids,
                        settings=request.app.state.settings,
                        locale=locale,
                    ),
                    locale,
                )
            )
            for item, collection_name in result.rows
        ],
        page=page,
        page_size=page_size,
        total=result.total,
        collection_count=result.collection_count,
        duplicate_count=result.duplicate_count,
    )


class ShelfRecovery(BaseModel):
    deleted_at: datetime
    purge_after: datetime
    deletion_generation_id: UUID | None


class ShelfCard(BaseModel):
    recovery: ShelfRecovery | None = Field(default=None, exclude_if=lambda value: value is None)
    catalogue_section_key: str | None = Field(default=None, exclude_if=lambda value: value is None)
    catalogue_selection: CatalogueSelection | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    id: UUID
    catalogue_item_id: UUID | None
    name: str
    manufacturer: str | None
    manufacturer_id: UUID | None
    scale: str | None
    issue_number: str | None
    model_number: str | None
    colour: str | None
    display_image: OwnerDisplayImageResponse | None


class ShelfPage(BaseModel):
    manufacturer_counts: dict[str, int] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description="Section matches per display label before maker filtering. Empty key for no maker.",
    )
    has_missing_manufacturer: bool | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    manufacturers: list[str] | None = Field(default=None, exclude_if=lambda value: value is None)
    items: list[ShelfCard]
    total: int


@router.get("/search/shelf", response_model=ShelfPage)
async def collection_shelf(
    request: Request,
    response: Response,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 48,
    section: ShelfView = "collection",
    q: Annotated[str, Query(max_length=200)] = "",
    manufacturer: Annotated[str, Query(max_length=240)] = "",
    sort: ShelfOrder = "catalogue",
    include_manufacturers: bool = False,
    missing_manufacturer: bool = False,
) -> ShelfPage:
    """One owner's copies in the selected garage section across active collections."""
    response.headers["Cache-Control"] = "private, no-store"
    rows, total, counts = await query_shelf(
        session,
        auth.user.id,
        section=section,
        locale=requested_locale(request, auth.user.preferred_locale or "en"),
        page=page,
        page_size=page_size,
        q=q,
        manufacturer=manufacturer,
        sort=sort,
        include_manufacturers=include_manufacturers,
        missing_manufacturer=missing_manufacturer,
    )
    items = [row.item for row in rows]
    images = await owner_image_projections(
        session,
        storage,
        request.app.state.settings,
        owner_user_id=auth.user.id,
        items=items,
        derivative_kind="gallery",
    )
    cards = []
    for row in rows:
        item = row.item
        cards.append(
            ShelfCard(
                id=item.id,
                name=item.name,
                catalogue_item_id=row.catalogue_id,
                catalogue_selection=saved_selection(item) if row.catalogue_id else None,
                manufacturer=row.manufacturer,
                catalogue_section_key=PUBLIC_MANUFACTURER_GROUP_SARATOV if row.saratov else None,
                manufacturer_id=None if row.saratov else row.manufacturer_id,
                scale=row.scale,
                issue_number=row.issue_number,
                model_number=item.model_number,
                colour=item.colour,
                display_image=images[item.id].display_image,
                recovery=ShelfRecovery(
                    deleted_at=item.deleted_at,
                    purge_after=item.purge_after,
                    deletion_generation_id=item.deletion_generation_id,
                )
                if section == "trash" and item.deleted_at and item.purge_after
                else None,
            )
        )
    return ShelfPage(
        items=cards,
        total=total,
        manufacturer_counts=counts,
        manufacturers=[name for name in counts if name] if counts is not None else None,
        has_missing_manufacturer="" in counts if counts is not None else None,
    )
