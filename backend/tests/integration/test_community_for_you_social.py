"""Social transitions in For You with open registration and optional profile publication."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from tests.integration.community_members import sign_in_member
from tests.integration.test_community_feeds import _post
from tests.integration.test_community_feeds import (
    community_context as _community_context,  # noqa: F401
)
from tests.integration.test_community_posts import _create_profile
from tests.integration.test_direct_messaging_api import _register_profile, _start
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import PublicProfile, PublicProfilePublicationConsent

pytestmark = pytest.mark.integration
Context = tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
FEED = "/api/v1/community/feed"
FOLLOW = "/api/v1/follows/profiles/feed-author"


@pytest.fixture
def social_feed(_community_context: Context) -> Context:  # noqa: F811
    settings = _community_context[4]
    settings.closed_alpha_enforced = True
    settings.registration_invite_only = False
    settings.messaging_exchange_enabled = True
    return _community_context


async def _author(
    client: AsyncClient, context: Context, handle: str = "feed-author"
) -> dict[str, str]:
    return await _create_profile(
        client, context[3], context[4], email=f"{handle}@example.com", handle=handle
    )


async def _reader(context: Context) -> dict[str, str]:
    return await sign_in_member(
        context[1], context[3], context[4], email="feed-observer@example.com"
    )


async def _ids(viewer: AsyncClient, source: str = "for-you") -> list[str]:
    result = await viewer.get(f"{FEED}/{source}")
    assert result.status_code == 200, result.text
    data = result.json()
    ids = [row["id"] for row in data["items"]]
    assert len(set(ids)) == len(ids)
    if source == "for-you":
        assert all(row["audience"] == "public" for row in data["items"])
        assert set(data["impression_tokens"]) == set(ids)
    return ids


async def test_new_reader_gets_diverse_pages_after_publication_consent(
    social_feed: Context,
) -> None:
    author, reader, second, database, _, _ = social_feed
    headers = await _reader(social_feed)
    reader_id = UUID((await reader.get("/api/v1/auth/me")).json()["id"])
    assert await _ids(reader) == []
    first_headers = await _author(author, social_feed)
    second_headers = await _author(second, social_feed, "other-collector")
    older = await _post(second, second_headers, "Restoring the Volga's original packaging.")
    newer = [
        await _post(author, first_headers, body)
        for body in ("Moskvich variations.", "RAFs from the eighties.", "New wheels for the Niva.")
    ]
    await _post(second, second_headers, "For subscribers only.", "followers")
    first = await reader.get(f"{FEED}/for-you", params={"limit": 2})
    assert first.status_code == 200, first.text
    front = [row["id"] for row in first.json()["items"]]
    assert len(front) == 2 and older["id"] in front
    cursor = first.json()["next_cursor"]
    assert cursor
    next_page = await reader.get(f"{FEED}/for-you", params={"limit": 2, "cursor": cursor})
    assert next_page.status_code == 200, next_page.text
    tail = [row["id"] for row in next_page.json()["items"]]
    assert next_page.json()["next_cursor"] is None
    assert len(tail) == 2 and set(front).isdisjoint(tail)
    assert set(front + tail) == {older["id"], *(post["id"] for post in newer)}
    assert (await reader.post(FOLLOW, headers=headers, json={})).status_code == 200
    assert set(await _ids(reader, "following")) == {post["id"] for post in newer}
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(PublicProfile.id).where(PublicProfile.owner_user_id == reader_id)
            )
            is not None
        )
        assert (
            await session.scalar(
                select(PublicProfilePublicationConsent.id).where(
                    PublicProfilePublicationConsent.user_id == reader_id
                )
            )
            is not None
        )


async def test_follow_and_unfollow_affect_rank_but_never_recommend_subscriber_posts(
    social_feed: Context,
) -> None:
    author, reader, second, *_ = social_feed
    first_headers = await _author(author, social_feed)
    second_headers = await _author(second, social_feed, "another-author")
    headers = await _reader(social_feed)
    first = await _post(author, first_headers, "Original GAZ in beige.")
    private = await _post(author, first_headers, "Subscriber edition.", "followers")
    newer = await _post(second, second_headers, "Restored blue Moskvich.")
    before = [newer["id"], first["id"]]
    assert await _ids(reader) == before
    assert (await reader.post(FOLLOW, headers=headers, json={})).status_code == 200
    assert await _ids(reader) == before[::-1]
    assert await _ids(reader, "following") == [private["id"], first["id"]]
    assert (await reader.request("DELETE", FOLLOW, headers=headers, json={})).status_code == 200
    assert await _ids(reader, "following") == []
    assert await _ids(reader) == before


@pytest.mark.parametrize("kind", ["hide", "not_interested"])
async def test_post_and_author_feedback_undo_independently(social_feed: Context, kind: str) -> None:
    author, reader, other, *_ = social_feed
    author_headers = await _author(author, social_feed)
    headers = await _reader(social_feed)
    await _author(other, social_feed, "independent-reader")
    first = await _post(author, author_headers, "New catalogue page.")
    second = await _post(author, author_headers, "Checking the original paint.")
    both = {first["id"], second["id"]}
    assert (await reader.post(FOLLOW, headers=headers, json={})).status_code == 200
    post_url = f"{FEED}/preferences/posts/{first['id']}"
    author_url = f"{FEED}/preferences/authors/feed-author"
    assert (await reader.put(post_url, headers=headers, json={"kind": kind})).status_code == 200
    assert await _ids(reader) == [second["id"]]
    assert (await reader.put(author_url, headers=headers, json={})).status_code == 200
    assert await _ids(reader) == []
    assert set(await _ids(reader, "following")) == both
    assert set(await _ids(other)) == both
    assert (await reader.delete(author_url, headers=headers)).status_code == 204
    assert await _ids(reader) == [second["id"]]
    assert (await reader.delete(post_url, headers=headers)).status_code == 204
    assert set(await _ids(reader)) == both


async def test_mutual_blocks_suspend_then_restore_recommendations_and_follows(
    social_feed: Context,
) -> None:
    author, reader, _, database, settings, _ = social_feed
    author_headers, _ = await _register_profile(
        author, database, settings, email="feed-author@example.com", handle="feed-author"
    )
    headers = await _author(reader, social_feed, "feed-reader")
    visible = await _post(author, author_headers, "New wheels for the Volga.")
    private = await _post(author, author_headers, "Work in progress.", "followers")
    own = await _post(reader, headers, "Niva on my shelf.")
    assert (await reader.post(FOLLOW, headers=headers, json={})).status_code == 200
    started = await _start(
        reader, headers, target_handle="feed-author", body="Which series is this?"
    )
    assert started.status_code == 201, started.text
    action = f"/api/v1/direct-conversations/{started.json()['conversation']['id']}/block-other"
    assert await _ids(reader) == [visible["id"]]
    assert await _ids(author) == [own["id"]]
    for client, request_headers, method in [
        (author, author_headers, "PUT"),
        (reader, headers, "PUT"),
        (author, author_headers, "DELETE"),
    ]:
        response = await client.request(method, action, headers=request_headers, json={})
        assert response.status_code == 200, response.text
        assert await _ids(reader) == []
        assert await _ids(author) == []
        assert await _ids(reader, "following") == []
    assert (await reader.request("DELETE", action, headers=headers, json={})).status_code == 200
    assert await _ids(reader) == [visible["id"]]
    assert await _ids(author) == [own["id"]]
    assert await _ids(reader, "following") == [private["id"], visible["id"]]


async def test_audience_change_applies_to_the_next_page_and_undo(social_feed: Context) -> None:
    author, reader, *_ = social_feed
    author_headers = await _author(author, social_feed)
    headers = await _reader(social_feed)
    assert (await reader.post(FOLLOW, headers=headers, json={})).status_code == 200
    older = await _post(author, author_headers, "Preparing a restoration.")
    newer = await _post(author, author_headers, "Showing a finished GAZ.")
    first = await reader.get(f"{FEED}/for-you", params={"limit": 1})
    assert [row["id"] for row in first.json()["items"]] == [newer["id"]]
    cursor = first.json()["next_cursor"]
    assert cursor
    preference = f"{FEED}/preferences/posts/{older['id']}"
    assert (await reader.put(preference, headers=headers, json={"kind": "hide"})).status_code == 200
    edit = await author.patch(
        f"/api/v1/community/posts/{older['id']}",
        headers=author_headers,
        json={
            "expected_updated_at": older["updated_at"],
            "body": "Restoration notes for subscribers.",
            "audience": "followers",
        },
    )
    assert edit.status_code == 200, edit.text
    assert (await reader.delete(preference, headers=headers)).status_code == 204
    rest = await reader.get(f"{FEED}/for-you", params={"limit": 1, "cursor": cursor})
    assert rest.status_code == 200, rest.text
    assert rest.json()["items"] == [] and rest.json()["impression_tokens"] == {}
    assert await _ids(reader) == [newer["id"]]
    assert set(await _ids(reader, "following")) == {older["id"], newer["id"]}


async def test_author_consent_revocation_and_renewal_refresh_delivery(social_feed: Context) -> None:
    author, reader, *_ = social_feed
    author_headers = await _author(author, social_feed)
    await _reader(social_feed)
    post = await _post(author, author_headers, "Series comparison.")
    assert await _ids(reader) == [post["id"]]
    revoked = await author.post(
        "/api/v1/public-profile/publication-consent/revoke", headers=author_headers, json={}
    )
    assert revoked.status_code == 200, revoked.text
    assert await _ids(reader) == []
    restored = await author.patch(
        "/api/v1/public-profile",
        headers=author_headers,
        json={
            "expected_updated_at": revoked.json()["updated_at"],
            "active": True,
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert restored.status_code == 200, restored.text
    assert await _ids(reader) == [post["id"]]


async def test_feedback_undo_preserves_real_impression_cooldown(social_feed: Context) -> None:
    author, reader, *_ = social_feed
    author_headers = await _author(author, social_feed)
    headers = await _reader(social_feed)
    post = await _post(author, author_headers, "Collectors' meet.")
    first = await reader.get(f"{FEED}/for-you")
    token = first.json()["impression_tokens"][post["id"]]
    viewed = await reader.post(f"{FEED}/impressions", headers=headers, json={"tokens": [token]})
    assert viewed.json() == {"accepted": 1}
    url = f"{FEED}/preferences/posts/{post['id']}"
    for kind in ("hide", "not_interested"):
        preference = await reader.put(url, headers=headers, json={"kind": kind})
        assert preference.status_code == 200 and preference.json()["kind"] == kind
    assert (await reader.delete(url, headers=headers)).status_code == 204
    assert await _ids(reader) == []
    assert await _ids(reader, "latest") == [post["id"]]
    assert (await reader.get(f"/api/v1/community/posts/{post['id']}")).status_code == 200
