"""P6.2 shallow-thread, editing, lifecycle, and privacy coverage."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import _set_visibility
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    BackgroundJob,
    CollectionItem,
    PublicItemComment,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    SavedPublicContent,
    SocialActivity,
    SocialActivityLike,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


async def _profile_author(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
) -> dict[str, str]:
    headers, _item = await _public_item(
        client,
        database,
        settings,
        email=email,
        handle=handle,
        name=f"{handle} own model",
    )
    return headers


@pytest.mark.integration
async def test_shallow_replies_require_public_identity_and_reject_reply_to_reply(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="thread-target@example.com",
        handle="thread-target",
    )
    path = _comments_path("thread-target", item)
    root = await client.post(path, headers=owner_headers, json={"body": "Root"})
    assert root.status_code == 201
    root_id = root.json()["id"]
    await _logout(client, owner_headers)

    anonymous = await client.post(f"/api/v1/comments/{root_id}/replies", json={"body": "No"})
    assert anonymous.status_code == 401
    no_profile_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="thread-no-profile@example.com",
    )
    no_profile = await client.post(
        f"/api/v1/comments/{root_id}/replies",
        headers=no_profile_headers,
        json={"body": "No public author"},
    )
    assert no_profile.status_code == 403
    assert no_profile.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    await _logout(client, no_profile_headers)

    reply_headers = await _profile_author(
        client,
        database,
        settings,
        email="thread-replier@example.com",
        handle="thread-replier",
    )
    reply = await client.post(
        f"/api/v1/comments/{root_id}/replies",
        headers=reply_headers,
        json={"body": "  Reply\r\n<script>inert</script>  "},
    )
    assert reply.status_code == 201, reply.text
    assert reply.json()["body"] == "Reply\n<script>inert</script>"
    reply_id = reply.json()["id"]
    deep = await client.post(
        f"/api/v1/comments/{reply_id}/replies",
        headers=reply_headers,
        json={"body": "Too deep"},
    )
    assert deep.status_code == 409
    assert deep.json()["detail"]["code"] == "DISCUSSION_REPLY_TARGET_INVALID"

    page = await client.get(path)
    assert page.status_code == 200
    assert page.json()["total"] == 1
    assert page.json()["comment_count"] == 2
    thread = page.json()["comments"][0]
    assert thread["kind"] == "comment"
    assert thread["reply_count"] == 1
    assert thread["has_more_replies"] is False
    assert [entry["id"] for entry in thread["replies"]] == [reply_id]
    replies = await client.get(f"/api/v1/comments/{root_id}/replies")
    assert replies.status_code == 200
    assert replies.json()["total"] == 1
    assert replies.json()["replies"][0]["id"] == reply_id
    assert all(
        forbidden not in replies.text
        for forbidden in ("owner_user_id", "user_id", "email", "private_notes", "seller")
    )


@pytest.mark.integration
async def test_author_edits_root_and_reply_without_reordering_or_foreign_power(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="edit-target@example.com",
        handle="edit-target",
    )
    path = _comments_path("edit-target", item)
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email="edit-author@example.com",
        handle="edit-author",
    )
    first = await client.post(path, headers=author_headers, json={"body": "First"})
    second = await client.post(path, headers=author_headers, json={"body": "Second"})
    reply = await client.post(
        f"/api/v1/comments/{first.json()['id']}/replies",
        headers=author_headers,
        json={"body": "Reply"},
    )
    created_at = first.json()["created_at"]
    edited = await client.patch(
        f"/api/v1/comments/{first.json()['id']}",
        headers=author_headers,
        json={"body": "  Edited root  "},
    )
    assert edited.status_code == 200
    assert edited.json()["body"] == "Edited root"
    assert edited.json()["created_at"] == created_at
    assert edited.json()["edited_at"] is not None
    edited_reply = await client.patch(
        f"/api/v1/comments/{reply.json()['id']}",
        headers=author_headers,
        json={"body": "<img onerror=alert(1)> & edited"},
    )
    assert edited_reply.status_code == 200
    assert edited_reply.json()["body"] == "<img onerror=alert(1)> & edited"
    for body in ("   ", "bad\u0007control", "x" * 2001):
        invalid = await client.patch(
            f"/api/v1/comments/{first.json()['id']}",
            headers=author_headers,
            json={"body": body},
        )
        assert invalid.status_code == 422

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="edit-target@example.com")
    foreign = await client.patch(
        f"/api/v1/comments/{first.json()['id']}",
        headers=owner_headers,
        json={"body": "Owner cannot rewrite"},
    )
    assert foreign.status_code == 404
    ordered = await client.get(path)
    assert [entry["id"] for entry in ordered.json()["comments"]] == [
        first.json()["id"],
        second.json()["id"],
    ]

    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "private",
    )
    await _logout(client, owner_headers)
    author_headers = await _login(client, email="edit-author@example.com")
    private_edit = await client.patch(
        f"/api/v1/comments/{first.json()['id']}",
        headers=author_headers,
        json={"body": "No private side channel"},
    )
    assert private_edit.status_code == 404


@pytest.mark.integration
async def test_root_delete_and_author_lifecycle_use_detail_free_tombstones(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="tombstone-target@example.com",
        handle="tombstone-target",
    )
    path = _comments_path("tombstone-target", item)
    await _logout(client, owner_headers)
    root_headers = await _profile_author(
        client,
        database,
        settings,
        email="tombstone-root@example.com",
        handle="tombstone-root",
    )
    no_reply = await client.post(path, headers=root_headers, json={"body": "No replies"})
    root = await client.post(path, headers=root_headers, json={"body": "Secret former root"})
    await _logout(client, root_headers)
    reply_headers = await _profile_author(
        client,
        database,
        settings,
        email="tombstone-reply@example.com",
        handle="tombstone-reply",
    )
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=reply_headers,
        json={"body": "Foreign reply survives"},
    )
    await _logout(client, reply_headers)
    root_headers = await _login(client, email="tombstone-root@example.com")
    assert (
        await client.request(
            "DELETE", f"/api/v1/comments/{no_reply.json()['id']}", headers=root_headers, json={}
        )
    ).status_code == 204
    assert (
        await client.request(
            "DELETE", f"/api/v1/comments/{root.json()['id']}", headers=root_headers, json={}
        )
    ).status_code == 204
    projection = (await client.get(path)).json()
    assert projection["total"] == 1
    assert projection["comment_count"] == 1
    tombstone = projection["comments"][0]
    assert set(tombstone) == {"kind", "id", "replies", "reply_count", "has_more_replies"}
    assert tombstone["kind"] == "unavailable"
    assert tombstone["id"] == root.json()["id"]
    assert tombstone["replies"][0]["id"] == reply.json()["id"]
    assert "Secret former root" not in str(tombstone)
    assert "tombstone-root" not in str(tombstone)
    cannot_reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=root_headers,
        json={"body": "No reply to tombstone"},
    )
    assert cannot_reply.status_code == 409

    await _logout(client, root_headers)
    reply_headers = await _login(client, email="tombstone-reply@example.com")
    await client.request(
        "DELETE", f"/api/v1/comments/{reply.json()['id']}", headers=reply_headers, json={}
    )
    assert (await client.get(path)).json()["total"] == 0


@pytest.mark.integration
async def test_profile_erasure_preserves_foreign_replies_and_reply_erasure_preserves_thread(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    member_viewer: AsyncClient,
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, item = await _public_item(
        client,
        database,
        settings,
        email="erasure-target@example.com",
        handle="erasure-target",
    )
    path = _comments_path("erasure-target", item)
    await _logout(client, target_headers)
    root_headers = await _profile_author(
        client,
        database,
        settings,
        email="erasure-root@example.com",
        handle="erasure-root",
    )
    root = await client.post(path, headers=root_headers, json={"body": "Root identity removed"})
    await _logout(client, root_headers)
    reply_headers = await _profile_author(
        client,
        database,
        settings,
        email="erasure-reply@example.com",
        handle="erasure-reply",
    )
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=reply_headers,
        json={"body": "Reply remains"},
    )
    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-root")
        )
        assert root_profile is not None
        root_profile.status = PublicProfileStatus.INACTIVE
    inactive_root = (await member_viewer.get(path)).json()["comments"][0]
    assert inactive_root["kind"] == "unavailable"
    assert "Root identity removed" not in str(inactive_root)
    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-root")
        )
        reply_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-reply")
        )
        assert root_profile is not None and reply_profile is not None
        root_profile.status = PublicProfileStatus.ACTIVE
        reply_profile.status = PublicProfileStatus.INACTIVE
    hidden_reply = (await member_viewer.get(path)).json()["comments"][0]
    assert hidden_reply["kind"] == "comment"
    assert hidden_reply["reply_count"] == 0
    async with database.sessions.begin() as session:
        reply_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-reply")
        )
        root_user = await session.scalar(
            select(User).where(User.email == "erasure-root@example.com")
        )
        assert reply_profile is not None and root_user is not None
        reply_profile.status = PublicProfileStatus.ACTIVE
        root_user.status = UserStatus.DISABLED
    disabled_root = (await member_viewer.get(path)).json()["comments"][0]
    assert disabled_root["kind"] == "unavailable"
    async with database.sessions.begin() as session:
        root_user = await session.scalar(
            select(User).where(User.email == "erasure-root@example.com")
        )
        assert root_user is not None
        root_user.status = UserStatus.ACTIVE
    restored_root = (await member_viewer.get(path)).json()["comments"][0]
    assert restored_root["kind"] == "comment"
    assert restored_root["replies"][0]["body"] == "Reply remains"
    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-root")
        )
        assert root_profile is not None
        await session.delete(root_profile)
    erased_root = (await member_viewer.get(path)).json()["comments"][0]
    assert erased_root["kind"] == "unavailable"
    assert erased_root["replies"][0]["body"] == "Reply remains"
    async with database.sessions() as session:
        stored_root = await session.get(PublicItemComment, UUID(root.json()["id"]))
        stored_reply = await session.get(PublicItemComment, UUID(reply.json()["id"]))
        assert stored_root is not None and stored_root.author_public_profile_id is None
        assert stored_reply is not None

    async with database.sessions.begin() as session:
        reply_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "erasure-reply")
        )
        assert reply_profile is not None
        await session.delete(reply_profile)
    assert (await member_viewer.get(path)).json()["total"] == 0
    async with database.sessions() as session:
        assert await session.get(PublicItemComment, UUID(root.json()["id"])) is not None
        assert await session.get(PublicItemComment, UUID(reply.json()["id"])) is not None


@pytest.mark.integration
async def test_target_lifecycle_hides_whole_thread_then_restores_and_delete_stays_available(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="privacy-thread-target@example.com",
        handle="privacy-thread-target",
    )
    path = _comments_path("privacy-thread-target", item)
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email="privacy-thread-author@example.com",
        handle="privacy-thread-author",
    )
    root = await client.post(path, headers=author_headers, json={"body": "Privacy root"})
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=author_headers,
        json={"body": "Privacy reply"},
    )
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="privacy-thread-target@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "private",
    )
    assert (await client.get(path)).status_code == 404
    assert (await client.get(f"/api/v1/comments/{root.json()['id']}/replies")).status_code == 404
    await _logout(client, owner_headers)
    author_headers = await _login(client, email="privacy-thread-author@example.com")
    denied_reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=author_headers,
        json={"body": "No private reply"},
    )
    assert denied_reply.status_code == 404
    denied_edit = await client.patch(
        f"/api/v1/comments/{root.json()['id']}",
        headers=author_headers,
        json={"body": "No private edit"},
    )
    assert denied_edit.status_code == 404
    own_delete = await client.request(
        "DELETE", f"/api/v1/comments/{reply.json()['id']}", headers=author_headers, json={}
    )
    assert own_delete.status_code == 204

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="privacy-thread-target@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "public",
    )
    restored = await client.get(path)
    assert restored.status_code == 200
    assert restored.json()["comment_count"] == 1
    assert restored.json()["comments"][0]["id"] == root.json()["id"]
    async with database.sessions.begin() as session:
        stored = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored is not None
        stored.lifecycle_status = "sold"
        stored.archived_at = utcnow()
    assert (await client.get(path)).status_code == 404
    async with database.sessions.begin() as session:
        stored = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored is not None
        stored.deleted_at = utcnow()
        stored.purge_after = utcnow() + timedelta(days=30)
    assert (await client.get(path)).status_code == 404


@pytest.mark.integration
async def test_root_and_reply_pagination_are_bounded_previewed_and_socially_inert(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, item = await _public_item(
        client,
        database,
        settings,
        email="paging-thread@example.com",
        handle="paging-thread",
    )
    path = _comments_path("paging-thread", item)
    async with database.sessions() as session:
        before = {
            model: int((await session.scalar(select(func.count()).select_from(model))) or 0)
            for model in (
                BackgroundJob,
                PublicProfileFollow,
                SocialActivity,
                SocialActivityLike,
                SavedPublicContent,
            )
        }
    roots = [
        (await client.post(path, headers=headers, json={"body": f"Root {index}"})).json()
        for index in range(3)
    ]
    replies = [
        (
            await client.post(
                f"/api/v1/comments/{roots[0]['id']}/replies",
                headers=headers,
                json={"body": f"Reply {index}"},
            )
        ).json()
        for index in range(5)
    ]
    first_roots = (await client.get(path, params={"page": 1, "page_size": 2})).json()
    second_roots = (await client.get(path, params={"page": 2, "page_size": 2})).json()
    assert first_roots["total"] == second_roots["total"] == 3
    assert [entry["id"] for entry in first_roots["comments"]] == [
        roots[0]["id"],
        roots[1]["id"],
    ]
    assert [entry["id"] for entry in second_roots["comments"]] == [roots[2]["id"]]
    thread = first_roots["comments"][0]
    assert thread["reply_count"] == 5
    assert len(thread["replies"]) == 3
    assert thread["has_more_replies"] is True
    first_replies = (
        await client.get(
            f"/api/v1/comments/{roots[0]['id']}/replies",
            params={"page": 1, "page_size": 2},
        )
    ).json()
    second_replies = (
        await client.get(
            f"/api/v1/comments/{roots[0]['id']}/replies",
            params={"page": 2, "page_size": 2},
        )
    ).json()
    assert [entry["id"] for entry in first_replies["replies"]] == [
        replies[0]["id"],
        replies[1]["id"],
    ]
    assert [entry["id"] for entry in second_replies["replies"]] == [
        replies[2]["id"],
        replies[3]["id"],
    ]
    assert len({entry["id"] for entry in first_replies["replies"] + second_replies["replies"]}) == 4
    async with database.sessions() as session:
        for model, count_before in before.items():
            assert await session.scalar(select(func.count()).select_from(model)) == count_before
