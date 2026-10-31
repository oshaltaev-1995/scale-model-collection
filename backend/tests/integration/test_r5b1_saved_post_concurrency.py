"""R5B.1 deterministic Saved Post serialization regressions."""

import asyncio
from collections.abc import Awaitable, Callable

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import _profile_and_default_collection

from scale_model_collection import saved_posts
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    SavedPost,
    User,
)

pytest_plugins = "tests.integration.test_public_collection_views"

SerializedLock = Callable[..., Awaitable[None]]


@pytest.mark.integration
async def test_typed_remove_and_source_unsave_share_user_first_serialization(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="r5b1-concurrency-owner@example.com",
        handle="r5b1-concurrency-owner",
    )
    post = await client.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={"body": "R5B.1 lock-order probe", "audience": "public", "links": []},
    )
    assert post.status_code == 201, post.text
    post_id = post.json()["id"]
    await _logout(client, owner_headers)
    viewer_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="r5b1-concurrency-viewer@example.com",
    )

    first_saved_id = await _save_post(client, post_id=post_id, headers=viewer_headers)
    await _assert_serialized_race(
        client,
        database,
        monkeypatch,
        post_id=post_id,
        saved_id=first_saved_id,
        headers=viewer_headers,
        first="typed",
    )

    second_saved_id = await _save_post(client, post_id=post_id, headers=viewer_headers)
    assert second_saved_id != first_saved_id
    await _assert_serialized_race(
        client,
        database,
        monkeypatch,
        post_id=post_id,
        saved_id=second_saved_id,
        headers=viewer_headers,
        first="source",
    )

    current_saved_id = await _save_post(client, post_id=post_id, headers=viewer_headers)
    assert current_saved_id not in {first_saved_id, second_saved_id}
    events_before = await _save_event_count(database, email="r5b1-concurrency-viewer@example.com")
    stale_retry = await client.delete(
        f"/api/v1/saved/unified/post/{first_saved_id}", headers=viewer_headers
    )
    assert stale_retry.status_code == 204, stale_retry.text
    assert (
        await _current_saved_id(
            database, email="r5b1-concurrency-viewer@example.com", post_id=post_id
        )
        == current_saved_id
    )
    assert (
        await _save_event_count(database, email="r5b1-concurrency-viewer@example.com")
        == events_before
    )


async def _assert_serialized_race(
    client: AsyncClient,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    *,
    post_id: str,
    saved_id: str,
    headers: dict[str, str],
    first: str,
) -> None:
    original_lock: SerializedLock = saved_posts.lock_community_interaction_user
    first_locked = asyncio.Event()
    release_first = asyncio.Event()
    second_attempted = asyncio.Event()

    async def controlled_lock(*args: object, **kwargs: object) -> None:
        task = asyncio.current_task()
        task_name = task.get_name() if task is not None else ""
        if task_name == f"{first}-remove":
            await original_lock(*args, **kwargs)  # type: ignore[arg-type]
            first_locked.set()
            await release_first.wait()
            return
        second_attempted.set()
        await original_lock(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(saved_posts, "lock_community_interaction_user", controlled_lock)
    events_before = await _save_event_count(database, email="r5b1-concurrency-viewer@example.com")
    requests = {
        "typed": lambda: client.delete(f"/api/v1/saved/unified/post/{saved_id}", headers=headers),
        "source": lambda: client.delete(f"/api/v1/community/posts/{post_id}/save", headers=headers),
    }
    second = "source" if first == "typed" else "typed"
    first_task = asyncio.create_task(requests[first](), name=f"{first}-remove")
    await asyncio.wait_for(first_locked.wait(), timeout=5)
    second_task = asyncio.create_task(requests[second](), name=f"{second}-remove")
    await asyncio.wait_for(second_attempted.wait(), timeout=5)
    release_first.set()

    responses = await asyncio.wait_for(asyncio.gather(first_task, second_task), timeout=10)
    by_name = {first: responses[0], second: responses[1]}
    assert isinstance(by_name["typed"], Response)
    assert isinstance(by_name["source"], Response)
    assert by_name["typed"].status_code == 204, by_name["typed"].text
    assert by_name["source"].status_code == 200, by_name["source"].text
    assert by_name["source"].json() == {"viewer_saved": False, "saved_id": None}
    assert (
        await _current_saved_id(
            database, email="r5b1-concurrency-viewer@example.com", post_id=post_id
        )
        is None
    )
    assert (
        await _save_event_count(database, email="r5b1-concurrency-viewer@example.com")
        == events_before + 1
    )
    monkeypatch.setattr(saved_posts, "lock_community_interaction_user", original_lock)


async def _save_post(client: AsyncClient, *, post_id: str, headers: dict[str, str]) -> str:
    response = await client.put(f"/api/v1/community/posts/{post_id}/save", headers=headers, json={})
    assert response.status_code == 200, response.text
    return str(response.json()["saved_id"])


async def _current_saved_id(database: Database, *, email: str, post_id: str) -> str | None:
    async with database.sessions() as session:
        row_id = await session.scalar(
            select(SavedPost.id)
            .join(User, User.id == SavedPost.user_id)
            .where(User.email == email, SavedPost.post_id == post_id)
        )
    return str(row_id) if row_id is not None else None


async def _save_event_count(database: Database, *, email: str) -> int:
    async with database.sessions() as session:
        count = await session.scalar(
            select(func.count(CommunityAbuseEvent.id))
            .join(User, User.id == CommunityAbuseEvent.user_id)
            .where(
                User.email == email,
                CommunityAbuseEvent.event_type
                == CommunityAbuseEventType.COMMUNITY_SAVE_CHANGED.value,
            )
        )
    return int(count or 0)
