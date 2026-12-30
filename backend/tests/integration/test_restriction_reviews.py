"""Private, independent appeals for one precise posting restriction at a time."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_comments import _comments_path
from tests.integration.test_feed import _logout
from tests.integration.test_moderation_queue import _promote, _report_fixture
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import AuditEvent, CommunityPostingRestriction, User
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"

OWN = "/api/v1/me/posting-restrictions"
QUEUE = "/api/v1/moderation/appeals"
BASIS = {"basis": "wrong_context"}
OVERTURN = {"decision": "overturned", "explanation": "context_changed"}


@pytest.mark.integration
@pytest.mark.parametrize("decision", ["overturned", "upheld", "insufficient_evidence"])
async def test_restriction_decision_is_private_independent_and_applies_once(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    decision: str,
) -> None:
    client, db, settings, _ = public_views_context
    reporter, item, _, report = await _report_fixture(client, db, settings, prefix="limit")
    await _logout(client, reporter)
    original = await _register_verify_login(client, db, settings, email="first@example.com")
    await _promote(db, email="first@example.com")
    route = f"/api/v1/moderation/reports/{report['id']}/posting-restrictions"
    imposed = await client.post(
        route, headers=original, json={"duration": "7d", "reason": "Private reason"}
    )
    assert imposed.status_code == 200, imposed.text
    target = imposed.json()["author_restriction"]["id"]
    request = f"/api/v1/me/moderation-decisions/restriction/{target}/appeal"
    decide = f"{QUEUE}/restriction/{target}/decide"
    assert (await client.get(OWN)).json() == []
    assert (await client.post(request, headers=original, json=BASIS)).status_code == 404
    await _logout(client, original)

    author = await _login(client, email="limit-author@example.com")
    cases = await client.get(OWN)
    assert cases.status_code == 200, cases.text
    case = cases.json()[0]
    assert case["outcome"] == "restricted"
    assert case["report_id"] == target
    assert case["expires_at"] == imposed.json()["author_restriction"]["expires_at"]
    assert case["reviewer_available"] is False
    assert (await client.get("/api/v1/me/moderation-decisions")).json() == []
    for secret in [
        report["id"],
        "Private reason",
        "Private report",
        "first@example.com",
        "_author_id",
    ]:
        assert str(secret) not in cases.text
    for _attempt in range(2):
        appeal = await client.post(request, headers=author, json=BASIS)
        assert appeal.status_code == 200, appeal.text
        assert appeal.json()["basis"] == "wrong_context"
        assert appeal.json()["evidence_report_id"] is None
    await _logout(client, author)
    # Even granting moderation later must not let an involved party review their own case.
    for email in ["first@example.com", "limit-author@example.com", "limit-reporter@example.com"]:
        await _promote(db, email=email)
        party = await _login(client, email=email)
        queued = (await client.get(QUEUE)).json()
        assert len(queued) == 1
        assert queued[0]["may_review"] is False
        assert queued[0]["evidence_report_id"] is None
        assert queued[0]["reviewer_available"] is False
        rejected = await client.post(decide, headers=party, json=OVERTURN)
        assert rejected.status_code == 403
        await _logout(client, party)
    independent = await _register_verify_login(client, db, settings, email="second@example.com")
    await _promote(db, email="second@example.com")
    queued = (await client.get(QUEUE)).json()[0]
    assert queued["may_review"] is True
    assert queued["reviewer_available"] is True
    assert queued["evidence_report_id"] == report["id"]
    verdict = {
        "decision": decision,
        "explanation": {
            "overturned": "context_changed",
            "upheld": "context_confirmed",
            "insufficient_evidence": "missing_evidence",
        }[decision],
    }
    resolved = await client.post(decide, headers=independent, json=verdict)
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["decision"] == decision
    assert (await client.post(decide, headers=independent, json=verdict)).status_code == 409
    assert (await client.get(QUEUE)).json() == []
    assert (await client.get(QUEUE + "?closed=true")).json()[0]["decision"] == decision
    await _logout(client, independent)
    author = await _login(client, email="limit-author@example.com")
    status = (await client.get(OWN)).json()[0]
    assert status["decision"] == decision
    assert status["outcome"] == ("revoked" if decision == "overturned" else "restricted")
    followup = await client.post(
        _comments_path("limit-owner", item), headers=author, json={"body": "Restored access?"}
    )
    assert followup.status_code == (201 if decision == "overturned" else 403)
    async with db.sessions() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(
                AuditEvent.action == "community_posting_restriction.revoked",
                AuditEvent.resource_id == UUID(target),
            )
        )
        assert count == int(decision == "overturned")


@pytest.mark.integration
async def test_appeal_for_expired_restriction_does_not_change_later_intervention(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, db, settings, _ = public_views_context
    reporter, _, _, report = await _report_fixture(client, db, settings, prefix="timed")
    await _logout(client, reporter)
    first = await _register_verify_login(client, db, settings, email="first@example.com")
    await _promote(db, email="first@example.com")
    route = f"/api/v1/moderation/reports/{report['id']}/posting-restrictions"
    restriction = {"duration": "24h", "reason": "Private reason"}
    imposed = await client.post(route, headers=first, json=restriction)
    target = imposed.json()["author_restriction"]["id"]
    await _logout(client, first)
    author = await _login(client, email="timed-author@example.com")
    request = f"/api/v1/me/moderation-decisions/restriction/{target}/appeal"
    assert (await client.post(request, headers=author, json=BASIS)).status_code == 200
    await _logout(client, author)
    async with db.sessions.begin() as session:
        row = await session.get(CommunityPostingRestriction, UUID(target))
        assert row
        row.starts_at = utcnow() - timedelta(days=2)
        row.expires_at = utcnow() - timedelta(days=1)
    first = await _login(client, email="first@example.com")
    later = await client.post(route, headers=first, json=restriction)
    new_id = later.json()["author_restriction"]["id"]
    assert target != new_id
    await _logout(client, first)
    second = await _register_verify_login(client, db, settings, email="second@example.com")
    await _promote(db, email="second@example.com")
    decide = f"{QUEUE}/restriction/{target}/decide"
    assert (await client.post(decide, headers=second, json=OVERTURN)).status_code == 200
    await _logout(client, second)
    await _login(client, email="timed-author@example.com")
    current, old = (await client.get(OWN)).json()
    assert current["report_id"] == new_id and current["outcome"] == "restricted"
    assert old["report_id"] == target and old["outcome"] == "expired"
    assert old["decision"] == "overturned"


@pytest.mark.integration
async def test_owner_protection_is_checked_again_before_overturning_a_refusal(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    member_viewer: AsyncClient,
) -> None:
    client, db, settings, _ = public_views_context
    reporter, item, _, report = await _report_fixture(client, db, settings, prefix="role")
    await _logout(client, reporter)
    first = await _register_verify_login(client, db, settings, email="first@example.com")
    await _promote(db, email="first@example.com")
    response = await client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        headers=first,
        json={"outcome": "no_action"},
    )
    assert response.status_code == 200
    await _logout(client, first)
    reporter = await _login(client, email="role-reporter@example.com")
    request = await client.post(
        f"/api/v1/me/moderation-decisions/discussion/{report['id']}/appeal",
        headers=reporter,
        json={"basis": "missed_violation"},
    )
    assert request.status_code == 200
    await _logout(client, reporter)
    second = await _register_verify_login(client, db, settings, email="second@example.com")
    await _promote(db, email="second@example.com")
    async with db.sessions.begin() as session:
        affected = await session.scalar(select(User).where(User.email == "role-author@example.com"))
        assert affected
        affected.is_owner_admin = True
    verdict = await client.post(
        f"{QUEUE}/discussion/{report['id']}/decide", headers=second, json=OVERTURN
    )
    assert verdict.status_code == 409
    assert (await member_viewer.get(_comments_path("role-owner", item))).json()["comments"][0][
        "body"
    ] == "Original reported evidence"
