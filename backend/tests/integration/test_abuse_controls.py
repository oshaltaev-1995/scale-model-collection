"""P6.9 bounded posting restrictions and community mutation throttles."""

import asyncio
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_discussion_structure import _profile_author
from tests.integration.test_feed import _logout
from tests.integration.test_moderation_queue import _promote, _report_fixture
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    CommunityPostingRestriction,
    DiscussionReport,
    PublicItemComment,
    User,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


@pytest.mark.integration
async def test_report_scoped_restriction_blocks_post_and_edit_but_not_read_delete_or_report(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    reporter_headers, item, root, report = await _report_fixture(
        client, database, settings, prefix="abuse-restrict"
    )
    await _logout(client, reporter_headers)
    moderator_headers = await _register_verify_login(
        client, database, settings, email="abuse-restrict-moderator@example.com"
    )
    await _promote(database, email="abuse-restrict-moderator@example.com")
    imposed = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/posting-restrictions",
        headers=moderator_headers,
        json={"duration": "24h", "reason": "  repeated disruption  "},
    )
    assert imposed.status_code == 200, imposed.text
    payload = imposed.json()
    assert payload["author_restriction"] is not None
    assert payload["can_restrict_author"] is False
    assert "repeated disruption" not in imposed.text
    restriction_id = payload["author_restriction"]["id"]

    duplicate = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/posting-restrictions",
        headers=moderator_headers,
        json={"duration": "7d", "reason": "must not replace"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "COMMUNITY_RESTRICTION_CONFLICT"
    await _logout(client, moderator_headers)

    author_headers = await _login(client, email="abuse-restrict-author@example.com")
    own_state = await client.get("/api/v1/community/posting-restriction", headers=author_headers)
    assert own_state.status_code == 200
    assert set(own_state.json()) == {"restricted", "expires_at"}
    assert own_state.json()["restricted"] is True
    assert (
        await client.get(_comments_path("abuse-restrict-owner", item), headers=author_headers)
    ).status_code == 200
    blocked_post = await client.post(
        _comments_path("abuse-restrict-owner", item),
        headers=author_headers,
        json={"body": "blocked root"},
    )
    assert blocked_post.status_code == 403
    assert blocked_post.json()["detail"]["code"] == "COMMUNITY_POSTING_RESTRICTED"
    assert "expires_at" in blocked_post.json()["detail"]
    blocked_edit = await client.patch(
        f"/api/v1/comments/{root['id']}",
        headers=author_headers,
        json={"body": "blocked edit"},
    )
    assert blocked_edit.status_code == 403

    await _logout(client, author_headers)
    other_headers = await _profile_author(
        client,
        database,
        settings,
        email="abuse-restrict-other@example.com",
        handle="abuse-restrict-other",
    )
    foreign = await client.post(
        _comments_path("abuse-restrict-owner", item),
        headers=other_headers,
        json={"body": "reportable foreign comment"},
    )
    assert foreign.status_code == 201
    await _logout(client, other_headers)
    author_headers = await _login(client, email="abuse-restrict-author@example.com")
    report_while_restricted = await client.post(
        f"/api/v1/comments/{foreign.json()['id']}/reports",
        headers=author_headers,
        json={"reason": "spam"},
    )
    assert report_while_restricted.status_code == 201
    assert (
        await client.delete(f"/api/v1/comments/{root['id']}", headers=author_headers)
    ).status_code == 204
    await _logout(client, author_headers)

    moderator_headers = await _login(client, email="abuse-restrict-moderator@example.com")
    revoked = await client.post(
        f"/api/v1/moderation/posting-restrictions/{restriction_id}/revoke",
        headers=moderator_headers,
        json={},
    )
    assert revoked.status_code == 200
    assert revoked.json()["active"] is False
    await _logout(client, moderator_headers)
    author_headers = await _login(client, email="abuse-restrict-author@example.com")
    restored = await client.post(
        _comments_path("abuse-restrict-owner", item),
        headers=author_headers,
        json={"body": "posting restored"},
    )
    assert restored.status_code == 201

    async with database.sessions() as session:
        restriction = await session.get(CommunityPostingRestriction, UUID(restriction_id))
        assert restriction is not None
        assert restriction.reason == "repeated disruption"
        assert restriction.revoked_at is not None
        assert await session.scalar(select(func.count()).select_from(DiscussionReport)) == 2
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action.like("community_posting_restriction.%"),
                    AuditEvent.resource_id == restriction.id,
                )
            )
            == 2
        )


@pytest.mark.integration
async def test_post_rate_limit_is_shared_for_roots_and_replies_and_restriction_wins(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="abuse-rate-owner@example.com",
        handle="abuse-rate-owner",
    )
    root = await client.post(
        _comments_path("abuse-rate-owner", item),
        headers=owner_headers,
        json={"body": "existing root"},
    )
    assert root.status_code == 201
    async with database.sessions.begin() as session:
        user = await session.scalar(
            select(User).where(User.email == "abuse-rate-owner@example.com")
        )
        assert user is not None
        now = utcnow()
        for index in range(19):
            session.add(
                CommunityAbuseEvent(
                    id=uuid4(),
                    user_id=user.id,
                    event_type=CommunityAbuseEventType.DISCUSSION_POST_CREATED.value,
                    created_at=now - timedelta(seconds=index + 1),
                )
            )
        user_id = user.id
    limited = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=owner_headers,
        json={"body": "shared budget reply"},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "RATE_LIMITED"
    assert limited.json()["detail"]["retry_after_seconds"] > 0

    async with database.sessions.begin() as session:
        session.add(
            CommunityPostingRestriction(
                id=uuid4(),
                user_id=user_id,
                reason="private reason",
                starts_at=utcnow(),
                expires_at=utcnow() + timedelta(hours=24),
            )
        )
    restricted = await client.post(
        _comments_path("abuse-rate-owner", item),
        headers=owner_headers,
        json={"body": "restriction has precedence"},
    )
    assert restricted.status_code == 403
    assert restricted.json()["detail"]["code"] == "COMMUNITY_POSTING_RESTRICTED"
    assert (
        await client.delete(f"/api/v1/comments/{root.json()['id']}", headers=owner_headers)
    ).status_code == 204


@pytest.mark.integration
async def test_edit_rate_limit_is_independent_and_rolls_back_the_body(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    author_headers, item = await _public_item(
        client,
        database,
        settings,
        email="abuse-edit@example.com",
        handle="abuse-edit",
    )
    root = await client.post(
        _comments_path("abuse-edit", item),
        headers=author_headers,
        json={"body": "original body"},
    )
    assert root.status_code == 201
    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == "abuse-edit@example.com"))
        assert user is not None
        now = utcnow()
        for index in range(30):
            session.add(
                CommunityAbuseEvent(
                    id=uuid4(),
                    user_id=user.id,
                    event_type=CommunityAbuseEventType.DISCUSSION_COMMENT_EDITED.value,
                    created_at=now - timedelta(seconds=index + 1),
                )
            )
    limited = await client.patch(
        f"/api/v1/comments/{root.json()['id']}",
        headers=author_headers,
        json={"body": "must not commit"},
    )
    assert limited.status_code == 429
    async with database.sessions() as session:
        stored = await session.get(PublicItemComment, UUID(root.json()["id"]))
        assert stored is not None
        assert stored.body == "original body"


@pytest.mark.integration
async def test_report_limit_counts_only_new_successful_reports_and_duplicate_is_free(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="abuse-report-owner@example.com",
        handle="abuse-report-owner",
    )
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email="abuse-report-author@example.com",
        handle="abuse-report-author",
    )
    comments = []
    for index in range(2):
        response = await client.post(
            _comments_path("abuse-report-owner", item),
            headers=author_headers,
            json={"body": f"report target {index}"},
        )
        assert response.status_code == 201
        comments.append(response.json())
    await _logout(client, author_headers)
    reporter_headers = await sign_in_member(
        client, database, settings, email="abuse-report-reporter@example.com"
    )
    first, concurrent_duplicate = await asyncio.gather(
        client.post(
            f"/api/v1/comments/{comments[0]['id']}/reports",
            headers=reporter_headers,
            json={"reason": "spam"},
        ),
        client.post(
            f"/api/v1/comments/{comments[0]['id']}/reports",
            headers=reporter_headers,
            json={"reason": "harassment_or_abuse"},
        ),
    )
    assert first.status_code == 201
    assert concurrent_duplicate.status_code == 201
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DiscussionReport)) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(
                    CommunityAbuseEvent.event_type
                    == CommunityAbuseEventType.DISCUSSION_REPORT_CREATED.value
                )
            )
            == 1
        )
    async with database.sessions.begin() as session:
        reporter = await session.scalar(
            select(User).where(User.email == "abuse-report-reporter@example.com")
        )
        assert reporter is not None
        for index in range(9):
            session.add(
                CommunityAbuseEvent(
                    id=uuid4(),
                    user_id=reporter.id,
                    event_type=CommunityAbuseEventType.DISCUSSION_REPORT_CREATED.value,
                    created_at=utcnow() - timedelta(seconds=index + 1),
                )
            )
    duplicate = await client.post(
        f"/api/v1/comments/{comments[0]['id']}/reports",
        headers=reporter_headers,
        json={"reason": "other", "details": "must not replace"},
    )
    assert duplicate.status_code == 201
    limited = await client.post(
        f"/api/v1/comments/{comments[1]['id']}/reports",
        headers=reporter_headers,
        json={"reason": "spam"},
    )
    assert limited.status_code == 429
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DiscussionReport)) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(
                    CommunityAbuseEvent.event_type
                    == CommunityAbuseEventType.DISCUSSION_REPORT_CREATED.value
                )
            )
            == 10
        )
