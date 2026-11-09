"""Continue a human-exported/ingressed R7 handoff through bounded Owner publication."""

# This bounded evidence runner performs small local fixture-file operations around
# the async database workflow; they never touch network-backed paths.
# ruff: noqa: ASYNC240

from __future__ import annotations

import argparse
import asyncio
import json
import os
from contextlib import AsyncExitStack
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import make_url
from tests.integration.test_r7f_review import _authenticated_client, _role_user
from tests.integration.test_r7h_rerun_pilot import (
    _complete_attempt,
    _record_qa,
    _register_candidate,
)

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.factory import build_object_storage, create_app
from scale_model_collection.models import CatalogueItem, CatalogueMedia
from scale_model_collection.r7_models import (
    R7ExternalResultReceipt,
    R7GenerationPacket,
    R7MediaRecoveryJob,
    R7RenderAttempt,
    R7SubjectIdentityVersion,
)
from scale_model_collection.r7_review import product_effect_counts


def _guarded_database_url() -> str:
    value = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(value)
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R8B2 R7 finalizer requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R8B2 R7 finalizer requires an isolated PostgreSQL *_test database")
    return value


async def _wait_for_worker(database: Database, job_id: UUID) -> R7ExternalResultReceipt:
    for _ in range(60):
        async with database.sessions() as session:
            receipt = await session.scalar(
                select(R7ExternalResultReceipt).where(R7ExternalResultReceipt.job_id == job_id)
            )
            if receipt is not None and receipt.state == "accepted_for_qa":
                return receipt
        await asyncio.sleep(0.5)
    raise RuntimeError("real worker did not accept the ingressed result for QA")


async def _unsafe_headers(client: AsyncClient) -> dict[str, str]:
    token = client.cookies.get("XSRF-TOKEN")
    if not token:
        raise RuntimeError("authenticated client has no CSRF token")
    return {"Origin": "http://testserver", "X-XSRF-TOKEN": token}


async def _run(state_path: Path, output: Path) -> None:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    image_path = Path(state["image_path"])
    body = image_path.read_bytes()
    database = Database(_guarded_database_url())
    settings = get_settings()
    storage = build_object_storage(settings)
    try:
        job_id = UUID(state["job_id"])
        receipt = await _wait_for_worker(database, job_id)
        async with database.sessions() as session:
            job = await session.get(R7MediaRecoveryJob, job_id)
            subject = await session.get(R7SubjectIdentityVersion, UUID(state["subject_id"]))
            packet = await session.get(R7GenerationPacket, UUID(state["packet_id"]))
            attempt = await session.get(R7RenderAttempt, UUID(state["attempt_id"]))
            item = await session.get(CatalogueItem, UUID(state["catalogue_item_id"]))
            if None in (job, subject, packet, attempt, item):
                raise RuntimeError("sealed R7 graph is incomplete")
            graph = SimpleNamespace(
                owner_id=UUID(state["owner_user_id"]),
                item_id=item.id,
                job_id=job.id,
                attempt_id=attempt.id,
                handoff_id=UUID(state["handoff_id"]),
                subject_id=subject.id,
                packet_id=packet.id,
                source_id=None,
                source_checksum=None,
                rights_id=None,
                rights_fingerprint=packet.reference_set_fingerprint,
                facts=subject.facts_fingerprint,
                attempt_actor_id=attempt.created_by_actor_id,
            )
        result = SimpleNamespace(
            ingress=SimpleNamespace(external_result_id=receipt.id),
            body=body,
        )
        qa = await _record_qa(database, storage, settings, graph, result, factual_pass=True)
        await _complete_attempt(database, graph, result, qa)
        registered = await _register_candidate(database, storage, settings, graph, result, qa)

        async with database.sessions() as session:
            effects_after_registration = await product_effect_counts(session, graph.item_id)
        if effects_after_registration != {"selections": 0, "suitability": 0, "publications": 0}:
            raise RuntimeError(
                f"registration created product effects: {effects_after_registration}"
            )

        reviewer_id = await _role_user(database, reviewer=True)
        ordinary_id = await _role_user(database)
        other_owner_id = await _role_user(database, owner=True)
        app = create_app(settings=settings, database=database, storage=storage)
        async with AsyncExitStack() as stack:
            guest = await stack.enter_async_context(
                AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")
            )
            reviewer, reviewer_headers = await _authenticated_client(
                stack, app=app, database=database, settings=settings, user_id=reviewer_id
            )
            ordinary, _ordinary_headers = await _authenticated_client(
                stack, app=app, database=database, settings=settings, user_id=ordinary_id
            )
            other_owner, other_owner_headers = await _authenticated_client(
                stack, app=app, database=database, settings=settings, user_id=other_owner_id
            )
            owner, owner_headers = await _authenticated_client(
                stack, app=app, database=database, settings=settings, user_id=graph.owner_id
            )

            guest_list = await guest.get("/api/v1/catalogue/review/r7-candidates")
            ordinary_list = await ordinary.get("/api/v1/catalogue/review/r7-candidates")
            detail = await reviewer.get(
                f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}"
            )
            if (guest_list.status_code, ordinary_list.status_code, detail.status_code) != (
                401,
                403,
                200,
            ):
                raise RuntimeError("R7 read role matrix failed")
            review_fingerprint = detail.json()["review_fingerprint"]
            reviewer_denied = await reviewer.post(
                f"/api/v1/catalogue/review/media/{registered.media_id}/approve",
                headers=reviewer_headers,
                json={"review_fingerprint": review_fingerprint, "reason": "Reviewer is advisory."},
            )
            if reviewer_denied.status_code != 403:
                raise RuntimeError(
                    f"Reviewer approval was not denied: {reviewer_denied.status_code}"
                )
            recommendation = await reviewer.post(
                f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}/recommendations",
                headers=reviewer_headers,
                json={
                    "review_fingerprint": review_fingerprint,
                    "outcome": "recommend_approve",
                    "reason": "Synthetic R8B2 human handoff candidate checked.",
                },
            )
            if recommendation.status_code != 200:
                raise RuntimeError(f"Reviewer recommendation failed: {recommendation.text}")

            other_detail = await other_owner.get(
                f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}"
            )
            if other_detail.status_code != 200 or other_detail.json()["owner_decision_allowed"]:
                raise RuntimeError(
                    "unbound Owner detail did not expose a read-only decision boundary"
                )
            other_denied = await other_owner.post(
                f"/api/v1/catalogue/review/media/{registered.media_id}/approve",
                headers=other_owner_headers,
                json={
                    "review_fingerprint": other_detail.json()["review_fingerprint"],
                    "reason": "This different Owner is not bound to the task.",
                },
            )
            if other_denied.status_code != 404:
                raise RuntimeError(f"unbound Owner decision returned {other_denied.status_code}")

            owner_detail = await owner.get(
                f"/api/v1/catalogue/review/r7-candidates/{registered.registration_id}"
            )
            if owner_detail.status_code != 200 or not owner_detail.json()["owner_decision_allowed"]:
                raise RuntimeError("task Owner is not allowed to decide")
            approved = await owner.post(
                f"/api/v1/catalogue/review/media/{registered.media_id}/approve",
                headers=owner_headers,
                json={
                    "review_fingerprint": owner_detail.json()["review_fingerprint"],
                    "reason": "Task Owner explicitly approves the human-ingressed synthetic candidate.",
                },
            )
            if approved.status_code != 200:
                raise RuntimeError(f"task Owner approval failed: {approved.text}")

            async with database.sessions() as session:
                effects_after_review = await product_effect_counts(session, graph.item_id)
            if effects_after_review != {"selections": 0, "suitability": 0, "publications": 0}:
                raise RuntimeError(f"review created product effects: {effects_after_review}")

            authoring = await owner.get(f"/api/v1/catalogue/authoring/items/{graph.item_id}")
            authoring_body = authoring.json()
            if authoring_body["editorial_state"] != "published":
                item_published = await owner.post(
                    f"/api/v1/catalogue/authoring/items/{graph.item_id}/publish",
                    headers=owner_headers,
                    json={"expected_lock_version": authoring_body["lock_version"]},
                )
                if item_published.status_code != 200:
                    raise RuntimeError(f"Catalogue item publication failed: {item_published.text}")
            selected = await owner.post(
                f"/api/v1/catalogue/review/media/{registered.media_id}/select",
                headers=owner_headers,
                json={},
            )
            if selected.status_code != 200:
                raise RuntimeError(f"ordinary Owner selection failed: {selected.text}")
            illustration = await owner.get(
                f"/api/v1/catalogue/review/illustrations/items/{graph.item_id}"
            )
            illustration_body = illustration.json()
            suitable = await owner.put(
                f"/api/v1/catalogue/review/illustrations/items/{graph.item_id}/decision",
                headers=owner_headers,
                json={
                    "expected_selection_fingerprint": illustration_body["selection"][
                        "selection_fingerprint"
                    ],
                    "expected_item_lock_version": illustration_body["item_lock_version"],
                    "decision": "suitable",
                    "comment": None,
                },
            )
            if suitable.status_code != 200:
                raise RuntimeError(f"ordinary Owner suitability failed: {suitable.text}")
            readiness = await owner.get(
                f"/api/v1/catalogue/review/illustrations/items/{graph.item_id}/publication"
            )
            readiness_body = readiness.json()
            if readiness.status_code != 200 or not readiness_body["ready"]:
                raise RuntimeError(f"R7 candidate is not publication-ready: {readiness.text}")
            publication = await owner.post(
                f"/api/v1/catalogue/review/illustrations/items/{graph.item_id}/publication/publish",
                headers=owner_headers,
                json={"expected_readiness_fingerprint": readiness_body["readiness_fingerprint"]},
            )
            if publication.status_code != 200:
                raise RuntimeError(f"ordinary Owner publication failed: {publication.text}")
            public = await guest.get(f"/api/v1/catalogue/items/{graph.item_id}")
            if public.status_code != 200 or public.json()["primary_image"]["media_id"] != str(
                registered.media_id
            ):
                raise RuntimeError(
                    f"public projection did not expose exact R7 media: {public.text}"
                )

        async with database.sessions() as session:
            media = await session.get(CatalogueMedia, registered.media_id)
            effects_final = await product_effect_counts(session, graph.item_id)
            if media is None:
                raise RuntimeError("registered media disappeared")
        result_payload = {
            "attempt_id": str(graph.attempt_id),
            "catalogue_item_id": str(graph.item_id),
            "catalogue_media_id": str(registered.media_id),
            "candidate_registration_id": str(registered.registration_id),
            "effects_after_registration": effects_after_registration,
            "effects_after_review": effects_after_review,
            "effects_final": effects_final,
            "guest_list_status": guest_list.status_code,
            "ordinary_list_status": ordinary_list.status_code,
            "other_owner_decision_status": other_denied.status_code,
            "owner_decision_status": approved.status_code,
            "public_exact_media": True,
            "reviewer_decision_status": reviewer_denied.status_code,
            "reviewer_recommendation_status": recommendation.status_code,
            "technical_qa": qa.technical.outcome,
            "factual_visual_qa": qa.factual.outcome,
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(result_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps({"ok": True, **result_payload}, sort_keys=True), flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.state, arguments.output))


if __name__ == "__main__":
    main()
