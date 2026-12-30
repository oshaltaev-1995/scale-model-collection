"""Decision transactions, correct recipient and actual private file worker delivery."""

import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_community_trust_safety import _create_post
from tests.integration.test_direct_messaging_api import _start, _two_users
from tests.integration.test_feed import _logout
from tests.integration.test_moderation_queue import _promote, _report_fixture
from tests.integration.test_saved_content import _login

from scale_model_collection.email import FileEmailService, ModerationNotice, TransientEmailError
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CommunityPostingRestriction,
    DirectMessageReport,
    JobStatus,
    User,
)
from scale_model_collection.moderation_email import (
    MODERATION_EMAIL_JOB_KIND,
    enqueue_moderation_email,
)
from scale_model_collection.security import decrypt_job_payload, utcnow

pytest_plugins = "tests.integration.test_public_collection_views"
pytestmark = pytest.mark.integration
ONLY = frozenset({MODERATION_EMAIL_JOB_KIND})
JOBS = select(BackgroundJob).where(BackgroundJob.kind == MODERATION_EMAIL_JOB_KIND)


@pytest.fixture
async def context(public_views_context):
    client, db, settings, _ = public_views_context
    settings.public_app_locale_path_en = "/en"
    settings.public_app_locale_path_ru = "/ru"
    # This fixture uses an isolated disposable test DB. Queue rows have no FK to users.
    clear = delete(BackgroundJob).where(BackgroundJob.kind == MODERATION_EMAIL_JOB_KIND)
    async with db.sessions.begin() as session:
        await session.execute(clear)
    yield client, db, settings
    async with db.sessions.begin() as session:
        await session.execute(clear)


async def _moderator(context, prefix="mod"):
    client, db, settings = context
    email = f"{prefix}@example.com"
    headers = await _register_verify_login(client, db, settings, email=email)
    await _promote(db, email=email)
    return headers


async def _deliver(context, directory):
    _, db, settings = context
    worker = Worker(db.sessions, settings, FileEmailService(str(directory)))
    for _ in range(10):
        if not await worker.run_once(only_kinds=ONLY):
            break
    async with db.sessions() as session:
        for job in await session.scalars(JOBS):
            assert job.status == JobStatus.SUCCEEDED, job.last_error_summary
            assert job.payload_encrypted is None
    return [json.loads(p.read_text()) for p in directory.glob("*.json")]


async def test_admin_status_dispatch_only_on_state_change(context, tmp_path):
    client, db, settings = context
    target = "member@example.com"
    headers = await _register_verify_login(client, db, settings, email=target, locale="ru")
    await _logout(client, headers)
    async with db.sessions() as session:
        uid = await session.scalar(select(User.id).where(User.email == target))
    headers = await _moderator(context)

    async def change(status):
        result = await client.patch(
            f"/api/v1/admin/users/{uid}/status", headers=headers, json={"status": status}
        )
        assert result.status_code == 200, result.text

    for status in ("active", "disabled", "disabled", "active", "disabled"):
        await change(status)
    async with db.sessions() as session:
        rows = (await session.scalars(JOBS)).all()
        assert len(rows) == 3
        for row in rows:
            payload = decrypt_job_payload(
                row.payload_encrypted, job_id=str(row.id), settings=settings
            )
            assert set(payload) == {"recipient_user_id", "notice", "event_id"}
            assert payload["recipient_user_id"] == str(uid)
    [ban] = await _deliver(context, tmp_path)
    assert ban["recipient"] == target
    assert ban["locale"] == "ru" and ban["link"] == "http://testserver/ru/contacts"
    assert "приостановлен" in ban["subject"]
    await change("active")
    await change("active")
    [restored] = await _deliver(context, tmp_path / "restored")
    assert restored["kind"] == ModerationNotice.RESTORED and restored["link"].endswith("/ru/login")


@pytest.mark.parametrize("channel", ["discussion", "community", "direct_message"])
@pytest.mark.parametrize("remove", [True, False])
async def test_author_receives_one_neutral_removal_not_report_or_private_notes(
    context, tmp_path, channel, remove
):
    client, db, settings = context
    target = "notice-author@example.com"
    if channel == "discussion":
        reporter, _, _, report = await _report_fixture(
            client, db, settings, prefix="notice", body="private material"
        )
        path = f"/api/v1/moderation/reports/{report['id']}/resolve"
    else:
        target = "notice-second@example.com"
        _, _, author = await _two_users(client, db, settings, prefix="notice")
        if channel == "direct_message":
            response = await _start(
                client, author, target_handle="notice-first", body="private material"
            )
            mid = response.json()["message"]["id"]
            action = f"/api/v1/direct-messages/{mid}/reports"
        else:
            post = await _create_post(client, author, "private material")
            action = f"/api/v1/community/posts/{post['id']}/reports"
        await _logout(client, author)
        reporter = await _login(client, email="notice-first@example.com")
        response = await client.post(
            action, headers=reporter, json={"reason": "spam", "details": "reporter notes"}
        )
        assert response.status_code == 201, response.text
        if channel == "direct_message":
            async with db.sessions() as session:
                rid = await session.scalar(select(DirectMessageReport.id))
            path = f"/api/v1/moderation/direct-message-reports/{rid}/resolve"
        else:
            path = f"/api/v1/moderation/community-reports/{response.json()['report_id']}/resolve"
    await _logout(client, reporter)
    admin = await _moderator(context)
    outcome = "message_removed" if channel == "direct_message" else "content_removed"
    for _ in range(2):
        result = await client.post(
            path,
            headers=admin,
            json={"outcome": outcome if remove else "no_action", "note": "Internal staff notes"},
        )
        assert result.status_code == 200, result.text
    letters = await _deliver(context, tmp_path)
    if not remove:
        assert letters == []
        return
    [letter] = letters
    assert letter["kind"] == ModerationNotice.REMOVED
    assert letter["recipient"] == target
    assert letter["link"] == "http://testserver/en/privacy"
    assert "review" in letter["body"].lower()
    for private in [
        "private material",
        "reporter notes",
        "Internal staff notes",
        "notice-first",
        "mod@example",
        "Private report",
        path,
    ]:
        assert private not in str(letter)


@pytest.mark.parametrize(
    "action", ["expire", "revoke", "upheld", "overturned", "insufficient_evidence"]
)
async def test_restriction_delivery_and_independent_appeal(context, tmp_path, action):
    client, db, settings = context
    reporter, _, _, report = await _report_fixture(client, db, settings, prefix="limit")
    await _logout(client, reporter)
    admin = await _moderator(context)
    result = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/posting-restrictions",
        headers=admin,
        json={"duration": "7d", "reason": "Private reason"},
    )
    assert result.status_code == 200
    rid = result.json()["author_restriction"]["id"]
    if action == "expire":
        async with db.sessions.begin() as session:
            row = await session.get(CommunityPostingRestriction, UUID(rid))
            row.starts_at = utcnow() - timedelta(days=8)
            row.expires_at = utcnow() - timedelta(days=1)
        assert not await _deliver(context, tmp_path)
        return
    target = "limit-author@example.com"
    if action == "revoke":
        for _ in range(2):
            assert (
                await client.post(
                    f"/api/v1/moderation/posting-restrictions/{rid}/revoke", headers=admin
                )
            ).status_code == 200
        expected = ModerationNotice.REVOKED
    else:
        [first] = await _deliver(context, tmp_path / "imposed")
        assert first["kind"] == ModerationNotice.RESTRICTED
        assert first["recipient"] == target and "UTC" in first["body"]
        assert first["link"].endswith("/en/privacy#restrictions")
        assert "Private reason" not in str(first)
        await _logout(client, admin)
        author = await _login(client, email=target)
        result = await client.post(
            f"/api/v1/me/moderation-decisions/restriction/{rid}/appeal",
            headers=author,
            json={"basis": "wrong_context"},
        )
        assert result.status_code == 200
        await _logout(client, author)
        other = await _moderator(context, "independent")
        path = f"/api/v1/moderation/appeals/restriction/{rid}/decide"
        expected, explanation = {
            "upheld": (ModerationNotice.UPHELD, "context_confirmed"),
            "overturned": (ModerationNotice.LIFTED, "context_changed"),
            "insufficient_evidence": (ModerationNotice.INSUFFICIENT, "missing_evidence"),
        }[action]
        result = await client.post(
            path, headers=other, json={"decision": action, "explanation": explanation}
        )
        assert result.status_code == 200, result.text
    [letter] = await _deliver(context, tmp_path)
    assert letter["recipient"] == target and letter["kind"] == expected
    assert letter["link"].endswith("/en/privacy#restrictions")
    assert "Private reason" not in str(letter)


async def test_rollback_retry_and_current_recipient(context, tmp_path):
    client, db, settings = context
    await _register_verify_login(client, db, settings, email="before@example.com")
    async with db.sessions() as session:
        uid = await session.scalar(select(User.id))

        async def queue():
            await enqueue_moderation_email(
                session,
                settings,
                recipient_id=uid,
                notice=ModerationNotice.REMOVED,
                event_id=uuid4(),
            )

        await queue()
        await session.rollback()
        assert not await session.scalar(JOBS)
        await queue()
        await session.commit()

    class Retry(FileEmailService):
        async def send_account_email(self, kind, command):
            raise TransientEmailError("Test failure")

    worker = Worker(db.sessions, settings, Retry(str(tmp_path)))
    assert await worker.run_once(only_kinds=ONLY)
    async with db.sessions.begin() as session:
        row = await session.scalar(JOBS)
        assert row.status == JobStatus.RETRY_WAIT
        row.run_after = utcnow()
        target = await session.get(User, uid)
        target.email = "after@example.com"
        target.preferred_locale = "ru"
    [letter] = await _deliver(context, tmp_path)
    assert letter["recipient"] == "after@example.com" and letter["locale"] == "ru"
    assert not await _deliver(context, tmp_path / "again")


@pytest.mark.parametrize(
    "recipient_state", ["deleted", "unverified", "disabled", "community_revoked"]
)
async def test_worker_checks_recipient_before_sending(context, tmp_path, recipient_state):
    client, db, settings = context
    await _register_verify_login(client, db, settings, email="recipient@example.com")
    async with db.sessions.begin() as session:
        target = await session.scalar(select(User))
        await enqueue_moderation_email(
            session,
            settings,
            recipient_id=target.id,
            notice=ModerationNotice.REMOVED,
            event_id=uuid4(),
        )
        if recipient_state == "deleted":
            target.deleted_at = utcnow()
        elif recipient_state == "unverified":
            target.email_verified_at = None
        elif recipient_state == "disabled":
            target.status = "disabled"
        else:
            settings.closed_alpha_enforced = True
            target.closed_alpha_participant = False
    letters = await _deliver(context, tmp_path)
    if recipient_state == "community_revoked":
        [letter] = letters
        assert letter["link"].endswith("/contacts")
        assert "My moderation decisions" not in letter["body"]
    else:
        assert letters == []


async def test_reversal_notifies_both_without_disclosing_the_other(context, tmp_path):
    client, db, settings = context
    reporter, _, _, report = await _report_fixture(client, db, settings, prefix="dual")
    await _logout(client, reporter)
    first = await _moderator(context)
    rid = report["id"]
    result = await client.post(
        f"/api/v1/moderation/reports/{rid}/resolve", headers=first, json={"outcome": "no_action"}
    )
    assert result.status_code == 200
    await _logout(client, first)
    reporter = await _login(client, email="dual-reporter@example.com")
    result = await client.post(
        f"/api/v1/me/moderation-decisions/discussion/{rid}/appeal",
        headers=reporter,
        json={"basis": "missed_violation"},
    )
    assert result.status_code == 200
    await _logout(client, reporter)
    reviewer = await _moderator(context, "independent")
    result = await client.post(
        f"/api/v1/moderation/appeals/discussion/{rid}/decide",
        headers=reviewer,
        json={"decision": "overturned", "explanation": "context_changed"},
    )
    assert result.status_code == 200, result.text
    letters = await _deliver(context, tmp_path)
    assert len(letters) == 2
    by_kind = {letter["kind"]: letter for letter in letters}
    author = by_kind[ModerationNotice.REMOVED_ON_REVIEW]
    appellant = by_kind[ModerationNotice.OVERTURNED]
    assert author["recipient"] == "dual-author@example.com"
    assert appellant["recipient"] == "dual-reporter@example.com"
    assert author["link"].endswith("/contacts")
    assert appellant["link"].endswith("/privacy")
    assert author["recipient"] not in str(appellant)
    assert appellant["recipient"] not in str(author)
    assert "Original reported evidence" not in str(letters)
