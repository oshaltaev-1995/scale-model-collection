"""Tenant-scoped analytics derived from canonical collection records."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import Select, and_, desc, exists, func, literal, or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import CTE

from scale_model_collection.auth import CurrentAuth, DBSession, auth_error
from scale_model_collection.models import (
    Acquisition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CustomEvent,
    Disposition,
    LifecycleStatus,
    Media,
    MediaStatus,
    Valuation,
    WishlistItem,
)
from scale_model_collection.personal_item_query import resolve_collection_scope

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])

ScopeKind = Literal["all", "collection", "selected"]
PeriodKind = Literal["month", "year"]
ValuationScope = Literal["curated", "duplicates", "owned"]


class ScopeCollectionResponse(BaseModel):
    id: UUID
    name: str


class ScopeResponse(BaseModel):
    kind: ScopeKind
    collection_id: UUID | None
    collection_name: str | None
    collections: list[ScopeCollectionResponse] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class AnalyticsFilters(BaseModel):
    period: PeriodKind
    valuation_scope: ValuationScope


class NamedCount(BaseModel):
    key: str
    count: int


class Distribution(BaseModel):
    values: list[NamedCount]
    unknown_count: int
    other_count: int = 0


class CategoryCount(BaseModel):
    collection_id: UUID
    collection_name: str
    category_id: UUID
    category_name: str
    count: int


class PeriodCount(BaseModel):
    period: str
    count: int


class PeriodKindCount(BaseModel):
    period: str
    kind: str
    count: int


class PeriodCurrencyCount(BaseModel):
    period: str
    currency: str
    count: int


class MoneyTotal(BaseModel):
    currency: str
    amount: Decimal


class PeriodMoney(BaseModel):
    period: str
    currency: str
    amount: Decimal


class StateCounts(BaseModel):
    curated: int
    duplicates: int
    sold: int
    exchanged: int
    gifted: int
    lost: int
    disposed: int
    archived: int


class WishlistCounts(BaseModel):
    scope: Literal["user", "target_collection", "target_collections"]
    active: int
    high_priority: int
    fulfilled: int
    dismissed: int


class OverviewAnalytics(BaseModel):
    state: StateCounts
    wishlist: WishlistCounts


class RecentAddition(BaseModel):
    id: UUID
    collection_id: UUID
    collection_name: str
    name: str
    holding_role: Literal["collection", "duplicate"]
    created_at: datetime


class MissingMetadataAnalytics(BaseModel):
    population_count: int
    missing_manufacturer: int
    missing_scale: int
    no_acquisition: int
    no_usable_photo: int


class AcquisitionAnalytics(BaseModel):
    recorded_count: int
    by_type: list[NamedCount]
    by_period: list[PeriodCount]
    insufficient_date_count: int
    purchase_spending: list[MoneyTotal]
    purchase_spending_by_period: list[PeriodMoney]
    undated_purchase_spending: list[MoneyTotal]
    purchases_without_recorded_price: int
    sellers: Distribution
    sources: Distribution


class DispositionAnalytics(BaseModel):
    recorded_count: int
    by_type: list[NamedCount]
    by_period: list[PeriodKindCount]
    insufficient_date_count: int
    sale_proceeds: list[MoneyTotal]
    sale_proceeds_by_period: list[PeriodMoney]
    undated_sale_proceeds: list[MoneyTotal]
    sales_without_recorded_proceeds: int


class CompositionAnalytics(BaseModel):
    manufacturers: Distribution
    prototype_brands: Distribution
    series: Distribution
    scales: Distribution
    vehicle_types: Distribution
    conditions: Distribution
    holding_roles: Distribution
    lifecycles: Distribution
    collections: list[NamedCount]
    categories: list[CategoryCount]


class CurrentValuationAnalytics(BaseModel):
    totals: list[MoneyTotal]
    valued_item_count: int
    valued_items_by_currency: list[NamedCount]
    insufficient_date_current: list[MoneyTotal]
    insufficient_date_item_count: int


class ValuationAnalytics(BaseModel):
    scope: ValuationScope
    current: CurrentValuationAnalytics
    trend: list[PeriodMoney]
    trend_item_counts: list[PeriodCurrencyCount]


class HistoryAnalytics(BaseModel):
    custom_events_by_type: list[NamedCount]


class AnalyticsResponse(BaseModel):
    scope: ScopeResponse
    filters: AnalyticsFilters
    overview: OverviewAnalytics
    recent_additions: list[RecentAddition]
    missing_metadata: MissingMetadataAnalytics
    acquisitions: AcquisitionAnalytics
    dispositions: DispositionAnalytics
    composition: CompositionAnalytics
    valuations: ValuationAnalytics
    history: HistoryAnalytics


async def _resolve_scope(
    session: AsyncSession,
    owner_user_id: UUID,
    kind: ScopeKind,
    raw_collection_ids: list[str] | None,
) -> ScopeResponse:
    if kind == "all":
        await resolve_collection_scope(
            session,
            owner_user_id,
            scope="all",
            raw_collection_ids=raw_collection_ids,
            require_explicit=True,
        )
        return ScopeResponse(kind="all", collection_id=None, collection_name=None)

    if kind == "collection" and len(raw_collection_ids or []) != 1:
        raise auth_error("ANALYTICS_SCOPE_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)

    collection_ids = await resolve_collection_scope(
        session,
        owner_user_id,
        scope="selected",
        raw_collection_ids=raw_collection_ids,
        require_explicit=True,
    )
    if collection_ids is None:
        raise auth_error("ANALYTICS_SCOPE_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    rows = (
        await session.execute(
            select(Collection.id, Collection.name).where(
                Collection.owner_user_id == owner_user_id,
                Collection.id.in_(collection_ids),
            )
        )
    ).all()
    names = {row.id: row.name for row in rows}
    if set(names) != set(collection_ids):
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    selected = [
        ScopeCollectionResponse(id=collection_id, name=names[collection_id])
        for collection_id in collection_ids
    ]
    if kind == "collection":
        row = selected[0]
        return ScopeResponse(
            kind="collection",
            collection_id=row.id,
            collection_name=row.name,
        )
    return ScopeResponse(
        kind="selected",
        collection_id=None,
        collection_name=None,
        collections=selected,
    )


def _scope_collection_ids(scope: ScopeResponse) -> tuple[UUID, ...] | None:
    if scope.kind == "all":
        return None
    if scope.kind == "collection":
        if scope.collection_id is None:
            raise ValueError("collection analytics scope is missing its Collection ID")
        return (scope.collection_id,)
    collection_ids = tuple(row.id for row in (scope.collections or []))
    if not collection_ids:
        raise ValueError("selected analytics scope is empty")
    return collection_ids


def _item_predicates(owner_user_id: UUID, scope: ScopeResponse) -> list[ColumnElement[bool]]:
    predicates: list[ColumnElement[bool]] = [
        CollectionItem.owner_user_id == owner_user_id,
        CollectionItem.deleted_at.is_(None),
    ]
    if (collection_ids := _scope_collection_ids(scope)) is not None:
        predicates.append(CollectionItem.collection_id.in_(collection_ids))
    return predicates


def _current_item_predicates(
    owner_user_id: UUID, scope: ScopeResponse
) -> list[ColumnElement[bool]]:
    return [
        *_item_predicates(owner_user_id, scope),
        CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
    ]


def _strict_precisions(period: PeriodKind) -> tuple[str, ...]:
    return ("exact_day", "month") if period == "month" else ("exact_day", "month", "year")


def _period_expression(column: Any, period: PeriodKind) -> ColumnElement[str]:
    pattern = "YYYY-MM" if period == "month" else "YYYY"
    return cast(ColumnElement[str], func.to_char(func.date_trunc(period, column), pattern))


async def _overview(
    session: AsyncSession, owner_user_id: UUID, scope: ScopeResponse
) -> OverviewAnalytics:
    predicates = _item_predicates(owner_user_id, scope)
    row = (
        await session.execute(
            select(
                func.count().filter(
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.holding_role == "collection",
                ),
                func.count().filter(
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.holding_role == "duplicate",
                ),
                func.count().filter(CollectionItem.lifecycle_status == LifecycleStatus.SOLD),
                func.count().filter(CollectionItem.lifecycle_status == LifecycleStatus.EXCHANGED),
                func.count().filter(CollectionItem.lifecycle_status == LifecycleStatus.GIFTED),
                func.count().filter(CollectionItem.lifecycle_status == LifecycleStatus.LOST),
                func.count().filter(CollectionItem.lifecycle_status == LifecycleStatus.DISPOSED),
                func.count().filter(CollectionItem.archived_at.is_not(None)),
            )
            .select_from(CollectionItem)
            .where(*predicates)
        )
    ).one()
    wishlist_predicates: list[ColumnElement[bool]] = [
        WishlistItem.user_id == owner_user_id,
        WishlistItem.deleted_at.is_(None),
    ]
    wishlist_scope: Literal["user", "target_collection", "target_collections"] = "user"
    if scope.kind == "collection":
        collection_ids = _scope_collection_ids(scope)
        if collection_ids is None:
            raise ValueError("collection analytics scope is missing")
        wishlist_predicates.append(WishlistItem.target_collection_id == collection_ids[0])
        wishlist_scope = "target_collection"
    elif scope.kind == "selected":
        collection_ids = _scope_collection_ids(scope)
        if collection_ids is None:
            raise ValueError("selected analytics scope is missing")
        wishlist_predicates.append(WishlistItem.target_collection_id.in_(collection_ids))
        wishlist_scope = "target_collections"
    wishlist = (
        await session.execute(
            select(
                func.count().filter(
                    WishlistItem.fulfilled_at.is_(None), WishlistItem.dismissed_at.is_(None)
                ),
                func.count().filter(
                    WishlistItem.fulfilled_at.is_(None),
                    WishlistItem.dismissed_at.is_(None),
                    WishlistItem.priority == "high",
                ),
                func.count().filter(WishlistItem.fulfilled_at.is_not(None)),
                func.count().filter(
                    WishlistItem.fulfilled_at.is_(None), WishlistItem.dismissed_at.is_not(None)
                ),
            )
            .select_from(WishlistItem)
            .where(*wishlist_predicates)
        )
    ).one()
    return OverviewAnalytics(
        state=StateCounts(
            curated=row[0],
            duplicates=row[1],
            sold=row[2],
            exchanged=row[3],
            gifted=row[4],
            lost=row[5],
            disposed=row[6],
            archived=row[7],
        ),
        wishlist=WishlistCounts(
            scope=wishlist_scope,
            active=wishlist[0],
            high_priority=wishlist[1],
            fulfilled=wishlist[2],
            dismissed=wishlist[3],
        ),
    )


async def _recent_additions(
    session: AsyncSession, owner_user_id: UUID, scope: ScopeResponse
) -> list[RecentAddition]:
    rows = (
        await session.execute(
            select(
                CollectionItem.id,
                CollectionItem.collection_id,
                Collection.name,
                CollectionItem.name,
                CollectionItem.holding_role,
                CollectionItem.created_at,
            )
            .select_from(CollectionItem)
            .join(
                Collection,
                and_(
                    Collection.id == CollectionItem.collection_id,
                    Collection.owner_user_id == owner_user_id,
                ),
            )
            .where(*_current_item_predicates(owner_user_id, scope))
            .order_by(CollectionItem.created_at.desc(), CollectionItem.id.desc())
            .limit(8)
        )
    ).all()
    return [
        RecentAddition(
            id=item_id,
            collection_id=collection_id,
            collection_name=collection_name,
            name=name,
            holding_role=cast(Literal["collection", "duplicate"], holding_role),
            created_at=created_at,
        )
        for item_id, collection_id, collection_name, name, holding_role, created_at in rows
    ]


async def _missing_metadata(
    session: AsyncSession, owner_user_id: UUID, scope: ScopeResponse
) -> MissingMetadataAnalytics:
    predicates = _current_item_predicates(owner_user_id, scope)
    missing_manufacturer = or_(
        CollectionItem.model_manufacturer.is_(None),
        func.btrim(CollectionItem.model_manufacturer) == "",
    )
    missing_scale = or_(
        CollectionItem.scale.is_(None),
        func.btrim(CollectionItem.scale) == "",
    )
    has_acquisition = exists(
        select(Acquisition.id).where(
            Acquisition.collection_item_id == CollectionItem.id,
            Acquisition.owner_user_id == owner_user_id,
        )
    )
    has_usable_photo = exists(
        select(Media.id).where(
            Media.collection_item_id == CollectionItem.id,
            Media.owner_user_id == owner_user_id,
            Media.processing_status == MediaStatus.READY,
            Media.deleted_at.is_(None),
        )
    )
    row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(missing_manufacturer),
                func.count().filter(missing_scale),
                func.count().filter(~has_acquisition),
                func.count().filter(~has_usable_photo),
            )
            .select_from(CollectionItem)
            .where(*predicates)
        )
    ).one()
    return MissingMetadataAnalytics(
        population_count=row[0],
        missing_manufacturer=row[1],
        missing_scale=row[2],
        no_acquisition=row[3],
        no_usable_photo=row[4],
    )


async def _named_counts(
    session: AsyncSession,
    statement: Select[tuple[str, int]],
) -> list[NamedCount]:
    rows = (await session.execute(statement)).all()
    return [NamedCount(key=key, count=count) for key, count in rows]


async def _text_distribution(
    session: AsyncSession,
    column: Any,
    predicates: list[ColumnElement[bool]],
) -> Distribution:
    normalized = func.btrim(column)
    populated = and_(column.is_not(None), normalized != "")
    rows = (
        await session.execute(
            select(
                normalized.label("key"),
                func.count().label("count"),
                func.sum(func.count()).over().label("populated_total"),
            )
            .select_from(CollectionItem)
            .where(*predicates, populated)
            .group_by(normalized)
            .order_by(desc("count"), normalized)
            .limit(50)
        )
    ).all()
    populated_total = int(rows[0].populated_total) if rows else 0
    unknown = int(
        (
            await session.scalar(
                select(func.count()).select_from(CollectionItem).where(*predicates, ~populated)
            )
        )
        or 0
    )
    values = [NamedCount(key=row.key, count=row.count) for row in rows]
    return Distribution(
        values=values,
        unknown_count=unknown,
        other_count=max(0, populated_total - sum(value.count for value in values)),
    )


async def _related_text_distribution(
    session: AsyncSession,
    column: Any,
    related: type[Acquisition],
    owner_user_id: UUID,
    item_predicates: list[ColumnElement[bool]],
) -> Distribution:
    normalized = func.btrim(column)
    populated = and_(column.is_not(None), normalized != "")
    base = [related.owner_user_id == owner_user_id, *item_predicates]
    rows = (
        await session.execute(
            select(normalized.label("key"), func.count().label("count"))
            .select_from(related)
            .join(CollectionItem, CollectionItem.id == related.collection_item_id)
            .where(*base, populated)
            .group_by(normalized)
            .order_by(desc("count"), normalized)
            .limit(50)
        )
    ).all()
    populated_total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(related)
                .join(CollectionItem, CollectionItem.id == related.collection_item_id)
                .where(*base, populated)
            )
        )
        or 0
    )
    unknown = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(related)
                .join(CollectionItem, CollectionItem.id == related.collection_item_id)
                .where(*base, ~populated)
            )
        )
        or 0
    )
    values = [NamedCount(key=key, count=count) for key, count in rows]
    return Distribution(
        values=values,
        unknown_count=unknown,
        other_count=max(0, populated_total - sum(value.count for value in values)),
    )


async def _acquisitions(
    session: AsyncSession,
    owner_user_id: UUID,
    scope: ScopeResponse,
    period: PeriodKind,
) -> AcquisitionAnalytics:
    item_predicates = _item_predicates(owner_user_id, scope)
    base = [Acquisition.owner_user_id == owner_user_id, *item_predicates]
    strict = _strict_precisions(period)
    strict_date = and_(Acquisition.date_precision.in_(strict), Acquisition.date_start.is_not(None))
    bucket = _period_expression(Acquisition.date_start, period)
    summary = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(~strict_date),
                func.count().filter(
                    Acquisition.acquisition_type == "purchase", Acquisition.price.is_(None)
                ),
            )
            .select_from(Acquisition)
            .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
            .where(*base)
        )
    ).one()
    by_type = await _named_counts(
        session,
        select(Acquisition.acquisition_type, func.count())
        .select_from(Acquisition)
        .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
        .where(*base)
        .group_by(Acquisition.acquisition_type)
        .order_by(desc(func.count()), Acquisition.acquisition_type),
    )
    by_period_rows = (
        await session.execute(
            select(bucket, func.count())
            .select_from(Acquisition)
            .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
            .where(*base, strict_date)
            .group_by(bucket)
            .order_by(bucket.desc())
            .limit(120)
        )
    ).all()
    money = and_(
        Acquisition.acquisition_type == "purchase",
        Acquisition.price.is_not(None),
        Acquisition.currency.is_not(None),
    )
    totals = (
        await session.execute(
            select(Acquisition.currency, func.sum(Acquisition.price))
            .select_from(Acquisition)
            .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
            .where(*base, money)
            .group_by(Acquisition.currency)
            .order_by(Acquisition.currency)
        )
    ).all()
    period_money_rows = (
        await session.execute(
            select(bucket, Acquisition.currency, func.sum(Acquisition.price))
            .select_from(Acquisition)
            .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
            .where(*base, money, strict_date)
            .group_by(bucket, Acquisition.currency)
            .order_by(bucket.desc(), Acquisition.currency)
            .limit(240)
        )
    ).all()
    undated_rows = (
        await session.execute(
            select(Acquisition.currency, func.sum(Acquisition.price))
            .select_from(Acquisition)
            .join(CollectionItem, CollectionItem.id == Acquisition.collection_item_id)
            .where(*base, money, ~strict_date)
            .group_by(Acquisition.currency)
            .order_by(Acquisition.currency)
        )
    ).all()
    return AcquisitionAnalytics(
        recorded_count=summary[0],
        by_type=by_type,
        by_period=[
            PeriodCount(period=value, count=count) for value, count in reversed(by_period_rows)
        ],
        insufficient_date_count=summary[1],
        purchase_spending=[
            MoneyTotal(currency=currency, amount=amount) for currency, amount in totals
        ],
        purchase_spending_by_period=[
            PeriodMoney(period=value, currency=currency, amount=amount)
            for value, currency, amount in reversed(period_money_rows)
        ],
        undated_purchase_spending=[
            MoneyTotal(currency=currency, amount=amount) for currency, amount in undated_rows
        ],
        purchases_without_recorded_price=summary[2],
        sellers=await _related_text_distribution(
            session, Acquisition.seller_name, Acquisition, owner_user_id, item_predicates
        ),
        sources=await _related_text_distribution(
            session, Acquisition.source, Acquisition, owner_user_id, item_predicates
        ),
    )


async def _dispositions(
    session: AsyncSession,
    owner_user_id: UUID,
    scope: ScopeResponse,
    period: PeriodKind,
) -> DispositionAnalytics:
    item_predicates = _item_predicates(owner_user_id, scope)
    base = [
        Disposition.owner_user_id == owner_user_id,
        Disposition.voided_at.is_(None),
        *item_predicates,
    ]
    strict = _strict_precisions(period)
    strict_date = and_(
        Disposition.occurred_precision.in_(strict), Disposition.occurred_start.is_not(None)
    )
    bucket = _period_expression(Disposition.occurred_start, period)
    summary = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(~strict_date),
                func.count().filter(Disposition.kind == "sale", Disposition.amount.is_(None)),
            )
            .select_from(Disposition)
            .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
            .where(*base)
        )
    ).one()
    by_type = await _named_counts(
        session,
        select(Disposition.kind, func.count())
        .select_from(Disposition)
        .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
        .where(*base)
        .group_by(Disposition.kind)
        .order_by(desc(func.count()), Disposition.kind),
    )
    by_period_rows = (
        await session.execute(
            select(bucket, Disposition.kind, func.count())
            .select_from(Disposition)
            .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
            .where(*base, strict_date)
            .group_by(bucket, Disposition.kind)
            .order_by(bucket.desc(), Disposition.kind)
            .limit(240)
        )
    ).all()
    money = and_(
        Disposition.kind == "sale",
        Disposition.amount.is_not(None),
        Disposition.currency.is_not(None),
    )
    totals = (
        await session.execute(
            select(Disposition.currency, func.sum(Disposition.amount))
            .select_from(Disposition)
            .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
            .where(*base, money)
            .group_by(Disposition.currency)
            .order_by(Disposition.currency)
        )
    ).all()
    period_money_rows = (
        await session.execute(
            select(bucket, Disposition.currency, func.sum(Disposition.amount))
            .select_from(Disposition)
            .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
            .where(*base, money, strict_date)
            .group_by(bucket, Disposition.currency)
            .order_by(bucket.desc(), Disposition.currency)
            .limit(240)
        )
    ).all()
    undated_rows = (
        await session.execute(
            select(Disposition.currency, func.sum(Disposition.amount))
            .select_from(Disposition)
            .join(CollectionItem, CollectionItem.id == Disposition.collection_item_id)
            .where(*base, money, ~strict_date)
            .group_by(Disposition.currency)
            .order_by(Disposition.currency)
        )
    ).all()
    return DispositionAnalytics(
        recorded_count=summary[0],
        by_type=by_type,
        by_period=[
            PeriodKindCount(period=value, kind=kind, count=count)
            for value, kind, count in reversed(by_period_rows)
        ],
        insufficient_date_count=summary[1],
        sale_proceeds=[MoneyTotal(currency=currency, amount=amount) for currency, amount in totals],
        sale_proceeds_by_period=[
            PeriodMoney(period=value, currency=currency, amount=amount)
            for value, currency, amount in reversed(period_money_rows)
        ],
        undated_sale_proceeds=[
            MoneyTotal(currency=currency, amount=amount) for currency, amount in undated_rows
        ],
        sales_without_recorded_proceeds=summary[2],
    )


async def _composition(
    session: AsyncSession, owner_user_id: UUID, scope: ScopeResponse
) -> CompositionAnalytics:
    predicates = _item_predicates(owner_user_id, scope)
    role_and_lifecycle = union_all(
        select(
            literal("holding_role").label("dimension"), CollectionItem.holding_role, func.count()
        )
        .where(*predicates)
        .group_by(CollectionItem.holding_role),
        select(
            literal("lifecycle").label("dimension"), CollectionItem.lifecycle_status, func.count()
        )
        .where(*predicates)
        .group_by(CollectionItem.lifecycle_status),
    ).subquery()
    state_rows = (await session.execute(select(role_and_lifecycle))).all()
    roles = [
        NamedCount(key=key, count=count)
        for dimension, key, count in state_rows
        if dimension == "holding_role"
    ]
    lifecycles = [
        NamedCount(key=key, count=count)
        for dimension, key, count in state_rows
        if dimension == "lifecycle"
    ]
    collection_rows = (
        await session.execute(
            select(Collection.name, func.count(CollectionItem.id))
            .select_from(CollectionItem)
            .join(
                Collection,
                and_(
                    Collection.id == CollectionItem.collection_id,
                    Collection.owner_user_id == owner_user_id,
                ),
            )
            .where(*predicates)
            .group_by(Collection.id, Collection.name)
            .order_by(desc(func.count(CollectionItem.id)), Collection.name, Collection.id)
        )
    ).all()
    category_rows = (
        await session.execute(
            select(
                Collection.id,
                Collection.name,
                CollectionCategory.id,
                CollectionCategory.name,
                func.count(CollectionItem.id),
            )
            .select_from(CollectionItem)
            .join(
                Collection,
                and_(
                    Collection.id == CollectionItem.collection_id,
                    Collection.owner_user_id == owner_user_id,
                ),
            )
            .join(
                CollectionCategory,
                and_(
                    CollectionCategory.id == CollectionItem.category_id,
                    CollectionCategory.collection_id == CollectionItem.collection_id,
                ),
            )
            .where(*predicates)
            .group_by(
                Collection.id, Collection.name, CollectionCategory.id, CollectionCategory.name
            )
            .order_by(Collection.name, desc(func.count(CollectionItem.id)), CollectionCategory.name)
            .limit(200)
        )
    ).all()
    return CompositionAnalytics(
        manufacturers=await _text_distribution(
            session, CollectionItem.model_manufacturer, predicates
        ),
        prototype_brands=await _text_distribution(
            session, CollectionItem.prototype_brand, predicates
        ),
        series=await _text_distribution(session, CollectionItem.series, predicates),
        scales=await _text_distribution(session, CollectionItem.scale, predicates),
        vehicle_types=await _text_distribution(session, CollectionItem.vehicle_type, predicates),
        conditions=await _text_distribution(session, CollectionItem.condition, predicates),
        holding_roles=Distribution(values=roles, unknown_count=0),
        lifecycles=Distribution(values=lifecycles, unknown_count=0),
        collections=[NamedCount(key=name, count=count) for name, count in collection_rows],
        categories=[
            CategoryCount(
                collection_id=collection_id,
                collection_name=collection_name,
                category_id=category_id,
                category_name=category_name,
                count=count,
            )
            for collection_id, collection_name, category_id, category_name, count in category_rows
        ],
    )


def _valuation_item_filters(scope: ValuationScope) -> list[ColumnElement[bool]]:
    filters = [CollectionItem.lifecycle_status == LifecycleStatus.OWNED]
    if scope == "curated":
        filters.append(CollectionItem.holding_role == "collection")
    elif scope == "duplicates":
        filters.append(CollectionItem.holding_role == "duplicate")
    return filters


def _current_valuations_cte(
    owner_user_id: UUID, scope: ScopeResponse, valuation_scope: ValuationScope
) -> CTE:
    superseder = aliased(Valuation)
    boundary = func.coalesce(Valuation.valued_end, Valuation.valued_start, date.min)
    return (
        select(
            Valuation.id,
            Valuation.collection_item_id,
            Valuation.currency,
            Valuation.amount,
            Valuation.valued_precision,
            func.row_number()
            .over(
                partition_by=(Valuation.collection_item_id, Valuation.currency),
                order_by=(boundary.desc(), Valuation.created_at.desc(), Valuation.id.desc()),
            )
            .label("position"),
        )
        .select_from(Valuation)
        .join(CollectionItem, CollectionItem.id == Valuation.collection_item_id)
        .where(
            Valuation.owner_user_id == owner_user_id,
            Valuation.voided_at.is_(None),
            ~exists(
                select(superseder.id).where(superseder.supersedes_valuation_id == Valuation.id)
            ),
            *_item_predicates(owner_user_id, scope),
            *_valuation_item_filters(valuation_scope),
        )
        .cte("current_valuations")
    )


async def _valuations(
    session: AsyncSession,
    owner_user_id: UUID,
    scope: ScopeResponse,
    period: PeriodKind,
    valuation_scope: ValuationScope,
) -> ValuationAnalytics:
    current = _current_valuations_cte(owner_user_id, scope, valuation_scope)
    current_rows = (
        await session.execute(
            select(
                current.c.currency,
                func.sum(current.c.amount),
                func.count(func.distinct(current.c.collection_item_id)),
            )
            .where(current.c.position == 1)
            .group_by(current.c.currency)
            .order_by(current.c.currency)
        )
    ).all()
    valued_item_count = int(
        (
            await session.scalar(
                select(func.count(func.distinct(current.c.collection_item_id))).where(
                    current.c.position == 1
                )
            )
        )
        or 0
    )
    strict = _strict_precisions(period)
    insufficient_rows = (
        await session.execute(
            select(
                current.c.currency,
                func.sum(current.c.amount),
                func.count(func.distinct(current.c.collection_item_id)),
            )
            .where(current.c.position == 1, current.c.valued_precision.not_in(strict))
            .group_by(current.c.currency)
            .order_by(current.c.currency)
        )
    ).all()

    superseder = aliased(Valuation)
    bucket = _period_expression(Valuation.valued_start, period).label("bucket")
    boundary = func.coalesce(Valuation.valued_end, Valuation.valued_start)
    eligible = (
        select(
            Valuation.id,
            Valuation.collection_item_id,
            Valuation.currency,
            Valuation.amount,
            Valuation.created_at,
            boundary.label("boundary"),
            bucket,
        )
        .select_from(Valuation)
        .join(CollectionItem, CollectionItem.id == Valuation.collection_item_id)
        .where(
            Valuation.owner_user_id == owner_user_id,
            Valuation.voided_at.is_(None),
            Valuation.valued_precision.in_(strict),
            Valuation.valued_start.is_not(None),
            ~exists(
                select(superseder.id).where(superseder.supersedes_valuation_id == Valuation.id)
            ),
            *_item_predicates(owner_user_id, scope),
            *_valuation_item_filters(valuation_scope),
        )
        .cte("eligible_valuation_history")
    )
    buckets = (
        select(eligible.c.bucket)
        .distinct()
        .order_by(eligible.c.bucket.desc())
        .limit(120)
        .cte("valuation_buckets")
    )
    snapshots = (
        select(
            buckets.c.bucket,
            eligible.c.collection_item_id,
            eligible.c.currency,
            eligible.c.amount,
            func.row_number()
            .over(
                partition_by=(
                    buckets.c.bucket,
                    eligible.c.collection_item_id,
                    eligible.c.currency,
                ),
                order_by=(
                    eligible.c.boundary.desc(),
                    eligible.c.created_at.desc(),
                    eligible.c.id.desc(),
                ),
            )
            .label("position"),
        )
        .select_from(buckets.join(eligible, eligible.c.bucket <= buckets.c.bucket))
        .cte("valuation_snapshots")
    )
    trend_rows = (
        await session.execute(
            select(
                snapshots.c.bucket,
                snapshots.c.currency,
                func.sum(snapshots.c.amount),
                func.count(func.distinct(snapshots.c.collection_item_id)),
            )
            .where(snapshots.c.position == 1)
            .group_by(snapshots.c.bucket, snapshots.c.currency)
            .order_by(snapshots.c.bucket, snapshots.c.currency)
        )
    ).all()
    return ValuationAnalytics(
        scope=valuation_scope,
        current=CurrentValuationAnalytics(
            totals=[
                MoneyTotal(currency=currency, amount=amount) for currency, amount, _ in current_rows
            ],
            valued_item_count=valued_item_count,
            valued_items_by_currency=[
                NamedCount(key=currency, count=count) for currency, _, count in current_rows
            ],
            insufficient_date_current=[
                MoneyTotal(currency=currency, amount=amount)
                for currency, amount, _ in insufficient_rows
            ],
            insufficient_date_item_count=sum(count for _, _, count in insufficient_rows),
        ),
        trend=[
            PeriodMoney(period=value, currency=currency, amount=amount)
            for value, currency, amount, _ in trend_rows
        ],
        trend_item_counts=[
            PeriodCurrencyCount(period=value, currency=currency, count=count)
            for value, currency, _, count in trend_rows
        ],
    )


async def _history(
    session: AsyncSession, owner_user_id: UUID, scope: ScopeResponse
) -> HistoryAnalytics:
    rows = await _named_counts(
        session,
        select(CustomEvent.event_type, func.count())
        .select_from(CustomEvent)
        .join(CollectionItem, CollectionItem.id == CustomEvent.collection_item_id)
        .where(
            CustomEvent.owner_user_id == owner_user_id,
            CustomEvent.voided_at.is_(None),
            *_item_predicates(owner_user_id, scope),
        )
        .group_by(CustomEvent.event_type)
        .order_by(desc(func.count()), CustomEvent.event_type),
    )
    return HistoryAnalytics(custom_events_by_type=rows)


@router.get("/summary", response_model=AnalyticsResponse)
async def analytics_summary(
    auth: CurrentAuth,
    session: DBSession,
    scope: ScopeKind = "all",
    collection_id: Annotated[list[str] | None, Query(max_length=100)] = None,
    period: PeriodKind = "year",
    valuation_scope: ValuationScope = "curated",
) -> AnalyticsResponse:
    resolved_scope = await _resolve_scope(session, auth.user.id, scope, collection_id)
    return AnalyticsResponse(
        scope=resolved_scope,
        filters=AnalyticsFilters(period=period, valuation_scope=valuation_scope),
        overview=await _overview(session, auth.user.id, resolved_scope),
        recent_additions=await _recent_additions(session, auth.user.id, resolved_scope),
        missing_metadata=await _missing_metadata(session, auth.user.id, resolved_scope),
        acquisitions=await _acquisitions(session, auth.user.id, resolved_scope, period),
        dispositions=await _dispositions(session, auth.user.id, resolved_scope, period),
        composition=await _composition(session, auth.user.id, resolved_scope),
        valuations=await _valuations(
            session, auth.user.id, resolved_scope, period, valuation_scope
        ),
        history=await _history(session, auth.user.id, resolved_scope),
    )
