"""P5.3 personalized Feed composition, pagination, and privacy tests."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue_contributions import _authenticated_users
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CollectionItem,
    LifecycleStatus,
    PublicProfile,
    PublicProfileStatus,
    SocialActivity,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import utcnow

pytest_plugins = (
    "tests.integration.test_catalogue_contributions",
    "tests.integration.test_public_collection_views",
)


async def _logout(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.post("/api/v1/auth/logout", headers=headers, json={})
    assert response.status_code == 200


async def _set_visibility(
    client: AsyncClient,
    headers: dict[str, str],
    path: str,
    visibility: str,
) -> None:
    current = await client.get(path)
    assert current.status_code == 200
    response = await client.put(
        path,
        headers=headers,
        json={
            "visibility": visibility,
            "expected_updated_at": current.json()["updated_at"],
        },
    )
    assert response.status_code == 200, response.text


@pytest.mark.integration
async def test_feed_requires_auth_and_composes_followed_effective_activities_with_cursor(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    actor_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="feed-actor@example.com",
        handle="feed-actor",
    )
    item = await _create_item(
        client,
        actor_headers,
        str(collection["id"]),
        name="Feed-safe model",
        private_notes="SECRET FEED NOTE",
    )
    await _set_visibility(
        client,
        actor_headers,
        f"/api/v1/privacy/collections/{collection['id']}",
        "public",
    )
    await _set_visibility(
        client,
        actor_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "public",
    )
    own_feed = await client.get("/api/v1/feed")
    assert own_feed.status_code == 200
    assert own_feed.json() == {"items": [], "next_cursor": None}
    await _logout(client, actor_headers)
    assert (await client.get("/api/v1/feed")).status_code == 401

    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-viewer-no-profile@example.com",
    )
    followed = await client.post(
        "/api/v1/follows/profiles/feed-actor",
        headers=viewer_headers,
        json={},
    )
    assert followed.status_code == 200

    first = await client.get("/api/v1/feed?limit=1")
    assert first.status_code == 200, first.text
    first_payload = first.json()
    assert len(first_payload["items"]) == 1
    assert first_payload["next_cursor"]
    second = await client.get(
        "/api/v1/feed",
        params={"limit": 1, "cursor": first_payload["next_cursor"]},
    )
    assert second.status_code == 200, second.text
    assert len(second.json()["items"]) == 1
    assert second.json()["next_cursor"] is None
    rows = [*first_payload["items"], *second.json()["items"]]
    assert {row["activity_type"] for row in rows} == {
        "collection_published",
        "item_published",
    }
    assert len({row["activity_id"] for row in rows}) == 2
    assert [row["created_at"] for row in rows] == sorted(
        (row["created_at"] for row in rows), reverse=True
    )
    for row in rows:
        assert set(row) == {
            "activity_id",
            "activity_type",
            "created_at",
            "actor",
            "subject",
            "like_count",
            "viewer_liked",
            "save_target",
        }
        assert row["like_count"] == 0
        assert row["viewer_liked"] is False
        assert row["save_target"] is not None
        assert row["save_target"]["viewer_saved"] is False
        assert row["save_target"]["saved_id"] is None
        assert set(row["actor"]) == {"handle", "display_name"}
        assert set(row["subject"]) == {"kind", "title", "route", "context", "catalogue"}
        assert row["actor"] == {
            "handle": "feed-actor",
            "display_name": "Collector feed-actor",
        }
        assert row["subject"]["route"].startswith("/u/feed-actor/")
    forbidden = (
        "feed-actor@example.com",
        "SECRET FEED NOTE",
        "private_notes",
        "purchase_price",
        "seller",
        "valuation",
        "share_link",
        "owner_user_id",
    )
    assert all(value not in first.text + second.text for value in forbidden)

    malformed = await client.get("/api/v1/feed?cursor=not-a-valid-cursor")
    assert malformed.status_code == 422
    assert malformed.json()["detail"]["code"] == "FEED_CURSOR_INVALID"
    async with database.sessions.begin() as session:
        viewer = await session.scalar(
            select(User).where(User.email == "feed-viewer-no-profile@example.com")
        )
        actor = await session.scalar(select(User).where(User.email == "feed-actor@example.com"))
        assert viewer is not None
        assert actor is not None
        assert (
            await session.scalar(
                select(PublicProfile).where(PublicProfile.owner_user_id == viewer.id)
            )
            is None
        )
        session.add(UserBlock(blocker_user_id=viewer.id, blocked_user_id=actor.id))
    assert (await client.get("/api/v1/feed")).json()["items"] == []

    async with database.sessions.begin() as session:
        block = await session.scalar(select(UserBlock))
        assert block is not None
        await session.delete(block)
    assert len((await client.get("/api/v1/feed")).json()["items"]) == 2

    async with database.sessions.begin() as session:
        viewer = await session.scalar(
            select(User).where(User.email == "feed-viewer-no-profile@example.com")
        )
        actor = await session.scalar(select(User).where(User.email == "feed-actor@example.com"))
        assert viewer is not None and actor is not None
        session.add(UserBlock(blocker_user_id=actor.id, blocked_user_id=viewer.id))
    assert (await client.get("/api/v1/feed")).json()["items"] == []


@pytest.mark.integration
async def test_feed_immediately_respects_unfollow_profile_and_publication_epochs(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    actor_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="feed-lifecycle-actor@example.com",
        handle="feed-lifecycle-actor",
    )
    item = await _create_item(
        client,
        actor_headers,
        str(collection["id"]),
        name="Publication epoch model",
    )
    item_path = f"/api/v1/privacy/items/{item['id']}"
    await _set_visibility(client, actor_headers, item_path, "public")
    async with database.sessions() as session:
        old_activity = await session.scalar(
            select(SocialActivity).where(SocialActivity.collection_item_id == UUID(str(item["id"])))
        )
        assert old_activity is not None
        old_id = str(old_activity.id)
    await _logout(client, actor_headers)

    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-lifecycle-viewer@example.com",
    )
    await client.post(
        "/api/v1/follows/profiles/feed-lifecycle-actor",
        headers=viewer_headers,
        json={},
    )
    assert [row["activity_id"] for row in (await client.get("/api/v1/feed")).json()["items"]] == [
        old_id
    ]

    await _logout(client, viewer_headers)
    actor_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-lifecycle-actor@example.com",
    )
    await _set_visibility(client, actor_headers, item_path, "private")
    await _logout(client, actor_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-lifecycle-viewer@example.com",
    )
    assert (await client.get("/api/v1/feed")).json()["items"] == []

    await _logout(client, viewer_headers)
    actor_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-lifecycle-actor@example.com",
    )
    await _set_visibility(client, actor_headers, item_path, "public")
    await _logout(client, actor_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="feed-lifecycle-viewer@example.com",
    )
    republished = (await client.get("/api/v1/feed")).json()["items"]
    assert len(republished) == 1
    assert republished[0]["activity_id"] != old_id

    removed = await client.request(
        "DELETE",
        "/api/v1/follows/profiles/feed-lifecycle-actor",
        headers=viewer_headers,
        json={},
    )
    assert removed.status_code == 200
    assert (await client.get("/api/v1/feed")).json()["items"] == []
    await client.post(
        "/api/v1/follows/profiles/feed-lifecycle-actor",
        headers=viewer_headers,
        json={},
    )
    refollowed = (await client.get("/api/v1/feed")).json()["items"]
    assert [row["activity_id"] for row in refollowed] == [republished[0]["activity_id"]]

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "feed-lifecycle-actor")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    assert (await client.get("/api/v1/feed")).json()["items"] == []

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "feed-lifecycle-actor")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.ACTIVE
    restored = (await client.get("/api/v1/feed")).json()["items"]
    assert [row["activity_id"] for row in restored] == [republished[0]["activity_id"]]

    async with database.sessions.begin() as session:
        actor = await session.scalar(
            select(User).where(User.email == "feed-lifecycle-actor@example.com")
        )
        assert actor is not None
        actor.status = UserStatus.DISABLED
    assert (await client.get("/api/v1/feed")).json()["items"] == []

    async with database.sessions.begin() as session:
        actor = await session.scalar(
            select(User).where(User.email == "feed-lifecycle-actor@example.com")
        )
        item_row = await session.get(CollectionItem, UUID(str(item["id"])))
        assert actor is not None and item_row is not None
        actor.status = UserStatus.ACTIVE
        item_row.lifecycle_status = LifecycleStatus.SOLD
        item_row.archived_at = utcnow()
    assert (await client.get("/api/v1/feed")).json()["items"] == []

    async with database.sessions.begin() as session:
        item_row = await session.get(CollectionItem, UUID(str(item["id"])))
        assert item_row is not None
        item_row.deleted_at = utcnow()
        item_row.purge_after = utcnow() + timedelta(days=30)
    assert (await client.get("/api/v1/feed")).json()["items"] == []


@pytest.mark.integration
async def test_feed_excludes_non_followed_and_share_only_private_content(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    actor_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="feed-unfollowed@example.com",
        handle="feed-unfollowed",
    )
    public_item = await _create_item(
        client, actor_headers, str(collection["id"]), name="Unfollowed public item"
    )
    share_only = await _create_item(
        client, actor_headers, str(collection["id"]), name="Share-only private item"
    )
    await _set_visibility(
        client,
        actor_headers,
        f"/api/v1/privacy/items/{public_item['id']}",
        "public",
    )
    shared = await client.post(
        f"/api/v1/share-links/items/{share_only['id']}",
        headers=actor_headers,
        json={},
    )
    assert shared.status_code == 201
    await _logout(client, actor_headers)
    await _register_verify_login(client, database, settings, email="feed-outsider@example.com")
    response = await client.get("/api/v1/feed")
    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}
    assert "Share-only private item" not in response.text


@pytest.mark.integration
async def test_feed_includes_safe_catalogue_contribution_from_followed_profile(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    contributor, reviewer, viewer, database, _settings, catalogue_item_id = contribution_context
    contributor_headers, reviewer_headers, viewer_headers, *_ids = await _authenticated_users(
        contribution_context
    )
    profile = await contributor.post(
        "/api/v1/public-profile",
        headers=contributor_headers,
        json={
            "handle": "feed-contributor",
            "display_name": "Feed contributor",
            "interests": [],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert profile.status_code == 201, profile.text
    contribution = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "correction",
            "target_catalogue_item_id": str(catalogue_item_id),
            "proposed": {"name": "Public catalogue title"},
            "explanation": "Use the verified public display name.",
            "evidence_reference": "Public manufacturer reference",
        },
    )
    assert contribution.status_code == 201, contribution.text
    approved = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{contribution.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert approved.status_code == 200, approved.text
    followed = await viewer.post(
        "/api/v1/follows/profiles/feed-contributor",
        headers=viewer_headers,
        json={},
    )
    assert followed.status_code == 200, followed.text

    response = await viewer.get("/api/v1/feed")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "items": [
            {
                "activity_id": response.json()["items"][0]["activity_id"],
                "activity_type": "catalogue_contribution_published",
                "created_at": response.json()["items"][0]["created_at"],
                "actor": {
                    "handle": "feed-contributor",
                    "display_name": "Feed contributor",
                },
                "subject": {
                    "kind": "catalogue_contribution",
                    "title": "Public catalogue title",
                    "route": None,
                    "context": "correction",
                    "catalogue": {
                        "name": "Public catalogue title",
                        "manufacturer": "Тантал",
                        "brand": None,
                        "series": None,
                        "scale": "1:43",
                        "primary_image": None,
                    },
                },
                "like_count": 0,
                "viewer_liked": False,
                "save_target": None,
            }
        ],
        "next_cursor": None,
    }
    assert "reviewer" not in response.text
    assert "evidence_reference" not in response.text
