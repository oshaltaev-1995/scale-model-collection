"""P6.5 mention creation, edits, notification precedence, and privacy."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import publish_profile
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CommentMention,
    Notification,
    NotificationPreference,
    NotificationType,
    PublicProfile,
    PublicProfileStatus,
)

pytest_plugins = "tests.integration.test_public_collection_views"


async def _three_profiles(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    prefix: str,
) -> tuple[dict[str, object], dict[str, str]]:
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-owner@example.com",
        handle=f"{prefix}-owner",
    )
    await _logout(client, owner_headers)
    author_headers, _ = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-author@example.com",
        handle=f"{prefix}-author",
    )
    await _logout(client, author_headers)
    third_headers, _ = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-third@example.com",
        handle=f"{prefix}-third",
    )
    await _logout(client, third_headers)
    return item, await _login(client, email=f"{prefix}-author@example.com")


@pytest.mark.integration
async def test_mentions_resolve_public_profiles_and_deduplicate_base_recipient(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    item, author_headers = await _three_profiles(
        client, database, settings, prefix="mention-create"
    )
    created = await client.post(
        _comments_path("mention-create-owner", item),
        headers=author_headers,
        json={
            "body": (
                "Hello @Mention-Create-Owner and @mention-create-third. "
                "Again @mention-create-third; self @mention-create-author; "
                "fragment name@example unknown @missing-profile"
            )
        },
    )
    assert created.status_code == 201, created.text
    assert [entry["handle"] for entry in created.json()["mentions"]] == [
        "mention-create-owner",
        "mention-create-third",
        "mention-create-author",
    ]

    third_profile_id = None
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CommentMention)) == 3
        notifications = (await session.execute(select(Notification))).scalars().all()
        assert len(notifications) == 2
        assert {row.notification_type for row in notifications} == {
            NotificationType.ITEM_COMMENT_CREATED,
            NotificationType.MENTION_CREATED,
        }
        owner = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-create-owner")
        )
        third = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-create-third")
        )
        author = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-create-author")
        )
        assert owner is not None and third is not None and author is not None
        third_profile_id = third.id
        by_recipient = {row.recipient_user_id: row.notification_type for row in notifications}
        assert by_recipient[owner.owner_user_id] == NotificationType.ITEM_COMMENT_CREATED
        assert by_recipient[third.owner_user_id] == NotificationType.MENTION_CREATED
        assert author.owner_user_id not in by_recipient
        assert all(row.idempotency_key for row in notifications)

    await _logout(client, author_headers)
    third_headers = await _login(client, email="mention-create-third@example.com")
    inbox = await client.get("/api/v1/notifications")
    inbox_entry = inbox.json()["notifications"][0]
    assert set(inbox_entry) == {
        "kind",
        "id",
        "notification_type",
        "actor",
        "source",
        "created_at",
        "read_at",
        "is_read",
    }
    assert inbox_entry["kind"] == "notification"
    assert inbox_entry["notification_type"] == "mention_created"
    forbidden = (
        "fragment name@example",
        "recipient_user_id",
        "owner_user_id",
        "email",
        "private_notes",
        "seller",
        "valuation",
        "share_token",
        "media",
    )
    assert all(value not in inbox.text.casefold() for value in forbidden)
    assert third_profile_id is not None
    async with database.sessions() as session:
        third = await session.get(PublicProfile, third_profile_id)
        assert third is not None
        third.status = PublicProfileStatus.INACTIVE
        await session.commit()
    assert (await client.get("/api/v1/notifications")).status_code == 403
    public_comment = await member_viewer.get(_comments_path("mention-create-owner", item))
    rendered_handles = [
        entry["handle"] for entry in public_comment.json()["comments"][0]["mentions"]
    ]
    assert "mention-create-third" not in rendered_handles
    async with database.sessions() as session:
        third = await session.get(PublicProfile, third_profile_id)
        assert third is not None
        await session.delete(third)
        await session.commit()
    assert (await client.get("/api/v1/notifications")).status_code == 403
    await publish_profile(client, third_headers)
    deleted_inbox = await client.get("/api/v1/notifications")
    assert deleted_inbox.json()["notifications"][0]["kind"] == "unavailable"


@pytest.mark.integration
async def test_reply_mentions_third_party_without_duplicating_root_author(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    item, author_headers = await _three_profiles(client, database, settings, prefix="mention-reply")
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="mention-reply-owner@example.com")
    root = await client.post(
        _comments_path("mention-reply-owner", item),
        headers=owner_headers,
        json={"body": "Owner root"},
    )
    assert root.status_code == 201
    await _logout(client, owner_headers)
    author_headers = await _login(client, email="mention-reply-author@example.com")
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=author_headers,
        json={"body": "Reply @mention-reply-owner and @mention-reply-third"},
    )
    assert reply.status_code == 201, reply.text
    async with database.sessions() as session:
        notifications = (await session.execute(select(Notification))).scalars().all()
        assert len(notifications) == 2
        assert {row.notification_type for row in notifications} == {
            NotificationType.COMMENT_REPLY_CREATED,
            NotificationType.MENTION_CREATED,
        }
        recipients = [row.recipient_user_id for row in notifications]
        assert len(recipients) == len(set(recipients))


@pytest.mark.integration
async def test_preference_precedence_and_edit_reconciliation_are_prospective(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    item, author_headers = await _three_profiles(client, database, settings, prefix="mention-edit")
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="mention-edit-owner@example.com")
    disabled = await client.put(
        "/api/v1/notification-preferences/item_comment_created",
        headers=owner_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json() == {
        "item_comment_created": False,
        "comment_reply_created": True,
        "mention_created": True,
        "email_delivery_enabled": False,
    }
    await _logout(client, owner_headers)
    author_headers = await _login(client, email="mention-edit-author@example.com")

    created = await client.post(
        _comments_path("mention-edit-owner", item),
        headers=author_headers,
        json={"body": "First @mention-edit-owner"},
    )
    assert created.status_code == 201, created.text
    comment_id = created.json()["id"]
    async with database.sessions() as session:
        notifications = (await session.execute(select(Notification))).scalars().all()
        assert len(notifications) == 1
        assert notifications[0].notification_type == NotificationType.MENTION_CREATED
        original_notification_id = notifications[0].id

    removed = await client.patch(
        f"/api/v1/comments/{comment_id}",
        headers=author_headers,
        json={"body": "Mention removed"},
    )
    assert removed.status_code == 200
    assert removed.json()["mentions"] == []
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="mention-edit-owner@example.com")
    unavailable = await client.get("/api/v1/notifications")
    assert unavailable.status_code == 200
    assert unavailable.json()["notifications"][0]["kind"] == "unavailable"
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 0}

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="mention-edit-author@example.com")
    readded = await client.patch(
        f"/api/v1/comments/{comment_id}",
        headers=author_headers,
        json={"body": "Mention restored @mention-edit-owner"},
    )
    assert readded.status_code == 200
    assert readded.json()["mentions"] == [{"handle": "mention-edit-owner"}]
    async with database.sessions() as session:
        notifications = (await session.execute(select(Notification))).scalars().all()
        assert len(notifications) == 1
        assert notifications[0].id == original_notification_id
        mention = await session.scalar(
            select(CommentMention).where(CommentMention.comment_id == UUID(comment_id))
        )
        assert mention is not None and mention.removed_at is None

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="mention-edit-owner@example.com")
    restored = await client.get("/api/v1/notifications")
    assert restored.json()["notifications"][0]["kind"] == "notification"
    assert restored.json()["notifications"][0]["notification_type"] == "mention_created"


@pytest.mark.integration
async def test_disabled_mention_preference_creates_relation_without_backfill(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    item, author_headers = await _three_profiles(
        client, database, settings, prefix="mention-optout"
    )
    await _logout(client, author_headers)
    third_headers = await _login(client, email="mention-optout-third@example.com")
    disabled = await client.put(
        "/api/v1/notification-preferences/mention_created",
        headers=third_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    await _logout(client, third_headers)
    author_headers = await _login(client, email="mention-optout-author@example.com")
    first = await client.post(
        _comments_path("mention-optout-owner", item),
        headers=author_headers,
        json={"body": "No notification @mention-optout-third"},
    )
    assert first.status_code == 201
    async with database.sessions() as session:
        third = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-optout-third")
        )
        assert third is not None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.recipient_user_id == third.owner_user_id)
            )
            == 0
        )
        assert await session.scalar(select(func.count()).select_from(CommentMention)) == 1

    await _logout(client, author_headers)
    third_headers = await _login(client, email="mention-optout-third@example.com")
    assert (
        await client.put(
            "/api/v1/notification-preferences/mention_created",
            headers=third_headers,
            json={"enabled": True},
        )
    ).status_code == 200
    await _logout(client, third_headers)
    author_headers = await _login(client, email="mention-optout-author@example.com")
    removed = await client.patch(
        f"/api/v1/comments/{first.json()['id']}",
        headers=author_headers,
        json={"body": "Removed"},
    )
    assert removed.status_code == 200
    readded = await client.patch(
        f"/api/v1/comments/{first.json()['id']}",
        headers=author_headers,
        json={"body": "Re-added @mention-optout-third"},
    )
    assert readded.status_code == 200
    second = await client.post(
        _comments_path("mention-optout-owner", item),
        headers=author_headers,
        json={"body": "New event @mention-optout-third"},
    )
    assert second.status_code == 201
    async with database.sessions() as session:
        third = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-optout-third")
        )
        assert third is not None
        notifications = (
            (
                await session.execute(
                    select(Notification).where(
                        Notification.recipient_user_id == third.owner_user_id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(notifications) == 1
        assert notifications[0].source_comment_id == UUID(second.json()["id"])


@pytest.mark.integration
async def test_unknown_inactive_and_over_limit_mentions_fail_without_identity_leak(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    item, author_headers = await _three_profiles(
        client, database, settings, prefix="mention-private"
    )
    async with database.sessions() as session:
        third = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "mention-private-third")
        )
        assert third is not None
        third.status = PublicProfileStatus.INACTIVE
        await session.commit()

    body = "@missing-profile @mention-private-third name@example"
    created = await client.post(
        _comments_path("mention-private-owner", item),
        headers=author_headers,
        json={"body": body},
    )
    assert created.status_code == 201
    assert created.json()["body"] == body
    assert created.json()["mentions"] == []

    too_many = " ".join(f"@unknown-{index}" for index in range(11))
    rejected = await client.post(
        _comments_path("mention-private-owner", item),
        headers=author_headers,
        json={"body": too_many},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "COMMENT_MENTION_LIMIT_EXCEEDED"
    assert "unknown-" not in rejected.text
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CommentMention)) == 0
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1
        assert await session.scalar(select(func.count()).select_from(NotificationPreference)) == 0
