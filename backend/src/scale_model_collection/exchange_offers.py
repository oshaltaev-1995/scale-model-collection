"""Stored exchange intent and current effective-public eligibility policy."""

from dataclasses import dataclass
from enum import StrEnum

from scale_model_collection.models import (
    CatalogueItem,
    CollectionItem,
    CollectionItemExchangeOffer,
    LifecycleStatus,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserStatus,
)


class ExchangeOfferReason(StrEnum):
    NO_OFFER = "no_offer"
    PUBLIC_ELIGIBLE = "public_eligible"
    ITEM_PRIVATE = "item_private"
    ITEM_ARCHIVED = "item_archived"
    ITEM_DELETED = "item_deleted"
    ITEM_NOT_OWNED = "item_not_owned"
    CATALOGUE_LINK_MISSING = "catalogue_link_missing"
    CATALOGUE_ITEM_UNAVAILABLE = "catalogue_item_unavailable"
    OWNER_UNAVAILABLE = "owner_unavailable"
    PUBLIC_PROFILE_UNAVAILABLE = "public_profile_unavailable"


@dataclass(frozen=True)
class ExchangeOfferDecision:
    stored: bool
    effectively_public: bool
    reason: ExchangeOfferReason


def exchange_offer_eligibility(
    offer: CollectionItemExchangeOffer | None,
    *,
    item: CollectionItem,
    catalogue_item: CatalogueItem | None,
    owner: User,
    profile: PublicProfile | None,
) -> ExchangeOfferDecision:
    """Evaluate current visibility without rewriting the owner's durable intent."""

    if offer is None:
        return ExchangeOfferDecision(False, False, ExchangeOfferReason.NO_OFFER)
    if item.deleted_at is not None:
        reason = ExchangeOfferReason.ITEM_DELETED
    elif item.archived_at is not None:
        reason = ExchangeOfferReason.ITEM_ARCHIVED
    elif item.lifecycle_status != LifecycleStatus.OWNED:
        reason = ExchangeOfferReason.ITEM_NOT_OWNED
    elif item.visibility != ResourceVisibility.PUBLIC:
        reason = ExchangeOfferReason.ITEM_PRIVATE
    elif item.catalogue_item_id is None:
        reason = ExchangeOfferReason.CATALOGUE_LINK_MISSING
    elif catalogue_item is None or catalogue_item.merged_into_id is not None:
        reason = ExchangeOfferReason.CATALOGUE_ITEM_UNAVAILABLE
    elif owner.status != UserStatus.ACTIVE or owner.deleted_at is not None:
        reason = ExchangeOfferReason.OWNER_UNAVAILABLE
    elif profile is None or profile.status != PublicProfileStatus.ACTIVE:
        reason = ExchangeOfferReason.PUBLIC_PROFILE_UNAVAILABLE
    else:
        return ExchangeOfferDecision(True, True, ExchangeOfferReason.PUBLIC_ELIGIBLE)
    return ExchangeOfferDecision(True, False, reason)
