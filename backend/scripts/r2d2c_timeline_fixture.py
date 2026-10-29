"""Seed, verify, and clean the isolated R2D.2C Catalogue timeline fixture."""

# The verify command is an executable acceptance assertion set, analogous to an integration test.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import timedelta
from io import BytesIO
from uuid import UUID

from PIL import Image, ImageDraw
from r2b2c_owner_fixture import (
    MANUFACTURER_ID,
    OWNER_USER_ID,
    REVIEWER_USER_ID,
    SCALE_ID,
    SERIES_ID,
    _remove_fixture,
    _seed_fixture,
)
from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueAlias,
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
    PublicProfile,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, build_object_storage

LIVE_ITEM_ID = UUID("72d2c000-0000-4000-8000-000000000001")
DUPLICATE_ITEM_ID = UUID("72d2c000-0000-4000-8000-000000000002")
EMPTY_ITEM_ID = UUID("72d2c000-0000-4000-8000-000000000003")
MEDIA_ID = UUID("72d2c000-0000-4000-8000-000000000004")
UNAVAILABLE_MEDIA_ID = UUID("72d2c000-0000-4000-8000-000000000018")
LEGACY_MEDIA_ID = UUID("72d2c000-0000-4000-8000-00000000001b")
DERIVATIVE_ID = UUID("72d2c000-0000-4000-8000-000000000005")
DETAIL_DERIVATIVE_ID = UUID("72d2c000-0000-4000-8000-000000000016")
GALLERY_DERIVATIVE_ID = UUID("72d2c000-0000-4000-8000-000000000017")
UNAVAILABLE_DERIVATIVE_ID = UUID("72d2c000-0000-4000-8000-000000000019")
SELECTION_ID = UUID("72d2c000-0000-4000-8000-000000000006")
DECISION_ID = UUID("72d2c000-0000-4000-8000-000000000007")
ITEM_PUBLICATION_ID = UUID("72d2c000-0000-4000-8000-000000000008")
COHORT_PUBLICATION_ID = UUID("72d2c000-0000-4000-8000-000000000009")
SOURCE_ID = UUID("72d2c000-0000-4000-8000-00000000000a")
INGESTION_BATCH_ID = UUID("72d2c000-0000-4000-8000-00000000000b")
SOURCE_RECORD_ID = UUID("72d2c000-0000-4000-8000-00000000000c")
SOURCE_LINK_ID = UUID("72d2c000-0000-4000-8000-00000000000d")
FACT_ID = UUID("72d2c000-0000-4000-8000-00000000000e")
QUICK_INTENT_ID = UUID("72d2c000-0000-4000-8000-00000000000f")
QUICK_STEP_ID = UUID("72d2c000-0000-4000-8000-000000000010")
BATCH_ID = UUID("72d2c000-0000-4000-8000-000000000011")
BATCH_ITEM_ID = UUID("72d2c000-0000-4000-8000-000000000012")
MERGE_ID = UUID("72d2c000-0000-4000-8000-000000000013")
OWNER_PROFILE_ID = UUID("72d2c000-0000-4000-8000-000000000014")
REVIEWER_PROFILE_ID = UUID("72d2c000-0000-4000-8000-000000000015")
IDENTITY_ALIAS_ID = UUID("72d2c000-0000-4000-8000-00000000001a")

LIVE_NAME_EN = "Moskvich 408 — Provenance Edition"
LIVE_NAME_RU = "Москвич-408 — история происхождения"
DUPLICATE_NAME_EN = "Moskvich 408 — duplicate archive"
DUPLICATE_NAME_RU = "Москвич-408 — архивный дубликат"
EMPTY_NAME_EN = "Volga GAZ-24 — quiet history"
EMPTY_NAME_RU = "Волга ГАЗ-24 — спокойная история"
PRIVATE_SENTINEL = "R2D2C-PRIVATE-EVIDENCE-STORAGE-SENTINEL"
ROUTE_CREATED_NAME = "R2D2C2 route-created model"
THUMBNAIL_KEY = "catalogue/r2d2c/timeline-thumbnail.webp"
DETAIL_KEY = "catalogue/r2d2c/timeline-detail.webp"
GALLERY_KEY = "catalogue/r2d2c/timeline-gallery.webp"
ORIGINAL_KEY = "catalogue/r2d2c/timeline-original.webp"
LEGACY_ORIGINAL_KEY = "catalogue/r2d2c/legacy-current-review-original.webp"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2D2C_REAL_TIMELINE") != "1":
        raise RuntimeError("R2D.2C fixture requires SMC_R2D2C_REAL_TIMELINE=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2D.2C fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2D.2C fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2D.2C fixture requires a PostgreSQL database ending in _test")
    return database_url


def _thumbnail() -> bytes:
    image = Image.new("RGB", (640, 400), "#efe6d8")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((65, 225, 575, 315), radius=28, fill="#8f3f2d")
    draw.polygon([(145, 225), (225, 145), (430, 145), (505, 225)], fill="#b96047")
    draw.polygon([(235, 158), (285, 158), (285, 218), (175, 218)], fill="#b8ced0")
    draw.polygon([(300, 158), (420, 158), (475, 218), (300, 218)], fill="#b8ced0")
    for centre in (175, 485):
        draw.ellipse((centre - 43, 275, centre + 43, 361), fill="#282725")
        draw.ellipse((centre - 21, 297, centre + 21, 339), fill="#d7c7ad")
    draw.rectangle((72, 250, 125, 265), fill="#f5d89a")
    draw.rectangle((520, 250, 568, 265), fill="#813020")
    output = BytesIO()
    image.save(output, format="WEBP", quality=88, method=6)
    return output.getvalue()


async def _remove_timeline_fixture(database: Database, storage: ObjectStorage) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        route_created_ids = list(
            await session.scalars(
                select(CatalogueItem.id).where(CatalogueItem.name == ROUTE_CREATED_NAME)
            )
        )
        if route_created_ids:
            await session.execute(
                delete(AuditEvent).where(AuditEvent.resource_id.in_(route_created_ids))
            )
            await session.execute(
                delete(CatalogueItem).where(CatalogueItem.id.in_(route_created_ids))
            )
        await session.execute(
            delete(AuditEvent).where(
                AuditEvent.resource_id.in_(
                    (LIVE_ITEM_ID, DUPLICATE_ITEM_ID, EMPTY_ITEM_ID, MEDIA_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueMediaCohortPublicationItem).where(
                CatalogueMediaCohortPublicationItem.publication_id == COHORT_PUBLICATION_ID
            )
        )
        await session.execute(
            delete(CatalogueMediaCohortPublication).where(
                CatalogueMediaCohortPublication.id == COHORT_PUBLICATION_ID
            )
        )
        await session.execute(
            delete(CatalogueFactAssertion).where(CatalogueFactAssertion.id == FACT_ID)
        )
        await session.execute(
            delete(CatalogueItemSourceLink).where(CatalogueItemSourceLink.id == SOURCE_LINK_ID)
        )
        await session.execute(
            delete(CatalogueSourceRecord).where(CatalogueSourceRecord.id == SOURCE_RECORD_ID)
        )
        await session.execute(
            delete(CatalogueIngestionBatch).where(CatalogueIngestionBatch.id == INGESTION_BATCH_ID)
        )
        await session.execute(delete(CatalogueSource).where(CatalogueSource.id == SOURCE_ID))
        await session.execute(
            delete(CatalogueMerge).where(
                CatalogueMerge.survivor_item_id.in_((LIVE_ITEM_ID, DUPLICATE_ITEM_ID)),
                CatalogueMerge.duplicate_item_id.in_((LIVE_ITEM_ID, DUPLICATE_ITEM_ID)),
            )
        )
        await session.execute(
            delete(PublicProfile).where(
                PublicProfile.id.in_((OWNER_PROFILE_ID, REVIEWER_PROFILE_ID))
            )
        )
    await _remove_fixture(database)
    for key in (THUMBNAIL_KEY, DETAIL_KEY, GALLERY_KEY, ORIGINAL_KEY):
        await storage.delete(key=key)


async def _seed_timeline_fixture(database: Database, storage: ObjectStorage) -> None:
    await _remove_timeline_fixture(database, storage)
    await _seed_fixture(database)
    now = utcnow()
    created = now - timedelta(hours=4)
    checksum = b"c" * 32
    selection_fingerprint = b"s" * 32
    thumbnail = _thumbnail()
    for key in (THUMBNAIL_KEY, DETAIL_KEY, GALLERY_KEY, ORIGINAL_KEY):
        await storage.put(key=key, body=thumbnail, content_type="image/webp")

    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add_all(
            [
                PublicProfile(
                    id=OWNER_PROFILE_ID,
                    owner_user_id=OWNER_USER_ID,
                    handle="r2d2c-owner",
                    normalized_handle="r2d2c-owner",
                    display_name="Timeline Owner",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                PublicProfile(
                    id=REVIEWER_PROFILE_ID,
                    owner_user_id=REVIEWER_USER_ID,
                    handle="r2d2c-reviewer",
                    normalized_handle="r2d2c-reviewer",
                    display_name="Timeline Reviewer",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                CatalogueItem(
                    id=LIVE_ITEM_ID,
                    manufacturer_id=MANUFACTURER_ID,
                    series_id=SERIES_ID,
                    scale_id=SCALE_ID,
                    name=LIVE_NAME_EN,
                    normalized_name=LIVE_NAME_EN.casefold(),
                    display_name_en=LIVE_NAME_EN,
                    display_name_ru=LIVE_NAME_RU,
                    normalized_display_name_ru=LIVE_NAME_RU.casefold(),
                    description_en="Synthetic published record with bounded historical evidence.",
                    description_ru="Синтетическая опубликованная запись с ограниченной историей.",
                    editorial_state="published",
                    published_at=created + timedelta(minutes=5),
                    lock_version=3,
                    article_number="R2D2C-408",
                    issue_number="A20",
                    prototype_model="408",
                    colour_name="Terracotta",
                    created_at=created,
                ),
                CatalogueItem(
                    id=DUPLICATE_ITEM_ID,
                    manufacturer_id=MANUFACTURER_ID,
                    series_id=SERIES_ID,
                    scale_id=SCALE_ID,
                    name=DUPLICATE_NAME_EN,
                    normalized_name=DUPLICATE_NAME_EN.casefold(),
                    display_name_en=DUPLICATE_NAME_EN,
                    display_name_ru=DUPLICATE_NAME_RU,
                    normalized_display_name_ru=DUPLICATE_NAME_RU.casefold(),
                    editorial_state="published",
                    published_at=created + timedelta(minutes=7),
                    lock_version=2,
                    created_at=created + timedelta(minutes=1),
                ),
                CatalogueItem(
                    id=EMPTY_ITEM_ID,
                    manufacturer_id=MANUFACTURER_ID,
                    series_id=SERIES_ID,
                    scale_id=SCALE_ID,
                    name=EMPTY_NAME_EN,
                    normalized_name=EMPTY_NAME_EN.casefold(),
                    display_name_en=EMPTY_NAME_EN,
                    display_name_ru=EMPTY_NAME_RU,
                    normalized_display_name_ru=EMPTY_NAME_RU.casefold(),
                    editorial_state="published",
                    published_at=created + timedelta(minutes=6),
                    lock_version=1,
                    article_number="R2D2C-24",
                    created_at=created + timedelta(minutes=2),
                ),
            ]
        )
        await session.flush()
        session.add(
            CatalogueAlias(
                id=IDENTITY_ALIAS_ID,
                catalogue_item_id=DUPLICATE_ITEM_ID,
                value=LIVE_NAME_EN,
                normalized_value=LIVE_NAME_EN.casefold(),
                created_at=created + timedelta(minutes=3),
            )
        )

        source = CatalogueSource(
            id=SOURCE_ID,
            source_key="r2d2c-timeline-source",
            name="R2D.2C synthetic archive source",
            source_type="structured_file",
            adapter_key="r2d2c-fixture",
            enabled=True,
        )
        session.add(source)
        await session.flush()
        ingestion = CatalogueIngestionBatch(
            id=INGESTION_BATCH_ID,
            source_id=SOURCE_ID,
            request_key="r2d2c-timeline-batch",
            status="closed",
            parser_version="fixture-v1",
            completed_at=created + timedelta(hours=1, minutes=4),
            created_at=created + timedelta(hours=1),
        )
        session.add(ingestion)
        await session.flush()
        source_record = CatalogueSourceRecord(
            id=SOURCE_RECORD_ID,
            batch_id=INGESTION_BATCH_ID,
            source_id=SOURCE_ID,
            source_record_key="moskvich-408-r2d2c",
            identity_kind="opaque",
            identity_stability="stable",
            source_url=f"https://private.invalid/{PRIVATE_SENTINEL}",
            raw_payload_json={"private": PRIVATE_SENTINEL},
            raw_record_sha256=b"r" * 32,
            candidate_json={"private": PRIVATE_SENTINEL},
            candidate_sha256=b"k" * 32,
            status="applied",
            proposed_action="update",
            target_catalogue_item_id=DUPLICATE_ITEM_ID,
            reviewed_at=created + timedelta(hours=1, minutes=2),
            applied_at=created + timedelta(hours=1, minutes=3),
            review_metadata_json={"private": PRIVATE_SENTINEL},
            applied_change_json={"private": PRIVATE_SENTINEL},
            created_at=created + timedelta(hours=1, minutes=1),
        )
        session.add(source_record)
        await session.flush()
        session.add_all(
            [
                CatalogueItemSourceLink(
                    id=SOURCE_LINK_ID,
                    source_id=SOURCE_ID,
                    source_record_key=source_record.source_record_key,
                    catalogue_item_id=DUPLICATE_ITEM_ID,
                    first_seen_record_id=SOURCE_RECORD_ID,
                    latest_seen_record_id=SOURCE_RECORD_ID,
                    last_applied_record_id=SOURCE_RECORD_ID,
                    created_at=created + timedelta(hours=1, minutes=4),
                ),
                CatalogueFactAssertion(
                    id=FACT_ID,
                    catalogue_item_id=DUPLICATE_ITEM_ID,
                    original_catalogue_item_id=DUPLICATE_ITEM_ID,
                    fact_key="prototype_model",
                    value_json={"private": PRIVATE_SENTINEL},
                    value_sha256=b"v" * 32,
                    evidence_origin="operator_curation",
                    evidence_status="verified",
                    source_record_id=SOURCE_RECORD_ID,
                    created_at=created + timedelta(hours=1, minutes=5),
                ),
            ]
        )

        media = CatalogueMedia(
            id=MEDIA_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            original_target_catalogue_item_id=DUPLICATE_ITEM_ID,
            submitter_user_id=OWNER_USER_ID,
            reviewer_user_id=OWNER_USER_ID,
            quarantine_storage_key=f"quarantine/{PRIVATE_SENTINEL}",
            original_storage_key=ORIGINAL_KEY,
            original_filename="r2d2c-synthetic-history.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=len(thumbnail),
            width=640,
            height=400,
            content_sha256=checksum,
            processing_status="approved",
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="r2d2c-fixture-v1",
            rights_declared_at=created + timedelta(hours=1, minutes=10),
            rights_confirmed=True,
            evidence_note=PRIVATE_SENTINEL,
            attribution_required=False,
            review_fingerprint=b"f" * 32,
            review_reason="Owner checked the synthetic fixture illustration.",
            reviewed_at=created + timedelta(hours=1, minutes=14),
            sort_order=0,
            is_primary=False,
            upload_expires_at=created + timedelta(days=1),
            created_at=created + timedelta(hours=1, minutes=10),
        )
        unavailable_media = CatalogueMedia(
            id=UNAVAILABLE_MEDIA_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            original_target_catalogue_item_id=DUPLICATE_ITEM_ID,
            submitter_user_id=OWNER_USER_ID,
            quarantine_storage_key=f"quarantine/{UNAVAILABLE_MEDIA_ID}",
            original_storage_key=f"catalogue/r2d2c/missing-{UNAVAILABLE_MEDIA_ID}.webp",
            original_filename="unavailable-historical-preview.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=256,
            width=640,
            height=400,
            content_sha256=b"u" * 32,
            processing_status="pending_review",
            media_type="general",
            content_kind="photograph",
            rights_basis="own_work",
            rights_declaration_version="r2d2c-fixture-v1",
            rights_declared_at=created + timedelta(hours=1, minutes=11),
            rights_confirmed=True,
            attribution_required=False,
            review_fingerprint=b"u" * 32,
            sort_order=1,
            is_primary=False,
            upload_expires_at=created + timedelta(days=1),
            created_at=created + timedelta(hours=1, minutes=11),
        )
        legacy_media = CatalogueMedia(
            id=LEGACY_MEDIA_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            original_target_catalogue_item_id=DUPLICATE_ITEM_ID,
            submitter_user_id=OWNER_USER_ID,
            reviewer_user_id=OWNER_USER_ID,
            quarantine_storage_key=f"quarantine/{LEGACY_MEDIA_ID}",
            original_storage_key=LEGACY_ORIGINAL_KEY,
            original_filename="legacy-current-review-state.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=len(thumbnail),
            width=640,
            height=400,
            content_sha256=b"l" * 32,
            processing_status="approved",
            media_type="general",
            content_kind="photograph",
            rights_basis="own_work",
            rights_declaration_version="r2d2c-fixture-v1",
            rights_declared_at=created + timedelta(hours=1, minutes=8),
            rights_confirmed=True,
            attribution_required=False,
            review_fingerprint=b"l" * 32,
            review_reason="Persisted legacy current state without a separate action audit.",
            reviewed_at=created + timedelta(hours=1, minutes=9),
            sort_order=2,
            is_primary=False,
            upload_expires_at=created + timedelta(days=1),
            created_at=created + timedelta(hours=1, minutes=8),
        )
        session.add_all([media, unavailable_media, legacy_media])
        await session.flush()
        derivatives = [
            CatalogueMediaDerivative(
                id=derivative_id,
                catalogue_media_id=MEDIA_ID,
                kind=kind,
                storage_key=storage_key,
                media_type="image/webp",
                byte_size=len(thumbnail),
                width=640,
                height=400,
                created_at=created + timedelta(hours=1, minutes=13),
            )
            for derivative_id, kind, storage_key in (
                (DERIVATIVE_ID, "thumbnail", THUMBNAIL_KEY),
                (DETAIL_DERIVATIVE_ID, "detail", DETAIL_KEY),
                (GALLERY_DERIVATIVE_ID, "gallery", GALLERY_KEY),
            )
        ]
        selection = CatalogueItemMediaSelection(
            id=SELECTION_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            catalogue_media_id=MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            source="manual_upload",
            selected_by_user_id=OWNER_USER_ID,
            created_at=created + timedelta(hours=1, minutes=15),
        )
        decision = CatalogueItemMediaDecision(
            id=DECISION_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            catalogue_media_id=MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            decision="suitable",
            comment=PRIVATE_SENTINEL,
            reviewer_user_id=OWNER_USER_ID,
            decision_source="owner",
            source_ref=PRIVATE_SENTINEL,
            created_at=created + timedelta(hours=1, minutes=16),
        )
        session.add_all(
            [
                *derivatives,
                CatalogueMediaDerivative(
                    id=UNAVAILABLE_DERIVATIVE_ID,
                    catalogue_media_id=UNAVAILABLE_MEDIA_ID,
                    kind="thumbnail",
                    storage_key=f"catalogue/r2d2c/missing-{UNAVAILABLE_MEDIA_ID}.webp",
                    media_type="image/webp",
                    byte_size=256,
                    width=640,
                    height=400,
                    created_at=created + timedelta(hours=1, minutes=12),
                ),
                selection,
                decision,
            ]
        )
        await session.flush()

        item_publication = CatalogueMediaItemPublication(
            id=ITEM_PUBLICATION_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            event_number=1,
            event_type="published",
            policy_version="r2d2c-item-v1",
            catalogue_media_id=MEDIA_ID,
            decision_id=DECISION_ID,
            selection_id=SELECTION_ID,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            media_review_fingerprint=b"1" * 32,
            canonical_review_fingerprint=b"2" * 32,
            derivative_manifest_fingerprint=b"3" * 32,
            item_facts_fingerprint=b"4" * 32,
            readiness_fingerprint=b"5" * 32,
            publication_request_fingerprint=b"6" * 32,
            actor_user_id=OWNER_USER_ID,
            created_at=created + timedelta(hours=1, minutes=20),
        )
        cohort = CatalogueMediaCohortPublication(
            id=COHORT_PUBLICATION_ID,
            scope_kind="manufacturer",
            scope_key=str(MANUFACTURER_ID),
            policy_version="historical-cohort-v1",
            item_count=1,
            readiness_fingerprint=b"7" * 32,
            published_by_user_id=OWNER_USER_ID,
            published_at=created + timedelta(hours=1, minutes=21),
            created_at=created + timedelta(hours=1, minutes=21),
        )
        quick = CatalogueMediaQuickPublishIntent(
            id=QUICK_INTENT_ID,
            catalogue_item_id=DUPLICATE_ITEM_ID,
            catalogue_media_id=MEDIA_ID,
            owner_user_id=OWNER_USER_ID,
            idempotency_key=UUID("72d2c000-0000-4000-8000-000000000101"),
            request_fingerprint=b"8" * 32,
            authorization_fingerprint=b"9" * 32,
            rights_declaration_fingerprint=b"a" * 32,
            upload_identity_fingerprint=b"b" * 32,
            expected_item_lock_version=3,
            effective_item_lock_version=3,
            expected_item_facts_fingerprint=b"d" * 32,
            initial_editorial_state="published",
            authorize_suitability=True,
            authorize_item_publication=True,
            authorize_record_publication=False,
            status="published",
            current_step="completed",
            content_sha256=checksum,
            media_review_fingerprint=b"f" * 32,
            selection_id=SELECTION_ID,
            selection_fingerprint=selection_fingerprint,
            decision_id=DECISION_ID,
            publication_id=ITEM_PUBLICATION_ID,
            public_derivative_id=DERIVATIVE_ID,
            finalized_at=created + timedelta(hours=1, minutes=23),
            created_at=created + timedelta(hours=1, minutes=22),
            completed_at=created + timedelta(hours=1, minutes=28),
            verified_at=created + timedelta(hours=1, minutes=28),
        )
        batch = CatalogueMediaBatchPublication(
            id=BATCH_ID,
            owner_user_id=OWNER_USER_ID,
            idempotency_key=UUID("72d2c000-0000-4000-8000-000000000102"),
            request_fingerprint=b"e" * 32,
            item_count=1,
            status="completed",
            success_count=0,
            skipped_count=0,
            stale_count=0,
            blocked_count=1,
            failed_count=0,
            started_at=created + timedelta(hours=1, minutes=29),
            completed_at=created + timedelta(hours=1, minutes=31),
            created_at=created + timedelta(hours=1, minutes=29),
        )
        session.add_all([item_publication, cohort, quick, batch])
        await session.flush()
        session.add_all(
            [
                CatalogueMediaCohortPublicationItem(
                    publication_id=COHORT_PUBLICATION_ID,
                    catalogue_item_id=DUPLICATE_ITEM_ID,
                    catalogue_media_id=MEDIA_ID,
                    decision_id=DECISION_ID,
                    selection_id=SELECTION_ID,
                    ordinal=1,
                    content_sha256=checksum,
                    selection_fingerprint=selection_fingerprint,
                ),
                CatalogueMediaQuickPublishStep(
                    id=QUICK_STEP_ID,
                    intent_id=QUICK_INTENT_ID,
                    step_name="public_verification",
                    attempt_number=1,
                    status="succeeded",
                    outcome_code="public_projection_verified",
                    domain_resource_type="catalogue_media_item_publication",
                    domain_resource_id=ITEM_PUBLICATION_ID,
                    evidence_json={"private": PRIVATE_SENTINEL},
                    created_at=created + timedelta(hours=1, minutes=28),
                ),
                CatalogueMediaBatchPublicationItem(
                    id=BATCH_ITEM_ID,
                    batch_id=BATCH_ID,
                    catalogue_item_id=DUPLICATE_ITEM_ID,
                    ordinal=1,
                    expected_publication_fingerprint=b"g" * 32,
                    execution_state="completed",
                    intended_result="success",
                    result="blocked",
                    outcome_code="synthetic_rights_changed",
                    blockers_json=[PRIVATE_SENTINEL],
                    attempt_count=1,
                    catalogue_media_id=MEDIA_ID,
                    started_at=created + timedelta(hours=1, minutes=29),
                    completed_at=created + timedelta(hours=1, minutes=31),
                    created_at=created + timedelta(hours=1, minutes=29),
                ),
            ]
        )
        for index in range(15):
            session.add(
                AuditEvent(
                    id=UUID(f"72d2c000-0000-4000-8000-{index + 200:012x}"),
                    actor_user_id=OWNER_USER_ID if index % 3 else None,
                    action="catalogue.authoring.item_updated",
                    resource_type="CatalogueItem",
                    resource_id=DUPLICATE_ITEM_ID,
                    metadata_json={"private": PRIVATE_SENTINEL, "fixture_sequence": index},
                    created_at=created + timedelta(minutes=10 + index),
                )
            )
        session.add(
            AuditEvent(
                actor_user_id=OWNER_USER_ID,
                action="catalogue_media.approved",
                resource_type="catalogue_media",
                resource_id=MEDIA_ID,
                metadata_json={"catalogue_item_id": str(DUPLICATE_ITEM_ID)},
                created_at=created + timedelta(hours=1, minutes=14),
            )
        )

    async with database.sessions() as session, session.begin():
        plan = await build_merge_preview(
            session,
            survivor_item_id=LIVE_ITEM_ID,
            duplicate_item_id=DUPLICATE_ITEM_ID,
        )
        if not plan.executable:
            raise RuntimeError(f"R2D.2C real merge fixture is not executable: {plan.conflicts}")
        await execute_catalogue_merge(
            session,
            survivor_item_id=LIVE_ITEM_ID,
            duplicate_item_id=DUPLICATE_ITEM_ID,
            reviewer_user_id=OWNER_USER_ID,
            reason="Synthetic R2D.2C.1 real merge acceptance.",
            expected_preview_sha256=plan.preview_sha256,
        )


async def _verify_timeline_fixture(database: Database, storage: ObjectStorage) -> None:
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count(CatalogueItem.id)).where(
                    CatalogueItem.id.in_((LIVE_ITEM_ID, DUPLICATE_ITEM_ID, EMPTY_ITEM_ID))
                )
            )
            == 3
        )
        assert (
            await session.scalar(
                select(func.count(CatalogueMedia.id)).where(CatalogueMedia.id == MEDIA_ID)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count(CatalogueItem.id)).where(CatalogueItem.name == ROUTE_CREATED_NAME)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count(CatalogueMerge.id)).where(
                    CatalogueMerge.survivor_item_id == LIVE_ITEM_ID,
                    CatalogueMerge.duplicate_item_id == DUPLICATE_ITEM_ID,
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count(AuditEvent.id)).where(AuditEvent.resource_id == DUPLICATE_ITEM_ID)
            )
            >= 15
        )
        duplicate = await session.get(CatalogueItem, DUPLICATE_ITEM_ID)
        assert duplicate is not None and duplicate.merged_into_id == LIVE_ITEM_ID
        media = await session.get(CatalogueMedia, MEDIA_ID)
        assert media is not None
        assert media.catalogue_item_id == LIVE_ITEM_ID
        assert media.original_target_catalogue_item_id == DUPLICATE_ITEM_ID
        source_link = await session.get(CatalogueItemSourceLink, SOURCE_LINK_ID)
        fact = await session.get(CatalogueFactAssertion, FACT_ID)
        assert source_link is not None and source_link.catalogue_item_id == LIVE_ITEM_ID
        assert fact is not None and fact.catalogue_item_id == LIVE_ITEM_ID
        assert fact.original_catalogue_item_id == DUPLICATE_ITEM_ID
    for key in (THUMBNAIL_KEY, DETAIL_KEY, GALLERY_KEY, ORIGINAL_KEY):
        metadata = await storage.head(key=key)
        assert metadata.byte_size > 0
        assert metadata.content_type == "image/webp"
    print("PASS R2D.2C.1 real merge timeline fixture verified", flush=True)


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    storage = build_object_storage(Settings())
    try:
        if command == "seed":
            await _seed_timeline_fixture(database, storage)
            print("PASS R2D.2C.1 real merge timeline fixture seeded", flush=True)
        elif command == "verify":
            await _verify_timeline_fixture(database, storage)
        else:
            await _remove_timeline_fixture(database, storage)
            print("PASS R2D.2C fixture rows and exact object removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "verify", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
