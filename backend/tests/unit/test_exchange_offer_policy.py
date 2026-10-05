"""Pure stored-intent versus effective Exchange eligibility policy tests."""

from datetime import timedelta
from uuid import uuid4

from scale_model_collection.exchange_offers import ExchangeOfferReason, exchange_offer_eligibility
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
from scale_model_collection.security import utcnow


def _owner() -> User:
    return User(
        id=uuid4(),
        default_collection_id=uuid4(),
        email="exchange@example.test",
        password_hash="hash",
        status=UserStatus.ACTIVE,
    )


def _item(owner: User) -> CollectionItem:
    return CollectionItem(
        id=uuid4(),
        owner_user_id=owner.id,
        collection_id=owner.default_collection_id,
        catalogue_item_id=uuid4(),
        name="Exchange specimen",
        lifecycle_status=LifecycleStatus.OWNED,
        visibility=ResourceVisibility.PUBLIC,
    )


def _offer(item: CollectionItem) -> CollectionItemExchangeOffer:
    return CollectionItemExchangeOffer(
        id=uuid4(),
        owner_user_id=item.owner_user_id,
        collection_item_id=item.id,
    )


def _catalogue(item: CollectionItem) -> CatalogueItem:
    assert item.catalogue_item_id is not None
    return CatalogueItem(
        id=item.catalogue_item_id,
        manufacturer_id=uuid4(),
        name="Canonical specimen",
        normalized_name="canonical specimen",
    )


def _profile(owner: User) -> PublicProfile:
    return PublicProfile(
        id=uuid4(),
        owner_user_id=owner.id,
        handle="exchange-owner",
        normalized_handle="exchange-owner",
        display_name="Exchange owner",
        interests_json=[],
        links_json=[],
        status=PublicProfileStatus.ACTIVE,
    )


def _reason(
    offer: CollectionItemExchangeOffer | None,
    item: CollectionItem,
    catalogue: CatalogueItem | None,
    owner: User,
    profile: PublicProfile | None,
) -> ExchangeOfferReason:
    return exchange_offer_eligibility(
        offer,
        item=item,
        catalogue_item=catalogue,
        owner=owner,
        profile=profile,
    ).reason


def test_all_effective_exchange_gates_fail_closed_with_stable_owner_reasons() -> None:
    owner = _owner()
    item = _item(owner)
    offer = _offer(item)
    catalogue = _catalogue(item)
    profile = _profile(owner)

    absent = exchange_offer_eligibility(
        None,
        item=item,
        catalogue_item=catalogue,
        owner=owner,
        profile=profile,
    )
    assert absent.reason == ExchangeOfferReason.NO_OFFER
    assert not absent.stored and not absent.effectively_public

    eligible = exchange_offer_eligibility(
        offer,
        item=item,
        catalogue_item=catalogue,
        owner=owner,
        profile=profile,
    )
    assert eligible.reason == ExchangeOfferReason.PUBLIC_ELIGIBLE
    assert eligible.stored and eligible.effectively_public

    item.visibility = ResourceVisibility.PRIVATE
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.ITEM_PRIVATE
    item.visibility = ResourceVisibility.PUBLIC

    item.lifecycle_status = LifecycleStatus.SOLD
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.ITEM_NOT_OWNED
    item.lifecycle_status = LifecycleStatus.OWNED

    item.archived_at = utcnow()
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.ITEM_ARCHIVED
    item.archived_at = None

    item.deleted_at = utcnow()
    item.purge_after = utcnow() + timedelta(days=30)
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.ITEM_DELETED
    item.deleted_at = None
    item.purge_after = None

    item.catalogue_item_id = None
    assert _reason(offer, item, None, owner, profile) == (
        ExchangeOfferReason.CATALOGUE_LINK_MISSING
    )
    item.catalogue_item_id = catalogue.id

    assert _reason(offer, item, None, owner, profile) == (
        ExchangeOfferReason.CATALOGUE_ITEM_UNAVAILABLE
    )
    catalogue.merged_into_id = uuid4()
    catalogue.merged_at = utcnow()
    assert _reason(offer, item, catalogue, owner, profile) == (
        ExchangeOfferReason.CATALOGUE_ITEM_UNAVAILABLE
    )
    catalogue.merged_into_id = None
    catalogue.merged_at = None

    owner.status = UserStatus.DISABLED
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.OWNER_UNAVAILABLE
    owner.status = UserStatus.ACTIVE
    owner.deleted_at = utcnow()
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.OWNER_UNAVAILABLE
    owner.deleted_at = None

    assert _reason(offer, item, catalogue, owner, None) == (
        ExchangeOfferReason.PUBLIC_PROFILE_UNAVAILABLE
    )
    profile.status = PublicProfileStatus.INACTIVE
    assert _reason(offer, item, catalogue, owner, profile) == (
        ExchangeOfferReason.PUBLIC_PROFILE_UNAVAILABLE
    )


def test_stored_intent_recovers_without_recreation_after_temporary_suppression() -> None:
    owner = _owner()
    item = _item(owner)
    offer = _offer(item)
    catalogue = _catalogue(item)
    profile = _profile(owner)

    for suppress, restore in (
        (
            lambda: setattr(item, "visibility", ResourceVisibility.PRIVATE),
            lambda: setattr(item, "visibility", ResourceVisibility.PUBLIC),
        ),
        (
            lambda: setattr(profile, "status", PublicProfileStatus.INACTIVE),
            lambda: setattr(profile, "status", PublicProfileStatus.ACTIVE),
        ),
        (
            lambda: setattr(item, "lifecycle_status", LifecycleStatus.EXCHANGED),
            lambda: setattr(item, "lifecycle_status", LifecycleStatus.OWNED),
        ),
    ):
        suppress()
        hidden = exchange_offer_eligibility(
            offer,
            item=item,
            catalogue_item=catalogue,
            owner=owner,
            profile=profile,
        )
        assert hidden.stored and not hidden.effectively_public
        restore()
        restored = exchange_offer_eligibility(
            offer,
            item=item,
            catalogue_item=catalogue,
            owner=owner,
            profile=profile,
        )
        assert restored.stored and restored.effectively_public

    item.catalogue_item_id = None
    assert _reason(offer, item, None, owner, profile) == ExchangeOfferReason.CATALOGUE_LINK_MISSING
    item.catalogue_item_id = catalogue.id
    assert _reason(offer, item, catalogue, owner, profile) == ExchangeOfferReason.PUBLIC_ELIGIBLE
