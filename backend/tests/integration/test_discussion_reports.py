"""P6.6 private discussion-report eligibility, evidence, and isolation coverage."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_discussion_structure import _profile_author
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import _set_visibility
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CollectionItem,
    CommentMention,
    DiscussionReport,
    Notification,
    PublicProfile,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    SocialActivity,
)
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


def _report_path(comment_id: str) -> str:
    return f"/api/v1/comments/{comment_id}/reports"


def _state_params(*comment_ids: str) -> list[tuple[str, str]]:
    return [("comment_ids", comment_id) for comment_id in comment_ids]


@pytest.mark.integration
async def test_user_without_profile_reports_visible_root_and_reply_idempotently_and_privately(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="report-target@example.com",
        handle="report-target",
    )
    path = _comments_path("report-target", item)
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email="reported-author@example.com",
        handle="reported-author",
    )
    root = await client.post(
        path,
        headers=author_headers,
        json={"body": "<script>reported root</script> & evidence"},
    )
    assert root.status_code == 201
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=author_headers,
        json={"body": "Reported reply"},
    )
    assert reply.status_code == 201
    self_report = await client.post(
        _report_path(root.json()["id"]),
        headers=author_headers,
        json={"reason": "spam"},
    )
    assert self_report.status_code == 409
    assert self_report.json()["detail"]["code"] == "DISCUSSION_REPORT_SELF_NOT_ALLOWED"
    async with database.sessions() as session:
        social_activity_count = int(
            (await session.scalar(select(func.count()).select_from(SocialActivity))) or 0
        )
    await _logout(client, author_headers)

    reporter_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="private-reporter@example.com",
    )
    first = await client.post(
        _report_path(root.json()["id"]),
        headers=reporter_headers,
        json={"reason": "spam", "details": "  <script>plain evidence</script>\r\nURL  "},
    )
    assert first.status_code == 201
    assert first.json() == {"reported": True}
    duplicate = await client.post(
        _report_path(root.json()["id"]),
        headers=reporter_headers,
        json={"reason": "other", "details": "A different attempt"},
    )
    assert duplicate.status_code == 201
    assert duplicate.json() == {"reported": True}
    reported_reply = await client.post(
        _report_path(reply.json()["id"]),
        headers=reporter_headers,
        json={"reason": "privacy_or_personal_information"},
    )
    assert reported_reply.status_code == 201

    state = await client.get(
        "/api/v1/discussion-reports/state",
        headers=reporter_headers,
        params=_state_params(root.json()["id"], reply.json()["id"]),
    )
    assert state.status_code == 200
    assert set(state.json()) == {"reported_comment_ids"}
    assert set(state.json()["reported_comment_ids"]) == {root.json()["id"], reply.json()["id"]}
    forbidden = (
        "reason",
        "details",
        "reporter_user_id",
        "reported_body_snapshot",
        "reported_author",
        "report-count",
    )
    assert all(value not in state.text for value in forbidden)

    async with database.sessions() as session:
        reports = list(
            (
                await session.scalars(
                    select(DiscussionReport).order_by(DiscussionReport.created_at)
                )
            ).all()
        )
        assert len(reports) == 2
        root_report = next(
            report for report in reports if report.reported_comment_id == UUID(root.json()["id"])
        )
        assert root_report.reason == "spam"
        assert root_report.details == "<script>plain evidence</script>\nURL"
        assert root_report.reported_body_snapshot == "<script>reported root</script> & evidence"
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1
        assert (
            await session.scalar(select(func.count()).select_from(SocialActivity))
            == social_activity_count
        )
        assert await session.scalar(select(func.count()).select_from(CommentMention)) == 0

    await _logout(client, reporter_headers)
    foreign_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="foreign-report-state@example.com",
    )
    foreign_state = await client.get(
        "/api/v1/discussion-reports/state",
        headers=foreign_headers,
        params=_state_params(root.json()["id"], reply.json()["id"]),
    )
    assert foreign_state.status_code == 200
    assert foreign_state.json() == {"reported_comment_ids": []}


@pytest.mark.integration
async def test_report_validation_auth_csrf_and_target_eligibility_fail_closed(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="eligibility-owner@example.com",
        handle="eligibility-owner",
    )
    path = _comments_path("eligibility-owner", item)
    await _logout(client, owner_headers)
    root_headers = await _profile_author(
        client,
        database,
        settings,
        email="eligibility-root@example.com",
        handle="eligibility-root",
    )
    root = await client.post(path, headers=root_headers, json={"body": "Root later tombstoned"})
    await _logout(client, root_headers)
    reply_headers = await _profile_author(
        client,
        database,
        settings,
        email="eligibility-reply@example.com",
        handle="eligibility-reply",
    )
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=reply_headers,
        json={"body": "Visible reply"},
    )
    await _logout(client, reply_headers)
    reporter_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="eligibility-reporter@example.com",
    )
    await _logout(client, reporter_headers)
    assert (
        await client.post(_report_path(root.json()["id"]), json={"reason": "spam"})
    ).status_code == 401
    reporter_headers = await _login(client, email="eligibility-reporter@example.com")
    bad_csrf_headers = dict(reporter_headers)
    bad_csrf_headers[settings.csrf_header_name] = "invalid"
    assert (
        await client.post(
            _report_path(root.json()["id"]), headers=bad_csrf_headers, json={"reason": "spam"}
        )
    ).status_code == 403
    invalid_reason = await client.post(
        _report_path(root.json()["id"]),
        headers=reporter_headers,
        json={"reason": "future_category"},
    )
    assert invalid_reason.status_code == 422
    oversized_state = await client.get(
        "/api/v1/discussion-reports/state",
        headers=reporter_headers,
        params=_state_params(*([root.json()["id"]] * 51)),
    )
    assert oversized_state.status_code == 422
    other_without_context = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "other"}
    )
    assert other_without_context.status_code == 422
    spoof = await client.post(
        _report_path(root.json()["id"]),
        headers=reporter_headers,
        json={"reason": "spam", "reporter_user_id": str(UUID(int=1))},
    )
    assert spoof.status_code == 422

    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "eligibility-root")
        )
        owner_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "eligibility-owner")
        )
        assert root_profile is not None and owner_profile is not None
        root_profile.location = "Helsinki"
        owner_profile.location = "Helsinki"
        root_owner_id = root_profile.owner_user_id
        item_owner_id = owner_profile.owner_user_id
        for owner_id in (root_owner_id, item_owner_id):
            session.add(
                PublicProfilePublicationConsent(
                    user_id=owner_id,
                    document_version="2026-10-17",
                    fields_json=["display_name", "handle", "location"],
                    action="grant",
                )
            )

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=root_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    author_consent_missing = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert author_consent_missing.status_code == 404
    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=root_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
        session.add(
            PublicProfilePublicationConsent(
                user_id=item_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    owner_consent_missing = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert owner_consent_missing.status_code == 404
    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=item_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )

    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "eligibility-root")
        )
        assert root_profile is not None
        root_profile.status = PublicProfileStatus.INACTIVE
    inactive_author = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert inactive_author.status_code == 404
    async with database.sessions.begin() as session:
        root_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "eligibility-root")
        )
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert root_profile is not None and stored_item is not None
        root_profile.status = PublicProfileStatus.ACTIVE
        stored_item.lifecycle_status = "sold"
        stored_item.archived_at = utcnow()
    archived = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert archived.status_code == 404
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = utcnow()
        stored_item.purge_after = utcnow() + timedelta(days=30)
    recoverably_deleted = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert recoverably_deleted.status_code == 404
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = None
        stored_item.purge_after = None
        stored_item.archived_at = None
        stored_item.lifecycle_status = "owned"

    await _logout(client, reporter_headers)
    root_headers = await _login(client, email="eligibility-root@example.com")
    assert (
        await client.request(
            "DELETE",
            f"/api/v1/comments/{root.json()['id']}",
            headers=root_headers,
            json={},
        )
    ).status_code == 204
    await _logout(client, root_headers)
    reporter_headers = await _login(client, email="eligibility-reporter@example.com")
    tombstone = await client.post(
        _report_path(root.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert tombstone.status_code == 404
    visible_reply = await client.post(
        _report_path(reply.json()["id"]),
        headers=reporter_headers,
        json={"reason": "harassment_or_abuse"},
    )
    assert visible_reply.status_code == 201

    await _logout(client, reporter_headers)
    owner_headers = await _login(client, email="eligibility-owner@example.com")
    await _set_visibility(
        client,
        owner_headers,
        f"/api/v1/privacy/items/{item['id']}",
        "private",
    )
    await _logout(client, owner_headers)
    reporter_headers = await _login(client, email="eligibility-reporter@example.com")
    private = await client.post(
        _report_path(reply.json()["id"]), headers=reporter_headers, json={"reason": "spam"}
    )
    assert private.status_code == 404
    unknown = await client.post(
        _report_path(str(UUID(int=2))), headers=reporter_headers, json={"reason": "spam"}
    )
    assert unknown.status_code == 404


@pytest.mark.integration
async def test_report_evidence_survives_comment_edits_deletion_privacy_and_permanent_target_erasure(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email="evidence-owner@example.com",
        handle="evidence-owner",
    )
    path = _comments_path("evidence-owner", item)
    await _logout(client, owner_headers)
    author_headers = await _profile_author(
        client,
        database,
        settings,
        email="evidence-author@example.com",
        handle="evidence-author",
    )
    comment = await client.post(path, headers=author_headers, json={"body": "Original evidence"})
    await _logout(client, author_headers)
    reporter_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="evidence-reporter@example.com",
    )
    assert (
        await client.post(
            _report_path(comment.json()["id"]),
            headers=reporter_headers,
            json={"reason": "hate_or_discrimination"},
        )
    ).status_code == 201
    await _logout(client, reporter_headers)
    author_headers = await _login(client, email="evidence-author@example.com")
    assert (
        await client.patch(
            f"/api/v1/comments/{comment.json()['id']}",
            headers=author_headers,
            json={"body": "Edited current text"},
        )
    ).status_code == 200
    assert (
        await client.request(
            "DELETE",
            f"/api/v1/comments/{comment.json()['id']}",
            headers=author_headers,
            json={},
        )
    ).status_code == 204

    async with database.sessions.begin() as session:
        report = await session.scalar(select(DiscussionReport))
        assert report is not None
        assert report.reported_body_snapshot == "Original evidence"
        assert report.reason == "hate_or_discrimination"
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        await session.delete(stored_item)
    async with database.sessions() as session:
        report = await session.scalar(select(DiscussionReport))
        assert report is not None
        assert report.reported_comment_id is None
        assert report.collection_item_id is None
        assert report.reported_body_snapshot == "Original evidence"
