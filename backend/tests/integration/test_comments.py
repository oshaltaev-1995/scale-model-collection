"""P6.1 public Item discussion authorization, lifecycle, and privacy tests."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import publish_profile, sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
    _set_visibility,
)
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import PUBLIC_PROFILE_CONSENT_VERSION
from scale_model_collection.models import (
    BackgroundJob,
    CollectionItem,
    PublicItemComment,
    PublicProfile,
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    SavedPublicContent,
    ShareLink,
    SocialActivity,
    SocialActivityLike,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


async def _public_item(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
    name: str = "Discussion model",
) -> tuple[dict[str, str], dict[str, object]]:
    headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email=email,
        handle=handle,
    )
    item = await _create_item(client, headers, str(collection["id"]), name=name)
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}", "public")
    return headers, item


def _comments_path(handle: str, item: dict[str, object]) -> str:
    return f"/api/v1/public-profiles/{handle}/items/{item['id']}/comments"


@pytest.mark.integration
async def test_aliased_reply_projection_rechecks_current_optional_field_consent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="reply-consent-owner@example.com",
        handle="reply-consent-owner",
    )
    path = _comments_path("reply-consent-owner", item)
    root = await client.post(path, headers=owner_headers, json={"body": "Root comment"})
    assert root.status_code == 201, root.text
    await _logout(client, owner_headers)
    reply_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="reply-consent-author@example.com",
        handle="reply-consent-author",
    )
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=reply_headers,
        json={"body": "Consent-bound reply"},
    )
    assert reply.status_code == 201, reply.text
    await _logout(client, reply_headers)
    await _login(client, email="reply-consent-owner@example.com")

    replies_path = f"/api/v1/comments/{root.json()['id']}/replies"
    visible = await client.get(replies_path)
    assert visible.status_code == 200
    assert visible.json()["total"] == 1
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "reply-consent-author")
        )
        assert profile is not None
        profile.location = "Helsinki"
    hidden = await client.get(replies_path)
    assert hidden.status_code == 200
    assert hidden.json()["total"] == 0
    assert "Consent-bound reply" not in hidden.text

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "reply-consent-author")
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
    restored = await client.get(replies_path)
    assert restored.status_code == 200
    assert restored.json()["total"] == 1
    assert restored.json()["replies"][0]["body"] == "Consent-bound reply"


@pytest.mark.integration
async def test_public_item_comments_are_flat_bounded_and_member_only(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="comment-owner@example.com",
        handle="comment-owner",
    )
    path = _comments_path("comment-owner", item)
    first = await client.post(
        path,
        headers=owner_headers,
        json={"body": "  First line\r\n<script>alert('x')</script> & text  "},
    )
    assert first.status_code == 201, first.text
    assert first.json()["body"] == "First line\n<script>alert('x')</script> & text"
    assert set(first.json()) == {
        "kind",
        "id",
        "author",
        "body",
        "created_at",
        "edited_at",
        "mentions",
    }
    assert first.json()["mentions"] == []
    assert first.json()["kind"] == "comment"
    assert first.json()["edited_at"] is None
    assert set(first.json()["author"]) == {"handle", "display_name"}
    assert first.json()["author"]["handle"] == "comment-owner"
    second = await client.post(path, headers=owner_headers, json={"body": "Second comment"})
    assert second.status_code == 201

    await _logout(client, owner_headers)
    assert (await client.get(path)).status_code == 401
    reader = await sign_in_member(client, database, settings, email="thread-reader@example.com")
    visible = await client.get(path)
    assert visible.status_code == 200
    assert visible.json()["total"] == 2
    first_page = await client.get(path, params={"page": 1, "page_size": 1})
    second_page = await client.get(path, params={"page": 2, "page_size": 1})
    assert first_page.status_code == second_page.status_code == 200
    paged_ids = {
        first_page.json()["comments"][0]["id"],
        second_page.json()["comments"][0]["id"],
    }
    assert paged_ids == {first.json()["id"], second.json()["id"]}
    forbidden = (
        "comment-owner@example.com",
        "owner_user_id",
        "user_id",
        "private_notes",
        "purchase_price",
        "seller",
        "share_token",
    )
    assert all(value not in visible.text for value in forbidden)

    await _logout(client, reader)
    no_profile_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="comment-no-profile@example.com",
    )
    no_profile = await client.post(path, headers=no_profile_headers, json={"body": "Hello"})
    assert no_profile.status_code == 403
    assert no_profile.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(PublicItemComment)) == 2

    await publish_profile(client, no_profile_headers)
    invalid_bodies = ["   ", "control\u0007character", "x" * 2001]
    for body in invalid_bodies:
        invalid = await client.post(path, headers=no_profile_headers, json={"body": body})
        assert invalid.status_code == 422


@pytest.mark.integration
async def test_comment_target_and_author_lifecycle_fail_closed_and_restore_without_rewrite(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, item = await _public_item(
        client,
        database,
        settings,
        email="discussion-target@example.com",
        handle="discussion-target",
    )
    path = _comments_path("discussion-target", item)
    await _logout(client, target_headers)
    author_headers, _author_collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="discussion-author@example.com",
        handle="discussion-author",
    )
    created = await client.post(path, headers=author_headers, json={"body": "Lifecycle comment"})
    assert created.status_code == 201
    comment_id = created.json()["id"]

    await _logout(client, author_headers)
    target_headers = await _login(client, email="discussion-target@example.com")
    await _set_visibility(
        client,
        target_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "private",
    )
    assert (await member_viewer.get(path)).status_code == 404
    assert (
        await client.post(path, headers=target_headers, json={"body": "Hidden"})
    ).status_code == 404
    await _set_visibility(
        client,
        target_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "public",
    )
    assert (await member_viewer.get(path)).json()["comments"][0]["id"] == comment_id

    async with database.sessions.begin() as session:
        target_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "discussion-target")
        )
        assert target_profile is not None
        target_profile.status = PublicProfileStatus.INACTIVE
    assert (await member_viewer.get(path)).status_code == 404
    async with database.sessions.begin() as session:
        target_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "discussion-target")
        )
        assert target_profile is not None
        target_profile.status = PublicProfileStatus.ACTIVE
        target = await session.scalar(
            select(User).where(User.email == "discussion-target@example.com")
        )
        assert target is not None
        target.status = UserStatus.DISABLED
    assert (await member_viewer.get(path)).status_code == 404
    async with database.sessions.begin() as session:
        target = await session.scalar(
            select(User).where(User.email == "discussion-target@example.com")
        )
        assert target is not None
        target.status = UserStatus.ACTIVE
        author_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "discussion-author")
        )
        assert author_profile is not None
        author_profile.status = PublicProfileStatus.INACTIVE
    hidden_author = await member_viewer.get(path)
    assert hidden_author.status_code == 200
    assert hidden_author.json()["total"] == 0
    assert "Lifecycle comment" not in hidden_author.text
    await _logout(client, target_headers)
    author_headers = await _login(client, email="discussion-author@example.com")
    inactive_author_post = await client.post(
        path,
        headers=author_headers,
        json={"body": "Should remain private"},
    )
    assert inactive_author_post.status_code == 403
    async with database.sessions.begin() as session:
        author_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "discussion-author")
        )
        assert author_profile is not None
        author_profile.status = PublicProfileStatus.ACTIVE
        author = await session.scalar(
            select(User).where(User.email == "discussion-author@example.com")
        )
        assert author is not None
        author.status = UserStatus.DISABLED
    assert (await member_viewer.get(path)).json()["total"] == 0
    disabled_author_post = await client.post(
        path,
        headers=author_headers,
        json={"body": "Disabled author"},
    )
    assert disabled_author_post.status_code == 401
    async with database.sessions.begin() as session:
        author = await session.scalar(
            select(User).where(User.email == "discussion-author@example.com")
        )
        assert author is not None
        author.status = UserStatus.ACTIVE
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.lifecycle_status = "sold"
        stored_item.archived_at = utcnow()
    assert (await member_viewer.get(path)).status_code == 404
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = utcnow()
        stored_item.purge_after = utcnow() + timedelta(days=30)
    assert (await member_viewer.get(path)).status_code == 404


@pytest.mark.integration
async def test_only_author_can_delete_idempotently_and_comments_emit_no_social_or_worker_state(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="delete-target@example.com",
        handle="delete-target",
    )
    path = _comments_path("delete-target", item)
    await _logout(client, owner_headers)
    author_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="delete-author@example.com",
        handle="delete-author",
    )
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
    created = await client.post(path, headers=author_headers, json={"body": "Delete me"})
    assert created.status_code == 201
    comment_id = created.json()["id"]

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="delete-target@example.com")
    foreign_delete = await client.request(
        "DELETE", f"/api/v1/comments/{comment_id}", headers=owner_headers, json={}
    )
    assert foreign_delete.status_code == 204
    assert (await client.get(path)).json()["total"] == 1

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="delete-author@example.com")
    first = await client.request(
        "DELETE", f"/api/v1/comments/{comment_id}", headers=author_headers, json={}
    )
    repeated = await client.request(
        "DELETE", f"/api/v1/comments/{comment_id}", headers=author_headers, json={}
    )
    assert first.status_code == repeated.status_code == 204
    assert (await client.get(path)).json()["total"] == 0
    async with database.sessions() as session:
        stored = await session.get(PublicItemComment, UUID(comment_id))
        assert stored is not None and stored.deleted_at is not None
        for model, count_before in before.items():
            assert await session.scalar(select(func.count()).select_from(model)) == count_before


@pytest.mark.integration
async def test_private_share_only_item_has_no_discussion_or_comment_side_channel(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="share-comment-target@example.com",
        handle="share-comment-target",
    )
    private_item = await _create_item(
        client,
        owner_headers,
        str(collection["id"]),
        name="Share-only discussion target",
    )
    share = await client.post(
        f"/api/v1/share-links/items/{private_item['id']}",
        headers=owner_headers,
    )
    assert share.status_code == 201
    path = _comments_path("share-comment-target", private_item)
    assert (await client.get(path)).status_code == 404
    assert (
        await client.post(path, headers=owner_headers, json={"body": "No leak"})
    ).status_code == 404
    assert "/comments" not in share.text
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(PublicItemComment)) == 0
        assert await session.scalar(select(func.count()).select_from(ShareLink)) == 1


@pytest.mark.integration
async def test_reportability_follows_each_author_without_disclosing_admin_roles(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    email = "owner-reports@example.com"
    handle = "owner-reports"
    owner, item = await _public_item(client, database, settings, email=email, handle=handle)
    path = _comments_path(handle, item)
    root = await client.post(path, headers=owner, json={"body": "About this model"})
    assert root.status_code == 201
    replies_path = f"/api/v1/comments/{root.json()['id']}/replies"
    reply = await client.post(replies_path, headers=owner, json={"body": "The scale is 1:43"})
    assert reply.status_code == 201
    await _logout(client, owner)

    async def set_owner_status(protected: bool) -> None:
        async with database.sessions.begin() as session:
            user = (await session.scalars(select(User).where(User.email == email))).one()
            user.is_site_admin = True
            user.is_owner_admin = protected

    async def read_responses(*, protected: bool = False) -> list[dict[str, Any]]:
        responses = []
        for url in (
            f"/api/v1/public-profiles/{handle}",
            path.removesuffix("/comments"),
            path,
            replies_path,
        ):
            response = await client.get(url)
            assert response.status_code == 200
            assert "no-store" in response.headers["cache-control"]
            assert "is_owner_admin" not in response.text
            assert "is_site_admin" not in response.text
            assert email not in response.text
            if not protected:
                assert "can_report" not in response.text
            responses.append(response.json())
        return responses

    await set_owner_status(True)
    assert (await client.get(path)).status_code == 401
    viewer, _ = await _profile_and_default_collection(
        client, database, settings, email="viewer-reports@example.com", handle="viewer-reports"
    )
    other = await client.post(replies_path, headers=viewer, json={"body": "Very nice!"})
    assert other.status_code == 201
    profile, model, discussion, page = await read_responses(protected=True)
    assert profile["can_report"] is False
    assert model["can_report"] is False
    comment = discussion["comments"][0]
    assert comment["can_report"] is False
    for replies in (comment["replies"], page["replies"]):
        assert {entry["id"]: entry.get("can_report", True) for entry in replies} == {
            reply.json()["id"]: False,
            other.json()["id"]: True,
        }
    await set_owner_status(False)
    await read_responses()
