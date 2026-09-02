"""P3.6 shared Catalogue-media lifecycle, privacy, and merge coverage."""

from collections.abc import AsyncIterator
from datetime import timedelta
from io import BytesIO
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_private_media import MemoryStorage, _register_login

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    delete_catalogue_media_objects,
    expire_catalogue_media_upload,
    process_catalogue_media,
)
from scale_model_collection.catalogue_merges import (
    CatalogueMergeError,
    build_merge_preview,
    execute_catalogue_merge,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    Media,
    User,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def catalogue_media_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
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
        worker_id="catalogue-media-worker",
        worker_lease_seconds=10,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as collector,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer,
    ):
        yield collector, reviewer, database, settings, storage
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    await database.dispose()


def _jpeg(colour: str = "orange") -> bytes:
    image = Image.new("RGB", (120, 80), colour)
    exif = Image.Exif()
    exif[270] = "private camera metadata"
    output = BytesIO()
    image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


async def _authenticate(
    context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> tuple[dict[str, str], dict[str, str], UUID, UUID]:
    collector, reviewer, database, settings, _storage = context
    collector_headers = await _register_login(
        collector, database, settings, "catalogue-media-collector@example.com"
    )
    reviewer_headers = await _register_login(
        reviewer, database, settings, "catalogue-media-reviewer@example.com"
    )
    async with database.sessions.begin() as session:
        users = {
            user.email: user
            for user in await session.scalars(
                select(User).where(
                    User.email.in_(
                        [
                            "catalogue-media-collector@example.com",
                            "catalogue-media-reviewer@example.com",
                        ]
                    )
                )
            )
        }
        reviewer_user = users["catalogue-media-reviewer@example.com"]
        reviewer_user.is_catalogue_reviewer = True
        return (
            collector_headers,
            reviewer_headers,
            users["catalogue-media-collector@example.com"].id,
            reviewer_user.id,
        )


async def _catalogue_item(database: Database, name: str = "Shared model") -> UUID:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Shared maker")
        item = await mutation.create_item(manufacturer_id=manufacturer.id, name=name)
        return item.id


async def _submit(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    headers: dict[str, str],
    item_id: UUID,
    body: bytes,
    *,
    rights: dict[str, object] | None = None,
) -> dict[str, object]:
    intent = await client.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=headers,
        json={"filename": "owned-source.jpg", "media_type": "image/jpeg", "view_type": "front"},
    )
    assert intent.status_code == 201, intent.text
    payload = intent.json()
    media_id = payload["submission"]["id"]
    key = payload["upload"]["fields"]["key"]
    assert key.startswith("catalogue-media/quarantine/")
    storage.objects[key] = body
    declaration = rights or {"rights_basis": "own_work", "rights_confirmed": True}
    finalized = await client.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=headers,
        json=declaration,
    )
    assert finalized.status_code == 200, finalized.text
    assert finalized.json()["status"] == "quarantined"
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=UUID(media_id),
        submitter_user_id=await _submitter_id(database, UUID(media_id)),
    )
    assert result.startswith("catalogue-media-")
    response = await client.get(f"/api/v1/catalogue/media/submissions/{media_id}")
    assert response.status_code == 200
    return response.json()


async def _submitter_id(database: Database, media_id: UUID) -> UUID:
    async with database.sessions() as session:
        value = await session.scalar(
            select(CatalogueMedia.submitter_user_id).where(CatalogueMedia.id == media_id)
        )
        assert value is not None
        return value


async def _approve_primary(
    reviewer: AsyncClient,
    reviewer_headers: dict[str, str],
    media: dict[str, object],
) -> None:
    media_id = str(media["id"])
    fingerprint = str(media["review_fingerprint"])
    approved = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=reviewer_headers,
        json={"review_fingerprint": fingerprint, "reason": "Useful rights-complete image"},
    )
    assert approved.status_code == 200, approved.text
    primary = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/primary",
        headers=reviewer_headers,
        json={},
    )
    assert primary.status_code == 200 and primary.json()["is_primary"] is True


@pytest.mark.integration
async def test_shared_catalogue_media_requires_rights_review_and_stays_private_domain(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "photo.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201
    media_id = intent.json()["submission"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg()
    unconfirmed = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={"rights_basis": "own_work", "rights_confirmed": False},
    )
    assert unconfirmed.status_code == 422
    finalized = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={
            "rights_basis": "own_work",
            "rights_confirmed": True,
            "caption": "Factory execution",
        },
    )
    assert finalized.status_code == 200
    repeat = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={
            "rights_basis": "own_work",
            "rights_confirmed": True,
            "caption": "Factory execution",
        },
    )
    assert repeat.status_code == 200
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "process_catalogue_media")
            )
        ) == 1
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=UUID(media_id),
        submitter_user_id=await _submitter_id(database, UUID(media_id)),
    )
    assert result == "catalogue-media-pending-review"

    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    normal_review = await collector.get("/api/v1/catalogue/review/media/queue")
    assert normal_review.status_code == 403
    async with database.sessions.begin() as session:
        submitter = await session.get(User, collector_id)
        assert submitter is not None
        submitter.is_catalogue_reviewer = True
    self_review = await collector.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=collector_headers,
        json={
            "review_fingerprint": "0" * 64,
            "reason": "A submitter cannot review their own image",
        },
    )
    assert self_review.status_code == 409
    queue = await reviewer.get("/api/v1/catalogue/review/media/queue")
    assert queue.status_code == 200 and queue.json()["total"] == 1
    pending = queue.json()["items"][0]
    assert pending["rights_basis"] == "own_work"
    assert pending["rights_declaration_version"] == "catalogue-media-rights-v1"
    assert pending["submitter_email"] == "catalogue-media-collector@example.com"
    assert "storage_key" not in str(pending)
    stale = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=reviewer_headers,
        json={"review_fingerprint": "0" * 64, "reason": "Stale review attempt"},
    )
    assert stale.status_code == 409
    other_user_detail = await reviewer.get(
        f"/api/v1/catalogue/media/submissions/{media_id}", headers=reviewer_headers
    )
    assert other_user_detail.status_code == 404
    await _approve_primary(reviewer, reviewer_headers, pending)

    catalogue = await collector.get(f"/api/v1/catalogue/items/{item_id}")
    assert catalogue.status_code == 200
    primary = catalogue.json()["primary_image"]
    assert primary["media_id"] == media_id
    assert "storage_key" not in primary
    gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert len(gallery.json()["items"]) == 1
    hidden = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/hide",
        headers=reviewer_headers,
        json={"reason": "Temporary rights review"},
    )
    assert hidden.status_code == 200 and hidden.json()["status"] == "hidden"
    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    restored = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/unhide",
        headers=reviewer_headers,
        json={},
    )
    assert restored.status_code == 200 and restored.json()["is_primary"] is False
    with Image.open(
        BytesIO(
            next(
                body
                for key, body in storage.objects.items()
                if key.startswith("catalogue-media/derivatives/") and key.endswith("detail.webp")
            )
        )
    ) as derivative:
        assert not derivative.getexif()
    async with database.sessions() as session:
        assert int(await session.scalar(select(func.count()).select_from(Media)) or 0) == 0
        actions = set(
            await session.scalars(
                select(AuditEvent.action).where(AuditEvent.resource_id == UUID(media_id))
            )
        )
        assert {
            "catalogue_media.upload_intent_created",
            "catalogue_media.submitted",
            "catalogue_media.approved",
            "catalogue_media.primary_changed",
            "catalogue_media.hidden",
            "catalogue_media.unhidden",
        } <= actions


@pytest.mark.integration
async def test_failed_content_and_expiry_cleanup_remain_unpublished_and_namespaced(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, settings, storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    corrupt_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "not-an-image.jpg", "media_type": "image/jpeg"},
    )
    corrupt_id = UUID(corrupt_intent.json()["submission"]["id"])
    corrupt_key = corrupt_intent.json()["upload"]["fields"]["key"]
    storage.objects[corrupt_key] = b"not an image"
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{corrupt_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=corrupt_id,
        submitter_user_id=collector_id,
    )
    assert result.startswith("rejected:")
    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []

    expiring = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "expired.jpg", "media_type": "image/jpeg"},
    )
    expiring_id = UUID(expiring.json()["submission"]["id"])
    expiring_key = expiring.json()["upload"]["fields"]["key"]
    storage.objects[expiring_key] = _jpeg("black")
    storage.objects["originals/private-photo"] = b"private"
    expired_at = utcnow() - timedelta(minutes=1)
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, expiring_id, with_for_update=True)
        assert row is not None
        row.upload_expires_at = expired_at
    assert (
        await expire_catalogue_media_upload(
            database.sessions,
            storage,
            media_id=expiring_id,
            submitter_user_id=collector_id,
            expected_expiry=expired_at,
        )
        == "catalogue-media-upload-expired"
    )
    assert expiring_key not in storage.objects
    assert storage.objects["originals/private-photo"] == b"private"


@pytest.mark.integration
async def test_expiry_defers_while_processing_job_is_recoverable(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, _settings, storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "recoverable.jpg", "media_type": "image/jpeg"},
    )
    media_id = UUID(intent.json()["submission"]["id"])
    key = intent.json()["upload"]["fields"]["key"]
    storage.objects[key] = _jpeg("white")
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{media_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    expired_at = utcnow() - timedelta(minutes=1)
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id, with_for_update=True)
        assert row is not None
        row.upload_expires_at = expired_at
    with pytest.raises(CatalogueMediaError, match="CATALOGUE_MEDIA_PROCESSING_RECOVERABLE"):
        await expire_catalogue_media_upload(
            database.sessions,
            storage,
            media_id=media_id,
            submitter_user_id=collector_id,
            expected_expiry=expired_at,
        )
    assert key in storage.objects


@pytest.mark.integration
async def test_rights_validation_exact_duplicate_and_withdrawal(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    source = _jpeg("blue")
    first = await _submit(
        collector, database, settings, storage, collector_headers, item_id, source
    )
    await _approve_primary(reviewer, reviewer_headers, first)
    duplicate = await _submit(
        collector, database, settings, storage, collector_headers, item_id, source
    )
    assert duplicate["status"] == "duplicate"
    assert duplicate["duplicate_of_id"] == first["id"]
    blocked = await reviewer.post(
        f"/api/v1/catalogue/review/media/{duplicate['id']}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": duplicate["review_fingerprint"],
            "reason": "Review exact duplicate",
        },
    )
    assert blocked.status_code == 409
    rejected = await reviewer.post(
        f"/api/v1/catalogue/review/media/{duplicate['id']}/reject",
        headers=reviewer_headers,
        json={
            "review_fingerprint": duplicate["review_fingerprint"],
            "reason": "Exact byte duplicate",
        },
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
    async with database.sessions() as session:
        first_keys = set(
            await session.scalars(
                select(CatalogueMediaDerivative.storage_key).where(
                    CatalogueMediaDerivative.catalogue_media_id == UUID(str(first["id"]))
                )
            )
        )
        duplicate_keys = set(
            await session.scalars(
                select(CatalogueMediaDerivative.storage_key).where(
                    CatalogueMediaDerivative.catalogue_media_id == UUID(str(duplicate["id"]))
                )
            )
        )
    assert first_keys and duplicate_keys and first_keys.isdisjoint(duplicate_keys)
    assert (
        await delete_catalogue_media_objects(
            database.sessions,
            storage,
            media_id=UUID(str(duplicate["id"])),
            submitter_user_id=await _submitter_id(database, UUID(str(duplicate["id"]))),
        )
        == "catalogue-media-objects-deleted"
    )
    assert all(key in storage.objects for key in first_keys)
    assert all(key not in storage.objects for key in duplicate_keys)
    assert (
        await delete_catalogue_media_objects(
            database.sessions,
            storage,
            media_id=UUID(str(duplicate["id"])),
            submitter_user_id=await _submitter_id(database, UUID(str(duplicate["id"]))),
        )
        == "catalogue-media-objects-already-deleted"
    )

    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "licensed.jpg", "media_type": "image/jpeg"},
    )
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg("green")
    invalid_licence = await collector.post(
        f"/api/v1/catalogue/media/{intent.json()['submission']['id']}/finalize",
        headers=collector_headers,
        json={"rights_basis": "licensed", "rights_confirmed": True},
    )
    assert invalid_licence.status_code == 422
    withdrawn = await collector.post(
        f"/api/v1/catalogue/media/submissions/{intent.json()['submission']['id']}/withdraw",
        headers=collector_headers,
        json={},
    )
    assert withdrawn.status_code == 200 and withdrawn.json()["status"] == "withdrawn"
    gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert [row["id"] for row in gallery.json()["items"]] == [first["id"]]


@pytest.mark.integration
async def test_catalogue_merge_rewires_media_preserves_primary_and_detects_staleness(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    survivor_id = await _catalogue_item(database, "Merge media model")
    async with database.sessions.begin() as session:
        manufacturer_id = await session.scalar(
            select(CatalogueItem.manufacturer_id).where(CatalogueItem.id == survivor_id)
        )
        mutation = CatalogueMutationService(session)
        duplicate = await mutation.create_item(
            manufacturer_id=manufacturer_id, name="Merge media model"
        )
        duplicate_id = duplicate.id
    survivor_media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        survivor_id,
        _jpeg("red"),
    )
    duplicate_media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        duplicate_id,
        _jpeg("yellow"),
    )
    await _approve_primary(reviewer, reviewer_headers, survivor_media)
    await _approve_primary(reviewer, reviewer_headers, duplicate_media)
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.affected["catalogue_media"] == 1
        assert preview.affected["catalogue_media_approved"] == 1
        stale_fingerprint = preview.preview_sha256
    new_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{duplicate_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "pending.jpg", "media_type": "image/jpeg"},
    )
    assert new_intent.status_code == 201
    pending_id = UUID(new_intent.json()["submission"]["id"])
    storage.objects[new_intent.json()["upload"]["fields"]["key"]] = _jpeg("green")
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{pending_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    assert (
        await process_catalogue_media(
            database.sessions,
            storage,
            settings,
            media_id=pending_id,
            submitter_user_id=await _submitter_id(database, pending_id),
        )
        == "catalogue-media-pending-review"
    )
    pending_before_merge = await collector.get(f"/api/v1/catalogue/media/submissions/{pending_id}")
    old_pending_fingerprint = pending_before_merge.json()["review_fingerprint"]
    async with database.sessions.begin() as session:
        with pytest.raises(CatalogueMergeError, match="CATALOGUE_MERGE_PREVIEW_STALE"):
            await execute_catalogue_merge(
                session,
                survivor_item_id=survivor_id,
                duplicate_item_id=duplicate_id,
                reviewer_user_id=reviewer_id,
                reason="Same reviewed identity",
                expected_preview_sha256=stale_fingerprint,
            )
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        result = await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=reviewer_id,
            reason="Same reviewed identity",
            expected_preview_sha256=preview.preview_sha256,
        )
        assert result.canonical_survivor_id == survivor_id
    async with database.sessions() as session:
        rows = list(
            await session.scalars(
                select(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == survivor_id)
                .order_by(CatalogueMedia.created_at)
            )
        )
        assert len(rows) == 3
        assert sum(row.is_primary for row in rows) == 1
        assert next(row for row in rows if row.id == UUID(survivor_media["id"])).is_primary
        pending = next(row for row in rows if row.id == pending_id)
        assert pending.processing_status == "pending_review"
        assert pending.original_target_catalogue_item_id == duplicate_id
        assert pending.review_fingerprint is not None
        assert pending.review_fingerprint.hex() != old_pending_fingerprint
    old_gallery = await collector.get(f"/api/v1/catalogue/media/items/{duplicate_id}/gallery")
    assert old_gallery.status_code == 200
    assert old_gallery.json()["canonical_catalogue_item_id"] == str(survivor_id)
    assert old_gallery.json()["merged_from_id"] == str(duplicate_id)
    stale_review = await reviewer.post(
        f"/api/v1/catalogue/review/media/{pending_id}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": old_pending_fingerprint,
            "reason": "Pre-merge review must be stale",
        },
    )
    assert stale_review.status_code == 409
    old_id_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{duplicate_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "resolved.jpg", "media_type": "image/jpeg"},
    )
    assert old_id_intent.status_code == 201
    resolved = old_id_intent.json()["submission"]
    assert resolved["target"]["id"] == str(survivor_id)
    assert resolved["target"]["merged_from_id"] == str(duplicate_id)
    assert resolved["original_target_catalogue_item_id"] == str(duplicate_id)


@pytest.mark.integration
async def test_merge_exact_checksum_collision_retains_both_rights_records(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    survivor_id = await _catalogue_item(database, "Collision model")
    async with database.sessions.begin() as session:
        manufacturer_id = await session.scalar(
            select(CatalogueItem.manufacturer_id).where(CatalogueItem.id == survivor_id)
        )
        duplicate = await CatalogueMutationService(session).create_item(
            manufacturer_id=manufacturer_id, name="Collision model"
        )
        duplicate_id = duplicate.id
    source = _jpeg("purple")
    first = await _submit(
        collector, database, settings, storage, collector_headers, survivor_id, source
    )
    second = await _submit(
        collector, database, settings, storage, collector_headers, duplicate_id, source
    )
    await _approve_primary(reviewer, reviewer_headers, first)
    await _approve_primary(reviewer, reviewer_headers, second)
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.affected["catalogue_media_exact_collisions"] == 1
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=reviewer_id,
            reason="Same model and image evidence",
            expected_preview_sha256=preview.preview_sha256,
        )
    async with database.sessions() as session:
        rows = list(
            await session.scalars(
                select(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == survivor_id)
                .order_by(CatalogueMedia.created_at)
            )
        )
        assert len(rows) == 2
        assert rows[0].processing_status == "approved"
        assert rows[1].processing_status == "duplicate"
        assert rows[1].duplicate_of_id == rows[0].id
        assert rows[0].rights_basis == rows[1].rights_basis == "own_work"
        assert (
            int(
                await session.scalar(select(func.count()).select_from(CatalogueMediaDerivative))
                or 0
            )
            == 6
        )
