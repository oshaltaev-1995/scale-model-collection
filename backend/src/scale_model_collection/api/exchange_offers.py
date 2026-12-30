"""Owner-only control of durable CollectionItem exchange intent."""

from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.activities import record_item_publication, retire_item_publications
from scale_model_collection.api.community_text import require_community_text
from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, audit, auth_error
from scale_model_collection.exchange_offers import exchange_offer_eligibility
from scale_model_collection.models import (
    CatalogueItem,
    CollectionItem,
    CollectionItemExchangeOffer,
    LifecycleStatus,
    Media,
    MediaDerivative,
    PublicProfile,
    ResourceVisibility,
    User,
)
from scale_model_collection.public_profile_consent import public_profile_consent_is_current
from scale_model_collection.public_showcase import ready_showcase_media, showcase_derivative

router = APIRouter(prefix="/api/v1/items", tags=["exchange-offers"])

ExchangeOfferReasonValue = Literal[
    "no_offer",
    "public_eligible",
    "item_private",
    "item_archived",
    "item_deleted",
    "item_not_owned",
    "catalogue_link_missing",
    "catalogue_item_unavailable",
    "owner_unavailable",
    "public_profile_unavailable",
]


class ExchangeOfferSummary(BaseModel):
    id: UUID
    created_at: datetime
    updated_at: datetime


class ExchangeOfferStateResponse(BaseModel):
    offered: bool
    effectively_public: bool
    reason: ExchangeOfferReasonValue
    offer: ExchangeOfferSummary | None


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


async def _offer(
    session: DBSession,
    *,
    owner_user_id: UUID,
    item_id: UUID,
    lock: bool = False,
) -> CollectionItemExchangeOffer | None:
    statement = select(CollectionItemExchangeOffer).where(
        CollectionItemExchangeOffer.owner_user_id == owner_user_id,
        CollectionItemExchangeOffer.collection_item_id == item_id,
    )
    if lock:
        statement = statement.with_for_update()
    return cast(CollectionItemExchangeOffer | None, await session.scalar(statement))


async def _state(
    session: DBSession,
    *,
    owner: User,
    item: CollectionItem,
    offer: CollectionItemExchangeOffer | None,
) -> ExchangeOfferStateResponse:
    profile = await session.scalar(
        select(PublicProfile).where(PublicProfile.owner_user_id == owner.id)
    )
    if profile is not None and not await public_profile_consent_is_current(session, profile):
        profile = None
    catalogue_item = (
        await session.get(CatalogueItem, item.catalogue_item_id)
        if item.catalogue_item_id is not None
        else None
    )
    decision = exchange_offer_eligibility(
        offer,
        item=item,
        catalogue_item=catalogue_item,
        owner=owner,
        profile=profile,
    )
    return ExchangeOfferStateResponse(
        offered=decision.stored,
        effectively_public=decision.effectively_public,
        reason=decision.reason.value,
        offer=(
            ExchangeOfferSummary.model_validate(offer, from_attributes=True)
            if offer is not None
            else None
        ),
    )


@router.get("/{item_id}/exchange-offer", response_model=ExchangeOfferStateResponse)
async def get_exchange_offer(
    item_id: UUID,
    auth: CurrentAuth,
    session: DBSession,
) -> ExchangeOfferStateResponse:
    item = await _owned_item(session, owner_user_id=auth.user.id, item_id=item_id)
    offer = await _offer(session, owner_user_id=auth.user.id, item_id=item_id)
    return await _state(session, owner=auth.user, item=item, offer=offer)


@router.put("/{item_id}/exchange-offer", response_model=ExchangeOfferStateResponse)
async def put_exchange_offer(
    item_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> ExchangeOfferStateResponse:
    async with session.begin():
        item = await _owned_item(
            session,
            owner_user_id=auth.user.id,
            item_id=item_id,
            lock=True,
        )
        offer = await _offer(
            session,
            owner_user_id=auth.user.id,
            item_id=item_id,
            lock=True,
        )
        require_community_text(item.name, item.condition, item.description)
        if offer is None:
            if item.archived_at is not None or item.lifecycle_status != LifecycleStatus.OWNED:
                raise auth_error(
                    "EXCHANGE_OFFER_ITEM_NOT_ACTIVE",
                    status.HTTP_409_CONFLICT,
                )
            offer = CollectionItemExchangeOffer(
                owner_user_id=auth.user.id,
                collection_item_id=item.id,
            )
            session.add(offer)
            await session.flush()
        response = await _state(session, owner=auth.user, item=item, offer=offer)
    return response


@router.delete("/{item_id}/exchange-offer", response_model=ExchangeOfferStateResponse)
async def delete_exchange_offer(
    item_id: UUID,
    auth: UnsafeAuth,
    session: DBSession,
) -> ExchangeOfferStateResponse:
    async with session.begin():
        item = await _owned_item(
            session,
            owner_user_id=auth.user.id,
            item_id=item_id,
            lock=True,
        )
        offer = await _offer(
            session,
            owner_user_id=auth.user.id,
            item_id=item_id,
            lock=True,
        )
        if offer is not None:
            if offer.presentation:
                await retire_listing(session, item)
            else:
                await session.delete(offer)
        response = await _state(session, owner=auth.user, item=item, offer=None)
    return response


class ExchangeListingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_updated_at: datetime
    publish_item: Literal[True]
    description: str = Field(max_length=600)
    photo_ids: list[UUID] = Field(max_length=5)


@router.post("/{item_id}/exchange-listing", response_model=ExchangeOfferStateResponse)
async def publish_listing(
    item_id: UUID,
    payload: ExchangeListingInput,
    request: Request,
    auth: UnsafeAuth,
    session: DBSession,
) -> ExchangeOfferStateResponse:
    """Commit this duplicate, selected derivatives and its publication as one operation."""
    async with session.begin():
        item = await _owned_item(session, owner_user_id=auth.user.id, item_id=item_id, lock=True)
        if (
            item.updated_at != payload.expected_updated_at
            or item.holding_role != "duplicate"
            or not item.catalogue_item_id
        ):
            raise auth_error("ITEM_CHANGED", 409)
        if await _offer(session, owner_user_id=auth.user.id, item_id=item_id, lock=True):
            raise auth_error("EXCHANGE_OFFER_EXISTS", 409)
        require_community_text(payload.description, item.name, item.condition, item.description)
        if payload.photo_ids:
            allowed = set(
                await session.scalars(
                    select(Media.id)
                    .join(MediaDerivative, MediaDerivative.media_id == Media.id)
                    .where(
                        Media.id.in_(payload.photo_ids),
                        Media.owner_user_id == auth.user.id,
                        Media.collection_item_id == item.id,
                        *ready_showcase_media(),
                        *showcase_derivative("detail"),
                    )
                    .with_for_update(of=Media)
                )
            )
            if len(allowed) != len(payload.photo_ids):
                raise auth_error("EXCHANGE_PHOTO_UNAVAILABLE", 409)
        opened = item.visibility != ResourceVisibility.PUBLIC
        offer = CollectionItemExchangeOffer(
            owner_user_id=auth.user.id,
            collection_item_id=item.id,
            presentation={
                "description": payload.description.strip(),
                "photos": [str(i) for i in payload.photo_ids],
                "opened_item": opened,
            },
        )
        session.add(offer)
        item.visibility = ResourceVisibility.PUBLIC
        await session.flush()
        result = await _state(session, owner=auth.user, item=item, offer=offer)
        if not result.effectively_public:
            raise auth_error("EXCHANGE_OFFER_NOT_ELIGIBLE", 409)
        if opened:
            await record_item_publication(
                session, item=item, idempotency_key=f"exchange-published:{offer.id}"
            )
            audit(
                session,
                action="item.visibility_changed",
                target_user_id=auth.user.id,
                actor_user_id=auth.user.id,
                resource_type="collection_item",
                resource_id=item.id,
                request_id=getattr(request.state, "request_id", None),
            )
        return result


async def retire_listing(session: AsyncSession, item: CollectionItem) -> None:
    """Only retire the new duplicate listings. Keep legacy durable exchange intent."""
    offer = await session.scalar(
        select(CollectionItemExchangeOffer)
        .where(
            CollectionItemExchangeOffer.owner_user_id == item.owner_user_id,
            CollectionItemExchangeOffer.collection_item_id == item.id,
            CollectionItemExchangeOffer.presentation.is_not(None),
        )
        .with_for_update()
    )
    if not offer or not offer.presentation:
        return
    if offer.presentation.get("opened_item"):
        item.visibility = ResourceVisibility.PRIVATE
        await retire_item_publications(session, item_id=item.id)
    await session.delete(offer)
