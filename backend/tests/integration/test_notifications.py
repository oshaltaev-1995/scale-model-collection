"""P6.3 notification emission, privacy, lifecycle, and owner isolation."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_saved_content import _login

from scale_model_collection import comments as comment_service
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CollectionItem,
    Notification,
    NotificationType,
    PublicItemComment,
    PublicProfile,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.notifications import emit_item_comment_created
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


async def _foreign_root_notification(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    prefix: str,
) -> tuple[dict[str, str], dict[str, str], dict[str, object], dict[str, object]]:
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-owner@example.com",
        handle=f"{prefix}-owner",
    )
    await _logout(client, owner_headers)
    author_headers, _own_item = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-author@example.com",
        handle=f"{prefix}-author",
    )
    created = await client.post(
        _comments_path(f"{prefix}-owner", item),
        headers=author_headers,
        json={"body": f"{prefix} root body must not enter the inbox"},
    )
    assert created.status_code == 201, created.text
    return owner_headers, author_headers, item, created.json()


@pytest.mark.integration
async def test_root_and_reply_emission_is_narrow_self_suppressed_and_idempotent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _owner_headers, author_headers, item, root = await _foreign_root_notification(
        client, database, settings, prefix="notify"
    )
    async with database.sessions() as session:
        rows = (await session.execute(select(Notification))).scalars().all()
        assert len(rows) == 1
        first = rows[0]
        assert first.notification_type == NotificationType.ITEM_COMMENT_CREATED
        assert first.read_at is None
        stored_root = await session.get(PublicItemComment, UUID(str(root["id"])))
        actor = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "notify-author")
        )
        assert stored_root is not None and actor is not None
        await emit_item_comment_created(
            session,
            actor=actor,
            source_comment=stored_root,
        )
        await session.commit()
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1

    edited = await client.patch(
        f"/api/v1/comments/{root['id']}",
        headers=author_headers,
        json={"body": "Edited without another notification"},
    )
    assert edited.status_code == 200
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="notify-owner@example.com")
    reply = await client.post(
        f"/api/v1/comments/{root['id']}/replies",
        headers=owner_headers,
        json={"body": "Reply from the Item owner to the root author"},
    )
    assert reply.status_code == 201, reply.text

    async with database.sessions() as session:
        rows = (
            (await session.execute(select(Notification).order_by(Notification.created_at)))
            .scalars()
            .all()
        )
        assert len(rows) == 2
        assert {row.notification_type for row in rows} == {
            NotificationType.ITEM_COMMENT_CREATED,
            NotificationType.COMMENT_REPLY_CREATED,
        }
        owner = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "notify-owner")
        )
        assert owner is not None
        owner_user_id = owner.owner_user_id
        assert sum(row.recipient_user_id == owner_user_id for row in rows) == 1

    own_root = await client.post(
        _comments_path("notify-owner", item),
        headers=owner_headers,
        json={"body": "Owner root"},
    )
    assert own_root.status_code == 201
    own_reply = await client.post(
        f"/api/v1/comments/{own_root.json()['id']}/replies",
        headers=owner_headers,
        json={"body": "Owner replies to own root"},
    )
    assert own_reply.status_code == 201
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 2


@pytest.mark.integration
async def test_inbox_projection_read_state_and_tenant_isolation(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _owner_headers, author_headers, item, root = await _foreign_root_notification(
        client, database, settings, prefix="inbox"
    )
    assert (await client.get("/api/v1/notifications")).status_code == 200
    assert (await client.get("/api/v1/notifications")).json()["total"] == 0
    await _logout(client, author_headers)
    assert (await client.get("/api/v1/notifications")).status_code == 401
    owner_headers = await _login(client, email="inbox-owner@example.com")

    inbox = await client.get("/api/v1/notifications", params={"page": 1, "page_size": 20})
    assert inbox.status_code == 200
    payload = inbox.json()
    assert payload["total"] == 1
    entry = payload["notifications"][0]
    assert set(entry) == {
        "kind",
        "id",
        "notification_type",
        "actor",
        "source",
        "created_at",
        "read_at",
        "is_read",
    }
    assert entry["kind"] == "notification"
    assert entry["notification_type"] == "item_comment_created"
    assert entry["actor"] == {
        "handle": "inbox-author",
        "display_name": "Collector inbox-author",
    }
    assert entry["source"] == {
        "item_name": "Discussion model",
        "post_id": None,
        "route": f"/u/inbox-owner/items/{item['id']}",
    }
    forbidden = (
        "root body must not enter the inbox",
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
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}

    no_csrf = await client.put(f"/api/v1/notifications/{entry['id']}/read", json={})
    assert no_csrf.status_code == 403
    first_read = await client.put(
        f"/api/v1/notifications/{entry['id']}/read", headers=owner_headers, json={}
    )
    second_read = await client.put(
        f"/api/v1/notifications/{entry['id']}/read", headers=owner_headers, json={}
    )
    assert first_read.status_code == second_read.status_code == 200
    assert first_read.json()["read_at"] == second_read.json()["read_at"]
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 0}

    await _logout(client, owner_headers)
    foreign_headers = await _login(client, email="inbox-author@example.com")
    foreign = await client.put(
        f"/api/v1/notifications/{entry['id']}/read", headers=foreign_headers, json={}
    )
    assert foreign.status_code == 404
    assert foreign.json()["detail"]["code"] == "NOTIFICATION_NOT_FOUND"
    assert root["body"] == "inbox root body must not enter the inbox"


@pytest.mark.integration
async def test_incomplete_location_consent_suppresses_legacy_notification_projection(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _owner_headers, author_headers, _item, _root = await _foreign_root_notification(
        client, database, settings, prefix="consent-notify"
    )
    async with database.sessions.begin() as session:
        actor = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "consent-notify-author")
        )
        item_owner = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "consent-notify-owner")
        )
        assert actor is not None and item_owner is not None
        actor.location = "Helsinki"
        item_owner.location = "Helsinki"
        actor_owner_id = actor.owner_user_id
        item_owner_id = item_owner.owner_user_id
        for owner_id in (actor_owner_id, item_owner_id):
            session.add(
                PublicProfilePublicationConsent(
                    user_id=owner_id,
                    document_version="2026-10-17",
                    fields_json=["display_name", "handle", "location"],
                    action="grant",
                )
            )

    await _logout(client, author_headers)
    await _login(client, email="consent-notify-owner@example.com")

    async def assert_projection(*, kind: str, unread_count: int) -> None:
        inbox = await client.get("/api/v1/notifications")
        assert inbox.status_code == 200
        notification = inbox.json()["notifications"][0]
        assert notification["kind"] == kind
        if kind == "unavailable":
            assert set(notification) == {"kind", "id", "created_at", "read_at", "is_read"}
            assert "consent-notify-author" not in inbox.text
            assert "consent-notify-owner" not in inbox.text
            assert "Helsinki" not in inbox.text
            assert "Discussion model" not in inbox.text
        count = await client.get("/api/v1/notifications/unread-count")
        assert count.json() == {"unread_count": unread_count}

    await assert_projection(kind="notification", unread_count=1)
    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=actor_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    await assert_projection(kind="unavailable", unread_count=0)

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=actor_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    await assert_projection(kind="notification", unread_count=1)

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=item_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    assert (await client.get("/api/v1/notifications")).status_code == 403
    assert (await client.get("/api/v1/notifications/unread-count")).status_code == 403

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=item_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    await assert_projection(kind="notification", unread_count=1)
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1


@pytest.mark.integration
async def test_lifecycle_unavailable_projection_excludes_unread_and_restores_state(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _owner_headers, author_headers, item, root = await _foreign_root_notification(
        client, database, settings, prefix="lifecycle-notify"
    )
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="lifecycle-notify-owner@example.com")

    async def assert_state(kind: str, unread: int) -> dict[str, object]:
        response = await client.get("/api/v1/notifications")
        assert response.status_code == 200
        notification = response.json()["notifications"][0]
        assert notification["kind"] == kind
        count = await client.get("/api/v1/notifications/unread-count")
        assert count.json()["unread_count"] == unread
        return notification

    available = await assert_state("notification", 1)
    async with database.sessions() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.visibility = "private"
        await session.commit()
    unavailable = await assert_state("unavailable", 0)
    assert set(unavailable) == {"kind", "id", "created_at", "read_at", "is_read"}
    assert unavailable["id"] == available["id"]
    assert unavailable["read_at"] is None

    mark_all = await client.put("/api/v1/notifications/read-all", headers=owner_headers, json={})
    assert mark_all.status_code == 200
    assert mark_all.json() == {"marked_read": 0, "unread_count": 0}
    async with database.sessions() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.visibility = "public"
        await session.commit()
    restored = await assert_state("notification", 1)
    assert restored["read_at"] is None

    async with database.sessions() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.lifecycle_status = "sold"
        stored_item.archived_at = utcnow()
        await session.commit()
    await assert_state("unavailable", 0)
    async with database.sessions() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = utcnow()
        stored_item.purge_after = utcnow() + timedelta(days=30)
        await session.commit()
    await assert_state("unavailable", 0)
    async with database.sessions() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = None
        stored_item.purge_after = None
        stored_item.archived_at = None
        stored_item.lifecycle_status = "owned"
        await session.commit()
    await assert_state("notification", 1)

    async with database.sessions() as session:
        actor = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.normalized_handle == "lifecycle-notify-author"
            )
        )
        assert actor is not None
        actor.status = PublicProfileStatus.INACTIVE
        await session.commit()
    await assert_state("unavailable", 0)
    async with database.sessions() as session:
        actor = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.normalized_handle == "lifecycle-notify-author"
            )
        )
        assert actor is not None
        actor.status = PublicProfileStatus.ACTIVE
        await session.commit()
    await assert_state("notification", 1)

    async with database.sessions() as session:
        actor = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.normalized_handle == "lifecycle-notify-author"
            )
        )
        assert actor is not None
        actor_user = await session.get(User, actor.owner_user_id)
        assert actor_user is not None
        actor_user.status = UserStatus.DISABLED
        await session.commit()
    await assert_state("unavailable", 0)
    async with database.sessions() as session:
        actor = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.normalized_handle == "lifecycle-notify-author"
            )
        )
        assert actor is not None
        actor_user = await session.get(User, actor.owner_user_id)
        assert actor_user is not None
        actor_user.status = UserStatus.ACTIVE
        await session.commit()
    await assert_state("notification", 1)

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="lifecycle-notify-author@example.com")
    deleted = await client.request(
        "DELETE", f"/api/v1/comments/{root['id']}", headers=author_headers, json={}
    )
    assert deleted.status_code == 204
    await _logout(client, author_headers)
    await _login(client, email="lifecycle-notify-owner@example.com")
    await assert_state("unavailable", 0)
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1
        actor = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.normalized_handle == "lifecycle-notify-author"
            )
        )
        assert actor is not None
        await session.delete(actor)
        await session.commit()
        notification = await session.scalar(select(Notification))
        assert notification is not None
        assert notification.actor_public_profile_id is None


@pytest.mark.integration
async def test_notification_pagination_and_mark_all_are_recipient_scoped(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, _database, settings, _storage = public_views_context
    _owner_headers, author_headers, item, first_root = await _foreign_root_notification(
        client, _database, settings, prefix="paging-notify"
    )
    second_root = await client.post(
        _comments_path("paging-notify-owner", item),
        headers=author_headers,
        json={"body": "Second root"},
    )
    assert second_root.status_code == 201
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="paging-notify-owner@example.com")
    reply = await client.post(
        f"/api/v1/comments/{first_root['id']}/replies",
        headers=owner_headers,
        json={"body": "Reply creates an author-owned notification"},
    )
    assert reply.status_code == 201

    first_page = await client.get("/api/v1/notifications", params={"page": 1, "page_size": 1})
    second_page = await client.get("/api/v1/notifications", params={"page": 2, "page_size": 1})
    assert first_page.status_code == second_page.status_code == 200
    assert first_page.json()["total"] == second_page.json()["total"] == 2
    newest = first_page.json()["notifications"][0]
    older = second_page.json()["notifications"][0]
    assert newest["id"] != older["id"]
    assert newest["created_at"] >= older["created_at"]

    mark_all = await client.put("/api/v1/notifications/read-all", headers=owner_headers, json={})
    assert mark_all.status_code == 200
    assert mark_all.json() == {"marked_read": 2, "unread_count": 0}
    await _logout(client, owner_headers)
    await _login(client, email="paging-notify-author@example.com")
    assert (await client.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}


@pytest.mark.integration
async def test_notification_failure_rolls_back_comment_transaction(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="rollback-owner@example.com",
        handle="rollback-owner",
    )
    await _logout(client, owner_headers)
    author_headers, _own_item = await _public_item(
        client,
        database,
        settings,
        email="rollback-author@example.com",
        handle="rollback-author",
    )

    async def fail_emission(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("injected notification failure")

    monkeypatch.setattr(comment_service, "emit_item_comment_created", fail_emission)
    with pytest.raises(RuntimeError, match="injected notification failure"):
        await client.post(
            _comments_path("rollback-owner", item),
            headers=author_headers,
            json={"body": "Must roll back"},
        )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(PublicItemComment)) == 0
        assert await session.scalar(select(func.count()).select_from(Notification)) == 0
