"""P6.7 moderation capability, privacy, and least-privilege coverage."""

from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    BackgroundJob,
    DiscussionReport,
    Notification,
    PublicItemComment,
    PublicProfile,
    PublicProfileStatus,
    SocialActivity,
    User,
    UserStatus,
)

pytest_plugins = "tests.integration.test_public_collection_views"


@pytest.mark.integration
async def test_self_capability_is_private_live_and_independent_from_public_profile(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    assert (await client.get("/api/v1/moderation/capabilities")).status_code == 401
    headers = await _register_verify_login(
        client, database, settings, email="moderator-capability@example.com"
    )

    ordinary = await client.get("/api/v1/moderation/capabilities")
    assert ordinary.status_code == 200
    assert ordinary.json() == {"can_moderate_community": False}

    for site_admin, owner_admin in [(True, False), (False, True), (False, False)]:
        async with database.sessions.begin() as session:
            user = (
                await session.execute(
                    select(User).where(User.email == "moderator-capability@example.com")
                )
            ).scalar_one()
            user.is_site_admin = site_admin
            user.is_owner_admin = owner_admin
        result = await client.get("/api/v1/moderation/capabilities")
        assert result.json() == {"can_moderate_community": owner_admin or site_admin}
        for target in ["reports", "community-reports", "direct-message-reports", "appeals"]:
            queue = await client.get(f"/api/v1/moderation/{target}?status=priority")
            assert queue.status_code == (200 if owner_admin or site_admin else 403), (
                target,
                queue.text,
            )

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        user.is_catalogue_reviewer = True
    reviewer_only = await client.get("/api/v1/moderation/capabilities")
    assert reviewer_only.json() == {"can_moderate_community": False}
    assert "is_catalogue_reviewer" not in (await client.get("/api/v1/auth/me")).json()

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        user.is_site_admin = True
    no_profile = await client.get("/api/v1/moderation/capabilities")
    assert no_profile.json() == {"can_moderate_community": True}

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        session.add(
            PublicProfile(
                owner_user_id=user.id,
                handle="private-moderator",
                normalized_handle="private-moderator",
                display_name="Private moderator",
                status=PublicProfileStatus.INACTIVE,
                interests_json=[],
                links_json=[],
            )
        )
    inactive_profile = await client.get("/api/v1/moderation/capabilities")
    assert inactive_profile.json() == {"can_moderate_community": True}

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        user.status = UserStatus.DISABLED
    assert (await client.get("/api/v1/moderation/capabilities")).status_code == 401

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        user.status = UserStatus.ACTIVE
    restored = await client.get("/api/v1/moderation/capabilities")
    assert restored.json() == {"can_moderate_community": True}

    async with database.sessions() as session, session.begin():
        user = (
            await session.execute(
                select(User).where(User.email == "moderator-capability@example.com")
            )
        ).scalar_one()
        user.is_site_admin = False
    revoked = await client.get("/api/v1/moderation/capabilities")
    assert revoked.json() == {"can_moderate_community": False}
    assert set(revoked.json()) == {"can_moderate_community"}

    assert (
        await client.post("/api/v1/moderation/capabilities", headers=headers, json={})
    ).status_code == 405
    assert (
        await client.put(f"/api/v1/moderation/users/{uuid4()}", headers=headers, json={})
    ).status_code == 404


@pytest.mark.integration
async def test_moderator_queue_capability_does_not_grant_foreign_content_power(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="moderator-owner@example.com",
        handle="moderator-owner",
    )
    async with database.sessions() as session, session.begin():
        moderator = (
            await session.execute(select(User).where(User.email == "moderator-owner@example.com"))
        ).scalar_one()
        moderator.is_site_admin = True
        counts_before = (
            int(await session.scalar(select(func.count()).select_from(Notification)) or 0),
            int(await session.scalar(select(func.count()).select_from(SocialActivity)) or 0),
            int(await session.scalar(select(func.count()).select_from(DiscussionReport)) or 0),
            int(await session.scalar(select(func.count()).select_from(PublicItemComment)) or 0),
            int(await session.scalar(select(func.count()).select_from(BackgroundJob)) or 0),
        )
    await _logout(client, owner_headers)

    author_headers, author_item = await _public_item(
        client,
        database,
        settings,
        email="moderation-author@example.com",
        handle="moderation-author",
    )
    author_collection_id = UUID(str(author_item["collection_id"]))
    root = await client.post(
        _comments_path("moderator-owner", item),
        headers=author_headers,
        json={"body": "Foreign authored comment"},
    )
    assert root.status_code == 201
    comment_id = root.json()["id"]
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="moderator-owner@example.com")
    assert (await client.get("/api/v1/moderation/capabilities")).json() == {
        "can_moderate_community": True
    }

    foreign_collection = await client.get(f"/api/v1/collections/{author_collection_id}")
    assert foreign_collection.status_code == 404
    foreign_edit = await client.patch(
        f"/api/v1/comments/{comment_id}",
        headers=owner_headers,
        json={"body": "Moderator rewrite attempt"},
    )
    assert foreign_edit.status_code == 404
    assert (
        await client.delete(f"/api/v1/comments/{comment_id}", headers=owner_headers)
    ).status_code == 204
    public_comments = await client.get(_comments_path("moderator-owner", item))
    assert public_comments.status_code == 200
    assert public_comments.json()["comments"][0]["body"] == "Foreign authored comment"

    queue = await client.get("/api/v1/moderation/reports")
    assert queue.status_code == 200
    assert queue.json() == {"reports": [], "page": 1, "page_size": 25, "total": 0}
    assert (await client.get(f"/api/v1/shared/{uuid4()}")).status_code == 404
    async with database.sessions() as session:
        moderator = (
            await session.execute(select(User).where(User.email == "moderator-owner@example.com"))
        ).scalar_one()
        profile = (
            await session.execute(
                select(PublicProfile).where(PublicProfile.owner_user_id == moderator.id)
            )
        ).scalar_one()
        assert profile.status == PublicProfileStatus.ACTIVE
        counts_after = (
            int(await session.scalar(select(func.count()).select_from(Notification)) or 0),
            int(await session.scalar(select(func.count()).select_from(SocialActivity)) or 0),
            int(await session.scalar(select(func.count()).select_from(DiscussionReport)) or 0),
            int(await session.scalar(select(func.count()).select_from(PublicItemComment)) or 0),
            int(await session.scalar(select(func.count()).select_from(BackgroundJob)) or 0),
        )
    assert counts_after[0] == counts_before[0] + 1
    assert counts_after[1] == counts_before[1] + 1
    assert counts_after[2] == counts_before[2]
    assert counts_after[3] == counts_before[3] + 1
    assert counts_after[4] == counts_before[4] + 1

    public_profile = await client.get("/api/v1/public-profiles/moderator-owner")
    assert public_profile.status_code == 200
    assert all(
        field not in public_profile.text
        for field in (
            "is_owner_admin",
            "is_site_admin",
            "is_community_moderator",
            "community_moderator",
            "moderation_role",
        )
    )
