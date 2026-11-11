"""Owner-scoped advisory Catalogue matching API."""

from datetime import date
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    _manufacturer_response,
    _series_response,
    primary_image_projections,
)
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_matching import (
    MatchReason,
    MatchStrength,
    catalogue_matches_for_item,
    dismiss_catalogue_match,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import CollectionItem
from scale_model_collection.storage import ObjectStorage

router = APIRouter(prefix="/api/v1/items", tags=["catalogue-matching"])


def _storage(request: Request) -> ObjectStorage:
    return cast(ObjectStorage, request.app.state.storage)


Storage = Annotated[ObjectStorage, Depends(_storage)]


class CatalogueMatchItemResponse(BaseModel):
    id: UUID
    manufacturer: str
    brand: str | None
    series: str | None
    scale: str | None
    name: str
    article_number: str | None
    issue_number: str | None
    prototype_model: str | None
    colour_name: str | None
    release_date: date | None
    primary_image: CataloguePrimaryImageResponse | None = None


class CatalogueMatchSuggestionResponse(BaseModel):
    catalogue_item: CatalogueMatchItemResponse
    strength: MatchStrength
    ambiguous: bool
    reasons: list[MatchReason] = Field(default_factory=list)


class CatalogueMatchResponse(BaseModel):
    state: Literal["unlinked", "linked", "archived"]
    suggestions: list[CatalogueMatchSuggestionResponse] = Field(default_factory=list)


async def _owned_item(
    session: DBSession,
    *,
    owner_user_id: UUID,
    item_id: UUID,
    lock: bool = False,
) -> CollectionItem:
    statement = select(CollectionItem).where(
        CollectionItem.id == item_id,
        CollectionItem.owner_user_id == owner_user_id,
        CollectionItem.deleted_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    item = await session.scalar(statement)
    if item is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return item


@router.get("/{item_id}/catalogue-suggestions", response_model=CatalogueMatchResponse)
async def get_catalogue_suggestions(
    item_id: UUID,
    request: Request,
    auth: CurrentAuth,
    session: DBSession,
    storage: Storage,
) -> CatalogueMatchResponse:
    locale = requested_locale(request, auth.user.preferred_locale)
    item = await _owned_item(session, owner_user_id=auth.user.id, item_id=item_id)
    if item.catalogue_item_id is not None:
        return CatalogueMatchResponse(state="linked")
    if item.archived_at is not None:
        return CatalogueMatchResponse(state="archived")
    matches = await catalogue_matches_for_item(session, item=item)
    primary_images = await primary_image_projections(
        session,
        storage,
        cast(Settings, request.app.state.settings),
        [(match.catalogue_item, match.manufacturer) for match in matches],
        derivative_kind="thumbnail",
        locale=locale,
    )
    return CatalogueMatchResponse(
        state="unlinked",
        suggestions=[
            CatalogueMatchSuggestionResponse(
                catalogue_item=CatalogueMatchItemResponse(
                    id=match.catalogue_item.id,
                    manufacturer=_manufacturer_response(match.manufacturer, locale).name,
                    brand=match.brand.name if match.brand else None,
                    series=_series_response(match.series, locale).name if match.series else None,
                    scale=match.scale.display_name if match.scale else None,
                    name=catalogue_item_display_name(match.catalogue_item, locale),
                    article_number=match.catalogue_item.article_number,
                    issue_number=match.catalogue_item.issue_number,
                    prototype_model=match.catalogue_item.prototype_model,
                    colour_name=match.catalogue_item.colour_name,
                    release_date=match.catalogue_item.release_date,
                    primary_image=primary_images.get(match.catalogue_item.id),
                ),
                strength=match.strength,
                ambiguous=match.ambiguous,
                reasons=list(match.reasons),
            )
            for match in matches
        ],
    )


@router.put(
    "/{item_id}/catalogue-suggestions/{catalogue_item_id}/dismiss",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def dismiss_catalogue_suggestion(
    item_id: UUID,
    catalogue_item_id: UUID,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> Response:
    async with session.begin():
        item = await _owned_item(
            session,
            owner_user_id=auth.user.id,
            item_id=item_id,
            lock=True,
        )
        if item.catalogue_item_id is not None or item.archived_at is not None:
            raise auth_error("CATALOGUE_MATCH_NOT_AVAILABLE", status.HTTP_409_CONFLICT)
        try:
            await dismiss_catalogue_match(
                session,
                item=item,
                catalogue_item_id=catalogue_item_id,
            )
        except ValueError as exc:
            raise auth_error(
                "CATALOGUE_MATCH_NOT_AVAILABLE", status.HTTP_422_UNPROCESSABLE_CONTENT
            ) from exc
        audit(
            session,
            action="item.catalogue_suggestion_dismissed",
            target_user_id=auth.user.id,
            resource_type="collection_item",
            resource_id=item.id,
            request_id=getattr(request.state, "request_id", None),
            actor_user_id=auth.user.id,
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
