"""P3.4 Catalogue contribution workflow acceptance tests."""

from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
    CatalogueContribution,
    CatalogueFactAssertion,
    CatalogueItem,
    CatalogueSeries,
    CollectionItem,
    PublicProfile,
    SocialActivity,
    SocialActivityType,
    User,
)

ORIGIN = "http://testserver"


@pytest.fixture
async def contribution_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID]
]:
    database_url = isolated_database_url()
    settings = Settings(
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
        await connection.execute(
            text(
                "TRUNCATE users, catalogue_manufacturers, catalogue_brands, "
                "catalogue_scales RESTART IDENTITY CASCADE"
            )
        )
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        manufacturer = await service.create_manufacturer("Тантал")
        scale = await service.create_scale(43)
        existing = await service.create_item(
            manufacturer_id=manufacturer.id,
            scale_id=scale.id,
            name="ВАЗ-2102",
            article_number="С-СО-51Д",
            issue_number="A11",
            prototype_model="ВАЗ-2102",
        )
        existing_id = existing.id
    app = create_app(settings=settings, database=database)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as contributor,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other,
    ):
        yield contributor, reviewer, other, database, settings, existing_id
    await database.dispose()


async def _authenticated_users(
    context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> tuple[dict[str, str], dict[str, str], dict[str, str], UUID, UUID, UUID]:
    contributor, reviewer, other, database, settings, _existing_id = context
    contributor_headers = await _register_verify_login(
        contributor, database, settings, email="contributor@example.com"
    )
    reviewer_headers = await _register_verify_login(
        reviewer, database, settings, email="reviewer@example.com"
    )
    other_headers = await _register_verify_login(
        other, database, settings, email="other@example.com"
    )
    async with database.sessions() as session, session.begin():
        users = {
            user.email: user
            for user in await session.scalars(
                select(User).where(
                    User.email.in_(
                        [
                            "contributor@example.com",
                            "reviewer@example.com",
                            "other@example.com",
                        ]
                    )
                )
            )
        }
        users["reviewer@example.com"].is_catalogue_reviewer = True
        users["reviewer@example.com"].is_owner_admin = True
        users["contributor@example.com"].is_owner_admin = True
        contributor_id = users["contributor@example.com"].id
        reviewer_id = users["reviewer@example.com"].id
        other_id = users["other@example.com"].id
    return (
        contributor_headers,
        reviewer_headers,
        other_headers,
        contributor_id,
        reviewer_id,
        other_id,
    )


def _missing_payload(*, name: str = "Москвич-2141") -> dict[str, object]:
    return {
        "contribution_type": "missing_item",
        "proposed": {
            "manufacturer_name": "Радон",
            "name": name,
            "scale_denominator": 43,
            "article_number": "С-СО-51Д",
            "prototype_model": name,
            "variant_description": "Documented factory execution, identity needs review",
        },
        "explanation": "The model is absent from the shared Catalogue.",
        "evidence_url": "https://example.test/reference",
        "evidence_reference": "Original packaging in collector archive",
    }


@pytest.mark.integration
async def test_r1c_role_matrix_blocks_new_user_writes_and_preserves_history(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    owner, reviewer, ordinary, database, _settings, existing_id = contribution_context
    payload = _missing_payload(name="Denied ordinary proposal")
    assert (await ordinary.post("/api/v1/catalogue-contributions", json=payload)).status_code == 401
    (
        owner_headers,
        reviewer_headers,
        ordinary_headers,
        _owner_id,
        reviewer_id,
        ordinary_id,
    ) = await _authenticated_users(contribution_context)
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        before_count = int(
            await session.scalar(select(func.count()).select_from(CatalogueContribution)) or 0
        )

    denied_missing = await ordinary.post(
        "/api/v1/catalogue-contributions", headers=ordinary_headers, json=payload
    )
    assert denied_missing.status_code == 403
    denied_correction = await ordinary.post(
        "/api/v1/catalogue-contributions",
        headers=ordinary_headers,
        json={
            "contribution_type": "correction",
            "target_catalogue_item_id": str(existing_id),
            "proposed": {"name": "Denied correction"},
            "explanation": "Must not reach the canonical Catalogue.",
        },
    )
    assert denied_correction.status_code == 403
    assert (
        await reviewer.post(
            "/api/v1/catalogue-contributions", headers=reviewer_headers, json=payload
        )
    ).status_code == 403

    async with database.sessions.begin() as session:
        assert (
            int(await session.scalar(select(func.count()).select_from(CatalogueContribution)) or 0)
            == before_count
        )
        rejectable = CatalogueContribution(
            contributor_user_id=ordinary_id,
            contribution_type="correction",
            target_catalogue_item_id=existing_id,
            proposed_payload_json={"name": "Historical rejected correction"},
            target_snapshot_json={"name": "ВАЗ-2102"},
            explanation="Historical proposal retained for delegated review.",
            status="pending",
        )
        approvable = CatalogueContribution(
            contributor_user_id=ordinary_id,
            contribution_type="correction",
            target_catalogue_item_id=existing_id,
            proposed_payload_json={"name": "Owner-approved historical correction"},
            target_snapshot_json={"name": "ВАЗ-2102"},
            explanation="Historical proposal retained for Owner decision.",
            status="pending",
        )
        withdrawable = CatalogueContribution(
            contributor_user_id=ordinary_id,
            contribution_type="missing_item",
            proposed_payload_json={
                "manufacturer_name": "Радон",
                "name": "Historical withdrawn proposal",
            },
            explanation="Historical proposal retained for its author.",
            status="pending",
        )
        session.add_all([rejectable, approvable, withdrawable])
        await session.flush()
        rejectable_id = rejectable.id
        approvable_id = approvable.id
        withdrawable_id = withdrawable.id

    own_history = await ordinary.get("/api/v1/catalogue-contributions")
    assert own_history.status_code == 200
    assert {row["id"] for row in own_history.json()["items"]} == {
        str(rejectable_id),
        str(approvable_id),
        str(withdrawable_id),
    }
    assert (
        await ordinary.get(f"/api/v1/catalogue-contributions/{approvable_id}")
    ).status_code == 200
    withdrawn = await ordinary.post(
        f"/api/v1/catalogue-contributions/{withdrawable_id}/withdraw",
        headers=ordinary_headers,
        json={},
    )
    assert withdrawn.status_code == 200 and withdrawn.json()["status"] == "withdrawn"

    queue = await reviewer.get("/api/v1/catalogue-contribution-reviews")
    assert queue.status_code == 200
    assert {row["id"] for row in queue.json()["items"]} == {
        str(rejectable_id),
        str(approvable_id),
    }
    reviewer_approval = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{approvable_id}/approve",
        headers=reviewer_headers,
        json={"review_note": "Reviewer cannot publish."},
    )
    assert reviewer_approval.status_code == 403
    rejected = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{rejectable_id}/reject",
        headers=reviewer_headers,
        json={"review_note": "Evidence is insufficient."},
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"

    approved = await owner.post(
        f"/api/v1/catalogue-contribution-reviews/{approvable_id}/approve",
        headers=owner_headers,
        json={"review_note": "Owner verified the retained evidence."},
    )
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, existing_id)
        assert item is not None and item.name == "Owner-approved historical correction"
        rows = list(
            await session.scalars(
                select(CatalogueContribution).where(
                    CatalogueContribution.id.in_([rejectable_id, approvable_id, withdrawable_id])
                )
            )
        )
        assert {row.status for row in rows} == {"approved", "rejected", "withdrawn"}


@pytest.mark.integration
async def test_missing_series_approval_creates_only_the_reviewed_series(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    contributor, reviewer, _other, database, _settings, _existing_id = contribution_context
    (
        contributor_headers,
        reviewer_headers,
        _other_headers,
        _contributor_id,
        _reviewer_id,
        _,
    ) = await _authenticated_users(contribution_context)
    submitted = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "missing_series",
            "proposed": {"manufacturer_name": "Тантал", "series_name": "Пробная серия"},
            "explanation": "Series is documented by a publisher catalogue.",
        },
    )
    assert submitted.status_code == 201, submitted.text
    assert submitted.json()["resulting_catalogue_series_id"] is None
    approved = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{submitted.json()['id']}/approve",
        headers=reviewer_headers,
        json={"review_note": "Source reviewed."},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["resulting_catalogue_item_id"] is None
    series_id = UUID(approved.json()["resulting_catalogue_series_id"])
    async with database.sessions() as session:
        series = await session.get(CatalogueSeries, series_id)
        assert series is not None and series.name == "Пробная серия"


@pytest.mark.integration
async def test_submission_is_owner_scoped_pending_and_does_not_mutate_catalogue(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    contributor, reviewer, other, database, _settings, existing_id = contribution_context
    payload = _missing_payload()
    assert (
        await contributor.post("/api/v1/catalogue-contributions", json=payload)
    ).status_code == 401
    (
        contributor_headers,
        reviewer_headers,
        other_headers,
        contributor_id,
        _,
        _,
    ) = await _authenticated_users(contribution_context)

    async with database.sessions() as session:
        item_count_before = int(await session.scalar(select(func.count(CatalogueItem.id))) or 0)
    created = await contributor.post(
        "/api/v1/catalogue-contributions", headers=contributor_headers, json=payload
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "pending"
    assert body["contributor_user_id"] == str(contributor_id)
    assert body["evidence_reference"] == "Original packaging in collector archive"
    assert body["resulting_catalogue_item_id"] is None
    assert body["likely_matches"] == []
    contribution_id = body["id"]
    async with database.sessions() as session:
        assert (
            int(await session.scalar(select(func.count(CatalogueItem.id))) or 0)
            == item_count_before
        )

    assert (
        await contributor.get(f"/api/v1/catalogue-contributions/{contribution_id}")
    ).status_code == 200
    assert (
        await other.get(f"/api/v1/catalogue-contributions/{contribution_id}")
    ).status_code == 404
    assert (
        await other.post(
            f"/api/v1/catalogue-contributions/{contribution_id}/withdraw",
            headers=other_headers,
            json={},
        )
    ).status_code == 404
    assert (await other.get("/api/v1/catalogue-contribution-reviews")).status_code == 403

    correction = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "correction",
            "target_catalogue_item_id": str(existing_id),
            "proposed": {"name": "ВАЗ-2102 универсал", "alias": "Lada 2102"},
            "explanation": "The display name can be more specific.",
            "evidence_reference": "Printed catalogue, page 11",
        },
    )
    assert correction.status_code == 201, correction.text
    assert correction.json()["target_snapshot"] == {
        "alias": [],
        "name": "ВАЗ-2102",
    }
    queue = await reviewer.get("/api/v1/catalogue-contribution-reviews")
    assert queue.status_code == 200
    assert queue.json()["total"] == 2
    injected = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={**payload, "proposed": {**payload["proposed"], "id": str(existing_id)}},
    )
    assert injected.status_code == 422

    duplicate = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "missing_item",
            "proposed": {
                "manufacturer_name": "Тантал",
                "name": "ВАЗ-2102",
                "scale_denominator": 43,
                "article_number": "С-СО-51Д",
                "issue_number": "A11",
                "prototype_model": "ВАЗ-2102",
            },
            "explanation": "Check whether the entry already exists.",
            "evidence_reference": "Collector list",
        },
    )
    assert duplicate.status_code == 201
    assert [match["id"] for match in duplicate.json()["likely_matches"]] == [str(existing_id)]
    duplicate_approval = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{duplicate.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert duplicate_approval.status_code == 409
    assert duplicate_approval.json()["detail"]["code"] == "CATALOGUE_CONTRIBUTION_DUPLICATE"


@pytest.mark.integration
async def test_review_approval_is_typed_idempotent_and_preserves_personal_data(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    contributor, reviewer, _other, database, _settings, existing_id = contribution_context
    (
        contributor_headers,
        reviewer_headers,
        _other_headers,
        contributor_id,
        reviewer_id,
        _,
    ) = await _authenticated_users(contribution_context)
    collection_id = (await contributor.get("/api/v1/collections")).json()[0]["id"]
    physical = await contributor.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=contributor_headers,
        json={"name": "My unlinked physical model", "private_notes": "Keep private"},
    )
    assert physical.status_code == 201
    physical_id = physical.json()["id"]

    submitted = await contributor.post(
        "/api/v1/catalogue-contributions", headers=contributor_headers, json=_missing_payload()
    )
    contribution_id = submitted.json()["id"]
    assert (
        await contributor.post(
            f"/api/v1/catalogue-contribution-reviews/{contribution_id}/approve",
            headers=contributor_headers,
            json={},
        )
    ).status_code == 403
    async with database.sessions() as session:
        item_count_before = int(await session.scalar(select(func.count(CatalogueItem.id))) or 0)

    approved = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{contribution_id}/approve",
        headers=reviewer_headers,
        json={"review_note": "Evidence reviewed."},
    )
    assert approved.status_code == 200, approved.text
    result_id = approved.json()["resulting_catalogue_item_id"]
    assert approved.json()["status"] == "approved"
    assert approved.json()["reviewer_user_id"] == str(reviewer_id)
    repeated = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{contribution_id}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert repeated.status_code == 200
    assert repeated.json()["resulting_catalogue_item_id"] == result_id
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0
        assert int(await session.scalar(select(func.count(CatalogueItem.id))) or 0) == (
            item_count_before + 1
        )
        personal = await session.get(CollectionItem, UUID(physical_id))
        assert personal is not None
        assert personal.catalogue_item_id is None
        assert personal.private_notes == "Keep private"
        audits = list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.resource_id == UUID(contribution_id))
            )
        )
        assert {event.action for event in audits} >= {
            "catalogue.contribution_submitted",
            "catalogue.contribution_approved",
        }
        assertions = list(
            await session.scalars(
                select(CatalogueFactAssertion).where(
                    CatalogueFactAssertion.contribution_id == UUID(contribution_id)
                )
            )
        )
        assert {assertion.fact_key for assertion in assertions} == {
            "manufacturer",
            "scale",
            "name",
            "article_number",
            "prototype_model",
        }
        assert {assertion.evidence_origin for assertion in assertions} == {
            "reviewed_user_contribution"
        }

    profile = await contributor.post(
        "/api/v1/public-profile",
        headers=contributor_headers,
        json={
            "handle": "catalogue-contributor",
            "display_name": "Catalogue contributor",
            "interests": [],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert profile.status_code == 201, profile.text
    async with database.sessions() as session:
        contributor_profile_id = await session.scalar(
            select(PublicProfile.id).where(PublicProfile.handle == "catalogue-contributor")
        )
        assert contributor_profile_id is not None

    socially_rejected = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Rejected after public profile"),
    )
    rejected_result = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{socially_rejected.json()['id']}/reject",
        headers=reviewer_headers,
        json={"review_note": "Insufficient evidence."},
    )
    assert rejected_result.status_code == 200
    socially_withdrawn = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Withdrawn after public profile"),
    )
    withdrawn_result = await contributor.post(
        f"/api/v1/catalogue-contributions/{socially_withdrawn.json()['id']}/withdraw",
        headers=contributor_headers,
        json={},
    )
    assert withdrawn_result.status_code == 200
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0

    correction = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "correction",
            "target_catalogue_item_id": str(existing_id),
            "proposed": {"name": "ВАЗ-2102 универсал", "alias": "Lada 2102"},
            "explanation": "Use the documented designation and searchable alias.",
            "evidence_reference": "Factory insert",
        },
    )
    corrected = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{correction.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert corrected.status_code == 200, corrected.text
    corrected_replay = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{correction.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert corrected_replay.status_code == 200
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, existing_id)
        assert item is not None
        assert item.name == "ВАЗ-2102 универсал"
        assert item.article_number == "С-СО-51Д"
        assert (
            await session.scalar(
                select(CatalogueAlias.value).where(CatalogueAlias.catalogue_item_id == existing_id)
            )
            == "Lada 2102"
        )
        correction_assertions = list(
            await session.scalars(
                select(CatalogueFactAssertion).where(
                    CatalogueFactAssertion.contribution_id == UUID(correction.json()["id"])
                )
            )
        )
        assert {row.fact_key for row in correction_assertions} == {"name", "alias"}
        activities = list(await session.scalars(select(SocialActivity)))
        assert len(activities) == 1
        activity = activities[0]
        assert activity.activity_type == SocialActivityType.CATALOGUE_CONTRIBUTION_PUBLISHED
        assert activity.catalogue_contribution_id == UUID(correction.json()["id"])
        assert activity.catalogue_item_id == existing_id
        assert activity.subject_title == "ВАЗ-2102 универсал"
        assert activity.subject_context == "correction"
        assert activity.actor_public_profile_id == contributor_profile_id
        assert "reviewer" not in SocialActivity.__table__.columns.keys()
        assert "evidence" not in repr(activity)

    same_article = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Москвич-412 ГАИ"),
    )
    assert same_article.status_code == 201
    assert same_article.json()["likely_matches"] == []
    approved_same_article = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{same_article.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert approved_same_article.status_code == 200


@pytest.mark.integration
async def test_stale_rejection_withdrawal_and_self_review_are_safe(
    contribution_context: tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, UUID],
) -> None:
    contributor, reviewer, _other, database, _settings, existing_id = contribution_context
    (
        contributor_headers,
        reviewer_headers,
        _other_headers,
        contributor_id,
        _reviewer_id,
        _,
    ) = await _authenticated_users(contribution_context)
    stale = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json={
            "contribution_type": "correction",
            "target_catalogue_item_id": str(existing_id),
            "proposed": {"name": "Proposed name"},
            "explanation": "Correction evidence supplied.",
            "evidence_reference": "Box label",
        },
    )
    async with database.sessions() as session, session.begin():
        item = await session.get(CatalogueItem, existing_id)
        assert item is not None
        item.name = "Newer canonical name"
        item.normalized_name = "newer canonical name"
    stale_result = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{stale.json()['id']}/approve",
        headers=reviewer_headers,
        json={},
    )
    assert stale_result.status_code == 409
    assert stale_result.json()["detail"]["code"] == "CATALOGUE_CONTRIBUTION_STALE"
    async with database.sessions() as session:
        contribution = await session.get(CatalogueContribution, UUID(stale.json()["id"]))
        assert contribution is not None and contribution.status == "pending"
        item = await session.get(CatalogueItem, existing_id)
        assert item is not None and item.name == "Newer canonical name"

    rejected = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Unsupported reconstruction"),
    )
    rejected_id = rejected.json()["id"]
    rejection = await reviewer.post(
        f"/api/v1/catalogue-contribution-reviews/{rejected_id}/reject",
        headers=reviewer_headers,
        json={"review_note": "The supplied evidence does not establish factory production."},
    )
    assert rejection.status_code == 200
    assert rejection.json()["status"] == "rejected"
    assert "does not establish" in rejection.json()["review_note"]
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count(CatalogueFactAssertion.id)).where(
                    CatalogueFactAssertion.contribution_id == UUID(rejected_id)
                )
            )
            == 0
        )
    assert (
        await contributor.post(
            f"/api/v1/catalogue-contributions/{rejected_id}/withdraw",
            headers=contributor_headers,
            json={},
        )
    ).status_code == 409

    withdrawn = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Withdraw this proposal"),
    )
    withdrawn_result = await contributor.post(
        f"/api/v1/catalogue-contributions/{withdrawn.json()['id']}/withdraw",
        headers=contributor_headers,
        json={},
    )
    assert withdrawn_result.status_code == 200
    assert withdrawn_result.json()["status"] == "withdrawn"

    self_review = await contributor.post(
        "/api/v1/catalogue-contributions",
        headers=contributor_headers,
        json=_missing_payload(name="Self review forbidden"),
    )
    async with database.sessions() as session, session.begin():
        user = await session.get(User, contributor_id)
        assert user is not None
        user.is_catalogue_reviewer = True
    forbidden = await contributor.post(
        f"/api/v1/catalogue-contribution-reviews/{self_review.json()['id']}/approve",
        headers=contributor_headers,
        json={},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"]["code"] == "CATALOGUE_CONTRIBUTION_SELF_REVIEW"
