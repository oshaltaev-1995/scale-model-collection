"""Seed, measure, verify, and clean the isolated R2D.2D media-audit fixture."""

# This guarded script is an executable acceptance fixture.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from datetime import timedelta
from pathlib import Path
from time import perf_counter
from typing import Any, Literal, TypedDict
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from r2b2c_owner_fixture import (
    MANUFACTURER_ID,
    OWNER_EMAIL,
    OWNER_USER_ID,
    PASSWORD,
    SCALE_ID,
    SERIES_ID,
)
from r2d2c_timeline_fixture import (
    EMPTY_ITEM_ID,
    LIVE_ITEM_ID,
    MEDIA_ID,
    PRIVATE_SENTINEL,
    _remove_timeline_fixture,
    _seed_timeline_fixture,
    _thumbnail,
)
from r2d2c_timeline_fixture import (
    _isolated_database_url as _timeline_database_url,
)
from sqlalchemy import Select, delete, event, insert, or_, select, text, union_all
from sqlalchemy.engine import make_url

from scale_model_collection.api.catalogue_media_audit import (
    _attention_expressions,
    _effective_publication_expressions,
    _history_selects,
    _primary_attention_rank,
)
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    review_fingerprint,
)
from scale_model_collection.catalogue_media_review import (
    ITEM_PUBLICATION_POLICY_VERSION,
    _derivative_manifest_fingerprint,
    item_facts_fingerprint,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, build_object_storage

ALTERNATIVE_MEDIA_ID = UUID("72d2d000-0000-4000-8000-000000000001")
ALTERNATIVE_DERIVATIVE_ID = UUID("72d2d000-0000-4000-8000-000000000002")
FAILED_MEDIA_ID = UUID("72d2d000-0000-4000-8000-000000000003")
REJECTED_MEDIA_ID = UUID("72d2d000-0000-4000-8000-000000000004")
AWAITING_MEDIA_ID = UUID("72d2d000-0000-4000-8000-000000000005")
PENDING_QUICK_INTENT_ID = UUID("72d2d000-0000-4000-8000-000000000006")
FAILED_QUICK_INTENT_ID = UUID("72d2d000-0000-4000-8000-000000000007")
PENDING_BATCH_ID = UUID("72d2d000-0000-4000-8000-000000000008")
PENDING_BATCH_ITEM_ID = UUID("72d2d000-0000-4000-8000-000000000009")
NO_MEDIA_ITEM_ID = UUID("72d2d000-0000-4000-8000-000000000010")
PAGINATION_ITEM_ID = UUID("72d2d000-0000-4000-8000-000000000011")
PAGINATION_MEDIA_IDS = tuple(UUID(f"72d2d300-0000-4000-8000-{index:012x}") for index in range(28))
HISTORY_COHORT_ID = UUID("72d2d000-0000-4000-8000-000000000012")
HISTORY_ITEM_IDS = tuple(UUID(f"72d2d400-0000-4000-8000-{index:012x}") for index in range(3))
HISTORY_MEDIA_IDS = tuple(UUID(f"72d2d500-0000-4000-8000-{index:012x}") for index in range(3))
PERFORMANCE_MANUFACTURER_ID = UUID("72d2d000-0000-4000-8000-000000000100")
PERFORMANCE_CURRENT_ITEM_ID = UUID("72d2d100-0000-4000-8000-000000000000")
PERFORMANCE_STALE_ITEM_ID = UUID("72d2d100-0000-4000-8000-000000000001")
PERFORMANCE_REVOKED_ITEM_ID = UUID("72d2d100-0000-4000-8000-000000000002")
ALTERNATIVE_THUMBNAIL_KEY = "catalogue/r2d2d/alternative-thumbnail.webp"


class PerformanceMeasurement(TypedDict):
    url: str
    status: int
    query_count: int
    latency_ms: float
    response_bytes: int
    returned_count: int
    has_next_cursor: bool


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2D2D_REAL_AUDIT") != "1":
        raise RuntimeError("R2D.2D fixture requires SMC_R2D2D_REAL_AUDIT=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2D.2D fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2D.2D fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2D.2D fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_performance_fixture(database: Database) -> int:
    async with database.sessions() as session, session.begin():
        item_ids = list(
            await session.scalars(
                select(CatalogueItem.id).where(
                    CatalogueItem.manufacturer_id == PERFORMANCE_MANUFACTURER_ID
                )
            )
        )
        if not item_ids:
            await session.execute(
                delete(CatalogueManufacturer).where(
                    CatalogueManufacturer.id == PERFORMANCE_MANUFACTURER_ID
                )
            )
            return 0
        media_ids = list(
            await session.scalars(
                select(CatalogueMedia.id).where(CatalogueMedia.catalogue_item_id.in_(item_ids))
            )
        )
        await session.execute(
            delete(CatalogueMediaItemPublication).where(
                CatalogueMediaItemPublication.catalogue_item_id.in_(item_ids)
            )
        )
        await session.execute(
            delete(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id.in_(item_ids)
            )
        )
        await session.execute(
            delete(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(item_ids)
            )
        )
        if media_ids:
            await session.execute(
                delete(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id.in_(media_ids)
                )
            )
            await session.execute(delete(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids)))
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id.in_(item_ids)))
        await session.execute(
            delete(CatalogueManufacturer).where(
                CatalogueManufacturer.id == PERFORMANCE_MANUFACTURER_ID
            )
        )
        return len(media_ids)


async def _remove_audit_fixture(database: Database, storage: ObjectStorage) -> None:
    await _remove_performance_fixture(database)
    async with database.sessions() as session, session.begin():
        await session.execute(
            delete(CatalogueMediaCohortPublication).where(
                CatalogueMediaCohortPublication.id == HISTORY_COHORT_ID
            )
        )
        await session.execute(
            delete(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id.in_(HISTORY_ITEM_IDS)
            )
        )
        await session.execute(
            delete(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(HISTORY_ITEM_IDS)
            )
        )
        await session.execute(
            delete(CatalogueMedia).where(CatalogueMedia.id.in_(HISTORY_MEDIA_IDS))
        )
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id.in_(HISTORY_ITEM_IDS)))
        await session.execute(
            delete(CatalogueMedia).where(CatalogueMedia.id.in_(PAGINATION_MEDIA_IDS))
        )
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id == PAGINATION_ITEM_ID))
        await session.execute(
            delete(CatalogueMediaBatchPublicationItem).where(
                CatalogueMediaBatchPublicationItem.id == PENDING_BATCH_ITEM_ID
            )
        )
        await session.execute(
            delete(CatalogueMediaBatchPublication).where(
                CatalogueMediaBatchPublication.id == PENDING_BATCH_ID
            )
        )
        await session.execute(
            delete(CatalogueMediaQuickPublishStep).where(
                CatalogueMediaQuickPublishStep.intent_id.in_(
                    (PENDING_QUICK_INTENT_ID, FAILED_QUICK_INTENT_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueMediaQuickPublishIntent).where(
                CatalogueMediaQuickPublishIntent.id.in_(
                    (PENDING_QUICK_INTENT_ID, FAILED_QUICK_INTENT_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.id == ALTERNATIVE_DERIVATIVE_ID
            )
        )
        await session.execute(
            delete(CatalogueMedia).where(
                CatalogueMedia.id.in_(
                    (ALTERNATIVE_MEDIA_ID, FAILED_MEDIA_ID, REJECTED_MEDIA_ID, AWAITING_MEDIA_ID)
                )
            )
        )
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id == NO_MEDIA_ITEM_ID))
    await storage.delete(key=ALTERNATIVE_THUMBNAIL_KEY)
    await _remove_timeline_fixture(database, storage)


def _processed_media(
    *,
    media_id: UUID,
    item_id: UUID,
    status: str,
    checksum: bytes,
    created_at: object,
) -> CatalogueMedia:
    return CatalogueMedia(
        id=media_id,
        catalogue_item_id=item_id,
        original_target_catalogue_item_id=item_id,
        submitter_user_id=OWNER_USER_ID,
        reviewer_user_id=OWNER_USER_ID if status in {"approved", "rejected"} else None,
        quarantine_storage_key=f"catalogue/r2d2d/quarantine/{media_id}",
        original_storage_key=f"catalogue/r2d2d/original/{media_id}.webp",
        original_filename=f"{media_id}.webp",
        declared_media_type="image/webp",
        detected_media_type="image/webp",
        byte_size=4096,
        width=640,
        height=400,
        content_sha256=checksum,
        processing_status=status,
        error_code="MEDIA_CORRUPT" if status == "failed" else None,
        media_type="general",
        content_kind="photograph",
        rights_basis="own_work",
        rights_declaration_version="r2d2d-fixture-v1",
        rights_declared_at=created_at,
        rights_confirmed=True,
        attribution_required=False,
        review_fingerprint=hashlib.sha256(checksum + b"review").digest(),
        reviewed_at=created_at if status in {"approved", "rejected"} else None,
        upload_expires_at=utcnow() + timedelta(days=1),
        created_at=created_at,
    )


def _quick_intent(
    *, intent_id: UUID, media_id: UUID, item_id: UUID, status: str, created_at: object
) -> CatalogueMediaQuickPublishIntent:
    fingerprint = hashlib.sha256(intent_id.bytes).digest()
    return CatalogueMediaQuickPublishIntent(
        id=intent_id,
        catalogue_item_id=item_id,
        catalogue_media_id=media_id,
        owner_user_id=OWNER_USER_ID,
        idempotency_key=uuid4(),
        request_fingerprint=fingerprint,
        authorization_fingerprint=fingerprint,
        rights_declaration_fingerprint=fingerprint,
        upload_identity_fingerprint=fingerprint,
        expected_item_lock_version=1,
        effective_item_lock_version=1,
        expected_item_facts_fingerprint=fingerprint,
        initial_editorial_state="published",
        authorize_suitability=True,
        authorize_item_publication=True,
        authorize_record_publication=False,
        status=status,
        current_step="processing",
        error_code="MEDIA_CORRUPT" if status == "failed" else None,
        created_at=created_at,
    )


async def _seed_audit_fixture(database: Database, storage: ObjectStorage) -> None:
    # The imported seed performs an actual duplicate merge and creates protected previews,
    # immutable decisions/publications, Quick Publish and batch history.
    os.environ.setdefault("SMC_R2D2C_REAL_TIMELINE", "1")
    _timeline_database_url()
    await _remove_audit_fixture(database, storage)
    await _seed_timeline_fixture(database, storage)
    now = utcnow()
    thumbnail = _thumbnail()
    await storage.put(
        key=ALTERNATIVE_THUMBNAIL_KEY,
        body=thumbnail,
        content_type="image/webp",
    )
    async with database.sessions() as session, session.begin():
        session.add(
            CatalogueItem(
                id=NO_MEDIA_ITEM_ID,
                manufacturer_id=MANUFACTURER_ID,
                series_id=SERIES_ID,
                scale_id=SCALE_ID,
                name="Lada Niva — no image fixture",
                normalized_name="lada niva no image fixture",
                display_name_en="Lada Niva — no image fixture",
                display_name_ru="Лада Нива — без изображения",
                normalized_display_name_ru="лада нива без изображения",
                editorial_state="published",
                published_at=now - timedelta(days=1),
                lock_version=1,
                article_number="R2D2D-NO-IMAGE",
                created_at=now - timedelta(days=1),
            )
        )
        session.add(
            CatalogueItem(
                id=PAGINATION_ITEM_ID,
                manufacturer_id=MANUFACTURER_ID,
                series_id=SERIES_ID,
                scale_id=SCALE_ID,
                name="Pagination fixture model",
                normalized_name="pagination fixture model",
                display_name_en="Pagination fixture model",
                display_name_ru="Модель для проверки страниц",
                normalized_display_name_ru="модель для проверки страниц",
                editorial_state="published",
                published_at=now - timedelta(days=1),
                lock_version=1,
                article_number="R2D2D-PAGING",
                created_at=now - timedelta(days=1),
            )
        )
        for index, history_item_id in enumerate(HISTORY_ITEM_IDS, 1):
            session.add(
                CatalogueItem(
                    id=history_item_id,
                    manufacturer_id=MANUFACTURER_ID,
                    series_id=SERIES_ID,
                    scale_id=SCALE_ID,
                    name=f"Cohort history member {index}",
                    normalized_name=f"cohort history member {index}",
                    display_name_en=f"Cohort history member {index}",
                    display_name_ru=f"Участник истории группы {index}",
                    normalized_display_name_ru=f"участник истории группы {index}",
                    editorial_state="published",
                    published_at=now - timedelta(days=1),
                    lock_version=1,
                    article_number=f"R2D2D-HISTORY-{index}",
                    created_at=now - timedelta(days=1),
                )
            )
        await session.flush()
        session.add_all(
            [
                CatalogueMedia(
                    id=media_id,
                    catalogue_item_id=PAGINATION_ITEM_ID,
                    original_target_catalogue_item_id=PAGINATION_ITEM_ID,
                    submitter_user_id=OWNER_USER_ID,
                    quarantine_storage_key=f"catalogue/r2d2d/pagination/{media_id}",
                    original_filename=f"pagination-{index:02d}.webp",
                    declared_media_type="image/webp",
                    processing_status="awaiting_upload",
                    content_kind="photograph",
                    upload_expires_at=now + timedelta(days=1),
                    created_at=now - timedelta(hours=2) + timedelta(seconds=index),
                )
                for index, media_id in enumerate(PAGINATION_MEDIA_IDS)
            ]
        )
        history_media: list[CatalogueMedia] = []
        history_selections: list[CatalogueItemMediaSelection] = []
        history_decisions: list[CatalogueItemMediaDecision] = []
        for index, (history_item_id, history_media_id) in enumerate(
            zip(HISTORY_ITEM_IDS, HISTORY_MEDIA_IDS, strict=True),
            1,
        ):
            checksum = bytes([index]) * 32
            media = _processed_media(
                media_id=history_media_id,
                item_id=history_item_id,
                status="approved",
                checksum=checksum,
                created_at=now - timedelta(minutes=70 - index),
            )
            selection = CatalogueItemMediaSelection(
                id=uuid4(),
                catalogue_item_id=history_item_id,
                catalogue_media_id=history_media_id,
                content_sha256=checksum,
                selection_fingerprint=hashlib.sha256(checksum + b"selection").digest(),
                source="manual_upload",
                selected_by_user_id=OWNER_USER_ID,
                created_at=now - timedelta(minutes=60),
            )
            decision = CatalogueItemMediaDecision(
                id=uuid4(),
                catalogue_item_id=history_item_id,
                catalogue_media_id=history_media_id,
                content_sha256=checksum,
                selection_fingerprint=selection.selection_fingerprint,
                decision="suitable",
                reviewer_user_id=OWNER_USER_ID,
                decision_source="owner",
                created_at=now - timedelta(minutes=59),
            )
            history_media.append(media)
            history_selections.append(selection)
            history_decisions.append(decision)
        session.add_all(history_media)
        await session.flush()
        session.add_all(history_selections)
        await session.flush()
        session.add_all(history_decisions)
        await session.flush()
        history_cohort = CatalogueMediaCohortPublication(
            id=HISTORY_COHORT_ID,
            scope_kind="series",
            scope_key=str(SERIES_ID),
            policy_version=PUBLIC_MEDIA_POLICY_VERSION,
            item_count=len(HISTORY_ITEM_IDS),
            readiness_fingerprint=b"h" * 32,
            published_by_user_id=OWNER_USER_ID,
            published_at=now - timedelta(minutes=55),
            revoked_by_user_id=OWNER_USER_ID,
            revoked_at=now - timedelta(minutes=50),
            revocation_reason="Synthetic multi-member history navigation fixture",
        )
        session.add(history_cohort)
        await session.flush()
        session.add_all(
            [
                CatalogueMediaCohortPublicationItem(
                    publication_id=history_cohort.id,
                    catalogue_item_id=item_id,
                    catalogue_media_id=media_id,
                    decision_id=decision.id,
                    selection_id=selection.id,
                    ordinal=index,
                    content_sha256=selection.content_sha256,
                    selection_fingerprint=selection.selection_fingerprint,
                )
                for index, (item_id, media_id, selection, decision) in enumerate(
                    zip(
                        HISTORY_ITEM_IDS,
                        HISTORY_MEDIA_IDS,
                        history_selections,
                        history_decisions,
                        strict=True,
                    ),
                    1,
                )
            ]
        )
        alternative = _processed_media(
            media_id=ALTERNATIVE_MEDIA_ID,
            item_id=LIVE_ITEM_ID,
            status="approved",
            checksum=b"d" * 32,
            created_at=now - timedelta(minutes=30),
        )
        failed = _processed_media(
            media_id=FAILED_MEDIA_ID,
            item_id=EMPTY_ITEM_ID,
            status="failed",
            checksum=b"e" * 32,
            created_at=now - timedelta(minutes=20),
        )
        rejected = _processed_media(
            media_id=REJECTED_MEDIA_ID,
            item_id=LIVE_ITEM_ID,
            status="rejected",
            checksum=b"h" * 32,
            created_at=now - timedelta(minutes=10),
        )
        awaiting = CatalogueMedia(
            id=AWAITING_MEDIA_ID,
            catalogue_item_id=EMPTY_ITEM_ID,
            original_target_catalogue_item_id=EMPTY_ITEM_ID,
            submitter_user_id=OWNER_USER_ID,
            quarantine_storage_key=f"catalogue/r2d2d/quarantine/{AWAITING_MEDIA_ID}",
            original_filename="awaiting-rights.webp",
            declared_media_type="image/webp",
            processing_status="awaiting_upload",
            content_kind="photograph",
            upload_expires_at=now + timedelta(days=1),
            created_at=now - timedelta(minutes=5),
        )
        session.add_all([alternative, failed, rejected, awaiting])
        await session.flush()
        session.add(
            CatalogueMediaDerivative(
                id=ALTERNATIVE_DERIVATIVE_ID,
                catalogue_media_id=ALTERNATIVE_MEDIA_ID,
                kind="thumbnail",
                storage_key=ALTERNATIVE_THUMBNAIL_KEY,
                media_type="image/webp",
                byte_size=len(thumbnail),
                width=640,
                height=400,
                created_at=now - timedelta(minutes=29),
            )
        )
        session.add_all(
            [
                _quick_intent(
                    intent_id=PENDING_QUICK_INTENT_ID,
                    media_id=AWAITING_MEDIA_ID,
                    item_id=EMPTY_ITEM_ID,
                    status="processing",
                    created_at=now - timedelta(minutes=4),
                ),
                _quick_intent(
                    intent_id=FAILED_QUICK_INTENT_ID,
                    media_id=FAILED_MEDIA_ID,
                    item_id=EMPTY_ITEM_ID,
                    status="failed",
                    created_at=now - timedelta(minutes=19),
                ),
            ]
        )
        pending_batch = CatalogueMediaBatchPublication(
            id=PENDING_BATCH_ID,
            owner_user_id=OWNER_USER_ID,
            idempotency_key=uuid4(),
            request_fingerprint=b"q" * 32,
            item_count=1,
            status="queued",
            created_at=now - timedelta(minutes=3),
        )
        session.add(pending_batch)
        await session.flush()
        session.add(
            CatalogueMediaBatchPublicationItem(
                id=PENDING_BATCH_ITEM_ID,
                batch_id=PENDING_BATCH_ID,
                catalogue_item_id=LIVE_ITEM_ID,
                ordinal=1,
                expected_publication_fingerprint=b"w" * 32,
                execution_state="queued",
                intended_result="success",
                blockers_json=[],
                attempt_count=0,
                catalogue_media_id=ALTERNATIVE_MEDIA_ID,
                created_at=now - timedelta(minutes=3),
            )
        )


async def _seed_performance_rows(database: Database) -> None:
    await _remove_performance_fixture(database)
    now = utcnow() - timedelta(days=2)
    item_ids = [UUID(f"72d2d100-0000-4000-8000-{index:012x}") for index in range(1000)]
    async with database.sessions() as session, session.begin():
        await session.execute(
            insert(CatalogueManufacturer),
            [
                {
                    "id": PERFORMANCE_MANUFACTURER_ID,
                    "name": "R2D2D 10k performance fixture",
                    "normalized_name": "r2d2d 10k performance fixture",
                    "editorial_state": "published",
                    "published_at": now,
                    "lock_version": 1,
                    "display_order": 0,
                    "is_catalogue_placeholder": False,
                    "created_at": now,
                    "updated_at": now,
                }
            ],
        )
        await session.execute(
            insert(CatalogueItem),
            [
                {
                    "id": item_id,
                    "manufacturer_id": PERFORMANCE_MANUFACTURER_ID,
                    "name": (
                        f"Тест производительности {index + 1}"
                        if index < 3
                        else f"Performance vehicle {index:04d}"
                    ),
                    "normalized_name": (
                        f"тест производительности {index + 1}"
                        if index < 3
                        else f"performance vehicle {index:04d}"
                    ),
                    "display_name_ru": (
                        f"Модель производительности {index + 1}" if index < 3 else None
                    ),
                    "normalized_display_name_ru": (
                        f"модель производительности {index + 1}" if index < 3 else None
                    ),
                    "editorial_state": "published",
                    "published_at": now,
                    "lock_version": 1,
                    "display_order": index,
                    "created_at": now + timedelta(seconds=index),
                    "updated_at": now + timedelta(seconds=index),
                }
                for index, item_id in enumerate(item_ids)
            ],
        )
        media_rows: list[dict[str, object]] = []
        selections: list[dict[str, object]] = []
        derivatives: list[dict[str, object]] = []
        statuses = (
            "awaiting_upload",
            "withdrawn",
            "failed",
            "pending_review",
            "approved",
            "rejected",
        )
        for item_index, item_id in enumerate(item_ids):
            for candidate_index in range(10):
                ordinal = item_index * 10 + candidate_index
                media_id = UUID(f"72d2d200-0000-4000-8000-{ordinal:012x}")
                # Candidate 4 is the deterministic active/publication fixture for
                # every item. Keep it technically approved instead of letting the
                # mixed-state cycle make some selections point at unfinished media.
                status = "approved" if candidate_index == 4 else statuses[ordinal % len(statuses)]
                created = now + timedelta(seconds=ordinal)
                processed = status in {"failed", "pending_review", "approved", "rejected"}
                checksum = hashlib.sha256(media_id.bytes).digest()
                row: dict[str, object] = {
                    "id": media_id,
                    "catalogue_item_id": item_id,
                    "original_target_catalogue_item_id": item_id,
                    "submitter_user_id": OWNER_USER_ID if ordinal % 3 else None,
                    "quarantine_storage_key": f"catalogue/r2d2d/performance/q/{media_id}",
                    "original_filename": f"performance-{ordinal}.webp",
                    "declared_media_type": "image/webp",
                    "processing_status": status,
                    "content_kind": "photograph",
                    "rights_confirmed": processed,
                    "attribution_required": False,
                    "sort_order": candidate_index,
                    "is_primary": False,
                    "upload_expires_at": now + timedelta(days=30),
                    "created_at": created,
                    "updated_at": created,
                }
                if processed:
                    row.update(
                        {
                            "original_storage_key": f"catalogue/r2d2d/performance/o/{media_id}.webp",
                            "detected_media_type": "image/webp",
                            "byte_size": 4096,
                            "width": 640,
                            "height": 400,
                            "content_sha256": checksum,
                            "rights_basis": "own_work",
                            "rights_declaration_version": "r2d2d-performance-v1",
                            "rights_declared_at": created,
                            "review_fingerprint": hashlib.sha256(checksum + b"review").digest(),
                            "reviewed_at": created if status in {"approved", "rejected"} else None,
                            "error_code": "MEDIA_CORRUPT" if status == "failed" else None,
                        }
                    )
                media_rows.append(row)
                if candidate_index == 4:
                    selection_fingerprint = hashlib.sha256(checksum + b"selection").digest()
                    selections.append(
                        {
                            "id": uuid4(),
                            "catalogue_item_id": item_id,
                            "catalogue_media_id": media_id,
                            "content_sha256": checksum,
                            "selection_fingerprint": selection_fingerprint,
                            "source": "migration",
                            "created_at": created + timedelta(milliseconds=1),
                            "updated_at": created + timedelta(milliseconds=1),
                        }
                    )
                if ordinal < 25 and processed:
                    derivatives.append(
                        {
                            "id": uuid4(),
                            "catalogue_media_id": media_id,
                            "kind": "thumbnail",
                            "storage_key": f"catalogue/r2d2d/performance/t/{media_id}.webp",
                            "media_type": "image/webp",
                            "byte_size": 1024,
                            "width": 320,
                            "height": 200,
                            "created_at": created,
                        }
                    )
                if item_index < 3 and candidate_index == 4:
                    derivatives.extend(
                        {
                            "id": uuid4(),
                            "catalogue_media_id": media_id,
                            "kind": kind,
                            "storage_key": (f"catalogue/r2d2d/performance/{kind}/{media_id}.webp"),
                            "media_type": "image/webp",
                            "byte_size": 2048,
                            "width": 640 if kind == "gallery" else 1200,
                            "height": 400 if kind == "gallery" else 750,
                            "created_at": created,
                        }
                        for kind in ("gallery", "detail")
                    )
        await session.execute(insert(CatalogueMedia), media_rows)
        await session.execute(insert(CatalogueItemMediaSelection), selections)
        if derivatives:
            await session.execute(insert(CatalogueMediaDerivative), derivatives)

        for item_index in range(3):
            item_id = item_ids[item_index]
            media_id = UUID(f"72d2d200-0000-4000-8000-{item_index * 10 + 4:012x}")
            item = await session.get(CatalogueItem, item_id)
            media = await session.get(CatalogueMedia, media_id)
            selection = await session.scalar(
                select(CatalogueItemMediaSelection).where(
                    CatalogueItemMediaSelection.catalogue_item_id == item_id,
                    CatalogueItemMediaSelection.catalogue_media_id == media_id,
                )
            )
            assert item is not None and media is not None and selection is not None
            media.review_fingerprint = review_fingerprint(media)
            decision = CatalogueItemMediaDecision(
                id=uuid4(),
                catalogue_item_id=item_id,
                catalogue_media_id=media_id,
                content_sha256=selection.content_sha256,
                selection_fingerprint=selection.selection_fingerprint,
                decision="suitable",
                reviewer_user_id=OWNER_USER_ID,
                decision_source="owner",
                created_at=selection.created_at + timedelta(milliseconds=1),
            )
            session.add(decision)
            await session.flush()
            media_derivatives = list(
                await session.scalars(
                    select(CatalogueMediaDerivative).where(
                        CatalogueMediaDerivative.catalogue_media_id == media_id
                    )
                )
            )
            publication = CatalogueMediaItemPublication(
                id=uuid4(),
                catalogue_item_id=item_id,
                event_number=1,
                event_type="published",
                policy_version=ITEM_PUBLICATION_POLICY_VERSION,
                catalogue_media_id=media_id,
                decision_id=decision.id,
                selection_id=selection.id,
                content_sha256=media.content_sha256,
                selection_fingerprint=selection.selection_fingerprint,
                media_review_fingerprint=media.review_fingerprint,
                canonical_review_fingerprint=media.review_fingerprint,
                derivative_manifest_fingerprint=_derivative_manifest_fingerprint(media_derivatives),
                item_facts_fingerprint=item_facts_fingerprint(item),
                readiness_fingerprint=hashlib.sha256(item_id.bytes + b"readiness").digest(),
                publication_request_fingerprint=hashlib.sha256(item_id.bytes + b"request").digest(),
                actor_user_id=OWNER_USER_ID,
                created_at=selection.created_at + timedelta(milliseconds=2),
            )
            session.add(publication)
            if item_index == 1:
                item.colour_name = "изменено после публикации"
            elif item_index == 2:
                session.add(
                    CatalogueMediaItemPublication(
                        id=uuid4(),
                        catalogue_item_id=item_id,
                        event_number=2,
                        event_type="revoked",
                        policy_version=ITEM_PUBLICATION_POLICY_VERSION,
                        actor_user_id=OWNER_USER_ID,
                        reason="Synthetic performance revocation",
                        created_at=selection.created_at + timedelta(milliseconds=3),
                    )
                )


async def _analyze_performance_tables(database: Database) -> None:
    """Refresh test-only planner statistics after the synthetic bulk insert."""

    async with database.engine.begin() as connection:
        for statement in (
            "ANALYZE catalogue_media",
            "ANALYZE catalogue_items",
            "ANALYZE catalogue_item_media_selections",
            "ANALYZE catalogue_item_media_decisions",
            "ANALYZE catalogue_media_derivatives",
            "ANALYZE catalogue_media_item_publications",
            "ANALYZE catalogue_media_cohort_publications",
            "ANALYZE catalogue_media_cohort_publication_items",
            "ANALYZE catalogue_media_quick_publish_intents",
            "ANALYZE catalogue_media_batch_publications",
            "ANALYZE catalogue_media_batch_publication_items",
        ):
            await connection.exec_driver_sql(statement)


async def _login(client: AsyncClient, origin: str) -> dict[str, str]:
    csrf = await client.get("/api/v1/auth/csrf")
    assert csrf.status_code == 200
    csrf_token = client.cookies.get("XSRF-TOKEN")
    assert csrf_token is not None
    headers = {
        "Origin": origin,
        "X-XSRF-TOKEN": csrf_token,
        "Content-Type": "application/json",
    }
    login = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": OWNER_EMAIL, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return headers


async def _measure_request(
    client: AsyncClient, database: Database, url: str, headers: dict[str, str]
) -> PerformanceMeasurement:
    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = perf_counter()
    try:
        response = await client.get(url, headers=headers)
    finally:
        elapsed_ms = (perf_counter() - started) * 1000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    return {
        "url": url,
        "status": response.status_code,
        "query_count": statements,
        "latency_ms": round(elapsed_ms, 3),
        "response_bytes": len(response.content),
        "returned_count": response.json()["returned_count"],
        "has_next_cursor": response.json()["next_cursor"] is not None,
    }


async def _explain_plans(database: Database) -> dict[str, list[str]]:
    attention = _attention_expressions()
    rank = _primary_attention_rank(attention)
    default = (
        select(CatalogueMedia.id, CatalogueMedia.created_at)
        .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
        .limit(26)
    )
    needs_attention = (
        select(CatalogueMedia.id, rank.label("attention_rank"))
        .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .where(or_(*attention.values()))
        .order_by(rank, CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
        .limit(26)
    )
    filtered = (
        select(CatalogueMedia.id, CatalogueMedia.created_at)
        .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .where(
            CatalogueItem.manufacturer_id == PERFORMANCE_MANUFACTURER_ID,
            CatalogueMedia.processing_status == "approved",
        )
        .order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
        .limit(26)
    )
    publication = _effective_publication_expressions()

    def publication_plan(
        item_id: UUID, state: Literal["current", "stale", "revoked"]
    ) -> Select[Any]:
        return (
            select(CatalogueMedia.id, CatalogueMedia.created_at)
            .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
            )
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .where(
                CatalogueItem.id == item_id,
                publication[state],
            )
            .order_by(CatalogueMedia.created_at.desc(), CatalogueMedia.id.desc())
            .limit(26)
        )

    current_publication = publication_plan(PERFORMANCE_CURRENT_ITEM_ID, "current")
    stale_publication = publication_plan(PERFORMANCE_STALE_ITEM_ID, "stale")
    revoked_publication = publication_plan(PERFORMANCE_REVOKED_ITEM_ID, "revoked")
    events = union_all(*_history_selects()).subquery("media_audit_history")
    history = (
        select(events.c.event_id, events.c.occurred_at)
        .join(CatalogueItem, CatalogueItem.id == events.c.catalogue_item_id)
        .join(
            CatalogueManufacturer,
            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
        )
        .where(events.c.occurred_at.is_not(None))
        .order_by(
            events.c.occurred_at.desc(),
            events.c.source_rank.desc(),
            events.c.event_id.desc(),
        )
        .limit(26)
    )
    plans: dict[str, list[str]] = {}
    dialect = database.engine.sync_engine.dialect
    async with database.sessions() as session:
        await session.execute(text("SET LOCAL jit = off"))
        assert await session.scalar(text("SHOW jit")) == "off"
        plans["settings"] = ["jit=off"]
        for name, statement in (
            ("default", default),
            ("attention", needs_attention),
            ("history", history),
            ("manufacturer_approved", filtered),
            ("current_publication", current_publication),
            ("stale_publication", stale_publication),
            ("revoked_publication", revoked_publication),
        ):
            compiled = statement.compile(
                dialect=dialect,
                compile_kwargs={"render_postcompile": True},
            )
            connection = await session.connection()
            rows = await connection.exec_driver_sql(
                f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {compiled.string}",
                compiled.params,
            )
            plans[name] = [str(row[0]) for row in rows]
    return plans


async def _performance(database: Database, storage: ObjectStorage) -> None:
    settings = Settings()
    origin = str(settings.public_app_url).rstrip("/")
    app = create_app(settings=settings, database=database, storage=storage)
    evidence_path = os.environ.get("SMC_R2D2D_EVIDENCE_DIR")
    if not evidence_path:
        raise RuntimeError("R2D.2D performance evidence requires SMC_R2D2D_EVIDENCE_DIR")
    evidence_dir = Path(evidence_path)
    metadata_dir = evidence_dir / "metadata"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=origin) as client:
        headers = await _login(client, origin)
        small = await _measure_request(
            client, database, "/api/v1/catalogue/review/media/audit?limit=25", headers
        )
        await _seed_performance_rows(database)
        await _analyze_performance_tables(database)
        large_default = await _measure_request(
            client, database, "/api/v1/catalogue/review/media/audit?limit=25", headers
        )
        large_attention = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?view=attention&limit=25",
            headers,
        )
        large_history = await _measure_request(
            client, database, "/api/v1/catalogue/review/media/audit/history?limit=25", headers
        )
        filtered = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25"
            f"&manufacturer_id={PERFORMANCE_MANUFACTURER_ID}&technical_state=approved",
            headers,
        )
        stale_publication = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25"
            f"&item_id={LIVE_ITEM_ID}&publication=stale",
            headers,
        )
        stale_attention = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?view=attention&limit=25"
            f"&item_id={LIVE_ITEM_ID}&attention_reason=stale_publication",
            headers,
        )
        unicode_filter = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25&q=Модель%20производительности"
            f"&manufacturer_id={PERFORMANCE_MANUFACTURER_ID}",
            headers,
        )
        current_publication = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25&publication=current"
            f"&manufacturer_id={PERFORMANCE_MANUFACTURER_ID}",
            headers,
        )
        performance_stale = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25&publication=stale"
            f"&manufacturer_id={PERFORMANCE_MANUFACTURER_ID}",
            headers,
        )
        revoked_publication = await _measure_request(
            client,
            database,
            "/api/v1/catalogue/review/media/audit?limit=25&publication=revoked"
            f"&manufacturer_id={PERFORMANCE_MANUFACTURER_ID}",
            headers,
        )
        plans = await _explain_plans(database)
    async with database.sessions() as session:
        media_count = int(
            await session.scalar(
                select(text("count(*)"))
                .select_from(CatalogueMedia)
                .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
                .where(CatalogueItem.manufacturer_id == PERFORMANCE_MANUFACTURER_ID)
            )
            or 0
        )
    assert media_count == 10_000
    assert large_default["query_count"] == small["query_count"]
    assert type(large_default["query_count"]) is int
    assert type(large_default["response_bytes"]) is int
    assert type(large_default["latency_ms"]) is float
    assert large_default["query_count"] <= 18
    assert large_default["response_bytes"] < 150_000
    assert large_default["latency_ms"] < 3000
    assert large_attention["latency_ms"] < 3000
    assert stale_publication["latency_ms"] < 3000
    assert stale_attention["latency_ms"] < 3000
    assert unicode_filter["returned_count"] > 0
    assert current_publication["returned_count"] > 0
    assert performance_stale["returned_count"] > 0
    assert revoked_publication["returned_count"] > 0
    assert current_publication["latency_ms"] < 3000
    assert performance_stale["latency_ms"] < 3000
    assert revoked_publication["latency_ms"] < 3000
    result = {
        "fixture_media_rows": media_count,
        "page_size": 25,
        "small": small,
        "large_default": large_default,
        "large_attention": large_attention,
        "large_history": large_history,
        "filtered": filtered,
        "stale_publication": stale_publication,
        "stale_attention": stale_attention,
        "unicode_filter": unicode_filter,
        "current_publication": current_publication,
        "performance_stale": performance_stale,
        "revoked_publication": revoked_publication,
        "plans": plans,
        "private_sentinel_absent": PRIVATE_SENTINEL
        not in json.dumps(
            [
                small,
                large_default,
                large_attention,
                large_history,
                filtered,
                stale_publication,
                stale_attention,
                unicode_filter,
                current_publication,
                performance_stale,
                revoked_publication,
                plans,
            ],
            ensure_ascii=False,
        ),
    }
    (metadata_dir / "performance-10k.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    removed = await _remove_performance_fixture(database)
    assert removed == 10_000
    (metadata_dir / "performance-cleanup.json").write_text(
        json.dumps({"removed_media_rows": removed, "remaining_performance_rows": 0}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({key: value for key, value in result.items() if key != "plans"}, indent=2))
    print("PASS R2D.2D 10k bounded media-audit performance and exact cleanup", flush=True)


async def _verify_audit_fixture(database: Database, storage: ObjectStorage) -> None:
    async with database.sessions() as session:
        media = {
            row.id: row
            for row in await session.scalars(
                select(CatalogueMedia).where(
                    CatalogueMedia.id.in_(
                        (
                            MEDIA_ID,
                            ALTERNATIVE_MEDIA_ID,
                            FAILED_MEDIA_ID,
                            REJECTED_MEDIA_ID,
                            AWAITING_MEDIA_ID,
                        )
                    )
                )
            )
        }
        assert len(media) == 5
        assert media[ALTERNATIVE_MEDIA_ID].catalogue_item_id == LIVE_ITEM_ID
        assert media[FAILED_MEDIA_ID].processing_status == "failed"
        assert media[REJECTED_MEDIA_ID].processing_status == "rejected"
        assert media[AWAITING_MEDIA_ID].rights_confirmed is False
        assert (
            await session.scalar(
                select(CatalogueMediaQuickPublishIntent.status).where(
                    CatalogueMediaQuickPublishIntent.id == FAILED_QUICK_INTENT_ID
                )
            )
            == "failed"
        )
        assert (
            await session.scalar(
                select(CatalogueMediaBatchPublication.status).where(
                    CatalogueMediaBatchPublication.id == PENDING_BATCH_ID
                )
            )
            == "queued"
        )
        assert await session.scalar(
            select(text("count(*)"))
            .select_from(CatalogueMedia)
            .where(CatalogueMedia.catalogue_item_id == PAGINATION_ITEM_ID)
        ) == len(PAGINATION_MEDIA_IDS)
        assert await session.scalar(
            select(text("count(*)"))
            .select_from(CatalogueMediaCohortPublicationItem)
            .where(CatalogueMediaCohortPublicationItem.publication_id == HISTORY_COHORT_ID)
        ) == len(HISTORY_ITEM_IDS)
    assert (await storage.head(key=ALTERNATIVE_THUMBNAIL_KEY)).byte_size > 0
    print("PASS R2D.2D media-audit fixture verified", flush=True)


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    storage = build_object_storage(Settings())
    try:
        if command == "seed":
            await _seed_audit_fixture(database, storage)
            print("PASS R2D.2D media-audit fixture seeded", flush=True)
        elif command == "verify":
            await _verify_audit_fixture(database, storage)
        elif command == "performance":
            await _performance(database, storage)
        else:
            await _remove_audit_fixture(database, storage)
            print("PASS R2D.2D exact fixture rows and objects removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "verify", "performance", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
