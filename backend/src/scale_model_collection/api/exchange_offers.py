"""Owner-only control of durable CollectionItem exchange intent."""

from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import select

from scale_model_collection.auth import CurrentAuth, DBSession, UnsafeAuth, auth_error
from scale_model_collection.exchange_offers import exchange_offer_eligibility
from scale_model_collection.models import (
    CatalogueItem,
    CollectionItem,
    CollectionItemExchangeOffer,
    LifecycleStatus,
    PublicProfile,
    User,
)
from scale_model_collection.public_profile_consent import public_profile_consent_is_current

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
            await session.delete(offer)
        response = await _state(session, owner=auth.user, item=item, offer=None)
    return response
