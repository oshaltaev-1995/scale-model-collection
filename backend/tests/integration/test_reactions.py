"""P5.4 Activity Like authorization, lifecycle, and Feed aggregation tests."""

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
    BackgroundJob,
    CollectionItem,
    LifecycleStatus,
    PublicProfile,
    PublicProfileStatus,
    ShareLink,
    SocialActivity,
    SocialActivityLike,
    User,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


async def _activity_fixture(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    stem: str,
) -> tuple[dict[str, str], dict[str, object], str]:
    actor_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email=f"{stem}-actor@example.com",
        handle=f"{stem}-actor",
    )
    item = await _create_item(
        client,
        actor_headers,
        str(collection["id"]),
        name=f"{stem} public model",
        private_notes="LIKE PRIVATE NOTE",
    )
    await _set_visibility(
        client,
        actor_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "public",
    )
    async with database.sessions() as session:
        activity = await session.scalar(
            select(SocialActivity).where(
                SocialActivity.collection_item_id == UUID(str(item["id"])),
                SocialActivity.retired_at.is_(None),
            )
        )
        assert activity is not None
        activity_id = str(activity.id)
    return actor_headers, item, activity_id


@pytest.mark.integration
async def test_like_is_idempotent_private_and_batch_aggregated_in_feed(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    actor_headers, _item, activity_id = await _activity_fixture(
        client, database, settings, stem="like-core"
    )
    before_activities: int
    before_jobs: int
    before_share_links: int
    async with database.sessions() as session:
        before_activities = int(
            (await session.scalar(select(func.count()).select_from(SocialActivity))) or 0
        )
    self_like = await client.put(
        f"/api/v1/social/activities/{activity_id}/like",
        headers=actor_headers,
        json={},
    )
    assert self_like.status_code == 409
    assert self_like.json()["detail"]["code"] == "SOCIAL_ACTIVITY_SELF_REACTION"
    await _logout(client, actor_headers)
    anonymous = await client.put(f"/api/v1/social/activities/{activity_id}/like", json={})
    assert anonymous.status_code == 401

    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-core-viewer@example.com",
    )
    outside = await client.put(
        f"/api/v1/social/activities/{activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert outside.status_code == 404
    assert outside.json()["detail"]["code"] == "SOCIAL_ACTIVITY_UNAVAILABLE"
    await client.post(
        "/api/v1/follows/profiles/like-core-actor",
        headers=viewer_headers,
        json={},
    )
    async with database.sessions() as session:
        before_jobs = int(
            (await session.scalar(select(func.count()).select_from(BackgroundJob))) or 0
        )
        before_share_links = int(
            (await session.scalar(select(func.count()).select_from(ShareLink))) or 0
        )
    feed_before = (await client.get("/api/v1/feed")).json()

    first = await client.put(
        f"/api/v1/social/activities/{activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    repeated = await client.put(
        f"/api/v1/social/activities/{activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert first.status_code == repeated.status_code == 200
    assert (
        first.json()
        == repeated.json()
        == {
            "activity_id": activity_id,
            "viewer_liked": True,
            "like_count": 1,
        }
    )
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(ShareLink)) or 0
        ) == before_share_links
        assert (
            await session.scalar(select(func.count()).select_from(BackgroundJob)) or 0
        ) == before_jobs
    feed = await client.get("/api/v1/feed")
    assert feed.status_code == 200
    assert [row["activity_id"] for row in feed.json()["items"]] == [
        row["activity_id"] for row in feed_before["items"]
    ]
    assert feed.json()["next_cursor"] == feed_before["next_cursor"]
    row = feed.json()["items"][0]
    assert row["viewer_liked"] is True
    assert row["like_count"] == 1
    forbidden = ("user_id", "email", "likers", "LIKE PRIVATE NOTE", "private_notes")
    assert all(value not in feed.text for value in forbidden)

    await _logout(client, viewer_headers)
    second_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-core-second-viewer@example.com",
    )
    await client.post(
        "/api/v1/follows/profiles/like-core-actor",
        headers=second_headers,
        json={},
    )
    second_like = await client.put(
        f"/api/v1/social/activities/{activity_id}/like",
        headers=second_headers,
        json={},
    )
    assert second_like.json()["like_count"] == 2
    await _logout(client, second_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-core-viewer@example.com",
    )
    refreshed = (await client.get("/api/v1/feed")).json()["items"][0]
    assert refreshed["like_count"] == 2
    assert refreshed["viewer_liked"] is True

    async with database.sessions() as session:
        viewer = await session.scalar(
            select(User).where(User.email == "like-core-viewer@example.com")
        )
        assert viewer is not None
        assert (
            await session.scalar(
                select(PublicProfile).where(PublicProfile.owner_user_id == viewer.id)
            )
            is None
        )
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivityLike)) or 0
        ) == 2
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivity)) or 0
        ) == before_activities

    unlike = await client.request(
        "DELETE",
        f"/api/v1/social/activities/{activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    repeated_unlike = await client.request(
        "DELETE",
        f"/api/v1/social/activities/{activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert (
        unlike.json()
        == repeated_unlike.json()
        == {
            "activity_id": activity_id,
            "viewer_liked": False,
            "like_count": 1,
        }
    )
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivity)) or 0
        ) == before_activities
        assert (
            await session.scalar(select(func.count()).select_from(ShareLink)) or 0
        ) == before_share_links


@pytest.mark.integration
async def test_like_survives_unfollow_but_does_not_transfer_to_republication(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    actor_headers, item, old_activity_id = await _activity_fixture(
        client, database, settings, stem="like-epoch"
    )
    await _logout(client, actor_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-epoch-viewer@example.com",
    )
    await client.post(
        "/api/v1/follows/profiles/like-epoch-actor",
        headers=viewer_headers,
        json={},
    )
    assert (
        await client.put(
            f"/api/v1/social/activities/{old_activity_id}/like",
            headers=viewer_headers,
            json={},
        )
    ).status_code == 200
    await client.request(
        "DELETE",
        "/api/v1/follows/profiles/like-epoch-actor",
        headers=viewer_headers,
        json={},
    )
    unavailable = await client.put(
        f"/api/v1/social/activities/{old_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert unavailable.status_code == 404
    await client.post(
        "/api/v1/follows/profiles/like-epoch-actor",
        headers=viewer_headers,
        json={},
    )
    refollowed = (await client.get("/api/v1/feed")).json()["items"]
    assert refollowed[0]["activity_id"] == old_activity_id
    assert refollowed[0]["viewer_liked"] is True

    await _logout(client, viewer_headers)
    actor_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-epoch-actor@example.com",
    )
    path = f"/api/v1/privacy/items/{item['id']}"
    await _set_visibility(client, actor_headers, path, "private")
    await _logout(client, actor_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-epoch-viewer@example.com",
    )
    assert (await client.get("/api/v1/feed")).json()["items"] == []
    assert (
        await client.put(
            f"/api/v1/social/activities/{old_activity_id}/like",
            headers=viewer_headers,
            json={},
        )
    ).status_code == 404

    await _logout(client, viewer_headers)
    actor_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-epoch-actor@example.com",
    )
    await _set_visibility(client, actor_headers, path, "public")
    await _logout(client, actor_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="like-epoch-viewer@example.com",
    )
    rows = (await client.get("/api/v1/feed")).json()["items"]
    assert len(rows) == 1
    assert rows[0]["activity_id"] != old_activity_id
    assert rows[0]["like_count"] == 0
    assert rows[0]["viewer_liked"] is False
    new_activity_id = rows[0]["activity_id"]
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivityLike)) or 0
        ) == 1

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "like-epoch-actor")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    inactive = await client.put(
        f"/api/v1/social/activities/{new_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert inactive.status_code == 404

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "like-epoch-actor")
        )
        item_row = await session.get(CollectionItem, UUID(str(item["id"])))
        assert profile is not None and item_row is not None
        profile.status = PublicProfileStatus.ACTIVE
        item_row.lifecycle_status = LifecycleStatus.SOLD
        item_row.archived_at = utcnow()
    archived = await client.put(
        f"/api/v1/social/activities/{new_activity_id}/like",
        headers=viewer_headers,
        json={},
    )
    assert archived.status_code == 404
