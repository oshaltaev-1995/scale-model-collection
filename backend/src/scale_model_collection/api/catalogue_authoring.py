"""Owner-only, audited Catalogue authoring with optimistic concurrency."""

import re
from datetime import date, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.catalogue_group_authoring import change_group_member
from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth, OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.catalogue_content_revisions import (
    publish_item_scope_revisions,
    publish_scope_revision,
)
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_media_review import (
    CatalogueIllustrationReviewError,
    continue_item_publication,
    editable_item_publication,
)
from scale_model_collection.catalogue_presentation_groups import (
    public_manufacturer_group_keys,
    public_manufacturer_group_predicate,
)
from scale_model_collection.catalogue_search import (
    catalogue_search_predicate,
    normalize_catalogue_search_text,
)
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueBrand,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaQuickPublishIntent,
    CatalogueScale,
    CatalogueSeries,
)
from scale_model_collection.r7_models import R7MediaRecoveryJob
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/catalogue/authoring", tags=["catalogue-authoring"])
EditorialState = Literal["draft", "published", "archived"]
ItemEditorialState = Literal["draft", "published", "archived", "deleted"]
ITEM_DISPLAY_TITLES = frozenset({"display_name_en", "display_name_ru"})
ITEM_EDITORIAL_FIELDS = ITEM_DISPLAY_TITLES | {
    "description_en",
    "description_ru",
    "display_order",
    "prototype_production_years",
    "prototype_production_years_source",
}
PROTOTYPE_YEAR_EXPRESSION = re.compile(
    r"(?:[≈~]\s*|(?:около|circa)\s+)?(?P<start>\d{4})"
    r"(?:\s*[-–—]\s*(?P<end>\d{4}|н\.\s*в\.|present|\?))?",
    re.IGNORECASE,
)


class VersionedMutation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_lock_version: int = Field(ge=1)


class ManufacturerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    display_name_en: str | None = Field(default=None, max_length=200)
    display_name_ru: str | None = Field(default=None, max_length=200)
    description_en: str | None = None
    description_ru: str | None = None
    official_website_url: str | None = Field(default=None, max_length=2048)
    display_order: int = Field(default=0, ge=0)
    is_catalogue_placeholder: bool = False


class ManufacturerUpdate(VersionedMutation):
    display_name_en: str | None = Field(default=None, max_length=200)
    display_name_ru: str | None = Field(default=None, max_length=200)
    description_en: str | None = None
    description_ru: str | None = None
    official_website_url: str | None = Field(default=None, max_length=2048)
    display_order: int | None = Field(default=None, ge=0)
    is_catalogue_placeholder: bool | None = None


class ManufacturerResponse(BaseModel):
    id: UUID
    name: str
    display_name_en: str | None
    display_name_ru: str | None
    description_en: str | None
    description_ru: str | None
    official_website_url: str | None
    display_order: int
    is_catalogue_placeholder: bool
    editorial_state: EditorialState
    published_at: datetime | None
    archived_at: datetime | None
    lock_version: int


class SeriesCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manufacturer_id: UUID
    name: str = Field(min_length=1, max_length=200)
    display_name_en: str | None = Field(default=None, max_length=200)
    display_name_ru: str | None = Field(default=None, max_length=200)
    description_en: str | None = None
    description_ru: str | None = None
    release_state: Literal["ongoing", "completed", "unknown"] = "unknown"
    catalogue_completeness: Literal["complete", "incomplete", "unknown"] = "unknown"
    expected_item_count: int | None = Field(default=None, ge=0)
    composition_source_url: str | None = Field(default=None, max_length=2048)
    composition_source_note: str | None = None
    release_start: date | None = None
    release_end: date | None = None
    release_date_precision: Literal["exact_day", "year", "unknown"] = "unknown"
    display_order: int = Field(default=0, ge=0)


class SeriesUpdate(VersionedMutation):
    display_name_en: str | None = Field(default=None, max_length=200)
    display_name_ru: str | None = Field(default=None, max_length=200)
    description_en: str | None = None
    description_ru: str | None = None
    release_state: Literal["ongoing", "completed", "unknown"] | None = None
    catalogue_completeness: Literal["complete", "incomplete", "unknown"] | None = None
    expected_item_count: int | None = Field(default=None, ge=0)
    composition_source_url: str | None = Field(default=None, max_length=2048)
    composition_source_note: str | None = None
    release_start: date | None = None
    release_end: date | None = None
    release_date_precision: Literal["exact_day", "year", "unknown"] | None = None
    display_order: int | None = Field(default=None, ge=0)


class SeriesResponse(BaseModel):
    id: UUID
    manufacturer_id: UUID
    name: str
    display_name_en: str | None
    display_name_ru: str | None
    description_en: str | None
    description_ru: str | None
    release_state: str
    catalogue_completeness: str
    expected_item_count: int | None
    composition_source_url: str | None
    composition_source_note: str | None
    release_start: date | None
    release_end: date | None
    release_date_precision: str
    display_order: int
    editorial_state: EditorialState
    published_at: datetime | None
    archived_at: datetime | None
    lock_version: int


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manufacturer_id: UUID
    series_id: UUID | None = None
    brand_id: UUID | None = None
    scale_id: UUID | None = None
    name: str = Field(min_length=1, max_length=240)
    display_name_en: str | None = Field(default=None, max_length=240)
    display_name_ru: str | None = Field(default=None, max_length=240)
    description_en: str | None = None
    description_ru: str | None = None
    article_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    prototype_model: str | None = Field(default=None, max_length=200)
    prototype_production_years: str | None = Field(default=None, max_length=80)
    prototype_production_years_source: str | None = Field(default=None, max_length=500)
    colour_name: str | None = Field(default=None, max_length=100)
    release_date: date | None = None
    display_order: int = Field(default=0, ge=0)
    aliases: list[str] = Field(default_factory=list, max_length=50)
    presentation_group_key: str | None = Field(default=None, min_length=1, max_length=200)


class ItemUpdate(VersionedMutation):
    manufacturer_id: UUID | None = None
    series_id: UUID | None = None
    brand_id: UUID | None = None
    scale_id: UUID | None = None
    display_name_en: str | None = Field(default=None, max_length=240)
    display_name_ru: str | None = Field(default=None, max_length=240)
    description_en: str | None = None
    description_ru: str | None = None
    article_number: str | None = Field(default=None, max_length=100)
    issue_number: str | None = Field(default=None, max_length=64)
    prototype_model: str | None = Field(default=None, max_length=200)
    prototype_production_years: str | None = Field(default=None, max_length=80)
    prototype_production_years_source: str | None = Field(default=None, max_length=500)
    colour_name: str | None = Field(default=None, max_length=100)
    release_date: date | None = None
    display_order: int | None = Field(default=None, ge=0)
    aliases_to_add: list[str] = Field(default_factory=list, max_length=50)


class ItemResponse(BaseModel):
    id: UUID
    manufacturer_id: UUID
    series_id: UUID | None
    brand_id: UUID | None
    scale_id: UUID | None
    name: str
    display_name: str | None = None
    display_name_en: str | None
    display_name_ru: str | None
    description_en: str | None
    description_ru: str | None
    article_number: str | None
    issue_number: str | None
    prototype_model: str | None
    prototype_production_years: str | None
    prototype_production_years_source: str | None
    colour_name: str | None
    release_date: date | None
    display_order: int
    editorial_state: ItemEditorialState
    published_at: datetime | None
    archived_at: datetime | None
    deleted_at: datetime | None
    lock_version: int
    aliases: list[str] = Field(default_factory=list)


class ItemPage(BaseModel):
    items: list[ItemResponse]
    page: int
    page_size: int
    total: int


class AuthoringOverview(BaseModel):
    manufacturers: dict[str, int]
    series: dict[str, int]
    items: dict[str, int]


def _response(row: object, response: type[BaseModel]) -> BaseModel:
    return response.model_validate(row, from_attributes=True)


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_prototype_years(years: str | None, source: str | None) -> None:
    if years is None:
        if source:
            raise auth_error(
                "CATALOGUE_PROTOTYPE_YEARS_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            )
        return
    match = PROTOTYPE_YEAR_EXPRESSION.fullmatch(years)
    if match is not None:
        start = int(match["start"])
        end = match["end"]
        if 1800 <= start <= 2199 and (
            end is None or not end.isdecimal() or start <= int(end) <= 2199
        ):
            return
    raise auth_error("CATALOGUE_PROTOTYPE_YEARS_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)


async def _locked(session: DBSession, model: Any, row_id: UUID, expected: int) -> Any:
    # Item revisions can reference other already-locked items via foreign keys.
    row = await session.scalar(
        select(model).where(model.id == row_id).with_for_update(key_share=model is CatalogueItem)
    )
    if row is None:
        raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    _require_version(row, expected)
    return row


def _require_version(row: Any, expected: int) -> None:
    if row.lock_version != expected:
        raise auth_error(
            "CATALOGUE_AUTHORING_VERSION_CONFLICT",
            status.HTTP_409_CONFLICT,
            lock_version=row.lock_version,
        )


def _require_editable_item(item: CatalogueItem) -> None:
    if item.merged_into_id is not None:
        raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if item.editorial_state == "deleted":
        raise auth_error("CATALOGUE_ITEM_DELETED", status.HTTP_409_CONFLICT)


async def _require_published_parents(
    session: DBSession, manufacturer_id: UUID, series_id: UUID | None = None
) -> None:
    # Every child publisher locks series before manufacturer. Parent archive owns the same
    # row before counting public children, so the state and dependency checks serialize.
    if series_id is not None:
        series = await session.get(
            CatalogueSeries, series_id, with_for_update=True, populate_existing=True
        )
        if series is None or series.editorial_state != "published":
            raise auth_error("CATALOGUE_PARENT_NOT_PUBLISHED", status.HTTP_409_CONFLICT)
    maker = await session.get(
        CatalogueManufacturer, manufacturer_id, with_for_update=True, populate_existing=True
    )
    if maker is None or maker.editorial_state != "published":
        raise auth_error("CATALOGUE_PARENT_NOT_PUBLISHED", status.HTTP_409_CONFLICT)


def _audit(
    request: Request,
    session: DBSession,
    auth: OwnerAdminUnsafeAuth,
    row: Any,
    action: str,
    *,
    extra: dict[str, object] | None = None,
) -> None:
    metadata: dict[str, object] = {
        "editorial_state": row.editorial_state,
        "lock_version": row.lock_version,
    }
    metadata.update(extra or {})
    audit(
        session,
        action=f"catalogue.authoring.{action}",
        actor_user_id=auth.user.id,
        target_user_id=None,
        resource_type=type(row).__name__,
        resource_id=row.id,
        request_id=getattr(request.state, "request_id", None),
        metadata=metadata,
    )


async def _publish_revision(session: DBSession, item: CatalogueItem, actor_id: UUID) -> None:
    await publish_item_scope_revisions(session, item, actor_id)


async def _append_aliases(session: DBSession, item_id: UUID, aliases: list[str]) -> list[str]:
    existing = set(
        await session.scalars(
            select(CatalogueAlias.normalized_value).where(
                CatalogueAlias.catalogue_item_id == item_id
            )
        )
    )
    added: list[str] = []
    for raw in aliases:
        display, normalized = normalize_catalogue_name(raw)
        if normalized in existing:
            continue
        session.add(
            CatalogueAlias(
                id=uuid4(), catalogue_item_id=item_id, value=display, normalized_value=normalized
            )
        )
        existing.add(normalized)
        added.append(display)
    return added


async def _item_response(session: DBSession, row: CatalogueItem, locale: str) -> ItemResponse:
    response = ItemResponse.model_validate(row, from_attributes=True)
    response.display_name = catalogue_item_display_name(row, locale)
    response.aliases = list(
        await session.scalars(
            select(CatalogueAlias.value)
            .where(CatalogueAlias.catalogue_item_id == row.id)
            .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
        )
    )
    return response


@router.get("/overview", response_model=AuthoringOverview)
async def overview(_auth: OwnerAdminAuth, session: DBSession) -> AuthoringOverview:
    async def counts(model: Any) -> dict[str, int]:
        rows = (
            await session.execute(
                select(model.editorial_state, func.count()).group_by(model.editorial_state)
            )
        ).all()
        return {state: int(count) for state, count in rows}

    return AuthoringOverview(
        manufacturers=await counts(CatalogueManufacturer),
        series=await counts(CatalogueSeries),
        items=await counts(CatalogueItem),
    )


@router.get("/manufacturers", response_model=list[ManufacturerResponse])
async def manufacturers(_auth: OwnerAdminAuth, session: DBSession) -> list[ManufacturerResponse]:
    rows = (
        await session.scalars(
            select(CatalogueManufacturer).order_by(
                CatalogueManufacturer.display_order, CatalogueManufacturer.normalized_name
            )
        )
    ).all()
    return [_response(row, ManufacturerResponse) for row in rows]  # type: ignore[misc]


@router.get("/manufacturers/{row_id}", response_model=ManufacturerResponse)
async def get_manufacturer(
    row_id: UUID, _auth: OwnerAdminAuth, session: DBSession
) -> ManufacturerResponse:
    row = await session.get(CatalogueManufacturer, row_id)
    if row is None:
        raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return cast(ManufacturerResponse, _response(row, ManufacturerResponse))


@router.post(
    "/manufacturers", response_model=ManufacturerResponse, status_code=status.HTTP_201_CREATED
)
async def create_manufacturer(
    payload: ManufacturerCreate, request: Request, auth: OwnerAdminUnsafeAuth, session: DBSession
) -> ManufacturerResponse:
    name, normalized = normalize_catalogue_name(payload.name, maximum_length=200)
    async with session.begin():
        if await session.scalar(
            select(CatalogueManufacturer.id).where(
                CatalogueManufacturer.normalized_name == normalized
            )
        ):
            raise auth_error("CATALOGUE_MANUFACTURER_EXISTS", status.HTTP_409_CONFLICT)
        row = CatalogueManufacturer(
            id=uuid4(),
            name=name,
            normalized_name=normalized,
            editorial_state="draft",
            display_name_en=_clean(payload.display_name_en),
            display_name_ru=_clean(payload.display_name_ru),
            description_en=_clean(payload.description_en),
            description_ru=_clean(payload.description_ru),
            official_website_url=_clean(payload.official_website_url),
            display_order=payload.display_order,
            is_catalogue_placeholder=payload.is_catalogue_placeholder,
            lock_version=1,
        )
        session.add(row)
        await session.flush()
        _audit(request, session, auth, row, "manufacturer_created")
    return _response(row, ManufacturerResponse)  # type: ignore[return-value]


@router.patch("/manufacturers/{row_id}", response_model=ManufacturerResponse)
async def update_manufacturer(
    row_id: UUID,
    payload: ManufacturerUpdate,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ManufacturerResponse:
    async with session.begin():
        row = await _locked(session, CatalogueManufacturer, row_id, payload.expected_lock_version)
        for key, value in payload.model_dump(
            exclude={"expected_lock_version"}, exclude_unset=True
        ).items():
            setattr(row, key, _clean(value) if isinstance(value, str) else value)
        row.lock_version += 1
        _audit(request, session, auth, row, "manufacturer_updated")
    return _response(row, ManufacturerResponse)  # type: ignore[return-value]


@router.get("/series", response_model=list[SeriesResponse])
async def series(_auth: OwnerAdminAuth, session: DBSession) -> list[SeriesResponse]:
    rows = (
        await session.scalars(
            select(CatalogueSeries).order_by(
                CatalogueSeries.display_order, CatalogueSeries.normalized_name
            )
        )
    ).all()
    return [_response(row, SeriesResponse) for row in rows]  # type: ignore[misc]


@router.get("/series/{row_id}", response_model=SeriesResponse)
async def get_series(row_id: UUID, _auth: OwnerAdminAuth, session: DBSession) -> SeriesResponse:
    row = await session.get(CatalogueSeries, row_id)
    if row is None:
        raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return cast(SeriesResponse, _response(row, SeriesResponse))


@router.post("/series", response_model=SeriesResponse, status_code=status.HTTP_201_CREATED)
async def create_series(
    payload: SeriesCreate, request: Request, auth: OwnerAdminUnsafeAuth, session: DBSession
) -> SeriesResponse:
    name, normalized = normalize_catalogue_name(payload.name, maximum_length=200)
    async with session.begin():
        if await session.get(CatalogueManufacturer, payload.manufacturer_id) is None:
            raise auth_error("CATALOGUE_MANUFACTURER_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if await session.scalar(
            select(CatalogueSeries.id).where(
                CatalogueSeries.manufacturer_id == payload.manufacturer_id,
                CatalogueSeries.normalized_name == normalized,
            )
        ):
            raise auth_error("CATALOGUE_SERIES_EXISTS", status.HTTP_409_CONFLICT)
        row = CatalogueSeries(
            id=uuid4(),
            name=name,
            normalized_name=normalized,
            editorial_state="draft",
            lock_version=1,
            **payload.model_dump(exclude={"name"}),
        )
        session.add(row)
        await session.flush()
        _audit(request, session, auth, row, "series_created")
    return _response(row, SeriesResponse)  # type: ignore[return-value]


@router.patch("/series/{row_id}", response_model=SeriesResponse)
async def update_series(
    row_id: UUID,
    payload: SeriesUpdate,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> SeriesResponse:
    async with session.begin():
        row = await _locked(session, CatalogueSeries, row_id, payload.expected_lock_version)
        for key, value in payload.model_dump(
            exclude={"expected_lock_version"}, exclude_unset=True
        ).items():
            setattr(row, key, _clean(value) if isinstance(value, str) else value)
        row.lock_version += 1
        _audit(request, session, auth, row, "series_updated")
    return _response(row, SeriesResponse)  # type: ignore[return-value]


@router.get("/items", response_model=list[ItemResponse])
async def items(request: Request, auth: OwnerAdminAuth, session: DBSession) -> list[ItemResponse]:
    rows = (
        await session.scalars(
            select(CatalogueItem)
            .where(CatalogueItem.merged_into_id.is_(None))
            .order_by(CatalogueItem.display_order, CatalogueItem.normalized_name)
        )
    ).all()
    locale = requested_locale(request, auth.user.preferred_locale)
    return [await _item_response(session, row, locale) for row in rows]


@router.get("/items/page", response_model=ItemPage)
async def item_page(
    request: Request,
    auth: OwnerAdminAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 24,
    q: Annotated[str | None, Query(max_length=200)] = None,
    manufacturer_id: UUID | None = None,
    manufacturer_group: Annotated[str | None, Query(max_length=80)] = None,
    series_id: UUID | None = None,
    editorial_state: ItemEditorialState | None = None,
) -> ItemPage:
    predicates: list[ColumnElement[bool]] = [CatalogueItem.merged_into_id.is_(None)]
    if editorial_state is not None:
        predicates.append(CatalogueItem.editorial_state == editorial_state)
    if manufacturer_id is not None:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    if series_id is not None:
        predicates.append(CatalogueItem.series_id == series_id)
    if manufacturer_group is not None:
        if manufacturer_group not in await public_manufacturer_group_keys(session):
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        predicates.append(await public_manufacturer_group_predicate(session, manufacturer_group))
    if q and q.strip():
        try:
            predicates.append(catalogue_search_predicate(normalize_catalogue_search_text(q)))
        except ValueError as exc:
            raise auth_error(
                "CATALOGUE_QUERY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc

    base = (
        select(CatalogueItem)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .where(*predicates)
    )
    total = int((await session.scalar(select(func.count()).select_from(base.subquery()))) or 0)
    rows = list(
        await session.scalars(
            base.order_by(
                CatalogueItem.display_order,
                CatalogueItem.normalized_name,
                CatalogueItem.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    locale = requested_locale(request, auth.user.preferred_locale)
    return ItemPage(
        items=[await _item_response(session, row, locale) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/items/{row_id}", response_model=ItemResponse)
async def get_item(
    row_id: UUID, request: Request, auth: OwnerAdminAuth, session: DBSession
) -> ItemResponse:
    row = await session.get(CatalogueItem, row_id)
    if row is None or row.merged_into_id is not None:
        raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return await _item_response(session, row, requested_locale(request, auth.user.preferred_locale))


@router.post("/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: ItemCreate, request: Request, auth: OwnerAdminUnsafeAuth, session: DBSession
) -> ItemResponse:
    name, normalized = normalize_catalogue_name(payload.name)
    values = payload.model_dump(
        exclude={"name", "display_name_ru", "aliases", "presentation_group_key"}
    )
    years = _clean(payload.prototype_production_years)
    years_source = _clean(payload.prototype_production_years_source)
    _validate_prototype_years(years, years_source)
    values.update(prototype_production_years=years, prototype_production_years_source=years_source)
    display_ru = _clean(payload.display_name_ru)
    async with session.begin():
        maker = await session.get(CatalogueManufacturer, payload.manufacturer_id)
        if maker is None:
            raise auth_error("CATALOGUE_MANUFACTURER_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if payload.series_id:
            series_row = await session.get(CatalogueSeries, payload.series_id)
            if series_row is None or series_row.manufacturer_id != payload.manufacturer_id:
                raise auth_error("CATALOGUE_SERIES_INVALID", status.HTTP_409_CONFLICT)
            if payload.issue_number and await session.scalar(
                select(CatalogueItem.id).where(
                    CatalogueItem.series_id == payload.series_id,
                    CatalogueItem.issue_number == payload.issue_number.strip(),
                )
            ):
                raise auth_error("CATALOGUE_ITEM_ISSUE_EXISTS", status.HTTP_409_CONFLICT)
        row = CatalogueItem(
            id=uuid4(),
            name=name,
            normalized_name=normalized,
            display_name_ru=display_ru,
            normalized_display_name_ru=normalize_catalogue_name(display_ru)[1]
            if display_ru
            else None,
            editorial_state="draft",
            lock_version=1,
            **values,
        )
        session.add(row)
        await session.flush()
        await _append_aliases(session, row.id, payload.aliases)
        if payload.presentation_group_key is not None:
            await change_group_member(
                session,
                key=payload.presentation_group_key,
                item=row,
                request=request,
                auth=auth,
            )
        _audit(request, session, auth, row, "item_created")
    return await _item_response(session, row, requested_locale(request, auth.user.preferred_locale))


async def _require_title_work_idle(session: DBSession, item_id: UUID) -> None:
    # Read under the item lock, without locking intents or jobs in reverse order.
    # Quick Publish and R7 recheck their expected item facts on their own writes.
    quick_publish = (
        select(CatalogueMediaQuickPublishIntent.id)
        .join(
            CatalogueMedia, CatalogueMedia.id == CatalogueMediaQuickPublishIntent.catalogue_media_id
        )
        .where(
            CatalogueMediaQuickPublishIntent.catalogue_item_id == item_id,
            or_(
                CatalogueMediaQuickPublishIntent.status.in_(
                    ("processing", "advancing", "verification_failed")
                ),
                and_(
                    CatalogueMediaQuickPublishIntent.status == "awaiting_upload",
                    CatalogueMedia.upload_expires_at > func.clock_timestamp(),
                ),
            ),
        )
        .exists()
    )
    r7 = (
        select(R7MediaRecoveryJob.id)
        .where(
            R7MediaRecoveryJob.catalogue_item_id == item_id,
            R7MediaRecoveryJob.state.in_(
                ("draft", "ready", "running", "paused", "cancel_requested")
            ),
        )
        .exists()
    )
    if await session.scalar(select(or_(quick_publish, r7))):
        raise auth_error("CATALOGUE_AUTHORING_MEDIA_WORK_ACTIVE", status.HTTP_409_CONFLICT)


@router.patch("/items/{row_id}", response_model=ItemResponse)
async def update_item(
    row_id: UUID,
    payload: ItemUpdate,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    async with session.begin():
        row = await _locked(session, CatalogueItem, row_id, payload.expected_lock_version)
        _require_editable_item(row)
        old_scope = (
            "series" if row.series_id else "manufacturer",
            str(row.series_id or row.manufacturer_id),
        )
        submitted = payload.model_dump(
            exclude={"expected_lock_version", "aliases_to_add"}, exclude_unset=True
        )
        values = {}
        for key, value in submitted.items():
            cleaned = _clean(value) if isinstance(value, str) else value
            if cleaned != getattr(row, key):
                values[key] = cleaned
        years_fields = {"prototype_production_years", "prototype_production_years_source"}
        if years_fields.intersection(values):
            _validate_prototype_years(
                values.get("prototype_production_years", row.prototype_production_years),
                values.get(
                    "prototype_production_years_source", row.prototype_production_years_source
                ),
            )
        previous_publication = None
        changed_title = bool(ITEM_DISPLAY_TITLES.intersection(values))
        editorial_title = changed_title and values.keys() <= ITEM_EDITORIAL_FIELDS
        if changed_title or years_fields.intersection(values):
            await _require_title_work_idle(session, row.id)
        if editorial_title:
            previous_publication = await editable_item_publication(session, row.id)
        target_manufacturer_id = values.get("manufacturer_id", row.manufacturer_id)
        target_series_id = values.get("series_id", row.series_id)
        if target_manufacturer_id is None:
            raise auth_error("CATALOGUE_MANUFACTURER_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        lock_parents = row.editorial_state == "published" and (
            target_manufacturer_id != row.manufacturer_id or target_series_id != row.series_id
        )
        # A taxonomy edit can move a published model into a draft series. Lock
        # destinations in publication order to serialize cohort and archive checks.
        target_series = (
            await session.get(
                CatalogueSeries,
                target_series_id,
                with_for_update=lock_parents,
                populate_existing=lock_parents,
            )
            if target_series_id is not None
            else None
        )
        maker = await session.get(
            CatalogueManufacturer,
            target_manufacturer_id,
            with_for_update=lock_parents,
            populate_existing=lock_parents,
        )
        if maker is None:
            raise auth_error("CATALOGUE_MANUFACTURER_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if lock_parents and target_series_id is None and maker.editorial_state == "archived":
            raise auth_error("CATALOGUE_PARENT_NOT_PUBLISHED", status.HTTP_409_CONFLICT)
        if target_series_id is not None:
            if target_series is None or target_series.manufacturer_id != target_manufacturer_id:
                raise auth_error("CATALOGUE_SERIES_INVALID", status.HTTP_409_CONFLICT)
            target_issue = values.get("issue_number", row.issue_number)
            if target_issue and await session.scalar(
                select(CatalogueItem.id)
                .where(
                    CatalogueItem.series_id == target_series_id,
                    CatalogueItem.issue_number == target_issue.strip(),
                    CatalogueItem.id != row.id,
                )
                .limit(1)
            ):
                raise auth_error("CATALOGUE_ITEM_ISSUE_EXISTS", status.HTTP_409_CONFLICT)
        if "brand_id" in values and values["brand_id"] is not None:
            if await session.get(CatalogueBrand, values["brand_id"]) is None:
                raise auth_error("CATALOGUE_BRAND_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if "scale_id" in values and values["scale_id"] is not None:
            if await session.get(CatalogueScale, values["scale_id"]) is None:
                raise auth_error("CATALOGUE_SCALE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        image_identity_changed = bool({"prototype_model", "colour_name"}.intersection(values))
        for key, value in values.items():
            setattr(row, key, value)
            if key == "display_name_ru":
                row.normalized_display_name_ru = (
                    normalize_catalogue_name(value)[1] if value else None
                )
        invalidated_decision = False
        if image_identity_changed:
            decision = await session.scalar(
                select(CatalogueItemMediaDecision)
                .where(
                    CatalogueItemMediaDecision.catalogue_item_id == row.id,
                    CatalogueItemMediaDecision.superseded_at.is_(None),
                )
                .with_for_update()
            )
            if decision is not None:
                decision.superseded_at = utcnow()
                invalidated_decision = True
        added_aliases = await _append_aliases(session, row.id, payload.aliases_to_add)
        if values or added_aliases:
            row.lock_version += 1
        new_scope = (
            "series" if row.series_id else "manufacturer",
            str(row.series_id or row.manufacturer_id),
        )
        if row.editorial_state == "published" and old_scope != new_scope:
            await publish_scope_revision(session, *old_scope, auth.user.id)
            await publish_scope_revision(session, *new_scope, auth.user.id)
        if values or added_aliases:
            evidence: dict[str, object] = {
                "media_decision_invalidated": invalidated_decision,
                "aliases_added": len(added_aliases),
                "publication_scope_changed": old_scope != new_scope,
            }
            if previous_publication is not None:
                try:
                    await session.flush()
                    continuation = await continue_item_publication(
                        session, previous=previous_publication, actor_id=auth.user.id
                    )
                except CatalogueIllustrationReviewError as exc:
                    raise auth_error(exc.code, status.HTTP_409_CONFLICT) from exc
                evidence.update(
                    {
                        "publication_continuation_reason": "editorial_display_title",
                        "previous_publication_id": str(previous_publication.id),
                        "continued_publication_id": str(continuation.id),
                    }
                )
            elif editorial_title:
                await session.flush()
                if await editable_item_publication(session, row.id) is not None:
                    # Reverting an old name may accidentally make a stale event match.
                    # A title edit may continue a valid event, but cannot reactivate one.
                    raise auth_error(
                        "CATALOGUE_AUTHORING_PUBLICATION_CHANGED", status.HTTP_409_CONFLICT
                    )
            _audit(request, session, auth, row, "item_updated", extra=evidence)
    return await _item_response(session, row, requested_locale(request, auth.user.preferred_locale))


async def _state_change(
    model: type,
    response: type[BaseModel],
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
    target: EditorialState,
) -> BaseModel:
    async with session.begin():
        row = await _locked(session, model, row_id, payload.expected_lock_version)
        if isinstance(row, CatalogueItem):
            _require_editable_item(row)
        if target == "published":
            if isinstance(row, CatalogueSeries):
                await _require_published_parents(session, row.manufacturer_id)
            if isinstance(row, CatalogueItem):
                await _require_published_parents(session, row.manufacturer_id, row.series_id)
            row.editorial_state = "published"
            row.published_at = row.published_at or utcnow()
            row.archived_at = None
        else:
            if isinstance(row, CatalogueManufacturer):
                series_count = await session.scalar(
                    select(func.count())
                    .select_from(CatalogueSeries)
                    .where(
                        CatalogueSeries.manufacturer_id == row.id,
                        CatalogueSeries.editorial_state == "published",
                    )
                )
                direct_item_count = await session.scalar(
                    select(func.count())
                    .select_from(CatalogueItem)
                    .where(
                        CatalogueItem.manufacturer_id == row.id,
                        CatalogueItem.series_id.is_(None),
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueItem.editorial_state == "published",
                    )
                )
                if series_count or direct_item_count:
                    raise auth_error(
                        "CATALOGUE_PUBLISHED_CHILDREN_EXIST",
                        status.HTTP_409_CONFLICT,
                        published_series_count=series_count or 0,
                        published_direct_item_count=direct_item_count or 0,
                    )
            elif isinstance(row, CatalogueSeries) and await session.scalar(
                select(CatalogueItem.id)
                .where(
                    CatalogueItem.series_id == row.id,
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                )
                .limit(1)
            ):
                raise auth_error("CATALOGUE_PUBLISHED_CHILDREN_EXIST", status.HTTP_409_CONFLICT)
            row.editorial_state = "archived"
            row.archived_at = utcnow()
        row.lock_version += 1
        if isinstance(row, CatalogueItem):
            await _publish_revision(session, row, auth.user.id)
        _audit(request, session, auth, row, f"{type(row).__name__.lower()}_{target}")
    result = _response(row, response)
    if isinstance(row, CatalogueItem) and isinstance(result, ItemResponse):
        locale = requested_locale(request, auth.user.preferred_locale)
        result.display_name = catalogue_item_display_name(row, locale)
    return result


@router.post("/manufacturers/{row_id}/publish", response_model=ManufacturerResponse)
async def publish_manufacturer(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ManufacturerResponse:
    return cast(
        ManufacturerResponse,
        await _state_change(
            CatalogueManufacturer,
            ManufacturerResponse,
            row_id,
            payload,
            request,
            auth,
            session,
            "published",
        ),
    )


@router.post("/manufacturers/{row_id}/archive", response_model=ManufacturerResponse)
async def archive_manufacturer(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ManufacturerResponse:
    return cast(
        ManufacturerResponse,
        await _state_change(
            CatalogueManufacturer,
            ManufacturerResponse,
            row_id,
            payload,
            request,
            auth,
            session,
            "archived",
        ),
    )


@router.post("/series/{row_id}/publish", response_model=SeriesResponse)
async def publish_series(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> SeriesResponse:
    return cast(
        SeriesResponse,
        await _state_change(
            CatalogueSeries, SeriesResponse, row_id, payload, request, auth, session, "published"
        ),
    )


@router.post("/series/{row_id}/archive", response_model=SeriesResponse)
async def archive_series(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> SeriesResponse:
    return cast(
        SeriesResponse,
        await _state_change(
            CatalogueSeries, SeriesResponse, row_id, payload, request, auth, session, "archived"
        ),
    )


@router.post("/items/{row_id}/publish", response_model=ItemResponse)
async def publish_item(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    return cast(
        ItemResponse,
        await _state_change(
            CatalogueItem, ItemResponse, row_id, payload, request, auth, session, "published"
        ),
    )


@router.post("/items/{row_id}/archive", response_model=ItemResponse)
async def archive_item(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    return cast(
        ItemResponse,
        await _state_change(
            CatalogueItem, ItemResponse, row_id, payload, request, auth, session, "archived"
        ),
    )


@router.post("/items/{row_id}/delete", response_model=ItemResponse)
async def delete_item(
    row_id: UUID,
    payload: VersionedMutation,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> ItemResponse:
    """Withdraw one exact record permanently from public use and retain its references."""

    async with session.begin():
        row = await session.scalar(
            select(CatalogueItem)
            .where(CatalogueItem.id == row_id, CatalogueItem.merged_into_id.is_(None))
            .with_for_update(key_share=True)
        )
        if row is None:
            raise auth_error("CATALOGUE_AUTHORING_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if row.editorial_state != "deleted":
            _require_version(row, payload.expected_lock_version)
            row.editorial_state = "deleted"
            row.deleted_at = utcnow()
            row.lock_version += 1
            await _publish_revision(session, row, auth.user.id)
            _audit(request, session, auth, row, "catalogueitem_deleted")
    return await _item_response(session, row, requested_locale(request, auth.user.preferred_locale))
