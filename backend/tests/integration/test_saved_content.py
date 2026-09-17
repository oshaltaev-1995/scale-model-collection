"""P5.5 Saved-content authorization, privacy, and independence tests."""

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_feed import _logout, _set_visibility
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CollectionItem,
    PublicProfileFollow,
    SavedPublicContent,
    ShareLink,
    SocialActivity,
    SocialActivityLike,
    User,
    UserStatus,
    WishlistItem,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"

PASSWORD = "a secure password for phase two"


async def _login(client: AsyncClient, *, email: str) -> dict[str, str]:
    await client.get("/api/v1/auth/csrf")
    headers = {
        "Origin": "http://testserver",
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }
    response = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200
    headers["X-XSRF-TOKEN"] = client.cookies.get("XSRF-TOKEN", "")
    return headers


@pytest.mark.integration
async def test_save_public_collection_and_item_is_private_idempotent_and_independent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="saved-owner@example.com",
        handle="saved-owner",
    )
    item = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Saved public model",
        private_notes="SAVED PRIVATE NOTE",
    )
    private_parent = (
        await client.post(
            "/api/v1/collections",
            headers=owner_headers,
            json={"name": "Private parent", "description": "PRIVATE PARENT"},
        )
    ).json()
    standalone = await _create_item(
        client,
        owner_headers,
        str(private_parent["id"]),
        name="Standalone public model",
    )
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/collections/{collection['id']}",
        "public",
    )
    await _set_visibility(client, owner_headers, f"/api/v1/privacy/items/{item['id']}", "public")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{standalone['id']}",
        "public",
    )

    self_state = await client.get(
        f"/api/v1/saved/collections/saved-owner/{collection['slug']}/state"
    )
    assert self_state.json() == {
        "can_save": False,
        "viewer_saved": False,
        "saved_id": None,
        "reason": "self",
    }
    self_save = await client.put(
        f"/api/v1/saved/items/saved-owner/{item['id']}",
        headers=owner_headers,
        json={},
    )
    assert self_save.status_code == 409

    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client, database, settings, email="saved-viewer@example.com"
    )
    before: dict[str, int] = {}
    async with database.sessions() as session:
        for name, model in {
            "activities": SocialActivity,
            "likes": SocialActivityLike,
            "follows": PublicProfileFollow,
            "wishlist": WishlistItem,
            "shares": ShareLink,
        }.items():
            before[name] = int((await session.scalar(select(func.count()).select_from(model))) or 0)

    collection_url = f"/api/v1/saved/collections/saved-owner/{collection['slug']}"
    item_url = f"/api/v1/saved/items/saved-owner/{item['id']}"
    standalone_url = f"/api/v1/saved/items/saved-owner/{standalone['id']}"
    collection_saved = await client.put(collection_url, headers=viewer_headers, json={})
    collection_repeated = await client.put(collection_url, headers=viewer_headers, json={})
    item_saved = await client.put(item_url, headers=viewer_headers, json={})
    standalone_saved = await client.put(standalone_url, headers=viewer_headers, json={})
    assert collection_saved.status_code == item_saved.status_code == 200
    assert collection_saved.json() == collection_repeated.json()
    assert collection_saved.json()["target_kind"] == "collection"
    assert item_saved.json()["target_kind"] == "item"
    assert standalone_saved.json()["target_kind"] == "item"

    listing = await client.get("/api/v1/saved")
    assert listing.status_code == 200, listing.text
    payload = listing.json()
    assert payload["total"] == 3
    assert [row["target_kind"] for row in payload["items"]].count("item") == 2
    standalone_row = next(
        row for row in payload["items"] if row["item"] and row["item"]["name"] == standalone["name"]
    )
    assert standalone_row["item"]["collection"] is None
    forbidden = (
        "SAVED PRIVATE NOTE",
        "PRIVATE PARENT",
        "saved-owner@example.com",
        "private_notes",
        "purchase_price",
        "seller",
        "valuation",
        "token_hash",
    )
    assert all(value not in listing.text for value in forbidden)
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(SavedPublicContent)) or 0
        ) == 3
        for name, model in {
            "activities": SocialActivity,
            "likes": SocialActivityLike,
            "follows": PublicProfileFollow,
            "wishlist": WishlistItem,
            "shares": ShareLink,
        }.items():
            assert (
                int((await session.scalar(select(func.count()).select_from(model))) or 0)
                == before[name]
            )

    saved_id = item_saved.json()["saved_id"]
    collection_saved_id = collection_saved.json()["saved_id"]
    await _logout(client, viewer_headers)
    intruder_headers = await _register_verify_login(
        client, database, settings, email="saved-intruder@example.com"
    )
    foreign_remove = await client.delete(
        f"/api/v1/saved/{collection_saved_id}", headers=intruder_headers
    )
    assert foreign_remove.status_code == 204
    await _logout(client, intruder_headers)
    viewer_headers = await _login(client, email="saved-viewer@example.com")
    assert (await client.get("/api/v1/saved")).json()["total"] == 3

    followed = await client.post(
        "/api/v1/follows/profiles/saved-owner", headers=viewer_headers, json={}
    )
    assert followed.status_code == 200
    feed = (await client.get("/api/v1/feed")).json()["items"]
    item_activity = next(
        row for row in feed if row["subject"]["route"] == f"/u/saved-owner/items/{item['id']}"
    )
    assert item_activity["save_target"] == {
        "kind": "item",
        "collection_slug": None,
        "public_item_id": item["id"],
        "viewer_saved": True,
        "saved_id": saved_id,
    }
    liked = await client.put(
        f"/api/v1/social/activities/{item_activity['activity_id']}/like",
        headers=viewer_headers,
        json={},
    )
    assert liked.status_code == 200
    removed = await client.delete(f"/api/v1/saved/{saved_id}", headers=viewer_headers)
    repeated = await client.delete(f"/api/v1/saved/{saved_id}", headers=viewer_headers)
    assert removed.status_code == repeated.status_code == 204
    refreshed = (await client.get("/api/v1/feed")).json()["items"]
    refreshed_item = next(
        row for row in refreshed if row["activity_id"] == item_activity["activity_id"]
    )
    assert refreshed_item["viewer_liked"] is True
    assert refreshed_item["save_target"]["viewer_saved"] is False
    unfollowed = await client.delete("/api/v1/follows/profiles/saved-owner", headers=viewer_headers)
    assert unfollowed.status_code == 200
    assert (await client.get("/api/v1/feed")).json()["items"] == []
    assert (await client.get("/api/v1/saved")).json()["total"] == 2


@pytest.mark.integration
async def test_saved_target_withdrawal_is_neutral_and_republication_restores_same_bookmark(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="saved-lifecycle-owner@example.com",
        handle="saved-lifecycle",
    )
    public_item = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Lifecycle public model",
        private_notes="LIFECYCLE PRIVATE NOTE",
    )
    share_only = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Share-only private model",
    )
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{public_item['id']}",
        "public",
    )
    share = await client.post(
        f"/api/v1/share-links/items/{share_only['id']}",
        headers=owner_headers,
        json={},
    )
    assert share.status_code == 201
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client, database, settings, email="saved-lifecycle-viewer@example.com"
    )
    private_collection_attempt = await client.put(
        f"/api/v1/saved/collections/saved-lifecycle/{collection['slug']}",
        headers=viewer_headers,
        json={},
    )
    assert private_collection_attempt.status_code == 404
    saved = await client.put(
        f"/api/v1/saved/items/saved-lifecycle/{public_item['id']}",
        headers=viewer_headers,
        json={},
    )
    assert saved.status_code == 200
    share_only_attempt = await client.put(
        f"/api/v1/saved/items/saved-lifecycle/{share_only['id']}",
        headers=viewer_headers,
        json={},
    )
    assert share_only_attempt.status_code == 404

    await _logout(client, viewer_headers)
    owner_headers = await _login(client, email="saved-lifecycle-owner@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{public_item['id']}",
        "private",
    )
    await _logout(client, owner_headers)
    viewer_headers = await _login(client, email="saved-lifecycle-viewer@example.com")
    unavailable = (await client.get("/api/v1/saved")).json()["items"][0]
    assert unavailable == {
        "saved_id": saved.json()["saved_id"],
        "saved_at": unavailable["saved_at"],
        "target_kind": "item",
        "available": False,
        "owner": None,
        "collection": None,
        "item": None,
    }
    assert "Lifecycle public model" not in str(unavailable)
    assert "LIFECYCLE PRIVATE NOTE" not in str(unavailable)

    await _logout(client, viewer_headers)
    owner_headers = await _login(client, email="saved-lifecycle-owner@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{public_item['id']}",
        "public",
    )
    await _logout(client, owner_headers)
    viewer_headers = await _login(client, email="saved-lifecycle-viewer@example.com")
    restored = (await client.get("/api/v1/saved")).json()["items"][0]
    assert restored["saved_id"] == saved.json()["saved_id"]
    assert restored["available"] is True
    assert restored["item"]["name"] == "Lifecycle public model"

    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, public_item["id"])
        assert stored_item is not None
        stored_item.lifecycle_status = "sold"
        stored_item.archived_at = utcnow()
    archived = (await client.get("/api/v1/saved")).json()["items"][0]
    assert archived["available"] is False
    assert archived["item"] is None
    assert (
        await client.put(
            f"/api/v1/saved/items/saved-lifecycle/{public_item['id']}",
            headers=viewer_headers,
            json={},
        )
    ).status_code == 404
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, public_item["id"])
        assert stored_item is not None
        stored_item.deleted_at = utcnow()
        stored_item.purge_after = utcnow()
    deleted = (await client.get("/api/v1/saved")).json()["items"][0]
    assert deleted["available"] is False
    assert deleted["item"] is None
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, public_item["id"])
        assert stored_item is not None
        stored_item.deleted_at = None
        stored_item.purge_after = None
        stored_item.archived_at = None
        stored_item.lifecycle_status = "owned"

    await _logout(client, viewer_headers)
    owner_headers = await _login(client, email="saved-lifecycle-owner@example.com")
    profile = await client.get("/api/v1/public-profile")
    deactivated = await client.patch(
        "/api/v1/public-profile",
        headers=owner_headers,
        json={"expected_updated_at": profile.json()["updated_at"], "active": False},
    )
    assert deactivated.status_code == 200
    await _logout(client, owner_headers)
    viewer_headers = await _login(client, email="saved-lifecycle-viewer@example.com")
    profile_unavailable = (await client.get("/api/v1/saved")).json()["items"][0]
    assert profile_unavailable["available"] is False
    assert profile_unavailable["item"] is None

    await _logout(client, viewer_headers)
    owner_headers = await _login(client, email="saved-lifecycle-owner@example.com")
    reactivated = await client.patch(
        "/api/v1/public-profile",
        headers=owner_headers,
        json={"expected_updated_at": deactivated.json()["updated_at"], "active": True},
    )
    assert reactivated.status_code == 200
    await _logout(client, owner_headers)
    viewer_headers = await _login(client, email="saved-lifecycle-viewer@example.com")
    assert (await client.get("/api/v1/saved")).json()["items"][0]["available"] is True

    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "saved-lifecycle-owner@example.com")
        )
        assert owner is not None
        owner.status = UserStatus.DISABLED
    disabled = (await client.get("/api/v1/saved")).json()["items"][0]
    assert disabled["available"] is False
    assert disabled["owner"] is None
    assert disabled["item"] is None
