"""Allowlisted contextual public projections of eligible ExchangeOffers."""

from __future__ import annotations

import base64
import binascii
import json
from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select

from scale_model_collection.api.catalogue import (
    CataloguePrimaryImageResponse,
    Storage,
    primary_image_projections,
)
from scale_model_collection.api.closed_alpha_auth import OptionalParticipantAuth, ParticipantAuth
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    requested_locale,
)
from scale_model_collection.catalogue_merges import resolve_catalogue_item
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Media,
    MediaDerivative,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.privacy import public_identity_available
from scale_model_collection.public_exchange import (
    EligibleExchangeOffer,
    get_eligible_exchange_offer,
    get_eligible_exchange_offer_by_id,
    list_eligible_exchange_offers,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.public_profiles import (
    PUBLIC_PROFILE_HANDLE_MAX_LENGTH,
    PublicProfileValidationError,
    normalize_public_handle,
)
from scale_model_collection.public_showcase import (
    SHOWCASE_CACHE_CONTROL,
    is_metadata_free_webp,
    ready_showcase_media,
    showcase_derivative,
)
from scale_model_collection.storage import StorageError

catalogue_router = APIRouter(prefix="/api/v1/catalogue", tags=["public-exchange"])
public_router = APIRouter(prefix="/api/v1/public-profiles", tags=["public-exchange"])


class PublicExchangeCollector(BaseModel):
    handle: str
    display_name: str


class PublicExchangeCatalogue(BaseModel):
    id: UUID
    name: str
    manufacturer: str
    brand: str | None
    series: str | None
    scale: str | None
    primary_image: CataloguePrimaryImageResponse | None


class PublicExchangeItem(BaseModel):
    public_id: UUID
    name: str
    condition: str | None
    catalogue: PublicExchangeCatalogue


class PublicExchangePresentation(BaseModel):
    description: str
    photos: list[str]


class PublicExchangeOfferSummary(BaseModel):
    presentation: PublicExchangePresentation | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    offer_id: UUID
    offered_at: datetime
    collector: PublicExchangeCollector
    item: PublicExchangeItem
    proposal_state: Literal["available", "sign_in", "self", "messaging_unavailable"]


class PublicExchangeOfferPage(BaseModel):
    items: list[PublicExchangeOfferSummary]
    total: int
    next_cursor: str | None


class InvalidExchangeCursorError(ValueError):
    """The cursor is not a timestamp/UUID ExchangeOffer key."""


def _encode_cursor(row: EligibleExchangeOffer) -> str:
    payload = json.dumps(
        [row.offer.created_at.isoformat(), str(row.offer.id)], separators=(",", ":")
    ).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(value: str | None) -> tuple[datetime | None, UUID | None]:
    if value is None:
        return None, None
    try:
        padding = "=" * (-len(value) % 4)
        decoded = base64.b64decode(value + padding, altchars=b"-_", validate=True)
        payload = json.loads(decoded)
        if not isinstance(payload, list) or len(payload) != 2:
            raise InvalidExchangeCursorError
        created_at = datetime.fromisoformat(payload[0])
        offer_id = UUID(payload[1])
        if created_at.tzinfo is None:
            raise InvalidExchangeCursorError
        return created_at, offer_id
    except (ValueError, TypeError, json.JSONDecodeError, binascii.Error) as error:
        raise InvalidExchangeCursorError from error


def _not_found() -> Exception:
    return auth_error("PUBLIC_RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)


async def _public_identity(session: DBSession, handle: str) -> tuple[PublicProfile, User]:
    try:
        _, normalized_handle = normalize_public_handle(handle)
    except PublicProfileValidationError as error:
        raise _not_found() from error
    row = (
        await session.execute(
            select(PublicProfile, User)
            .join(User, User.id == PublicProfile.owner_user_id)
            .where(
                PublicProfile.normalized_handle == normalized_handle,
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
    ).one_or_none()
    if row is None or not public_identity_available(row[1], row[0]):
        raise _not_found()
    return row[0], row[1]


def _parsed_item_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as error:
        raise _not_found() from error


async def project_public_exchange_offers(
    request: Request,
    session: DBSession,
    storage: Storage,
    rows: list[EligibleExchangeOffer],
    *,
    viewer_user_id: UUID | None = None,
) -> list[PublicExchangeOfferSummary]:
    locale = requested_locale(request)
    catalogue_rows = {row.catalogue_item.id: (row.catalogue_item, row.manufacturer) for row in rows}
    images = await primary_image_projections(
        session,
        storage,
        cast(Settings, request.app.state.settings),
        list(catalogue_rows.values()),
        derivative_kind="thumbnail",
        locale=locale,
    )
    blocked_owner_ids: set[UUID] = set()
    viewer_can_message = False
    if viewer_user_id is not None:
        owner_ids = {row.owner.id for row in rows if row.owner.id != viewer_user_id}
        if owner_ids:
            viewer_can_message = bool(
                await session.scalar(
                    select(PublicProfile.id)
                    .join(User, User.id == PublicProfile.owner_user_id)
                    .where(
                        PublicProfile.owner_user_id == viewer_user_id,
                        PublicProfile.status == PublicProfileStatus.ACTIVE,
                        current_public_profile_consent_predicate(PublicProfile),
                        User.status == UserStatus.ACTIVE,
                        User.deleted_at.is_(None),
                    )
                )
            )
            block_rows = (
                await session.execute(
                    select(UserBlock.blocker_user_id, UserBlock.blocked_user_id).where(
                        or_(
                            and_(
                                UserBlock.blocker_user_id == viewer_user_id,
                                UserBlock.blocked_user_id.in_(owner_ids),
                            ),
                            and_(
                                UserBlock.blocked_user_id == viewer_user_id,
                                UserBlock.blocker_user_id.in_(owner_ids),
                            ),
                        )
                    )
                )
            ).all()
            blocked_owner_ids = {
                blocked if blocker == viewer_user_id else blocker for blocker, blocked in block_rows
            }

    def proposal_state(
        row: EligibleExchangeOffer,
    ) -> Literal["available", "sign_in", "self", "messaging_unavailable"]:
        if viewer_user_id is None:
            return "sign_in"
        if row.owner.id == viewer_user_id:
            return "self"
        if not viewer_can_message or row.owner.id in blocked_owner_ids:
            return "messaging_unavailable"
        return "available"

    return [
        PublicExchangeOfferSummary(
            offer_id=row.offer.id,
            presentation=_presentation(row),
            offered_at=row.offer.created_at,
            collector=PublicExchangeCollector(
                handle=row.profile.handle,
                display_name=row.profile.display_name,
            ),
            item=PublicExchangeItem(
                public_id=row.item.id,
                name=row.item.name,
                condition=row.item.condition,
                catalogue=PublicExchangeCatalogue(
                    id=row.catalogue_item.id,
                    name=catalogue_item_display_name(row.catalogue_item, locale),
                    manufacturer=row.manufacturer.name,
                    brand=row.brand.name if row.brand else None,
                    series=row.series.name if row.series else None,
                    scale=row.scale.display_name if row.scale else None,
                    primary_image=images.get(row.catalogue_item.id),
                ),
            ),
            proposal_state=proposal_state(row),
        )
        for row in rows
    ]


def _cursor_or_error(value: str | None) -> tuple[datetime | None, UUID | None]:
    try:
        return _decode_cursor(value)
    except InvalidExchangeCursorError as error:
        raise auth_error(
            "EXCHANGE_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT
        ) from error


@catalogue_router.get(
    "/items/{catalogue_item_id}/exchange-offers",
    response_model=PublicExchangeOfferPage,
)
async def get_catalogue_exchange_offers(
    catalogue_item_id: UUID,
    request: Request,
    auth: ParticipantAuth,
    session: DBSession,
    storage: Storage,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> PublicExchangeOfferPage:
    resolved = await resolve_catalogue_item(session, catalogue_item_id)
    if resolved is None or resolved[0].editorial_state == "deleted":
        raise auth_error("CATALOGUE_ITEM_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    catalogue_item, _path = resolved
    before_created_at, before_id = _cursor_or_error(cursor)
    page = await list_eligible_exchange_offers(
        session,
        limit=limit,
        catalogue_item_id=catalogue_item.id,
        before_created_at=before_created_at,
        before_id=before_id,
    )
    rows = list(page.offers)
    return PublicExchangeOfferPage(
        items=await project_public_exchange_offers(
            request, session, storage, rows, viewer_user_id=auth.user.id
        ),
        total=page.total,
        next_cursor=_encode_cursor(rows[-1]) if page.has_more and rows else None,
    )


@public_router.get("/{handle}/exchange-offers", response_model=PublicExchangeOfferPage)
async def get_profile_exchange_offers(
    request: Request,
    session: DBSession,
    storage: Storage,
    auth: OptionalParticipantAuth,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> PublicExchangeOfferPage:
    _profile, owner = await _public_identity(session, handle)
    before_created_at, before_id = _cursor_or_error(cursor)
    page = await list_eligible_exchange_offers(
        session,
        limit=limit,
        owner_user_id=owner.id,
        before_created_at=before_created_at,
        before_id=before_id,
    )
    rows = list(page.offers)
    return PublicExchangeOfferPage(
        items=await project_public_exchange_offers(
            request,
            session,
            storage,
            rows,
            viewer_user_id=auth.user.id if auth else None,
        ),
        total=page.total,
        next_cursor=_encode_cursor(rows[-1]) if page.has_more and rows else None,
    )


@public_router.get(
    "/{handle}/items/{public_item_id}/exchange-offer",
    response_model=PublicExchangeOfferSummary,
)
async def get_public_item_exchange_offer(
    request: Request,
    session: DBSession,
    storage: Storage,
    auth: OptionalParticipantAuth,
    handle: Annotated[str, Path(min_length=1, max_length=PUBLIC_PROFILE_HANDLE_MAX_LENGTH)],
    public_item_id: Annotated[str, Path(min_length=1, max_length=64)],
) -> PublicExchangeOfferSummary:
    _profile, owner = await _public_identity(session, handle)
    row = await get_eligible_exchange_offer(
        session,
        owner_user_id=owner.id,
        collection_item_id=_parsed_item_id(public_item_id),
    )
    if row is None:
        raise _not_found()
    return (
        await project_public_exchange_offers(
            request,
            session,
            storage,
            [row],
            viewer_user_id=auth.user.id if auth else None,
        )
    )[0]


def _presentation(row: EligibleExchangeOffer) -> PublicExchangePresentation | None:
    data = row.offer.presentation
    if not data or row.item.holding_role != "duplicate":
        return None
    photos = cast(list[str], data["photos"])
    return PublicExchangePresentation(
        description=str(data["description"]),
        photos=[
            f"/api/v1/public-profiles/exchange-offers/{row.offer.id}/photos/{i}"
            for i in range(len(photos))
            if photos[i]
        ],
    )


@public_router.get("/exchange-offers/{offer_id}/photos/{position}")
async def get_listing_photo(
    offer_id: UUID,
    position: int,
    session: DBSession,
    storage: Storage,
    auth: OptionalParticipantAuth,
) -> Response:
    async def source() -> tuple[str, int]:
        row = await get_eligible_exchange_offer_by_id(session, offer_id=offer_id)
        if not row or not row.offer.presentation or row.item.holding_role != "duplicate":
            raise _not_found()
        ids = cast(list[str], row.offer.presentation["photos"])
        if not 0 <= position < len(ids) or not ids[position]:
            raise _not_found()
        match = (
            await session.execute(
                select(MediaDerivative.storage_key, MediaDerivative.byte_size)
                .join(Media, Media.id == MediaDerivative.media_id)
                .where(
                    Media.id == UUID(ids[position]),
                    Media.owner_user_id == row.owner.id,
                    Media.collection_item_id == row.item.id,
                    *ready_showcase_media(),
                    *showcase_derivative("detail"),
                )
            )
        ).one_or_none()
        if not match:
            raise _not_found()
        return match[0], match[1]

    key, size = await source()
    await session.rollback()
    try:
        body = await storage.get(key=key)
    except StorageError:
        raise _not_found() from None
    if len(body) != size or not is_metadata_free_webp(body) or await source() != (key, size):
        raise _not_found()
    return Response(
        body,
        media_type="image/webp",
        headers={"Cache-Control": SHOWCASE_CACHE_CONTROL, "X-Content-Type-Options": "nosniff"},
    )
