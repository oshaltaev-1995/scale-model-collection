"""Tenant-safe Wishlist and daily personal-search API."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.collections import (
    AcquisitionWrite,
    ItemResponse,
    _date_values,
    _item_response,
    _owned_collection,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Acquisition,
    Collection,
    CollectionItem,
    LifecycleStatus,
    Media,
    MediaDerivative,
    WishlistItem,
    WishlistPriority,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError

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
    scale: str | None
    desired_variant: str | None
    desired_condition: str | None
    maximum_price: Decimal | None
    currency: str | None
    priority: str
    notes: str | None
    target_collection_id: UUID | None
    state: WishlistState
    fulfilled_at: datetime | None
    fulfilled_collection_item_id: UUID | None
    dismissed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WishlistPage(BaseModel):
    items: list[WishlistResponse]
    page: int
    page_size: int
    total: int


class ConversionAcquisition(AcquisitionWrite):
    pass


class WishlistConvert(StrictRequest):
    target_collection_id: UUID | None = None
    holding_role: HoldingRoleValue = "collection"
    condition: (
        Literal["mint", "excellent", "good", "fair", "poor", "damaged", "unknown", "other"] | None
    ) = None
    acquisition: ConversionAcquisition | None = None


class WishlistConversionResponse(BaseModel):
    wishlist: WishlistResponse
    collection_item: ItemResponse
    already_fulfilled: bool


class PersonalSearchResult(BaseModel):
    id: UUID
    collection_id: UUID
    collection_name: str
    name: str
    model_manufacturer: str | None
    model_number: str | None
    article_number: str | None
    scale: str | None
    holding_role: str
    lifecycle_status: str
    archived_at: datetime | None
    primary_thumbnail_url: str | None
    primary_thumbnail_expires_at: datetime | None


class PersonalSearchPage(BaseModel):
    items: list[PersonalSearchResult]
    page: int
    page_size: int
    total: int


def _wishlist_state(row: WishlistItem) -> WishlistState:
    if row.fulfilled_at is not None:
        return "fulfilled"
    if row.dismissed_at is not None:
        return "dismissed"
    return "active"


def _wishlist_response(row: WishlistItem) -> WishlistResponse:
    return WishlistResponse(
        id=row.id,
        name=row.name,
        manufacturer=row.manufacturer,
        model_number=row.model_number,
        article_number=row.article_number,
        scale=row.scale,
        desired_variant=row.desired_variant,
        desired_condition=row.desired_condition,
        maximum_price=row.maximum_price,
        currency=row.currency,
        priority=row.priority,
        notes=row.notes,
        target_collection_id=row.target_collection_id,
        state=_wishlist_state(row),
        fulfilled_at=row.fulfilled_at,
        fulfilled_collection_item_id=row.fulfilled_collection_item_id,
        dismissed_at=row.dismissed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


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
    auth: CurrentAuth,
    session: DBSession,
    state: WishlistState = "active",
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
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        predicates.append(
            or_(
                WishlistItem.name.ilike(pattern, escape="\\"),
                WishlistItem.manufacturer.ilike(pattern, escape="\\"),
                WishlistItem.model_number.ilike(pattern, escape="\\"),
                WishlistItem.article_number.ilike(pattern, escape="\\"),
                WishlistItem.notes.ilike(pattern, escape="\\"),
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
    return WishlistPage(
        items=[_wishlist_response(row) for row in rows], page=page, page_size=page_size, total=total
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


@router.get("/wishlist/{wishlist_id}", response_model=WishlistResponse)
async def get_wishlist_item(
    wishlist_id: UUID, auth: CurrentAuth, session: DBSession
) -> WishlistResponse:
    return _wishlist_response(
        await _owned_wishlist(session, owner_user_id=auth.user.id, wishlist_id=wishlist_id)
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
                name=row.name,
                lifecycle_status=LifecycleStatus.OWNED,
                holding_role=payload.holding_role,
                model_manufacturer=row.manufacturer,
                model_number=row.model_number,
                article_number=row.article_number,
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
        collection_item=_item_response(item),
        already_fulfilled=already_fulfilled,
    )


@router.get("/search/items", response_model=PersonalSearchPage)
async def search_personal_items(
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    q: Annotated[str | None, Query(max_length=200)] = None,
    view: Literal["all", "current", "former", "archive"] = "all",
    role: HoldingRoleValue | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 24,
) -> PersonalSearchPage:
    predicates: list[ColumnElement[bool]] = [
        CollectionItem.owner_user_id == auth.user.id,
        CollectionItem.deleted_at.is_(None),
    ]
    if view == "current":
        predicates.extend(
            [
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
            ]
        )
    elif view == "former":
        predicates.extend(
            [
                CollectionItem.lifecycle_status != LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
            ]
        )
    elif view == "archive":
        predicates.append(CollectionItem.archived_at.is_not(None))
    if role:
        predicates.append(CollectionItem.holding_role == role)
    if q and (term := q.strip()):
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        predicates.append(
            or_(
                CollectionItem.name.ilike(pattern, escape="\\"),
                CollectionItem.model_manufacturer.ilike(pattern, escape="\\"),
                CollectionItem.model_number.ilike(pattern, escape="\\"),
                CollectionItem.article_number.ilike(pattern, escape="\\"),
                CollectionItem.private_notes.ilike(pattern, escape="\\"),
            )
        )
    total = int(
        (await session.scalar(select(func.count()).select_from(CollectionItem).where(*predicates)))
        or 0
    )
    rows = (
        await session.execute(
            select(CollectionItem, Collection.name, MediaDerivative.storage_key)
            .join(
                Collection,
                and_(
                    Collection.id == CollectionItem.collection_id,
                    Collection.owner_user_id == auth.user.id,
                ),
            )
            .outerjoin(
                Media,
                and_(
                    Media.collection_item_id == CollectionItem.id,
                    Media.owner_user_id == auth.user.id,
                    Media.is_primary.is_(True),
                    Media.processing_status == "ready",
                    Media.deleted_at.is_(None),
                ),
            )
            .outerjoin(
                MediaDerivative,
                and_(MediaDerivative.media_id == Media.id, MediaDerivative.kind == "thumbnail"),
            )
            .where(*predicates)
            .order_by(CollectionItem.updated_at.desc(), CollectionItem.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    storage = cast(ObjectStorage, request.app.state.storage)
    settings = cast(Settings, request.app.state.settings)
    grants: list[tuple[str | None, datetime | None]] = []
    try:
        for _item, _collection_name, storage_key in rows:
            if storage_key is None:
                grants.append((None, None))
            else:
                grant = await storage.create_read_grant(
                    key=storage_key, expires_seconds=settings.s3_read_grant_seconds
                )
                grants.append((grant.url, grant.expires_at))
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    return PersonalSearchPage(
        items=[
            PersonalSearchResult(
                id=item.id,
                collection_id=item.collection_id,
                collection_name=collection_name,
                name=item.name,
                model_manufacturer=item.model_manufacturer,
                model_number=item.model_number,
                article_number=item.article_number,
                scale=item.scale,
                holding_role=item.holding_role,
                lifecycle_status=item.lifecycle_status,
                archived_at=item.archived_at,
                primary_thumbnail_url=grant[0],
                primary_thumbnail_expires_at=grant[1],
            )
            for (item, collection_name, _storage_key), grant in zip(rows, grants, strict=True)
        ],
        page=page,
        page_size=page_size,
        total=total,
    )
