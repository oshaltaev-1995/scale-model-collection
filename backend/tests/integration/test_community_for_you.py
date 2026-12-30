"""COMMUNITY-4 interest extraction, cold start, ranking, and privacy acceptance."""

import asyncio
import base64
import json
from collections.abc import AsyncIterator
from datetime import timedelta
from time import perf_counter
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, event, select, text
from tests.integration.test_community_feeds import (
    community_context as _community_context,  # noqa: F401
)
from tests.integration.test_community_posts import MemoryStorage, _create_profile

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.community_recommendations import purge_expired_post_impressions
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CollectionItem,
    HoldingRole,
    InterestTerm,
    LifecycleStatus,
    Post,
    PostAudience,
    PostImpression,
    PostInterestTerm,
    PostViewerPreference,
    PostViewerPreferenceKind,
    PublicProfile,
    ResourceVisibility,
    User,
    UserBlock,
    UserInterestSignal,
)
from scale_model_collection.security import utcnow


@pytest.fixture
async def for_you_context(
    _community_context: tuple[  # noqa: F811
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> AsyncIterator[tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage]]:
    database = _community_context[3]
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE catalogue_scales RESTART IDENTITY CASCADE"))
        await connection.execute(text("TRUNCATE catalogue_brands RESTART IDENTITY CASCADE"))
    yield _community_context


async def _catalogue_fixture(database: Database) -> tuple[UUID, UUID]:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        relevant_maker = await mutation.create_manufacturer("Relevant Models")
        relevant_brand = await mutation.create_brand("Lada")
        relevant_series = await mutation.create_series(relevant_maker.id, "Collector Series")
        relevant_scale = await mutation.create_scale(43)
        relevant = await mutation.create_item(
            manufacturer_id=relevant_maker.id,
            brand_id=relevant_brand.id,
            series_id=relevant_series.id,
            scale_id=relevant_scale.id,
            name="Lada Vesta 1:43",
            prototype_model="Vesta",
        )
        other_maker = await mutation.create_manufacturer("Unrelated Models")
        other_scale = await mutation.create_scale(18)
        unrelated = await mutation.create_item(
            manufacturer_id=other_maker.id,
            scale_id=other_scale.id,
            name="Unrelated model 1:18",
            prototype_model="Other",
        )
        return relevant.id, unrelated.id


async def _create_linked_post(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    body: str,
    catalogue_item_id: UUID,
    audience: str = "public",
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/community/posts",
        headers=headers,
        json={
            "body": body,
            "audience": audience,
            "links": [
                {
                    "kind": "catalogue_item",
                    "target_id": str(catalogue_item_id),
                    "role": "subject",
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.integration
async def test_parallel_feed_reads_keep_shared_post_terms_and_private_signals(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    first, second, _anonymous, database, settings, _storage = for_you_context
    item_id, _other = await _catalogue_fixture(database)
    posts = []
    for client, handle in ((first, "first-reader"), (second, "second-reader")):
        headers = await _create_profile(
            client, database, settings, email=f"{handle}@example.com", handle=handle
        )
        posts.append(
            await _create_linked_post(client, headers, body=handle, catalogue_item_id=item_id)
        )

    # Two tabs per reader. Both see the same candidates and each owns one post.
    pages = await asyncio.gather(
        *(client.get("/api/v1/community/feed/for-you") for client in (first, second, first, second))
    )
    for page, other in zip(pages, (posts[1], posts[0], posts[1], posts[0]), strict=True):
        assert page.status_code == 200, page.text
        assert [row["id"] for row in page.json()["items"]] == [other["id"]]
    async with database.sessions() as session:
        terms = list(await session.scalars(select(PostInterestTerm)))
        signals = list(await session.scalars(select(UserInterestSignal)))
        assert {str(term.post_id) for term in terms} == {post["id"] for post in posts}
        assert len({signal.user_id for signal in signals}) == 2
        assert {signal.term_id for signal in signals} == {term.term_id for term in terms}


@pytest.mark.integration
async def test_collection_only_cold_start_ranks_relevant_post_and_deduplicates_sources(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="for-you-author@example.com", handle="for-you-author"
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="for-you-viewer@example.com", handle="for-you-viewer"
    )
    relevant_id, unrelated_id = await _catalogue_fixture(database)
    relevant = await _create_linked_post(
        author,
        author_headers,
        body="A relevant structured collector note",
        catalogue_item_id=relevant_id,
    )
    unrelated = await _create_linked_post(
        author,
        author_headers,
        body="A generic unrelated collector note",
        catalogue_item_id=unrelated_id,
    )
    async with database.sessions.begin() as session:
        viewer_user = await session.scalar(
            select(User).where(User.email == "for-you-viewer@example.com")
        )
        assert viewer_user is not None
        session.add(
            CollectionItem(
                owner_user_id=viewer_user.id,
                collection_id=viewer_user.default_collection_id,
                catalogue_item_id=relevant_id,
                name="My relevant model",
                lifecycle_status=LifecycleStatus.OWNED,
                holding_role=HoldingRole.COLLECTION,
                visibility=ResourceVisibility.PRIVATE,
            )
        )

    page = await viewer.get("/api/v1/community/feed/for-you?limit=1", headers=viewer_headers)
    assert page.status_code == 200, page.text
    assert page.json()["source"] == "for_you"
    assert [row["id"] for row in page.json()["items"]] == [relevant["id"]]
    assert "score" not in page.text and "interest_strength" not in page.text
    cursor = page.json()["next_cursor"]
    assert cursor is not None
    payload_text = cursor.split(".", 1)[0]
    payload = json.loads(base64.urlsafe_b64decode(payload_text + "=" * (-len(payload_text) % 4)))
    assert set(payload) == {"a", "e", "r", "s", "v"}
    assert payload["r"] == "for-you-v2"

    second = await viewer.get(
        "/api/v1/community/feed/for-you", params={"cursor": cursor, "limit": 12}
    )
    assert second.status_code == 200
    ids = [row["id"] for row in page.json()["items"] + second.json()["items"]]
    assert ids == [relevant["id"], unrelated["id"]]
    assert len(ids) == len(set(ids))

    async with database.sessions() as session:
        terms = list(await session.scalars(select(InterestTerm)))
        post_terms = list(await session.scalars(select(PostInterestTerm)))
        signals = list(
            await session.scalars(
                select(UserInterestSignal).where(UserInterestSignal.user_id == viewer_user.id)
            )
        )
    assert {term.namespace for term in terms} == {"scale-model", "vehicle"}
    assert post_terms
    assert signals and {signal.source_kind for signal in signals} == {"collection"}

    reacted = await viewer.put(
        f"/api/v1/community/posts/{relevant['id']}/reaction", headers=viewer_headers, json={}
    )
    saved = await viewer.put(
        f"/api/v1/community/posts/{relevant['id']}/save", headers=viewer_headers, json={}
    )
    commented = await viewer.post(
        f"/api/v1/community/posts/{relevant['id']}/comments",
        headers=viewer_headers,
        json={"body": "This belongs with my collection.", "parent_comment_id": None},
    )
    assert reacted.status_code == saved.status_code == 200
    assert commented.status_code == 201
    assert (
        await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    ).status_code == 200
    async with database.sessions() as session:
        refreshed_sources = set(
            await session.scalars(
                select(UserInterestSignal.source_kind).where(
                    UserInterestSignal.user_id == viewer_user.id
                )
            )
        )
    assert refreshed_sources == {"collection", "saved_post", "reaction", "comment"}

    assert (
        await viewer.delete(
            f"/api/v1/community/posts/{relevant['id']}/reaction", headers=viewer_headers
        )
    ).status_code == 200
    assert (
        await viewer.delete(
            f"/api/v1/community/saved/{saved.json()['saved_id']}", headers=viewer_headers
        )
    ).status_code == 200
    assert (
        await viewer.delete(
            f"/api/v1/community/comments/{commented.json()['id']}", headers=viewer_headers
        )
    ).status_code == 204
    async with database.sessions.begin() as session:
        await session.execute(
            delete(CollectionItem).where(CollectionItem.owner_user_id == viewer_user.id)
        )
    assert (
        await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    ).status_code == 200
    async with database.sessions() as session:
        remaining_signals = list(
            await session.scalars(
                select(UserInterestSignal).where(UserInterestSignal.user_id == viewer_user.id)
            )
        )
    assert remaining_signals == []


@pytest.mark.integration
async def test_for_you_eligibility_excludes_self_followers_only_and_blocked_content(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author,
        database,
        settings,
        email="eligibility-author@example.com",
        handle="eligibility-author",
    )
    viewer_headers = await _create_profile(
        viewer,
        database,
        settings,
        email="eligibility-viewer@example.com",
        handle="eligibility-viewer",
    )
    relevant_id, _unrelated_id = await _catalogue_fixture(database)
    public = await _create_linked_post(
        author, author_headers, body="Eligible public", catalogue_item_id=relevant_id
    )
    followers = await _create_linked_post(
        author,
        author_headers,
        body="Followers-only must stay out",
        catalogue_item_id=relevant_id,
        audience="followers",
    )
    own = await _create_linked_post(
        viewer,
        viewer_headers,
        body="Own recommendation must stay out",
        catalogue_item_id=relevant_id,
    )
    page = await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    ids = {row["id"] for row in page.json()["items"]}
    assert public["id"] in ids
    assert followers["id"] not in ids
    assert own["id"] not in ids

    async with database.sessions.begin() as session:
        author_user = await session.scalar(
            select(User).where(User.email == "eligibility-author@example.com")
        )
        viewer_user = await session.scalar(
            select(User).where(User.email == "eligibility-viewer@example.com")
        )
        assert author_user is not None and viewer_user is not None
        session.add(UserBlock(blocker_user_id=viewer_user.id, blocked_user_id=author_user.id))
    after_block = await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    assert after_block.json()["items"] == []


@pytest.mark.integration
async def test_sparse_user_receives_recent_feed_and_cursor_rejects_tampering(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="recent-author@example.com", handle="recent-author"
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="recent-viewer@example.com", handle="recent-viewer"
    )
    response = await author.post(
        "/api/v1/community/posts",
        headers=author_headers,
        json={"body": "Recent unlinked Post", "audience": "public", "links": []},
    )
    assert response.status_code == 201
    page = await viewer.get("/api/v1/community/feed/for-you?limit=1", headers=viewer_headers)
    assert [row["id"] for row in page.json()["items"]] == [response.json()["id"]]

    tampered = await viewer.get(
        "/api/v1/community/feed/for-you", params={"cursor": "invalid.signed-cursor"}
    )
    assert tampered.status_code == 422
    assert tampered.json()["detail"]["code"] == "COMMUNITY_CURSOR_INVALID"


@pytest.mark.integration
async def test_rendered_impressions_and_reversible_feedback_are_private_and_authoritative(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="feedback-author@example.com", handle="feedback-author"
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="feedback-viewer@example.com", handle="feedback-viewer"
    )
    post = await author.post(
        "/api/v1/community/posts",
        headers=author_headers,
        json={"body": "Feedback fixture", "audience": "public", "links": []},
    )
    assert post.status_code == 201, post.text
    post_id = post.json()["id"]

    initial = await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    assert initial.status_code == 200, initial.text
    token = initial.json()["impression_tokens"][post_id]
    assert "ranking_version" not in initial.text and "delivered_position" not in initial.text

    not_interested = await viewer.put(
        f"/api/v1/community/feed/preferences/posts/{post_id}",
        headers=viewer_headers,
        json={"kind": "not_interested"},
    )
    assert not_interested.status_code == 200, not_interested.text
    assert not_interested.json()["kind"] == "not_interested"
    assert (await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)).json()[
        "items"
    ] == []
    assert (
        await viewer.delete(
            f"/api/v1/community/feed/preferences/posts/{post_id}", headers=viewer_headers
        )
    ).status_code == 204

    hidden = await viewer.put(
        f"/api/v1/community/feed/preferences/posts/{post_id}",
        headers=viewer_headers,
        json={"kind": "hide"},
    )
    assert hidden.status_code == 200, hidden.text
    assert (
        await viewer.delete(
            f"/api/v1/community/feed/preferences/posts/{post_id}", headers=viewer_headers
        )
    ).status_code == 204

    assert (
        await viewer.post(
            "/api/v1/follows/profiles/feedback-author", headers=viewer_headers, json={}
        )
    ).status_code == 200
    suppressed = await viewer.put(
        "/api/v1/community/feed/preferences/authors/feedback-author",
        headers=viewer_headers,
        json={},
    )
    assert suppressed.status_code == 200, suppressed.text
    assert suppressed.json()["kind"] == "suppress"
    assert (await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)).json()[
        "items"
    ] == []
    following = await viewer.get("/api/v1/community/feed/following", headers=viewer_headers)
    assert [row["id"] for row in following.json()["items"]] == [post_id]
    assert (
        await viewer.delete(
            "/api/v1/community/feed/preferences/authors/feedback-author",
            headers=viewer_headers,
        )
    ).status_code == 204

    acknowledged = await viewer.post(
        "/api/v1/community/feed/impressions",
        headers=viewer_headers,
        json={"tokens": [token]},
    )
    replay = await viewer.post(
        "/api/v1/community/feed/impressions",
        headers=viewer_headers,
        json={"tokens": [token]},
    )
    wrong_viewer = await author.post(
        "/api/v1/community/feed/impressions",
        headers=author_headers,
        json={"tokens": [token]},
    )
    assert acknowledged.status_code == 200 and acknowledged.json() == {"accepted": 1}
    assert replay.status_code == 200 and replay.json() == {"accepted": 0}
    assert wrong_viewer.status_code == 422
    assert (await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)).json()[
        "items"
    ] == []

    async with database.sessions() as session:
        viewer_user = await session.scalar(
            select(User).where(User.email == "feedback-viewer@example.com")
        )
        assert viewer_user is not None
        impressions = list(
            await session.scalars(
                select(PostImpression).where(PostImpression.viewer_user_id == viewer_user.id)
            )
        )
        preferences = list(
            await session.scalars(
                select(PostViewerPreference).where(
                    PostViewerPreference.viewer_user_id == viewer_user.id
                )
            )
        )
    assert len(impressions) == 1
    assert preferences == []


@pytest.mark.integration
async def test_impression_retention_is_bounded_without_removing_explicit_preferences(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="retention-author@example.com", handle="retention-author"
    )
    await _create_profile(
        viewer, database, settings, email="retention-viewer@example.com", handle="retention-viewer"
    )
    post = await author.post(
        "/api/v1/community/posts",
        headers=author_headers,
        json={"body": "Retention fixture", "audience": "public", "links": []},
    )
    assert post.status_code == 201
    post_id = UUID(post.json()["id"])
    now = utcnow()
    async with database.sessions.begin() as session:
        viewer_user = await session.scalar(
            select(User).where(User.email == "retention-viewer@example.com")
        )
        assert viewer_user is not None
        session.add_all(
            [
                PostImpression(
                    viewer_user_id=viewer_user.id,
                    post_id=post_id,
                    delivery_id=uuid4(),
                    feed_source="for_you",
                    ranking_version="for-you-v2",
                    delivered_position=1,
                    observed_at=now - timedelta(days=91),
                ),
                PostImpression(
                    viewer_user_id=viewer_user.id,
                    post_id=post_id,
                    delivery_id=uuid4(),
                    feed_source="for_you",
                    ranking_version="for-you-v2",
                    delivered_position=2,
                    observed_at=now,
                ),
                PostViewerPreference(
                    viewer_user_id=viewer_user.id,
                    post_id=post_id,
                    kind=PostViewerPreferenceKind.HIDE,
                ),
            ]
        )
        viewer_id = viewer_user.id
    async with database.sessions.begin() as session:
        assert await purge_expired_post_impressions(session, now=now) == 1
    async with database.sessions() as session:
        assert (
            len(
                list(
                    await session.scalars(
                        select(PostImpression).where(PostImpression.viewer_user_id == viewer_id)
                    )
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(PostViewerPreference).where(PostViewerPreference.viewer_user_id == viewer_id)
            )
            is not None
        )


@pytest.mark.integration
async def test_followed_author_contributes_without_requiring_interest_terms(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    followed_author, viewer, other_author, database, settings, _storage = for_you_context
    followed_headers = await _create_profile(
        followed_author,
        database,
        settings,
        email="social-followed@example.com",
        handle="social-followed",
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="social-viewer@example.com", handle="social-viewer"
    )
    other_headers = await _create_profile(
        other_author, database, settings, email="social-other@example.com", handle="social-other"
    )
    followed_post = await followed_author.post(
        "/api/v1/community/posts",
        headers=followed_headers,
        json={"body": "A followed collector note", "audience": "public", "links": []},
    )
    other_post = await other_author.post(
        "/api/v1/community/posts",
        headers=other_headers,
        json={"body": "A slightly newer generic note", "audience": "public", "links": []},
    )
    assert followed_post.status_code == other_post.status_code == 201
    followed = await viewer.post(
        "/api/v1/follows/profiles/social-followed", headers=viewer_headers, json={}
    )
    assert followed.status_code == 200

    page = await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    assert page.status_code == 200
    assert [row["id"] for row in page.json()["items"]] == [
        followed_post.json()["id"],
        other_post.json()["id"],
    ]


@pytest.mark.integration
async def test_collection_item_post_terms_fail_closed_when_item_becomes_private(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="term-author@example.com", handle="term-author"
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="term-viewer@example.com", handle="term-viewer"
    )
    catalogue_id, _unrelated_id = await _catalogue_fixture(database)
    async with database.sessions.begin() as session:
        author_user = await session.scalar(
            select(User).where(User.email == "term-author@example.com")
        )
        assert author_user is not None
        item = CollectionItem(
            owner_user_id=author_user.id,
            collection_id=author_user.default_collection_id,
            catalogue_item_id=catalogue_id,
            name="Public linked model",
            lifecycle_status=LifecycleStatus.OWNED,
            holding_role=HoldingRole.COLLECTION,
            visibility=ResourceVisibility.PUBLIC,
        )
        session.add(item)
        await session.flush()
        item_id = item.id
    created = await author.post(
        "/api/v1/community/posts",
        headers=author_headers,
        json={
            "body": "A public object link",
            "audience": "public",
            "links": [{"kind": "collection_item", "target_id": str(item_id), "role": "subject"}],
        },
    )
    assert created.status_code == 201, created.text
    post_id = UUID(created.json()["id"])
    assert (
        await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    ).status_code == 200
    async with database.sessions() as session:
        assert list(
            await session.scalars(
                select(PostInterestTerm).where(PostInterestTerm.post_id == post_id)
            )
        )

    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, item_id)
        assert stored_item is not None
        stored_item.visibility = ResourceVisibility.PRIVATE
    assert (
        await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
    ).status_code == 200
    async with database.sessions() as session:
        assert (
            list(
                await session.scalars(
                    select(PostInterestTerm).where(PostInterestTerm.post_id == post_id)
                )
            )
            == []
        )


@pytest.mark.integration
async def test_for_you_candidate_and_hydration_queries_stay_bounded(
    for_you_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    author, viewer, _anonymous, database, settings, _storage = for_you_context
    author_headers = await _create_profile(
        author, database, settings, email="perf-author@example.com", handle="perf-author"
    )
    viewer_headers = await _create_profile(
        viewer, database, settings, email="perf-viewer@example.com", handle="perf-viewer"
    )
    assert (
        await author.post(
            "/api/v1/community/posts",
            headers=author_headers,
            json={"body": "Performance fixture 1", "audience": "public", "links": []},
        )
    ).status_code == 201

    statements = 0

    def count_statement(*_args: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        started = perf_counter()
        first = await viewer.get("/api/v1/community/feed/for-you", headers=viewer_headers)
        one_latency_ms = (perf_counter() - started) * 1000
        one_queries = statements
        assert first.status_code == 200
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)

        async with database.sessions.begin() as session:
            author_user = await session.scalar(
                select(User).where(User.email == "perf-author@example.com")
            )
            author_profile = await session.scalar(
                select(PublicProfile).where(PublicProfile.handle == "perf-author")
            )
            assert author_user is not None and author_profile is not None
            session.add_all(
                [
                    Post(
                        author_user_id=author_user.id,
                        author_public_profile_id=author_profile.id,
                        body=f"Performance fixture {index}",
                        audience=PostAudience.PUBLIC,
                    )
                    for index in range(2, 97)
                ]
            )

        statements = 0
        event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
        started = perf_counter()
        many = await viewer.get("/api/v1/community/feed/for-you?limit=48", headers=viewer_headers)
        many_latency_ms = (perf_counter() - started) * 1000
        assert many.status_code == 200
        assert len(many.json()["items"]) == 48
        assert statements <= one_queries + 2
        assert many_latency_ms < 2_500
        print(
            json.dumps(
                {
                    "community5_performance": {
                        "one_candidate_queries": one_queries,
                        "one_candidate_ms": round(one_latency_ms, 2),
                        "ninety_six_candidate_queries": statements,
                        "ninety_six_candidate_ms": round(many_latency_ms, 2),
                    }
                },
                sort_keys=True,
            )
        )
    finally:
        if event.contains(database.engine.sync_engine, "before_cursor_execute", count_statement):
            event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
