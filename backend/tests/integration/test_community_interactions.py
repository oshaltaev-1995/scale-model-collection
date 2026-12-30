"""COMMUNITY-2 interaction, privacy, reports, notifications, and moderation acceptance."""

import json
import zipfile
from collections.abc import AsyncIterator
from decimal import Decimal
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_community_posts import _create_profile
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_public_exchange import _catalogue, _item
from tests.integration.test_public_showcase_photos import (
    _save_photos,
    _upload_gps_photo,
    _write_collection,
)

from scale_model_collection.account_erasure import permanently_erase_account
from scale_model_collection.community_media import process_post_media
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuthorRecommendationPreference,
    AuthorRecommendationPreferenceKind,
    CollectionItem,
    CollectionItemExchangeOffer,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    CommunityContentReport,
    ExportJob,
    InterestTerm,
    Media,
    Notification,
    PostImpression,
    PostMedia,
    PostViewerPreference,
    PostViewerPreferenceKind,
    PublicProfile,
    PublicProfilePublicationConsent,
    PublicShowcasePhoto,
    User,
    UserBlock,
    UserInterestSignal,
)
from scale_model_collection.portable_export import generate_export
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def interaction_context() -> AsyncIterator[
    tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ]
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
        await connection.execute(text("TRUNCATE users, background_jobs RESTART IDENTITY CASCADE"))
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
            email="interaction-owner@example.com",
            handle="interaction-owner",
        )
        visitor_headers = await _create_profile(
            visitor,
            database,
            settings,
            email="interaction-visitor@example.com",
            handle="interaction-visitor",
        )
        yield owner, visitor, anonymous, database, settings, owner_headers, visitor_headers, storage
    await database.dispose()


async def _post(owner: AsyncClient, headers: dict[str, str]) -> dict[str, object]:
    response = await owner.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": "A calm collector note.", "audience": "public", "links": []},
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.integration
async def test_reactions_comments_saves_privacy_and_block_inheritance(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:
    owner, visitor, _anonymous, database, _settings, owner_headers, visitor_headers, _storage = (
        interaction_context
    )
    post = await _post(owner, owner_headers)
    post_id = post["id"]

    for _attempt in range(2):
        reacted = await visitor.put(
            f"/api/v1/community/posts/{post_id}/reaction", headers=visitor_headers, json={}
        )
        assert reacted.status_code == 200, reacted.text
        assert reacted.json() == {"viewer_reacted": True, "reaction_count": 1}
    for _attempt in range(2):
        removed = await visitor.delete(
            f"/api/v1/community/posts/{post_id}/reaction", headers=visitor_headers
        )
        assert removed.status_code == 200
        assert removed.json() == {"viewer_reacted": False, "reaction_count": 0}

    root = await visitor.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=visitor_headers,
        json={"body": "A precise observation.", "parent_comment_id": None},
    )
    assert root.status_code == 201, root.text
    reply = await owner.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=owner_headers,
        json={"body": "Thank you for the detail.", "parent_comment_id": root.json()["id"]},
    )
    assert reply.status_code == 201, reply.text
    nested = await visitor.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=visitor_headers,
        json={"body": "Too deep", "parent_comment_id": reply.json()["id"]},
    )
    assert nested.status_code == 422
    assert nested.json()["detail"]["code"] == "COMMUNITY_REPLY_INVALID"

    edited = await visitor.patch(
        f"/api/v1/community/comments/{root.json()['id']}",
        headers=visitor_headers,
        json={
            "body": "A revised precise observation.",
            "expected_updated_at": root.json()["updated_at"],
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["edited_at"] is not None
    assert (
        await visitor.delete(
            f"/api/v1/community/comments/{root.json()['id']}", headers=visitor_headers
        )
    ).status_code == 204
    comments = await visitor.get(f"/api/v1/community/posts/{post_id}/comments")
    assert comments.status_code == 200
    by_id = {row["id"]: row for row in comments.json()["items"]}
    assert by_id[root.json()["id"]]["state"] == "deleted"
    assert by_id[root.json()["id"]]["body"] is None
    assert by_id[reply.json()["id"]]["body"] == "Thank you for the detail."

    first_save = await visitor.put(
        f"/api/v1/community/posts/{post_id}/save", headers=visitor_headers, json={}
    )
    second_save = await visitor.put(
        f"/api/v1/community/posts/{post_id}/save", headers=visitor_headers, json={}
    )
    assert first_save.status_code == second_save.status_code == 200
    assert first_save.json()["saved_id"] == second_save.json()["saved_id"]
    saved = await visitor.get("/api/v1/community/saved", headers=visitor_headers)
    assert saved.status_code == 200, saved.text
    assert saved.json()["items"][0]["post"]["id"] == post_id

    update = await owner.patch(
        f"/api/v1/community/posts/{post_id}",
        headers=owner_headers,
        json={"expected_updated_at": post["updated_at"], "audience": "followers"},
    )
    assert update.status_code == 200, update.text
    saved_hidden = await visitor.get("/api/v1/community/saved", headers=visitor_headers)
    assert saved_hidden.json()["items"][0]["available"] is False
    assert saved_hidden.json()["items"][0]["post"] is None
    assert (
        await visitor.delete(
            f"/api/v1/community/saved/{first_save.json()['saved_id']}",
            headers=visitor_headers,
        )
    ).status_code == 200

    async with database.sessions.begin() as session:
        owner_user = await session.scalar(
            select(User).where(User.email == "interaction-owner@example.com")
        )
        visitor_user = await session.scalar(
            select(User).where(User.email == "interaction-visitor@example.com")
        )
        assert owner_user is not None and visitor_user is not None
        session.add(UserBlock(blocker_user_id=owner_user.id, blocked_user_id=visitor_user.id))
    blocked = await visitor.get(f"/api/v1/community/posts/{post_id}")
    assert blocked.status_code == 404


@pytest.mark.integration
async def test_reports_moderation_evidence_and_notifications(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:
    owner, visitor, reviewer, database, settings, owner_headers, visitor_headers, _storage = (
        interaction_context
    )
    post = await _post(owner, owner_headers)
    post_id = post["id"]
    comment = await visitor.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=visitor_headers,
        json={"body": "A reportable comment.", "parent_comment_id": None},
    )
    assert comment.status_code == 201

    notifications = await owner.get("/api/v1/notifications", headers=owner_headers)
    assert notifications.status_code == 200, notifications.text
    assert notifications.json()["notifications"][0]["notification_type"] == (
        "community_post_comment_created"
    )
    assert notifications.json()["notifications"][0]["source"]["post_id"] == post_id
    assert notifications.json()["notifications"][0]["source"]["route"] == (
        f"/community/posts/{post_id}#discussion"
    )
    assert (await owner.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}

    async with database.sessions.begin() as session:
        visitor_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "interaction-visitor")
        )
        assert visitor_profile is not None
        visitor_profile.location = "Helsinki"
        visitor_user_id = visitor_profile.owner_user_id
        session.add(
            PublicProfilePublicationConsent(
                user_id=visitor_user_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=visitor_user_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )

    suppressed = await owner.get("/api/v1/notifications", headers=owner_headers)
    assert suppressed.json()["notifications"][0]["kind"] == "unavailable"
    assert set(suppressed.json()["notifications"][0]) == {
        "kind",
        "id",
        "created_at",
        "read_at",
        "is_read",
    }
    assert "interaction-visitor" not in suppressed.text
    assert "Helsinki" not in suppressed.text
    assert (await owner.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 0}
    mark_suppressed = await owner.put(
        "/api/v1/notifications/read-all", headers=owner_headers, json={}
    )
    assert mark_suppressed.json() == {"marked_read": 0, "unread_count": 0}
    async with database.sessions() as session:
        stored_notification = await session.scalar(select(Notification))
        assert stored_notification is not None
        assert stored_notification.read_at is None

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=visitor_user_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    restored = await owner.get("/api/v1/notifications", headers=owner_headers)
    assert restored.json()["notifications"][0]["kind"] == "notification"
    assert (await owner.get("/api/v1/notifications/unread-count")).json() == {"unread_count": 1}

    own_report = await owner.post(
        f"/api/v1/community/posts/{post_id}/reports",
        headers=owner_headers,
        json={"reason": "spam", "details": None},
    )
    assert own_report.status_code == 403
    first = await visitor.post(
        f"/api/v1/community/posts/{post_id}/reports",
        headers=visitor_headers,
        json={"reason": "privacy_or_personal_information", "details": "Review this."},
    )
    duplicate = await visitor.post(
        f"/api/v1/community/posts/{post_id}/reports",
        headers=visitor_headers,
        json={"reason": "privacy_or_personal_information", "details": "Review this."},
    )
    assert first.status_code == duplicate.status_code == 201
    assert first.json()["report_id"] == duplicate.json()["report_id"]
    assert first.json()["created"] is True
    assert duplicate.json()["created"] is False

    comment_report = await owner.post(
        f"/api/v1/community/comments/{comment.json()['id']}/reports",
        headers=owner_headers,
        json={"reason": "spam", "details": None},
    )
    assert comment_report.status_code == 201, comment_report.text
    urgent = "/api/v1/moderation/community-reports?status=priority&limit=1"
    assert (await visitor.get(urgent, headers=visitor_headers)).status_code == 403

    reviewer_email = "interaction-reviewer@example.com"
    reviewer_headers = await _create_profile(
        reviewer, database, settings, email=reviewer_email, handle="independent-reviewer"
    )
    async with database.sessions.begin() as session:
        moderators = (
            await session.scalars(
                select(User).where(
                    User.email.in_(
                        [
                            "interaction-owner@example.com",
                            "interaction-visitor@example.com",
                            reviewer_email,
                        ]
                    )
                )
            )
        ).all()
        assert len(moderators) == 3
        for moderator in moderators:
            moderator.is_site_admin = True

    # Each admin is the author in one case and the complainant in the other.
    base = "/api/v1/moderation/community-reports"
    parties = ((owner, owner_headers), (visitor, visitor_headers))
    report_ids = {first.json()["report_id"], comment_report.json()["report_id"]}
    for party, headers in parties:
        for status in ("open", "priority", "all"):
            hidden = await party.get(base, params={"status": status})
            assert hidden.status_code == 200
            assert hidden.json() == {"reports": [], "total": 0, "next_cursor": None}
        for report_id in report_ids:
            detail = await party.get(f"{base}/{report_id}")
            denied = await party.post(
                f"{base}/{report_id}/resolve", headers=headers, json={"outcome": "no_action"}
            )
            for response in (detail, denied):
                assert response.status_code == 404
                assert response.json()["detail"]["code"] == "COMMUNITY_REPORT_NOT_FOUND"

    queue = await reviewer.get(base, params={"status": "open"})
    assert queue.status_code == 200, queue.text
    assert queue.json()["total"] == 2
    assert {row["id"] for row in queue.json()["reports"]} == report_ids
    report = next(row for row in queue.json()["reports"] if row["id"] == first.json()["report_id"])
    # The newer spam report must not displace the older privacy report.
    priority = await reviewer.get(urgent, headers=reviewer_headers)
    assert priority.status_code == 200
    assert priority.json()["total"] == 1
    assert priority.json()["next_cursor"] is None
    assert [row["id"] for row in priority.json()["reports"]] == [report["id"]]
    assert report["evidence_body"] == "A calm collector note."
    assert report["current_target"]["state"] == "available"
    assert "reporter_user_id" not in report

    comment_path = f"{base}/{comment_report.json()['report_id']}"
    assert (await reviewer.get(comment_path)).status_code == 200
    cleared = await reviewer.post(
        comment_path + "/resolve", headers=reviewer_headers, json={"outcome": "no_action"}
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["outcome"] == "no_action"
    resolved = await reviewer.post(
        f"{base}/{report['id']}/resolve",
        headers=reviewer_headers,
        json={"outcome": "content_removed", "note": "Minimum necessary removal."},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["outcome"] == "content_removed"
    assert (await reviewer.get(urgent, headers=reviewer_headers)).json()["total"] == 0
    assert resolved.json()["current_target"]["state"] == "moderation_removed"
    assert (await owner.get(f"/api/v1/community/posts/{post_id}")).status_code == 404
    reviewed = await reviewer.get(base, params={"status": "resolved"})
    assert {row["id"] for row in reviewed.json()["reports"]} == report_ids
    for party, _ in parties:
        hidden = await party.get(base, params={"status": "resolved"})
        assert hidden.status_code == 200
        assert hidden.json() == {"reports": [], "total": 0, "next_cursor": None}


@pytest.mark.integration
async def test_community_account_export_and_erasure_are_current_safe(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:
    owner, visitor, _anonymous, database, settings, owner_headers, visitor_headers, storage = (
        interaction_context
    )
    post = await _post(owner, owner_headers)
    post_id = post["id"]
    assert (
        await visitor.put(
            f"/api/v1/community/posts/{post_id}/reaction", headers=visitor_headers, json={}
        )
    ).status_code == 200
    assert (
        await visitor.put(
            f"/api/v1/community/posts/{post_id}/save", headers=visitor_headers, json={}
        )
    ).status_code == 200
    comment = await visitor.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=visitor_headers,
        json={"body": "Exported Community comment.", "parent_comment_id": None},
    )
    assert comment.status_code == 201, comment.text
    automated_comment = await visitor.post(
        f"/api/v1/community/posts/{post_id}/comments",
        headers=visitor_headers,
        json={
            "body": "!!!!!!!!!!",
            "parent_comment_id": None,
        },
    )
    assert automated_comment.status_code == 201, automated_comment.text
    automated_comment_id = UUID(automated_comment.json()["id"])
    report = await visitor.post(
        f"/api/v1/community/posts/{post_id}/reports",
        headers=visitor_headers,
        json={"reason": "spam", "details": "Bounded submitted details."},
    )
    assert report.status_code == 201, report.text

    async with database.sessions.begin() as session:
        visitor_user = await session.scalar(
            select(User).where(User.email == "interaction-visitor@example.com")
        )
        assert visitor_user is not None
        visitor_user_id = visitor_user.id
        automated_report = await session.scalar(
            select(CommunityContentReport).where(
                CommunityContentReport.comment_id == automated_comment_id,
                CommunityContentReport.source == "automated",
            )
        )
        assert automated_report is not None
        assert automated_report.reporter_user_id is None
        assert automated_report.automated_rule == "low_information"
        automated_report_id = automated_report.id
        term = await session.scalar(
            select(InterestTerm).where(
                InterestTerm.namespace == "scale-model",
                InterestTerm.kind == "scale",
                InterestTerm.stable_key == "1:87",
            )
        )
        if term is None:
            term = InterestTerm(namespace="scale-model", kind="scale", stable_key="1:87")
            session.add(term)
            await session.flush()
        session.add(
            UserInterestSignal(
                user_id=visitor_user_id,
                term_id=term.id,
                source_kind="collection",
                evidence_count=1,
                strength=Decimal("5.000"),
                profile_version=1,
            )
        )
        owner_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "interaction-owner")
        )
        assert owner_profile is not None
        session.add_all(
            [
                PostViewerPreference(
                    viewer_user_id=visitor_user_id,
                    post_id=UUID(post_id),
                    kind=PostViewerPreferenceKind.NOT_INTERESTED,
                ),
                AuthorRecommendationPreference(
                    viewer_user_id=visitor_user_id,
                    author_public_profile_id=owner_profile.id,
                    kind=AuthorRecommendationPreferenceKind.SUPPRESS,
                ),
                PostImpression(
                    viewer_user_id=visitor_user_id,
                    post_id=UUID(post_id),
                    delivery_id=uuid4(),
                    feed_source="for_you",
                    ranking_version="for-you-v2",
                    delivered_position=1,
                    observed_at=utcnow(),
                ),
            ]
        )
    created = await visitor.post(
        "/api/v1/exports",
        headers=visitor_headers,
        json={
            "scope": "all",
            "collection_id": None,
            "output_kind": "account_data",
            "locale": "en",
        },
    )
    assert created.status_code == 201, created.text
    export_id = UUID(created.json()["id"])
    assert (
        await generate_export(
            database.sessions,
            storage,
            settings,
            export_id=export_id,
            owner_user_id=visitor_user_id,
        )
        == "export-created"
    )
    async with database.sessions() as session:
        export = await session.get(ExportJob, export_id)
        assert export is not None and export.storage_key is not None
        archive_bytes = storage.objects[export.storage_key]
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        payload = json.loads(archive.read("account-data.json"))
    community = payload["community"]
    assert community["posts"] == []
    assert {row["body"] for row in community["comments"]} == {
        "Exported Community comment.",
        "!!!!!!!!!!",
    }
    assert community["reactions"][0]["post_id"] == post_id
    assert community["saved_posts"][0]["post_id"] == post_id
    assert community["submitted_reports"][0]["reason"] == "spam"
    assert len(community["submitted_reports"]) == 1
    assert community["submitted_reviews"] == []
    assert community["recommendation_preferences"]["posts"][0]["kind"] == "not_interested"
    assert community["recommendation_preferences"]["authors"][0] == {
        "handle": "interaction-owner",
        "kind": "suppress",
        "created_at": community["recommendation_preferences"]["authors"][0]["created_at"],
        "updated_at": community["recommendation_preferences"]["authors"][0]["updated_at"],
    }
    assert community["recommendation_impressions"]["retained_count"] == 1
    assert community["recommendation_impressions"]["raw_events_included"] is False
    serialized = json.dumps(community)
    assert "evidence_body" not in serialized
    assert "moderator_note" not in serialized

    erased = await permanently_erase_account(
        database.sessions,
        storage,
        settings,
        user_id=visitor_user_id,
        confirmation=f"ERASE:{visitor_user_id}",
        operator_label="community-2-test",
        reason="Community erasure integration test",
    )
    assert erased.comments_anonymized == 2
    comments = await owner.get(f"/api/v1/community/posts/{post_id}/comments", headers=owner_headers)
    assert comments.status_code == 200, comments.text
    assert all(
        row["author"]
        == {
            "state": "erased",
            "handle": None,
            "display_name": None,
        }
        for row in comments.json()["items"]
    )
    refreshed = await owner.get(f"/api/v1/community/posts/{post_id}", headers=owner_headers)
    assert refreshed.status_code == 200
    assert refreshed.json()["reaction_count"] == 0
    async with database.sessions() as session:
        retained_automated_report = await session.get(CommunityContentReport, automated_report_id)
        assert retained_automated_report is not None
        assert retained_automated_report.reporter_user_id is None
        assert retained_automated_report.reported_author_public_profile_id is None
        assert retained_automated_report.source == "automated"
        assert retained_automated_report.automated_rule == "low_information"
        assert retained_automated_report.evidence_body == ("!!!!!!!!!!")
        assert (
            await session.scalar(
                select(UserInterestSignal).where(UserInterestSignal.user_id == visitor_user_id)
            )
            is None
        )
        assert (
            await session.scalar(
                select(PostImpression).where(PostImpression.viewer_user_id == visitor_user_id)
            )
            is None
        )
        assert (
            await session.scalar(
                select(PostViewerPreference).where(
                    PostViewerPreference.viewer_user_id == visitor_user_id
                )
            )
            is None
        )
        assert (
            await session.scalar(
                select(AuthorRecommendationPreference).where(
                    AuthorRecommendationPreference.viewer_user_id == visitor_user_id
                )
            )
            is None
        )


@pytest.mark.integration
async def test_community_interaction_rate_limit_is_shared_and_neutral(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:
    owner, visitor, _anonymous, database, _settings, owner_headers, visitor_headers, _storage = (
        interaction_context
    )
    post = await _post(owner, owner_headers)
    async with database.sessions.begin() as session:
        visitor_id = await session.scalar(
            select(User.id).where(User.email == "interaction-visitor@example.com")
        )
        assert visitor_id is not None
        session.add_all(
            CommunityAbuseEvent(
                id=uuid4(),
                user_id=visitor_id,
                event_type=CommunityAbuseEventType.COMMUNITY_REACTION_CHANGED.value,
                created_at=utcnow(),
            )
            for _index in range(60)
        )
    limited = await visitor.put(
        f"/api/v1/community/posts/{post['id']}/reaction",
        headers=visitor_headers,
        json={},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "COMMUNITY_RATE_LIMITED"


@pytest.mark.integration
async def test_profile_report_independent_review(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:

    owner, visitor, mod, db, settings, oh, vh, storage = interaction_context
    path = "/api/v1/community/reports/profile/interaction-owner"
    payload = {"reason": "spam"}
    assert (await owner.post(path, headers=oh, json=payload)).status_code in (403, 404)
    first = await visitor.post(path, headers=vh, json=payload)
    assert first.status_code == 201, first.text
    report_id = first.json()["report_id"]
    assert (await visitor.post(path, headers=vh, json=payload)).json()["created"] is False
    mh = await _create_profile(mod, db, settings, email="one@example.com", handle="review-one")
    app = create_app(settings=settings, database=db, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other:
        rh = await _create_profile(
            other, db, settings, email="two@example.com", handle="review-two"
        )
        async with db.sessions.begin() as session:
            for moderator in await session.scalars(
                select(User).where(User.email.in_(["one@example.com", "two@example.com"]))
            ):
                moderator.is_site_admin = True
        original = f"/api/v1/moderation/community-reports/{report_id}"
        resolved = await mod.post(
            original + "/resolve", headers=mh, json={"outcome": "no_action", "note": None}
        )
        assert resolved.status_code == 200, resolved.text
        private = "/api/v1/me/moderation-decisions"
        own = await visitor.get(private, headers=vh)
        assert own.json()[0]["report_id"] == report_id
        assert "reporter" not in own.text and "interaction-owner" not in own.text
        appeal = f"{private}/community/{report_id}/appeal"
        basis = {"basis": "missed_violation"}
        assert (await owner.post(appeal, headers=oh, json=basis)).status_code == 404
        for _ in range(2):
            assert (await visitor.post(appeal, headers=vh, json=basis)).status_code == 200
        queue = "/api/v1/moderation/appeals"
        assert (await visitor.get(queue, headers=vh)).status_code == 403
        assert len((await other.get(queue, headers=rh)).json()) == 1
        decide = f"{queue}/community/{report_id}/decide"
        verdict = {"decision": "overturned", "explanation": "context_changed"}
        # Even with admin rights the author, complainant and first resolver are conflicted.
        async with db.sessions.begin() as session:
            for party in await session.scalars(
                select(User).where(
                    User.email.in_(
                        ["interaction-owner@example.com", "interaction-visitor@example.com"]
                    )
                )
            ):
                party.is_site_admin = True
        for actor, headers in ((mod, mh), (owner, oh), (visitor, vh)):
            assert (await actor.get(queue, headers=headers)).json()[0]["may_review"] is False
            denied = await actor.post(decide, headers=headers, json=verdict)
            assert denied.status_code == 403
            assert denied.json()["detail"]["code"] == "MODERATION_REVIEW_CONFLICT"
        done = await other.post(decide, headers=rh, json=verdict)
        assert done.status_code == 200, done.text
        assert done.json()["explanation"] == "context_changed"
        assert (await other.post(decide, headers=rh, json=verdict)).status_code == 409
        assert (await visitor.get(private, headers=vh)).json()[0]["decision"] == "overturned"
        async with db.sessions() as session:
            assert (
                await session.scalar(
                    select(PublicProfile.status).where(PublicProfile.handle == "interaction-owner")
                )
                == "inactive"
            )
            assert (
                await session.scalar(
                    select(CommunityContentReport.outcome).where(
                        CommunityContentReport.id == UUID(report_id)
                    )
                )
                == "no_action"
            )


@pytest.mark.integration
async def test_isolated_photo_report(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:

    owner, visitor, anonymous, database, settings, headers, vh, storage = interaction_context
    post_id = (await _post(owner, headers))["id"]
    intent = await owner.post(
        f"/api/v1/community/posts/{post_id}/media/upload-intent",
        headers=headers,
        json={"filename": "model.png", "media_type": "image/png"},
    )
    assert intent.status_code == 201, intent.text
    media_id = UUID(intent.json()["media_id"])
    upload_key = intent.json()["upload"]["fields"]["key"]
    image = Image.new("RGB", (900, 700), color=(48, 82, 70))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    storage.objects[upload_key] = buffer.getvalue()
    finalized = await owner.post(
        f"/api/v1/community/posts/media/{media_id}/finalize",
        headers=headers,
    )
    assert finalized.status_code == 200, finalized.text
    async with database.sessions() as session:
        media = await session.get(PostMedia, media_id)
        assert media is not None and media.owner_user_id is not None
        owner_id = media.owner_user_id
    assert (
        await process_post_media(
            database.sessions,
            storage,
            settings,
            media_id=media_id,
            owner_user_id=owner_id,
        )
        == "post-media-ready"
    )

    path = f"/api/v1/community/reports/post_photo/{media_id}"
    report = await visitor.post(
        path, headers=vh, json={"reason": "privacy_or_personal_information"}
    )
    assert report.status_code == 201, report.text
    mh = await _create_profile(
        anonymous, database, settings, email="one@example.com", handle="review-one"
    )
    async with database.sessions.begin() as session:
        moderator = await session.scalar(select(User).where(User.email == "one@example.com"))
        assert moderator
        moderator.is_site_admin = True
    report_id = report.json()["report_id"]
    result = await anonymous.post(
        f"/api/v1/moderation/community-reports/{report_id}/resolve",
        headers=mh,
        json={"outcome": "content_removed", "note": "Photo only"},
    )
    assert result.status_code == 200, result.text
    detail = await visitor.get(f"/api/v1/community/posts/{post_id}", headers=vh)
    assert detail.status_code == 200 and detail.json()["media"] == []
    assert (await owner.get("/api/v1/me/moderation-decisions", headers=headers)).json()[0][
        "kind"
    ] == "post_photo"


@pytest.mark.integration
async def test_reports_never_publish_or_destroy_private_media(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:

    owner, visitor, mod, db, settings, oh, vh, storage = interaction_context
    mh = await _create_profile(mod, db, settings, email="one@example.com", handle="review-one")
    async with db.sessions.begin() as session:
        reviewer = await session.scalar(select(User).where(User.email == "one@example.com"))
        assert reviewer
        reviewer.is_site_admin = True
        user = await session.scalar(
            select(User).where(User.email == "interaction-owner@example.com")
        )
        assert user and user.default_collection_id
        cid = user.default_collection_id
        uid = user.id
    item_id, oid = await _item(
        db,
        owner_id=uid,
        collection_id=cid,
        catalogue_item_id=await _catalogue(db),
        name="Trade car",
    )
    assert oid
    await _write_collection(owner, oh, f"/api/v1/privacy/collections/{cid}", mode="selected_photos")
    photo, original = await _upload_gps_photo(owner, db, settings, storage, oh, str(item_id))
    base = "/api/v1/community/reports/"
    payload = {"reason": "spam"}
    hidden = await visitor.post(base + "showcase_photo/" + photo, headers=vh, json=payload)
    assert hidden.status_code == 404
    await _save_photos(owner, oh, f"/api/v1/privacy/items/{item_id}/public-photos", [photo], photo)
    async with db.sessions.begin() as session:
        selected = await session.scalar(
            select(PublicShowcasePhoto.id).where(PublicShowcasePhoto.collection_item_id == item_id)
        )
        assert selected
        item = await session.get(CollectionItem, item_id)
        offer = await session.get(CollectionItemExchangeOffer, oid)
        assert item and offer
        item.holding_role = "duplicate"
        offer.presentation = {"description": "New offer", "photos": [photo], "opened_item": True}
    for path in (f"showcase_photo/{selected}", f"offer_photo/{oid}?position=0", f"offer/{oid}"):
        response = await visitor.post(base + path, headers=vh, json=payload)
        assert response.status_code == 201, response.text
        rid = response.json()["report_id"]
        endpoint = f"/api/v1/moderation/community-reports/{rid}"
        report = await mod.get(endpoint, headers=mh)
        assert report.status_code == 200, report.text
        assert "PRIVATE NOTES" not in report.text
        assert len(report.json()["evidence_media"]) == int("photo" in path)
        assert not any(
            key.startswith("community/moderation-evidence/") and value == original
            for key, value in storage.objects.items()
        )
        done = await mod.post(
            endpoint + "/resolve",
            headers=mh,
            json={"outcome": "content_removed", "note": "Reviewed"},
        )
        assert done.status_code == 200, done.text
        if path.startswith("offer_photo"):
            assert (
                await visitor.get(f"/api/v1/public-profiles/exchange-offers/{oid}/photos/0")
            ).status_code == 404
    async with db.sessions() as session:
        assert await session.get(PublicShowcasePhoto, selected) is None
        assert await session.get(CollectionItemExchangeOffer, oid) is None
        assert await session.get(Media, UUID(photo)) is not None
        item = await session.get(CollectionItem, item_id)
        assert item and item.visibility == "private"


@pytest.mark.integration
async def test_report_does_not_remove_a_new_profile_version(
    interaction_context: tuple[
        AsyncClient,
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        dict[str, str],
        dict[str, str],
        MemoryStorage,
    ],
) -> None:

    _owner, visitor, mod, db, settings, _oh, vh, _storage = interaction_context
    mh = await _create_profile(mod, db, settings, email="one@example.com", handle="review-one")
    path = "/api/v1/community/reports/profile/interaction-owner"
    claim = await visitor.post(path, headers=vh, json={"reason": "spam"})
    rid = claim.json()["report_id"]
    async with db.sessions.begin() as session:
        reviewer = await session.scalar(select(User).where(User.email == "one@example.com"))
        assert reviewer
        reviewer.is_site_admin = True
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "interaction-owner")
        )
        assert profile
        profile.display_name = "A changed profile"
    result = await mod.post(
        f"/api/v1/moderation/community-reports/{rid}/resolve",
        headers=mh,
        json={"outcome": "content_removed", "note": "Reviewed"},
    )
    assert result.status_code == 409, result.text
    fresh = await visitor.post(path, headers=vh, json={"reason": "spam"})
    assert fresh.status_code == 201
    assert fresh.json()["report_id"] != rid
