"""P5.6 integrated privacy propagation across Feed, Like, and Saved."""

from uuid import UUID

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
    PublicProfile,
    PublicProfileStatus,
    SocialActivity,
    SocialActivityLike,
)

pytest_plugins = "tests.integration.test_public_collection_views"


def _assert_forbidden_keys_absent(value: object) -> None:
    forbidden = {
        "acquisition",
        "acquisition_price",
        "audit",
        "email",
        "owner_user_id",
        "private_media",
        "private_notes",
        "seller",
        "share_link",
        "share_token",
        "tags",
        "token_hash",
        "user_id",
        "valuation",
    }
    if isinstance(value, dict):
        assert forbidden.isdisjoint(value)
        for child in value.values():
            _assert_forbidden_keys_absent(child)
    elif isinstance(value, list):
        for child in value:
            _assert_forbidden_keys_absent(child)


@pytest.mark.integration
async def test_privacy_withdrawal_and_republication_propagate_across_social_layers(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="p56-owner@example.com",
        handle="p56-owner",
    )
    item = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="P5.6 public model",
        private_notes="P5.6 SECRET NOTE",
    )
    visibility_path = f"/api/v1/privacy/items/{item['id']}"
    await _set_visibility(client, owner_headers, visibility_path, "public")
    await _logout(client, owner_headers)

    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-viewer@example.com",
    )
    assert (
        await client.post("/api/v1/follows/profiles/p56-owner", headers=viewer_headers, json={})
    ).status_code == 200
    first_feed = (await client.get("/api/v1/feed")).json()
    assert len(first_feed["items"]) == 1
    old_activity = first_feed["items"][0]
    old_activity_id = old_activity["activity_id"]
    _assert_forbidden_keys_absent(first_feed)
    assert "P5.6 SECRET NOTE" not in str(first_feed)

    liked = await client.put(
        f"/api/v1/social/activities/{old_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    saved = await client.put(
        f"/api/v1/saved/items/p56-owner/{item['id']}",
        headers=viewer_headers,
        json={},
    )
    assert liked.status_code == saved.status_code == 200
    saved_id = saved.json()["saved_id"]

    await _logout(client, viewer_headers)
    owner_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-owner@example.com",
    )
    await _set_visibility(client, owner_headers, visibility_path, "private")
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-viewer@example.com",
    )

    assert (await client.get("/api/v1/feed")).json()["items"] == []
    unavailable_like = await client.put(
        f"/api/v1/social/activities/{old_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    unavailable_unlike = await client.request(
        "DELETE",
        f"/api/v1/social/activities/{old_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert unavailable_like.status_code == unavailable_unlike.status_code == 404
    assert unavailable_like.json()["detail"]["code"] == "SOCIAL_ACTIVITY_UNAVAILABLE"
    saved_unavailable = (await client.get("/api/v1/saved")).json()["items"]
    assert saved_unavailable == [
        {
            "saved_id": saved_id,
            "saved_at": saved_unavailable[0]["saved_at"],
            "target_kind": "item",
            "available": False,
            "owner": None,
            "collection": None,
            "item": None,
        }
    ]
    assert "P5.6 public model" not in str(saved_unavailable)
    assert (
        await client.get(f"/api/v1/public-profiles/p56-owner/items/{item['id']}")
    ).status_code == 404

    await _logout(client, viewer_headers)
    owner_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-owner@example.com",
    )
    await _set_visibility(client, owner_headers, visibility_path, "public")
    await _logout(client, owner_headers)
    await _register_verify_login(
        client,
        database,
        settings,
        email="p56-viewer@example.com",
    )

    republished_feed = (await client.get("/api/v1/feed")).json()
    assert len(republished_feed["items"]) == 1
    new_activity = republished_feed["items"][0]
    assert new_activity["activity_id"] != old_activity_id
    assert new_activity["viewer_liked"] is False
    assert new_activity["like_count"] == 0
    assert new_activity["save_target"]["viewer_saved"] is True
    assert new_activity["save_target"]["saved_id"] == saved_id
    restored_saved = (await client.get("/api/v1/saved")).json()["items"]
    assert restored_saved[0]["available"] is True
    assert restored_saved[0]["item"]["name"] == "P5.6 public model"
    _assert_forbidden_keys_absent(republished_feed)
    _assert_forbidden_keys_absent(restored_saved)

    async with database.sessions() as session:
        activities = list(
            await session.scalars(
                select(SocialActivity)
                .where(SocialActivity.collection_item_id == UUID(str(item["id"])))
                .order_by(SocialActivity.created_at, SocialActivity.id)
            )
        )
        assert len(activities) == 2
        assert activities[0].retired_at is not None
        assert activities[1].retired_at is None
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivityLike)) or 0
        ) == 1


@pytest.mark.integration
async def test_feed_cursor_page_rechecks_follow_and_subject_privacy(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="p56-page-owner@example.com",
        handle="p56-page-owner",
    )
    older = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Older cursor model",
    )
    newer = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Newer cursor model",
    )
    older_path = f"/api/v1/privacy/items/{older['id']}"
    await _set_visibility(client, owner_headers, older_path, "public")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{newer['id']}",
        "public",
    )
    await _logout(client, owner_headers)

    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-page-viewer@example.com",
    )
    await client.post("/api/v1/follows/profiles/p56-page-owner", headers=viewer_headers, json={})
    first = (await client.get("/api/v1/feed?limit=1")).json()
    assert len(first["items"]) == 1
    assert first["next_cursor"] is not None

    unfollowed = await client.request(
        "DELETE",
        "/api/v1/follows/profiles/p56-page-owner",
        headers=viewer_headers,
        json={},
    )
    assert unfollowed.status_code == 200
    after_unfollow = await client.get(
        "/api/v1/feed",
        params={"limit": 1, "cursor": first["next_cursor"]},
    )
    assert after_unfollow.status_code == 200
    assert after_unfollow.json()["items"] == []
    assert (
        await client.post(
            "/api/v1/follows/profiles/p56-page-owner", headers=viewer_headers, json={}
        )
    ).status_code == 200
    current_first = (await client.get("/api/v1/feed?limit=1")).json()
    assert current_first["next_cursor"] is not None

    await _logout(client, viewer_headers)
    owner_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-page-owner@example.com",
    )
    await _set_visibility(client, owner_headers, older_path, "private")
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-page-viewer@example.com",
    )
    second = await client.get(
        "/api/v1/feed",
        params={"limit": 1, "cursor": current_first["next_cursor"]},
    )
    assert second.status_code == 200
    assert second.json()["items"] == []

    await _logout(client, viewer_headers)
    owner_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="p56-page-owner@example.com",
    )
    await _set_visibility(client, owner_headers, older_path, "public")
    await _logout(client, owner_headers)
    await _register_verify_login(
        client,
        database,
        settings,
        email="p56-page-viewer@example.com",
    )
    before_deactivation = (await client.get("/api/v1/feed?limit=1")).json()
    assert before_deactivation["next_cursor"] is not None
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "p56-page-owner")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    after_deactivation = await client.get(
        "/api/v1/feed",
        params={"limit": 1, "cursor": before_deactivation["next_cursor"]},
    )
    assert after_deactivation.status_code == 200
    assert after_deactivation.json()["items"] == []
