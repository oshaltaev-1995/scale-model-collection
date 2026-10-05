"""Set-wise loading for current public ExchangeOffer projections."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from scale_model_collection.exchange_offers import (
    exchange_offer_eligibility,
    public_exchange_offer_predicates,
)
from scale_model_collection.models import (
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    CollectionItem,
    CollectionItemExchangeOffer,
    PublicProfile,
    User,
)


@dataclass(frozen=True)
class EligibleExchangeOffer:
    offer: CollectionItemExchangeOffer
    item: CollectionItem
    catalogue_item: CatalogueItem
    owner: User
    profile: PublicProfile
    manufacturer: CatalogueManufacturer
    brand: CatalogueBrand | None
    series: CatalogueSeries | None
    scale: CatalogueScale | None


@dataclass(frozen=True)
class EligibleExchangeOfferPage:
    offers: tuple[EligibleExchangeOffer, ...]
    total: int
    has_more: bool


ExchangeRow = tuple[
    CollectionItemExchangeOffer,
    CollectionItem,
    CatalogueItem,
    User,
    PublicProfile,
    CatalogueManufacturer,
    CatalogueBrand | None,
    CatalogueSeries | None,
    CatalogueScale | None,
]


def _eligible_statement() -> Select[Any]:
    return (
        select(
            CollectionItemExchangeOffer,
            CollectionItem,
            CatalogueItem,
            User,
            PublicProfile,
            CatalogueManufacturer,
            CatalogueBrand,
            CatalogueSeries,
            CatalogueScale,
        )
        .join(
            CollectionItem,
            (CollectionItem.id == CollectionItemExchangeOffer.collection_item_id)
            & (CollectionItem.owner_user_id == CollectionItemExchangeOffer.owner_user_id),
        )
        .join(CatalogueItem, CatalogueItem.id == CollectionItem.catalogue_item_id)
        .join(User, User.id == CollectionItemExchangeOffer.owner_user_id)
        .join(PublicProfile, PublicProfile.owner_user_id == User.id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
    )


def _eligible_count_statement() -> Select[Any]:
    return (
        select(func.count(CollectionItemExchangeOffer.id))
        .select_from(CollectionItemExchangeOffer)
        .join(
            CollectionItem,
            (CollectionItem.id == CollectionItemExchangeOffer.collection_item_id)
            & (CollectionItem.owner_user_id == CollectionItemExchangeOffer.owner_user_id),
        )
        .join(CatalogueItem, CatalogueItem.id == CollectionItem.catalogue_item_id)
        .join(User, User.id == CollectionItemExchangeOffer.owner_user_id)
        .join(PublicProfile, PublicProfile.owner_user_id == User.id)
    )


def _verified(row: ExchangeRow) -> EligibleExchangeOffer | None:
    offer, item, catalogue_item, owner, profile, manufacturer, brand, series, scale = row
    decision = exchange_offer_eligibility(
        offer,
        item=item,
        catalogue_item=catalogue_item,
        owner=owner,
        profile=profile,
    )
    if not decision.effectively_public:
        return None
    return EligibleExchangeOffer(
        offer=offer,
        item=item,
        catalogue_item=catalogue_item,
        owner=owner,
        profile=profile,
        manufacturer=manufacturer,
        brand=brand,
        series=series,
        scale=scale,
    )


async def list_eligible_exchange_offers(
    session: AsyncSession,
    *,
    limit: int,
    catalogue_item_id: UUID | None = None,
    owner_user_id: UUID | None = None,
    before_created_at: datetime | None = None,
    before_id: UUID | None = None,
) -> EligibleExchangeOfferPage:
    """Load one deterministic page and its current eligible-only total."""

    predicates = list(public_exchange_offer_predicates())
    if catalogue_item_id is not None:
        predicates.append(CatalogueItem.id == catalogue_item_id)
    if owner_user_id is not None:
        predicates.append(CollectionItemExchangeOffer.owner_user_id == owner_user_id)
    total = int(
        cast(
            int | None,
            await session.scalar(_eligible_count_statement().where(*predicates)),
        )
        or 0
    )
    if before_created_at is not None and before_id is not None:
        predicates.append(
            or_(
                CollectionItemExchangeOffer.created_at < before_created_at,
                and_(
                    CollectionItemExchangeOffer.created_at == before_created_at,
                    CollectionItemExchangeOffer.id < before_id,
                ),
            )
        )
    rows = cast(
        list[ExchangeRow],
        list(
            (
                await session.execute(
                    _eligible_statement()
                    .where(*predicates)
                    .order_by(
                        CollectionItemExchangeOffer.created_at.desc(),
                        CollectionItemExchangeOffer.id.desc(),
                    )
                    .limit(limit + 1)
                )
            ).all()
        ),
    )
    verified = [candidate for row in rows if (candidate := _verified(row)) is not None]
    return EligibleExchangeOfferPage(
        offers=tuple(verified[:limit]),
        total=total,
        has_more=len(verified) > limit,
    )


async def get_eligible_exchange_offer(
    session: AsyncSession,
    *,
    owner_user_id: UUID,
    collection_item_id: UUID,
) -> EligibleExchangeOffer | None:
    """Resolve one offer without revealing which current-public gate failed."""

    row = cast(
        ExchangeRow | None,
        (
            await session.execute(
                _eligible_statement()
                .where(
                    *public_exchange_offer_predicates(),
                    CollectionItemExchangeOffer.owner_user_id == owner_user_id,
                    CollectionItem.id == collection_item_id,
                )
                .limit(1)
            )
        ).one_or_none(),
    )
    return _verified(row) if row is not None else None


async def get_eligible_exchange_offer_by_id(
    session: AsyncSession,
    *,
    offer_id: UUID,
) -> EligibleExchangeOffer | None:
    """Resolve one opaque Offer reference through the canonical X1 policy."""

    rows = await get_eligible_exchange_offers_by_ids(session, offer_ids={offer_id})
    return rows.get(offer_id)


async def get_eligible_exchange_offers_by_ids(
    session: AsyncSession,
    *,
    offer_ids: set[UUID],
) -> dict[UUID, EligibleExchangeOffer]:
    """Resolve a bounded set of Offer references in one query and fail closed per row."""

    if not offer_ids:
        return {}
    rows = cast(
        list[ExchangeRow],
        list(
            (
                await session.execute(
                    _eligible_statement().where(
                        *public_exchange_offer_predicates(),
                        CollectionItemExchangeOffer.id.in_(offer_ids),
                    )
                )
            ).all()
        ),
    )
    return {
        candidate.offer.id: candidate for row in rows if (candidate := _verified(row)) is not None
    }
