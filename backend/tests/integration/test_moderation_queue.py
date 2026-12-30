"""P6.8 moderation queue authorization, evidence, and action coverage."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_discussion_structure import _profile_author
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import _set_visibility
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    DiscussionReport,
    DiscussionReportResolution,
    Notification,
    PublicItemComment,
    User,
)

pytest_plugins = "tests.integration.test_public_collection_views"


async def _promote(
    database: Database,
    *,
    email: str,
    reviewer: bool = False,
) -> UUID:
    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_site_admin = True
        user.is_catalogue_reviewer = reviewer
        return user.id


async def _report_fixture(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    prefix: str,
    body: str = "Original reported evidence",
) -> tuple[dict[str, str], dict[str, object], dict[str, object], dict[str, object]]:
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email=f"{prefix}-owner@example.com",
        handle=f"{prefix}-owner",
    )
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email=f"{prefix}-author@example.com",
        handle=f"{prefix}-author",
    )
    root_response = await client.post(
        _comments_path(f"{prefix}-owner", item),
        headers=author_headers,
        json={"body": body},
    )
    assert root_response.status_code == 201
    root = root_response.json()
    await _logout(client, author_headers)
    reporter_headers = await sign_in_member(
        client,
        database,
        settings,
        email=f"{prefix}-reporter@example.com",
    )
    response = await client.post(
        f"/api/v1/comments/{root['id']}/reports",
        headers=reporter_headers,
        json={"reason": "harassment_or_abuse", "details": "Private report context"},
    )
    assert response.status_code == 201
    async with database.sessions() as session:
        report = await session.scalar(
            select(DiscussionReport).where(DiscussionReport.reported_comment_id == UUID(root["id"]))
        )
        assert report is not None
        report_id = str(report.id)
    return reporter_headers, item, root, {"id": report_id}


@pytest.mark.integration
async def test_queue_requires_effective_moderator_and_preserves_reviewer_separation(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    reporter_headers, _item, _root, report = await _report_fixture(
        client, database, settings, prefix="queue-auth"
    )
    await _logout(client, reporter_headers)
    assert (await client.get("/api/v1/moderation/reports")).status_code == 401
    reporter_headers = await _login(client, email="queue-auth-reporter@example.com")
    ordinary_detail = await client.get(
        f"/api/v1/moderation/reports/{report['id']}", headers=reporter_headers
    )
    assert ordinary_detail.status_code == 403
    ordinary_resolve = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=reporter_headers,
        json={"outcome": "no_action"},
    )
    assert ordinary_resolve.status_code == 403
    await _logout(client, reporter_headers)
    reviewer_headers = await _register_verify_login(
        client, database, settings, email="queue-reviewer@example.com"
    )
    async with database.sessions.begin() as session:
        reviewer = await session.scalar(
            select(User).where(User.email == "queue-reviewer@example.com")
        )
        assert reviewer is not None
        reviewer.is_catalogue_reviewer = True
    assert (
        await client.get("/api/v1/moderation/reports", headers=reviewer_headers)
    ).status_code == 403
    await _logout(client, reviewer_headers)

    moderator_headers = await _register_verify_login(
        client, database, settings, email="queue-moderator@example.com"
    )
    await _promote(database, email="queue-moderator@example.com")
    queue = await client.get("/api/v1/moderation/reports", headers=moderator_headers)
    assert queue.status_code == 200
    assert queue.json()["total"] == 1
    payload = queue.json()["reports"][0]
    assert payload["id"] == report["id"]
    assert payload["reported_body_snapshot"] == "Original reported evidence"
    assert payload["details"] == "Private report context"
    assert payload["reporter_present"] is True
    assert payload["current_target"]["state"] == "available"
    forbidden = (
        "reporter_user_id",
        "moderator_user_id",
        "email",
        "private_notes",
        "seller",
        "share_link",
    )
    assert all(field not in queue.text for field in forbidden)

    async with database.sessions.begin() as session:
        moderator = await session.scalar(
            select(User).where(User.email == "queue-moderator@example.com")
        )
        assert moderator is not None
        moderator.status = "disabled"
    assert (
        await client.get("/api/v1/moderation/reports", headers=moderator_headers)
    ).status_code == 401


@pytest.mark.integration
async def test_no_action_preserves_content_and_keeps_report_evidence_immutable(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    reporter_headers, item, root, report = await _report_fixture(
        client, database, settings, prefix="queue-no-action"
    )
    await _logout(client, reporter_headers)
    author_headers = await _login(client, email="queue-no-action-author@example.com")
    edited = await client.patch(
        f"/api/v1/comments/{root['id']}",
        headers=author_headers,
        json={"body": "Edited current public content"},
    )
    assert edited.status_code == 200
    await _logout(client, author_headers)
    moderator_headers = await sign_in_member(
        client, database, settings, email="queue-no-action-moderator@example.com"
    )
    moderator_id = await _promote(database, email="queue-no-action-moderator@example.com")
    detail = await client.get(
        f"/api/v1/moderation/reports/{report['id']}", headers=moderator_headers
    )
    assert detail.status_code == 200
    assert detail.json()["reported_body_snapshot"] == "Original reported evidence"
    assert detail.json()["current_target"]["body"] == "Edited current public content"
    resolved = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "no_action", "note": "  <script>private note</script>\r\nkept  "},
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolution"]["outcome"] == "no_action"
    assert resolved.json()["resolution"]["note"] == "<script>private note</script>\nkept"
    repeated = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "content_removed", "note": "must not overwrite"},
    )
    assert repeated.status_code == 200
    assert repeated.json()["resolution"]["outcome"] == "no_action"
    assert repeated.json()["resolution"]["note"] == "<script>private note</script>\nkept"
    assert (await client.get("/api/v1/moderation/reports", headers=moderator_headers)).json()[
        "total"
    ] == 0
    resolved_page = await client.get(
        "/api/v1/moderation/reports",
        headers=moderator_headers,
        params={"status": "resolved"},
    )
    assert resolved_page.json()["total"] == 1
    public = await client.get(_comments_path("queue-no-action-owner", item))
    assert public.json()["comments"][0]["body"] == "Edited current public content"
    async with database.sessions() as session:
        resolution = await session.scalar(select(DiscussionReportResolution))
        assert resolution is not None
        assert resolution.moderator_user_id == moderator_id
        assert (
            await session.scalar(select(func.count()).select_from(DiscussionReportResolution)) == 1
        )
        audits = list(
            (
                await session.scalars(
                    select(AuditEvent).where(
                        AuditEvent.action == "discussion_report.resolved",
                        AuditEvent.resource_id == UUID(str(report["id"])),
                    )
                )
            ).all()
        )
        assert len(audits) == 1
        assert "private note" not in str(audits[0].metadata_json)
    await _logout(client, moderator_headers)
    reporter_headers = await _login(client, email="queue-no-action-reporter@example.com")
    decisions = await client.get("/api/v1/me/moderation-decisions")
    assert decisions.json()[0]["channel"] == "discussion"
    assert "private note" not in decisions.text
    request = await client.post(
        f"/api/v1/me/moderation-decisions/discussion/{report['id']}/appeal",
        headers=reporter_headers,
        json={"basis": "missed_violation"},
    )
    assert request.status_code == 200
    await _logout(client, reporter_headers)
    second = await sign_in_member(client, database, settings, email="queue-second@example.com")
    await _promote(database, email="queue-second@example.com")
    result = await client.post(
        f"/api/v1/moderation/appeals/discussion/{report['id']}/decide",
        headers=second,
        json={"decision": "overturned", "explanation": "context_changed"},
    )
    assert result.status_code == 409
    assert (await client.get(_comments_path("queue-no-action-owner", item))).json()["comments"][0][
        "body"
    ] == "Edited current public content"


@pytest.mark.integration
async def test_content_removal_preserves_thread_and_same_target_reports(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    first_reporter_headers, item, root, first_report = await _report_fixture(
        client, database, settings, prefix="queue-remove"
    )
    await _logout(client, first_reporter_headers)
    reply_headers = await _profile_author(
        client,
        database,
        settings,
        email="queue-remove-reply@example.com",
        handle="queue-remove-reply",
    )
    reply = await client.post(
        f"/api/v1/comments/{root['id']}/replies",
        headers=reply_headers,
        json={"body": "Reply survives removal"},
    )
    assert reply.status_code == 201
    await _logout(client, reply_headers)
    second_reporter_headers = await sign_in_member(
        client, database, settings, email="queue-remove-reporter-two@example.com"
    )
    assert (
        await client.post(
            f"/api/v1/comments/{root['id']}/reports",
            headers=second_reporter_headers,
            json={"reason": "spam"},
        )
    ).status_code == 201
    async with database.sessions() as session:
        reports = list(
            (
                await session.scalars(
                    select(DiscussionReport)
                    .where(DiscussionReport.reported_comment_id == UUID(root["id"]))
                    .order_by(DiscussionReport.created_at, DiscussionReport.id)
                )
            ).all()
        )
        assert len(reports) == 2
        second_report_id = str(
            next(report.id for report in reports if str(report.id) != first_report["id"])
        )
        notification_count = int(
            (await session.scalar(select(func.count()).select_from(Notification))) or 0
        )
    await _logout(client, second_reporter_headers)
    moderator_headers = await sign_in_member(
        client, database, settings, email="queue-remove-moderator@example.com"
    )
    await _promote(database, email="queue-remove-moderator@example.com")
    removed = await client.post(
        f"/api/v1/moderation/reports/{first_report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "content_removed"},
    )
    assert removed.status_code == 200
    assert removed.json()["current_target"]["state"] == "moderation_removed"
    public = await client.get(_comments_path("queue-remove-owner", item))
    assert public.status_code == 200
    thread = public.json()["comments"][0]
    assert thread["kind"] == "unavailable"
    assert thread["replies"][0]["body"] == "Reply survives removal"
    assert "Original reported evidence" not in public.text
    await _logout(client, moderator_headers)
    author_headers = await _login(client, email="queue-remove-author@example.com")
    assert (
        await client.patch(
            f"/api/v1/comments/{root['id']}",
            headers=author_headers,
            json={"body": "Cannot restore by edit"},
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/comments/{root['id']}/replies",
            headers=author_headers,
            json={"body": "Cannot add reply"},
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/v1/comments/{root['id']}", headers=author_headers)
    ).status_code == 204
    await _logout(client, author_headers)
    moderator_headers = await _login(client, email="queue-remove-moderator@example.com")
    second = await client.get(
        f"/api/v1/moderation/reports/{second_report_id}", headers=moderator_headers
    )
    assert second.json()["resolution"] is None
    assert second.json()["current_target"]["state"] == "moderation_removed"
    second_resolution = await client.post(
        f"/api/v1/moderation/reports/{second_report_id}/resolve",
        headers=moderator_headers,
        json={"outcome": "content_removed"},
    )
    assert second_resolution.status_code == 200
    async with database.sessions() as session:
        stored = await session.get(PublicItemComment, UUID(root["id"]))
        assert stored is not None
        assert stored.deleted_at is not None
        assert stored.moderation_removed_at is not None
        assert stored.moderation_resolution_id is not None
        assert await session.scalar(select(func.count()).select_from(DiscussionReport)) == 2
        assert (
            await session.scalar(select(func.count()).select_from(DiscussionReportResolution)) == 2
        )
        assert (
            await session.scalar(select(func.count()).select_from(Notification))
            == notification_count
        )


@pytest.mark.integration
async def test_private_target_exposes_only_evidence_and_rejects_removal(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    reporter_headers, item, root, report = await _report_fixture(
        client, database, settings, prefix="queue-private"
    )
    await _logout(client, reporter_headers)
    owner_headers = await _login(client, email="queue-private-owner@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "private",
    )
    await _logout(client, owner_headers)
    moderator_headers = await _register_verify_login(
        client, database, settings, email="queue-private-moderator@example.com"
    )
    await _promote(database, email="queue-private-moderator@example.com", reviewer=True)
    detail = await client.get(
        f"/api/v1/moderation/reports/{report['id']}", headers=moderator_headers
    )
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["reported_body_snapshot"] == "Original reported evidence"
    assert payload["current_target"] == {
        "state": "unavailable",
        "kind": "root",
        "body": None,
        "edited_at": None,
        "author": None,
        "item_name": None,
        "item_route": None,
    }
    removal = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "content_removed"},
    )
    assert removal.status_code == 409
    assert removal.json()["detail"]["code"] == "MODERATION_TARGET_NOT_ACTIONABLE"
    no_action = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "no_action"},
    )
    assert no_action.status_code == 200
    async with database.sessions() as session:
        stored = await session.get(PublicItemComment, UUID(root["id"]))
        assert stored is not None
        assert stored.moderation_removed_at is None
        assert (
            await session.scalar(select(func.count()).select_from(DiscussionReportResolution)) == 1
        )


@pytest.mark.integration
async def test_queue_ordering_status_filters_and_page_bounds(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    first_headers, _first_item, _first_root, first_report = await _report_fixture(
        client, database, settings, prefix="queue-page-first"
    )
    await _logout(client, first_headers)
    second_headers, _second_item, _second_root, second_report = await _report_fixture(
        client, database, settings, prefix="queue-page-second"
    )
    await _logout(client, second_headers)
    moderator_headers = await _register_verify_login(
        client, database, settings, email="queue-page-moderator@example.com"
    )
    await _promote(database, email="queue-page-moderator@example.com")

    first_page = await client.get(
        "/api/v1/moderation/reports",
        headers=moderator_headers,
        params={"status": "open", "page": 1, "page_size": 1},
    )
    second_page = await client.get(
        "/api/v1/moderation/reports",
        headers=moderator_headers,
        params={"status": "open", "page": 2, "page_size": 1},
    )
    assert first_page.json()["total"] == 2
    assert first_page.json()["reports"][0]["id"] == first_report["id"]
    assert second_page.json()["reports"][0]["id"] == second_report["id"]
    priority = "/api/v1/moderation/reports?status=priority&page_size=1"
    pending = await client.get(priority, headers=moderator_headers)
    assert pending.status_code == 200
    assert pending.json()["total"] == 2
    assert pending.json()["reports"][0]["id"] == first_report["id"]

    resolved = await client.post(
        f"/api/v1/moderation/reports/{second_report['id']}/resolve",
        headers=moderator_headers,
        json={"outcome": "no_action"},
    )
    assert resolved.status_code == 200
    remaining = await client.get(priority, headers=moderator_headers)
    assert remaining.json()["total"] == 1
    assert remaining.json()["reports"][0]["id"] == first_report["id"]
    open_page = await client.get(
        "/api/v1/moderation/reports", headers=moderator_headers, params={"status": "open"}
    )
    resolved_page = await client.get(
        "/api/v1/moderation/reports", headers=moderator_headers, params={"status": "resolved"}
    )
    all_page = await client.get(
        "/api/v1/moderation/reports", headers=moderator_headers, params={"status": "all"}
    )
    assert [row["id"] for row in open_page.json()["reports"]] == [first_report["id"]]
    assert [row["id"] for row in resolved_page.json()["reports"]] == [second_report["id"]]
    assert all_page.json()["total"] == 2
    assert (
        await client.get(
            "/api/v1/moderation/reports",
            headers=moderator_headers,
            params={"page_size": 101},
        )
    ).status_code == 422


@pytest.mark.integration
async def test_discussion_reporter_is_not_their_own_reviewer(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, _, root, report = await _report_fixture(
        client, database, settings, prefix="independent"
    )
    await _promote(database, email="independent-reporter@example.com")
    queue = "/api/v1/moderation/reports"
    path = f"{queue}/{report['id']}"
    assert (await client.get(queue, headers=headers)).json()["total"] == 0
    assert (await client.get(path, headers=headers)).status_code == 404
    assert (
        await client.post(f"{path}/resolve", headers=headers, json={"outcome": "no_action"})
    ).status_code == 404
    limited = await client.post(
        f"{path}/posting-restrictions",
        headers=headers,
        json={"duration": "24h", "reason": "Repeated disruption"},
    )
    assert limited.status_code in {404, 409}
    await _logout(client, headers)
    other = await sign_in_member(client, database, settings, email="independent-review@example.com")
    await _promote(database, email="independent-review@example.com")
    assert (await client.get(path, headers=other)).status_code == 200
    async with database.sessions.begin() as session:
        user = await session.scalar(
            select(User).where(User.email == "independent-author@example.com")
        )
        assert user
        user.is_owner_admin = True
    assert (await client.get(path, headers=other)).status_code == 404
    new_report = await client.post(
        f"/api/v1/comments/{root['id']}/reports",
        headers=other,
        json={"reason": "spam", "details": None},
    )
    assert new_report.status_code == 404
