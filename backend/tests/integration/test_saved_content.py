"""P5.5 Saved-content authorization, privacy, and independence tests."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_feed import _logout, _set_visibility
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)

from scale_model_collection.api import saved_content as saved_content_api
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import PUBLIC_PROFILE_CONSENT_VERSION
from scale_model_collection.models import (
    CollectionItem,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    PublicProfile,
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    SavedPost,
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
async def test_saved_post_projection_rechecks_current_optional_field_consent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="saved-consent-owner@example.com",
        handle="saved-consent-owner",
    )
    post = await client.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={"body": "Consent-bound saved Post", "audience": "public", "links": []},
    )
    assert post.status_code == 201, post.text
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="saved-consent-viewer@example.com",
    )
    saved = await client.put(
        f"/api/v1/community/posts/{post.json()['id']}/save",
        headers=viewer_headers,
        json={},
    )
    assert saved.status_code == 200, saved.text

    async def saved_row() -> dict[str, object]:
        response = await client.get("/api/v1/saved/unified", params={"kind": "posts"})
        assert response.status_code == 200, response.text
        return response.json()["items"][0]

    available = await saved_row()
    assert available["available"] is True
    relationship_id = available["saved_id"]
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "saved-consent-owner")
        )
        assert profile is not None
        profile.location = "Helsinki"
    unavailable = await saved_row()
    assert unavailable["saved_id"] == relationship_id
    assert unavailable["available"] is False
    assert unavailable["post"] is None

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "saved-consent-owner")
        )
        assert profile is not None
        session.add(
            PublicProfilePublicationConsent(
                user_id=profile.owner_user_id,
                document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    restored = await saved_row()
    assert restored["saved_id"] == relationship_id
    assert restored["available"] is True
    assert restored["post"]["body"] == "Consent-bound saved Post"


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
    unified_unavailable_response = await client.get(
        "/api/v1/saved/unified", params={"kind": "items"}
    )
    assert unified_unavailable_response.status_code == 200
    unified_unavailable = unified_unavailable_response.json()["items"][0]
    assert unified_unavailable == {
        "source": "public_content",
        "saved_id": saved.json()["saved_id"],
        "saved_at": unified_unavailable["saved_at"],
        "target_kind": "physical_item",
        "available": False,
        "can_remove": True,
        "owner": None,
        "collection": None,
        "item": None,
        "post": None,
    }
    assert "Lifecycle public model" not in unified_unavailable_response.text
    assert "LIFECYCLE PRIVATE NOTE" not in unified_unavailable_response.text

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
    unified_restored = (await client.get("/api/v1/saved/unified", params={"kind": "items"})).json()[
        "items"
    ][0]
    assert unified_restored["saved_id"] == saved.json()["saved_id"]
    assert unified_restored["available"] is True
    assert unified_restored["item"]["name"] == "Lifecycle public model"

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


@pytest.mark.integration
async def test_unified_saved_mixed_cursor_privacy_off_management_and_source_parity(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="unified-saved-owner@example.com",
        handle="unified-saved-owner",
    )
    item = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Unified public model",
        private_notes="UNIFIED PRIVATE SENTINEL",
    )
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/collections/{collection['id']}",
        "public",
    )
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "public",
    )
    post = await client.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={"body": "Unified saved Post", "audience": "public", "links": []},
    )
    assert post.status_code == 201, post.text
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client, database, settings, email="unified-saved-viewer@example.com"
    )

    collection_save = await client.put(
        f"/api/v1/saved/collections/unified-saved-owner/{collection['slug']}",
        headers=viewer_headers,
        json={},
    )
    item_save = await client.put(
        f"/api/v1/saved/items/unified-saved-owner/{item['id']}",
        headers=viewer_headers,
        json={},
    )
    post_save = await client.put(
        f"/api/v1/community/posts/{post.json()['id']}/save",
        headers=viewer_headers,
        json={},
    )
    assert collection_save.status_code == item_save.status_code == post_save.status_code == 200

    # Relationships from the two authoritative stores may legitimately have the
    # same UUID. Equal timestamps additionally exercise the fixed kind-rank and
    # UUID keyset ordering rather than relying on insertion timing.
    collision_id = UUID("5a000000-0000-4000-8000-00000000005a")
    shared_time = datetime(2026, 10, 30, 8, 0, tzinfo=UTC)
    async with database.sessions() as session:
        collection_relationship = await session.get(
            SavedPublicContent, UUID(collection_save.json()["saved_id"])
        )
        item_relationship = await session.get(
            SavedPublicContent, UUID(item_save.json()["saved_id"])
        )
        post_relationship = await session.get(SavedPost, UUID(post_save.json()["saved_id"]))
        assert collection_relationship is not None
        assert item_relationship is not None
        assert post_relationship is not None
        collection_relationship.id = collision_id
        post_relationship.id = collision_id
        collection_relationship.created_at = shared_time
        item_relationship.created_at = shared_time
        post_relationship.created_at = shared_time
        await session.commit()
    collection_saved_id = str(collision_id)
    item_saved_id = item_save.json()["saved_id"]
    post_saved_id = str(collision_id)

    first = await client.get("/api/v1/saved/unified", params={"limit": 2})
    assert first.status_code == 200, first.text
    assert first.json()["total"] == 3
    assert first.json()["next_cursor"] is not None
    second = await client.get(
        "/api/v1/saved/unified",
        params={"limit": 2, "cursor": first.json()["next_cursor"]},
    )
    assert second.status_code == 200, second.text
    rows = [*first.json()["items"], *second.json()["items"]]
    assert {row["target_kind"] for row in rows} == {
        "collection",
        "physical_item",
        "community_post",
    }
    assert len({(row["source"], row["saved_id"]) for row in rows}) == 3
    assert "UNIFIED PRIVATE SENTINEL" not in first.text + second.text
    assert all(row["available"] for row in rows)

    mismatch = await client.get(
        "/api/v1/saved/unified",
        params={"kind": "posts", "cursor": first.json()["next_cursor"]},
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["detail"]["code"] == "SAVED_CURSOR_INVALID"
    malformed = await client.get("/api/v1/saved/unified", params={"cursor": "not-base64!"})
    assert malformed.status_code == 422
    assert malformed.json()["detail"]["code"] == "SAVED_CURSOR_INVALID"

    await _logout(client, viewer_headers)
    intruder_headers = await _register_verify_login(
        client, database, settings, email="unified-saved-intruder@example.com"
    )
    foreign_remove = await client.delete(
        f"/api/v1/saved/unified/public_content/{collection_saved_id}",
        headers=intruder_headers,
    )
    assert foreign_remove.status_code == 204
    await _logout(client, intruder_headers)
    assert (await client.get("/api/v1/saved/unified")).status_code == 401
    viewer_headers = await _login(client, email="unified-saved-viewer@example.com")
    assert (await client.get("/api/v1/saved/unified")).json()["total"] == 3

    settings.community_network_enabled = False
    posts_off = await client.get("/api/v1/saved/unified", params={"kind": "posts"})
    assert posts_off.status_code == 200, posts_off.text
    assert posts_off.json()["items"] == [
        {
            "source": "post",
            "saved_id": post_saved_id,
            "saved_at": posts_off.json()["items"][0]["saved_at"],
            "target_kind": "community_post",
            "available": False,
            "can_remove": True,
            "owner": None,
            "collection": None,
            "item": None,
            "post": None,
        }
    ]
    assert "Unified saved Post" not in posts_off.text
    old_off = await client.get("/api/v1/community/saved")
    assert old_off.status_code == 404

    seeded_rate_event_ids = [
        UUID(int=UUID("5b000000-0000-4000-8000-000000000000").int + index) for index in range(1, 60)
    ]
    async with database.sessions() as session, session.begin():
        viewer = await session.scalar(
            select(User).where(User.email == "unified-saved-viewer@example.com")
        )
        assert viewer is not None
        session.add_all(
            [
                CommunityAbuseEvent(
                    id=event_id,
                    user_id=viewer.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED.value,
                )
                for event_id in seeded_rate_event_ids
            ]
        )
    rate_limited = await client.delete(
        f"/api/v1/saved/unified/post/{post_saved_id}",
        headers=viewer_headers,
    )
    assert rate_limited.status_code == 429
    assert rate_limited.json()["detail"]["code"] == "COMMUNITY_RATE_LIMITED"
    async with database.sessions() as session:
        assert await session.get(SavedPost, UUID(post_saved_id)) is not None
    async with database.sessions() as session, session.begin():
        await session.execute(
            delete(CommunityAbuseEvent).where(CommunityAbuseEvent.id.in_(seeded_rate_event_ids))
        )

    removed = await client.delete(
        f"/api/v1/saved/unified/post/{post_saved_id}",
        headers=viewer_headers,
    )
    repeated = await client.delete(
        f"/api/v1/saved/unified/post/{post_saved_id}",
        headers=viewer_headers,
    )
    assert removed.status_code == repeated.status_code == 204
    async with database.sessions() as session:
        assert await session.get(SavedPost, UUID(post_saved_id)) is None
        save_events = list(
            await session.scalars(
                select(CommunityAbuseEvent).where(
                    CommunityAbuseEvent.event_type == CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED
                )
            )
        )
        assert len(save_events) == 2

    removed_public = await client.delete(
        f"/api/v1/saved/unified/public_content/{item_saved_id}",
        headers=viewer_headers,
    )
    assert removed_public.status_code == 204
    source_page = await client.get("/api/v1/saved", params={"kind": "item"})
    assert source_page.status_code == 200
    assert source_page.json()["total"] == 0
    old_item_saved_at = next(
        row["saved_at"] for row in rows if row["target_kind"] == "physical_item"
    )
    resaved_item = await client.put(
        f"/api/v1/saved/items/unified-saved-owner/{item['id']}",
        headers=viewer_headers,
        json={},
    )
    assert resaved_item.status_code == 200
    assert resaved_item.json()["saved_id"] != item_saved_id
    resaved_row = (await client.get("/api/v1/saved/unified", params={"kind": "items"})).json()[
        "items"
    ][0]
    assert resaved_row["saved_id"] == resaved_item.json()["saved_id"]
    assert datetime.fromisoformat(resaved_row["saved_at"]) >= datetime.fromisoformat(
        old_item_saved_at
    )


@pytest.mark.integration
async def test_unified_saved_required_query_failure_is_not_a_false_empty_page(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    await _register_verify_login(
        client, database, settings, email="unified-saved-query-failure@example.com"
    )

    async def fail_required_query(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("synthetic required-query failure")

    monkeypatch.setattr(saved_content_api, "list_unified_saved", fail_required_query)
    response = await client.get("/api/v1/saved/unified")

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "SAVED_READ_UNAVAILABLE"
    assert response.json().get("items") is None
