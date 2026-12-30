"""COMMUNITY-3 chronological distribution, privacy, and hydration acceptance."""

from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_community_posts import MemoryStorage, _create_profile

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    Post,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserBlock,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def community_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
]:
    database_url = isolated_database_url()
    settings = Settings(
        community_network_enabled=True,
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
        await connection.execute(text("TRUNCATE catalogue_manufacturers RESTART IDENTITY CASCADE"))
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as follower,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as anonymous,
    ):
        yield owner, follower, anonymous, database, settings, storage
    await database.dispose()


@pytest.fixture
async def community_feed_context(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> AsyncIterator[tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage]]:
    yield community_context


async def _post(
    client: AsyncClient, headers: dict[str, str], body: str, audience: str = "public"
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": body, "audience": audience, "links": []},
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.integration
async def test_latest_and_following_are_distinct_keyset_sources(
    community_feed_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, reader, database, settings, _storage = community_feed_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    author_headers = await _create_profile(
        author,
        database,
        settings,
        email="distribution-author@example.com",
        handle="distribution-author",
    )
    viewer_headers = await _create_profile(
        viewer,
        database,
        settings,
        email="distribution-viewer@example.com",
        handle="distribution-viewer",
    )
    public_old = await _post(author, author_headers, "Public chronology one")
    followers = await _post(author, author_headers, "Followers chronology", "followers")
    public_new = await _post(author, author_headers, "Public chronology two")

    latest = await reader.get("/api/v1/community/feed/latest?limit=1")
    assert latest.status_code == 200, latest.text
    assert latest.json()["source"] == "latest"
    assert [row["id"] for row in latest.json()["items"]] == [public_new["id"]]
    assert latest.json()["next_cursor"] is not None
    latest_next = await reader.get(
        "/api/v1/community/feed/latest",
        params={"limit": 1, "cursor": latest.json()["next_cursor"]},
    )
    assert [row["id"] for row in latest_next.json()["items"]] == [public_old["id"]]
    assert followers["id"] not in latest.text + latest_next.text

    assert (await viewer.get("/api/v1/community/feed/following")).json()["items"] == []
    followed = await viewer.post(
        "/api/v1/follows/profiles/distribution-author", headers=viewer_headers, json={}
    )
    assert followed.status_code == 200
    following = await viewer.get("/api/v1/community/feed/following?limit=12")
    assert following.status_code == 200, following.text
    assert following.json()["source"] == "following"
    assert [row["id"] for row in following.json()["items"]] == [
        public_new["id"],
        followers["id"],
        public_old["id"],
    ]

    removed = await viewer.request(
        "DELETE",
        "/api/v1/follows/profiles/distribution-author",
        headers=viewer_headers,
        json={},
    )
    assert removed.status_code == 200
    assert (await viewer.get("/api/v1/community/feed/following")).json()["items"] == []

    async with database.sessions.begin() as session:
        erased = await session.get(Post, UUID(str(public_old["id"])))
        assert erased is not None
        erased.author_user_id = None
        erased.author_public_profile_id = None
        erased.author_erased_at = utcnow()
    erased_latest = await reader.get("/api/v1/community/feed/latest")
    erased_projection = next(
        row for row in erased_latest.json()["items"] if row["id"] == public_old["id"]
    )
    assert erased_projection["author"] == {
        "state": "erased",
        "handle": None,
        "display_name": None,
    }


@pytest.mark.integration
async def test_feed_hydration_and_privacy_transitions_are_current_and_set_wise(
    community_feed_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = community_feed_context
    author_headers = await _create_profile(
        author,
        database,
        settings,
        email="hydration-author@example.com",
        handle="hydration-author",
    )
    viewer_headers = await _create_profile(
        viewer,
        database,
        settings,
        email="hydration-viewer@example.com",
        handle="hydration-viewer",
    )
    post = await _post(author, author_headers, "Hydrated community post")
    post_id = post["id"]
    assert (
        await viewer.post(
            "/api/v1/follows/profiles/hydration-author", headers=viewer_headers, json={}
        )
    ).status_code == 200
    assert (
        await viewer.put(f"/api/v1/community/posts/{post_id}/reaction", headers=viewer_headers)
    ).status_code == 200
    assert (
        await viewer.put(f"/api/v1/community/posts/{post_id}/save", headers=viewer_headers)
    ).status_code == 200

    hydrated = (await viewer.get("/api/v1/community/feed/following")).json()["items"][0]
    assert hydrated["viewer_reacted"] is True
    assert hydrated["viewer_saved"] is True
    assert hydrated["reaction_count"] == 1
    assert hydrated["comment_count"] == 0
    assert hydrated["linked_objects"] == []
    assert hydrated["media"] == []

    async with database.sessions.begin() as session:
        author_user = await session.scalar(
            select(User).where(User.email == "hydration-author@example.com")
        )
        viewer_user = await session.scalar(
            select(User).where(User.email == "hydration-viewer@example.com")
        )
        assert author_user is not None and viewer_user is not None
        session.add(UserBlock(blocker_user_id=author_user.id, blocked_user_id=viewer_user.id))
    assert (await viewer.get("/api/v1/community/feed/following")).json()["items"] == []
    assert (await viewer.get("/api/v1/community/feed/latest")).json()["items"] == []

    async with database.sessions.begin() as session:
        block = await session.scalar(select(UserBlock))
        assert block is not None
        await session.delete(block)
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "hydration-author")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    assert (await viewer.get("/api/v1/community/feed/following")).json()["items"] == []

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "hydration-author")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.ACTIVE
        stored = await session.get(Post, UUID(str(post_id)))
        assert stored is not None
        stored.moderation_removed_at = stored.updated_at
        stored.body = None
    assert (await viewer.get("/api/v1/community/feed/following")).json()["items"] == []


@pytest.mark.integration
async def test_public_profile_posts_follow_current_audience_without_count_leakage(
    community_feed_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, reader, database, settings, _storage = community_feed_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    author_headers = await _create_profile(
        author,
        database,
        settings,
        email="profile-post-author@example.com",
        handle="profile-post-author",
    )
    viewer_headers = await _create_profile(
        viewer,
        database,
        settings,
        email="profile-post-viewer@example.com",
        handle="profile-post-viewer",
    )
    public = await _post(author, author_headers, "Profile public")
    followers = await _post(author, author_headers, "Profile followers", "followers")

    reader_page = await reader.get("/api/v1/public-profiles/profile-post-author/posts")
    assert [row["id"] for row in reader_page.json()["items"]] == [public["id"]]
    assert "total" not in reader_page.json()

    await viewer.post(
        "/api/v1/follows/profiles/profile-post-author", headers=viewer_headers, json={}
    )
    follower_page = await viewer.get("/api/v1/public-profiles/profile-post-author/posts")
    assert [row["id"] for row in follower_page.json()["items"]] == [
        followers["id"],
        public["id"],
    ]


@pytest.mark.integration
async def test_feed_projection_query_count_does_not_grow_per_post(
    community_feed_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, _viewer, reader, database, settings, _storage = community_feed_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    headers = await _create_profile(
        author,
        database,
        settings,
        email="query-count-author@example.com",
        handle="query-count-author",
    )
    await _post(author, headers, "Query count one")

    statements = 0

    def count_statement(*_args: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        first = await reader.get("/api/v1/community/feed/latest?limit=12")
        assert first.status_code == 200
        one_post_queries = statements
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)

        for index in range(5):
            await _post(author, headers, f"Query count {index + 2}")

        statements = 0
        event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
        many = await reader.get("/api/v1/community/feed/latest?limit=12")
        assert many.status_code == 200
        assert len(many.json()["items"]) == 6
        assert statements <= one_post_queries + 1
    finally:
        if event.contains(database.engine.sync_engine, "before_cursor_execute", count_statement):
            event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
