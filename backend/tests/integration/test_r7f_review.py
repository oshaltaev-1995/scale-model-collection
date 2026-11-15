"""R7F protected Reviewer recommendation and explicit Owner moderation integration."""

from __future__ import annotations

import asyncio
import importlib
import os
from contextlib import AsyncExitStack
from types import ModuleType, SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException, Request
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.test_private_media import MemoryStorage, NullEmail
from tests.integration.test_r7_foundation import _transition
from tests.integration.test_r7c_candidate_registration import _r7c_graph

from scale_model_collection.api.catalogue_media import (
    ReviewReasonRequest,
    approve_catalogue_media,
    reject_catalogue_media,
)
from scale_model_collection.auth import create_session
from scale_model_collection.catalogue_media import delete_catalogue_media_objects
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    User,
)
from scale_model_collection.r7_media_recovery import (
    R7FoundationRepository,
    R7JobState,
    R7OperationKind,
    R7ResourceKind,
)
from scale_model_collection.r7_models import (
    R7CandidateRegistrationOperation,
    R7MediaRecoveryJob,
    R7OperationActor,
    R7ReviewerRecommendation,
)
from scale_model_collection.r7_review import (
    R7ReviewError,
    assert_r7_owner_action_current,
    build_r7_review_context,
    current_recommendation,
    product_effect_counts,
    record_reviewer_recommendation,
)
from scale_model_collection.storage import ObjectStorage, S3ObjectStorage, StorageNotFound

pytest_plugins = ("tests.integration.test_r7_foundation",)
pytestmark = pytest.mark.integration

ORIGIN = "http://testserver"


def _settings() -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://unused:unused@localhost/unused_test"),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id=f"r7f-worker-{uuid4()}",
        worker_lease_seconds=10,
    )


async def _processed_candidate(
    database,  # type: ignore[no-untyped-def]
    *,
    storage: ObjectStorage | None = None,
    settings: Settings | None = None,
    owner_id: UUID | None = None,
) -> SimpleNamespace:
    api: ModuleType = importlib.import_module("scale_model_collection.r7_candidate_registration")
    settings = settings or _settings()
    storage = storage or MemoryStorage()
    graph = await _r7c_graph(database, api, storage, owner_id=owner_id)
    registration = await api.R7CandidateRegistrationService(
        database.sessions, storage, settings
    ).register(graph.command)
    worker = Worker(
        database.sessions,
        settings,
        NullEmail(),
        storage,
        worker_id=settings.worker_id,
    )
    assert await worker.run_once() is True
    async with database.sessions() as session:
        media = await session.get(CatalogueMedia, registration.catalogue_media_id)
        assert media is not None and media.processing_status == "pending_review"
    return SimpleNamespace(
        **vars(graph),
        registration_id=registration.registration_id,
        media_id=registration.catalogue_media_id,
        settings=settings,
        storage=storage,
    )


async def _role_user(
    database,
    *,
    reviewer: bool = False,
    owner: bool = False,
) -> UUID:  # type: ignore[no-untyped-def]
    user_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_owner_admin, "
                "is_catalogue_reviewer) VALUES "
                "(:user_id, :collection_id, :email, 'hash', 'en', 'EUR', 'active', :owner, "
                ":reviewer)"
            ),
            {
                "user_id": user_id,
                "collection_id": collection_id,
                "email": f"r7f-role-{user_id}@example.test",
                "owner": owner,
                "reviewer": reviewer,
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:collection_id, :user_id, 'R7F role fixture', :slug, true)"
            ),
            {
                "collection_id": collection_id,
                "user_id": user_id,
                "slug": f"r7f-{user_id}",
            },
        )
    return user_id


async def _authenticated_client(
    stack: AsyncExitStack,
    *,
    app,  # type: ignore[no-untyped-def]
    database,  # type: ignore[no-untyped-def]
    settings: Settings,
    user_id: UUID,
) -> tuple[AsyncClient, dict[str, str]]:
    client = await stack.enter_async_context(
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
    )
    async with database.sessions.begin() as session:
        user = await session.get(User, user_id)
        assert user is not None
        raw_session, raw_csrf, _record = await create_session(user, session, settings)
    client.cookies.set(settings.session_cookie_name, raw_session)
    client.cookies.set(settings.csrf_cookie_name, raw_csrf)
    return client, {
        "Origin": ORIGIN,
        settings.csrf_header_name: raw_csrf,
        "Content-Type": "application/json",
    }


async def test_r7f_role_matrix_recommendation_owner_approval_and_zero_product_effects(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    ordinary_id = await _role_user(r7_database)
    unrelated_owner_id = await _role_user(r7_database, owner=True)
    app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)

    async with AsyncExitStack() as stack:
        guest = await stack.enter_async_context(
            AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
        )
        reviewer, reviewer_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=reviewer_id,
        )
        ordinary, _ordinary_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=ordinary_id,
        )
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        unrelated_owner, unrelated_owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=unrelated_owner_id,
        )

        assert (await guest.get("/api/v1/catalogue/review/r7-candidates")).status_code == 401
        assert (await ordinary.get("/api/v1/catalogue/review/r7-candidates")).status_code == 403
        queue = await reviewer.get("/api/v1/catalogue/review/r7-candidates")
        assert queue.status_code == 200, queue.text
        assert queue.json()["total"] == 1
        assert queue.json()["items"][0]["registration_id"] == str(fixture.registration_id)
        assert "storage" not in queue.text.casefold()
        assert "provider" not in queue.text.casefold()

        detail = await reviewer.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert detail.status_code == 200, detail.text
        detail_body = detail.json()
        assert detail_body["recommendation_allowed"] is True
        assert detail_body["owner_decision_allowed"] is False
        assert detail_body["technical_qa"] == "pass"
        assert detail_body["factual_visual_qa"] == "pass"
        preview = await reviewer.get(detail_body["preview_url"])
        assert preview.status_code == 200

        unrelated_detail = await unrelated_owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert unrelated_detail.status_code == 200
        assert unrelated_detail.json()["owner_decision_allowed"] is False
        unrelated_owner_denied = await unrelated_owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/approve",
            headers=unrelated_owner_headers,
            json={
                "review_fingerprint": detail_body["review_fingerprint"],
                "reason": "An unrelated Owner must not decide this exact job.",
            },
        )
        assert unrelated_owner_denied.status_code == 404

        denied = await reviewer.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/approve",
            headers=reviewer_headers,
            json={
                "review_fingerprint": detail_body["review_fingerprint"],
                "reason": "Reviewer cannot approve.",
            },
        )
        assert denied.status_code == 403

        recommendation = await reviewer.post(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
            headers=reviewer_headers,
            json={
                "review_fingerprint": detail_body["review_fingerprint"],
                "outcome": "recommend_approve",
                "reason": "The exact candidate matches the reviewed model.",
            },
        )
        assert recommendation.status_code == 200, recommendation.text
        assert recommendation.json()["replayed"] is False
        stale_recommendation = await reviewer.post(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
            headers=reviewer_headers,
            json={
                "review_fingerprint": "00" * 32,
                "outcome": "needs_owner_review",
                "reason": "A stale context cannot overwrite the current recommendation.",
            },
        )
        assert stale_recommendation.status_code == 409
        replay = await reviewer.post(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
            headers=reviewer_headers,
            json={
                "review_fingerprint": detail_body["review_fingerprint"],
                "outcome": "recommend_approve",
                "reason": "The exact candidate matches the reviewed model.",
            },
        )
        assert replay.status_code == 200 and replay.json()["replayed"] is True

        async with r7_database.sessions() as session:
            assert await product_effect_counts(session, fixture.item_id) == {
                "selections": 0,
                "suitability": 0,
                "publications": 0,
            }

        owner_detail = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert owner_detail.status_code == 200
        owner_body = owner_detail.json()
        assert owner_body["owner_decision_allowed"] is True
        assert len(owner_body["history"]) == 1
        ordinary_recheck = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/technical-recheck",
            headers=owner_headers,
            json={"review_fingerprint": owner_body["review_fingerprint"]},
        )
        assert ordinary_recheck.status_code == 409
        assert (
            ordinary_recheck.json()["detail"]["code"]
            == "CATALOGUE_MEDIA_TECHNICAL_RECHECK_R7_REQUIRED"
        )
        approved = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/approve",
            headers=owner_headers,
            json={
                "review_fingerprint": owner_body["review_fingerprint"],
                "reason": "Owner explicitly approved the exact R7 candidate.",
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        retry = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/approve",
            headers=owner_headers,
            json={
                "review_fingerprint": owner_body["review_fingerprint"],
                "reason": "Owner explicitly approved the exact R7 candidate.",
            },
        )
        assert retry.status_code == 200

    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, fixture.media_id)
        assert media is not None and media.processing_status == "approved"
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }
        assert await session.scalar(select(func.count()).select_from(R7ReviewerRecommendation)) == 1


async def test_r7f_concurrent_recommendations_form_one_linear_chain_and_role_revocation_is_fresh(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    first_reviewer = await _role_user(r7_database, reviewer=True)
    second_reviewer = await _role_user(r7_database, reviewer=True)
    async with r7_database.sessions() as session:
        context = await build_r7_review_context(session, registration_id=fixture.registration_id)

    async def recommend(user_id: UUID, outcome: str):
        async with r7_database.sessions.begin() as session:
            return await record_reviewer_recommendation(
                session,
                storage=fixture.storage,
                settings=fixture.settings,
                registration_id=fixture.registration_id,
                reviewer_user_id=user_id,
                expected_review_fingerprint=context.fingerprint,
                outcome=outcome,
                reason=f"Bounded recommendation from {user_id}.",
            )

    first, second = await asyncio.gather(
        recommend(first_reviewer, "recommend_approve"),
        recommend(second_reviewer, "needs_owner_review"),
    )
    assert first.replayed is False and second.replayed is False
    async with r7_database.sessions() as session:
        recommendations = list(
            await session.scalars(
                select(R7ReviewerRecommendation).order_by(R7ReviewerRecommendation.created_at)
            )
        )
        assert len(recommendations) == 2
        assert sum(value.supersedes_id is None for value in recommendations) == 1
        current = await current_recommendation(session, fixture.registration_id)
        assert current is not None
        assert current.supersedes_id in {value.id for value in recommendations}
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }

    async with r7_database.sessions.begin() as session:
        user = await session.get(User, first_reviewer)
        assert user is not None
        user.is_catalogue_reviewer = False
    async with r7_database.sessions.begin() as session:
        with pytest.raises(R7ReviewError, match="reviewer_authority_denied"):
            await record_reviewer_recommendation(
                session,
                storage=fixture.storage,
                settings=fixture.settings,
                registration_id=fixture.registration_id,
                reviewer_user_id=first_reviewer,
                expected_review_fingerprint=context.fingerprint,
                outcome="recommend_reject",
                reason="Revoked role must fail immediately.",
            )


async def test_r7f_v1_and_tampered_media_fail_closed_without_mutation(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    async with r7_database.sessions() as session:
        context = await build_r7_review_context(session, registration_id=fixture.registration_id)
    async with r7_database.sessions.begin() as session:
        media = await session.get(CatalogueMedia, fixture.media_id, with_for_update=True)
        assert media is not None
        media.public_attribution = "tampered-public-credit"
    async with r7_database.sessions.begin() as session:
        with pytest.raises(R7ReviewError, match="review_media_stale"):
            await record_reviewer_recommendation(
                session,
                storage=fixture.storage,
                settings=fixture.settings,
                registration_id=fixture.registration_id,
                reviewer_user_id=reviewer_id,
                expected_review_fingerprint=context.fingerprint,
                outcome="needs_owner_review",
                reason="Tampered media cannot be recommended.",
            )
    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7ReviewerRecommendation)) == 0
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }

    # Synthetic downgrade of the operation version proves the explicit v1 action fence.  This
    # test-only bypass does not claim that immutable production history may be rewritten.
    async with r7_database.engine.begin() as connection:
        await connection.execute(text("SET LOCAL session_replication_role = replica"))
        await connection.execute(
            text(
                "UPDATE r7_candidate_registration_operations SET "
                "operation_version = 'r7c-registration-v1', "
                "attribution_projection_version = NULL, "
                "attribution_projection_fingerprint = NULL, attribution_required = NULL, "
                "public_attribution = NULL WHERE id = :registration_id"
            ),
            {"registration_id": fixture.registration_id},
        )
    async with r7_database.sessions() as session:
        with pytest.raises(R7ReviewError, match="review_registration_version_denied"):
            await build_r7_review_context(session, registration_id=fixture.registration_id)


async def test_r7f_owner_rejection_preserves_r7_evidence_and_has_no_downstream_effects(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)
    async with AsyncExitStack() as stack:
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        detail = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert detail.status_code == 200
        rejected = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/reject",
            headers=owner_headers,
            json={
                "review_fingerprint": detail.json()["review_fingerprint"],
                "reason": "Owner explicitly rejected the exact R7 candidate.",
            },
        )
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["status"] == "rejected"

    async with r7_database.sessions() as session:
        operation = await session.get(R7CandidateRegistrationOperation, fixture.registration_id)
        media = await session.get(CatalogueMedia, fixture.media_id)
        assert operation is not None and operation.catalogue_media_id == fixture.media_id
        assert media is not None and media.processing_status == "rejected"
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }
        assert await session.scalar(select(func.count()).select_from(R7OperationActor)) > 0
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaDecision)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaItemPublication))
            == 0
        )


async def test_r7f_same_request_session_reloads_revoked_reviewer_before_lookup_or_replay(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)

    async with r7_database.sessions() as request_session:
        cached = await request_session.get(User, reviewer_id)
        assert cached is not None and cached.is_catalogue_reviewer is True
        await request_session.commit()

        async with r7_database.sessions.begin() as revocation_session:
            current = await revocation_session.get(User, reviewer_id, with_for_update=True)
            assert current is not None
            current.is_catalogue_reviewer = False

        # The deliberately unknown registration proves authority is checked before target lookup
        # or replay disclosure, even though request_session still holds the old ORM identity.
        async with request_session.begin():
            with pytest.raises(R7ReviewError, match="reviewer_authority_denied"):
                await record_reviewer_recommendation(
                    request_session,
                    storage=fixture.storage,
                    settings=fixture.settings,
                    registration_id=uuid4(),
                    reviewer_user_id=reviewer_id,
                    expected_review_fingerprint=b"r" * 32,
                    outcome="recommend_approve",
                    reason="Revoked authority must win before resource lookup.",
                )

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7ReviewerRecommendation)) == 0
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("is_catalogue_reviewer", False),
        ("status", "disabled"),
        ("deleted_at", "clock_timestamp()"),
    ],
)
async def test_r7f_same_request_session_rejects_inactive_or_deleted_reviewer(
    r7_database,
    column: str,
    value: object,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    async with r7_database.sessions() as request_session:
        cached = await request_session.get(User, reviewer_id)
        assert cached is not None and cached.is_catalogue_reviewer is True
        await request_session.commit()

        assignment = f"{column} = {value}" if value == "clock_timestamp()" else f"{column} = :value"
        parameters = {"reviewer_id": reviewer_id}
        if value != "clock_timestamp()":
            parameters["value"] = value
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(f"UPDATE users SET {assignment} WHERE id = :reviewer_id"),  # noqa: S608
                parameters,
            )

        async with request_session.begin():
            with pytest.raises(R7ReviewError, match="reviewer_authority_denied"):
                await record_reviewer_recommendation(
                    request_session,
                    storage=fixture.storage,
                    settings=fixture.settings,
                    registration_id=fixture.registration_id,
                    reviewer_user_id=reviewer_id,
                    expected_review_fingerprint=b"r" * 32,
                    outcome="recommend_approve",
                    reason="Inactive or deleted Reviewer must fail before replay.",
                )


@pytest.mark.parametrize(
    ("change", "expected_code"),
    [
        ({"is_owner_admin": False}, "owner_authority_denied"),
        ({"status": "disabled"}, "owner_authority_denied"),
        ({"deleted_at": "clock_timestamp()"}, "owner_authority_denied"),
    ],
)
async def test_r7f_same_request_session_reloads_owner_role_status_and_deletion(
    r7_database,
    change: dict[str, object],
    expected_code: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    async with r7_database.sessions() as request_session:
        cached = await request_session.get(User, fixture.owner_id)
        assert cached is not None and cached.is_owner_admin is True
        await request_session.commit()

        column, value = next(iter(change.items()))
        assignment = f"{column} = {value}" if value == "clock_timestamp()" else f"{column} = :value"
        parameters = {"owner_id": fixture.owner_id}
        if value != "clock_timestamp()":
            parameters["value"] = value
        async with r7_database.engine.begin() as connection:
            await connection.execute(
                text(f"UPDATE users SET {assignment} WHERE id = :owner_id"),  # noqa: S608
                parameters,
            )

        async with request_session.begin():
            with pytest.raises(R7ReviewError, match=expected_code):
                await assert_r7_owner_action_current(
                    request_session,
                    storage=fixture.storage,
                    settings=fixture.settings,
                    media_id=uuid4(),
                    owner_user_id=fixture.owner_id,
                    expected_review_fingerprint=b"o" * 32,
                )


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_r7f_owner_handlers_refresh_cached_request_authority_before_exact_resource(
    r7_database,
    decision: str,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    async with r7_database.sessions() as request_session:
        cached = await request_session.get(User, fixture.owner_id)
        assert cached is not None and cached.is_owner_admin is True
        await request_session.commit()
        async with r7_database.sessions.begin() as revocation_session:
            current = await revocation_session.get(User, fixture.owner_id, with_for_update=True)
            assert current is not None
            current.is_owner_admin = False

        app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)
        request = Request(
            {
                "type": "http",
                "method": "POST",
                "path": f"/api/v1/catalogue/review/media/{fixture.media_id}/{decision}",
                "headers": [],
                "app": app,
            }
        )
        handler = approve_catalogue_media if decision == "approve" else reject_catalogue_media
        payload = ReviewReasonRequest(
            review_fingerprint="00" * 32,
            reason="Cached Owner role must not authorize this mutation.",
        )
        with pytest.raises(HTTPException) as denied:
            await handler(
                media_id=fixture.media_id,
                payload=payload,
                request=request,
                auth=SimpleNamespace(user=cached),  # type: ignore[arg-type]
                session=request_session,
                storage=fixture.storage,
            )
        assert denied.value.status_code == 403

    async with r7_database.sessions() as session:
        media = await session.get(CatalogueMedia, fixture.media_id)
        assert media is not None and media.processing_status == "pending_review"
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }


async def test_r7f_actual_object_overwrite_delete_matrix_fails_closed_for_all_mutations(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)

    async with r7_database.sessions() as session:
        context = await build_r7_review_context(session, registration_id=fixture.registration_id)
        media = await session.get(CatalogueMedia, fixture.media_id)
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative)
                .where(CatalogueMediaDerivative.catalogue_media_id == fixture.media_id)
                .order_by(CatalogueMediaDerivative.kind)
            )
        )
        assert media is not None and media.original_storage_key is not None
        exact_keys = [media.original_storage_key, *(row.storage_key for row in derivatives)]
        baseline_audits = int(
            await session.scalar(select(func.count()).select_from(AuditEvent)) or 0
        )

    async with AsyncExitStack() as stack:
        reviewer, reviewer_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=reviewer_id,
        )
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        for key in exact_keys:
            original = fixture.storage.objects[key]
            same_size_tamper = bytes([original[0] ^ 1]) + original[1:]
            assert len(same_size_tamper) == len(original)
            for replacement in (same_size_tamper, None):
                if replacement is None:
                    fixture.storage.objects.pop(key)
                else:
                    fixture.storage.objects[key] = replacement
                try:
                    recommendation = await reviewer.post(
                        f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
                        headers=reviewer_headers,
                        json={
                            "review_fingerprint": context.fingerprint.hex(),
                            "outcome": "needs_owner_review",
                            "reason": "Actual stored bytes must still match.",
                        },
                    )
                    assert recommendation.status_code == 409, recommendation.text
                    for action in ("approve", "reject"):
                        response = await owner.post(
                            f"/api/v1/catalogue/review/media/{fixture.media_id}/{action}",
                            headers=owner_headers,
                            json={
                                "review_fingerprint": context.fingerprint.hex(),
                                "reason": "Actual stored bytes must still match.",
                            },
                        )
                        assert response.status_code == 409, response.text
                finally:
                    fixture.storage.objects[key] = original

    async with r7_database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(R7ReviewerRecommendation)) == 0
        assert (
            int(await session.scalar(select(func.count()).select_from(AuditEvent)) or 0)
            == baseline_audits
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "delete_catalogue_media_objects")
            )
            == 0
        )
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }


async def test_r7f_real_garage_overwrite_delete_matrix_fails_closed_for_all_mutations(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure the isolated Garage service for R7F.1 byte-integrity proof")
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id=f"r7f1-garage-worker-{uuid4()}",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=SecretStr(access_key),
        s3_secret_key=SecretStr(secret_key),
        s3_manage_bucket=True,
    )
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin=ORIGIN)
    fixture = await _processed_candidate(r7_database, storage=storage, settings=settings)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    app = create_app(settings=settings, database=r7_database, storage=storage)

    async with r7_database.sessions() as session:
        context = await build_r7_review_context(session, registration_id=fixture.registration_id)
        media = await session.get(CatalogueMedia, fixture.media_id)
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative)
                .where(CatalogueMediaDerivative.catalogue_media_id == fixture.media_id)
                .order_by(CatalogueMediaDerivative.kind)
            )
        )
        assert media is not None and media.original_storage_key is not None
        exact_objects = [
            (media.original_storage_key, media.detected_media_type or "image/jpeg"),
            *((row.storage_key, row.media_type) for row in derivatives),
        ]
        cleanup_keys = [fixture.temp_key, media.quarantine_storage_key]
        cleanup_keys.extend(key for key, _content_type in exact_objects)
        baseline_audits = int(
            await session.scalar(select(func.count()).select_from(AuditEvent)) or 0
        )

    try:
        async with AsyncExitStack() as stack:
            reviewer, reviewer_headers = await _authenticated_client(
                stack,
                app=app,
                database=r7_database,
                settings=settings,
                user_id=reviewer_id,
            )
            owner, owner_headers = await _authenticated_client(
                stack,
                app=app,
                database=r7_database,
                settings=settings,
                user_id=fixture.owner_id,
            )
            for key, content_type in exact_objects:
                original = await storage.get(key=key)
                same_size_tamper = bytes([original[0] ^ 1]) + original[1:]
                assert len(same_size_tamper) == len(original)
                for replacement in (same_size_tamper, None):
                    if replacement is None:
                        await storage.delete(key=key)
                    else:
                        await storage.put(key=key, body=replacement, content_type=content_type)
                    try:
                        recommendation = await reviewer.post(
                            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
                            headers=reviewer_headers,
                            json={
                                "review_fingerprint": context.fingerprint.hex(),
                                "outcome": "needs_owner_review",
                                "reason": "Garage bytes must match the sealed candidate.",
                            },
                        )
                        assert recommendation.status_code == 409, recommendation.text
                        for action in ("approve", "reject"):
                            response = await owner.post(
                                f"/api/v1/catalogue/review/media/{fixture.media_id}/{action}",
                                headers=owner_headers,
                                json={
                                    "review_fingerprint": context.fingerprint.hex(),
                                    "reason": "Garage bytes must match the sealed candidate.",
                                },
                            )
                            assert response.status_code == 409, response.text
                    finally:
                        await storage.put(key=key, body=original, content_type=content_type)

        async with r7_database.sessions() as session:
            assert (
                await session.scalar(select(func.count()).select_from(R7ReviewerRecommendation))
                == 0
            )
            assert (
                int(await session.scalar(select(func.count()).select_from(AuditEvent)) or 0)
                == baseline_audits
            )
            assert await product_effect_counts(session, fixture.item_id) == {
                "selections": 0,
                "suitability": 0,
                "publications": 0,
            }
    finally:
        for key in cleanup_keys:
            await storage.delete(key=key)
        for key in cleanup_keys:
            with pytest.raises(StorageNotFound):
                await storage.head(key=key)


async def test_r7f_reject_does_not_enqueue_generic_cleanup_and_terminal_history_remains_readable(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    reviewer_id = await _role_user(r7_database, reviewer=True)
    app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)
    async with AsyncExitStack() as stack:
        reviewer, reviewer_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=reviewer_id,
        )
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        detail = await reviewer.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        fingerprint = detail.json()["review_fingerprint"]
        recommendation = await reviewer.post(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}/recommendations",
            headers=reviewer_headers,
            json={
                "review_fingerprint": fingerprint,
                "outcome": "recommend_reject",
                "reason": "Recorded recommendation must survive the Owner decision.",
            },
        )
        assert recommendation.status_code == 200
        rejected = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/reject",
            headers=owner_headers,
            json={
                "review_fingerprint": fingerprint,
                "reason": "Owner rejects while retaining immutable R7 history.",
            },
        )
        assert rejected.status_code == 200

        async with r7_database.sessions() as session:
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(BackgroundJob)
                    .where(BackgroundJob.kind == "delete_catalogue_media_objects")
                )
                == 0
            )
        retained_objects = dict(fixture.storage.objects)
        assert (
            await delete_catalogue_media_objects(
                r7_database.sessions,
                fixture.storage,
                media_id=fixture.media_id,
                submitter_user_id=uuid4(),
            )
            == "r7-candidate-objects-retained"
        )
        assert fixture.storage.objects == retained_objects

        async with r7_database.sessions.begin() as session:
            actor = await session.scalar(
                select(R7OperationActor).where(
                    R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                    R7OperationActor.non_user_identity == "r7-orchestrator",
                )
            )
            job = await session.get(R7MediaRecoveryJob, fixture.job_id)
            assert actor is not None and job is not None
            await R7FoundationRepository().transition(
                session,
                actor=actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job.id,
                    resource_id=job.id,
                    current=R7JobState.RUNNING,
                    target=R7JobState.COMPLETED,
                    version=job.lock_version,
                    authorization_reference=job.authorization_reference,
                ),
            )

        worker = Worker(
            r7_database.sessions,
            fixture.settings,
            NullEmail(),
            fixture.storage,
            worker_id=f"{fixture.settings.worker_id}:drain",
        )
        while await worker.run_once():
            pass

        history = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert history.status_code == 200, history.text
        payload = history.json()
        assert payload["actionable"] is False
        assert payload["review_fingerprint"] is None
        assert payload["recommendation_allowed"] is False
        assert payload["owner_decision_allowed"] is False
        assert [entry["outcome"] for entry in payload["history"]] == ["recommend_reject"]
        assert payload["owner_decision"]["outcome"] == "rejected"

    async with r7_database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "delete_catalogue_media_objects")
            )
            == 0
        )
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }


async def test_r7f_approved_history_survives_terminal_parent_without_actionability(
    r7_database,
) -> None:  # type: ignore[no-untyped-def]
    fixture = await _processed_candidate(r7_database)
    app = create_app(settings=fixture.settings, database=r7_database, storage=fixture.storage)
    async with AsyncExitStack() as stack:
        owner, owner_headers = await _authenticated_client(
            stack,
            app=app,
            database=r7_database,
            settings=fixture.settings,
            user_id=fixture.owner_id,
        )
        detail = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        approved = await owner.post(
            f"/api/v1/catalogue/review/media/{fixture.media_id}/approve",
            headers=owner_headers,
            json={
                "review_fingerprint": detail.json()["review_fingerprint"],
                "reason": "Owner approves while retaining immutable R7 history.",
            },
        )
        assert approved.status_code == 200

        async with r7_database.sessions.begin() as session:
            actor = await session.scalar(
                select(R7OperationActor).where(
                    R7OperationActor.operation_kind == R7OperationKind.JOB_TRANSITION,
                    R7OperationActor.non_user_identity == "r7-orchestrator",
                )
            )
            job = await session.get(R7MediaRecoveryJob, fixture.job_id)
            assert actor is not None and job is not None
            await R7FoundationRepository().transition(
                session,
                actor=actor,
                request=_transition(
                    operation=R7OperationKind.JOB_TRANSITION,
                    resource=R7ResourceKind.JOB,
                    job_id=job.id,
                    resource_id=job.id,
                    current=R7JobState.RUNNING,
                    target=R7JobState.COMPLETED,
                    version=job.lock_version,
                    authorization_reference=job.authorization_reference,
                ),
            )

        history = await owner.get(
            f"/api/v1/catalogue/review/r7-candidates/{fixture.registration_id}"
        )
        assert history.status_code == 200, history.text
        payload = history.json()
        assert payload["media_status"] == "approved"
        assert payload["review_fingerprint"] is None
        assert payload["recommendation_allowed"] is False
        assert payload["owner_decision_allowed"] is False
        assert payload["owner_decision"] == {
            "outcome": "approved",
            "reason": "Owner approves while retaining immutable R7 history.",
            "created_at": payload["owner_decision"]["created_at"],
        }

    async with r7_database.sessions() as session:
        assert await product_effect_counts(session, fixture.item_id) == {
            "selections": 0,
            "suitability": 0,
            "publications": 0,
        }
