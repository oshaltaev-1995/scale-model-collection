"""PostgreSQL acceptance coverage for the bounded Catalogue timeline."""

import base64
import json
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event, func, select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueFactAssertion,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueItemSourceLink,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueMerge,
    CatalogueSource,
    CatalogueSourceRecord,
    User,
)
from scale_model_collection.security import utcnow


async def _owner_item(
    client: AsyncClient, database: Database, settings: Settings
) -> tuple[dict[str, str], UUID]:
    headers = await _register_verify_login(
        client, database, settings, email="timeline-owner@example.com"
    )
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "timeline-owner@example.com"))
        assert owner is not None
        owner.is_owner_admin = True
    manufacturer = await client.post(
        "/api/v1/catalogue/authoring/manufacturers",
        headers=headers,
        json={"name": "Timeline Models"},
    )
    assert manufacturer.status_code == 201, manufacturer.text
    item = await client.post(
        "/api/v1/catalogue/authoring/items",
        headers=headers,
        json={
            "manufacturer_id": manufacturer.json()["id"],
            "name": "Timeline vehicle",
        },
    )
    assert item.status_code == 201, item.text
    return headers, UUID(item.json()["id"])


async def _create_item(
    client: AsyncClient, headers: dict[str, str], manufacturer_id: str, name: str
) -> UUID:
    response = await client.post(
        "/api/v1/catalogue/authoring/items",
        headers=headers,
        json={"manufacturer_id": manufacturer_id, "name": name},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


def _raw_cursor(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


@pytest.mark.integration
async def test_owner_reads_authoring_history_without_duplicate_created_event(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, item_id = await _owner_item(client, database, settings)

    response = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline",
        headers=headers,
        params=[("family", "record"), ("limit", "1")],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["item"]["id"] == str(item_id)
    assert [event["event_type"] for event in body["items"]] == ["record.authoring_created"]
    assert body["next_cursor"] is None
    assert "email" not in response.text


@pytest.mark.integration
async def test_all_source_families_are_distinct_safe_and_tombstone_readable(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, survivor_id = await _owner_item(client, database, settings)
    manufacturer = await client.get(
        f"/api/v1/catalogue/authoring/items/{survivor_id}", headers=headers
    )
    assert manufacturer.status_code == 200
    duplicate_id = await _create_item(
        client,
        headers,
        manufacturer.json()["manufacturer_id"],
        "Timeline duplicate",
    )
    now = utcnow()
    private_sentinel = "R2D2C-PRIVATE-STORAGE-EVIDENCE-SENTINEL"
    checksum = b"c" * 32
    selection_fingerprint = b"s" * 32
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "timeline-owner@example.com"))
        item = await session.get(CatalogueItem, survivor_id)
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert owner is not None and item is not None and duplicate is not None

        source = CatalogueSource(
            id=uuid4(),
            source_key="timeline-source",
            name="Timeline source",
            source_type="structured_file",
            adapter_key="timeline-test",
            enabled=True,
        )
        session.add(source)
        await session.flush()
        batch = CatalogueIngestionBatch(
            id=uuid4(),
            source_id=source.id,
            request_key="timeline-batch",
            status="closed",
            parser_version="test-v1",
            completed_at=now,
        )
        session.add(batch)
        await session.flush()
        source_record = CatalogueSourceRecord(
            id=uuid4(),
            batch_id=batch.id,
            source_id=source.id,
            source_record_key="timeline-record",
            identity_kind="opaque",
            identity_stability="stable",
            raw_payload_json={"private": private_sentinel},
            raw_record_sha256=b"r" * 32,
            candidate_json={"private": private_sentinel},
            candidate_sha256=b"k" * 32,
            status="applied",
            proposed_action="update",
            target_catalogue_item_id=survivor_id,
            reviewed_at=now + timedelta(seconds=1),
            applied_at=now + timedelta(seconds=2),
            review_metadata_json={"private": private_sentinel},
            applied_change_json={"private": private_sentinel},
        )
        session.add(source_record)
        await session.flush()
        source_link = CatalogueItemSourceLink(
            id=uuid4(),
            source_id=source.id,
            source_record_key=source_record.source_record_key,
            catalogue_item_id=survivor_id,
            first_seen_record_id=source_record.id,
            latest_seen_record_id=source_record.id,
            last_applied_record_id=source_record.id,
        )
        fact = CatalogueFactAssertion(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            original_catalogue_item_id=survivor_id,
            fact_key="colour_name",
            value_json={"private": private_sentinel},
            value_sha256=b"v" * 32,
            evidence_origin="operator_curation",
            evidence_status="verified",
            source_record_id=source_record.id,
        )
        media = CatalogueMedia(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            original_target_catalogue_item_id=survivor_id,
            submitter_user_id=owner.id,
            reviewer_user_id=owner.id,
            quarantine_storage_key=f"{private_sentinel}/quarantine",
            original_storage_key=f"{private_sentinel}/original",
            original_filename=f"{private_sentinel}.png",
            declared_media_type="image/png",
            detected_media_type="image/png",
            byte_size=128,
            width=640,
            height=400,
            content_sha256=checksum,
            processing_status="approved",
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="timeline-v1",
            rights_declared_at=now,
            rights_confirmed=True,
            evidence_note=private_sentinel,
            attribution_required=False,
            review_fingerprint=b"f" * 32,
            reviewed_at=now + timedelta(seconds=3),
            sort_order=0,
            is_primary=False,
            upload_expires_at=now + timedelta(days=1),
        )
        selection = CatalogueItemMediaSelection(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            catalogue_media_id=media.id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            source="manual_upload",
            selected_by_user_id=owner.id,
        )
        decision = CatalogueItemMediaDecision(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            catalogue_media_id=media.id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            decision="suitable",
            comment=private_sentinel,
            reviewer_user_id=owner.id,
            decision_source="owner",
            source_ref=private_sentinel,
        )
        publication = CatalogueMediaItemPublication(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            event_number=1,
            event_type="published",
            policy_version="timeline-v1",
            catalogue_media_id=media.id,
            decision_id=decision.id,
            selection_id=selection.id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            media_review_fingerprint=b"1" * 32,
            canonical_review_fingerprint=b"2" * 32,
            derivative_manifest_fingerprint=b"3" * 32,
            item_facts_fingerprint=b"4" * 32,
            readiness_fingerprint=b"5" * 32,
            publication_request_fingerprint=b"6" * 32,
            actor_user_id=owner.id,
        )
        cohort = CatalogueMediaCohortPublication(
            id=uuid4(),
            scope_kind="manufacturer",
            scope_key=str(item.manufacturer_id),
            policy_version="legacy-v1",
            item_count=1,
            readiness_fingerprint=b"7" * 32,
            published_by_user_id=owner.id,
            published_at=now + timedelta(seconds=4),
        )
        cohort_item = CatalogueMediaCohortPublicationItem(
            publication_id=cohort.id,
            catalogue_item_id=survivor_id,
            catalogue_media_id=media.id,
            decision_id=decision.id,
            selection_id=selection.id,
            ordinal=1,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
        )
        quick = CatalogueMediaQuickPublishIntent(
            id=uuid4(),
            catalogue_item_id=survivor_id,
            catalogue_media_id=media.id,
            owner_user_id=owner.id,
            idempotency_key=uuid4(),
            request_fingerprint=b"8" * 32,
            authorization_fingerprint=b"9" * 32,
            rights_declaration_fingerprint=b"a" * 32,
            upload_identity_fingerprint=b"b" * 32,
            expected_item_lock_version=item.lock_version,
            effective_item_lock_version=item.lock_version,
            expected_item_facts_fingerprint=b"d" * 32,
            initial_editorial_state="draft",
            authorize_suitability=True,
            authorize_item_publication=True,
            authorize_record_publication=True,
            status="processing",
            current_step="processing",
        )
        quick_step = CatalogueMediaQuickPublishStep(
            id=uuid4(),
            intent_id=quick.id,
            step_name="processing",
            attempt_number=1,
            status="succeeded",
            outcome_code="processed",
            domain_resource_type="catalogue_media",
            domain_resource_id=media.id,
            evidence_json={"private": private_sentinel},
        )
        batch_publication = CatalogueMediaBatchPublication(
            id=uuid4(),
            owner_user_id=owner.id,
            idempotency_key=uuid4(),
            request_fingerprint=b"e" * 32,
            item_count=1,
            status="completed",
            success_count=0,
            skipped_count=0,
            stale_count=0,
            blocked_count=1,
            failed_count=0,
            started_at=now,
            completed_at=now + timedelta(seconds=5),
        )
        batch_item = CatalogueMediaBatchPublicationItem(
            id=uuid4(),
            batch_id=batch_publication.id,
            catalogue_item_id=survivor_id,
            ordinal=1,
            expected_publication_fingerprint=b"g" * 32,
            execution_state="completed",
            intended_result="success",
            result="blocked",
            outcome_code="rights_changed",
            blockers_json=[private_sentinel],
            attempt_count=1,
            catalogue_media_id=media.id,
            started_at=now,
            completed_at=now + timedelta(seconds=5),
        )
        merge = CatalogueMerge(
            id=uuid4(),
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner.id,
            reason=private_sentinel,
            preview_sha256=b"h" * 32,
            plan_summary_json={"private": private_sentinel},
            created_at=now + timedelta(seconds=6),
        )
        duplicate.merged_into_id = survivor_id
        duplicate.merged_at = merge.created_at
        hidden_audit = AuditEvent(
            id=uuid4(),
            actor_user_id=owner.id,
            action="catalogue_media.hidden",
            resource_type="catalogue_media",
            resource_id=media.id,
            metadata_json={"private": private_sentinel},
            created_at=now + timedelta(seconds=7),
        )
        derivative = CatalogueMediaDerivative(
            id=uuid4(),
            catalogue_media_id=media.id,
            kind="thumbnail",
            storage_key=f"{private_sentinel}/thumbnail.webp",
            media_type="image/webp",
            byte_size=128,
            width=320,
            height=200,
        )
        session.add_all(
            [
                source_link,
                fact,
                media,
                hidden_audit,
            ]
        )
        await session.flush()
        session.add_all([selection, decision, cohort, quick, batch_publication, merge, derivative])
        await session.flush()
        session.add_all([publication, cohort_item, quick_step, batch_item])

    response = await client.get(
        f"/api/v1/catalogue/review/items/{survivor_id}/timeline",
        headers=headers,
        params={"limit": 50},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    families = {event["family"] for event in body["items"]}
    assert families == {"record", "provenance", "media", "publication", "automation", "merge"}
    event_types = [event["event_type"] for event in body["items"]]
    assert "media.reviewed" not in event_types
    assert "media.hidden" in event_types
    assert "publication.item_published" in event_types
    assert "publication.cohort_published" in event_types
    assert "automation.quick_authorized" in event_types
    assert "automation.quick_step" in event_types
    assert "automation.batch_authorized" in event_types
    assert "automation.batch_result" in event_types
    assert "merge.completed" in event_types
    assert private_sentinel not in response.text
    assert "quarantine_storage_key" not in response.text
    assert "evidence_json" not in response.text
    assert "blockers_json" not in response.text
    media_event = next(event for event in body["items"] if event["event_type"] == "media.submitted")
    assert media_event["preview"] == {"state": "unavailable", "url": None}
    assert (
        next(event for event in body["items"] if event["event_type"] == "automation.quick_step")[
            "actor_relationship"
        ]
        == "authorized_by"
    )
    assert (
        next(event for event in body["items"] if event["event_type"] == "automation.batch_result")[
            "parameters"
        ]["outcome"]
        == "rights_changed"
    )

    tombstone = await client.get(
        f"/api/v1/catalogue/review/items/{duplicate_id}/timeline",
        headers=headers,
        params=[("family", "merge")],
    )
    assert tombstone.status_code == 200, tombstone.text
    assert tombstone.json()["item"]["is_tombstone"] is True
    assert tombstone.json()["item"]["survivor_item_id"] == str(survivor_id)
    assert (
        tombstone.json()["items"][0]["technical_details"]["viewed_merge_role"]
        == "original_duplicate"
    )


@pytest.mark.integration
async def test_real_merge_and_moderation_preserve_event_identity_and_historical_preview(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, duplicate_id = await _owner_item(client, database, settings)
    item_response = await client.get(
        f"/api/v1/catalogue/authoring/items/{duplicate_id}", headers=headers
    )
    assert item_response.status_code == 200
    manufacturer_id = item_response.json()["manufacturer_id"]
    survivor_id = await _create_item(client, headers, manufacturer_id, "Timeline vehicle")
    final_survivor_id = await _create_item(client, headers, manufacturer_id, "Timeline vehicle")
    now = utcnow()
    checksum = b"m" * 32
    selection_fingerprint = b"s" * 32
    private_sentinel = "R2D2C1-PRIVATE-HISTORY-SENTINEL"
    media_id = uuid4()
    rejected_media_id = uuid4()
    legacy_media_id = uuid4()
    legacy_audit_media_id = uuid4()
    legacy_audit_id = uuid4()
    source_record_id = uuid4()
    source_link_id = uuid4()
    fact_id = uuid4()
    selection_id = uuid4()
    decision_id = uuid4()
    publication_id = uuid4()
    quick_id = uuid4()
    quick_step_id = uuid4()
    batch_id = uuid4()
    batch_item_id = uuid4()
    thumbnail_derivative_id = uuid4()
    derivative_keys = {
        "thumbnail": f"catalogue/timeline/{media_id}/thumbnail.webp",
        "gallery": f"catalogue/timeline/{media_id}/gallery.webp",
        "detail": f"catalogue/timeline/{media_id}/detail.webp",
    }
    storage = MemoryStorage()
    for key in derivative_keys.values():
        storage.objects[key] = b"synthetic-webp-timeline-preview"
    app = client._transport.app  # type: ignore[attr-defined]
    app.state.storage = storage

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "timeline-owner@example.com"))
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert owner is not None and duplicate is not None
        owner_id = owner.id
        source = CatalogueSource(
            id=uuid4(),
            source_key=f"timeline-merge-{uuid4()}",
            name="Timeline merge source",
            source_type="structured_file",
            adapter_key="timeline-merge-test",
            enabled=True,
        )
        session.add(source)
        await session.flush()
        ingestion = CatalogueIngestionBatch(
            id=uuid4(),
            source_id=source.id,
            request_key=f"timeline-merge-{uuid4()}",
            status="closed",
            parser_version="test-v1",
            completed_at=now,
        )
        session.add(ingestion)
        await session.flush()
        source_record = CatalogueSourceRecord(
            id=source_record_id,
            batch_id=ingestion.id,
            source_id=source.id,
            source_record_key=f"timeline-merge-record-{uuid4()}",
            identity_kind="opaque",
            identity_stability="stable",
            raw_payload_json={"private": private_sentinel},
            raw_record_sha256=b"a" * 32,
            candidate_json={"private": private_sentinel},
            candidate_sha256=b"b" * 32,
            status="applied",
            proposed_action="update",
            target_catalogue_item_id=duplicate_id,
            reviewed_at=now + timedelta(seconds=1),
            applied_at=now + timedelta(seconds=2),
            review_metadata_json={"private": private_sentinel},
            applied_change_json={"private": private_sentinel},
        )
        session.add(source_record)
        await session.flush()
        session.add_all(
            [
                CatalogueItemSourceLink(
                    id=source_link_id,
                    source_id=source.id,
                    source_record_key=source_record.source_record_key,
                    catalogue_item_id=duplicate_id,
                    first_seen_record_id=source_record_id,
                    latest_seen_record_id=source_record_id,
                    last_applied_record_id=source_record_id,
                ),
                CatalogueFactAssertion(
                    id=fact_id,
                    catalogue_item_id=duplicate_id,
                    original_catalogue_item_id=duplicate_id,
                    fact_key="prototype_model",
                    value_json={"private": private_sentinel},
                    value_sha256=b"c" * 32,
                    evidence_origin="operator_curation",
                    evidence_status="verified",
                    source_record_id=source_record_id,
                ),
                CatalogueMedia(
                    id=media_id,
                    catalogue_item_id=duplicate_id,
                    original_target_catalogue_item_id=duplicate_id,
                    submitter_user_id=owner_id,
                    quarantine_storage_key=f"quarantine/{media_id}",
                    original_storage_key=f"original/{media_id}",
                    original_filename="merge-history.webp",
                    declared_media_type="image/webp",
                    detected_media_type="image/webp",
                    byte_size=128,
                    width=640,
                    height=400,
                    content_sha256=checksum,
                    processing_status="pending_review",
                    media_type="general",
                    content_kind="photograph",
                    rights_basis="own_work",
                    rights_declaration_version="timeline-v1",
                    rights_declared_at=now,
                    rights_confirmed=True,
                    evidence_note=private_sentinel,
                    attribution_required=False,
                    sort_order=0,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=1),
                    created_at=now,
                ),
                CatalogueMedia(
                    id=rejected_media_id,
                    catalogue_item_id=duplicate_id,
                    original_target_catalogue_item_id=duplicate_id,
                    submitter_user_id=owner_id,
                    quarantine_storage_key=f"quarantine/{rejected_media_id}",
                    original_storage_key=f"original/{rejected_media_id}",
                    original_filename="rejected-before-merge.webp",
                    declared_media_type="image/webp",
                    detected_media_type="image/webp",
                    byte_size=128,
                    width=640,
                    height=400,
                    content_sha256=b"j" * 32,
                    processing_status="pending_review",
                    media_type="general",
                    content_kind="photograph",
                    rights_basis="own_work",
                    rights_declaration_version="timeline-v1",
                    rights_declared_at=now,
                    rights_confirmed=True,
                    attribution_required=False,
                    sort_order=1,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=1),
                    created_at=now,
                ),
                CatalogueMedia(
                    id=legacy_media_id,
                    catalogue_item_id=duplicate_id,
                    original_target_catalogue_item_id=duplicate_id,
                    submitter_user_id=owner_id,
                    reviewer_user_id=owner_id,
                    quarantine_storage_key=f"quarantine/{legacy_media_id}",
                    original_storage_key=f"original/{legacy_media_id}",
                    original_filename="legacy-review.webp",
                    declared_media_type="image/webp",
                    detected_media_type="image/webp",
                    byte_size=128,
                    width=640,
                    height=400,
                    content_sha256=b"l" * 32,
                    processing_status="approved",
                    media_type="general",
                    content_kind="photograph",
                    rights_basis="own_work",
                    rights_declaration_version="timeline-v1",
                    rights_declared_at=now,
                    rights_confirmed=True,
                    attribution_required=False,
                    review_fingerprint=b"f" * 32,
                    reviewed_at=now - timedelta(seconds=1),
                    sort_order=2,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=1),
                    created_at=now,
                ),
                CatalogueMedia(
                    id=legacy_audit_media_id,
                    catalogue_item_id=duplicate_id,
                    original_target_catalogue_item_id=duplicate_id,
                    submitter_user_id=owner_id,
                    reviewer_user_id=owner_id,
                    quarantine_storage_key=f"quarantine/{legacy_audit_media_id}",
                    original_storage_key=f"original/{legacy_audit_media_id}",
                    original_filename="legacy-unmoved-audit.webp",
                    declared_media_type="image/webp",
                    detected_media_type="image/webp",
                    byte_size=128,
                    width=640,
                    height=400,
                    content_sha256=b"u" * 32,
                    processing_status="approved",
                    media_type="general",
                    content_kind="photograph",
                    rights_basis="own_work",
                    rights_declaration_version="timeline-v1",
                    rights_declared_at=now,
                    rights_confirmed=True,
                    attribution_required=False,
                    review_fingerprint=b"u" * 32,
                    reviewed_at=now,
                    sort_order=3,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=1),
                    created_at=now,
                ),
                AuditEvent(
                    id=legacy_audit_id,
                    actor_user_id=owner_id,
                    action="catalogue_media.approved",
                    resource_type="catalogue_media",
                    resource_id=legacy_audit_media_id,
                    metadata_json={},
                    created_at=now,
                ),
            ]
        )
        # Pending-review rows require authoritative fingerprints at insert time.
        pending_candidates = {
            row.id: row
            for row in session.new
            if isinstance(row, CatalogueMedia) and row.id in (media_id, rejected_media_id)
        }
        approved_candidate = pending_candidates[media_id]
        rejected_candidate = pending_candidates[rejected_media_id]
        approved_review_fingerprint = review_fingerprint(approved_candidate)
        rejected_review_fingerprint = review_fingerprint(rejected_candidate)
        approved_candidate.review_fingerprint = approved_review_fingerprint
        rejected_candidate.review_fingerprint = rejected_review_fingerprint
        await session.flush()
        session.add_all(
            [
                CatalogueMediaDerivative(
                    id=thumbnail_derivative_id if kind == "thumbnail" else uuid4(),
                    catalogue_media_id=media_id,
                    kind=kind,
                    storage_key=key,
                    media_type="image/webp",
                    byte_size=len(storage.objects[key]),
                    width=320 if kind == "thumbnail" else 640,
                    height=200 if kind == "thumbnail" else 400,
                )
                for kind, key in derivative_keys.items()
            ]
        )

    approval = await client.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=headers,
        json={
            "review_fingerprint": approved_review_fingerprint.hex(),
            "reason": "Owner approved exact synthetic bytes before merge.",
        },
    )
    assert approval.status_code == 200, approval.text
    rejection = await client.post(
        f"/api/v1/catalogue/review/media/{rejected_media_id}/reject",
        headers=headers,
        json={
            "review_fingerprint": rejected_review_fingerprint.hex(),
            "reason": "Owner rejected exact synthetic bytes before merge.",
        },
    )
    assert rejection.status_code == 200, rejection.text

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "timeline-owner@example.com"))
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert owner is not None and duplicate is not None
        approval_audit = await session.scalar(
            select(AuditEvent).where(
                AuditEvent.resource_id == media_id,
                AuditEvent.action == "catalogue_media.approved",
            )
        )
        assert approval_audit is not None
        approval_event_id = f"audit_event:{approval_audit.id}"
        approval_time = approval_audit.created_at
        rejection_audit = await session.scalar(
            select(AuditEvent).where(
                AuditEvent.resource_id == rejected_media_id,
                AuditEvent.action == "catalogue_media.rejected",
            )
        )
        assert rejection_audit is not None
        rejection_event_id = f"audit_event:{rejection_audit.id}"
        rejection_time = rejection_audit.created_at
        selection = CatalogueItemMediaSelection(
            id=selection_id,
            catalogue_item_id=duplicate_id,
            catalogue_media_id=media_id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            source="manual_upload",
            selected_by_user_id=owner.id,
        )
        decision = CatalogueItemMediaDecision(
            id=decision_id,
            catalogue_item_id=duplicate_id,
            catalogue_media_id=media_id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            decision="suitable",
            reviewer_user_id=owner.id,
            decision_source="owner",
        )
        session.add_all([selection, decision])
        await session.flush()
        publication = CatalogueMediaItemPublication(
            id=publication_id,
            catalogue_item_id=duplicate_id,
            event_number=1,
            event_type="published",
            policy_version="timeline-v1",
            catalogue_media_id=media_id,
            decision_id=decision_id,
            selection_id=selection_id,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            media_review_fingerprint=approved_review_fingerprint,
            canonical_review_fingerprint=b"1" * 32,
            derivative_manifest_fingerprint=b"2" * 32,
            item_facts_fingerprint=b"3" * 32,
            readiness_fingerprint=b"4" * 32,
            publication_request_fingerprint=b"5" * 32,
            actor_user_id=owner.id,
        )
        quick = CatalogueMediaQuickPublishIntent(
            id=quick_id,
            catalogue_item_id=duplicate_id,
            catalogue_media_id=media_id,
            owner_user_id=owner.id,
            idempotency_key=uuid4(),
            request_fingerprint=b"6" * 32,
            authorization_fingerprint=b"7" * 32,
            rights_declaration_fingerprint=b"8" * 32,
            upload_identity_fingerprint=b"9" * 32,
            expected_item_lock_version=duplicate.lock_version,
            effective_item_lock_version=duplicate.lock_version,
            expected_item_facts_fingerprint=b"a" * 32,
            initial_editorial_state="draft",
            authorize_suitability=True,
            authorize_item_publication=True,
            authorize_record_publication=True,
            status="published",
            current_step="completed",
            content_sha256=checksum,
            media_review_fingerprint=approved_review_fingerprint,
            selection_id=selection_id,
            selection_fingerprint=selection_fingerprint,
            decision_id=decision_id,
            publication_id=publication_id,
            public_derivative_id=thumbnail_derivative_id,
            finalized_at=now,
            completed_at=now + timedelta(seconds=1),
            verified_at=now + timedelta(seconds=1),
        )
        batch = CatalogueMediaBatchPublication(
            id=batch_id,
            owner_user_id=owner.id,
            idempotency_key=uuid4(),
            request_fingerprint=b"d" * 32,
            item_count=1,
            status="completed",
            success_count=1,
            skipped_count=0,
            stale_count=0,
            blocked_count=0,
            failed_count=0,
            started_at=now,
            completed_at=now + timedelta(seconds=1),
        )
        session.add_all([publication, quick, batch])
        await session.flush()
        session.add_all(
            [
                CatalogueMediaQuickPublishStep(
                    id=quick_step_id,
                    intent_id=quick_id,
                    step_name="public_verification",
                    attempt_number=1,
                    status="succeeded",
                    outcome_code="public_projection_verified",
                    evidence_json={"private": private_sentinel},
                ),
                CatalogueMediaBatchPublicationItem(
                    id=batch_item_id,
                    batch_id=batch_id,
                    catalogue_item_id=duplicate_id,
                    ordinal=1,
                    expected_publication_fingerprint=b"e" * 32,
                    execution_state="completed",
                    intended_result="success",
                    result="success",
                    outcome_code="published",
                    blockers_json=[private_sentinel],
                    attempt_count=1,
                    catalogue_media_id=media_id,
                    publication_id=publication_id,
                    public_derivative_id=thumbnail_derivative_id,
                    started_at=now,
                    verified_at=now + timedelta(seconds=1),
                    completed_at=now + timedelta(seconds=1),
                ),
            ]
        )

    legacy_before_merge = await client.get(
        f"/api/v1/catalogue/review/items/{duplicate_id}/timeline",
        headers=headers,
        params={"limit": 50},
    )
    assert legacy_before_merge.status_code == 200
    legacy_unmoved_before_merge = next(
        row
        for row in legacy_before_merge.json()["items"]
        if row["event_id"] == f"audit_event:{legacy_audit_id}"
    )
    assert legacy_unmoved_before_merge["parameters"]["review_basis"] == "legacy_unmoved_audit"
    assert (
        legacy_unmoved_before_merge["technical_details"]["review_basis"] == "legacy_unmoved_audit"
    )

    async with database.sessions.begin() as session:
        plan = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert plan.executable is True, plan.conflicts
        first_merge = await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="Real timeline attribution regression",
            expected_preview_sha256=plan.preview_sha256,
        )
        first_merge_id = first_merge.merge.id

    hidden = await client.post(
        f"/api/v1/catalogue/review/media/{media_id}/hide",
        headers=headers,
        json={"reason": "Post-merge moderation regression"},
    )
    assert hidden.status_code == 200, hidden.text
    unhidden = await client.post(
        f"/api/v1/catalogue/review/media/{media_id}/unhide",
        headers=headers,
    )
    assert unhidden.status_code == 200, unhidden.text

    duplicate_history = await client.get(
        f"/api/v1/catalogue/review/items/{duplicate_id}/timeline",
        headers=headers,
        params={"limit": 50},
    )
    assert duplicate_history.status_code == 200, duplicate_history.text
    duplicate_body = duplicate_history.json()
    duplicate_types = [row["event_type"] for row in duplicate_body["items"]]
    assert "provenance.source_linked" in duplicate_types
    assert "provenance.fact_asserted" in duplicate_types
    assert "media.submitted" in duplicate_types
    assert "media.approved" in duplicate_types
    assert "media.rejected" in duplicate_types
    assert "media.hidden" not in duplicate_types
    assert "media.unhidden" not in duplicate_types
    assert "media.selected" in duplicate_types
    assert "media.suitability_recorded" in duplicate_types
    assert "publication.item_published" in duplicate_types
    assert "automation.quick_step" in duplicate_types
    assert "automation.batch_result" in duplicate_types
    assert f"catalogue_media:{legacy_media_id}:reviewed" in {
        row["event_id"] for row in duplicate_body["items"]
    }
    legacy_current_state = next(
        row
        for row in duplicate_body["items"]
        if row["event_id"] == f"catalogue_media:{legacy_media_id}:reviewed"
    )
    assert legacy_current_state["parameters"]["review_basis"] == "legacy_current_state"
    assert legacy_current_state["technical_details"]["review_basis"] == "legacy_current_state"
    approval_event = next(
        row for row in duplicate_body["items"] if row["event_id"] == approval_event_id
    )
    assert approval_event["occurred_at"] == approval_time.isoformat().replace("+00:00", "Z")
    assert approval_event["parameters"]["review_basis"] is None
    rejection_event = next(
        row for row in duplicate_body["items"] if row["event_id"] == rejection_event_id
    )
    assert rejection_event["occurred_at"] == rejection_time.isoformat().replace("+00:00", "Z")
    assert private_sentinel not in duplicate_history.text
    submitted = next(
        row
        for row in duplicate_body["items"]
        if row["event_type"] == "media.submitted" and row["related"]["media_id"] == str(media_id)
    )
    assert submitted["preview"]["state"] == "available"
    historical_preview_url = submitted["preview"]["url"]
    assert historical_preview_url is not None
    owner_preview = await client.get(historical_preview_url, headers=headers)
    assert owner_preview.status_code == 200
    assert owner_preview.headers["cache-control"] == "private, no-store"
    assert owner_preview.headers["x-content-type-options"] == "nosniff"
    assert owner_preview.content == storage.objects[derivative_keys["thumbnail"]]

    survivor_history = await client.get(
        f"/api/v1/catalogue/review/items/{survivor_id}/timeline",
        headers=headers,
        params={"limit": 50},
    )
    assert survivor_history.status_code == 200
    survivor_body = survivor_history.json()
    survivor_types = [row["event_type"] for row in survivor_body["items"]]
    assert survivor_types.count("media.hidden") == 1
    assert survivor_types.count("media.unhidden") == 1
    assert approval_event_id not in {row["event_id"] for row in survivor_body["items"]}
    assert "media.rejected" not in survivor_types
    assert f"audit_event:{legacy_audit_id}" not in {
        row["event_id"] for row in survivor_body["items"]
    }
    assert f"catalogue_merge:{first_merge_id}" in {
        row["event_id"] for row in survivor_body["items"]
    }
    unrelated_preview = await client.get(
        f"/api/v1/catalogue/review/items/{final_survivor_id}/timeline/previews/{media_id}",
        headers=headers,
    )
    assert unrelated_preview.status_code == 404

    async with database.sessions.begin() as session:
        chain_plan = await build_merge_preview(
            session,
            survivor_item_id=final_survivor_id,
            duplicate_item_id=survivor_id,
        )
        assert chain_plan.executable is True, chain_plan.conflicts
        await execute_catalogue_merge(
            session,
            survivor_item_id=final_survivor_id,
            duplicate_item_id=survivor_id,
            reviewer_user_id=owner_id,
            reason="Real chained timeline attribution regression",
            expected_preview_sha256=chain_plan.preview_sha256,
        )

    async with database.sessions() as session:
        moved_media = await session.get(CatalogueMedia, media_id)
        original = await session.get(CatalogueItem, duplicate_id)
        approval_after = await session.get(
            AuditEvent, UUID(approval_event_id.removeprefix("audit_event:"))
        )
        assert moved_media is not None and moved_media.catalogue_item_id == final_survivor_id
        assert moved_media.original_target_catalogue_item_id == duplicate_id
        assert original is not None and original.merged_into_id == final_survivor_id
        assert approval_after is not None and approval_after.created_at == approval_time

    chained_original = await client.get(
        f"/api/v1/catalogue/review/items/{duplicate_id}/timeline",
        headers=headers,
        params={"limit": 50},
    )
    assert chained_original.status_code == 200
    assert chained_original.json()["item"]["survivor_item_id"] == str(final_survivor_id)
    assert approval_event_id in {row["event_id"] for row in chained_original.json()["items"]}
    chained_preview = await client.get(historical_preview_url, headers=headers)
    assert chained_preview.status_code == 200

    client.cookies.clear()
    reviewer_headers = await _register_verify_login(
        client, database, settings, email="timeline-merge-reviewer@example.com"
    )
    async with database.sessions.begin() as session:
        reviewer = await session.scalar(
            select(User).where(User.email == "timeline-merge-reviewer@example.com")
        )
        assert reviewer is not None
        reviewer.is_catalogue_reviewer = True
    reviewer_preview = await client.get(historical_preview_url, headers=reviewer_headers)
    assert reviewer_preview.status_code == 200

    client.cookies.clear()
    ordinary_headers = await _register_verify_login(
        client, database, settings, email="timeline-merge-ordinary@example.com"
    )
    ordinary_preview = await client.get(historical_preview_url, headers=ordinary_headers)
    assert ordinary_preview.status_code == 403
    client.cookies.clear()
    guest_preview = await client.get(historical_preview_url)
    assert guest_preview.status_code == 401


@pytest.mark.integration
async def test_cursor_ties_terminate_without_gaps_and_bind_filter_context(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, item_id = await _owner_item(client, database, settings)
    tied_at = utcnow()
    expected_ids: set[str] = set()
    missing_actor = uuid4()
    async with database.sessions.begin() as session:
        for index in range(7):
            row_id = uuid4()
            expected_ids.add(f"audit_event:{row_id}")
            session.add(
                AuditEvent(
                    id=row_id,
                    actor_user_id=missing_actor if index == 0 else None,
                    action="catalogue.authoring.item_updated",
                    resource_type="CatalogueItem",
                    resource_id=item_id,
                    metadata_json={"ignored": "R2D2C-PRIVATE-AUDIT-SENTINEL"},
                    created_at=tied_at,
                )
            )

    seen: list[str] = []
    cursor: str | None = None
    first_cursor: str | None = None
    while True:
        params: list[tuple[str, str]] = [("family", "record"), ("limit", "2")]
        if cursor:
            params.append(("cursor", cursor))
        response = await client.get(
            f"/api/v1/catalogue/review/items/{item_id}/timeline",
            headers=headers,
            params=params,
        )
        assert response.status_code == 200, response.text
        page = response.json()
        seen.extend(event["event_id"] for event in page["items"])
        cursor = page["next_cursor"]
        first_cursor = first_cursor or cursor
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 8
    assert expected_ids.issubset(seen)
    tied_events = [event_id for event_id in seen if event_id in expected_ids]
    assert tied_events == sorted(tied_events, reverse=True)

    malformed = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline",
        headers=headers,
        params={"cursor": "not-a-cursor"},
    )
    assert malformed.status_code == 422
    assert malformed.json()["detail"]["code"] == "CATALOGUE_TIMELINE_CURSOR_INVALID"
    assert first_cursor is not None
    incompatible = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline",
        headers=headers,
        params=[("family", "media"), ("cursor", first_cursor)],
    )
    assert incompatible.status_code == 422

    common_cursor = {
        "v": 1,
        "item": str(item_id),
        "families": ["record"],
        "occurred_at": tied_at.isoformat(),
        "event_id": "audit_event:bounded-cursor",
    }
    for invalid_rank in (float("inf"), 10**1000):
        invalid_numeric = await client.get(
            f"/api/v1/catalogue/review/items/{item_id}/timeline",
            headers=headers,
            params={
                "family": "record",
                "cursor": _raw_cursor({**common_cursor, "source_rank": invalid_rank}),
            },
        )
        assert invalid_numeric.status_code == 422
        assert invalid_numeric.json()["detail"]["code"] == "CATALOGUE_TIMELINE_CURSOR_INVALID"

    full = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline",
        headers=headers,
        params=[("family", "record"), ("limit", "50")],
    )
    unknown_event = next(
        event
        for event in full.json()["items"]
        if event["event_id"] in expected_ids and event["actor_label"] is None
    )
    assert unknown_event["actor_label"] is None
    assert "R2D2C-PRIVATE-AUDIT-SENTINEL" not in full.text


@pytest.mark.integration
async def test_role_matrix_read_is_non_mutating_and_query_count_is_history_bounded(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    owner_headers, item_id = await _owner_item(client, database, settings)
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "timeline-owner@example.com"))
        assert owner is not None
        owner_id = owner.id
        for _index in range(80):
            session.add(
                AuditEvent(
                    id=uuid4(),
                    actor_user_id=owner_id,
                    action="catalogue.authoring.item_updated",
                    resource_type="CatalogueItem",
                    resource_id=item_id,
                    metadata_json={},
                    created_at=utcnow(),
                )
            )
        for _index in range(500):
            session.add(
                AuditEvent(
                    id=uuid4(),
                    action="unrelated.global.event",
                    resource_type="unrelated",
                    resource_id=uuid4(),
                    metadata_json={},
                    created_at=utcnow(),
                )
            )

    async with database.sessions() as session:
        before_audits = int(await session.scalar(select(func.count()).select_from(AuditEvent)) or 0)
        before_lock = await session.scalar(
            select(CatalogueItem.lock_version).where(CatalogueItem.id == item_id)
        )

    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        owner_response = await client.get(
            f"/api/v1/catalogue/review/items/{item_id}/timeline",
            headers=owner_headers,
            params={"limit": 25},
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert owner_response.status_code == 200, owner_response.text
    assert len(owner_response.json()["items"]) == 25
    assert owner_response.json()["next_cursor"] is not None
    assert statements <= 6
    async with database.sessions() as session:
        after_owner_read_audits = int(
            await session.scalar(select(func.count()).select_from(AuditEvent)) or 0
        )
        after_owner_read_lock = await session.scalar(
            select(CatalogueItem.lock_version).where(CatalogueItem.id == item_id)
        )
    assert after_owner_read_audits == before_audits
    assert after_owner_read_lock == before_lock

    client.cookies.clear()
    reviewer_headers = await _register_verify_login(
        client, database, settings, email="timeline-reviewer@example.com"
    )
    async with database.sessions.begin() as session:
        reviewer = await session.scalar(
            select(User).where(User.email == "timeline-reviewer@example.com")
        )
        assert reviewer is not None
        reviewer.is_catalogue_reviewer = True
    reviewer_response = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline", headers=reviewer_headers
    )
    assert reviewer_response.status_code == 200
    missing_preview_id = uuid4()
    reviewer_preview = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline/previews/{missing_preview_id}",
        headers=reviewer_headers,
    )
    assert reviewer_preview.status_code == 404
    assert reviewer_preview.json()["detail"]["code"] == "CATALOGUE_TIMELINE_PREVIEW_NOT_FOUND"

    client.cookies.clear()
    ordinary_headers = await _register_verify_login(
        client, database, settings, email="timeline-ordinary@example.com"
    )
    ordinary_response = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline", headers=ordinary_headers
    )
    assert ordinary_response.status_code == 403
    assert ordinary_response.json()["detail"]["code"] == "CATALOGUE_REVIEW_FORBIDDEN"
    ordinary_preview = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline/previews/{missing_preview_id}",
        headers=ordinary_headers,
    )
    assert ordinary_preview.status_code == 403

    client.cookies.clear()
    guest_response = await client.get(f"/api/v1/catalogue/review/items/{item_id}/timeline")
    assert guest_response.status_code == 401
    guest_preview = await client.get(
        f"/api/v1/catalogue/review/items/{item_id}/timeline/previews/{missing_preview_id}"
    )
    assert guest_preview.status_code == 401

    async with database.sessions() as session:
        after_lock = await session.scalar(
            select(CatalogueItem.lock_version).where(CatalogueItem.id == item_id)
        )
    assert after_lock == before_lock
