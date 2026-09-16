"""P4.2 privacy-first stored and effective visibility policy."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from scale_model_collection.models import (
    Collection,
    CollectionItem,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserStatus,
)


class PublicAccessReason(StrEnum):
    RESOURCE_PRIVATE = "resource_private"
    PROFILE_MISSING = "profile_missing"
    PROFILE_INACTIVE = "profile_inactive"
    ACCOUNT_INACTIVE = "account_inactive"
    RESOURCE_ARCHIVED = "resource_archived"
    RESOURCE_DELETED = "resource_deleted"
    PUBLIC_ELIGIBLE = "public_eligible"


@dataclass(frozen=True)
class VisibilityDecision:
    stored_visibility: str
    effectively_public: bool
    reason: PublicAccessReason


def _identity_gate(user: User, profile: PublicProfile | None) -> PublicAccessReason | None:
    if user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        return PublicAccessReason.ACCOUNT_INACTIVE
    if profile is None:
        return PublicAccessReason.PROFILE_MISSING
    if profile.status != PublicProfileStatus.ACTIVE:
        return PublicAccessReason.PROFILE_INACTIVE
    return None


def public_identity_available(user: User, profile: PublicProfile | None) -> bool:
    """Return whether the shared P4 identity gate permits public projections."""

    return _identity_gate(user, profile) is None


def _decision(stored_visibility: str, reason: PublicAccessReason | None) -> VisibilityDecision:
    if reason is None:
        return VisibilityDecision(
            stored_visibility=stored_visibility,
            effectively_public=True,
            reason=PublicAccessReason.PUBLIC_ELIGIBLE,
        )
    return VisibilityDecision(
        stored_visibility=stored_visibility,
        effectively_public=False,
        reason=reason,
    )


def collection_visibility(
    collection: Collection, *, owner: User, profile: PublicProfile | None
) -> VisibilityDecision:
    """Evaluate a Collection without exposing or rewriting its stored preference."""

    if collection.visibility != ResourceVisibility.PUBLIC:
        return _decision(collection.visibility, PublicAccessReason.RESOURCE_PRIVATE)
    if collection.archived_at is not None:
        return _decision(collection.visibility, PublicAccessReason.RESOURCE_ARCHIVED)
    return _decision(collection.visibility, _identity_gate(owner, profile))


def item_visibility(
    item: CollectionItem, *, owner: User, profile: PublicProfile | None
) -> VisibilityDecision:
    """Evaluate an Item independently of its parent Collection visibility."""

    if item.visibility != ResourceVisibility.PUBLIC:
        return _decision(item.visibility, PublicAccessReason.RESOURCE_PRIVATE)
    if item.deleted_at is not None:
        return _decision(item.visibility, PublicAccessReason.RESOURCE_DELETED)
    if item.archived_at is not None:
        return _decision(item.visibility, PublicAccessReason.RESOURCE_ARCHIVED)
    return _decision(item.visibility, _identity_gate(owner, profile))


def wishlist_visibility(owner: User, *, profile: PublicProfile | None) -> VisibilityDecision:
    """Evaluate the owner-level Wishlist aggregate; no public projection exists yet."""

    if owner.wishlist_visibility != ResourceVisibility.PUBLIC:
        return _decision(owner.wishlist_visibility, PublicAccessReason.RESOURCE_PRIVATE)
    return _decision(owner.wishlist_visibility, _identity_gate(owner, profile))
