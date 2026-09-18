"""P6.4 private notification preferences and prospective emission policy."""

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import Notification, NotificationPreference

pytest_plugins = "tests.integration.test_public_collection_views"

PREFERENCES = "/api/v1/notification-preferences"


@pytest.mark.integration
async def test_defaults_require_only_an_authenticated_user_and_create_no_rows(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    assert (await client.get(PREFERENCES)).status_code == 401

    headers = await _register_verify_login(
        client,
        database,
        settings,
        email="preference-no-profile@example.com",
    )
    response = await client.get(PREFERENCES)
    assert response.status_code == 200
    assert response.json() == {
        "item_comment_created": True,
        "comment_reply_created": True,
        "mention_created": True,
        "email_delivery_enabled": False,
    }
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(NotificationPreference)) == 0

    missing_csrf = await client.put(
        f"{PREFERENCES}/item_comment_created",
        json={"enabled": False},
    )
    assert missing_csrf.status_code == 403
    invalid_type = await client.put(
        f"{PREFERENCES}/follow_created",
        headers=headers,
        json={"enabled": False},
    )
    assert invalid_type.status_code == 422
    invalid_boolean = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=headers,
        json={"enabled": "false"},
    )
    assert invalid_boolean.status_code == 422
    spoofed_owner = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=headers,
        json={"enabled": False, "user_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert spoofed_owner.status_code == 422


@pytest.mark.integration
async def test_supported_preferences_are_independent_idempotent_and_owner_scoped(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    first_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="preference-first@example.com",
    )

    disabled_comments = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=first_headers,
        json={"enabled": False},
    )
    assert disabled_comments.status_code == 200
    assert disabled_comments.json() == {
        "item_comment_created": False,
        "comment_reply_created": True,
        "mention_created": True,
        "email_delivery_enabled": False,
    }
    repeated = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=first_headers,
        json={"enabled": False},
    )
    assert repeated.status_code == 200
    disabled_both = await client.put(
        f"{PREFERENCES}/comment_reply_created",
        headers=first_headers,
        json={"enabled": False},
    )
    assert disabled_both.json() == {
        "item_comment_created": False,
        "comment_reply_created": False,
        "mention_created": True,
        "email_delivery_enabled": False,
    }

    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(NotificationPreference)) == 2

    await _logout(client, first_headers)
    second_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="preference-second@example.com",
    )
    assert (await client.get(PREFERENCES)).json() == {
        "item_comment_created": True,
        "comment_reply_created": True,
        "mention_created": True,
        "email_delivery_enabled": False,
    }
    enabled_comments = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=second_headers,
        json={"enabled": True},
    )
    assert enabled_comments.status_code == 200
    await _logout(client, second_headers)
    await _login(client, email="preference-first@example.com")
    assert (await client.get(PREFERENCES)).json() == disabled_both.json()


@pytest.mark.integration
async def test_comment_preference_is_prospective_without_history_or_backfill_changes(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="preference-owner@example.com",
        handle="preference-owner",
    )
    await _logout(client, owner_headers)
    author_headers, _author_item = await _public_item(
        client,
        database,
        settings,
        email="preference-author@example.com",
        handle="preference-author",
    )
    path = _comments_path("preference-owner", item)
    first = await client.post(path, headers=author_headers, json={"body": "First root"})
    assert first.status_code == 201

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="preference-owner@example.com")
    before = await client.get("/api/v1/notifications")
    assert before.json()["total"] == 1
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}
    disabled = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=owner_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert (await client.get("/api/v1/notifications")).json()["total"] == 1
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="preference-author@example.com")
    while_disabled = await client.post(
        path,
        headers=author_headers,
        json={"body": "Created while recipient opted out"},
    )
    assert while_disabled.status_code == 201
    assert "notif" not in while_disabled.text.casefold()

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="preference-owner@example.com")
    assert (await client.get("/api/v1/notifications")).json()["total"] == 1
    enabled = await client.put(
        f"{PREFERENCES}/item_comment_created",
        headers=owner_headers,
        json={"enabled": True},
    )
    assert enabled.status_code == 200
    assert (await client.get("/api/v1/notifications")).json()["total"] == 1

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="preference-author@example.com")
    after_reenable = await client.post(
        path,
        headers=author_headers,
        json={"body": "First event after re-enable"},
    )
    assert after_reenable.status_code == 201
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 2


@pytest.mark.integration
async def test_reply_preference_suppresses_only_future_reply_notifications(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="reply-preference-owner@example.com",
        handle="reply-preference-owner",
    )
    await _logout(client, owner_headers)
    author_headers, _author_item = await _public_item(
        client,
        database,
        settings,
        email="reply-preference-author@example.com",
        handle="reply-preference-author",
    )
    root = await client.post(
        _comments_path("reply-preference-owner", item),
        headers=author_headers,
        json={"body": "Root awaiting a reply"},
    )
    assert root.status_code == 201
    disabled = await client.put(
        f"{PREFERENCES}/comment_reply_created",
        headers=author_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="reply-preference-owner@example.com")
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=owner_headers,
        json={"body": "Reply still succeeds"},
    )
    assert reply.status_code == 201

    await _logout(client, owner_headers)
    await _login(client, email="reply-preference-author@example.com")
    assert (await client.get("/api/v1/notifications")).json()["total"] == 0
    async with database.sessions() as session:
        stored_types = (
            (await session.execute(select(Notification.notification_type))).scalars().all()
        )
        assert stored_types == ["item_comment_created"]
