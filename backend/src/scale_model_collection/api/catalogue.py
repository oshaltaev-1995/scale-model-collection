"""Public global Catalogue reads with optional viewer personalization."""

import asyncio
from collections import Counter
from datetime import date, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import (
    Integer,
    SQLColumnExpression,
    String,
    and_,
    case,
    exists,
    func,
    literal,
    or_,
    select,
)
from sqlalchemy import cast as sql_cast
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_historical_facts import (
    HistoricalModelNumberResponse,
    HistoricalPeriodResponse,
    HistoricalTradeArticleResponse,
    MatchedExecutionResponse,
)
from scale_model_collection.api.catalogue_logos import LogoResponse, active_logo_projection
from scale_model_collection.auth import CurrentAuth, DBSession, OptionalAuth, auth_error
from scale_model_collection.catalogue_discovery import CURATED_MODEL_IDS, DISCOVERY_MODEL_LIMIT
from scale_model_collection.catalogue_display_images import optional_zoom_url
from scale_model_collection.catalogue_display_names import (
    catalogue_brand_display_name,
    catalogue_item_display_name,
    catalogue_item_sort_expression,
    requested_locale,
    reviewed_english_catalogue_search_titles,
)
from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_guides import ModelGuide, guide_for_item, pilot_for_item
from scale_model_collection.catalogue_historical_facts import (
    HistoricalFacts,
    MatchedExecution,
    is_historical_model_number_query,
    matching_saratov_facts,
    model_number_search_key,
    public_saratov_facts,
)
from scale_model_collection.catalogue_manufacturer_scope import (
    maker_scope_predicate,
    verified_production_pairs,
)
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM,
    PUBLIC_MANUFACTURER_GROUP_SARATOV,
    PUBLIC_MANUFACTURER_GROUPS,
    SARATOV_HISTORICAL_LINEAGE,
    public_manufacturer_group_keys,
    public_manufacturer_group_predicate,
    public_navigation_groups,
    saratov_description,
    saratov_label,
)
from scale_model_collection.catalogue_provenance import provenance_projection
from scale_model_collection.catalogue_renditions import CatalogueZoomKeys
from scale_model_collection.catalogue_search import (
    catalogue_search_predicate,
    marque_spellings,
    normalize_catalogue_search_text,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueBrand,
    CatalogueContentRevision,
    CatalogueContentRevisionItem,
    CatalogueItem,
    CatalogueManufacturer,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CataloguePresentationGroupManufacturer,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    LifecycleStatus,
    User,
    UserStatus,
    WishlistItem,
)
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/catalogue", tags=["catalogue"])

# These overview groups land on one canonical manufacturer; they share its visible mark.
_MANUFACTURER_LANDING_GROUPS = {"deagostini": "deagostini", "наш автопром": "nash-avtoprom"}


def _viewer_locale(request: Request, auth: OptionalAuth) -> str:
    return requested_locale(request, auth.user.preferred_locale if auth is not None else "en")


class CataloguePrimaryImageResponse(BaseModel):
    media_id: UUID
    url: str
    zoom_url: str | None = Field(default=None, exclude_if=lambda value: value is None)
    url_expires_at: datetime
    media_type: str
    width: int
    height: int
    view_type: str | None
    content_kind: str
    prototype_granularity: str | None
    alt_text: str
    attribution_required: bool
    public_attribution: str | None


class CatalogueManufacturerResponse(BaseModel):
    navigation_label: str | None = None
    id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
    description: str | None = None
    display_name: str | None = None
    logo_url: str | None = None
    logo_source_url: str | None = None
    logo_attribution: str | None = None
    item_count: int = 0
    series_count: int = 0
    is_catalogue_placeholder: bool = False


class CatalogueBrandResponse(BaseModel):
    id: UUID
    name: str


class CatalogueBrandPage(BaseModel):
    items: list[CatalogueBrandResponse]
    page: int
    page_size: int
    total: int


class CatalogueSeriesResponse(BaseModel):
    id: UUID
    manufacturer_id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
    description: str | None = None
    display_name: str | None = None
    release_state: str = "unknown"
    catalogue_completeness: str = "unknown"
    expected_item_count: int | None = None
    release_start: date | None = None
    release_end: date | None = None
    release_date_precision: str = "unknown"
    logo_url: str | None = None
    logo_source_url: str | None = None
    logo_attribution: str | None = None


class CatalogueSeriesSummaryResponse(CatalogueSeriesResponse):
    item_count: int


class CatalogueManufacturerGroupResponse(BaseModel):
    display_name: str | None = None
    description: str | None = None
    navigation_kind: Literal["item_cohort", "manufacturer_children"] = "item_cohort"
    manufacturer_count: int = 0
    series_count: int = 0
    key: str
    item_count: int
    logo_url: str | None = None
    logo_source_url: str | None = None
    logo_attribution: str | None = None
    landing_manufacturer_id: UUID | None = None


class CataloguePresentationGroupResponse(BaseModel):
    key: str
    item_count: int
    id: UUID
    display_name: str | None = None
    description: str | None = None
    display_order: int = 0


class CatalogueOverviewResponse(BaseModel):
    manufacturer_count: int
    series_count: int
    item_count: int
    presentation_groups: list[CataloguePresentationGroupResponse]


class CatalogueManufacturerDetailResponse(BaseModel):
    manufacturer: CatalogueManufacturerResponse
    series: list[CatalogueSeriesSummaryResponse]
    item_count: int
    public_section_key: str | None = None


class CatalogueSeriesDetailResponse(BaseModel):
    series: CatalogueSeriesResponse
    manufacturer: CatalogueManufacturerResponse
    item_count: int


class CatalogueScaleResponse(BaseModel):
    id: UUID
    denominator: int
    display_name: str
    created_at: datetime
    updated_at: datetime


class CatalogueSectionReferenceResponse(BaseModel):
    key: str
    display_name: str


class CatalogueItemResponse(BaseModel):
    guide: ModelGuide | None = Field(default=None, exclude_if=lambda value: value is None)
    model_numbers: list[HistoricalModelNumberResponse] = Field(default_factory=list)
    trade_articles: list[HistoricalTradeArticleResponse] = Field(default_factory=list)
    periods: list[HistoricalPeriodResponse] = Field(default_factory=list)
    matched_executions: list[MatchedExecutionResponse] = Field(default_factory=list)
    id: UUID
    manufacturer: CatalogueManufacturerResponse
    brand: CatalogueBrandResponse | None
    series: CatalogueSeriesResponse | None
    scale: CatalogueScaleResponse | None
    name: str
    article_number: str | None
    issue_number: str | None
    prototype_model: str | None
    prototype_production_years: str | None
    colour_name: str | None
    release_date: date | None
    created_at: datetime
    updated_at: datetime
    aliases: list[str] = Field(default_factory=list)
    merged_into_id: UUID | None
    merged_at: datetime | None
    primary_image: CataloguePrimaryImageResponse | None = None
    owned: bool = False
    wishlist_state: Literal["active", "fulfilled", "dismissed"] | None = None
    wishlist_item_id: UUID | None = None
    catalogue_section: CatalogueSectionReferenceResponse | None = None


class CatalogueItemPage(BaseModel):
    items: list[CatalogueItemResponse]
    page: int
    page_size: int
    total: int


class OwnedCatalogueCopy(BaseModel):
    id: UUID
    name: str
    collection_name: str
    created_at: datetime


class OwnedCatalogueCopies(BaseModel):
    items: list[OwnedCatalogueCopy]
    has_more: bool


class CatalogueProgressResponse(BaseModel):
    scope_kind: Literal["series", "presentation_group"]
    scope_key: str
    label: str
    route: str
    revision_id: UUID
    revision_number: int
    revision_published_at: datetime
    catalogue_completeness: str
    release_state: str
    total_positions: int
    owned_positions: int
    missing_positions: int
    missing_catalogue_item_ids: list[UUID]


class CatalogueProgressPage(BaseModel):
    items: list[CatalogueProgressResponse]


class CatalogueProvenanceEvidenceResponse(BaseModel):
    id: UUID
    value: Any
    supports_current_value: bool
    origin: str
    status: str
    source_title: str | None
    source_reference: str | None
    source_url: str | None
    source_record_id: UUID | None
    contribution_id: UUID | None
    created_at: datetime


class CatalogueFactProvenanceResponse(BaseModel):
    fact_key: str
    current_value: Any
    status: str
    supporting_source_count: int
    evidence: list[CatalogueProvenanceEvidenceResponse]


class CatalogueProvenanceSummaryResponse(BaseModel):
    fact_count: int
    supported_fact_count: int
    unsupported_fact_count: int
    conflicting_fact_count: int
    multiple_source_fact_count: int
    assertion_count: int
    truncated: bool


class CatalogueSpecializedEvidenceResponse(BaseModel):
    variants: int
    article_assignments: int
    price_evidence: int
    production_assignments: int


class CatalogueItemProvenanceResponse(BaseModel):
    requested_catalogue_item_id: UUID
    catalogue_item_id: UUID
    summary: CatalogueProvenanceSummaryResponse
    facts: list[CatalogueFactProvenanceResponse]
    specialized_evidence: CatalogueSpecializedEvidenceResponse
    media_provenance_separate: bool


class CatalogueManufacturerPage(BaseModel):
    items: list[CatalogueManufacturerResponse]
    page: int
    page_size: int
    total: int


class CatalogueManufacturerGroupPage(BaseModel):
    items: list[CatalogueManufacturerGroupResponse]
    total: int


class CatalogueSeriesPage(BaseModel):
    items: list[CatalogueSeriesResponse]
    page: int
    page_size: int
    total: int


class CatalogueScalePage(BaseModel):
    items: list[CatalogueScaleResponse]
    page: int
    page_size: int
    total: int


def _manufacturer_response(
    row: CatalogueManufacturer,
    locale: str,
    logo: LogoResponse | None = None,
    *,
    item_count: int = 0,
    series_count: int = 0,
) -> CatalogueManufacturerResponse:
    display = row.display_name_ru if locale == "ru" else row.display_name_en
    description = row.description_ru if locale == "ru" else row.description_en
    return CatalogueManufacturerResponse(
        id=row.id,
        name=display or row.name,
        display_name=display,
        navigation_label=row.navigation_label_ru if locale == "ru" else row.navigation_label_en,
        description=_public_taxonomy_description(description),
        created_at=row.created_at,
        updated_at=row.updated_at,
        logo_url=logo.url if logo else None,
        logo_source_url=logo.source_url if logo else None,
        logo_attribution=logo.public_attribution if logo else None,
        item_count=item_count,
        series_count=series_count,
        is_catalogue_placeholder=row.is_catalogue_placeholder,
    )


def _series_response(
    row: CatalogueSeries, locale: str, logo: LogoResponse | None = None
) -> CatalogueSeriesResponse:
    display = row.display_name_ru if locale == "ru" else row.display_name_en
    description = row.description_ru if locale == "ru" else row.description_en
    return CatalogueSeriesResponse(
        id=row.id,
        manufacturer_id=row.manufacturer_id,
        name=display or row.name,
        display_name=display,
        description=_public_taxonomy_description(description),
        release_state=row.release_state,
        catalogue_completeness=row.catalogue_completeness,
        expected_item_count=row.expected_item_count,
        release_start=row.release_start,
        release_end=row.release_end,
        release_date_precision=row.release_date_precision,
        created_at=row.created_at,
        updated_at=row.updated_at,
        logo_url=logo.url if logo else None,
        logo_source_url=logo.source_url if logo else None,
        logo_attribution=logo.public_attribution if logo else None,
    )


def _public_taxonomy_description(description: str | None) -> str | None:
    # These exact historical import notes remain available in Owner authoring.
    if description is not None and description.strip() in {
        "Catalogue section prepared for future verified records.",
        "Раздел Catalogue подготовлен для будущих проверенных записей.",
        "A researched DeAgostini numbered line pinned by the versioned v1 manifest.",
        "Проверенная номерная линия DeAgostini; состав зафиксирован в версии research manifest v1.",
    }:
        return None
    return description


async def _manufacturer_group_predicate(session: DBSession, group_key: str) -> ColumnElement[bool]:
    return await public_manufacturer_group_predicate(session, group_key)


def _published_manufacturer_navigation_child(
    manufacturer_id: SQLColumnExpression[UUID] | UUID,
) -> ColumnElement[bool]:
    return exists(
        select(CataloguePresentationGroupManufacturer.manufacturer_id)
        .join(CataloguePresentationGroup)
        .where(
            CataloguePresentationGroupManufacturer.manufacturer_id == manufacturer_id,
            CataloguePresentationGroup.navigation_kind == "manufacturer_children",
            CataloguePresentationGroup.editorial_state == "published",
        )
    )


async def _public_manufacturer_predicate(session: DBSession) -> ColumnElement[bool]:
    public_item = select(CatalogueItem.id).where(
        CatalogueItem.manufacturer_id == CatalogueManufacturer.id,
        CatalogueItem.editorial_state == "published",
        CatalogueItem.merged_into_id.is_(None),
    )
    saratov_item = await _manufacturer_group_predicate(session, PUBLIC_MANUFACTURER_GROUP_SARATOV)
    grouped_public_item = public_item.where(saratov_item)
    navigation_child = _published_manufacturer_navigation_child(CatalogueManufacturer.id)
    pairs = await verified_production_pairs(session)
    assigned_item_ids = set().union(*pairs.values()) if pairs else set()
    eligible_assigned = (
        set(
            (
                await session.scalars(
                    select(CatalogueItem.id)
                    .join(CatalogueManufacturer)
                    .where(
                        CatalogueItem.id.in_(assigned_item_ids),
                        ~saratov_item,
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueManufacturer.editorial_state == "published",
                    )
                )
            ).all()
        )
        if assigned_item_ids
        else set()
    )
    assigned_makers = [key for key, ids in pairs.items() if ids & eligible_assigned]
    populated = (
        CatalogueManufacturer.normalized_name.notin_(("deagostini", "наш автопром"))
        & (exists(public_item) | CatalogueManufacturer.id.in_(assigned_makers))
        & ~exists(grouped_public_item)
    )
    return (
        populated | CatalogueManufacturer.is_catalogue_placeholder.is_(True)
    ) & ~navigation_child


def _natural_text_order(value: Any) -> tuple[Any, ...]:
    cleaned = func.btrim(value)
    first_number = func.substring(cleaned, r"([0-9]+)")
    return (
        case((value.is_(None), 1), else_=0),
        case((cleaned.op("~")(r"^[0-9]+$"), 0), else_=1),
        func.lower(func.regexp_replace(cleaned, r"[0-9].*$", "")),
        sql_cast(func.nullif(first_number, ""), Integer).nulls_last(),
        func.lower(cleaned),
    )


def _catalogue_order(
    *,
    sort_key: str,
    manufacturer_group: str | None,
    series_id: UUID | None,
    historical_order: ColumnElement[int] | None,
    series: Any,
    locale: str,
) -> tuple[Any, ...]:
    if sort_key == "title":
        return (catalogue_item_sort_expression(locale), CatalogueItem.id)
    if sort_key == "article":
        return (
            *_natural_text_order(
                func.coalesce(CatalogueItem.article_number, CatalogueItem.issue_number)
            ),
            CatalogueItem.id,
        )
    if sort_key == "newest":
        return (CatalogueItem.published_at.desc().nulls_last(), CatalogueItem.id)
    if historical_order is not None:
        return (historical_order, CatalogueItem.id)
    if manufacturer_group == PUBLIC_MANUFACTURER_GROUP_NASH_AVTOPROM:
        return (
            *_natural_text_order(CatalogueItem.article_number),
            catalogue_item_sort_expression(locale),
            CatalogueItem.id,
        )
    issue_order = _natural_text_order(CatalogueItem.issue_number)
    article_order = _natural_text_order(CatalogueItem.article_number)
    if series_id is not None:
        return (*issue_order, catalogue_item_sort_expression(locale), CatalogueItem.id)
    return (
        CatalogueManufacturer.normalized_name,
        case((series.normalized_name.is_(None), 1), else_=0),
        series.normalized_name,
        *issue_order,
        *article_order,
        catalogue_item_sort_expression(locale),
        CatalogueItem.id,
    )


def _item_response(
    item: CatalogueItem,
    manufacturer: CatalogueManufacturer,
    brand: CatalogueBrand | None,
    series: CatalogueSeries | None,
    scale: CatalogueScale | None,
    *,
    aliases: list[str] | None = None,
    primary_image: CataloguePrimaryImageResponse | None = None,
    owned: bool = False,
    wishlist_state: Literal["active", "fulfilled", "dismissed"] | None = None,
    wishlist_item_id: UUID | None = None,
    locale: str = "en",
    catalogue_section: CatalogueSectionReferenceResponse | None = None,
    historical_facts: HistoricalFacts | None = None,
    matched_executions: list[MatchedExecution] | None = None,
) -> CatalogueItemResponse:
    # public_saratov_facts returns a row for every published member, even if it
    # has no documented numbers. Reuse that page-wide lookup on cards and discovery.
    if historical_facts is not None and catalogue_section is None:
        catalogue_section = CatalogueSectionReferenceResponse(
            key=PUBLIC_MANUFACTURER_GROUP_SARATOV, display_name=saratov_label(locale)
        )
    facts = historical_facts or HistoricalFacts()
    article_number = item.article_number
    if article_number and any(
        model_number_search_key(number.code) == model_number_search_key(article_number)
        for number in facts.model_numbers
    ):
        # A reviewed family designation is not a commodity article, even when a
        # legacy import stored the same text in the generic article field.
        article_number = None
    return CatalogueItemResponse(
        model_numbers=[
            HistoricalModelNumberResponse.model_validate(f) for f in facts.model_numbers
        ],
        trade_articles=[
            HistoricalTradeArticleResponse.model_validate(f) for f in facts.trade_articles
        ],
        periods=[HistoricalPeriodResponse.model_validate(f) for f in facts.periods],
        matched_executions=[
            MatchedExecutionResponse.model_validate(f) for f in (matched_executions or [])[:5]
        ],
        id=item.id,
        manufacturer=_manufacturer_response(manufacturer, locale),
        brand=(
            CatalogueBrandResponse(
                id=brand.id, name=catalogue_brand_display_name(brand.name, locale)
            )
            if brand
            else None
        ),
        series=_series_response(series, locale)
        if series and not series.is_navigation_container
        else None,
        scale=(
            CatalogueScaleResponse.model_validate(scale, from_attributes=True) if scale else None
        ),
        name=catalogue_item_display_name(item, locale),
        article_number=article_number,
        issue_number=item.issue_number,
        prototype_model=item.prototype_model,
        prototype_production_years=item.prototype_production_years,
        colour_name=item.colour_name,
        release_date=item.release_date,
        created_at=item.created_at,
        updated_at=item.updated_at,
        aliases=aliases or [],
        merged_into_id=item.merged_into_id,
        merged_at=item.merged_at,
        primary_image=primary_image,
        owned=owned,
        wishlist_state=wishlist_state,
        wishlist_item_id=wishlist_item_id,
        catalogue_section=catalogue_section,
    )


async def _viewer_states(
    session: DBSession, user_id: UUID, item_ids: list[UUID]
) -> tuple[
    set[UUID],
    dict[UUID, tuple[Literal["active", "fulfilled", "dismissed"], UUID]],
]:
    if not item_ids:
        return set(), {}
    owned = {
        item_id
        for item_id in (
            await session.execute(
                select(CollectionItem.catalogue_item_id)
                .where(
                    CollectionItem.owner_user_id == user_id,
                    CollectionItem.catalogue_item_id.in_(item_ids),
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.deleted_at.is_(None),
                )
                .distinct()
            )
        ).scalars()
        if item_id is not None
    }
    rows = (
        await session.execute(
            select(
                WishlistItem.id,
                WishlistItem.catalogue_item_id,
                WishlistItem.fulfilled_at,
                WishlistItem.dismissed_at,
            )
            .where(
                WishlistItem.user_id == user_id,
                WishlistItem.catalogue_item_id.in_(item_ids),
                WishlistItem.deleted_at.is_(None),
            )
            .order_by(WishlistItem.updated_at.desc(), WishlistItem.id)
        )
    ).all()
    states: dict[UUID, tuple[Literal["active", "fulfilled", "dismissed"], UUID]] = {}
    for wishlist_id, item_id, fulfilled_at, dismissed_at in rows:
        if item_id is None or item_id in states:
            continue
        states[item_id] = (
            "fulfilled" if fulfilled_at is not None else "dismissed" if dismissed_at else "active",
            wishlist_id,
        )
    return owned, states


async def _item_catalogue_section(
    session: DBSession, item_id: UUID, locale: str
) -> CatalogueSectionReferenceResponse | None:
    group = await session.scalar(
        select(CataloguePresentationGroup)
        .join(
            CataloguePresentationGroupItem,
            CataloguePresentationGroupItem.presentation_group_id == CataloguePresentationGroup.id,
        )
        .where(
            CataloguePresentationGroupItem.catalogue_item_id == item_id,
            CataloguePresentationGroup.editorial_state == "published",
            CataloguePresentationGroup.key == SARATOV_HISTORICAL_LINEAGE.key,
        )
        .order_by(CataloguePresentationGroup.display_order, CataloguePresentationGroup.id)
        .limit(1)
    )
    if group is None:
        return None
    display_name = group.display_name_ru if locale == "ru" else group.display_name_en
    return CatalogueSectionReferenceResponse(
        key=PUBLIC_MANUFACTURER_GROUP_SARATOV,
        display_name=display_name or "Saratov line",
    )


async def _catalogue_progress(
    session: DBSession,
    *,
    user_id: UUID,
    scope_kind: Literal["series", "presentation_group"],
    scope_key: str,
    catalogue_completeness: str,
    release_state: str,
    label: str,
    route: str,
) -> CatalogueProgressResponse:
    revision = await session.scalar(
        select(CatalogueContentRevision).where(
            CatalogueContentRevision.scope_kind == scope_kind,
            CatalogueContentRevision.scope_key == scope_key,
            CatalogueContentRevision.status == "published",
        )
    )
    if revision is None or revision.published_at is None:
        raise auth_error("CATALOGUE_CONTENT_NOT_PUBLISHED", status.HTTP_404_NOT_FOUND)
    members_query = (
        select(CatalogueContentRevisionItem.catalogue_item_id)
        .where(CatalogueContentRevisionItem.revision_id == revision.id)
        .order_by(CatalogueContentRevisionItem.ordinal)
    )
    if scope_kind == "series":
        # An earlier import moved published models without republishing the affected
        # revisions. Keep the snapshot intact, but do not count departed positions.
        members_query = members_query.where(_current_series_progress_member(scope_key))
    members = list(await session.scalars(members_query))
    owned = set(
        (
            await session.execute(
                select(CollectionItem.catalogue_item_id)
                .where(
                    CollectionItem.owner_user_id == user_id,
                    CollectionItem.catalogue_item_id.in_(members),
                    CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                    CollectionItem.deleted_at.is_(None),
                )
                .distinct()
            )
        ).scalars()
    )
    missing = [item_id for item_id in members if item_id not in owned]
    return CatalogueProgressResponse(
        scope_kind=scope_kind,
        scope_key=scope_key,
        label=label,
        route=route,
        revision_id=revision.id,
        revision_number=revision.revision_number,
        revision_published_at=revision.published_at,
        catalogue_completeness=catalogue_completeness,
        release_state=release_state,
        total_positions=len(members),
        owned_positions=len(members) - len(missing),
        missing_positions=len(missing),
        missing_catalogue_item_ids=missing,
    )


def _current_series_progress_member(
    scope_key: str | SQLColumnExpression[str],
) -> ColumnElement[bool]:
    return exists(
        select(CatalogueItem.id)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .where(
            CatalogueItem.id == CatalogueContentRevisionItem.catalogue_item_id,
            sql_cast(CatalogueItem.series_id, String) == scope_key,
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
            CatalogueManufacturer.editorial_state == "published",
        )
        .correlate(CatalogueContentRevisionItem, CatalogueContentRevision)
    )


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


async def primary_image_projections(
    session: DBSession,
    storage: ObjectStorage,
    settings: Settings,
    item_rows: list[tuple[CatalogueItem, CatalogueManufacturer]],
    *,
    derivative_kind: Literal["thumbnail", "gallery", "detail"],
    locale: str = "en",
    skip_unavailable: bool = False,
) -> dict[UUID, CataloguePrimaryImageResponse]:
    zoom_keys = CatalogueZoomKeys(storage)
    primary_rows = await approved_primary_rows(
        session,
        [item.id for item, _maker in item_rows],
        derivative_kind=derivative_kind,
        zoom_keys=zoom_keys,
    )
    ordered = [
        (item, maker, *primary_rows[item.id])
        for item, maker in item_rows
        if item.id in primary_rows
    ]
    try:
        grants = await asyncio.gather(
            *(
                storage.create_read_grant(
                    key=derivative.storage_key,
                    expires_seconds=settings.s3_read_grant_seconds,
                )
                for _item, _maker, _media, derivative in ordered
            ),
            return_exceptions=skip_unavailable,
        )
    except StorageError as exc:
        raise auth_error("MEDIA_STORAGE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE) from exc
    result: dict[UUID, CataloguePrimaryImageResponse] = {}
    zoom_urls = await asyncio.gather(
        *(
            optional_zoom_url(storage, key, settings.s3_read_grant_seconds)
            for key in zoom_keys.values()
        )
    )
    zoom_by_media = dict(zip(zoom_keys, zoom_urls, strict=True))
    for (item, maker, media, derivative), grant in zip(ordered, grants, strict=True):
        if isinstance(grant, StorageError):
            continue
        if isinstance(grant, BaseException):
            raise grant
        result[item.id] = CataloguePrimaryImageResponse(
            media_id=media.id,
            url=grant.url,
            zoom_url=zoom_by_media.get(media.id),
            url_expires_at=grant.expires_at,
            media_type=derivative.media_type,
            width=derivative.width,
            height=derivative.height,
            view_type=media.media_type,
            content_kind=media.content_kind,
            prototype_granularity=media.prototype_granularity,
            alt_text=f"{maker.name} {catalogue_item_display_name(item, locale)}",
            attribution_required=media.attribution_required,
            public_attribution=media.public_attribution,
        )
    return result


def _item_statement() -> tuple[Any, Any, Any, Any]:
    brand = aliased(CatalogueBrand)
    series = aliased(CatalogueSeries)
    scale = aliased(CatalogueScale)
    statement = (
        select(CatalogueItem, CatalogueManufacturer, brand, series, scale)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(brand, brand.id == CatalogueItem.brand_id)
        .outerjoin(series, series.id == CatalogueItem.series_id)
        .outerjoin(scale, scale.id == CatalogueItem.scale_id)
    )
    return statement, brand, series, scale


@router.get("/items", response_model=CatalogueItemPage)
async def list_catalogue_items(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    storage: Storage,
    q: Annotated[str | None, Query(max_length=200)] = None,
    manufacturer_id: UUID | None = None,
    brand_id: UUID | None = None,
    series_id: UUID | None = None,
    scale_id: UUID | None = None,
    presentation_group: Annotated[str | None, Query(max_length=80)] = None,
    manufacturer_group: Annotated[str | None, Query(max_length=80)] = None,
    sort: Literal["catalogue", "title", "article", "newest"] = "catalogue",
    ownership: Literal["all", "owned", "missing", "missing_from_collection"] = "all",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
) -> CatalogueItemPage:
    settings = cast(Settings, request.app.state.settings)
    locale = _viewer_locale(request, auth)
    predicates: list[ColumnElement[bool]] = [
        CatalogueItem.merged_into_id.is_(None),
        CatalogueItem.editorial_state == "published",
        CatalogueManufacturer.editorial_state == "published",
    ]
    historical_order: ColumnElement[int] | None = None
    if manufacturer_group:
        if manufacturer_group not in await public_manufacturer_group_keys(session):
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        predicates.append(await _manufacturer_group_predicate(session, manufacturer_group))
        if manufacturer_group == PUBLIC_MANUFACTURER_GROUP_SARATOV:
            ordinal_rows = (
                await session.execute(
                    select(
                        CataloguePresentationGroupItem.catalogue_item_id,
                        CataloguePresentationGroupItem.ordinal,
                    )
                    .join(CataloguePresentationGroup)
                    .where(
                        CataloguePresentationGroup.key == SARATOV_HISTORICAL_LINEAGE.key,
                        CataloguePresentationGroup.editorial_state == "published",
                    )
                )
            ).all()
            ordinal_by_item_id: dict[UUID, int] = {
                item_id: ordinal for item_id, ordinal in ordinal_rows
            }
            if ordinal_by_item_id:
                historical_order = case(
                    ordinal_by_item_id, value=CatalogueItem.id, else_=len(ordinal_rows) + 1
                )
    if presentation_group:
        group = await session.scalar(
            select(CataloguePresentationGroup).where(
                CataloguePresentationGroup.key == presentation_group,
                CataloguePresentationGroup.editorial_state == "published",
            )
        )
        if group is None:
            raise auth_error(
                "CATALOGUE_PRESENTATION_GROUP_INVALID",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        ordinal_rows = (
            await session.execute(
                select(
                    CataloguePresentationGroupItem.catalogue_item_id,
                    CataloguePresentationGroupItem.ordinal,
                ).where(CataloguePresentationGroupItem.presentation_group_id == group.id)
            )
        ).all()
        ordinal_by_item_id = {item_id: ordinal for item_id, ordinal in ordinal_rows}
        predicates.append(CatalogueItem.id.in_(ordinal_by_item_id))
        if ordinal_by_item_id:
            historical_order = case(
                ordinal_by_item_id,
                value=CatalogueItem.id,
                else_=len(ordinal_by_item_id) + 1,
            )
    if manufacturer_id:
        predicates.append(await maker_scope_predicate(session, [manufacturer_id]))
    if brand_id:
        predicates.append(CatalogueItem.brand_id == brand_id)
    if series_id:
        predicates.append(CatalogueItem.series_id == series_id)
    if scale_id:
        predicates.append(CatalogueItem.scale_id == scale_id)
    if sort == "newest":
        # Historical imports deliberately have no OMA publication timestamp. They must not
        # appear as fresh news merely because this endpoint needs a fallback ordering.
        predicates.append(CatalogueItem.published_at.is_not(None))
    if ownership != "all" and auth is None:
        raise auth_error("AUTH_SESSION_EXPIRED", status.HTTP_401_UNAUTHORIZED)
    if auth is not None:
        owned_exists = exists(
            select(CollectionItem.id).where(
                CollectionItem.owner_user_id == auth.user.id,
                CollectionItem.catalogue_item_id == CatalogueItem.id,
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.deleted_at.is_(None),
            )
        )
        if ownership == "owned":
            predicates.append(owned_exists)
        elif ownership == "missing":
            predicates.append(~owned_exists)
        elif ownership == "missing_from_collection":
            predicates.append(~_in_main_collection(auth.user.id))
    execution_matches: dict[UUID, list[MatchedExecution]] = {}
    if q and (term := q.strip()):
        try:
            normalized_term = normalize_catalogue_search_text(term)
        except ValueError as exc:
            raise auth_error(
                "CATALOGUE_QUERY_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            ) from exc
        historical_snapshot = await public_saratov_facts(session)
        historical_ids, execution_matches = matching_saratov_facts(
            historical_snapshot, normalized_term, locale=locale
        )
        english_source_titles = reviewed_english_catalogue_search_titles(normalized_term)
        brand_keys = {
            normalize_catalogue_name(value)[1]
            for value in (
                term,
                catalogue_brand_display_name(term, "en"),
                catalogue_brand_display_name(term, "ru"),
                *marque_spellings(normalized_term),
            )
        }
        generic_match = or_(
            catalogue_search_predicate(normalized_term),
            CatalogueItem.brand_id.in_(
                select(CatalogueBrand.id).where(CatalogueBrand.normalized_name.in_(brand_keys))
            ),
            and_(
                CatalogueItem.name.in_(english_source_titles),
                or_(
                    CatalogueItem.display_name_en.is_(None),
                    func.trim(CatalogueItem.display_name_en) == "",
                    func.trim(CatalogueItem.display_name_en) == func.trim(CatalogueItem.name),
                ),
            ),
        )
        if is_historical_model_number_query(normalized_term):
            # A local guide can carry a family number before import of its historical facts.
            # Only include published group members with a visible, explicitly enabled guide.
            key = model_number_search_key(normalized_term)
            historical_ids.update(
                item_id
                for item_id in historical_snapshot.items
                if (pilot := pilot_for_item(settings, item_id))
                and pilot.number
                and model_number_search_key(pilot.number) == key
            )
            # In this cohort a historical-number query uses the reviewed
            # namespace, never partial raw or displayed fields (A1 ≠ A10).
            generic_match = and_(generic_match, CatalogueItem.id.notin_(historical_snapshot.items))
        predicates.append(or_(generic_match, CatalogueItem.id.in_(historical_ids)))
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .join(
                    CatalogueManufacturer,
                    CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                )
                .where(*predicates)
            )
        )
        or 0
    )
    statement, _brand, _series, _scale = _item_statement()
    order_by = _catalogue_order(
        sort_key=sort,
        manufacturer_group=manufacturer_group,
        series_id=series_id,
        historical_order=historical_order,
        series=_series,
        locale=locale,
    )
    rows = (
        await session.execute(
            statement.where(*predicates)
            .order_by(*order_by)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    primary_images = await primary_image_projections(
        session,
        storage,
        settings,
        [(row[0], row[1]) for row in rows],
        derivative_kind="gallery",
        locale=locale,
    )
    owned_item_ids, wishlist_states = (
        await _viewer_states(session, auth.user.id, [row[0].id for row in rows])
        if auth is not None
        else (set(), {})
    )
    historical = await public_saratov_facts(session, {row[0].id for row in rows})
    return CatalogueItemPage(
        items=[
            _item_response(
                *row,
                primary_image=primary_images.get(row[0].id),
                owned=row[0].id in owned_item_ids,
                wishlist_state=(
                    wishlist_states[row[0].id][0] if row[0].id in wishlist_states else None
                ),
                wishlist_item_id=(
                    wishlist_states[row[0].id][1] if row[0].id in wishlist_states else None
                ),
                locale=locale,
                historical_facts=historical.items.get(row[0].id),
                matched_executions=execution_matches.get(row[0].id),
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/items/{catalogue_item_id}", response_model=CatalogueItemResponse)
async def get_catalogue_item(
    catalogue_item_id: UUID,
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueItemResponse:
    locale = _viewer_locale(request, auth)
    statement, _brand, _series, _scale = _item_statement()
    row = (
        await session.execute(
            statement.where(
                CatalogueItem.id == catalogue_item_id,
                CatalogueItem.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    ).one_or_none()
    if row is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    aliases = list(
        (
            await session.execute(
                select(CatalogueAlias.value)
                .where(CatalogueAlias.catalogue_item_id == catalogue_item_id)
                .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
            )
        ).scalars()
    )
    settings = cast(Settings, request.app.state.settings)
    primary_images = await primary_image_projections(
        session,
        storage,
        settings,
        [(row[0], row[1])],
        derivative_kind="detail",
        locale=locale,
    )
    owned_item_ids, wishlist_states = (
        await _viewer_states(session, auth.user.id, [row[0].id])
        if auth is not None
        else (set(), {})
    )
    catalogue_section = await _item_catalogue_section(session, row[0].id, locale)
    historical = await public_saratov_facts(session, {row[0].id})
    result = _item_response(
        *row,
        aliases=aliases,
        primary_image=primary_images.get(row[0].id),
        owned=row[0].id in owned_item_ids,
        wishlist_state=(wishlist_states[row[0].id][0] if row[0].id in wishlist_states else None),
        wishlist_item_id=(wishlist_states[row[0].id][1] if row[0].id in wishlist_states else None),
        locale=locale,
        catalogue_section=catalogue_section,
        historical_facts=historical.items.get(row[0].id),
    )
    if catalogue_section and catalogue_section.key == PUBLIC_MANUFACTURER_GROUP_SARATOV:
        result.guide = guide_for_item(settings, row[0], locale)
    return result


@router.get("/items/{catalogue_item_id}/owned-copies", response_model=OwnedCatalogueCopies)
async def list_owned_catalogue_copies(
    catalogue_item_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
    response: Response,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    active_only: bool = False,
) -> OwnedCatalogueCopies:
    response.headers["Cache-Control"] = "private, no-store"
    shelf_filters = (
        (Collection.archived_at.is_(None), CollectionItem.archived_at.is_(None))
        if active_only
        else ()
    )
    page_size = 20
    rows = (
        await session.execute(
            select(
                CollectionItem.id,
                CollectionItem.name,
                Collection.name,
                CollectionItem.created_at,
            )
            .join(Collection, Collection.id == CollectionItem.collection_id)
            .join(CatalogueItem, CatalogueItem.id == CollectionItem.catalogue_item_id)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .where(
                *shelf_filters,
                Collection.owner_user_id == auth.user.id,
                CollectionItem.owner_user_id == auth.user.id,
                CollectionItem.catalogue_item_id == catalogue_item_id,
                CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
                CollectionItem.deleted_at.is_(None),
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
            )
            .order_by(CollectionItem.created_at.desc(), CollectionItem.id)
            .offset((page - 1) * page_size)
            .limit(page_size + 1)
        )
    ).all()
    return OwnedCatalogueCopies(
        items=[
            OwnedCatalogueCopy(
                id=item_id, name=name, collection_name=collection_name, created_at=created_at
            )
            for item_id, name, collection_name, created_at in rows[:page_size]
        ],
        has_more=len(rows) > page_size,
    )


@router.get(
    "/items/{catalogue_item_id}/provenance",
    response_model=CatalogueItemProvenanceResponse,
)
async def get_catalogue_item_provenance(
    catalogue_item_id: UUID,
    _auth: OptionalAuth,
    session: DBSession,
) -> CatalogueItemProvenanceResponse:
    resolved = await resolve_catalogue_item(session, catalogue_item_id)
    if resolved is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    item, _path = resolved
    manufacturer_is_public = await session.scalar(
        select(CatalogueManufacturer.id).where(
            CatalogueManufacturer.id == item.manufacturer_id,
            CatalogueManufacturer.editorial_state == "published",
        )
    )
    if item.editorial_state != "published" or manufacturer_is_public is None:
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    projection = await provenance_projection(session, catalogue_item=item)
    projection["requested_catalogue_item_id"] = catalogue_item_id
    return CatalogueItemProvenanceResponse.model_validate(projection)


@router.get("/brands", response_model=CatalogueBrandPage)
async def list_catalogue_brands(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 100,
) -> CatalogueBrandPage:
    public_brand = exists(
        select(CatalogueItem.id)
        .join(CatalogueManufacturer)
        .where(
            CatalogueItem.brand_id == CatalogueBrand.id,
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
            CatalogueManufacturer.editorial_state == "published",
        )
    )
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueBrand).where(public_brand)))
        or 0
    )
    rows = list(
        (
            await session.execute(
                select(CatalogueBrand)
                .where(public_brand)
                .order_by(CatalogueBrand.normalized_name, CatalogueBrand.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars()
    )
    return CatalogueBrandPage(
        items=[
            CatalogueBrandResponse(
                id=row.id,
                name=catalogue_brand_display_name(row.name, _viewer_locale(request, auth)),
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/manufacturers", response_model=CatalogueManufacturerPage)
async def list_catalogue_manufacturers(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    manufacturer_group: Annotated[str | None, Query(max_length=80)] = None,
) -> CatalogueManufacturerPage:
    locale = _viewer_locale(request, auth)
    visibility = await _public_manufacturer_predicate(session)
    ordering: tuple[Any, ...] = (
        CatalogueManufacturer.display_order,
        CatalogueManufacturer.normalized_name,
        CatalogueManufacturer.id,
    )
    if manufacturer_group is not None:
        group = await session.scalar(
            select(CataloguePresentationGroup).where(
                CataloguePresentationGroup.key == manufacturer_group,
                CataloguePresentationGroup.navigation_kind == "manufacturer_children",
                CataloguePresentationGroup.editorial_state == "published",
            )
        )
        if group is None:
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        members = select(CataloguePresentationGroupManufacturer.manufacturer_id).where(
            CataloguePresentationGroupManufacturer.presentation_group_id == group.id
        )
        pairs = await verified_production_pairs(session)
        assigned_ids = set().union(*pairs.values()) if pairs else set()
        eligible_ids = (
            set(
                (
                    await session.scalars(
                        select(CatalogueItem.id)
                        .join(CatalogueManufacturer)
                        .where(
                            CatalogueItem.id.in_(assigned_ids),
                            CatalogueItem.editorial_state == "published",
                            CatalogueItem.merged_into_id.is_(None),
                            CatalogueManufacturer.editorial_state == "published",
                        )
                    )
                ).all()
            )
            if assigned_ids
            else set()
        )
        assigned_makers = [key for key, ids in pairs.items() if ids & eligible_ids]
        visibility = CatalogueManufacturer.id.in_(members) & (
            CatalogueManufacturer.id.in_(assigned_makers)
            | exists(
                select(CatalogueItem.id).where(
                    CatalogueItem.manufacturer_id == CatalogueManufacturer.id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
            )
        )
        ordinal = (
            select(CataloguePresentationGroupManufacturer.ordinal)
            .where(
                CataloguePresentationGroupManufacturer.presentation_group_id == group.id,
                CataloguePresentationGroupManufacturer.manufacturer_id == CatalogueManufacturer.id,
            )
            .scalar_subquery()
        )
        ordering = (ordinal, CatalogueManufacturer.id)
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueManufacturer)
                .where(
                    CatalogueManufacturer.editorial_state == "published",
                    visibility,
                )
            )
        )
        or 0
    )
    rows = list(
        (
            await session.execute(
                select(CatalogueManufacturer)
                .where(
                    CatalogueManufacturer.editorial_state == "published",
                    visibility,
                )
                .order_by(*ordering)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars()
    )
    logos = await active_logo_projection(
        session,
        [("manufacturer", str(row.id)) for row in rows],
        locale=locale,
    )
    row_ids = [row.id for row in rows]
    pairs = await verified_production_pairs(session)
    assigned_ids = (
        set().union(*(pairs.get(maker_id, set()) for maker_id in row_ids)) if row_ids else set()
    )
    visible_items = (
        await session.execute(
            select(CatalogueItem.id, CatalogueItem.manufacturer_id)
            .join(CatalogueManufacturer)
            .where(
                or_(CatalogueItem.manufacturer_id.in_(row_ids), CatalogueItem.id.in_(assigned_ids)),
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    ).all()
    visible_ids = {item_id for item_id, _ in visible_items}
    item_counts = {
        maker_id: len(
            {item_id for item_id, primary in visible_items if primary == maker_id}
            | (pairs.get(maker_id, set()) & visible_ids)
        )
        for maker_id in row_ids
    }
    series_counts = {
        manufacturer_id: int(count)
        for manufacturer_id, count in (
            await session.execute(
                select(CatalogueSeries.manufacturer_id, func.count(CatalogueSeries.id))
                .where(
                    CatalogueSeries.manufacturer_id.in_(row_ids),
                    CatalogueSeries.editorial_state == "published",
                    CatalogueSeries.is_navigation_container.is_(False),
                    exists(
                        select(CatalogueItem.id).where(
                            CatalogueItem.series_id == CatalogueSeries.id,
                            CatalogueItem.editorial_state == "published",
                            CatalogueItem.merged_into_id.is_(None),
                        )
                    ),
                )
                .group_by(CatalogueSeries.manufacturer_id)
            )
        ).all()
    }
    return CatalogueManufacturerPage(
        items=[
            _manufacturer_response(
                row,
                locale,
                logos.get(("manufacturer", str(row.id))),
                item_count=item_counts.get(row.id, 0),
                series_count=series_counts.get(row.id, 0),
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/manufacturer-groups", response_model=CatalogueManufacturerGroupPage)
async def list_catalogue_manufacturer_groups(
    request: Request,
    _auth: OptionalAuth,
    session: DBSession,
) -> CatalogueManufacturerGroupPage:
    locale = _viewer_locale(request, _auth)
    landing_manufacturers = {
        _MANUFACTURER_LANDING_GROUPS[name]: (maker_id, description)
        for name, maker_id, description in await session.execute(
            select(
                CatalogueManufacturer.normalized_name,
                CatalogueManufacturer.id,
                CatalogueManufacturer.description_ru
                if locale == "ru"
                else CatalogueManufacturer.description_en,
            ).where(
                CatalogueManufacturer.normalized_name.in_(_MANUFACTURER_LANDING_GROUPS),
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    }
    navigation_groups = {row.key: row for row in await public_navigation_groups(session)}
    historical_description = await session.scalar(
        select(
            CataloguePresentationGroup.description_ru
            if locale == "ru"
            else CataloguePresentationGroup.description_en
        ).where(
            CataloguePresentationGroup.key == SARATOV_HISTORICAL_LINEAGE.key,
            CataloguePresentationGroup.editorial_state == "published",
        )
    )
    group_keys = tuple(dict.fromkeys((*PUBLIC_MANUFACTURER_GROUPS, *navigation_groups)))
    logo_targets = [("manufacturer_group", key) for key in group_keys]
    logo_targets.extend(
        ("manufacturer", str(manufacturer_id))
        for manufacturer_id, _ in landing_manufacturers.values()
    )
    logos = await active_logo_projection(session, logo_targets, locale=locale)
    rows: list[CatalogueManufacturerGroupResponse] = []
    for key in group_keys:
        navigation_group = navigation_groups.get(key)
        landing_manufacturer_id, landing_description = landing_manufacturers.get(key, (None, None))
        count = int(
            (
                await session.scalar(
                    select(func.count(func.distinct(CatalogueItem.id)))
                    .select_from(CatalogueItem)
                    .join(
                        CatalogueManufacturer,
                        CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                    )
                    .where(
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueItem.editorial_state == "published",
                        CatalogueManufacturer.editorial_state == "published",
                        await _manufacturer_group_predicate(session, key),
                    )
                )
            )
            or 0
        )
        series_count = int(
            (
                await session.scalar(
                    select(func.count(func.distinct(CatalogueSeries.id)))
                    .join(CatalogueItem, CatalogueItem.series_id == CatalogueSeries.id)
                    .join(
                        CatalogueManufacturer,
                        CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                    )
                    .where(
                        CatalogueSeries.editorial_state == "published",
                        CatalogueSeries.is_navigation_container.is_(False),
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueManufacturer.editorial_state == "published",
                        await _manufacturer_group_predicate(session, key),
                    )
                )
            )
            or 0
        )
        manufacturer_count = int(
            (
                await session.scalar(
                    select(func.count(func.distinct(CatalogueItem.manufacturer_id)))
                    .join(
                        CatalogueManufacturer,
                        CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                    )
                    .where(
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueManufacturer.editorial_state == "published",
                        await _manufacturer_group_predicate(session, key),
                    )
                )
            )
            or 0
        )
        if navigation_group is not None:
            member_ids = set(
                (
                    await session.scalars(
                        select(CataloguePresentationGroupManufacturer.manufacturer_id)
                        .join(CatalogueManufacturer)
                        .where(
                            CataloguePresentationGroupManufacturer.presentation_group_id
                            == navigation_group.id,
                            CatalogueManufacturer.editorial_state == "published",
                        )
                    )
                ).all()
            )
            visible_rows = (
                await session.execute(
                    select(CatalogueItem.id, CatalogueItem.manufacturer_id)
                    .join(CatalogueManufacturer)
                    .where(
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueManufacturer.editorial_state == "published",
                        await _manufacturer_group_predicate(session, key),
                    )
                )
            ).all()
            visible_ids = {item_id for item_id, _ in visible_rows}
            nonempty = {maker_id for _, maker_id in visible_rows}
            nonempty.update(
                maker_id
                for maker_id, ids in (await verified_production_pairs(session)).items()
                if ids & visible_ids
            )
            manufacturer_count = len(member_ids & nonempty)
        # Explicit group clears stop a secondary manufacturer fallback, while
        # ordinary absence and legacy disable retain the existing fallback.
        logo = logos.resolve(
            ("manufacturer_group", key),
            *(
                (("manufacturer", str(landing_manufacturer_id)),)
                if landing_manufacturer_id is not None
                else ()
            ),
        )
        rows.append(
            CatalogueManufacturerGroupResponse(
                key=key,
                item_count=count,
                display_name=(
                    navigation_group.display_name_ru
                    if locale == "ru"
                    else navigation_group.display_name_en
                )
                if navigation_group
                else None,
                description=(
                    navigation_group.description_ru
                    if locale == "ru"
                    else navigation_group.description_en
                )
                if navigation_group
                else (historical_description or saratov_description(locale))
                if key == PUBLIC_MANUFACTURER_GROUP_SARATOV
                else landing_description,
                navigation_kind=navigation_group.navigation_kind
                if navigation_group
                else "item_cohort",
                manufacturer_count=manufacturer_count,
                series_count=series_count,
                logo_url=logo.url if logo else None,
                logo_source_url=logo.source_url if logo else None,
                logo_attribution=logo.public_attribution if logo else None,
                landing_manufacturer_id=landing_manufacturer_id,
            )
        )
    return CatalogueManufacturerGroupPage(items=rows, total=len(rows))


@router.get(
    "/manufacturer-groups/{group_key}/manufacturers", response_model=CatalogueManufacturerPage
)
async def list_group_manufacturers(
    group_key: str,
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CatalogueManufacturerPage:
    return await list_catalogue_manufacturers(
        request=request,
        auth=auth,
        session=session,
        page=page,
        page_size=page_size,
        manufacturer_group=group_key,
    )


@router.get("/series", response_model=CatalogueSeriesPage)
async def list_catalogue_series(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    manufacturer_id: UUID | None = None,
    manufacturer_group: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CatalogueSeriesPage:
    locale = _viewer_locale(request, auth)
    if manufacturer_group and manufacturer_group not in await public_manufacturer_group_keys(
        session
    ):
        raise auth_error(
            "CATALOGUE_MANUFACTURER_GROUP_INVALID",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    predicates: list[ColumnElement[bool]] = [
        CatalogueSeries.editorial_state == "published",
        CatalogueSeries.is_navigation_container.is_(False),
    ]
    if manufacturer_id:
        predicates.append(CatalogueSeries.manufacturer_id == manufacturer_id)
    if manufacturer_group:
        group_predicate = await _manufacturer_group_predicate(session, manufacturer_group)
        base = (
            select(CatalogueSeries)
            .join(CatalogueItem, CatalogueItem.series_id == CatalogueSeries.id)
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .where(
                CatalogueItem.merged_into_id.is_(None),
                CatalogueItem.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
                group_predicate,
                *predicates,
            )
            .distinct()
        )
        count_statement = select(func.count()).select_from(base.subquery())
        total = int((await session.scalar(count_statement)) or 0)
        rows = list(
            (
                await session.execute(
                    base.order_by(
                        CatalogueSeries.display_order,
                        CatalogueSeries.normalized_name,
                        CatalogueSeries.id,
                    )
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).scalars()
        )
        logos = await active_logo_projection(
            session,
            [("series", str(row.id)) for row in rows],
            locale=locale,
        )
        return CatalogueSeriesPage(
            items=[
                _series_response(row, locale, logos.get(("series", str(row.id)))) for row in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
        )
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueSeries).where(*predicates)))
        or 0
    )
    rows = list(
        (
            await session.execute(
                select(CatalogueSeries)
                .where(*predicates)
                .order_by(
                    CatalogueSeries.display_order,
                    CatalogueSeries.normalized_name,
                    CatalogueSeries.id,
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars()
    )
    logos = await active_logo_projection(
        session,
        [("series", str(row.id)) for row in rows],
        locale=locale,
    )
    return CatalogueSeriesPage(
        items=[_series_response(row, locale, logos.get(("series", str(row.id)))) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/scales", response_model=CatalogueScalePage)
async def list_catalogue_scales(
    _auth: OptionalAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CatalogueScalePage:
    public_scale = exists(
        select(CatalogueItem.id)
        .join(CatalogueManufacturer)
        .where(
            CatalogueItem.scale_id == CatalogueScale.id,
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
            CatalogueManufacturer.editorial_state == "published",
        )
    )
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueScale).where(public_scale)))
        or 0
    )
    rows = list(
        (
            await session.execute(
                select(CatalogueScale)
                .where(public_scale)
                .order_by(CatalogueScale.denominator, CatalogueScale.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars()
    )
    return CatalogueScalePage(
        items=[CatalogueScaleResponse.model_validate(row, from_attributes=True) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/overview", response_model=CatalogueOverviewResponse)
async def get_catalogue_overview(
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
) -> CatalogueOverviewResponse:
    locale = _viewer_locale(request, auth)
    manufacturer_count = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueManufacturer)
                .where(
                    CatalogueManufacturer.editorial_state == "published",
                    await _public_manufacturer_predicate(session),
                )
            )
        )
        or 0
    )
    series_count = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueSeries)
                .where(
                    CatalogueSeries.editorial_state == "published",
                    CatalogueSeries.is_navigation_container.is_(False),
                )
            )
        )
        or 0
    )
    item_count = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .where(
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
            )
        )
        or 0
    )
    groups = (
        await session.execute(
            select(
                CataloguePresentationGroup.id,
                CataloguePresentationGroup.key,
                CataloguePresentationGroup.display_name_en,
                CataloguePresentationGroup.display_name_ru,
                CataloguePresentationGroup.description_en,
                CataloguePresentationGroup.description_ru,
                CataloguePresentationGroup.display_order,
                func.count(CataloguePresentationGroupItem.catalogue_item_id),
            )
            .join(CataloguePresentationGroupItem)
            .join(
                CatalogueItem, CatalogueItem.id == CataloguePresentationGroupItem.catalogue_item_id
            )
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .where(
                CataloguePresentationGroup.editorial_state == "published",
                CataloguePresentationGroup.navigation_kind == "item_cohort",
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
            .group_by(CataloguePresentationGroup.id)
            .order_by(CataloguePresentationGroup.display_order, CataloguePresentationGroup.key)
        )
    ).all()
    return CatalogueOverviewResponse(
        manufacturer_count=manufacturer_count,
        series_count=series_count,
        item_count=item_count,
        presentation_groups=[
            CataloguePresentationGroupResponse(
                id=group_id,
                key=key,
                display_name=display_ru if locale == "ru" else display_en,
                description=description_ru if locale == "ru" else description_en,
                display_order=display_order,
                item_count=int(count),
            )
            for (
                group_id,
                key,
                display_en,
                display_ru,
                description_en,
                description_ru,
                display_order,
                count,
            ) in groups
        ],
    )


@router.get("/manufacturers/{manufacturer_id}", response_model=CatalogueManufacturerDetailResponse)
async def get_catalogue_manufacturer(
    manufacturer_id: UUID,
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
) -> CatalogueManufacturerDetailResponse:
    locale = _viewer_locale(request, auth)
    manufacturer = await session.scalar(
        select(CatalogueManufacturer).where(
            CatalogueManufacturer.id == manufacturer_id,
            CatalogueManufacturer.editorial_state == "published",
        )
    )
    if manufacturer is None:
        raise auth_error("CATALOGUE_MANUFACTURER_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    series_rows = (
        await session.scalars(
            select(CatalogueSeries)
            .where(
                CatalogueSeries.manufacturer_id == manufacturer_id,
                CatalogueSeries.editorial_state == "published",
                CatalogueSeries.is_navigation_container.is_(False),
            )
            .order_by(CatalogueSeries.display_order, CatalogueSeries.normalized_name)
        )
    ).all()
    series_item_counts = {
        series_id: int(count)
        for series_id, count in (
            await session.execute(
                select(CatalogueItem.series_id, func.count(CatalogueItem.id))
                .where(
                    CatalogueItem.series_id.in_([row.id for row in series_rows]),
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
                .group_by(CatalogueItem.series_id)
            )
        ).all()
    }
    saratov_item = await _manufacturer_group_predicate(session, PUBLIC_MANUFACTURER_GROUP_SARATOV)
    item_count, saratov_item_count = (
        await session.execute(
            select(func.count(), func.count().filter(saratov_item))
            .select_from(CatalogueItem)
            .join(CatalogueManufacturer)
            .where(
                await maker_scope_predicate(session, [manufacturer_id]),
                CatalogueManufacturer.editorial_state == "published",
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
            )
        )
    ).one()
    landing_group = _MANUFACTURER_LANDING_GROUPS.get(manufacturer.normalized_name)
    logos = await active_logo_projection(
        session,
        [
            ("manufacturer", str(manufacturer.id)),
            *((("manufacturer_group", landing_group),) if landing_group else ()),
            *(("series", str(series_row.id)) for series_row in series_rows),
        ],
        locale=locale,
    )
    # Match the overview group's existing group-first, manufacturer-fallback semantics.
    # Other makers, including members of multi-manufacturer groups, remain independent.
    manufacturer_logo = logos.resolve(
        *((("manufacturer_group", landing_group),) if landing_group else ()),
        ("manufacturer", str(manufacturer.id)),
    )
    public_section_key = None
    if item_count > 0 and item_count == saratov_item_count:
        # A published factory page can share every model with the Saratov lineage.
        navigation_child = await session.scalar(
            select(_published_manufacturer_navigation_child(manufacturer.id))
        )
        if not navigation_child:
            public_section_key = PUBLIC_MANUFACTURER_GROUP_SARATOV
    return CatalogueManufacturerDetailResponse(
        manufacturer=_manufacturer_response(manufacturer, locale, manufacturer_logo),
        series=[
            CatalogueSeriesSummaryResponse(
                **_series_response(row, locale, logos.get(("series", str(row.id)))).model_dump(),
                item_count=series_item_counts.get(row.id, 0),
            )
            for row in series_rows
        ],
        item_count=int(item_count),
        public_section_key=public_section_key,
    )


@router.get("/series/{series_id}", response_model=CatalogueSeriesDetailResponse)
async def get_catalogue_series(
    series_id: UUID,
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
) -> CatalogueSeriesDetailResponse:
    locale = _viewer_locale(request, auth)
    row = (
        await session.execute(
            select(CatalogueSeries, CatalogueManufacturer)
            .join(CatalogueManufacturer)
            .where(
                CatalogueSeries.id == series_id,
                CatalogueSeries.editorial_state == "published",
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    ).one_or_none()
    if row is None:
        raise auth_error("CATALOGUE_SERIES_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    series_row, manufacturer = row
    item_count = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .where(
                    CatalogueItem.series_id == series_id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
            )
        )
        or 0
    )
    logos = await active_logo_projection(
        session,
        [("series", str(series_row.id)), ("manufacturer", str(manufacturer.id))],
        locale=locale,
    )
    return CatalogueSeriesDetailResponse(
        series=_series_response(series_row, locale, logos.get(("series", str(series_row.id)))),
        manufacturer=_manufacturer_response(
            manufacturer, locale, logos.get(("manufacturer", str(manufacturer.id)))
        ),
        item_count=item_count,
    )


class CatalogueCollectionCounts(BaseModel):
    groups: dict[str, int]
    manufacturers: dict[UUID, int]
    series: dict[UUID, int]


def _in_main_collection(owner_id: UUID) -> ColumnElement[bool]:
    """The web collection excludes the separate duplicates, archive and trash shelves."""
    return exists(
        select(CollectionItem.id)
        .join(Collection, Collection.id == CollectionItem.collection_id)
        .where(
            Collection.owner_user_id == owner_id,
            Collection.archived_at.is_(None),
            CollectionItem.owner_user_id == owner_id,
            CollectionItem.catalogue_item_id == CatalogueItem.id,
            CollectionItem.holding_role == "collection",
            CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
            CollectionItem.archived_at.is_(None),
            CollectionItem.deleted_at.is_(None),
        )
        .correlate(CatalogueItem)
    )


@router.get("/collection-counts")
async def catalogue_collection_counts(
    auth: CurrentAuth, session: DBSession, response: Response
) -> CatalogueCollectionCounts:
    """One private projection per catalogue page, independent of filters or pagination."""
    response.headers["Cache-Control"] = "private, no-store"
    groups = await public_manufacturer_group_keys(session)
    membership = [await _manufacturer_group_predicate(session, key) for key in groups]
    # Start with live catalogue IDs, not copies or possibly stale publication snapshots.
    # A model may appear in several maker scopes, but only once in each.
    rows = await session.execute(
        select(CatalogueItem.id, CatalogueItem.manufacturer_id, CatalogueSeries.id, *membership)
        .select_from(CatalogueItem)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(
            CatalogueSeries,
            and_(
                CatalogueSeries.id == CatalogueItem.series_id,
                CatalogueSeries.editorial_state == "published",
                CatalogueSeries.is_navigation_container.is_(False),
            ),
        )
        .where(
            CatalogueItem.merged_into_id.is_(None),
            CatalogueItem.editorial_state == "published",
            CatalogueManufacturer.editorial_state == "published",
            _in_main_collection(auth.user.id),
        )
    )
    group_counts: Counter[str] = Counter()
    maker_counts: Counter[UUID] = Counter()
    series_counts: Counter[UUID] = Counter()
    makers_by_item: dict[UUID, UUID] = {}
    for item_id, maker_id, series_id, *flags in rows:
        makers_by_item[item_id] = maker_id
        maker_counts[maker_id] += 1
        if series_id is not None:
            series_counts[series_id] += 1
        for key, member in zip(groups, flags, strict=True):
            if member:
                group_counts[key] += 1
    if makers_by_item:
        # Count each owned catalogue model once, even when the owner has several copies.
        cohort_counts = await session.execute(
            select(CataloguePresentationGroup.key, func.count())
            .join(CataloguePresentationGroupItem)
            .where(
                CataloguePresentationGroup.navigation_kind == "item_cohort",
                CataloguePresentationGroup.editorial_state == "published",
                CataloguePresentationGroup.key != SARATOV_HISTORICAL_LINEAGE.key,
                CataloguePresentationGroupItem.catalogue_item_id.in_(makers_by_item.keys()),
            )
            .group_by(CataloguePresentationGroup.key)
        )
        for cohort_key, count in cohort_counts:
            group_counts[cohort_key] = count
    for maker, assigned in (await verified_production_pairs(session)).items():
        extra = sum(makers_by_item[item] != maker for item in assigned & makers_by_item.keys())
        if extra:
            maker_counts[maker] += extra
    return CatalogueCollectionCounts(
        groups=group_counts, manufacturers=maker_counts, series=series_counts
    )


@router.get("/series/{series_id}/progress", response_model=CatalogueProgressResponse)
async def get_catalogue_series_progress(
    series_id: UUID, request: Request, auth: CurrentAuth, session: DBSession
) -> CatalogueProgressResponse:
    locale = requested_locale(request, auth.user.preferred_locale)
    series = await session.scalar(
        select(CatalogueSeries).where(
            CatalogueSeries.id == series_id,
            CatalogueSeries.editorial_state == "published",
        )
    )
    if series is None:
        raise auth_error("CATALOGUE_SERIES_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _catalogue_progress(
        session,
        user_id=auth.user.id,
        scope_kind="series",
        scope_key=str(series.id),
        catalogue_completeness=series.catalogue_completeness,
        release_state=series.release_state,
        label=(
            (series.display_name_ru if locale == "ru" else series.display_name_en) or series.name
        ),
        route=f"/catalogue/series/{series.id}",
    )


@router.get("/progress", response_model=CatalogueProgressPage)
async def list_catalogue_progress(
    request: Request, auth: CurrentAuth, session: DBSession
) -> CatalogueProgressPage:
    """Return bounded progress summaries for published scopes the viewer owns in."""

    locale = requested_locale(request, auth.user.preferred_locale)
    currently_owned_member = exists(
        select(CatalogueContentRevisionItem.catalogue_item_id)
        .join(
            CollectionItem,
            CollectionItem.catalogue_item_id == CatalogueContentRevisionItem.catalogue_item_id,
        )
        .where(
            CatalogueContentRevisionItem.revision_id == CatalogueContentRevision.id,
            CollectionItem.owner_user_id == auth.user.id,
            CollectionItem.lifecycle_status == LifecycleStatus.OWNED,
            CollectionItem.deleted_at.is_(None),
            or_(
                CatalogueContentRevision.scope_kind != "series",
                _current_series_progress_member(CatalogueContentRevision.scope_key),
            ),
        )
    )
    revisions = list(
        await session.scalars(
            select(CatalogueContentRevision)
            .where(
                CatalogueContentRevision.status == "published",
                CatalogueContentRevision.scope_kind.in_(["series", "presentation_group"]),
                currently_owned_member,
            )
            .order_by(CatalogueContentRevision.published_at.desc())
            .limit(12)
        )
    )
    result: list[CatalogueProgressResponse] = []
    for revision in revisions:
        if revision.scope_kind == "series":
            try:
                series_id = UUID(revision.scope_key)
            except ValueError:
                continue
            series = await session.scalar(
                select(CatalogueSeries).where(
                    CatalogueSeries.id == series_id,
                    CatalogueSeries.editorial_state == "published",
                )
            )
            if series is None:
                continue
            progress = await _catalogue_progress(
                session,
                user_id=auth.user.id,
                scope_kind="series",
                scope_key=revision.scope_key,
                catalogue_completeness=series.catalogue_completeness,
                release_state=series.release_state,
                label=(
                    (series.display_name_ru if locale == "ru" else series.display_name_en)
                    or series.name
                ),
                route=f"/catalogue/series/{series.id}",
            )
        elif revision.scope_kind == "presentation_group":
            group = await session.scalar(
                select(CataloguePresentationGroup).where(
                    CataloguePresentationGroup.key == revision.scope_key,
                    CataloguePresentationGroup.editorial_state == "published",
                )
            )
            if group is None:
                continue
            progress = await _catalogue_progress(
                session,
                user_id=auth.user.id,
                scope_kind="presentation_group",
                scope_key=revision.scope_key,
                catalogue_completeness="incomplete",
                release_state="unknown",
                label=(group.display_name_ru if locale == "ru" else group.display_name_en),
                route=f"/catalogue?group={group.key}",
            )
        else:
            continue
        result.append(progress)
    return CatalogueProgressPage(items=result)


@router.get("/presentation-groups/{group_key}/progress", response_model=CatalogueProgressResponse)
async def get_catalogue_presentation_group_progress(
    group_key: Annotated[str, Field(min_length=1, max_length=200)],
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
) -> CatalogueProgressResponse:
    locale = requested_locale(request, auth.user.preferred_locale)
    group = await session.scalar(
        select(CataloguePresentationGroup).where(
            CataloguePresentationGroup.key == group_key,
            CataloguePresentationGroup.editorial_state == "published",
        )
    )
    if group is None:
        raise auth_error("CATALOGUE_PRESENTATION_GROUP_INVALID", status.HTTP_404_NOT_FOUND)
    return await _catalogue_progress(
        session,
        user_id=auth.user.id,
        scope_kind="presentation_group",
        scope_key=group.key,
        catalogue_completeness="incomplete",
        release_state="unknown",
        label=(group.display_name_ru if locale == "ru" else group.display_name_en),
        route=f"/catalogue?group={group.key}",
    )


class CatalogueDiscoveryResponse(BaseModel):
    manufacturers: list[CatalogueManufacturerResponse]
    manufacturer_groups: list[CatalogueManufacturerGroupResponse]
    popular_models: list[CatalogueItemResponse]
    selection: Literal["favourites", "curated", "mixed"]


@router.get("/discovery", response_model=CatalogueDiscoveryResponse)
async def catalogue_discovery(
    request: Request,
    response: Response,
    auth: OptionalAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueDiscoveryResponse:
    """Public discovery with anonymous aggregates and viewer-scoped personal states."""
    response.headers["Cache-Control"] = "private, no-store"
    locale = _viewer_locale(request, auth)
    manufacturers: list[CatalogueManufacturerResponse] = []
    page = 1
    while True:
        maker_page = await list_catalogue_manufacturers(
            request, auth, session, page=page, page_size=100
        )
        manufacturers.extend(maker_page.items)
        if not maker_page.items or len(manufacturers) >= maker_page.total:
            break
        page += 1
    groups = await list_catalogue_manufacturer_groups(request, auth, session)

    # Existing Wishlist remains authoritative. Never expose counts, identities or notes.
    favourites = (
        select(
            WishlistItem.catalogue_item_id.label("item_id"),
            func.count(func.distinct(WishlistItem.user_id)).label("favourites"),
        )
        .join(User, User.id == WishlistItem.user_id)
        .where(
            WishlistItem.catalogue_item_id.is_not(None),
            WishlistItem.deleted_at.is_(None),
            WishlistItem.dismissed_at.is_(None),
            WishlistItem.fulfilled_at.is_(None),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            User.wishlist_visibility == "public",
            literal(not cast(Settings, request.app.state.settings).private_web_release),
        )
        .group_by(WishlistItem.catalogue_item_id)
        .subquery()
    )
    editorial_order = case(
        {item_id: index for index, item_id in enumerate(CURATED_MODEL_IDS)},
        value=CatalogueItem.id,
        else_=len(CURATED_MODEL_IDS),
    )
    ranked = list(
        await session.execute(
            select(CatalogueItem.id, favourites.c.favourites)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .join(favourites, favourites.c.item_id == CatalogueItem.id)
            .where(
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
            .order_by(favourites.c.favourites.desc(), editorial_order, CatalogueItem.id)
            .limit(100)
        )
    )
    ranked_ids = [item_id for item_id, _count in ranked]
    candidate_ids = list(dict.fromkeys([*ranked_ids, *CURATED_MODEL_IDS]))
    approved = await approved_primary_rows(session, candidate_ids, derivative_kind="gallery")
    statement, _brand, _series, _scale = _item_statement()
    rows = list(
        await session.execute(
            statement.where(
                CatalogueItem.id.in_(candidate_ids),
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    )
    by_id = {row[0].id: row for row in rows}
    remaining = [item_id for item_id in candidate_ids if item_id in approved and item_id in by_id]
    selected_ids: list[UUID] = []
    images: dict[UUID, CataloguePrimaryImageResponse] = {}
    while remaining and len(selected_ids) < DISCOVERY_MODEL_LIMIT:
        needed = DISCOVERY_MODEL_LIMIT - len(selected_ids)
        batch, remaining = remaining[:needed], remaining[needed:]
        grants = await primary_image_projections(
            session,
            storage,
            cast(Settings, request.app.state.settings),
            [(by_id[item_id][0], by_id[item_id][1]) for item_id in batch],
            derivative_kind="gallery",
            locale=locale,
            skip_unavailable=True,
        )
        images.update(grants)
        selected_ids.extend(item_id for item_id in batch if item_id in grants)
    owned, wishlist = (
        await _viewer_states(session, auth.user.id, selected_ids)
        if auth is not None
        else (set(), {})
    )
    popular_count = sum(item_id in ranked_ids for item_id in selected_ids)
    selection: Literal["favourites", "curated", "mixed"] = "curated"
    if popular_count:
        selection = "favourites" if popular_count == len(selected_ids) else "mixed"
    historical = await public_saratov_facts(session, set(selected_ids))
    return CatalogueDiscoveryResponse(
        manufacturers=manufacturers,
        manufacturer_groups=[group for group in groups.items if group.item_count > 0],
        popular_models=[
            _item_response(
                *by_id[item_id],
                primary_image=images[item_id],
                owned=item_id in owned,
                wishlist_state=wishlist[item_id][0] if item_id in wishlist else None,
                wishlist_item_id=wishlist[item_id][1] if item_id in wishlist else None,
                locale=locale,
                historical_facts=historical.items.get(item_id),
            )
            for item_id in selected_ids
        ],
        selection=selection,
    )
