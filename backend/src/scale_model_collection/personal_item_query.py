"""Shared bounded owner-private CollectionItem query for personal navigation."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Numeric, and_, asc, case, desc, func, or_, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.auth import auth_error
from scale_model_collection.catalogue_search import vehicle_text_predicate
from scale_model_collection.models import (
    Acquisition,
    CatalogueItem,
    CatalogueManufacturer,
    Collection,
    CollectionCategory,
    CollectionItem,
    Disposition,
    LifecycleStatus,
    Valuation,
)
from scale_model_collection.tag_domain import item_tag_filter_predicates

ItemView = Literal["all", "current", "former", "archive", "deleted", "departed"]
ItemSort = Literal[
    "name",
    "created_at",
    "updated_at",
    "manufacturer",
    "model_number",
    "production_date",
    "acquisition_date",
    "acquisition_price",
    "seller",
]


@dataclass(frozen=True, slots=True)
class OwnerItemFilters:
    view: ItemView = "current"
    role: str | None = None
    lifecycle: str | None = None
    disposition_type: str | None = None
    has_valuation: bool | None = None
    q: str | None = None
    condition: str | None = None
    manufacturer: str | None = None
    brand: str | None = None
    series: str | None = None
    scale: str | None = None
    vehicle_type: str | None = None
    category_id: UUID | None = None
    tag_ids: tuple[UUID, ...] = ()
    acquired_from: date | None = None
    acquired_to: date | None = None
    produced_from: date | None = None
    produced_to: date | None = None
    acquisition_date_state: str | None = None
    production_date_state: str | None = None
    model_number_exact: str | None = None
    issue_number_exact: str | None = None
    seller: str | None = None
    seller_state: str | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    price_currency: str | None = None
    price_state: str | None = None
    acquisition_state: str | None = None
    sort_by: ItemSort = "created_at"
    sort_direction: Literal["asc", "desc"] = "desc"


@dataclass(frozen=True, slots=True)
class OwnerItemQueryResult:
    rows: list[tuple[CollectionItem, str]]
    total: int
    collection_count: int
    duplicate_count: int


def _text_predicate(value: str | None) -> ColumnElement[bool] | None:
    if not value or not (term := value.strip()):
        return None
    matches = vehicle_text_predicate(term)
    # Keep a renamed copy discoverable by its current public catalogue title.
    titles = (
        select(CatalogueItem.id)
        .join(CatalogueManufacturer, CatalogueItem.manufacturer_id == CatalogueManufacturer.id)
        .where(
            CatalogueItem.merged_into_id.is_(None),
            CatalogueItem.editorial_state == "published",
            CatalogueManufacturer.editorial_state == "published",
            or_(
                matches(CatalogueItem.name),
                matches(CatalogueItem.display_name_ru),
                matches(CatalogueItem.display_name_en),
            ),
        )
    )
    return or_(
        CollectionItem.catalogue_item_id.in_(titles),
        matches(CollectionItem.name),
        matches(CollectionItem.prototype_brand),
        matches(CollectionItem.prototype_model),
        matches(CollectionItem.model_manufacturer),
        matches(CollectionItem.model_number),
        matches(CollectionItem.issue_number),
        matches(CollectionItem.article_number),
        matches(CollectionItem.series),
        matches(CollectionItem.scale),
        matches(CollectionItem.vehicle_type),
        matches(CollectionItem.description),
        matches(CollectionItem.private_notes),
    )


def _exact_text(column: Any, value: str | None) -> ColumnElement[bool] | None:
    if not value or not (cleaned := value.strip()):
        return None
    return func.lower(func.btrim(column)) == cleaned.lower()


def _validation_error(code: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"code": code})


def validate_owner_item_filters(filters: OwnerItemFilters) -> str | None:
    if (
        filters.acquired_from is not None
        and filters.acquired_to is not None
        and filters.acquired_from > filters.acquired_to
    ):
        raise _validation_error("ACQUISITION_DATE_RANGE_INVALID")
    if (
        filters.produced_from is not None
        and filters.produced_to is not None
        and filters.produced_from > filters.produced_to
    ):
        raise _validation_error("PRODUCTION_DATE_RANGE_INVALID")
    money_limit = Decimal("9999999999999999.9999")
    for value in (filters.price_min, filters.price_max):
        if value is not None and (not value.is_finite() or value > money_limit):
            raise _validation_error("ACQUISITION_PRICE_INVALID")
    if (
        filters.price_min is not None
        and filters.price_max is not None
        and filters.price_min > filters.price_max
    ):
        raise _validation_error("ACQUISITION_PRICE_RANGE_INVALID")
    currency = filters.price_currency.upper() if filters.price_currency else None
    if (
        filters.price_min is not None
        or filters.price_max is not None
        or filters.sort_by == "acquisition_price"
    ) and not currency:
        raise _validation_error("ACQUISITION_PRICE_CURRENCY_REQUIRED")
    if filters.price_state == "missing" and (
        currency or filters.price_min is not None or filters.price_max is not None
    ):
        raise _validation_error("ACQUISITION_PRICE_FILTER_CONFLICT")
    if filters.seller_state == "missing" and filters.seller and filters.seller.strip():
        raise _validation_error("ACQUISITION_SELLER_FILTER_CONFLICT")
    if filters.acquisition_date_state in {"unknown", "missing"} and (
        filters.acquired_from is not None or filters.acquired_to is not None
    ):
        raise _validation_error("ACQUISITION_DATE_FILTER_CONFLICT")
    if filters.production_date_state in {"unknown", "missing"} and (
        filters.produced_from is not None or filters.produced_to is not None
    ):
        raise _validation_error("PRODUCTION_DATE_FILTER_CONFLICT")
    incompatible_acquisition_detail = any(
        (
            filters.acquired_from is not None,
            filters.acquired_to is not None,
            filters.acquisition_date_state in {"known", "unknown"},
            bool(filters.seller and filters.seller.strip()),
            filters.seller_state == "present",
            filters.price_min is not None,
            filters.price_max is not None,
            currency is not None,
            filters.price_state == "present",
            filters.sort_by == "acquisition_price",
        )
    )
    if filters.acquisition_state == "missing" and incompatible_acquisition_detail:
        raise _validation_error("ACQUISITION_FILTER_CONFLICT")
    return currency


async def resolve_collection_scope(
    session: AsyncSession,
    owner_user_id: UUID,
    *,
    scope: Literal["all", "selected"] | None,
    raw_collection_ids: list[str] | None,
    require_explicit: bool = False,
) -> tuple[UUID, ...] | None:
    """Validate and canonicalize a private selected/all Collection scope.

    ``None`` means all owned Collections. The raw request is capped separately from
    the 50-unique-ID product bound so duplicate flooding cannot bypass a bound.
    """

    raw = raw_collection_ids or []
    if len(raw) > 100:
        raise _validation_error("COLLECTION_SCOPE_RAW_LIMIT_EXCEEDED")
    parsed: list[UUID] = []
    for value in raw:
        try:
            parsed.append(UUID(value))
        except (TypeError, ValueError, AttributeError) as exc:
            raise _validation_error("COLLECTION_SCOPE_ID_INVALID") from exc
    collection_ids = tuple(sorted(set(parsed), key=str))
    if scope is None:
        if require_explicit:
            raise _validation_error("COLLECTION_SCOPE_REQUIRED")
        if collection_ids:
            raise _validation_error("COLLECTION_SCOPE_REQUIRED_FOR_IDS")
        return None
    if scope == "all":
        if collection_ids:
            raise _validation_error("COLLECTION_SCOPE_ALL_WITH_IDS")
        return None
    if not collection_ids:
        raise _validation_error("COLLECTION_SCOPE_EMPTY")
    if len(collection_ids) > 50:
        raise _validation_error("COLLECTION_SCOPE_LIMIT_EXCEEDED")
    owned = set(
        await session.scalars(
            select(Collection.id).where(
                Collection.owner_user_id == owner_user_id,
                Collection.id.in_(collection_ids),
            )
        )
    )
    if owned != set(collection_ids):
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return collection_ids


async def query_owner_items(
    session: AsyncSession,
    owner_user_id: UUID,
    *,
    collection_ids: tuple[UUID, ...] | None,
    filters: OwnerItemFilters,
    page: int,
    page_size: int,
) -> OwnerItemQueryResult:
    currency = validate_owner_item_filters(filters)
    if filters.category_id is not None:
        category_predicates: list[ColumnElement[bool]] = [
            CollectionCategory.id == filters.category_id,
            CollectionCategory.owner_user_id == owner_user_id,
        ]
        if collection_ids is not None:
            category_predicates.append(CollectionCategory.collection_id.in_(collection_ids))
        if not await session.scalar(select(CollectionCategory.id).where(*category_predicates)):
            raise _validation_error("ITEM_CATEGORY_INVALID")

    predicates: list[ColumnElement[bool]] = [
        CollectionItem.owner_user_id == owner_user_id,
        Collection.owner_user_id == owner_user_id,
    ]
    if collection_ids is not None:
        predicates.append(CollectionItem.collection_id.in_(collection_ids))
    if filters.view == "all":
        predicates.append(CollectionItem.deleted_at.is_(None))
    elif filters.view == "current":
        predicates.extend(
            [
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            ]
        )
    elif filters.view == "departed":
        # The garage archive also includes legacy dispositions that were never hidden.
        predicates.extend(
            [
                CollectionItem.lifecycle_status != LifecycleStatus.OWNED,
                CollectionItem.deleted_at.is_(None),
            ]
        )
    elif filters.view == "former":
        predicates.extend(
            [
                CollectionItem.lifecycle_status != LifecycleStatus.OWNED,
                CollectionItem.archived_at.is_(None),
                CollectionItem.deleted_at.is_(None),
            ]
        )
    elif filters.view == "archive":
        predicates.extend(
            [CollectionItem.archived_at.is_not(None), CollectionItem.deleted_at.is_(None)]
        )
    else:
        predicates.append(CollectionItem.deleted_at.is_not(None))
    if filters.role:
        predicates.append(CollectionItem.holding_role == filters.role)
    if filters.lifecycle:
        predicates.append(CollectionItem.lifecycle_status == filters.lifecycle)
    if filters.disposition_type:
        predicates.append(
            select(Disposition.id)
            .where(
                Disposition.collection_item_id == CollectionItem.id,
                Disposition.owner_user_id == owner_user_id,
                Disposition.kind == filters.disposition_type,
                Disposition.voided_at.is_(None),
            )
            .exists()
        )
    if filters.has_valuation is not None:
        valuation_exists = (
            select(Valuation.id)
            .where(
                Valuation.collection_item_id == CollectionItem.id,
                Valuation.owner_user_id == owner_user_id,
                Valuation.voided_at.is_(None),
            )
            .exists()
        )
        predicates.append(valuation_exists if filters.has_valuation else ~valuation_exists)
    if filters.condition:
        predicates.append(CollectionItem.condition == filters.condition)
    for column, value in (
        (CollectionItem.model_manufacturer, filters.manufacturer),
        (CollectionItem.prototype_brand, filters.brand),
        (CollectionItem.series, filters.series),
        (CollectionItem.scale, filters.scale),
        (CollectionItem.vehicle_type, filters.vehicle_type),
    ):
        if (predicate := _exact_text(column, value)) is not None:
            predicates.append(predicate)
    if filters.category_id:
        predicates.append(CollectionItem.category_id == filters.category_id)
    predicates.extend(item_tag_filter_predicates(CollectionItem.id, owner_user_id, filters.tag_ids))
    if (predicate := _text_predicate(filters.q)) is not None:
        predicates.append(predicate)
    if (
        predicate := _exact_text(CollectionItem.model_number, filters.model_number_exact)
    ) is not None:
        predicates.append(predicate)
    if (
        predicate := _exact_text(CollectionItem.issue_number, filters.issue_number_exact)
    ) is not None:
        predicates.append(predicate)
    if (predicate := _exact_text(Acquisition.seller_name, filters.seller)) is not None:
        predicates.append(predicate)

    acquisition_join = and_(
        Acquisition.collection_item_id == CollectionItem.id,
        Acquisition.owner_user_id == owner_user_id,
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
    if filters.acquired_from is not None:
        predicates.extend([acquisition_date_known, acquisition_end >= filters.acquired_from])
    if filters.acquired_to is not None:
        predicates.extend([acquisition_date_known, Acquisition.date_start <= filters.acquired_to])
    if filters.produced_from is not None:
        predicates.extend([production_date_known, production_end >= filters.produced_from])
    if filters.produced_to is not None:
        predicates.extend(
            [production_date_known, CollectionItem.production_start <= filters.produced_to]
        )
    if filters.acquisition_date_state == "known":
        predicates.append(acquisition_date_known)
    elif filters.acquisition_date_state == "unknown":
        predicates.append(and_(acquisition_present, Acquisition.date_precision == "unknown"))
    elif filters.acquisition_date_state == "missing":
        predicates.append(or_(~acquisition_present, Acquisition.date_precision.is_(None)))
    if filters.production_date_state == "known":
        predicates.append(production_date_known)
    elif filters.production_date_state == "unknown":
        predicates.append(CollectionItem.production_precision == "unknown")
    elif filters.production_date_state == "missing":
        predicates.append(CollectionItem.production_precision.is_(None))
    seller_value = func.nullif(func.btrim(Acquisition.seller_name), "")
    if filters.seller_state == "present":
        predicates.append(seller_value.is_not(None))
    elif filters.seller_state == "missing":
        predicates.append(seller_value.is_(None))
    if filters.price_state == "present":
        predicates.append(Acquisition.price.is_not(None))
    elif filters.price_state == "missing":
        predicates.append(Acquisition.price.is_(None))
    if filters.acquisition_state == "present":
        predicates.append(acquisition_present)
    elif filters.acquisition_state == "missing":
        predicates.append(~acquisition_present)
    if currency:
        predicates.append(Acquisition.currency == currency)
    if filters.price_min is not None:
        predicates.append(Acquisition.price >= filters.price_min)
    if filters.price_max is not None:
        predicates.append(Acquisition.price <= filters.price_max)

    joined = CollectionItem.__table__.join(
        Collection.__table__, Collection.id == CollectionItem.collection_id
    ).outerjoin(Acquisition.__table__, acquisition_join)
    total = int(
        (await session.scalar(select(func.count()).select_from(joined).where(*predicates))) or 0
    )
    columns = {
        "name": CollectionItem.name,
        "created_at": CollectionItem.created_at,
        "updated_at": CollectionItem.updated_at,
        "manufacturer": CollectionItem.model_manufacturer,
        "production_date": CollectionItem.production_start,
        "acquisition_date": Acquisition.date_start,
        "acquisition_price": Acquisition.price,
        "seller": func.lower(seller_value).collate("C"),
    }
    if filters.sort_by == "model_number":
        model_value = func.nullif(func.btrim(CollectionItem.model_number), "")
        pattern = r"^([^0-9]*)([0-9]+)(.*)$"
        parseable = model_value.op("~")(pattern)
        prefix = case((parseable, func.regexp_replace(model_value, pattern, r"\1")))
        integer = case((parseable, func.regexp_replace(model_value, pattern, r"\2")))
        suffix = case((parseable, func.regexp_replace(model_value, pattern, r"\3")))
        bucket = case((model_value.is_(None), 2), (parseable, 0), else_=1)
        direction = asc if filters.sort_direction == "asc" else desc
        order_by: tuple[ColumnElement[Any], ...] = (
            asc(bucket),
            direction(func.lower(prefix).collate("C")).nulls_last(),
            direction(sql_cast(integer, Numeric(100, 0))).nulls_last(),
            direction(func.lower(suffix).collate("C")).nulls_last(),
            direction(func.lower(model_value).collate("C")).nulls_last(),
            asc(CollectionItem.id),
        )
    else:
        order = (
            asc(columns[filters.sort_by])
            if filters.sort_direction == "asc"
            else desc(columns[filters.sort_by])
        )
        order_by = (order.nulls_last(), asc(CollectionItem.id))
    result_rows = (
        await session.execute(
            select(CollectionItem, Collection.name)
            .select_from(joined)
            .where(*predicates)
            .order_by(*order_by)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    rows = [(row[0], row[1]) for row in result_rows]

    scope_predicates: list[ColumnElement[bool]] = [
        CollectionItem.owner_user_id == owner_user_id,
        Collection.owner_user_id == owner_user_id,
        CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
        CollectionItem.archived_at.is_(None),
        CollectionItem.deleted_at.is_(None),
    ]
    if collection_ids is not None:
        scope_predicates.append(CollectionItem.collection_id.in_(collection_ids))
    scope_counts = (
        await session.execute(
            select(
                func.count().filter(CollectionItem.holding_role == "collection"),
                func.count().filter(CollectionItem.holding_role == "duplicate"),
            )
            .select_from(CollectionItem)
            .join(Collection, Collection.id == CollectionItem.collection_id)
            .where(*scope_predicates)
        )
    ).one()
    return OwnerItemQueryResult(
        rows=rows,
        total=total,
        collection_count=int(scope_counts[0] or 0),
        duplicate_count=int(scope_counts[1] or 0),
    )
