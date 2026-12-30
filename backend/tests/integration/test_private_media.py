"""Real-PostgreSQL Phase 4 media workflow, concurrency, and storage contracts."""

import asyncio
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.removal_commands import RemovalPurpose, remove_item, restore_payload

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailCommand
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.media_processing import process_image
from scale_model_collection.models import (
    BackgroundJob,
    CollectionItem,
    Media,
    MediaDerivative,
    WishlistItem,
)
from scale_model_collection.security import decrypt_job_payload, utcnow
from scale_model_collection.storage import (
    ObjectMetadata,
    ReadGrant,
    S3ObjectStorage,
    StorageError,
    StorageNotFound,
    UploadGrant,
)

ORIGIN = "http://testserver"
TABLES = (
    "auth_rate_limits, audit_events, background_jobs, password_reset_tokens, "
    "email_verification_tokens, sessions, media_derivatives, media, custom_events, "
    "dispositions, valuations, item_characteristic_values, packaging_records, acquisitions, "
    "collection_items, characteristic_definitions, collection_categories, collections, users"
)


class MemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.upload_keys: list[str] = []

    async def ensure_bucket(self, *, allowed_origin: str) -> None:
        return None

    async def create_upload_grant(
        self, *, key: str, max_bytes: int, expires_seconds: int
    ) -> UploadGrant:
        self.upload_keys.append(key)
        return UploadGrant(
            url="https://storage.test/upload",
            fields={"key": key, "policy": "test-only"},
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds),
        )

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
        if key not in self.objects:
            raise StorageNotFound("missing")
        return ReadGrant(
            url=f"https://storage.test/read/{key}?signature=short-lived",
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds),
        )

    async def head(self, *, key: str) -> ObjectMetadata:
        if key not in self.objects:
            raise StorageNotFound("missing")
        return ObjectMetadata(byte_size=len(self.objects[key]), content_type=None)

    async def get(self, *, key: str) -> bytes:
        if key not in self.objects:
            raise StorageNotFound("missing")
        return self.objects[key]

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        self.objects[key] = body

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        self.objects[key] = await asyncio.to_thread(path.read_bytes)

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        if source_key not in self.objects:
            raise StorageNotFound("missing")
        self.objects[destination_key] = self.objects[source_key]

    async def delete(self, *, key: str) -> None:
        self.objects.pop(key, None)


class FailOnceMemoryStorage(MemoryStorage):
    def __init__(self) -> None:
        super().__init__()
        self.fail_next_delete = True

    async def delete(self, *, key: str) -> None:
        if self.fail_next_delete and key.startswith("originals/"):
            self.fail_next_delete = False
            raise StorageError("simulated retryable storage failure")
        await super().delete(key=key)


class FailDerivativeOnceStorage(MemoryStorage):
    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        if not self.failed and key.endswith("/gallery.webp"):
            self.failed = True
            raise StorageError("simulated partial derivative write")
        await super().put(key=key, body=body, content_type=content_type)


class MutatingQuarantineStorage(MemoryStorage):
    def __init__(self, replacement: bytes) -> None:
        super().__init__()
        self.replacement = replacement
        self.mutated = False

    async def get(self, *, key: str) -> bytes:
        body = await super().get(key=key)
        if key.startswith("quarantine/"):
            self.objects[key] = self.replacement
            self.mutated = True
        return body


class NullEmail:
    async def send_verification_email(self, command: EmailCommand) -> str:
        return f"verification:{command.intent_id}"

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return f"reset:{command.intent_id}"


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def media_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings, MemoryStorage]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="phase4-worker",
        worker_lease_seconds=10,
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings, storage
    await database.dispose()


async def _headers(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


async def _register_login(
    client: AsyncClient, database: Database, settings: Settings, email: str
) -> dict[str, str]:
    headers = await _headers(client)
    assert (
        await client.post(
            "/api/v1/auth/register",
            headers=headers,
            json={
                "email": email,
                "password": "a secure password for phase four",
                "preferred_locale": "en",
                "preferred_currency": "EUR",
                "terms_version": "2026-11-17",
                "accept_terms": True,
                "privacy_policy_version": "2026-11-17",
                "acknowledge_privacy_policy": True,
            },
        )
    ).status_code == 202
    async with database.sessions() as session:
        job = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.kind == "send_verification_email")
                    .order_by(BackgroundJob.created_at.desc())
                )
            )
            .scalars()
            .first()
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
    token = parse_qs(urlparse(str(payload["link"])).query)["token"][0]
    assert (
        await client.post("/api/v1/auth/verify-email", headers=headers, json={"token": token})
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": email, "password": "a secure password for phase four"},
        )
    ).status_code == 200
    return await _headers(client)


async def _create_item(
    client: AsyncClient, headers: dict[str, str], name: str = "Photo item"
) -> str:
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items", headers=headers, json={"name": name}
    )
    assert response.status_code == 201
    return str(response.json()["id"])


def _jpeg(colour: str = "orange") -> bytes:
    image = Image.new("RGB", (120, 80), colour)
    exif = Image.Exif()
    exif[270] = "private original metadata"
    output = BytesIO()
    image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


def _heic() -> bytes:
    image = Image.new("RGB", (120, 80), "navy")
    output = BytesIO()
    image.save(output, format="HEIF")
    return output.getvalue()


def _png() -> bytes:
    output = BytesIO()
    Image.new("RGB", (120, 80), "red").save(output, format="PNG")
    return output.getvalue()


async def _run_until_media_ready(
    database: Database, settings: Settings, storage: MemoryStorage, media_id: str
) -> None:
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    # Catalogue fixtures also queue mail and publication jobs. Wait for this
    # specific upload, not a fixed number of unrelated worker turns.
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 10
    while True:
        worked = await worker.run_once()
        async with database.sessions() as session:
            state = await session.scalar(
                select(Media.processing_status).where(Media.id == media_id)
            )
        if state == "ready":
            return
        if state not in {"quarantined", "processing"} or loop.time() >= deadline:
            raise AssertionError(f"media did not become ready (status={state!r})")
        if not worked:
            await asyncio.sleep(0.05)


async def _upload_ready(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    headers: dict[str, str],
    item_id: str,
    filename: str,
) -> str:
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": filename, "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201, intent.text
    media_id = str(intent.json()["media"]["id"])
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg()
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    ).status_code == 200
    await _run_until_media_ready(database, settings, storage, media_id)
    return media_id


async def _expire_media_row(database: Database, media_id: str) -> tuple[UUID, datetime, str]:
    expired_at = datetime.now(UTC) - timedelta(seconds=1)
    async with database.sessions.begin() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        row.upload_expires_at = expired_at
        return row.owner_user_id, expired_at, row.quarantine_storage_key


@pytest.mark.integration
async def test_private_upload_processing_gallery_tenant_and_delete(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "media-owner@example.com")
    item_id = await _create_item(client, headers)
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "phone-photo.jpg", "media_type": "image/jpeg", "photo_type": "front"},
    )
    assert intent.status_code == 201, intent.text
    media_id = intent.json()["media"]["id"]
    ledger_path = "/api/v1/search/shelf/history"
    pending = await client.get(ledger_path)
    assert pending.json()[0]["pending_photos"] is True
    assert "phone-photo.jpg" not in pending.text
    original = _jpeg()
    storage.objects[storage.upload_keys[-1]] = original
    first_finalize = await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    second_finalize = await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    assert first_finalize.json()["processing_status"] == "quarantined"
    assert second_finalize.status_code == 200
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "process_media")
            )
        ) == 1

    await _run_until_media_ready(database, settings, storage, media_id)
    gallery = (await client.get(f"/api/v1/items/{item_id}/media")).json()
    assert len(gallery) == 1
    assert gallery[0]["processing_status"] == "ready"
    assert (await client.get(ledger_path)).json()[0]["pending_photos"] is False
    assert gallery[0]["is_primary"] is True
    assert {row["kind"] for row in gallery[0]["derivatives"]} == {
        "thumbnail",
        "gallery",
        "detail",
    }
    original_keys = [key for key in storage.objects if key.startswith("originals/")]
    assert len(original_keys) == 1 and storage.objects[original_keys[0]] == original
    with Image.open(
        BytesIO(next(body for key, body in storage.objects.items() if "thumbnail" in key))
    ) as derivative:
        assert not derivative.getexif()

    grant = await client.get(f"/api/v1/media/{media_id}/read-grant?kind=detail")
    assert grant.status_code == 200 and "signature=short-lived" in grant.json()["url"]
    assert (
        await client.patch(
            f"/api/v1/media/{media_id}/type",
            headers=headers,
            json={"photo_type": "marking"},
        )
    ).json()["photo_type"] == "marking"

    second_media_id = await _upload_ready(
        client, database, settings, storage, headers, item_id, "second.jpg"
    )
    assert (await client.post(f"/api/v1/media/{second_media_id}/primary", headers=headers)).json()[
        "is_primary"
    ] is True
    concurrent_primary = await asyncio.gather(
        client.post(f"/api/v1/media/{media_id}/primary", headers=headers),
        client.post(f"/api/v1/media/{second_media_id}/primary", headers=headers),
    )
    assert [response.status_code for response in concurrent_primary] == [200, 200]
    assert (
        sum(
            row["is_primary"] for row in (await client.get(f"/api/v1/items/{item_id}/media")).json()
        )
        == 1
    )
    reordered = await client.post(
        f"/api/v1/items/{item_id}/media/reorder",
        headers=headers,
        json={"media_ids": [second_media_id, media_id]},
    )
    assert [row["id"] for row in reordered.json()] == [second_media_id, media_id]
    assert (
        await client.delete(f"/api/v1/media/{second_media_id}", headers=headers)
    ).status_code == 204
    promoted = (await client.get(f"/api/v1/items/{item_id}/media")).json()
    assert len(promoted) == 1 and promoted[0]["id"] == media_id
    assert promoted[0]["is_primary"] is True

    client.cookies.clear()
    foreign_headers = await _register_login(
        client, database, settings, "other-media-owner@example.com"
    )
    assert (await client.get(f"/api/v1/items/{item_id}/media")).status_code == 404
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/media/upload-intent",
            headers=foreign_headers,
            json={"filename": "forbidden.jpg", "media_type": "image/jpeg"},
        )
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=foreign_headers)
    ).status_code == 404
    assert (await client.get(f"/api/v1/media/{media_id}/read-grant")).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/media/{media_id}/frame", headers=foreign_headers, json={"x": 0, "y": 100}
        )
    ).status_code == 404
    assert (
        await client.post(f"/api/v1/media/{media_id}/primary", headers=foreign_headers)
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/media/reorder",
            headers=foreign_headers,
            json={"media_ids": [media_id]},
        )
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/media/{media_id}/type",
            headers=foreign_headers,
            json={"photo_type": "side"},
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/media/{media_id}", headers=foreign_headers)
    ).status_code == 404

    client.cookies.clear()
    headers = await _headers(client)
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={
                "email": "media-owner@example.com",
                "password": "a secure password for phase four",
            },
        )
    ).status_code == 200
    headers = await _headers(client)
    assert (await client.delete(f"/api/v1/media/{media_id}", headers=headers)).status_code == 204
    assert (await client.delete(f"/api/v1/media/{media_id}", headers=headers)).status_code == 204
    assert (await client.get(f"/api/v1/items/{item_id}/media")).json() == []
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    for _ in range(4):
        await worker.run_once()
    assert not any(
        f"/{media_id}/" in key or f"/{second_media_id}/" in key for key in storage.objects
    )


@pytest.mark.integration
async def test_retained_original_uses_exact_validated_bytes_when_quarantine_changes(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "mutable-media@example.com")
    item_id = await _create_item(client, headers, "Mutable quarantine item")
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "validated.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201
    media_id = str(intent.json()["media"]["id"])
    quarantine_key = str(intent.json()["upload"]["fields"]["key"])
    validated_bytes = _jpeg("orange")
    replacement_bytes = _jpeg("blue")
    storage.objects[quarantine_key] = validated_bytes
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    ).status_code == 200
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        owner_user_id = row.owner_user_id

    mutating_storage = MutatingQuarantineStorage(replacement_bytes)
    mutating_storage.objects = storage.objects
    worker = Worker(database.sessions, settings, NullEmail(), mutating_storage)
    result = await worker._process_media(  # noqa: SLF001 - adversarial handler contract test
        {"media_id": media_id, "owner_user_id": str(owner_user_id)}
    )
    assert result == "media-ready"
    assert mutating_storage.mutated is True
    original_key = f"originals/{owner_user_id}/{media_id}/original"
    assert mutating_storage.objects[original_key] == validated_bytes
    assert mutating_storage.objects[original_key] != replacement_bytes
    expected = process_image(validated_bytes, "image/jpeg", settings)
    for derivative in expected.derivatives:
        key = f"derivatives/{owner_user_id}/{media_id}/v1/{derivative.kind}.webp"
        assert mutating_storage.objects[key] == derivative.body
    assert quarantine_key not in mutating_storage.objects
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None and row.processing_status == "ready"
        derivatives = list(
            (
                await session.execute(
                    select(MediaDerivative).where(MediaDerivative.media_id == UUID(media_id))
                )
            )
            .scalars()
            .all()
        )
        assert {derivative.kind for derivative in derivatives} == {
            "thumbnail",
            "gallery",
            "detail",
        }


@pytest.mark.integration
async def test_expiry_removes_late_quarantine_but_preserves_ready_media(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "ready-expiry@example.com")
    item_id = await _create_item(client, headers, "Ready late-upload item")
    media_id = await _upload_ready(
        client, database, settings, storage, headers, item_id, "ready.jpg"
    )
    owner_user_id, expired_at, quarantine_key = await _expire_media_row(database, media_id)
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None and row.original_storage_key is not None
        original_key = row.original_storage_key
        state_before = (row.processing_status, row.is_primary, row.sort_order, row.photo_type)
        derivative_keys = list(
            (
                await session.execute(
                    select(MediaDerivative.storage_key).where(
                        MediaDerivative.media_id == UUID(media_id)
                    )
                )
            ).scalars()
        )
    retained_before = {key: storage.objects[key] for key in (original_key, *derivative_keys)}
    storage.objects[quarantine_key] = b"late ready upload"
    payload = {
        "media_id": media_id,
        "owner_user_id": str(owner_user_id),
        "upload_expires_at": expired_at.isoformat(),
    }
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    assert await worker._expire_media_upload(payload) == "media-upload-settled"  # noqa: SLF001
    assert await worker._expire_media_upload(payload) == "media-upload-settled"  # noqa: SLF001
    assert quarantine_key not in storage.objects
    assert {key: storage.objects[key] for key in retained_before} == retained_before
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        assert (
            row.processing_status,
            row.is_primary,
            row.sort_order,
            row.photo_type,
        ) == state_before


@pytest.mark.integration
async def test_expiry_removes_late_quarantine_without_reprocessing_failed_media(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "failed-expiry@example.com")
    item_id = await _create_item(client, headers, "Failed late-upload item")
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "broken.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201
    media_id = str(intent.json()["media"]["id"])
    quarantine_key = str(intent.json()["upload"]["fields"]["key"])
    storage.objects[quarantine_key] = b"not a jpeg"
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    ).status_code == 200
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        owner_user_id = row.owner_user_id
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    assert (
        await worker._process_media(  # noqa: SLF001 - handler contract test
            {"media_id": media_id, "owner_user_id": str(owner_user_id)}
        )
        == "rejected:MEDIA_CORRUPT"
    )
    owner_user_id, expired_at, quarantine_key = await _expire_media_row(database, media_id)
    storage.objects[quarantine_key] = b"late failed upload"
    payload = {
        "media_id": media_id,
        "owner_user_id": str(owner_user_id),
        "upload_expires_at": expired_at.isoformat(),
    }
    async with database.sessions() as session:
        process_job_count = await session.scalar(
            select(func.count())
            .select_from(BackgroundJob)
            .where(BackgroundJob.idempotency_key == f"media-process:{media_id}")
        )
    assert await worker._expire_media_upload(payload) == "media-upload-settled"  # noqa: SLF001
    assert await worker._expire_media_upload(payload) == "media-upload-settled"  # noqa: SLF001
    assert quarantine_key not in storage.objects
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        assert row.processing_status == "failed"
        assert row.error_code == "MEDIA_CORRUPT"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.idempotency_key == f"media-process:{media_id}")
            )
            == process_job_count
        )


@pytest.mark.integration
async def test_expiry_removes_late_quarantine_before_deleted_media_cleanup(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "deleted-expiry@example.com")
    item_id = await _create_item(client, headers, "Deleted late-upload item")
    media_id = await _upload_ready(
        client, database, settings, storage, headers, item_id, "deleted.jpg"
    )
    assert (await client.delete(f"/api/v1/media/{media_id}", headers=headers)).status_code == 204
    owner_user_id, expired_at, quarantine_key = await _expire_media_row(database, media_id)
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None and row.deleted_at is not None
        deleted_at = row.deleted_at
        retained_keys = await session.execute(
            select(MediaDerivative.storage_key).where(MediaDerivative.media_id == UUID(media_id))
        )
        artifact_keys = [
            *([row.original_storage_key] if row.original_storage_key is not None else []),
            *retained_keys.scalars(),
        ]
    storage.objects[quarantine_key] = b"late deleted upload"
    payload = {
        "media_id": media_id,
        "owner_user_id": str(owner_user_id),
        "upload_expires_at": expired_at.isoformat(),
    }
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    assert await worker._expire_media_upload(payload) == "media-already-deleted"  # noqa: SLF001
    assert await worker._expire_media_upload(payload) == "media-already-deleted"  # noqa: SLF001
    assert quarantine_key not in storage.objects
    assert all(key in storage.objects for key in artifact_keys)
    assert (
        await worker._delete_media_objects(  # noqa: SLF001 - durable handler contract test
            {
                "media_id": media_id,
                "owner_user_id": str(owner_user_id),
                "deleted_at": deleted_at.isoformat(),
            }
        )
        == "media-objects-deleted"
    )
    assert not any(key in storage.objects for key in artifact_keys)
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None and row.deleted_at == deleted_at
        assert row.objects_deleted_at is not None


@pytest.mark.integration
async def test_photo_quota_is_race_safe_and_invalid_bytes_never_activate(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "quota-owner@example.com")
    item_id = await _create_item(client, headers)

    responses = await asyncio.gather(
        *(
            client.post(
                f"/api/v1/items/{item_id}/media/upload-intent",
                headers=headers,
                json={"filename": f"photo-{index}.png", "media_type": "image/png"},
            )
            for index in range(6)
        )
    )
    assert sorted(response.status_code for response in responses) == [201] * 5 + [409]
    assert settings.media_max_photos_per_item == 10
    denied = next(response for response in responses if response.status_code == 409)
    assert "MEDIA_PHOTO_LIMIT_REACHED" in denied.text

    expiring = next(response for response in responses if response.status_code == 201)
    expiring_id = expiring.json()["media"]["id"]
    async with database.sessions.begin() as session:
        await session.execute(
            update(Media)
            .where(Media.id == expiring_id)
            .values(upload_expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
    expired = await client.post(f"/api/v1/media/{expiring_id}/finalize", headers=headers)
    assert expired.status_code == 410
    async with database.sessions() as session:
        expired_row = await session.get(Media, UUID(expiring_id))
        assert expired_row is not None
        assert expired_row.processing_status == "failed"
        assert expired_row.error_code == "MEDIA_UPLOAD_EXPIRED"
    replacement = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "replacement.png", "media_type": "image/png"},
    )
    assert replacement.status_code == 201

    accepted = next(
        response
        for response in responses
        if response.status_code == 201 and response.json()["media"]["id"] != expiring_id
    )
    media_id = accepted.json()["media"]["id"]
    storage.objects[accepted.json()["upload"]["fields"]["key"]] = b"not a png"
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    ).status_code == 200
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    for _ in range(5):
        await worker.run_once()
    row = next(
        media
        for media in (await client.get(f"/api/v1/items/{item_id}/media")).json()
        if media["id"] == media_id
    )
    assert row["processing_status"] == "failed"
    assert row["error_code"] == "MEDIA_CORRUPT"


@pytest.mark.integration
@pytest.mark.parametrize("purpose", ["mistaken_entry", "terminal_archive"])
async def test_item_recovery_preserves_media_and_final_purge_retries_storage_cleanup(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    purpose: RemovalPurpose,
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(
        client,
        database,
        settings,
        f"purge-owner-{purpose}@example.com",
    )
    item_id = await _create_item(client, headers, "Recoverable photo item")
    media_id = await _upload_ready(
        client, database, settings, storage, headers, item_id, "recoverable.jpg"
    )
    initial_keys = set(storage.objects)
    assert initial_keys

    historical_date = {
        "start": "2026-08-23",
        "end": "2026-08-23",
        "precision": "exact_day",
        "display_text": "23 August 2026",
    }
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    category = await client.post(
        f"/api/v1/collections/{collection_id}/categories",
        headers=headers,
        json={"name": "Purge category", "sort_order": 0},
    )
    definition = await client.post(
        f"/api/v1/collections/{collection_id}/characteristics",
        headers=headers,
        json={"name": "Purge characteristic", "value_type": "text", "sort_order": 0},
    )
    assert category.status_code == definition.status_code == 201
    assert (
        await client.patch(
            f"/api/v1/items/{item_id}",
            headers=headers,
            json={"category_id": category.json()["id"]},
        )
    ).status_code == 200
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/characteristics",
            headers=headers,
            json={
                "values": [
                    {"definition_id": definition.json()["id"], "value": "Unicode — значение"}
                ]
            },
        )
    ).status_code == 200
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/acquisition",
            headers=headers,
            json={
                "acquisition_type": "purchase",
                "date": historical_date,
                "price": "12.3400",
                "currency": "EUR",
                "notes": "Private acquisition — preserve until purge",
            },
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/packaging",
            headers=headers,
            json={
                "presence": "present",
                "kind": "original",
                "condition": "normal",
                "acquired_date": historical_date,
                "acquisition_price": "1.0000",
                "currency": "USD",
                "notes": "Packaging history",
            },
        )
    ).status_code == 201
    valuation = await client.post(
        f"/api/v1/items/{item_id}/valuations",
        headers=headers,
        json={"date": historical_date, "amount": "100.0000", "currency": "EUR"},
    )
    assert valuation.status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/valuations/{valuation.json()['id']}/correct",
            headers=headers,
            json={
                "date": historical_date,
                "amount": "110.0000",
                "currency": "EUR",
                "reason": "Corrected estimate",
            },
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/custom-events",
            headers=headers,
            json={
                "event_type": "note",
                "date": historical_date,
                "title": "Full aggregate purge",
                "notes": "Private event",
            },
        )
    ).status_code == 201
    if purpose == "terminal_archive":
        first_disposition = await client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=headers,
            json={"kind": "gift", "date": historical_date, "confirmed": True},
        )
        assert first_disposition.status_code == 201
        assert (
            await client.post(
                f"/api/v1/items/{item_id}/dispositions/{first_disposition.json()['id']}/void",
                headers=headers,
                json={"reason": "Corrected disposition", "confirmed": True},
            )
        ).status_code == 200
        assert (
            await client.post(
                f"/api/v1/items/{item_id}/disposition",
                headers=headers,
                json={
                    "kind": "gift",
                    "date": historical_date,
                    "correction_of_id": first_disposition.json()["id"],
                    "confirmed": True,
                },
            )
        ).status_code == 201
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, UUID(item_id))
        assert item is not None
        wishlist = WishlistItem(
            user_id=item.owner_user_id,
            name="Fulfilled full aggregate",
            priority="normal",
            fulfilled_at=utcnow(),
            fulfilled_collection_item_id=item.id,
        )
        session.add(wishlist)
        await session.flush()
        wishlist_id = wishlist.id
    if purpose == "terminal_archive":
        assert (
            await client.post(
                f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
            )
        ).status_code == 200
    deleted, _ = await remove_item(client, headers, item_id, purpose=purpose)
    assert deleted.status_code == 200
    assert set(storage.objects) == initial_keys
    assert (await client.get(f"/api/v1/items/{item_id}/media")).status_code == 404
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/media/upload-intent",
            headers=headers,
            json={"filename": "deleted.jpg", "media_type": "image/jpeg"},
        )
    ).status_code == 404

    restored_response = await client.post(
        f"/api/v1/items/{item_id}/restore",
        headers=headers,
        json=restore_payload(deleted.json()),
    )
    assert restored_response.status_code == 200
    if purpose == "mistaken_entry":
        assert restored_response.json()["lifecycle_status"] == "owned"
        assert restored_response.json()["archived_at"] is None
    assert (await client.get(f"/api/v1/items/{item_id}/media")).status_code == 200
    restored = (await client.get(f"/api/v1/items/{item_id}/media")).json()
    assert len(restored) == 1 and restored[0]["id"] == media_id
    assert set(storage.objects) == initial_keys

    deleted_again, _ = await remove_item(client, headers, item_id, purpose=purpose)
    assert deleted_again.status_code == 200
    async with database.sessions.begin() as session:
        await session.execute(
            text(
                "UPDATE collection_items SET purge_after = clock_timestamp() - interval '1 second' "
                "WHERE id = :item_id"
            ),
            {"item_id": item_id},
        )
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.kind == "purge_collection_item")
            .values(run_after=func.clock_timestamp())
        )

    failing_storage = FailOnceMemoryStorage()
    failing_storage.objects = storage.objects
    worker = Worker(database.sessions, settings, NullEmail(), failing_storage)
    assert await worker.run_once() is True
    async with database.sessions() as session:
        assert await session.get(Media, UUID(media_id)) is not None
        purge_job = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.kind == "purge_collection_item")
                    .order_by(BackgroundJob.created_at.desc())
                )
            )
            .scalars()
            .first()
        )
        assert purge_job is not None and purge_job.status == "retry_wait"

    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == purge_job.id)
            .values(run_after=func.clock_timestamp())
        )
    assert await worker.run_once() is True
    async with database.sessions() as session:
        assert await session.get(Media, UUID(media_id)) is None
        assert await session.get(CollectionItem, UUID(item_id)) is None
        wishlist = await session.get(WishlistItem, wishlist_id)
        assert wishlist is not None
        assert wishlist.fulfilled_at is not None
        assert wishlist.fulfilled_collection_item_id is None
        for table in (
            "acquisitions",
            "packaging_records",
            "valuations",
            "dispositions",
            "custom_events",
            "item_characteristic_values",
            "media",
        ):
            assert (
                await session.scalar(
                    text(  # table names are fixed fixtures
                        f"SELECT count(*) FROM {table} WHERE collection_item_id = :item_id"  # noqa: S608
                    ),
                    {"item_id": item_id},
                )
                == 0
            )
        assert await session.scalar(text("SELECT count(*) FROM media_derivatives")) == 0
    assert not failing_storage.objects


@pytest.mark.integration
async def test_processing_retry_after_partial_derivative_write_is_idempotent(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "retry-owner@example.com")
    item_id = await _create_item(client, headers, "Retryable processing item")
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "retry.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201
    media_id = str(intent.json()["media"]["id"])
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg()
    assert (
        await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    ).status_code == 200

    flaky = FailDerivativeOnceStorage()
    flaky.objects = storage.objects
    worker = Worker(database.sessions, settings, NullEmail(), flaky)
    for _ in range(4):
        assert await worker.run_once() is True
        async with database.sessions() as session:
            current_status = await session.scalar(
                select(BackgroundJob.status).where(
                    BackgroundJob.idempotency_key == f"media-process:{media_id}"
                )
            )
        if current_status == "retry_wait":
            break
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        process_job = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.idempotency_key == f"media-process:{media_id}"
            )
        )
        assert row is not None and row.processing_status == "processing"
        assert process_job is not None and process_job.status == "retry_wait"
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == process_job.id)
            .values(run_after=func.clock_timestamp())
        )
    assert await worker.run_once() is True
    gallery = (await client.get(f"/api/v1/items/{item_id}/media")).json()
    assert len(gallery) == 1 and gallery[0]["processing_status"] == "ready"
    assert len([key for key in flaky.objects if f"/{media_id}/v1/" in key]) == 3


@pytest.mark.integration
async def test_stale_unfinished_upload_cleanup_releases_quota(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "stale-owner@example.com")
    item_id = await _create_item(client, headers, "Stale upload item")
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "abandoned.jpg", "media_type": "image/jpeg"},
    )
    media_id = str(intent.json()["media"]["id"])
    owner_id: UUID
    expired_at = datetime.now(UTC) - timedelta(seconds=1)
    quarantine_key = intent.json()["upload"]["fields"]["key"]
    storage.objects[quarantine_key] = b"abandoned"
    async with database.sessions.begin() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        owner_id = row.owner_user_id
        row.upload_expires_at = expired_at
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    result = await worker._expire_media_upload(  # noqa: SLF001 - handler contract test
        {
            "media_id": media_id,
            "owner_user_id": str(owner_id),
            "upload_expires_at": expired_at.isoformat(),
        }
    )
    assert result == "media-upload-expired"
    assert quarantine_key not in storage.objects
    async with database.sessions() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None and row.processing_status == "failed"


@pytest.mark.integration
async def test_real_s3_presigned_post_head_get_and_delete_contract(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("WARNING", logger="httpx")  # Do not log SigV4 query credentials.
    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure the local/CI S3-compatible service to run its contract test")
    # P7.9 exercises the production adapter with disposable file-backed keys,
    # while the isolated Garage service itself retains test-only credentials.
    access_file = tmp_path / "s3-access"
    secret_file = tmp_path / "s3-secret"
    access_file.write_text(access_key, encoding="utf-8")
    secret_file.write_text(secret_key, encoding="utf-8")
    access_file.chmod(0o600)
    secret_file.chmod(0o600)
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=None,
        s3_secret_key=None,
        s3_access_key_file=str(access_file),
        s3_secret_key_file=str(secret_file),
        s3_manage_bucket=True,
    )
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin=ORIGIN)
    await storage.check_readiness(timeout_seconds=2)
    cors = await storage._call("get_bucket_cors", Bucket=bucket)  # noqa: SLF001
    assert cors["CORSRules"] == [
        {
            "AllowedHeaders": ["Content-Type"],
            "AllowedMethods": ["POST", "GET", "HEAD"],
            "AllowedOrigins": [ORIGIN],
            "ExposeHeaders": ["ETag"],
            "MaxAgeSeconds": 300,
        }
    ]
    key = f"contract/{uuid4()}"
    grant = await storage.create_upload_grant(key=key, max_bytes=1024, expires_seconds=60)
    assert timedelta(seconds=0) < grant.expires_at - datetime.now(UTC) <= timedelta(seconds=60)
    async with httpx.AsyncClient() as client:
        response = await client.post(
            grant.url,
            data=grant.fields,
            files={"file": ("probe.txt", b"private")},
            headers={"Origin": ORIGIN},
        )
        wrong_fields = {**grant.fields, "key": f"contract/{uuid4()}"}
        wrong_key = await client.post(
            grant.url, data=wrong_fields, files={"file": ("probe.txt", b"private")}
        )
        oversized = await client.post(
            grant.url, data=grant.fields, files={"file": ("probe.bin", b"x" * 1025)}
        )
        unsigned_listing = await client.get(f"{endpoint.rstrip('/')}/{settings.s3_bucket}")
        unsigned_read = await client.get(f"{endpoint.rstrip('/')}/{settings.s3_bucket}/{key}")
        unsigned_write = await client.put(
            f"{endpoint.rstrip('/')}/{settings.s3_bucket}/{key}", content=b"overwrite"
        )
        unsigned_delete = await client.delete(f"{endpoint.rstrip('/')}/{settings.s3_bucket}/{key}")
    assert response.status_code == 204
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    assert wrong_key.status_code != 204
    assert oversized.status_code != 204
    assert unsigned_listing.status_code in {401, 403}
    assert unsigned_read.status_code in {401, 403}
    assert unsigned_write.status_code in {401, 403}
    assert unsigned_delete.status_code in {401, 403}
    assert (await storage.head(key=key)).byte_size == 7
    assert await storage.get(key=key) == b"private"
    downloaded = tmp_path / "downloaded"
    await storage.download_to_path(key=key, path=downloaded)
    assert downloaded.read_bytes() == b"private"
    generated = tmp_path / "generated.zip"
    generated.write_bytes(b"x" * (9 * 1024 * 1024))
    generated_key = f"contract/{uuid4()}/generated.zip"
    await storage.put_path(key=generated_key, path=generated, content_type="application/zip")
    assert await storage.get(key=generated_key) == generated.read_bytes()
    downloaded_large = tmp_path / "downloaded-large.zip"
    await storage.download_to_path(key=generated_key, path=downloaded_large)
    assert downloaded_large.read_bytes() == generated.read_bytes()
    interrupted_key = f"contract/{uuid4()}/interrupted.zip"
    multipart = await storage._call(  # noqa: SLF001 - real S3 multipart contract
        "create_multipart_upload", Bucket=bucket, Key=interrupted_key
    )
    upload_id = multipart["UploadId"]
    try:
        pending = await storage._call(  # noqa: SLF001 - real S3 multipart contract
            "list_multipart_uploads", Bucket=bucket, Prefix=interrupted_key
        )
        assert any(row["UploadId"] == upload_id for row in pending.get("Uploads", []))
    finally:
        await storage._call(  # noqa: SLF001 - real S3 multipart cleanup
            "abort_multipart_upload", Bucket=bucket, Key=interrupted_key, UploadId=upload_id
        )
    with pytest.raises(StorageNotFound):
        await storage.head(key=interrupted_key)
    read = await storage.create_read_grant(key=key, expires_seconds=60)
    expired_read = await storage.create_read_grant(key=key, expires_seconds=-1)
    assert "X-Amz-Signature" in read.url
    assert timedelta(seconds=0) < read.expires_at - datetime.now(UTC) <= timedelta(seconds=60)
    async with httpx.AsyncClient() as client:
        signed_read = await client.get(read.url)
        expired = await client.get(expired_read.url)
        other_key = await client.get(read.url.replace(key, generated_key))
        wrong_method = await client.put(read.url, content=b"overwrite")
    assert signed_read.status_code == 200 and signed_read.content == b"private"
    assert expired.status_code in {400, 401, 403}
    assert other_key.status_code != 200
    assert wrong_method.status_code != 200
    await storage.delete(key=key)
    await storage.delete(key=generated_key)
    with pytest.raises(StorageNotFound):
        await storage.head(key=key)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("filename", "media_type", "fixture"),
    [
        ("iphone.jpg", "image/jpeg", "jpeg"),
        ("iphone.heic", "image/heic", "heic"),
        ("broken.heic", "image/heic", "broken"),
        ("disguised.heic", "image/heic", "mismatch"),
    ],
)
async def test_real_s3_api_worker_and_private_read_end_to_end(
    filename: str, media_type: str, fixture: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("WARNING", logger="httpx")  # Do not log SigV4 query credentials.
    bucket = isolated_s3_bucket()
    endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
    access_key = os.getenv("SMC_S3_ACCESS_KEY")
    secret_key = os.getenv("SMC_S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        pytest.skip("configure the local/CI S3-compatible service to run its end-to-end test")
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="phase4-s3-worker",
        worker_lease_seconds=10,
        s3_endpoint_url=AnyHttpUrl(endpoint),
        s3_public_endpoint_url=AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
        s3_region=os.getenv("SMC_S3_REGION", "garage"),
        s3_bucket=bucket,
        s3_access_key=SecretStr(access_key),
        s3_secret_key=SecretStr(secret_key),
        s3_manage_bucket=True,
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    storage = S3ObjectStorage(settings)
    await storage.ensure_bucket(allowed_origin=ORIGIN)
    app = create_app(settings=settings, database=database, storage=storage)
    original = {
        "jpeg": _jpeg,
        "heic": _heic,
        "broken": lambda: b"not a HEIC image",
        "mismatch": _png,
    }[fixture]()
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        headers = await _register_login(client, database, settings, "s3-owner@example.com")
        item_id = await _create_item(client, headers, "Real private storage item")
        intent = await client.post(
            f"/api/v1/items/{item_id}/media/upload-intent",
            headers=headers,
            json={"filename": filename, "media_type": media_type},
        )
        assert intent.status_code == 201, intent.text
        body = intent.json()
        media_id = str(body["media"]["id"])
        async with httpx.AsyncClient() as storage_client:
            uploaded = await storage_client.post(
                body["upload"]["url"],
                data=body["upload"]["fields"],
                files={"file": (filename, original, media_type)},
            )
        assert uploaded.status_code == 204
        assert (
            await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
        ).status_code == 200
        worker = Worker(database.sessions, settings, NullEmail(), storage)
        for _ in range(5):
            await worker.run_once()
            gallery = (await client.get(f"/api/v1/items/{item_id}/media")).json()
            if gallery and gallery[0]["processing_status"] in {"ready", "failed"}:
                break
        if fixture in {"broken", "mismatch"}:
            assert gallery[0]["processing_status"] == "failed"
            assert gallery[0]["derivatives"] == []
            async with database.sessions() as session:
                media = await session.get(Media, UUID(media_id))
                assert media is not None and media.original_storage_key is None
                assert media.error_code == (
                    "MEDIA_TYPE_MISMATCH" if fixture == "mismatch" else "MEDIA_CORRUPT"
                )
                quarantine_key = media.quarantine_storage_key
            if quarantine_key is not None:
                with pytest.raises(StorageNotFound):
                    await storage.head(key=quarantine_key)
            await database.dispose()
            return
        assert gallery[0]["processing_status"] == "ready"
        assert gallery[0]["is_primary"] is True
        assert {row["kind"] for row in gallery[0]["derivatives"]} == {
            "thumbnail",
            "gallery",
            "detail",
        }
        async with httpx.AsyncClient() as storage_client:
            private_read = await storage_client.get(gallery[0]["derivatives"][0]["url"])
        assert private_read.status_code == 200
        with Image.open(BytesIO(private_read.content)) as derivative_image:
            assert derivative_image.format == "WEBP"
            assert not derivative_image.getexif()
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as foreign:
            await _register_login(foreign, database, settings, "s3-foreign@example.com")
            assert (
                await foreign.get(f"/api/v1/media/{media_id}/read-grant?kind=detail")
            ).status_code == 404
        async with database.sessions() as session:
            media = await session.get(Media, UUID(media_id))
            assert media is not None and media.original_storage_key is not None
            if fixture == "heic":
                assert media.detected_media_type == "image/heif"
            original_key = media.original_storage_key
        assert await storage.get(key=original_key) == original
        if fixture == "heic":
            quarantine_key = body["upload"]["fields"]["key"]
            async with httpx.AsyncClient() as storage_client:
                recreated = await storage_client.post(
                    body["upload"]["url"],
                    data=body["upload"]["fields"],
                    files={"file": (filename, original, media_type)},
                )
            assert recreated.status_code == 204
            assert (await storage.head(key=quarantine_key)).byte_size == len(original)
            expired_at = datetime.now(UTC) - timedelta(seconds=1)
            async with database.sessions.begin() as session:
                media = await session.get(Media, UUID(media_id))
                assert media is not None
                media.upload_expires_at = expired_at
                owner_id = media.owner_user_id
            assert (
                await worker._expire_media_upload(  # noqa: SLF001 - real S3 expiry contract
                    {
                        "media_id": media_id,
                        "owner_user_id": str(owner_id),
                        "upload_expires_at": expired_at.isoformat(),
                    }
                )
                == "media-upload-settled"
            )
            with pytest.raises(StorageNotFound):
                await storage.head(key=quarantine_key)
            assert await storage.get(key=original_key) == original
        assert (
            await client.delete(f"/api/v1/media/{media_id}", headers=headers)
        ).status_code == 204
        for _ in range(3):
            await worker.run_once()
        with pytest.raises(StorageNotFound):
            await storage.head(key=original_key)
    await database.dispose()


@pytest.mark.integration
async def test_replace_in_full_gallery_keeps_original_until_success(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "swap@example.com")
    item_id = await _create_item(client, headers)
    ids = [
        await _upload_ready(
            client, database, settings, storage, headers, item_id, f"photo-{index}.jpg"
        )
        for index in range(5)
    ]
    url = f"/api/v1/items/{item_id}/media"
    payload = {
        "filename": "replacement.jpg",
        "media_type": "image/jpeg",
        "replaces_media_id": ids[0],
    }
    other = await _create_item(client, headers)
    assert (
        await client.post(
            f"/api/v1/items/{other}/media/upload-intent", headers=headers, json=payload
        )
    ).status_code == 409
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    for valid in (False, True):
        intent = await client.post(f"{url}/upload-intent", headers=headers, json=payload)
        assert intent.status_code == 201
        key = intent.json()["upload"]["fields"]["key"]
        storage.objects[key] = _jpeg("red") if valid else b"invalid"
        new = intent.json()["media"]["id"]
        finalize = f"/api/v1/media/{new}/finalize"
        assert (await client.post(finalize, headers=headers)).status_code == 200
        frame = {"x": 80, "y": 12}
        candidate = await client.patch(f"/api/v1/media/{new}/frame", headers=headers, json=frame)
        assert candidate.json()["frame"] == frame
        assert (await client.get(url)).json()[0]["frame"] is None
        assert (
            await client.post(f"{url}/upload-intent", headers=headers, json=payload)
        ).status_code == 409
        assert [x["id"] for x in (await client.get(url)).json()] == ids
        for _ in range(10):
            await worker.run_once()
            result = await client.post(finalize, headers=headers)
            if result.status_code == 409 or result.json()["processing_status"] == "ready":
                break
        gallery = (await client.get(url)).json()
        assert gallery[0]["is_primary"]
        assert [x["id"] for x in gallery] == ([new, *ids[1:]] if valid else ids)
        assert gallery[0]["frame"] == (frame if valid else None)
        assert result.status_code == (200 if valid else 409)


async def test_private_frame_is_strict_and_survives_upload_processing(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "frames@example.com")
    item_id = await _create_item(client, h)
    item = f"/api/v1/items/{item_id}"
    intent = await client.post(
        f"{item}/media/upload-intent",
        headers=h,
        json={"filename": "own.jpg", "media_type": "image/jpeg"},
    )
    pending = intent.json()["media"]
    assert pending["frame"] is None
    path = f"/api/v1/media/{pending['id']}"
    url = f"{path}/frame"
    edge = {"x": 0, "y": 100}
    assert (await client.patch(url, json=edge)).status_code == 403
    for invalid in (
        {"x": -1, "y": 50},
        {"x": 20, "y": 101},
        {"x": 99.1, "y": 0},
        {"x": 1, "y": "50"},
        {"x": False, "y": 10},
        {"x": 0},
        {"x": 1, "y": None},
        {**edge, "unexpected": True},
    ):
        assert (await client.patch(url, headers=h, json=invalid)).status_code == 422
    assert (await client.patch(url, headers=h, json=edge)).json()["frame"] == edge
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg()
    assert (await client.post(f"{path}/finalize", headers=h)).json()["frame"] == edge
    await _run_until_media_ready(db, settings, storage, pending["id"])
    photo = (await client.get(f"{item}/media")).json()[0]
    assert photo["frame"] == edge and photo["processing_status"] == "ready"
    files = storage.objects.copy()
    before = (await client.get(item)).json()
    assert before["display_image"]["frame"] == edge
    centre = {"x": 50, "y": 50}
    res = await client.patch(url, headers=h, json=centre)
    assert res.status_code == 200 and res.json()["frame"] == centre
    assert res.json()["id"] == pending["id"] and len(res.json()["derivatives"]) == 3
    after = (await client.get(item)).json()
    assert after["updated_at"] == before["updated_at"]
    assert after["display_image"]["frame"] == centre
    shelf = (await client.get("/api/v1/search/shelf")).json()["items"][0]
    assert shelf["display_image"]["frame"] == centre
    assert storage.objects == files
    assert (await client.delete(path, headers=h)).status_code == 204
    assert (await client.patch(url, headers=h, json=edge)).status_code == 404
