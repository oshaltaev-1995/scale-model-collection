"""Phase 2 collection, personal-item, acquisition, packaging, and characteristic API."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import (
    Numeric,
    and_,
    asc,
    case,
    delete,
    desc,
    func,
    or_,
    select,
    update,
)
from sqlalchemy import cast as sql_cast
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_matching import clear_catalogue_match_dismissal
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.collection_domain import next_collection_slug
from scale_model_collection.models import (
    Acquisition,
    CatalogueItem,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    Disposition,
    ExportJob,
    HoldingRole,
    ImportJob,
    ItemCharacteristicValue,
    LifecycleStatus,
    PackagingRecord,
    User,
    Valuation,
)
from scale_model_collection.personal_image_projection import (
    OwnerDisplayImageResponse,
    OwnerImageProjectionResponse,
    OwnerPersonalMediaSummaryResponse,
    empty_owner_image_projection,
    owner_image_projections,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage
from scale_model_collection.tag_domain import TAG_FILTER_MAX_COUNT, item_tag_filter_predicates

router = APIRouter(prefix="/api/v1", tags=["collections"])

DatePrecisionValue = Literal["exact_day", "month", "year", "range", "approximate", "unknown"]
ConditionValue = Literal["mint", "excellent", "good", "fair", "poor", "damaged", "unknown", "other"]
CharacteristicType = Literal["text", "number", "boolean", "date", "select", "multi_select"]
PackagingPresenceValue = Literal["present", "none", "unknown"]
PackagingKindValue = Literal["original", "replacement", "unknown"]
PackagingConditionValue = Literal["normal", "damaged", "unknown"]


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
    cleaned = value.strip()
    return cleaned or None


def _personal_item_text_predicate(value: str | None) -> ColumnElement[bool] | None:
    """Build the shared owner-private item text predicate."""

    if not value or not (term := value.strip()):
        return None
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    return or_(
        CollectionItem.name.ilike(pattern, escape="\\"),
        CollectionItem.prototype_brand.ilike(pattern, escape="\\"),
        CollectionItem.prototype_model.ilike(pattern, escape="\\"),
        CollectionItem.model_manufacturer.ilike(pattern, escape="\\"),
        CollectionItem.model_number.ilike(pattern, escape="\\"),
        CollectionItem.issue_number.ilike(pattern, escape="\\"),
        CollectionItem.article_number.ilike(pattern, escape="\\"),
        CollectionItem.series.ilike(pattern, escape="\\"),
        CollectionItem.scale.ilike(pattern, escape="\\"),
        CollectionItem.vehicle_type.ilike(pattern, escape="\\"),
        CollectionItem.description.ilike(pattern, escape="\\"),
        CollectionItem.private_notes.ilike(pattern, escape="\\"),
    )


def _normalized_text_filter(column: Any, value: str | None) -> ColumnElement[bool] | None:
    """Compare user-entered scalar metadata as trimmed, case-insensitive exact text."""

    if not value or not (cleaned := value.strip()):
        return None
    return func.lower(func.btrim(column)) == cleaned.lower()


class HistoricalDate(StrictRequest):
    start: date | None = None
    end: date | None = None
    precision: DatePrecisionValue
    display_text: str | None = Field(default=None, max_length=160)

    @field_validator("display_text")
    @classmethod
    def clean_display(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_boundaries(self) -> HistoricalDate:
        if self.end is not None and self.start is None:
            raise ValueError("end requires start")
        if self.start is not None and self.end is not None and self.end < self.start:
            raise ValueError("end must not precede start")
        if self.precision == "unknown":
            if self.start is not None or self.end is not None:
                raise ValueError("unknown dates cannot have boundaries")
            return self
        if self.start is None:
            raise ValueError("known dates require a start boundary")
        if self.precision == "exact_day" and self.end not in {None, self.start}:
            raise ValueError("exact dates have one day")
        if self.precision == "month":
            if self.start.day != 1 or self.end is None:
                raise ValueError("month requires first and last day boundaries")
            next_month = date(self.end.year + (self.end.month == 12), (self.end.month % 12) + 1, 1)
            if self.end != next_month.fromordinal(next_month.toordinal() - 1):
                raise ValueError("month end is not canonical")
        if self.precision == "year":
            if self.end is None or self.start != date(self.start.year, 1, 1):
                raise ValueError("year requires January 1 and December 31 boundaries")
            if self.end != date(self.start.year, 12, 31):
                raise ValueError("year boundaries must be in one calendar year")
        if self.precision == "range" and self.end is None:
            raise ValueError("range requires both boundaries")
        if self.precision == "approximate" and not self.display_text:
            raise ValueError("approximate dates require display text")
        return self


class CollectionCreate(StrictRequest):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)

    _name = field_validator("name")(_clean_required)
    _description = field_validator("description")(_clean_optional)


class CollectionUpdate(StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)

    _name = field_validator("name")(_clean_optional)
    _description = field_validator("description")(_clean_optional)

    @model_validator(mode="after")
    def reject_null_name(self) -> CollectionUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class CollectionResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_default: bool
    slug: str
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    visibility: Literal["private", "public"]
    item_count: int = 0
    duplicate_count: int = 0


class CategoryWrite(StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = Field(default=0, ge=0, le=100_000)

    _name = field_validator("name")(_clean_required)


class CategoryUpdate(StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    sort_order: int | None = Field(default=None, ge=0, le=100_000)
    is_active: bool | None = None

    _name = field_validator("name")(_clean_optional)

    @model_validator(mode="after")
    def reject_null_name(self) -> CategoryUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class CategoryResponse(BaseModel):
    id: UUID
    collection_id: UUID
    name: str
    sort_order: int
    is_active: bool


class CharacteristicDefinitionWrite(StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    value_type: CharacteristicType
    options: list[str] | None = Field(default=None, max_length=100)
    sort_order: int = Field(default=0, ge=0, le=100_000)

    _name = field_validator("name")(_clean_required)

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [_clean_required(option) for option in value]
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("options must be unique")
        return cleaned

    @model_validator(mode="after")
    def validate_options(self) -> CharacteristicDefinitionWrite:
        option_type = self.value_type in {"select", "multi_select"}
        if option_type and not self.options:
            raise ValueError("select definitions require options")
        if not option_type and self.options is not None:
            raise ValueError("only select definitions have options")
        return self


class CharacteristicDefinitionUpdate(StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    options: list[str] | None = Field(default=None, max_length=100)
    sort_order: int | None = Field(default=None, ge=0, le=100_000)
    is_active: bool | None = None

    _name = field_validator("name")(_clean_optional)

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [_clean_required(option) for option in value]
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("options must be unique")
        return cleaned

    @model_validator(mode="after")
    def reject_null_name(self) -> CharacteristicDefinitionUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class CharacteristicDefinitionResponse(BaseModel):
    id: UUID
    collection_id: UUID
    name: str
    value_type: str
    options: list[str] | None
    sort_order: int
    is_active: bool


class ItemWriteFields(StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=240)
    vehicle_type: str | None = Field(default=None, max_length=100)
    prototype_brand: str | None = Field(default=None, max_length=160)
    prototype_model: str | None = Field(default=None, max_length=200)
    model_manufacturer: str | None = Field(default=None, max_length=160)
    model_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    article_number: str | None = Field(default=None, max_length=100)
    series: str | None = Field(default=None, max_length=160)
    scale: str | None = Field(default=None, max_length=32)
    colour: str | None = Field(default=None, max_length=100)
    colour_hex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    production_date: HistoricalDate | None = None
    condition: ConditionValue | None = None
    category_id: UUID | None = None
    description: str | None = Field(default=None, max_length=50_000)
    private_notes: str | None = Field(default=None, max_length=100_000)

    @field_validator(
        "name",
        "vehicle_type",
        "prototype_brand",
        "prototype_model",
        "model_manufacturer",
        "model_number",
        "issue_number",
        "article_number",
        "series",
        "scale",
        "colour",
        "description",
        "private_notes",
    )
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("colour_hex")
    @classmethod
    def normalize_colour_hex(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class ItemCreate(ItemWriteFields):
    name: str = Field(min_length=1, max_length=240)
    catalogue_item_id: UUID | None = None

    @field_validator("name")
    @classmethod
    def required_name(cls, value: str) -> str:
        return _clean_required(value)


class ItemUpdate(ItemWriteFields):
    @model_validator(mode="after")
    def reject_null_name(self) -> ItemUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class ItemResponse(BaseModel):
    id: UUID
    collection_id: UUID
    catalogue_item_id: UUID | None
    name: str
    lifecycle_status: str
    holding_role: str
    visibility: Literal["private", "public"]
    vehicle_type: str | None
    prototype_brand: str | None
    prototype_model: str | None
    model_manufacturer: str | None
    model_number: str | None
    issue_number: str | None
    article_number: str | None
    series: str | None
    scale: str | None
    colour: str | None
    colour_hex: str | None
    production_date: HistoricalDate | None
    condition: str | None
    category_id: UUID | None
    description: str | None
    private_notes: str | None
    archived_at: datetime | None
    deleted_at: datetime | None
    purge_after: datetime | None
    primary_media_id: UUID | None = None
    primary_thumbnail_url: str | None = None
    primary_thumbnail_expires_at: datetime | None = None
    display_image: OwnerDisplayImageResponse | None = None
    display_delivery_state: Literal["ready", "unavailable", "none"] = "none"
    personal_media_state: Literal["ready", "processing", "failed", "none"] = "none"
    personal_media_summary: OwnerPersonalMediaSummaryResponse = Field(
        default_factory=OwnerPersonalMediaSummaryResponse
    )


class ItemPage(BaseModel):
    items: list[ItemResponse]
    page: int
    page_size: int
    total: int


class HoldingRoleWrite(StrictRequest):
    holding_role: Literal["collection", "duplicate"]


class CatalogueLinkWrite(StrictRequest):
    catalogue_item_id: UUID | None


class AcquisitionWrite(StrictRequest):
    acquisition_type: Literal["purchase", "gift", "exchange", "inheritance", "other"]
    date: HistoricalDate | None = None
    seller_name: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    price: Decimal | None = Field(default=None, ge=0, max_digits=20, decimal_places=4)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("seller_name", "source", "currency", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_money(self) -> AcquisitionWrite:
        if (self.price is None) != (self.currency is None):
            raise ValueError("price and currency must be supplied together")
        if self.currency:
            self.currency = self.currency.upper()
        return self


class AcquisitionResponse(AcquisitionWrite):
    id: UUID
    collection_item_id: UUID


class PackagingWrite(StrictRequest):
    presence: PackagingPresenceValue
    kind: PackagingKindValue
    condition: PackagingConditionValue
    description: str | None = Field(default=None, max_length=50_000)
    acquired_date: HistoricalDate | None = None
    seller_name: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    acquisition_price: Decimal | None = Field(default=None, ge=0, max_digits=20, decimal_places=4)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("description", "seller_name", "source", "currency", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_money(self) -> PackagingWrite:
        if (self.acquisition_price is None) != (self.currency is None):
            raise ValueError("price and currency must be supplied together")
        if self.currency:
            self.currency = self.currency.upper()
        if self.presence != "present" and (self.kind != "unknown" or self.condition != "unknown"):
            raise ValueError("kind and condition must be unknown unless packaging is present")
        return self


class PackagingResponse(PackagingWrite):
    id: UUID
    collection_item_id: UUID
    voided_at: datetime | None
    void_reason: str | None
    created_at: datetime
    updated_at: datetime
    is_current: bool


class PackagingVoidCommand(StrictRequest):
    reason: str = Field(min_length=1, max_length=500)
    confirmed: Literal[True]

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned


class CharacteristicValueWrite(StrictRequest):
    definition_id: UUID
    value: Any


class CharacteristicValuesWrite(StrictRequest):
    values: list[CharacteristicValueWrite] = Field(max_length=200)


class CharacteristicValueResponse(BaseModel):
    definition_id: UUID
    value: Any


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _date_from_columns(row: object, prefix: str) -> HistoricalDate | None:
    precision = getattr(row, f"{prefix}_precision")
    if precision is None:
        return None
    return HistoricalDate(
        start=getattr(row, f"{prefix}_start"),
        end=getattr(row, f"{prefix}_end"),
        precision=precision,
        display_text=getattr(row, f"{prefix}_display_text"),
    )


def _date_values(value: HistoricalDate | None, prefix: str) -> dict[str, object | None]:
    return {
        f"{prefix}_start": value.start if value else None,
        f"{prefix}_end": value.end if value else None,
        f"{prefix}_precision": value.precision if value else None,
        f"{prefix}_display_text": value.display_text if value else None,
    }


def _collection_response(row: Collection, counts: tuple[int, int] = (0, 0)) -> CollectionResponse:
    return CollectionResponse(
        id=row.id,
        name=row.name,
        description=row.description,
        is_default=row.is_default,
        slug=row.slug,
        created_at=row.created_at,
        updated_at=row.updated_at,
        archived_at=row.archived_at,
        visibility=cast(Literal["private", "public"], row.visibility),
        item_count=counts[0],
        duplicate_count=counts[1],
    )


def _item_response(
    item: CollectionItem,
    *,
    image_projection: OwnerImageProjectionResponse | None = None,
    include_legacy_thumbnail: bool = False,
) -> ItemResponse:
    projection = image_projection or empty_owner_image_projection()
    personal = (
        projection.display_image
        if projection.display_image is not None
        and projection.display_image.source == "personal"
        and projection.display_image.is_primary is True
        else None
    )
    return ItemResponse(
        id=item.id,
        collection_id=item.collection_id,
        catalogue_item_id=item.catalogue_item_id,
        name=item.name,
        lifecycle_status=item.lifecycle_status,
        holding_role=item.holding_role,
        visibility=cast(Literal["private", "public"], item.visibility),
        vehicle_type=item.vehicle_type,
        prototype_brand=item.prototype_brand,
        prototype_model=item.prototype_model,
        model_manufacturer=item.model_manufacturer,
        model_number=item.model_number,
        issue_number=item.issue_number,
        article_number=item.article_number,
        series=item.series,
        scale=item.scale,
        colour=item.colour,
        colour_hex=item.colour_hex,
        production_date=_date_from_columns(item, "production"),
        condition=item.condition,
        category_id=item.category_id,
        description=item.description,
        private_notes=item.private_notes,
        archived_at=item.archived_at,
        deleted_at=item.deleted_at,
        purge_after=item.purge_after,
        primary_media_id=personal.media_id if personal is not None else None,
        primary_thumbnail_url=(
            personal.url if include_legacy_thumbnail and personal is not None else None
        ),
        primary_thumbnail_expires_at=(
            personal.url_expires_at if include_legacy_thumbnail and personal is not None else None
        ),
        display_image=projection.display_image,
        display_delivery_state=projection.display_delivery_state,
        personal_media_state=projection.personal_media_state,
        personal_media_summary=projection.personal_media_summary,
    )


async def _owner_item_response(
    request: Request,
    session: AsyncSession,
    owner_user_id: UUID,
    item: CollectionItem,
    *,
    derivative_kind: Literal["thumbnail", "detail"] = "detail",
    include_legacy_thumbnail: bool = False,
) -> ItemResponse:
    """Return mutation state with the same authoritative owner image projection as GET.

    Item mutations used to serialize the projection defaults, which made a valid
    Catalogue fallback disappear until a later read.  Resolve the committed item
    once instead of asking clients to preserve potentially stale image facts.
    """

    projections = await owner_image_projections(
        session,
        cast(ObjectStorage, request.app.state.storage),
        request.app.state.settings,
        owner_user_id=owner_user_id,
        items=[item],
        derivative_kind=derivative_kind,
    )
    return _item_response(
        item,
        image_projection=projections[item.id],
        include_legacy_thumbnail=include_legacy_thumbnail,
    )


async def _owned_collection(
    session: AsyncSession,
    owner_user_id: UUID,
    collection_id: UUID,
    *,
    lock: bool = False,
    active_required: bool = False,
) -> Collection:
    statement = select(Collection).where(
        Collection.id == collection_id, Collection.owner_user_id == owner_user_id
    )
    if lock:
        statement = statement.with_for_update()
    value = (await session.execute(statement)).scalar_one_or_none()
    if value is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if active_required and value.archived_at is not None:
        raise auth_error("COLLECTION_ARCHIVED_TARGET_FORBIDDEN", status.HTTP_409_CONFLICT)
    return value


async def _owned_item(
    session: AsyncSession,
    owner_user_id: UUID,
    item_id: UUID,
    *,
    lock: bool = False,
    include_deleted: bool = False,
) -> CollectionItem:
    predicates: list[ColumnElement[bool]] = [
        CollectionItem.id == item_id,
        CollectionItem.owner_user_id == owner_user_id,
    ]
    if not include_deleted:
        predicates.append(CollectionItem.deleted_at.is_(None))
    statement = select(CollectionItem).where(*predicates)
    if lock:
        statement = statement.with_for_update()
    value = (await session.execute(statement)).scalar_one_or_none()
    if value is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return value


async def _active_category(
    session: AsyncSession, owner_user_id: UUID, collection_id: UUID, category_id: UUID
) -> CollectionCategory:
    value = (
        await session.execute(
            select(CollectionCategory).where(
                CollectionCategory.id == category_id,
                CollectionCategory.collection_id == collection_id,
                CollectionCategory.owner_user_id == owner_user_id,
                CollectionCategory.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if value is None:
        raise auth_error("ITEM_CATEGORY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    return value


def _translate_integrity(error: IntegrityError) -> HTTPException:
    constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", "")
    codes = {
        "uq_collection_categories_name": "CATEGORY_NAME_CONFLICT",
        "uq_characteristic_definitions_name": "CHARACTERISTIC_NAME_CONFLICT",
    }
    return auth_error(codes.get(constraint, "RESOURCE_CONFLICT"), status.HTTP_409_CONFLICT)


@router.get("/collections", response_model=list[CollectionResponse])
async def list_collections(auth: CurrentAuth, session: DBSession) -> list[CollectionResponse]:
    rows = (
        await session.execute(
            select(
                Collection,
                func.count(CollectionItem.id).filter(
                    CollectionItem.holding_role == HoldingRole.COLLECTION,
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                ),
                func.count(CollectionItem.id).filter(
                    CollectionItem.holding_role == HoldingRole.DUPLICATE,
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.archived_at.is_(None),
                    CollectionItem.deleted_at.is_(None),
                ),
            )
            .outerjoin(
                CollectionItem,
                (CollectionItem.collection_id == Collection.id)
                & (CollectionItem.owner_user_id == auth.user.id),
            )
            .where(Collection.owner_user_id == auth.user.id)
            .group_by(Collection.id)
            .order_by(Collection.is_default.desc(), Collection.created_at, Collection.id)
        )
    ).all()
    return [_collection_response(row, (curated, duplicate)) for row, curated, duplicate in rows]


@router.post("/collections", status_code=status.HTTP_201_CREATED, response_model=CollectionResponse)
async def create_collection(
    payload: CollectionCreate, request: Request, auth: UnsafeAuth, session: DBSession
) -> CollectionResponse:
    async with session.begin():
        await session.execute(select(User.id).where(User.id == auth.user.id).with_for_update())
        row = Collection(
            owner_user_id=auth.user.id,
            name=payload.name,
            slug=await next_collection_slug(session, auth.user.id, payload.name),
            description=payload.description,
            is_default=False,
        )
        session.add(row)
        await session.flush()
        audit(
            session,
            action="collection.created",
            target_user_id=auth.user.id,
            resource_type="collection",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _collection_response(row)


@router.get("/collections/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: UUID, auth: CurrentAuth, session: DBSession
) -> CollectionResponse:
    return _collection_response(await _owned_collection(session, auth.user.id, collection_id))


@router.patch("/collections/{collection_id}", response_model=CollectionResponse)
async def update_collection(
    collection_id: UUID,
    payload: CollectionUpdate,
    auth: UnsafeAuth,
    session: DBSession,
) -> CollectionResponse:
    async with session.begin():
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
    return _collection_response(row)


@router.post("/collections/{collection_id}/archive", response_model=CollectionResponse)
async def archive_collection(
    collection_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CollectionResponse:
    """Archive a non-default collection without changing its items or history."""

    async with session.begin():
        owner = (
            await session.execute(select(User).where(User.id == auth.user.id).with_for_update())
        ).scalar_one()
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        if row.is_default or owner.default_collection_id == row.id:
            raise auth_error("COLLECTION_DEFAULT_ARCHIVE_FORBIDDEN", status.HTTP_409_CONFLICT)
        if row.archived_at is None:
            row.archived_at = utcnow()
            audit(
                session,
                action="collection.archived",
                target_user_id=auth.user.id,
                resource_type="collection",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return _collection_response(row)


@router.post("/collections/{collection_id}/restore", response_model=CollectionResponse)
async def restore_collection(
    collection_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CollectionResponse:
    """Restore an archived collection; repeated restoration is idempotent."""

    async with session.begin():
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        if row.archived_at is not None:
            row.archived_at = None
            audit(
                session,
                action="collection.restored",
                target_user_id=auth.user.id,
                resource_type="collection",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return _collection_response(row)


@router.post("/collections/{collection_id}/default", response_model=CollectionResponse)
async def set_default_collection(
    collection_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CollectionResponse:
    async with session.begin():
        owner = (
            await session.execute(select(User).where(User.id == auth.user.id).with_for_update())
        ).scalar_one()
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        if row.archived_at is not None:
            raise auth_error("COLLECTION_ARCHIVED_DEFAULT_FORBIDDEN", status.HTTP_409_CONFLICT)
        await session.execute(
            update(Collection)
            .where(Collection.owner_user_id == auth.user.id, Collection.id != row.id)
            .values(is_default=False)
        )
        row.is_default = True
        owner.default_collection_id = row.id
        audit(
            session,
            action="collection.default_changed",
            target_user_id=auth.user.id,
            resource_type="collection",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return _collection_response(row)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    collection_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> None:
    """Delete only an owned, empty, non-default collection."""

    async with session.begin():
        owner = (
            await session.execute(select(User).where(User.id == auth.user.id).with_for_update())
        ).scalar_one()
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        if row.is_default or owner.default_collection_id == row.id:
            raise auth_error("COLLECTION_DEFAULT_DELETE_FORBIDDEN", status.HTTP_409_CONFLICT)
        item_count = await session.scalar(
            select(func.count())
            .select_from(CollectionItem)
            .where(
                CollectionItem.owner_user_id == auth.user.id,
                CollectionItem.collection_id == row.id,
            )
        )
        if item_count:
            raise auth_error("COLLECTION_NOT_EMPTY", status.HTTP_409_CONFLICT)
        transfer_count = await session.scalar(
            select(func.count()).select_from(
                select(ImportJob.id)
                .where(
                    ImportJob.owner_user_id == auth.user.id,
                    ImportJob.target_collection_id == row.id,
                )
                .union_all(
                    select(ExportJob.id).where(
                        ExportJob.owner_user_id == auth.user.id,
                        ExportJob.collection_id == row.id,
                    )
                )
                .subquery()
            )
        )
        if transfer_count:
            raise auth_error("COLLECTION_TRANSFER_HISTORY_EXISTS", status.HTTP_409_CONFLICT)
        audit(
            session,
            action="collection.deleted",
            target_user_id=auth.user.id,
            resource_type="collection",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
        await session.delete(row)


@router.get("/collections/{collection_id}/categories", response_model=list[CategoryResponse])
async def list_categories(
    collection_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[CategoryResponse]:
    await _owned_collection(session, auth.user.id, collection_id)
    rows = (
        await session.execute(
            select(CollectionCategory)
            .where(
                CollectionCategory.collection_id == collection_id,
                CollectionCategory.owner_user_id == auth.user.id,
            )
            .order_by(CollectionCategory.sort_order, CollectionCategory.name)
        )
    ).scalars()
    return [CategoryResponse.model_validate(row, from_attributes=True) for row in rows]


@router.post(
    "/collections/{collection_id}/categories",
    status_code=status.HTTP_201_CREATED,
    response_model=CategoryResponse,
)
async def create_category(
    collection_id: UUID, payload: CategoryWrite, auth: UnsafeAuth, session: DBSession
) -> CategoryResponse:
    try:
        async with session.begin():
            await _owned_collection(session, auth.user.id, collection_id)
            row = CollectionCategory(
                collection_id=collection_id, owner_user_id=auth.user.id, **payload.model_dump()
            )
            session.add(row)
            await session.flush()
    except IntegrityError as exc:
        raise _translate_integrity(exc) from exc
    return CategoryResponse.model_validate(row, from_attributes=True)


@router.patch(
    "/collections/{collection_id}/categories/{category_id}", response_model=CategoryResponse
)
async def update_category(
    collection_id: UUID,
    category_id: UUID,
    payload: CategoryUpdate,
    auth: UnsafeAuth,
    session: DBSession,
) -> CategoryResponse:
    try:
        async with session.begin():
            row = (
                await session.execute(
                    select(CollectionCategory)
                    .where(
                        CollectionCategory.id == category_id,
                        CollectionCategory.collection_id == collection_id,
                        CollectionCategory.owner_user_id == auth.user.id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            for key, value in payload.model_dump(exclude_unset=True).items():
                setattr(row, key, value)
    except IntegrityError as exc:
        raise _translate_integrity(exc) from exc
    return CategoryResponse.model_validate(row, from_attributes=True)


def _definition_response(row: CharacteristicDefinition) -> CharacteristicDefinitionResponse:
    return CharacteristicDefinitionResponse(
        id=row.id,
        collection_id=row.collection_id,
        name=row.name,
        value_type=row.value_type,
        options=row.options_json,
        sort_order=row.sort_order,
        is_active=row.is_active,
    )


@router.get(
    "/collections/{collection_id}/characteristics",
    response_model=list[CharacteristicDefinitionResponse],
)
async def list_characteristics(
    collection_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[CharacteristicDefinitionResponse]:
    await _owned_collection(session, auth.user.id, collection_id)
    rows = (
        await session.execute(
            select(CharacteristicDefinition)
            .where(
                CharacteristicDefinition.collection_id == collection_id,
                CharacteristicDefinition.owner_user_id == auth.user.id,
            )
            .order_by(CharacteristicDefinition.sort_order, CharacteristicDefinition.name)
        )
    ).scalars()
    return [_definition_response(row) for row in rows]


@router.post(
    "/collections/{collection_id}/characteristics",
    status_code=status.HTTP_201_CREATED,
    response_model=CharacteristicDefinitionResponse,
)
async def create_characteristic(
    collection_id: UUID,
    payload: CharacteristicDefinitionWrite,
    auth: UnsafeAuth,
    session: DBSession,
) -> CharacteristicDefinitionResponse:
    try:
        async with session.begin():
            await _owned_collection(session, auth.user.id, collection_id)
            row = CharacteristicDefinition(
                collection_id=collection_id,
                owner_user_id=auth.user.id,
                name=payload.name,
                value_type=payload.value_type,
                options_json=payload.options,
                sort_order=payload.sort_order,
            )
            session.add(row)
            await session.flush()
    except IntegrityError as exc:
        raise _translate_integrity(exc) from exc
    return _definition_response(row)


@router.patch(
    "/collections/{collection_id}/characteristics/{definition_id}",
    response_model=CharacteristicDefinitionResponse,
)
async def update_characteristic(
    collection_id: UUID,
    definition_id: UUID,
    payload: CharacteristicDefinitionUpdate,
    auth: UnsafeAuth,
    session: DBSession,
) -> CharacteristicDefinitionResponse:
    try:
        async with session.begin():
            row = (
                await session.execute(
                    select(CharacteristicDefinition)
                    .where(
                        CharacteristicDefinition.id == definition_id,
                        CharacteristicDefinition.collection_id == collection_id,
                        CharacteristicDefinition.owner_user_id == auth.user.id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
            values = payload.model_dump(exclude_unset=True)
            if "options" in values:
                if row.value_type not in {"select", "multi_select"} or not values["options"]:
                    raise auth_error(
                        "CHARACTERISTIC_OPTIONS_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
                    )
                row.options_json = values.pop("options")
            for key, value in values.items():
                setattr(row, key, value)
    except IntegrityError as exc:
        raise _translate_integrity(exc) from exc
    return _definition_response(row)


async def _apply_item_fields(
    session: AsyncSession,
    item: CollectionItem,
    payload: ItemWriteFields,
    owner_user_id: UUID,
) -> None:
    values = payload.model_dump(exclude_unset=True)
    has_production = "production_date" in payload.model_fields_set
    if has_production:
        values.pop("production_date", None)
    if (
        "category_id" in values
        and values["category_id"] is not None
        and values["category_id"] != item.category_id
    ):
        await _active_category(session, owner_user_id, item.collection_id, values["category_id"])
    for key, value in values.items():
        setattr(item, key, value)
    if has_production:
        for key, value in _date_values(payload.production_date, "production").items():
            setattr(item, key, value)


@router.post(
    "/collections/{collection_id}/items",
    status_code=status.HTTP_201_CREATED,
    response_model=ItemResponse,
)
async def create_item(
    collection_id: UUID,
    payload: ItemCreate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        await _owned_collection(
            session, auth.user.id, collection_id, lock=True, active_required=True
        )
        if payload.catalogue_item_id is not None:
            catalogue_item = await session.scalar(
                select(CatalogueItem).where(
                    CatalogueItem.id == payload.catalogue_item_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
            )
            if catalogue_item is None:
                raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        item = CollectionItem(
            owner_user_id=auth.user.id,
            collection_id=collection_id,
            name=payload.name,
            lifecycle_status=LifecycleStatus.OWNED,
            holding_role=HoldingRole.COLLECTION,
            catalogue_item_id=payload.catalogue_item_id,
        )
        session.add(item)
        await _apply_item_fields(session, item, payload, auth.user.id)
        await session.flush()
        audit(
            session,
            action="item.created",
            target_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=item.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return await _owner_item_response(request, session, auth.user.id, item)


@router.get("/collections/{collection_id}/items", response_model=ItemPage)
async def list_items(
    collection_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    role: Literal["collection", "duplicate"] | None = None,
    view: Literal["current", "former", "archive", "deleted"] = "current",
    lifecycle: Literal["owned", "sold", "exchanged", "gifted", "lost", "disposed"] | None = None,
    disposition_type: Literal["sale", "exchange", "gift", "lost", "disposed", "other"]
    | None = None,
    has_valuation: bool | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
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
    sort_by: Literal[
        "name",
        "created_at",
        "manufacturer",
        "model_number",
        "production_date",
        "acquisition_date",
        "acquisition_price",
        "seller",
    ] = "created_at",
    sort_direction: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> ItemPage:
    await _owned_collection(session, auth.user.id, collection_id)
    if acquired_from is not None and acquired_to is not None and acquired_from > acquired_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_DATE_RANGE_INVALID"},
        )
    if produced_from is not None and produced_to is not None and produced_from > produced_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "PRODUCTION_DATE_RANGE_INVALID"},
        )
    money_limit = Decimal("9999999999999999.9999")
    for price_value in (price_min, price_max):
        if price_value is not None and (not price_value.is_finite() or price_value > money_limit):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"code": "ACQUISITION_PRICE_INVALID"},
            )
    if price_min is not None and price_max is not None and price_min > price_max:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_PRICE_RANGE_INVALID"},
        )
    normalized_currency = price_currency.upper() if price_currency else None
    if (price_min is not None or price_max is not None or sort_by == "acquisition_price") and not (
        normalized_currency
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_PRICE_CURRENCY_REQUIRED"},
        )
    if price_state == "missing" and (
        normalized_currency or price_min is not None or price_max is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_PRICE_FILTER_CONFLICT"},
        )
    if seller_state == "missing" and seller and seller.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_SELLER_FILTER_CONFLICT"},
        )
    if acquisition_date_state in {"unknown", "missing"} and (
        acquired_from is not None or acquired_to is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_DATE_FILTER_CONFLICT"},
        )
    if production_date_state in {"unknown", "missing"} and (
        produced_from is not None or produced_to is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "PRODUCTION_DATE_FILTER_CONFLICT"},
        )
    has_incompatible_acquisition_detail = any(
        (
            acquired_from is not None,
            acquired_to is not None,
            acquisition_date_state in {"known", "unknown"},
            bool(seller and seller.strip()),
            seller_state == "present",
            price_min is not None,
            price_max is not None,
            normalized_currency is not None,
            price_state == "present",
            sort_by == "acquisition_price",
        )
    )
    if acquisition_state == "missing" and has_incompatible_acquisition_detail:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "ACQUISITION_FILTER_CONFLICT"},
        )
    predicates: list[ColumnElement[bool]] = [
        CollectionItem.owner_user_id == auth.user.id,
        CollectionItem.collection_id == collection_id,
    ]
    if view == "current":
        predicates.extend(
            [
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            ]
        )
    elif view == "former":
        predicates.extend(
            [
                CollectionItem.lifecycle_status != LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            ]
        )
    elif view == "archive":
        predicates.extend(
            [CollectionItem.archived_at.is_not(None), CollectionItem.deleted_at.is_(None)]
        )
    else:
        predicates.append(CollectionItem.deleted_at.is_not(None))
    if role:
        predicates.append(CollectionItem.holding_role == role)
    if lifecycle:
        predicates.append(CollectionItem.lifecycle_status == lifecycle)
    if disposition_type:
        predicates.append(
            select(Disposition.id)
            .where(
                Disposition.collection_item_id == CollectionItem.id,
                Disposition.owner_user_id == auth.user.id,
                Disposition.kind == disposition_type,
                Disposition.voided_at.is_(None),
            )
            .exists()
        )
    if has_valuation is not None:
        valuation_exists = (
            select(Valuation.id)
            .where(
                Valuation.collection_item_id == CollectionItem.id,
                Valuation.owner_user_id == auth.user.id,
                Valuation.voided_at.is_(None),
            )
            .exists()
        )
        predicates.append(valuation_exists if has_valuation else ~valuation_exists)
    if condition:
        predicates.append(CollectionItem.condition == condition)
    for column, filter_value in (
        (CollectionItem.model_manufacturer, manufacturer),
        (CollectionItem.prototype_brand, brand),
        (CollectionItem.series, series),
        (CollectionItem.scale, scale),
        (CollectionItem.vehicle_type, vehicle_type),
    ):
        if (predicate := _normalized_text_filter(column, filter_value)) is not None:
            predicates.append(predicate)
    if category_id:
        predicates.append(CollectionItem.category_id == category_id)
    predicates.extend(item_tag_filter_predicates(CollectionItem.id, auth.user.id, tag_ids or ()))
    if (text_predicate := _personal_item_text_predicate(q)) is not None:
        predicates.append(text_predicate)
    if (
        predicate := _normalized_text_filter(CollectionItem.model_number, model_number_exact)
    ) is not None:
        predicates.append(predicate)
    if (
        predicate := _normalized_text_filter(CollectionItem.issue_number, issue_number_exact)
    ) is not None:
        predicates.append(predicate)
    if (predicate := _normalized_text_filter(Acquisition.seller_name, seller)) is not None:
        predicates.append(predicate)

    acquisition_join = and_(
        Acquisition.collection_item_id == CollectionItem.id,
        Acquisition.owner_user_id == auth.user.id,
    )
    acquisition_present = Acquisition.id.is_not(None)
    acquisition_date_known = and_(
        acquisition_present,
        Acquisition.date_precision.is_not(None),
        Acquisition.date_precision != "unknown",
        Acquisition.date_start.is_not(None),
    )
    production_date_known = and_(
        CollectionItem.production_precision.is_not(None),
        CollectionItem.production_precision != "unknown",
        CollectionItem.production_start.is_not(None),
    )
    acquisition_end = func.coalesce(Acquisition.date_end, Acquisition.date_start)
    production_end = func.coalesce(CollectionItem.production_end, CollectionItem.production_start)
    if acquired_from is not None:
        predicates.extend([acquisition_date_known, acquisition_end >= acquired_from])
    if acquired_to is not None:
        predicates.extend([acquisition_date_known, Acquisition.date_start <= acquired_to])
    if produced_from is not None:
        predicates.extend([production_date_known, production_end >= produced_from])
    if produced_to is not None:
        predicates.extend([production_date_known, CollectionItem.production_start <= produced_to])
    if acquisition_date_state == "known":
        predicates.append(acquisition_date_known)
    elif acquisition_date_state == "unknown":
        predicates.append(and_(acquisition_present, Acquisition.date_precision == "unknown"))
    elif acquisition_date_state == "missing":
        predicates.append(or_(~acquisition_present, Acquisition.date_precision.is_(None)))
    if production_date_state == "known":
        predicates.append(production_date_known)
    elif production_date_state == "unknown":
        predicates.append(CollectionItem.production_precision == "unknown")
    elif production_date_state == "missing":
        predicates.append(CollectionItem.production_precision.is_(None))
    seller_value = func.nullif(func.btrim(Acquisition.seller_name), "")
    if seller_state == "present":
        predicates.append(seller_value.is_not(None))
    elif seller_state == "missing":
        predicates.append(seller_value.is_(None))
    if price_state == "present":
        predicates.append(Acquisition.price.is_not(None))
    elif price_state == "missing":
        predicates.append(Acquisition.price.is_(None))
    if acquisition_state == "present":
        predicates.append(acquisition_present)
    elif acquisition_state == "missing":
        predicates.append(~acquisition_present)
    if normalized_currency:
        predicates.append(Acquisition.currency == normalized_currency)
    if price_min is not None:
        predicates.append(Acquisition.price >= price_min)
    if price_max is not None:
        predicates.append(Acquisition.price <= price_max)

    joined_items = CollectionItem.__table__.outerjoin(Acquisition.__table__, acquisition_join)
    count_statement = select(func.count()).select_from(joined_items).where(*predicates)
    total = int((await session.scalar(count_statement)) or 0)
    columns = {
        "name": CollectionItem.name,
        "created_at": CollectionItem.created_at,
        "manufacturer": CollectionItem.model_manufacturer,
        "production_date": CollectionItem.production_start,
        "acquisition_date": Acquisition.date_start,
        "acquisition_price": Acquisition.price,
        "seller": func.lower(seller_value).collate("C"),
    }
    order_by: tuple[ColumnElement[Any], ...]
    if sort_by == "model_number":
        trimmed_model_number = func.nullif(func.btrim(CollectionItem.model_number), "")
        model_number_pattern = r"^([^0-9]*)([0-9]+)(.*)$"
        model_number_is_parseable = trimmed_model_number.op("~")(model_number_pattern)
        model_number_prefix = case(
            (
                model_number_is_parseable,
                func.regexp_replace(trimmed_model_number, model_number_pattern, r"\1"),
            )
        )
        model_number_integer = case(
            (
                model_number_is_parseable,
                func.regexp_replace(trimmed_model_number, model_number_pattern, r"\2"),
            )
        )
        model_number_suffix = case(
            (
                model_number_is_parseable,
                func.regexp_replace(trimmed_model_number, model_number_pattern, r"\3"),
            )
        )
        model_number_bucket = case(
            (trimmed_model_number.is_(None), 2),
            (model_number_is_parseable, 0),
            else_=1,
        )
        model_number_direction = asc if sort_direction == "asc" else desc
        order_by = (
            asc(model_number_bucket),
            model_number_direction(func.lower(model_number_prefix).collate("C")).nulls_last(),
            model_number_direction(sql_cast(model_number_integer, Numeric(100, 0))).nulls_last(),
            model_number_direction(func.lower(model_number_suffix).collate("C")).nulls_last(),
            model_number_direction(func.lower(trimmed_model_number).collate("C")).nulls_last(),
            asc(CollectionItem.id),
        )
    else:
        order = asc(columns[sort_by]) if sort_direction == "asc" else desc(columns[sort_by])
        order_by = (order.nulls_last(), asc(CollectionItem.id))
    statement = (
        select(CollectionItem)
        .select_from(joined_items)
        .where(*predicates)
        .order_by(*order_by)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(await session.scalars(statement))
    storage = cast(ObjectStorage, request.app.state.storage)
    projections = await owner_image_projections(
        session,
        storage,
        request.app.state.settings,
        owner_user_id=auth.user.id,
        items=items,
        derivative_kind="thumbnail",
    )
    return ItemPage(
        items=[
            _item_response(
                item,
                image_projection=projections[item.id],
                include_legacy_thumbnail=True,
            )
            for item in items
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/items/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    image_kind: Literal["thumbnail", "detail"] = "detail",
) -> ItemResponse:
    item = await _owned_item(session, auth.user.id, item_id)
    projections = await owner_image_projections(
        session,
        cast(ObjectStorage, request.app.state.storage),
        request.app.state.settings,
        owner_user_id=auth.user.id,
        items=[item],
        derivative_kind=image_kind,
    )
    return _item_response(
        item,
        image_projection=projections[item.id],
        include_legacy_thumbnail=image_kind == "thumbnail",
    )


@router.put("/items/{item_id}/catalogue-link", response_model=ItemResponse)
async def set_item_catalogue_link(
    item_id: UUID,
    payload: CatalogueLinkWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    """Explicitly link or unlink a private physical Item without copying Catalogue facts."""

    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        resolved_catalogue_item_id = payload.catalogue_item_id
        if payload.catalogue_item_id is not None:
            resolved = await resolve_catalogue_item(session, payload.catalogue_item_id, lock=True)
            if resolved is None:
                raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_422_UNPROCESSABLE_CONTENT)
            resolved_catalogue_item_id = resolved[0].id
            await clear_catalogue_match_dismissal(
                session,
                item=item,
                catalogue_item_id=resolved_catalogue_item_id,
            )
        item.catalogue_item_id = resolved_catalogue_item_id
        audit(
            session,
            action=(
                "item.catalogue_linked" if payload.catalogue_item_id else "item.catalogue_unlinked"
            ),
            target_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=item.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    return await _owner_item_response(request, session, auth.user.id, item)


@router.patch("/items/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: UUID,
    payload: ItemUpdate,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        await _apply_item_fields(session, item, payload, auth.user.id)
    return await _owner_item_response(request, session, auth.user.id, item)


@router.post("/items/{item_id}/holding-role", response_model=ItemResponse)
async def change_holding_role(
    item_id: UUID,
    payload: HoldingRoleWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        if item.lifecycle_status != LifecycleStatus.OWNED:
            raise auth_error("ITEM_NOT_OWNED", status.HTTP_409_CONFLICT)
        if item.holding_role != payload.holding_role:
            item.holding_role = payload.holding_role
            audit(
                session,
                action="item.holding_role_changed",
                target_user_id=auth.user.id,
                resource_type="collection_item",
                resource_id=item.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    return await _owner_item_response(request, session, auth.user.id, item)


def _acquisition_response(row: Acquisition) -> AcquisitionResponse:
    return AcquisitionResponse(
        id=row.id,
        collection_item_id=row.collection_item_id,
        acquisition_type=cast(
            Literal["purchase", "gift", "exchange", "inheritance", "other"],
            row.acquisition_type,
        ),
        date=_date_from_columns(row, "date"),
        seller_name=row.seller_name,
        source=row.source,
        price=row.price,
        currency=row.currency,
        notes=row.notes,
    )


@router.get("/items/{item_id}/acquisition", response_model=AcquisitionResponse | None)
async def get_acquisition(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> AcquisitionResponse | None:
    await _owned_item(session, auth.user.id, item_id)
    row = (
        await session.execute(
            select(Acquisition).where(
                Acquisition.collection_item_id == item_id,
                Acquisition.owner_user_id == auth.user.id,
            )
        )
    ).scalar_one_or_none()
    return _acquisition_response(row) if row else None


@router.put("/items/{item_id}/acquisition", response_model=AcquisitionResponse)
async def put_acquisition(
    item_id: UUID, payload: AcquisitionWrite, auth: UnsafeAuth, session: DBSession
) -> AcquisitionResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = (
            await session.execute(
                select(Acquisition)
                .where(
                    Acquisition.collection_item_id == item_id,
                    Acquisition.owner_user_id == auth.user.id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        values: dict[str, object | None] = {
            "acquisition_type": payload.acquisition_type,
            "seller_name": payload.seller_name,
            "source": payload.source,
            "price": payload.price,
            "currency": payload.currency,
            "notes": payload.notes,
            **_date_values(payload.date, "date"),
        }
        if row is None:
            row = Acquisition(collection_item_id=item_id, owner_user_id=auth.user.id, **values)
            session.add(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
        await session.flush()
    return _acquisition_response(row)


def _packaging_current_key(row: PackagingRecord) -> tuple[date, datetime, str]:
    return row.acquired_end or row.acquired_start or date.min, row.created_at, str(row.id)


def _current_packaging_id(rows: list[PackagingRecord]) -> UUID | None:
    candidates = [row for row in rows if row.voided_at is None]
    return max(candidates, key=_packaging_current_key).id if candidates else None


async def _packaging_rows(
    session: AsyncSession, owner_user_id: UUID, item_id: UUID
) -> list[PackagingRecord]:
    rows = list(
        (
            await session.execute(
                select(PackagingRecord).where(
                    PackagingRecord.collection_item_id == item_id,
                    PackagingRecord.owner_user_id == owner_user_id,
                )
            )
        )
        .scalars()
        .all()
    )
    return sorted(rows, key=_packaging_current_key, reverse=True)


def _packaging_response(row: PackagingRecord, current_id: UUID | None) -> PackagingResponse:
    return PackagingResponse(
        id=row.id,
        collection_item_id=row.collection_item_id,
        presence=cast(PackagingPresenceValue, row.presence),
        kind=cast(PackagingKindValue, row.kind),
        condition=cast(PackagingConditionValue, row.condition),
        description=row.description,
        acquired_date=_date_from_columns(row, "acquired"),
        seller_name=row.seller_name,
        source=row.source,
        acquisition_price=row.acquisition_price,
        currency=row.currency,
        notes=row.notes,
        voided_at=row.voided_at,
        void_reason=row.void_reason,
        created_at=row.created_at,
        updated_at=row.updated_at,
        is_current=row.id == current_id,
    )


async def _owned_packaging(
    session: AsyncSession,
    owner_user_id: UUID,
    item_id: UUID,
    packaging_id: UUID,
    *,
    lock: bool = False,
) -> PackagingRecord:
    statement = select(PackagingRecord).where(
        PackagingRecord.id == packaging_id,
        PackagingRecord.collection_item_id == item_id,
        PackagingRecord.owner_user_id == owner_user_id,
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).scalar_one_or_none()
    if row is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return row


def _packaging_values(payload: PackagingWrite) -> dict[str, object | None]:
    return {
        "presence": payload.presence,
        "kind": payload.kind,
        "condition": payload.condition,
        "description": payload.description,
        "seller_name": payload.seller_name,
        "source": payload.source,
        "acquisition_price": payload.acquisition_price,
        "currency": payload.currency,
        "notes": payload.notes,
        **_date_values(payload.acquired_date, "acquired"),
    }


@router.get("/items/{item_id}/packaging", response_model=list[PackagingResponse])
async def list_packaging(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[PackagingResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = await _packaging_rows(session, auth.user.id, item_id)
    current_id = _current_packaging_id(rows)
    return [_packaging_response(row, current_id) for row in rows]


@router.get("/items/{item_id}/packaging/current", response_model=PackagingResponse | None)
async def get_current_packaging(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> PackagingResponse | None:
    await _owned_item(session, auth.user.id, item_id)
    rows = await _packaging_rows(session, auth.user.id, item_id)
    current_id = _current_packaging_id(rows)
    if current_id is None:
        return None
    return _packaging_response(next(row for row in rows if row.id == current_id), current_id)


@router.post(
    "/items/{item_id}/packaging",
    response_model=PackagingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_packaging(
    item_id: UUID,
    payload: PackagingWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> PackagingResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = PackagingRecord(
            collection_item_id=item_id,
            owner_user_id=auth.user.id,
            **_packaging_values(payload),
        )
        session.add(row)
        await session.flush()
        audit(
            session,
            action="packaging.created",
            target_user_id=auth.user.id,
            resource_type="packaging_record",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    rows = await _packaging_rows(session, auth.user.id, item_id)
    return _packaging_response(row, _current_packaging_id(rows))


@router.patch("/items/{item_id}/packaging/{packaging_id}", response_model=PackagingResponse)
async def correct_packaging(
    item_id: UUID,
    packaging_id: UUID,
    payload: PackagingWrite,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> PackagingResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_packaging(session, auth.user.id, item_id, packaging_id, lock=True)
        if row.voided_at is not None:
            raise auth_error("PACKAGING_RECORD_VOIDED", status.HTTP_409_CONFLICT)
        for key, value in _packaging_values(payload).items():
            setattr(row, key, value)
        await session.flush()
        audit(
            session,
            action="packaging.corrected",
            target_user_id=auth.user.id,
            resource_type="packaging_record",
            resource_id=row.id,
            request_id=_request_id(request),
            actor_user_id=auth.user.id,
        )
    rows = await _packaging_rows(session, auth.user.id, item_id)
    return _packaging_response(row, _current_packaging_id(rows))


@router.post("/items/{item_id}/packaging/{packaging_id}/void", response_model=PackagingResponse)
async def void_packaging(
    item_id: UUID,
    packaging_id: UUID,
    payload: PackagingVoidCommand,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> PackagingResponse:
    async with session.begin():
        await _owned_item(session, auth.user.id, item_id, lock=True)
        row = await _owned_packaging(session, auth.user.id, item_id, packaging_id, lock=True)
        if row.voided_at is None:
            row.voided_at = utcnow()
            row.void_reason = payload.reason
            audit(
                session,
                action="packaging.voided",
                target_user_id=auth.user.id,
                resource_type="packaging_record",
                resource_id=row.id,
                request_id=_request_id(request),
                actor_user_id=auth.user.id,
            )
    rows = await _packaging_rows(session, auth.user.id, item_id)
    return _packaging_response(row, _current_packaging_id(rows))


def _validated_characteristic_value(definition: CharacteristicDefinition, raw: Any) -> object:
    if definition.value_type == "text":
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 50_000:
            raise ValueError
        return raw.strip()
    if definition.value_type == "number":
        if isinstance(raw, bool) or not isinstance(raw, (str, int)):
            raise ValueError
        try:
            value = Decimal(str(raw))
        except InvalidOperation as exc:
            raise ValueError from exc
        if not value.is_finite() or len(value.as_tuple().digits) > 30:
            raise ValueError
        return format(value, "f")
    if definition.value_type == "boolean":
        if not isinstance(raw, bool):
            raise ValueError
        return raw
    if definition.value_type == "date":
        return HistoricalDate.model_validate(raw).model_dump(mode="json")
    options = definition.options_json or []
    if definition.value_type == "select":
        if not isinstance(raw, str) or raw not in options:
            raise ValueError
        return raw
    if (
        not isinstance(raw, list)
        or any(not isinstance(value, str) or value not in options for value in raw)
        or len(set(raw)) != len(raw)
    ):
        raise ValueError
    return raw


@router.get("/items/{item_id}/characteristics", response_model=list[CharacteristicValueResponse])
async def get_characteristic_values(
    item_id: UUID, auth: CurrentAuth, session: DBSession
) -> list[CharacteristicValueResponse]:
    await _owned_item(session, auth.user.id, item_id)
    rows = (
        await session.execute(
            select(ItemCharacteristicValue).where(
                ItemCharacteristicValue.collection_item_id == item_id,
                ItemCharacteristicValue.owner_user_id == auth.user.id,
            )
        )
    ).scalars()
    return [
        CharacteristicValueResponse(definition_id=row.definition_id, value=row.value_json)
        for row in rows
    ]


@router.put("/items/{item_id}/characteristics", response_model=list[CharacteristicValueResponse])
async def put_characteristic_values(
    item_id: UUID, payload: CharacteristicValuesWrite, auth: UnsafeAuth, session: DBSession
) -> list[CharacteristicValueResponse]:
    definition_ids = [value.definition_id for value in payload.values]
    if len(set(definition_ids)) != len(definition_ids):
        raise auth_error("CHARACTERISTIC_DUPLICATE", status.HTTP_422_UNPROCESSABLE_CONTENT)
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        definitions = (
            (
                await session.execute(
                    select(CharacteristicDefinition).where(
                        CharacteristicDefinition.collection_id == item.collection_id,
                        CharacteristicDefinition.owner_user_id == auth.user.id,
                        CharacteristicDefinition.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        by_id = {definition.id: definition for definition in definitions}
        if any(definition_id not in by_id for definition_id in definition_ids):
            raise auth_error(
                "CHARACTERISTIC_DEFINITION_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        normalized: list[tuple[UUID, object]] = []
        for supplied in payload.values:
            try:
                value = _validated_characteristic_value(
                    by_id[supplied.definition_id], supplied.value
                )
            except (ValueError, TypeError) as exc:
                raise auth_error(
                    "CHARACTERISTIC_VALUE_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
                ) from exc
            normalized.append((supplied.definition_id, value))
        await session.execute(
            delete(ItemCharacteristicValue).where(
                ItemCharacteristicValue.collection_item_id == item.id,
                ItemCharacteristicValue.owner_user_id == auth.user.id,
                ItemCharacteristicValue.definition_id.in_(by_id),
            )
        )
        rows = [
            ItemCharacteristicValue(
                collection_item_id=item.id,
                definition_id=definition_id,
                collection_id=item.collection_id,
                owner_user_id=auth.user.id,
                value_json=value,
            )
            for definition_id, value in normalized
        ]
        session.add_all(rows)
    return [
        CharacteristicValueResponse(definition_id=row.definition_id, value=row.value_json)
        for row in rows
    ]
