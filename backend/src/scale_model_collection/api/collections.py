"""Phase 2 collection, personal-item, acquisition, packaging, and characteristic API."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import (
    delete,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.api.exchange_offers import retire_listing
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_display_names import requested_locale
from scale_model_collection.catalogue_guides import generation_factory
from scale_model_collection.catalogue_matching import clear_catalogue_match_dismissal
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    saratov_copy_ids,
)
from scale_model_collection.catalogue_selection import (
    CatalogueChoice,
    CatalogueSelection,
    InvalidChoice,
    resolve_choice,
    saved_selection,
)
from scale_model_collection.collection_domain import LIFECYCLE_FOR_DISPOSITION, next_collection_slug
from scale_model_collection.config import Settings
from scale_model_collection.create_receipts import claim_creation
from scale_model_collection.models import (
    Acquisition,
    CatalogueItem,
    CatalogueManufacturer,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    Disposition,
    DispositionKind,
    ExportJob,
    HoldingRole,
    ImportJob,
    ItemCharacteristicValue,
    LifecycleStatus,
    Media,
    MediaStatus,
    PackagingRecord,
    User,
)
from scale_model_collection.personal_image_projection import (
    OwnerDisplayImageResponse,
    OwnerImageProjectionResponse,
    OwnerPersonalMediaSummaryResponse,
    empty_owner_image_projection,
    owner_image_projections,
)
from scale_model_collection.personal_item_query import (
    OwnerItemFilters,
    query_owner_items,
    resolve_collection_scope,
)
from scale_model_collection.personal_item_values import (
    HistoricalDate as HistoricalDate,
)
from scale_model_collection.personal_item_values import (
    MoneyAmount,
    validate_amount_currency,
    validate_packaging_details,
    validated_characteristic_value,
)
from scale_model_collection.security import utcnow
from scale_model_collection.shelf_query import section_rows
from scale_model_collection.storage import ObjectStorage
from scale_model_collection.tag_domain import TAG_FILTER_MAX_COUNT

router = APIRouter(prefix="/api/v1", tags=["collections"])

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


class ScopeCategoryResponse(CategoryResponse):
    collection_name: str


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


class AcquisitionWrite(StrictRequest):
    acquisition_type: Literal["purchase", "gift", "exchange", "inheritance", "other"]
    date: HistoricalDate | None = None
    seller_name: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    price: MoneyAmount | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("seller_name", "source", "currency", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_money(self) -> AcquisitionWrite:
        self.currency = validate_amount_currency(self.price, self.currency)
        return self


class AcquisitionResponse(AcquisitionWrite):
    id: UUID
    collection_item_id: UUID


class Departure(StrictRequest):
    kind: DispositionKind = DispositionKind.OTHER
    date: HistoricalDate = Field(default_factory=lambda: HistoricalDate(precision="unknown"))
    amount: MoneyAmount | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)

    @model_validator(mode="after")
    def check_amount(self) -> Departure:
        self.currency = validate_amount_currency(self.amount, self.currency)
        if self.amount is not None and self.kind != DispositionKind.SALE:
            raise ValueError("only a sale has proceeds")
        return self


class CopyHistory(StrictRequest):
    acquisition: AcquisitionWrite | None = None
    packaging: str | None = Field(default=None, max_length=50_000)
    departure: Departure | None = None

    _trim = field_validator("packaging")(_clean_optional)


class ItemWriteFields(StrictRequest):
    copy_history: CopyHistory | None = None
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


ShelfSection = Literal["collection", "duplicates", "archive"]


class ShelfTransfer(StrictRequest):
    departure: Departure | None = None
    target: ShelfSection
    expected_updated_at: datetime
    undo_disposition: bool = False


class ItemCreate(ItemWriteFields):
    client_request_id: UUID | None = Field(default=None, exclude=True)
    shelf_section: ShelfSection = "collection"
    name: str = Field(min_length=1, max_length=240)
    catalogue_item_id: UUID | None = None
    catalogue_selection: CatalogueChoice | None = None

    @field_validator("name")
    @classmethod
    def required_name(cls, value: str) -> str:
        return _clean_required(value)


class ItemUpdate(ItemWriteFields):
    expected_updated_at: datetime | None = None

    @model_validator(mode="after")
    def reject_null_name(self) -> ItemUpdate:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class ItemResponse(BaseModel):
    copy_history: CopyHistory | None = Field(default=None, exclude_if=lambda v: v is None)
    id: UUID
    collection_id: UUID
    catalogue_item_id: UUID | None
    catalogue_selection: CatalogueSelection | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    catalogue_factory: str | None = Field(default=None, exclude_if=lambda value: value is None)
    catalogue_section_key: str | None = Field(default=None, exclude_if=lambda value: value is None)
    catalogue_link_state: Literal["deleted"] | None = None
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
    deletion_generation_id: UUID | None
    updated_at: datetime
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
    collection_count: int = 0
    duplicate_count: int = 0


class HoldingRoleWrite(StrictRequest):
    holding_role: Literal["collection", "duplicate"]


class CatalogueLinkWrite(StrictRequest):
    catalogue_item_id: UUID | None


class PackagingWrite(StrictRequest):
    presence: PackagingPresenceValue
    kind: PackagingKindValue
    condition: PackagingConditionValue
    description: str | None = Field(default=None, max_length=50_000)
    acquired_date: HistoricalDate | None = None
    seller_name: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=300)
    acquisition_price: MoneyAmount | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    notes: str | None = Field(default=None, max_length=50_000)

    @field_validator("description", "seller_name", "source", "currency", "notes")
    @classmethod
    def clean_strings(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_money(self) -> PackagingWrite:
        self.currency = validate_amount_currency(self.acquisition_price, self.currency)
        validate_packaging_details(self.presence, self.kind, self.condition)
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
    saratov_ids: set[UUID],
    settings: Settings,
    locale: str,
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
    selection = saved_selection(item)
    section = PUBLIC_MANUFACTURER_GROUP_SARATOV if item.id in saratov_ids else None
    return ItemResponse(
        id=item.id,
        collection_id=item.collection_id,
        catalogue_item_id=item.catalogue_item_id,
        catalogue_selection=selection,
        catalogue_section_key=section,
        catalogue_factory=(
            generation_factory(settings, selection.item_id, selection.generation_key, locale)
            if section and selection and selection.generation_key
            else None
        ),
        catalogue_link_state=projection.catalogue_link_state,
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
        deletion_generation_id=item.deletion_generation_id,
        updated_at=item.updated_at,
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
    result = _item_response(
        item,
        image_projection=projections[item.id],
        settings=request.app.state.settings,
        locale=requested_locale(request),
        saratov_ids=await saratov_copy_ids(session, [item]),
        include_legacy_thumbnail=include_legacy_thumbnail,
    )

    result.copy_history = await _read_history(session, item)
    return result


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
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> CollectionResponse:
    async with session.begin():
        row = await _owned_collection(session, auth.user.id, collection_id, lock=True)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        if row.visibility == "public" and not request.app.state.settings.private_web_release:
            require_community_text(row.name, row.description)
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


@router.get("/collection-categories", response_model=list[ScopeCategoryResponse])
async def list_scope_categories(
    auth: CurrentAuth,
    session: DBSession,
    scope: Literal["all", "selected"],
    collection_id: Annotated[list[str] | None, Query(max_length=100)] = None,
) -> list[ScopeCategoryResponse]:
    collection_ids = await resolve_collection_scope(
        session,
        auth.user.id,
        scope=scope,
        raw_collection_ids=collection_id,
        require_explicit=True,
    )
    predicates: list[ColumnElement[bool]] = [
        CollectionCategory.owner_user_id == auth.user.id,
        Collection.owner_user_id == auth.user.id,
    ]
    if collection_ids is not None:
        predicates.append(CollectionCategory.collection_id.in_(collection_ids))
    rows = (
        await session.execute(
            select(CollectionCategory, Collection.name)
            .join(Collection, Collection.id == CollectionCategory.collection_id)
            .where(*predicates)
            .order_by(
                func.lower(Collection.name).collate("C"),
                Collection.id,
                CollectionCategory.sort_order,
                func.lower(CollectionCategory.name).collate("C"),
                CollectionCategory.id,
            )
        )
    ).all()
    return [
        ScopeCategoryResponse(
            **CategoryResponse.model_validate(row, from_attributes=True).model_dump(),
            collection_name=collection_name,
        )
        for row, collection_name in rows
    ]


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
    values.pop("expected_updated_at", None)
    values.pop("catalogue_selection", None)
    values.pop("shelf_section", None)
    values.pop("copy_history", None)
    if item.catalogue_selection and any(
        field in values and values[field] != getattr(item, field)
        for field in ("colour", "colour_hex")
    ):
        # A manually repainted copy keeps its generation and execution, not the old artwork.
        values.setdefault("colour_hex", None)
        item.catalogue_selection = {
            **item.catalogue_selection,
            "colour_id": None,
            "colour": None,
            "image_colour_id": None,
            "media_id": None,
        }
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


async def _check_departure_date(
    session: AsyncSession, item: CollectionItem, left: HistoricalDate
) -> None:
    last_day = left.end or left.start
    if last_day:
        acquired = await session.scalar(
            select(Acquisition.date_start).where(
                Acquisition.owner_user_id == item.owner_user_id,
                Acquisition.collection_item_id == item.id,
            )
        )
        if acquired and acquired > last_day:
            raise auth_error("INVALID_SHELF_DATES", status.HTTP_422_UNPROCESSABLE_CONTENT)


async def _check_acquisition_date(
    session: AsyncSession, item: CollectionItem, acquired: HistoricalDate | None
) -> None:
    if acquired and acquired.start and item.lifecycle_status != LifecycleStatus.OWNED:
        active = await _active_departure(session, item)
        last_day = (active.occurred_end or active.occurred_start) if active else None
        if last_day and acquired.start > last_day:
            raise auth_error("INVALID_SHELF_DATES", status.HTTP_422_UNPROCESSABLE_CONTENT)


async def _place_on_shelf(
    session: AsyncSession,
    request: Request,
    item: CollectionItem,
    target: ShelfSection,
    *,
    undo_disposition: bool = False,
    departure_data: Departure | None = None,
) -> None:
    """Change one locked physical copy atomically, retaining its media and history."""

    def record(action: str, disposition: Disposition | None = None) -> None:
        audit(
            session,
            action=action,
            target_user_id=item.owner_user_id,
            actor_user_id=item.owner_user_id,
            request_id=_request_id(request),
            resource_type="disposition" if disposition else "collection_item",
            resource_id=disposition.id if disposition else item.id,
        )

    if target != "duplicates" and item.holding_role == "duplicate":
        await retire_listing(session, item)
    if target == "archive":
        previous = None
        if item.lifecycle_status != LifecycleStatus.OWNED:
            if departure_data is None:
                return
            previous = await _active_departure(session, item, lock=True)
            if previous is None:
                raise auth_error("DISPOSITION_NOT_ACTIVE", status.HTTP_409_CONFLICT)
            previous.voided_at = utcnow()
            previous.void_reason = "Corrected by the owner"
            await session.flush()
            record("disposition.voided", previous)
        data = departure_data or Departure()
        await _check_departure_date(session, item, data.date)
        departure = Disposition(
            collection_item_id=item.id,
            owner_user_id=item.owner_user_id,
            kind=data.kind,
            amount=data.amount,
            currency=data.currency,
            prior_holding_role=previous.prior_holding_role if previous else item.holding_role,
            correction_of_id=previous.id if previous else None,
            channel=previous.channel if previous else None,
            counterparty=previous.counterparty if previous else None,
            notes=previous.notes if previous else None,
            **_date_values(data.date, "occurred"),
        )
        session.add(departure)
        item.lifecycle_status = LIFECYCLE_FOR_DISPOSITION[data.kind]
        item.updated_at = utcnow()
        if not previous:
            item.archived_at = utcnow()
        await session.flush()
        record("disposition.created", departure)
        if not previous:
            record("item.archived")
        return

    if departure_data is not None:
        raise auth_error("INVALID_SHELF", status.HTTP_422_UNPROCESSABLE_CONTENT)
    if item.lifecycle_status != LifecycleStatus.OWNED:
        if not undo_disposition:
            raise auth_error("DISPOSITION_CONFIRMATION_REQUIRED", status.HTTP_409_CONFLICT)
        active = await _active_departure(session, item, lock=True)
        if active is None:
            raise auth_error("DISPOSITION_NOT_ACTIVE", status.HTTP_409_CONFLICT)
        active.voided_at = utcnow()
        active.void_reason = "Returned from the archive by the owner"
        item.lifecycle_status = LifecycleStatus.OWNED
        item.archived_at = None
        item.holding_role = active.prior_holding_role
        record("disposition.voided", active)

    role = HoldingRole.DUPLICATE if target == "duplicates" else HoldingRole.COLLECTION
    if item.holding_role != role:
        item.holding_role = role
        record("item.holding_role_changed")


@router.post("/items/{item_id}/shelf", response_model=ItemResponse)
async def transfer_shelf_item(
    item_id: UUID,
    payload: ShelfTransfer,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        await _owned_collection(session, auth.user.id, item.collection_id, active_required=True)
        if item.updated_at != payload.expected_updated_at:
            raise auth_error("ITEM_CHANGED", status.HTTP_409_CONFLICT)
        await _place_on_shelf(
            session,
            request,
            item,
            payload.target,
            undo_disposition=payload.undo_disposition,
            departure_data=payload.departure,
        )
    return await _owner_item_response(request, session, auth.user.id, item)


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
        creation = await claim_creation(
            session,
            actor_user_id=auth.user.id,
            operation="collection_item",
            client_request_id=payload.client_request_id,
            payload=payload,
            parent_id=collection_id,
        )
        if creation.replay:
            item = await _owned_item(session, auth.user.id, creation.resource_id)
            if item.collection_id != collection_id:
                raise auth_error("CREATE_REQUEST_CONFLICT", status.HTTP_409_CONFLICT)
        else:
            item = await _insert_item(
                session, request, auth, collection_id, creation.resource_id, payload
            )
    return await _owner_item_response(request, session, auth.user.id, item)


async def _insert_item(
    session: AsyncSession,
    request: Request,
    auth: UnsafeAuth,
    collection_id: UUID,
    item_id: UUID,
    payload: ItemCreate,
) -> CollectionItem:
    catalogue_item = None
    if payload.catalogue_item_id is not None:
        query = select(CatalogueItem).where(
            CatalogueItem.id == payload.catalogue_item_id,
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
        )
        if payload.catalogue_selection is not None:
            query = query.join(CatalogueManufacturer).where(
                CatalogueManufacturer.editorial_state == "published"
            )
        catalogue_item = await session.scalar(query.with_for_update(read=True))
        if catalogue_item is None:
            raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    item = CollectionItem(
        id=item_id,
        owner_user_id=auth.user.id,
        collection_id=collection_id,
        name=payload.name,
        lifecycle_status=LifecycleStatus.OWNED,
        holding_role=HoldingRole.COLLECTION,
        catalogue_item_id=payload.catalogue_item_id,
    )
    await _apply_item_fields(session, item, payload, auth.user.id)
    if payload.catalogue_selection is not None:
        try:
            if catalogue_item is None:
                raise InvalidChoice
            selection, colour_hex = await resolve_choice(
                session, request.app.state.settings, catalogue_item, payload.catalogue_selection
            )
        except InvalidChoice as exc:
            raise auth_error(
                "INVALID_CATALOGUE_SELECTION", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc
        item.catalogue_selection = selection.model_dump(mode="json")
        locale = requested_locale(request, auth.user.preferred_locale or "en")
        item.colour = (
            (selection.colour.ru if locale == "ru" else selection.colour.en)[:100]
            if selection.colour
            else None
        )
        item.colour_hex = colour_hex.upper() if colour_hex else None
    session.add(item)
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
    await _write_history(session, request, item, payload.copy_history)
    await _place_on_shelf(
        session,
        request,
        item,
        payload.shelf_section,
        departure_data=payload.copy_history.departure if payload.copy_history else None,
    )
    return item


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
    result = await query_owner_items(
        session,
        auth.user.id,
        collection_ids=(collection_id,),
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
            sort_by=sort_by,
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
    saratov_ids = await saratov_copy_ids(session, items)
    return ItemPage(
        items=[
            _item_response(
                item,
                saratov_ids=saratov_ids,
                settings=request.app.state.settings,
                locale=requested_locale(request),
                image_projection=projections[item.id],
                include_legacy_thumbnail=True,
            )
            for item in items
        ],
        page=page,
        page_size=page_size,
        total=result.total,
        collection_count=result.collection_count,
        duplicate_count=result.duplicate_count,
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
    return await _owner_item_response(
        request,
        session,
        auth.user.id,
        item,
        derivative_kind=image_kind,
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
            if resolved is None or resolved[0].editorial_state == "deleted":
                raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_422_UNPROCESSABLE_CONTENT)
            resolved_catalogue_item_id = resolved[0].id
            await clear_catalogue_match_dismissal(
                session,
                item=item,
                catalogue_item_id=resolved_catalogue_item_id,
            )
        if item.catalogue_item_id != resolved_catalogue_item_id:
            item.catalogue_selection = None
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
        if (
            payload.expected_updated_at is not None
            and payload.expected_updated_at != item.updated_at
        ):
            raise auth_error("ITEM_CHANGED", status.HTTP_409_CONFLICT)
        await _apply_item_fields(session, item, payload, auth.user.id)
        if item.visibility == "public" and not request.app.state.settings.private_web_release:
            require_community_text(item.name, item.condition, item.description)
        await _write_history(session, request, item, payload.copy_history)
        if payload.copy_history and payload.copy_history.departure:
            if item.lifecycle_status == LifecycleStatus.OWNED:
                raise auth_error("INVALID_SHELF", status.HTTP_422_UNPROCESSABLE_CONTENT)
            await _place_on_shelf(
                session, request, item, "archive", departure_data=payload.copy_history.departure
            )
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
            if payload.holding_role != "duplicate":
                await retire_listing(session, item)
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
        item = await _owned_item(session, auth.user.id, item_id, lock=True)
        await _check_acquisition_date(session, item, payload.date)
        row = await _save_acquisition(session, auth.user.id, item_id, payload)
        item.updated_at = utcnow()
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
                definition = by_id[supplied.definition_id]
                value = validated_characteristic_value(
                    definition.value_type, supplied.value, definition.options_json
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


async def _save_acquisition(
    session: AsyncSession, owner: UUID, item_id: UUID, payload: AcquisitionWrite
) -> Acquisition:
    row = (
        await session.execute(
            select(Acquisition)
            .where(
                Acquisition.collection_item_id == item_id,
                Acquisition.owner_user_id == owner,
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
        row = Acquisition(collection_item_id=item_id, owner_user_id=owner, **values)
        session.add(row)
    else:
        for key, value in values.items():
            setattr(row, key, value)
    await session.flush()
    return row


async def _active_departure(
    session: AsyncSession, item: CollectionItem, *, lock: bool = False
) -> Disposition | None:
    query = select(Disposition).where(
        Disposition.collection_item_id == item.id,
        Disposition.owner_user_id == item.owner_user_id,
        Disposition.voided_at.is_(None),
    )
    return (await session.execute(query.with_for_update() if lock else query)).scalar_one_or_none()


def _departure(row: Disposition | None) -> Departure | None:
    if row is None:
        return None
    return Departure(
        kind=DispositionKind(row.kind),
        date=_date_from_columns(row, "occurred") or HistoricalDate(precision="unknown"),
        amount=row.amount,
        currency=row.currency,
    )


async def _read_history(session: AsyncSession, item: CollectionItem) -> CopyHistory | None:
    acquisition = await session.scalar(
        select(Acquisition).where(
            Acquisition.collection_item_id == item.id,
            Acquisition.owner_user_id == item.owner_user_id,
        )
    )
    package = next(
        (
            r
            for r in await _packaging_rows(session, item.owner_user_id, item.id)
            if r.voided_at is None
        ),
        None,
    )
    departure = (
        None
        if item.lifecycle_status == LifecycleStatus.OWNED
        else await _active_departure(session, item)
    )
    if not (acquisition or package or departure):
        return None
    return CopyHistory(
        acquisition=_acquisition_response(acquisition) if acquisition else None,
        packaging=package.description if package else None,
        departure=_departure(departure),
    )


async def _write_history(
    session: AsyncSession, request: Request, item: CollectionItem, data: CopyHistory | None
) -> None:
    if not data:
        return
    owner = item.owner_user_id
    if data.acquisition:
        if not data.departure:
            await _check_acquisition_date(session, item, data.acquisition.date)
        await _save_acquisition(session, owner, item.id, data.acquisition)
    if "packaging" in data.model_fields_set:
        row = next(
            (r for r in await _packaging_rows(session, owner, item.id) if r.voided_at is None), None
        )
        if row or data.packaging:
            action = "packaging.corrected" if row else "packaging.created"
            if row is None:
                row = PackagingRecord(
                    owner_user_id=owner,
                    collection_item_id=item.id,
                    presence="unknown",
                    kind="unknown",
                    condition="unknown",
                )
                session.add(row)
            row.description = data.packaging
            await session.flush()
            audit(
                session,
                action=action,
                target_user_id=owner,
                actor_user_id=owner,
                request_id=_request_id(request),
                resource_type="packaging_record",
                resource_id=row.id,
            )
    item.updated_at = utcnow()


class LedgerEntry(BaseModel):
    id: UUID
    name: str
    manufacturer: str | None
    section: ShelfSection
    pending_photos: bool
    acquisition_type: str | None
    date: HistoricalDate | None
    price: Decimal | None
    currency: str | None
    departure: Departure | None


@router.get("/search/shelf/history", response_model=list[LedgerEntry])
async def shelf_history(
    request: Request, response: Response, auth: CurrentAuth, session: DBSession
) -> list[LedgerEntry]:
    """One row per physical copy, independent of filters. No seller, notes or media grants."""
    response.headers["Cache-Control"] = "private, no-store"
    owner = auth.user.id
    rows = section_rows(owner, None, requested_locale(request, auth.user.preferred_locale or "en"))
    query = (
        select(
            CollectionItem.id,
            CollectionItem.name,
            CollectionItem.lifecycle_status,
            CollectionItem.holding_role,
            rows.c.manufacturer,
            select(Media.id)
            .where(
                Media.owner_user_id == owner,
                Media.collection_item_id == CollectionItem.id,
                Media.deleted_at.is_(None),
                Media.processing_status.in_(
                    [MediaStatus.AWAITING_UPLOAD, MediaStatus.QUARANTINED, MediaStatus.PROCESSING]
                ),
            )
            .exists(),
            Acquisition,
            Disposition,
        )
        .select_from(CollectionItem)
        .join(rows, rows.c.id == CollectionItem.id)
        .options(
            load_only(
                Acquisition.acquisition_type,
                Acquisition.date_start,
                Acquisition.date_end,
                Acquisition.date_precision,
                Acquisition.date_display_text,
                Acquisition.price,
                Acquisition.currency,
            ),
            load_only(
                Disposition.kind,
                Disposition.occurred_start,
                Disposition.occurred_end,
                Disposition.occurred_precision,
                Disposition.occurred_display_text,
                Disposition.amount,
                Disposition.currency,
            ),
        )
        .outerjoin(
            Acquisition,
            (Acquisition.collection_item_id == CollectionItem.id)
            & (Acquisition.owner_user_id == owner),
        )
        .outerjoin(
            Disposition,
            (Disposition.collection_item_id == CollectionItem.id)
            & (Disposition.owner_user_id == owner)
            & Disposition.voided_at.is_(None),
        )
        .where(CollectionItem.owner_user_id == owner)
        .order_by(CollectionItem.id)
    )
    return [
        LedgerEntry(
            id=identity,
            name=name,
            manufacturer=maker,
            pending_photos=pending,
            section="archive"
            if lifecycle != LifecycleStatus.OWNED
            else ("duplicates" if role == HoldingRole.DUPLICATE else "collection"),
            acquisition_type=a.acquisition_type if a else None,
            date=_date_from_columns(a, "date") if a else None,
            price=a.price if a else None,
            currency=a.currency if a else None,
            departure=_departure(d),
        )
        for identity, name, lifecycle, role, maker, pending, a, d in (
            await session.execute(query)
        ).tuples()
    ]
