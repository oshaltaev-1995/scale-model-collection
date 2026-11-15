"""Owner-only, audited Catalogue authoring with optimistic concurrency."""

from datetime import date, datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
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
from scale_model_collection.catalogue_presentation_groups import (
    PUBLIC_MANUFACTURER_GROUPS,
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
    CatalogueScale,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow

router = APIRouter(prefix="/api/v1/catalogue/authoring", tags=["catalogue-authoring"])
EditorialState = Literal["draft", "published", "archived"]
ItemEditorialState = Literal["draft", "published", "archived", "deleted"]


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
) -> ItemPage:
    predicates: list[ColumnElement[bool]] = [CatalogueItem.merged_into_id.is_(None)]
    if manufacturer_id is not None:
        predicates.append(CatalogueItem.manufacturer_id == manufacturer_id)
    if series_id is not None:
        predicates.append(CatalogueItem.series_id == series_id)
    if manufacturer_group is not None:
        if manufacturer_group not in PUBLIC_MANUFACTURER_GROUPS:
            raise auth_error(
                "CATALOGUE_MANUFACTURER_GROUP_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        predicates.append(public_manufacturer_group_predicate(manufacturer_group))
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
        values = payload.model_dump(
            exclude={"expected_lock_version", "aliases_to_add"}, exclude_unset=True
        )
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
        image_identity_changed = any(
            key in values and values[key] != getattr(row, key)
            for key in ("prototype_model", "colour_name")
        )
        for key, value in values.items():
            cleaned = _clean(value) if isinstance(value, str) else value
            setattr(row, key, cleaned)
            if key == "display_name_ru":
                row.normalized_display_name_ru = (
                    normalize_catalogue_name(cleaned)[1] if cleaned else None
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
        row.lock_version += 1
        new_scope = (
            "series" if row.series_id else "manufacturer",
            str(row.series_id or row.manufacturer_id),
        )
        if row.editorial_state == "published" and old_scope != new_scope:
            await publish_scope_revision(session, *old_scope, auth.user.id)
            await publish_scope_revision(session, *new_scope, auth.user.id)
        _audit(
            request,
            session,
            auth,
            row,
            "item_updated",
            extra={
                "media_decision_invalidated": invalidated_decision,
                "aliases_added": len(added_aliases),
                "publication_scope_changed": old_scope != new_scope,
            },
        )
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
