"""Public read-only execution/colour contract; administration/import is deferred."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field

from scale_model_collection.api.catalogue_historical_facts import (
    HistoricalModelNumberResponse,
    HistoricalPeriodResponse,
    HistoricalTradeArticleResponse,
)
from scale_model_collection.auth import DBSession, OptionalAuth, auth_error
from scale_model_collection.catalogue_display_images import optional_zoom_url
from scale_model_collection.catalogue_display_names import requested_locale
from scale_model_collection.catalogue_executions import ExecutionReviewError, public_execution_rows
from scale_model_collection.catalogue_guides import (
    colour_generations,
    guide_colour_label,
    pilot_for_item,
)
from scale_model_collection.catalogue_historical_facts import HistoricalFacts, public_saratov_facts
from scale_model_collection.catalogue_renditions import CatalogueZoomKeys
from scale_model_collection.config import Settings
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/catalogue", tags=["catalogue"])


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


class ExecutionImageResponse(BaseModel):
    media_id: UUID
    url: str
    zoom_url: str | None = Field(default=None, exclude_if=lambda value: value is None)
    url_expires_at: datetime
    media_type: str
    width: int
    height: int
    content_kind: str
    prototype_granularity: str | None
    alt_text: str
    attribution_required: bool
    public_attribution: str | None


class CatalogueColourVariantResponse(BaseModel):
    id: UUID
    execution_id: UUID
    colour_key: str
    name: str
    name_ru: str
    name_en: str | None
    colour_hex: str | None
    image: ExecutionImageResponse | None
    generations: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)


class CatalogueExecutionResponse(BaseModel):
    model_numbers: list[HistoricalModelNumberResponse] = Field(default_factory=list)
    trade_articles: list[HistoricalTradeArticleResponse] = Field(default_factory=list)
    periods: list[HistoricalPeriodResponse] = Field(default_factory=list)
    id: UUID
    catalogue_item_id: UUID
    designation: str | None
    execution_type: str
    name: str | None
    name_ru: str | None
    name_en: str | None
    livery: str | None
    modification: str | None
    equipment: str | None
    colours: list[CatalogueColourVariantResponse]


class CatalogueExecutionPage(BaseModel):
    catalogue_item_id: UUID
    page: int
    page_size: int
    has_more: bool
    items: list[CatalogueExecutionResponse]


def _localized(
    ru: str | None, en: str | None, locale: str, fallback: str | None = None
) -> str | None:
    return (ru if locale == "ru" else en) or ru or en or fallback


@router.get("/items/{catalogue_item_id}/executions", response_model=CatalogueExecutionPage)
async def list_catalogue_executions(
    catalogue_item_id: UUID,
    request: Request,
    auth: OptionalAuth,
    session: DBSession,
    storage: Storage,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    image_size: Literal["thumbnail", "gallery", "detail"] = "detail",
) -> CatalogueExecutionPage:
    locale = requested_locale(request, auth.user.preferred_locale if auth else "en")
    settings = cast(Settings, request.app.state.settings)
    zoom_keys = CatalogueZoomKeys(storage)
    try:
        rows, more = await public_execution_rows(
            session,
            catalogue_item_id,
            derivative_kind=image_size,
            zoom_keys=zoom_keys,
            offset=(page - 1) * page_size,
            limit=page_size,
        )
    except ExecutionReviewError as exc:
        raise auth_error(str(exc), status.HTTP_404_NOT_FOUND) from exc
    historical = await public_saratov_facts(session, {catalogue_item_id})
    guide = pilot_for_item(settings, catalogue_item_id)
    labels = {o.id: o.name for o in guide.options if o.name} if guide else {}
    unconfirmed = (
        {o.id: o.unconfirmed_colour_ids for o in guide.options if o.unconfirmed_colour_ids}
        if guide
        else {}
    )
    result = []
    for row in rows:
        execution = row.execution
        held = unconfirmed.get(str(execution.id))
        children = []
        for child in row.colours:
            colour = child.colour
            if held and colour.id in held:
                continue
            image = None
            label = guide_colour_label(settings, catalogue_item_id, execution.id, colour.id)
            name_ru = label.ru if label else colour.name_ru
            name_en = label.en if label else colour.name_en
            name = _localized(name_ru, name_en, locale) or name_ru
            if child.media is not None and child.derivative is not None:
                media, derivative = child.media, child.derivative
                try:
                    grant = await storage.create_read_grant(
                        key=derivative.storage_key,
                        expires_seconds=settings.s3_read_grant_seconds,
                    )
                    image = ExecutionImageResponse(
                        media_id=media.id,
                        url=grant.url,
                        zoom_url=await optional_zoom_url(
                            storage, zoom_keys.get(media.id), settings.s3_read_grant_seconds
                        ),
                        url_expires_at=grant.expires_at,
                        media_type=derivative.media_type,
                        width=derivative.width,
                        height=derivative.height,
                        content_kind=media.content_kind,
                        prototype_granularity=media.prototype_granularity,
                        alt_text=" · ".join(filter(None, [execution.designation, name])),
                        attribution_required=media.attribution_required,
                        public_attribution=media.public_attribution,
                    )
                except StorageError:
                    # Confirmed colour/evidence remains readable when storage is unavailable.
                    pass
            children.append(
                CatalogueColourVariantResponse(
                    id=colour.id,
                    execution_id=execution.id,
                    colour_key=colour.colour_key,
                    name=name,
                    name_ru=name_ru,
                    name_en=name_en,
                    colour_hex=colour.colour_hex,
                    image=image,
                    generations=colour_generations(
                        settings, catalogue_item_id, execution.id, colour.id, colour.colour_key
                    ),
                )
            )
        facts = historical.executions.get(execution.id, HistoricalFacts())
        execution_label = labels.get(str(execution.id))
        title_ru = execution_label.ru if execution_label else execution.display_name_ru
        title_en = execution_label.en if execution_label else execution.display_name_en
        result.append(
            CatalogueExecutionResponse(
                model_numbers=[
                    HistoricalModelNumberResponse.model_validate(f) for f in facts.model_numbers
                ],
                trade_articles=[
                    HistoricalTradeArticleResponse.model_validate(f) for f in facts.trade_articles
                ],
                periods=[HistoricalPeriodResponse.model_validate(f) for f in facts.periods],
                id=execution.id,
                catalogue_item_id=execution.catalogue_item_id,
                designation=execution.designation,
                execution_type=execution.execution_type,
                name=_localized(title_ru, title_en, locale, execution.designation),
                name_ru=title_ru,
                name_en=title_en,
                livery=_localized(execution.livery_ru, execution.livery_en, locale),
                modification=_localized(
                    execution.modification_ru, execution.modification_en, locale
                ),
                equipment=_localized(execution.equipment_ru, execution.equipment_en, locale),
                colours=children,
            )
        )
    return CatalogueExecutionPage(
        catalogue_item_id=catalogue_item_id,
        page=page,
        page_size=page_size,
        has_more=more,
        items=result,
    )
