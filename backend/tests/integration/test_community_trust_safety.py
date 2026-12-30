"""COMMUNITY-7 conservative automation and activation-cycle acceptance."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_community_posts import _create_profile
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import AuditEvent, CommunityContentReport, User

ORIGIN = "http://testserver"
pytestmark = pytest.mark.integration


type TrustContext = tuple[
    AsyncClient,
    AsyncClient,
    AsyncClient,
    Database,
    Settings,
    dict[str, str],
    dict[str, str],
    MemoryStorage,
]


@pytest.fixture
async def trust_context() -> AsyncIterator[TrustContext]:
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
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as visitor,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as anonymous,
    ):
        owner_headers = await _create_profile(
            owner,
            database,
            settings,
            email="trust-owner@example.com",
            handle="trust-owner",
        )
        visitor_headers = await _create_profile(
            visitor,
            database,
            settings,
            email="trust-visitor@example.com",
            handle="trust-visitor",
        )
        yield owner, visitor, anonymous, database, settings, owner_headers, visitor_headers, storage
    await database.dispose()


async def _create_post(
    client: AsyncClient,
    headers: dict[str, str],
    body: str,
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": body, "audience": "public", "links": []},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _make_moderator(database: Database, email: str) -> None:
    async with database.sessions.begin() as session:
        moderator = await session.scalar(select(User).where(User.email == email))
        assert moderator is not None
        moderator.is_site_admin = True


async def _independent_moderator(
    client: AsyncClient, database: Database, settings: Settings
) -> dict[str, str]:
    email = "trust-reviewer@example.com"
    headers = await _create_profile(
        client, database, settings, email=email, handle="trust-reviewer"
    )
    await _make_moderator(database, email)
    return headers


async def test_obvious_spam_rejects_neutrally_and_duplicate_comments_remain_scoped(
    trust_context,
) -> None:
    owner, visitor, _anonymous, _database, _settings, owner_headers, visitor_headers, _storage = (
        trust_context
    )
    first = await _create_post(owner, owner_headers, "A distinctive collector observation.")
    duplicate = await owner.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={
            "body": "A distinctive collector observation.",
            "audience": "public",
            "links": [],
        },
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"]["code"] == "COMMUNITY_CONTENT_REJECTED"

    unsafe = await owner.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={"body": "javascript:alert(1)", "audience": "public", "links": []},
    )
    assert unsafe.status_code == 422
    assert unsafe.json()["detail"]["code"] == "COMMUNITY_CONTENT_REJECTED"

    comment = {
        "body": "A thoughtful note on this model.",
        "parent_comment_id": None,
    }
    assert (
        await visitor.post(
            f"/api/v1/community/posts/{first['id']}/comments",
            headers=visitor_headers,
            json=comment,
        )
    ).status_code == 201
    duplicate_comment = await visitor.post(
        f"/api/v1/community/posts/{first['id']}/comments",
        headers=visitor_headers,
        json=comment,
    )
    assert duplicate_comment.status_code == 409
    assert duplicate_comment.json()["detail"]["code"] == "COMMUNITY_COMMENT_DUPLICATE"

    second = await _create_post(owner, owner_headers, "A second, unrelated collector subject.")
    cross_post_comment = await visitor.post(
        f"/api/v1/community/posts/{second['id']}/comments",
        headers=visitor_headers,
        json=comment,
    )
    assert cross_post_comment.status_code == 201, cross_post_comment.text


async def test_review_signal_is_distinct_visible_and_requires_human_action(
    trust_context,
) -> None:
    owner, visitor, _anonymous, database, _settings, owner_headers, visitor_headers, _storage = (
        trust_context
    )
    post = await _create_post(
        owner,
        owner_headers,
        "!!!!!!!!",
    )
    await _make_moderator(database, "trust-visitor@example.com")

    queue = await visitor.get(
        "/api/v1/moderation/community-reports?status=open",
        headers=visitor_headers,
    )
    assert queue.status_code == 200, queue.text
    report = queue.json()["reports"][0]
    assert report["source"] == "automated"
    assert report["automated_rule"] == "low_information"
    assert report["reporter_present"] is False
    assert report["current_target"]["state"] == "available"
    assert "reporter_user_id" not in report
    assert (await visitor.get(f"/api/v1/community/posts/{post['id']}")).status_code == 200

    resolved = await visitor.post(
        f"/api/v1/moderation/community-reports/{report['id']}/resolve",
        headers=visitor_headers,
        json={"outcome": "no_action", "note": "Benign collector references."},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["outcome"] == "no_action"
    assert (await visitor.get(f"/api/v1/community/posts/{post['id']}")).status_code == 200


@pytest.mark.parametrize("kind", ["post", "comment"])
async def test_editing_flagged_content_does_not_duplicate_creation_audit(
    trust_context, kind: str
) -> None:
    owner, visitor, _, database, _, owner_headers, visitor_headers, _ = trust_context
    if kind == "post":
        resource = await _create_post(owner, owner_headers, "!!!!!!!!")
        client, headers, route = owner, owner_headers, "posts"
    else:
        post = await _create_post(owner, owner_headers, "Which year was this model released?")
        response = await visitor.post(
            f"/api/v1/community/posts/{post['id']}/comments",
            headers=visitor_headers,
            json={"body": "!!!!!!!!"},
        )
        assert response.status_code == 201, response.text
        resource = response.json()
        client, headers, route = visitor, visitor_headers, "comments"

    edited = await client.patch(
        f"/api/v1/community/{route}/{resource['id']}",
        headers=headers,
        json={
            "body": "????????",
            "expected_updated_at": resource["updated_at"],
        },
    )
    assert edited.status_code == 200, edited.text
    async with database.sessions() as session:
        report = (await session.scalars(select(CommunityContentReport))).one()
        assert report.automated_rule == "low_information"
        events = await session.scalars(
            select(AuditEvent).where(
                AuditEvent.action == "community.automated_review_created",
                AuditEvent.resource_id == report.id,
            )
        )
        assert events.one().metadata_json == {"rule": "low_information", "target_kind": kind}


async def test_delete_recreate_loop_routes_to_review_without_blocking_deletion(
    trust_context,
) -> None:
    owner, _visitor, _anonymous, database, _settings, owner_headers, _visitor_headers, _storage = (
        trust_context
    )
    for index in range(5):
        post = await _create_post(owner, owner_headers, f"Temporary collector post number {index}.")
        deleted = await owner.delete(f"/api/v1/community/posts/{post['id']}", headers=owner_headers)
        assert deleted.status_code == 204

    reviewed = await _create_post(owner, owner_headers, "A new post after several clean deletions.")
    async with database.sessions() as session:
        report = await session.scalar(
            select(CommunityContentReport).where(
                CommunityContentReport.post_id == UUID(str(reviewed["id"])),
                CommunityContentReport.source == "automated",
            )
        )
        assert report is not None
        assert report.automated_rule == "delete_recreate_loop"
    assert (await owner.get(f"/api/v1/community/posts/{reviewed['id']}")).status_code == 200


async def test_feature_off_on_cycle_preserves_existing_community_data(
    trust_context,
) -> None:
    owner, _visitor, _anonymous, database, settings, owner_headers, _visitor_headers, storage = (
        trust_context
    )
    post = await _create_post(
        owner, owner_headers, "Persistent content across an activation cycle."
    )

    disabled_app = create_app(
        settings=settings.model_copy(update={"community_network_enabled": False}),
        database=database,
        storage=storage,
    )
    async with AsyncClient(transport=ASGITransport(app=disabled_app), base_url=ORIGIN) as client:
        disabled = await client.get(f"/api/v1/community/posts/{post['id']}")
        assert disabled.status_code == 404

    enabled_app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=enabled_app), base_url=ORIGIN) as client:
        client.cookies.update(owner.cookies)
        restored = await client.get(f"/api/v1/community/posts/{post['id']}")
        assert restored.status_code == 200
        assert restored.json()["body"] == "Persistent content across an activation cycle."


async def test_first_external_link_is_rejected_without_creating_review(
    trust_context: TrustContext,
) -> None:
    owner, visitor, _, database, _, owner_headers, _, _ = trust_context
    await _make_moderator(database, "trust-visitor@example.com")
    for audience in ("followers", "public"):
        response = await owner.post(
            "/api/v1/community/posts",
            headers=owner_headers,
            json={"body": "Reference https://shop.example/one", "audience": audience},
        )
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "EXTERNAL_LINK_NOT_ALLOWED"
    assert (await visitor.get("/api/v1/moderation/community-reports")).json()["total"] == 0
    assert (await visitor.get("/api/v1/community/feed/latest")).json()["items"] == []


async def test_comment_duplicate_comparison_preserves_text_and_cross_thread_thanks(
    trust_context,
) -> None:
    owner, visitor, _, _, _, owner_headers, visitor_headers, _ = trust_context
    for i in range(3):
        post = await _create_post(owner, owner_headers, f"Фото модели {i}")
        path = f"/api/v1/community/posts/{post['id']}/comments"
        payload = {"body": "Спасибо!", "parent_comment_id": None}
        assert (await visitor.post(path, headers=visitor_headers, json=payload)).status_code == 201
    payload["body"] = "Спа\u200bсибо!"
    # Formatting controls are rejected at input validation, before assessment.
    assert (await visitor.post(path, headers=visitor_headers, json=payload)).status_code == 422
    payload["body"] = "СПАСИБО!"
    duplicate = await visitor.post(path, headers=visitor_headers, json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "COMMUNITY_COMMENT_DUPLICATE"


@pytest.mark.parametrize("with_links", [True, False])
async def test_public_campaign_needs_three_posts_and_one_author(
    trust_context, with_links: bool
) -> None:
    owner, visitor, reviewer, database, settings, owner_headers, visitor_headers, _ = trust_context
    await _independent_moderator(reviewer, database, settings)
    await _make_moderator(database, "trust-visitor@example.com")
    queue = "/api/v1/moderation/community-reports"
    paths = []
    for i in range(4):
        post = await _create_post(owner, owner_headers, f"Обсуждение модели {i}")
        paths.append(f"/api/v1/community/posts/{post['id']}/comments")
    text = "Пишите прямо сейчас, закажите доставку по всей стране"

    async def publish(index: int, link: str, *, same_author: bool = True) -> str:
        client, headers = (visitor, visitor_headers) if same_author else (owner, owner_headers)
        body = text + (" " + link if with_links else "")
        result = await client.post(
            paths[index], json={"body": body, "parent_comment_id": None}, headers=headers
        )
        if with_links:
            assert result.status_code == 422
            assert result.json()["detail"]["code"] == "EXTERNAL_LINK_NOT_ALLOWED"
            return ""
        assert result.status_code == 201, result.text
        assert "cross_post_repetition" not in result.text
        return str(result.json()["id"])

    await publish(0, "https://shop.example/one")
    await publish(1, "https://shop.example/two", same_author=False)
    await publish(2, "https://www.shop.example/three")
    if with_links:
        await publish(0, "https://shop.example/another")
        await publish(1, "https://other.example/four")
    assert (await reviewer.get(queue)).json()["total"] == 0
    await publish(3, "https://shop.example/final")
    page = (await reviewer.get(queue)).json()
    if with_links:
        assert page["total"] == 0
        return
    assert page["total"] == 1
    assert (await visitor.get(queue)).json()["total"] == 0
    signal = page["reports"][0]
    endpoint = f"{queue}/{signal['id']}"
    assert (await visitor.get(endpoint)).status_code == 404
    denied = await visitor.post(
        endpoint + "/resolve", headers=visitor_headers, json={"outcome": "no_action"}
    )
    assert denied.status_code == 404
    assert (await reviewer.get(queue)).json()["total"] == 1
    assert signal["automated_rule"] == "cross_post_repetition"
    assert signal["source"] == "automated" and signal["current_target"]["state"] == "available"
    assert "shop.example/one" not in str(signal)
    assert (await reviewer.get(queue + "?status=priority")).json()["total"] == 0


async def test_only_public_discussions_count_for_campaigns(trust_context) -> None:
    owner, visitor, _, database, _, owner_headers, _, _ = trust_context
    await _make_moderator(database, "trust-visitor@example.com")
    for n, audience in enumerate(["public", "followers", "public", "followers"]):
        post = await owner.post(
            "/api/v1/community/posts",
            headers=owner_headers,
            json={"body": f"Коллекция {n}", "audience": audience, "links": []},
        )
        assert post.status_code == 201
        result = await owner.post(
            f"/api/v1/community/posts/{post.json()['id']}/comments",
            headers=owner_headers,
            json={
                "body": "Пишите прямо сейчас и получите бесплатную доставку",
                "parent_comment_id": None,
            },
        )
        assert result.status_code == 201
    assert (await visitor.get("/api/v1/moderation/community-reports")).json()["total"] == 0


async def test_simultaneous_repetitions_do_not_escape_or_multiply_reviews(trust_context) -> None:
    owner, visitor, _, database, _, owner_headers, visitor_headers, _ = trust_context
    posts = [await _create_post(owner, owner_headers, f"Новая полка {n}") for n in range(5)]
    responses = await asyncio.gather(
        *[
            visitor.post(
                f"/api/v1/community/posts/{post['id']}/comments",
                headers=visitor_headers,
                json={
                    "body": "Купите недорого прямо сейчас, доставка по всей стране",
                    "parent_comment_id": None,
                },
            )
            for post in posts
        ]
    )
    assert all(r.status_code == 201 for r in responses)
    await _make_moderator(database, "trust-owner@example.com")
    page = (await owner.get("/api/v1/moderation/community-reports")).json()
    assert page["total"] == 3
    assert {row["automated_rule"] for row in page["reports"]} == {"cross_post_repetition"}


async def test_summary_groups_without_leaking_evidence_or_combining_decisions(
    trust_context,
) -> None:
    owner, visitor, reviewer, database, settings, owner_headers, visitor_headers, _ = trust_context
    post = await _create_post(
        owner,
        owner_headers,
        "!!!!!!!!",
    )
    result = await visitor.post(
        f"/api/v1/community/posts/{post['id']}/reports",
        headers=visitor_headers,
        json={"reason": "privacy_or_personal_information", "details": "Private reporter note"},
    )
    assert result.status_code == 201, result.text
    report = result.json()["report_id"]
    query = text(
        (Path(__file__).parents[2] / "scripts" / "community_moderation_summary.sql").read_text()
    )

    async def summary():
        async with database.sessions.begin() as session:
            await session.execute(text("SET TRANSACTION READ ONLY"))
            rows = (await session.execute(query)).mappings().all()
            return next(row for row in rows if row["channel"] == "post")

    initial = await summary()
    assert initial["pending_reports"] == 2
    assert (
        initial["automated_pending"] == initial["pending_targets"] == initial["urgent_targets"] == 1
    )
    assert initial["urgent_median_seconds"] is None
    assert all(
        value not in str(initial)
        for value in [report, post["id"], "Private reporter note", "https://"]
    )
    reviewer_headers = await _independent_moderator(reviewer, database, settings)
    resolved = await reviewer.post(
        f"/api/v1/moderation/community-reports/{report}/resolve",
        headers=reviewer_headers,
        json={"outcome": "no_action", "note": None},
    )
    assert resolved.status_code == 200, resolved.text
    after = await summary()
    assert after["pending_targets"] == after["pending_reports"] == 1
    assert after["urgent_targets"] == after["removals_30d"] == 0
    assert after["urgent_decisions_30d"] == 1
    assert after["urgent_p95_seconds"] == after["urgent_median_seconds"] >= 0


async def test_owner_reports_are_unavailable_without_affecting_other_interactions(
    trust_context,
) -> None:
    owner, visitor, _, database, _, owner_headers, visitor_headers, _ = trust_context
    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == "trust-owner@example.com"))
        assert user
        user.is_owner_admin = True
    post = await _create_post(
        owner,
        owner_headers,
        "!!!!!!!!",
    )
    path = f"/api/v1/community/posts/{post['id']}"
    view = await visitor.get(path)
    assert view.status_code == 200 and view.json()["can_report"] is False
    result = await owner.post(
        path + "/comments",
        headers=owner_headers,
        json={"body": "Details of this model", "parent_comment_id": None},
    )
    assert result.status_code == 201
    comment = result.json()
    assert (await visitor.get(path + "/comments")).json()["items"][0]["can_report"] is False
    for target in [path, f"/api/v1/community/comments/{comment['id']}"]:
        response = await visitor.post(
            target + "/reports", headers=visitor_headers, json={"reason": "spam", "details": None}
        )
        assert response.status_code == 403, response.text
    async with database.sessions() as session:
        assert await session.scalar(select(CommunityContentReport.id)) is None
    for action in ("reaction", "save"):
        added = await visitor.put(f"{path}/{action}", headers=visitor_headers, json={})
        assert added.is_success
        assert (await visitor.delete(f"{path}/{action}", headers=visitor_headers)).is_success
