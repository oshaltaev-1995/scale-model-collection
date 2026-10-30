"""Seed, verify, and clean the isolated R3B browser fixture."""

# This guarded script is an executable acceptance fixture.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from datetime import timedelta
from io import BytesIO
from uuid import UUID, uuid4

from PIL import Image, ImageDraw
from sqlalchemy import delete, or_, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.catalogue_media_review import (
    ITEM_PUBLICATION_POLICY_VERSION,
    _derivative_manifest_fingerprint,
    item_facts_fingerprint,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import (
    AuditEvent,
    AuthRateLimit,
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    CollectionItem,
    ExportJob,
    LegalAcceptance,
    Media,
    MediaDerivative,
    PortableRestoreJob,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow
from scale_model_collection.storage import (
    ObjectStorage,
    StorageError,
    StorageNotFound,
    build_object_storage,
)

OWNER_USER_ID = UUID("73b00000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("73b00000-0000-4000-8000-000000000002")
INTRUDER_USER_ID = UUID("73b00000-0000-4000-8000-000000000003")
INTRUDER_COLLECTION_ID = UUID("73b00000-0000-4000-8000-000000000004")
ADMIN_USER_ID = UUID("73b00000-0000-4000-8000-000000000005")
ADMIN_COLLECTION_ID = UUID("73b00000-0000-4000-8000-000000000006")
MANUFACTURER_ID = UUID("73b00000-0000-4000-8000-000000000007")
SERIES_ID = UUID("73b00000-0000-4000-8000-000000000008")
SCALE_ID = UUID("73b00000-0000-4000-8000-000000000009")
CATALOGUE_ITEM_ID = UUID("73b00000-0000-4000-8000-00000000000a")
CATALOGUE_MEDIA_ID = UUID("73b00000-0000-4000-8000-00000000000b")
PHYSICAL_ITEM_ID = UUID("73b00000-0000-4000-8000-00000000000c")
CREDIT_CATALOGUE_ITEM_ID = UUID("73b00000-0000-4000-8000-00000000000d")
CREDIT_CATALOGUE_MEDIA_ID = UUID("73b00000-0000-4000-8000-00000000000e")
CREDIT_PHYSICAL_ITEM_ID = UUID("73b00000-0000-4000-8000-00000000000f")

OWNER_EMAIL = "r3b-owner@example.com"
INTRUDER_EMAIL = "r3b-intruder@example.com"
ADMIN_EMAIL = "r3b-admin@example.com"
PASSWORD = "bounded R3B browser passphrase"  # noqa: S105 - isolated synthetic account
CATALOGUE_KEYS = {
    "thumbnail": "catalogue/r3b/thumbnail.webp",
    "gallery": "catalogue/r3b/gallery.webp",
    "detail": "catalogue/r3b/detail.webp",
}
CREDIT_CATALOGUE_KEYS = {
    "thumbnail": "catalogue/r3b/credit-thumbnail.webp",
    "gallery": "catalogue/r3b/credit-gallery.webp",
    "detail": "catalogue/r3b/credit-detail.webp",
}


class FixtureCleanupIncomplete(StorageError):
    """Exact synthetic objects could not all be removed safely."""

    def __init__(self, summary: dict[str, int], retry_object_keys: tuple[str, ...]) -> None:
        super().__init__(
            "fixture cleanup incomplete: "
            f"{len(retry_object_keys)} of {summary['targeted_object_keys']} object deletes failed"
        )
        self.summary = summary
        self.retry_object_keys = retry_object_keys


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R3B_REAL_PERSONAL_IMAGE") != "1":
        raise RuntimeError("R3B fixture requires SMC_R3B_REAL_PERSONAL_IMAGE=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R3B fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R3B fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R3B fixture requires a PostgreSQL database ending in _test")
    return database_url


def _catalogue_image() -> bytes:
    image = Image.new("RGB", (1200, 800), "#efe7d8")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((120, 430, 1080, 620), radius=50, fill="#93432f")
    draw.polygon([(250, 430), (410, 260), (785, 260), (965, 430)], fill="#c16b50")
    draw.polygon([(430, 285), (575, 285), (575, 415), (310, 415)], fill="#b9d4d5")
    draw.polygon([(605, 285), (760, 285), (900, 415), (605, 415)], fill="#b9d4d5")
    for centre in (310, 900):
        draw.ellipse((centre - 82, 535, centre + 82, 699), fill="#272624")
        draw.ellipse((centre - 38, 579, centre + 38, 655), fill="#d8c6a7")
    draw.text((120, 90), "R3B CATALOGUE REFERENCE", fill="#4a3029", stroke_width=1)
    output = BytesIO()
    image.save(output, format="WEBP", quality=90, method=6)
    return output.getvalue()


async def _cleanup(database: Database, storage: ObjectStorage) -> dict[str, int]:
    user_ids = (OWNER_USER_ID, INTRUDER_USER_ID, ADMIN_USER_ID)
    object_keys = {*CATALOGUE_KEYS.values(), *CREDIT_CATALOGUE_KEYS.values()}
    async with database.sessions() as session:
        private_rows = list(
            await session.scalars(select(Media).where(Media.owner_user_id == OWNER_USER_ID))
        )
        private_ids = [row.id for row in private_rows]
        object_keys.update(row.quarantine_storage_key for row in private_rows)
        object_keys.update(
            row.original_storage_key for row in private_rows if row.original_storage_key
        )
        if private_ids:
            object_keys.update(
                await session.scalars(
                    select(MediaDerivative.storage_key).where(
                        MediaDerivative.media_id.in_(private_ids)
                    )
                )
            )
        object_keys.update(
            key
            for key in await session.scalars(
                select(ExportJob.storage_key).where(
                    ExportJob.owner_user_id == OWNER_USER_ID,
                    ExportJob.storage_key.is_not(None),
                )
            )
            if key
        )
        object_keys.update(
            await session.scalars(
                select(PortableRestoreJob.source_storage_key).where(
                    PortableRestoreJob.owner_user_id == OWNER_USER_ID
                )
            )
        )

    deleted_objects = 0
    retry_object_keys: list[str] = []
    for key in sorted(object_keys):
        try:
            await storage.delete(key=key)
            deleted_objects += 1
        except StorageNotFound:
            deleted_objects += 1
        except StorageError:
            retry_object_keys.append(key)
    cleanup_summary = {
        "private_media_rows": len(private_ids),
        "targeted_object_keys": len(object_keys),
        "delete_calls_completed": deleted_objects,
    }
    if retry_object_keys:
        raise FixtureCleanupIncomplete(cleanup_summary, tuple(retry_object_keys))

    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        job_patterns = [
            pattern
            for media_id in private_ids
            for pattern in (
                f"media-process:{media_id}",
                f"media-expire:{media_id}",
                f"media-delete:{media_id}:%",
            )
        ]
        if job_patterns:
            await session.execute(
                delete(BackgroundJob).where(
                    or_(*(BackgroundJob.idempotency_key.like(pattern) for pattern in job_patterns))
                )
            )
        await session.execute(
            delete(AuditEvent).where(
                or_(
                    AuditEvent.actor_user_id.in_(user_ids),
                    AuditEvent.target_user_id.in_(user_ids),
                    AuditEvent.resource_id.in_(
                        (
                            PHYSICAL_ITEM_ID,
                            CATALOGUE_ITEM_ID,
                            CREDIT_PHYSICAL_ITEM_ID,
                            CREDIT_CATALOGUE_ITEM_ID,
                        )
                    ),
                )
            )
        )
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.execute(
            delete(CatalogueMediaItemPublication).where(
                CatalogueMediaItemPublication.catalogue_item_id.in_(
                    (CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id.in_(
                    (CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(
                    (CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(
                    (CATALOGUE_MEDIA_ID, CREDIT_CATALOGUE_MEDIA_ID)
                )
            )
        )
        await session.execute(
            delete(CatalogueMedia).where(
                CatalogueMedia.id.in_((CATALOGUE_MEDIA_ID, CREDIT_CATALOGUE_MEDIA_ID))
            )
        )
        await session.execute(
            delete(CatalogueItem).where(
                CatalogueItem.id.in_((CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID))
            )
        )
        await session.execute(delete(CatalogueSeries).where(CatalogueSeries.id == SERIES_ID))
        await session.execute(
            delete(CatalogueManufacturer).where(CatalogueManufacturer.id == MANUFACTURER_ID)
        )
        await session.execute(delete(CatalogueScale).where(CatalogueScale.id == SCALE_ID))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    tuple(
                        token_digest(email) for email in (OWNER_EMAIL, INTRUDER_EMAIL, ADMIN_EMAIL)
                    )
                ),
            )
        )

    return cleanup_summary


async def _seed(database: Database, storage: ObjectStorage) -> None:
    await _cleanup(database, storage)
    now = utcnow()
    body = _catalogue_image()
    checksum = hashlib.sha256(body).digest()
    for key in (*CATALOGUE_KEYS.values(), *CREDIT_CATALOGUE_KEYS.values()):
        await storage.put(key=key, body=body, content_type="image/webp")

    settings = Settings()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        actors = (
            (OWNER_USER_ID, OWNER_COLLECTION_ID, OWNER_EMAIL, "R3B ordinary collection", False),
            (
                INTRUDER_USER_ID,
                INTRUDER_COLLECTION_ID,
                INTRUDER_EMAIL,
                "R3B other collection",
                False,
            ),
            (ADMIN_USER_ID, ADMIN_COLLECTION_ID, ADMIN_EMAIL, "R3B admin collection", True),
        )
        for user_id, collection_id, email, _collection_name, owner_admin in actors:
            session.add(
                User(
                    id=user_id,
                    default_collection_id=collection_id,
                    email=email,
                    password_hash=hash_password(PASSWORD, settings),
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    is_owner_admin=owner_admin,
                    is_catalogue_reviewer=False,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                )
            )
        await session.flush()
        for user_id, collection_id, _email, collection_name, _owner_admin in actors:
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=collection_name,
                        slug=collection_name.lower().replace(" ", "-"),
                        is_default=True,
                    ),
                    LegalAcceptance(
                        user_id=user_id,
                        document_type="terms",
                        document_version=TERMS_VERSION,
                    ),
                    LegalAcceptance(
                        user_id=user_id,
                        document_type="privacy_notice",
                        document_version=PRIVACY_POLICY_VERSION,
                    ),
                ]
            )

        manufacturer = CatalogueManufacturer(
            id=MANUFACTURER_ID,
            name="R3B Synthetic Works",
            normalized_name="r3b synthetic works",
            display_name_en="R3B Synthetic Works",
            display_name_ru="Синтетическая фабрика R3B",
            editorial_state="published",
            published_at=now - timedelta(days=2),
        )
        series = CatalogueSeries(
            id=SERIES_ID,
            manufacturer_id=MANUFACTURER_ID,
            name="Personal image acceptance",
            normalized_name="personal image acceptance",
            display_name_en="Personal image acceptance",
            display_name_ru="Проверка личных изображений",
            editorial_state="published",
            published_at=now - timedelta(days=2),
        )
        scale = CatalogueScale(id=SCALE_ID, denominator=43, display_name="1:43")
        item = CatalogueItem(
            id=CATALOGUE_ITEM_ID,
            manufacturer_id=MANUFACTURER_ID,
            series_id=SERIES_ID,
            scale_id=SCALE_ID,
            name="R3B reference model",
            normalized_name="r3b reference model",
            display_name_en="R3B reference model",
            display_name_ru="Эталонная модель R3B",
            normalized_display_name_ru="эталонная модель r3b",
            editorial_state="published",
            published_at=now - timedelta(days=1),
            lock_version=1,
            article_number="R3B-001",
            prototype_model="Synthetic reference vehicle",
        )
        credit_item = CatalogueItem(
            id=CREDIT_CATALOGUE_ITEM_ID,
            manufacturer_id=MANUFACTURER_ID,
            series_id=SERIES_ID,
            scale_id=SCALE_ID,
            name="R3B credited reference model",
            normalized_name="r3b credited reference model",
            display_name_en="R3B credited reference model",
            display_name_ru="Эталонная модель R3B с подписью",
            normalized_display_name_ru="эталонная модель r3b с подписью",
            editorial_state="published",
            published_at=now - timedelta(days=1),
            lock_version=1,
            article_number="R3B-002",
            prototype_model="Synthetic credited vehicle",
        )
        session.add_all([manufacturer, scale])
        await session.flush()
        session.add(series)
        await session.flush()
        session.add_all([item, credit_item])
        await session.flush()

        media = CatalogueMedia(
            id=CATALOGUE_MEDIA_ID,
            catalogue_item_id=CATALOGUE_ITEM_ID,
            original_target_catalogue_item_id=CATALOGUE_ITEM_ID,
            submitter_user_id=ADMIN_USER_ID,
            reviewer_user_id=ADMIN_USER_ID,
            quarantine_storage_key="catalogue/r3b/quarantine",
            original_storage_key="catalogue/r3b/original.webp",
            original_filename="r3b-catalogue-reference.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=len(body),
            width=1200,
            height=800,
            content_sha256=checksum,
            processing_status="approved",
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="r3b-synthetic-v1",
            rights_declared_at=now - timedelta(days=1),
            rights_confirmed=True,
            evidence_note="Original OMA synthetic illustration for isolated R3B.1 acceptance.",
            attribution_required=False,
            public_attribution=None,
            reviewed_at=now - timedelta(days=1),
            is_primary=True,
            upload_expires_at=now + timedelta(days=1),
        )
        media.review_fingerprint = review_fingerprint(media)
        derivatives = [
            CatalogueMediaDerivative(
                id=uuid4(),
                catalogue_media_id=CATALOGUE_MEDIA_ID,
                kind=kind,
                storage_key=key,
                media_type="image/webp",
                byte_size=len(body),
                width=1200 if kind != "thumbnail" else 640,
                height=800 if kind != "thumbnail" else 427,
            )
            for kind, key in CATALOGUE_KEYS.items()
        ]
        selection_fingerprint = hashlib.sha256(checksum + b"selection").digest()
        selection = CatalogueItemMediaSelection(
            id=uuid4(),
            catalogue_item_id=CATALOGUE_ITEM_ID,
            catalogue_media_id=CATALOGUE_MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            source="manual_upload",
            selected_by_user_id=ADMIN_USER_ID,
        )
        decision = CatalogueItemMediaDecision(
            id=uuid4(),
            catalogue_item_id=CATALOGUE_ITEM_ID,
            catalogue_media_id=CATALOGUE_MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=selection_fingerprint,
            decision="suitable",
            reviewer_user_id=ADMIN_USER_ID,
            decision_source="owner",
        )
        credit_media = CatalogueMedia(
            id=CREDIT_CATALOGUE_MEDIA_ID,
            catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
            original_target_catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
            submitter_user_id=ADMIN_USER_ID,
            reviewer_user_id=ADMIN_USER_ID,
            quarantine_storage_key="catalogue/r3b/credit-quarantine",
            original_storage_key="catalogue/r3b/credit-original.webp",
            original_filename="r3b-catalogue-credit-reference.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=len(body),
            width=1200,
            height=800,
            content_sha256=checksum,
            processing_status="approved",
            media_type="general",
            content_kind="photograph",
            rights_basis="own_work",
            rights_declaration_version="r3b-synthetic-v1",
            rights_declared_at=now - timedelta(days=1),
            rights_confirmed=True,
            attribution_required=True,
            public_attribution="Artwork © R3B Named Artist",
            reviewed_at=now - timedelta(days=1),
            is_primary=True,
            upload_expires_at=now + timedelta(days=1),
        )
        credit_media.review_fingerprint = review_fingerprint(credit_media)
        credit_derivatives = [
            CatalogueMediaDerivative(
                id=uuid4(),
                catalogue_media_id=CREDIT_CATALOGUE_MEDIA_ID,
                kind=kind,
                storage_key=key,
                media_type="image/webp",
                byte_size=len(body),
                width=1200 if kind != "thumbnail" else 640,
                height=800 if kind != "thumbnail" else 427,
            )
            for kind, key in CREDIT_CATALOGUE_KEYS.items()
        ]
        credit_selection_fingerprint = hashlib.sha256(checksum + b"credit-selection").digest()
        credit_selection = CatalogueItemMediaSelection(
            id=uuid4(),
            catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
            catalogue_media_id=CREDIT_CATALOGUE_MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=credit_selection_fingerprint,
            source="manual_upload",
            selected_by_user_id=ADMIN_USER_ID,
        )
        credit_decision = CatalogueItemMediaDecision(
            id=uuid4(),
            catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
            catalogue_media_id=CREDIT_CATALOGUE_MEDIA_ID,
            content_sha256=checksum,
            selection_fingerprint=credit_selection_fingerprint,
            decision="suitable",
            reviewer_user_id=ADMIN_USER_ID,
            decision_source="owner",
        )
        session.add_all([media, credit_media])
        await session.flush()
        session.add_all(
            [
                *derivatives,
                selection,
                decision,
                *credit_derivatives,
                credit_selection,
                credit_decision,
            ]
        )
        await session.flush()
        session.add_all(
            [
                CatalogueMediaItemPublication(
                    id=uuid4(),
                    catalogue_item_id=CATALOGUE_ITEM_ID,
                    event_number=1,
                    event_type="published",
                    policy_version=ITEM_PUBLICATION_POLICY_VERSION,
                    catalogue_media_id=CATALOGUE_MEDIA_ID,
                    decision_id=decision.id,
                    selection_id=selection.id,
                    content_sha256=checksum,
                    selection_fingerprint=selection_fingerprint,
                    media_review_fingerprint=media.review_fingerprint,
                    canonical_review_fingerprint=media.review_fingerprint,
                    derivative_manifest_fingerprint=_derivative_manifest_fingerprint(derivatives),
                    item_facts_fingerprint=item_facts_fingerprint(item),
                    readiness_fingerprint=hashlib.sha256(
                        CATALOGUE_ITEM_ID.bytes + b"ready"
                    ).digest(),
                    publication_request_fingerprint=hashlib.sha256(
                        CATALOGUE_ITEM_ID.bytes + b"publish"
                    ).digest(),
                    actor_user_id=ADMIN_USER_ID,
                ),
                CatalogueMediaItemPublication(
                    id=uuid4(),
                    catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
                    event_number=1,
                    event_type="published",
                    policy_version=ITEM_PUBLICATION_POLICY_VERSION,
                    catalogue_media_id=CREDIT_CATALOGUE_MEDIA_ID,
                    decision_id=credit_decision.id,
                    selection_id=credit_selection.id,
                    content_sha256=checksum,
                    selection_fingerprint=credit_selection_fingerprint,
                    media_review_fingerprint=credit_media.review_fingerprint,
                    canonical_review_fingerprint=credit_media.review_fingerprint,
                    derivative_manifest_fingerprint=_derivative_manifest_fingerprint(
                        credit_derivatives
                    ),
                    item_facts_fingerprint=item_facts_fingerprint(credit_item),
                    readiness_fingerprint=hashlib.sha256(
                        CREDIT_CATALOGUE_ITEM_ID.bytes + b"ready"
                    ).digest(),
                    publication_request_fingerprint=hashlib.sha256(
                        CREDIT_CATALOGUE_ITEM_ID.bytes + b"publish"
                    ).digest(),
                    actor_user_id=ADMIN_USER_ID,
                ),
                CollectionItem(
                    id=PHYSICAL_ITEM_ID,
                    owner_user_id=OWNER_USER_ID,
                    collection_id=OWNER_COLLECTION_ID,
                    catalogue_item_id=CATALOGUE_ITEM_ID,
                    name="My R3B physical model",
                    model_manufacturer="R3B Synthetic Works",
                    model_number="A20",
                    scale="1:43",
                    colour="Terracotta",
                ),
                CollectionItem(
                    id=CREDIT_PHYSICAL_ITEM_ID,
                    owner_user_id=OWNER_USER_ID,
                    collection_id=OWNER_COLLECTION_ID,
                    catalogue_item_id=CREDIT_CATALOGUE_ITEM_ID,
                    name="My credited R3B model",
                    model_manufacturer="R3B Synthetic Works",
                    model_number="A21",
                    scale="1:43",
                    colour="Ivory",
                ),
            ]
        )

    print(
        json.dumps(
            {
                "ordinary_owner": OWNER_EMAIL,
                "owner_user_id": str(OWNER_USER_ID),
                "physical_item_id": str(PHYSICAL_ITEM_ID),
                "catalogue_item_id": str(CATALOGUE_ITEM_ID),
                "catalogue_media_id": str(CATALOGUE_MEDIA_ID),
                "credit_physical_item_id": str(CREDIT_PHYSICAL_ITEM_ID),
                "credit_catalogue_item_id": str(CREDIT_CATALOGUE_ITEM_ID),
                "credit_catalogue_media_id": str(CREDIT_CATALOGUE_MEDIA_ID),
                "catalogue_objects": sorted(
                    (*CATALOGUE_KEYS.values(), *CREDIT_CATALOGUE_KEYS.values())
                ),
            },
            indent=2,
        )
    )


async def _verify(database: Database, storage: ObjectStorage) -> None:
    async with database.sessions() as session:
        item = await session.get(CollectionItem, PHYSICAL_ITEM_ID)
        assert item is not None and item.owner_user_id == OWNER_USER_ID
        credit_item = await session.get(CollectionItem, CREDIT_PHYSICAL_ITEM_ID)
        assert credit_item is not None and credit_item.owner_user_id == OWNER_USER_ID
        ordinary_media = await session.get(CatalogueMedia, CATALOGUE_MEDIA_ID)
        credit_media = await session.get(CatalogueMedia, CREDIT_CATALOGUE_MEDIA_ID)
        assert ordinary_media is not None and ordinary_media.attribution_required is False
        assert ordinary_media.public_attribution is None
        assert credit_media is not None and credit_media.attribution_required is True
        assert credit_media.public_attribution == "Artwork © R3B Named Artist"
        private_rows = list(
            await session.scalars(
                select(Media).where(
                    Media.collection_item_id == PHYSICAL_ITEM_ID,
                    Media.owner_user_id == OWNER_USER_ID,
                )
            )
        )
        publication_ids = set(
            await session.scalars(
                select(CatalogueMediaItemPublication.catalogue_item_id).where(
                    CatalogueMediaItemPublication.catalogue_item_id.in_(
                        (CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID)
                    )
                )
            )
        )
        assert publication_ids == {CATALOGUE_ITEM_ID, CREDIT_CATALOGUE_ITEM_ID}
    for key in (*CATALOGUE_KEYS.values(), *CREDIT_CATALOGUE_KEYS.values()):
        assert (await storage.head(key=key)).byte_size > 0
    print(
        json.dumps(
            {
                "physical_item_present": True,
                "credit_physical_item_present": True,
                "private_media_rows": len(private_rows),
                "active_private_media_rows": sum(row.deleted_at is None for row in private_rows),
                "failed_private_media_rows": sum(
                    row.processing_status == "failed" for row in private_rows
                ),
                "catalogue_publications_present": len(publication_ids),
            },
            indent=2,
        )
    )


async def _run(action: str) -> None:
    database = Database(_isolated_database_url())
    storage = build_object_storage(Settings())
    try:
        if action == "seed":
            await _seed(database, storage)
        elif action == "verify":
            await _verify(database, storage)
        else:
            print(json.dumps(await _cleanup(database, storage), indent=2))
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seed", "verify", "cleanup"))
    args = parser.parse_args(argv)
    try:
        asyncio.run(_run(args.action))
    except FixtureCleanupIncomplete as exc:
        print(
            json.dumps(
                {
                    "error": "fixture_cleanup_incomplete",
                    **exc.summary,
                    "retry_object_keys": list(exc.retry_object_keys),
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
