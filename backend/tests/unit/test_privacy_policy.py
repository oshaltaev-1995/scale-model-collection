"""Pure P4.2 stored-versus-effective visibility policy tests."""

from datetime import timedelta
from uuid import uuid4

from scale_model_collection.models import (
    Collection,
    CollectionItem,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserStatus,
)
from scale_model_collection.privacy import (
    PublicAccessReason,
    collection_visibility,
    item_visibility,
    wishlist_visibility,
)
from scale_model_collection.security import utcnow


def _owner(*, status: str = UserStatus.ACTIVE) -> User:
    owner_id, collection_id = uuid4(), uuid4()
    return User(
        id=owner_id,
        default_collection_id=collection_id,
        email="privacy@example.test",
        password_hash="hash",
        status=status,
        wishlist_visibility=ResourceVisibility.PRIVATE,
    )


def _profile(owner: User, *, active: bool = True) -> PublicProfile:
    return PublicProfile(
        owner_user_id=owner.id,
        handle="privacy-owner",
        normalized_handle="privacy-owner",
        display_name="Privacy owner",
        interests_json=[],
        links_json=[],
        status=PublicProfileStatus.ACTIVE if active else PublicProfileStatus.INACTIVE,
    )


def _collection(owner: User) -> Collection:
    return Collection(
        id=owner.default_collection_id,
        owner_user_id=owner.id,
        name="Private by default",
        slug="private-by-default",
        is_default=True,
        visibility=ResourceVisibility.PRIVATE,
    )


def _item(owner: User) -> CollectionItem:
    return CollectionItem(
        owner_user_id=owner.id,
        collection_id=owner.default_collection_id,
        name="Physical item",
        visibility=ResourceVisibility.PRIVATE,
    )


def test_private_defaults_and_profile_do_not_publish_resources() -> None:
    owner = _owner()
    profile = _profile(owner)

    assert collection_visibility(_collection(owner), owner=owner, profile=profile).reason == (
        PublicAccessReason.RESOURCE_PRIVATE
    )
    assert item_visibility(_item(owner), owner=owner, profile=profile).reason == (
        PublicAccessReason.RESOURCE_PRIVATE
    )
    assert wishlist_visibility(owner, profile=profile).reason == PublicAccessReason.RESOURCE_PRIVATE


def test_profile_and_account_gate_public_preference_without_rewriting_it() -> None:
    owner = _owner()
    collection = _collection(owner)
    collection.visibility = ResourceVisibility.PUBLIC

    missing = collection_visibility(collection, owner=owner, profile=None)
    assert missing.stored_visibility == ResourceVisibility.PUBLIC
    assert not missing.effectively_public
    assert missing.reason == PublicAccessReason.PROFILE_MISSING

    inactive = collection_visibility(collection, owner=owner, profile=_profile(owner, active=False))
    assert inactive.reason == PublicAccessReason.PROFILE_INACTIVE
    assert collection.visibility == ResourceVisibility.PUBLIC

    active = collection_visibility(collection, owner=owner, profile=_profile(owner))
    assert active.effectively_public
    assert active.reason == PublicAccessReason.PUBLIC_ELIGIBLE

    owner.status = UserStatus.DISABLED
    assert collection_visibility(collection, owner=owner, profile=_profile(owner)).reason == (
        PublicAccessReason.ACCOUNT_INACTIVE
    )
    assert collection.visibility == ResourceVisibility.PUBLIC


def test_item_visibility_is_independent_of_parent_and_fails_closed_for_lifecycle() -> None:
    owner = _owner()
    profile = _profile(owner)
    parent = _collection(owner)
    item = _item(owner)
    item.visibility = ResourceVisibility.PUBLIC

    assert parent.visibility == ResourceVisibility.PRIVATE
    assert item_visibility(item, owner=owner, profile=profile).effectively_public

    item.archived_at = utcnow()
    assert item_visibility(item, owner=owner, profile=profile).reason == (
        PublicAccessReason.RESOURCE_ARCHIVED
    )
    item.deleted_at = utcnow()
    item.purge_after = utcnow() + timedelta(days=30)
    assert item_visibility(item, owner=owner, profile=profile).reason == (
        PublicAccessReason.RESOURCE_DELETED
    )


def test_public_collection_does_not_inherit_to_private_item() -> None:
    owner = _owner()
    profile = _profile(owner)
    collection = _collection(owner)
    collection.visibility = ResourceVisibility.PUBLIC
    item = _item(owner)

    assert collection_visibility(collection, owner=owner, profile=profile).effectively_public
    assert not item_visibility(item, owner=owner, profile=profile).effectively_public
