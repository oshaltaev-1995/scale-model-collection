"""Real-PostgreSQL Phase 6 import/export isolation, atomicity, and portability tests."""

import asyncio
import hashlib
import json
import os
import threading
import zipfile
from collections.abc import AsyncIterator
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import pytest
import xlsxwriter  # type: ignore[import-untyped]
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSessionTransaction
from tests.destructive_safety import isolated_database_url, isolated_s3_bucket
from tests.integration.community_members import publish_profile
from tests.legacy_import_fixture import router as historical_imports

from scale_model_collection import portable_restore as portable_restore_module
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailCommand
from scale_model_collection.factory import create_app
from scale_model_collection.import_service import (
    apply_import_snapshot,
    mark_import_terminal_failure,
)
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    Acquisition,
    BackgroundJob,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CollectionItemExchangeOffer,
    CollectionItemTag,
    CustomEvent,
    Disposition,
    ExportJob,
    ImportJob,
    ImportRow,
    ItemCharacteristicValue,
    Media,
    MediaDerivative,
    PackagingRecord,
    PortableRestoreJob,
    RestoreStatus,
    Tag,
    Valuation,
    WishlistItem,
)
from scale_model_collection.portable_export import (
    _snapshot,
    expire_export,
    generate_export,
    mark_export_terminal_failure,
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
from scale_model_collection.xlsx_import import WorkbookRejected

ORIGIN = "http://testserver"


class MemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def ensure_bucket(self, *, allowed_origin: str) -> None:
        return None

    async def create_upload_grant(
        self, *, key: str, max_bytes: int, expires_seconds: int
    ) -> UploadGrant:
        return UploadGrant(
            url="https://storage.test/upload",
            fields={"key": key},
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds),
        )

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
        if key not in self.objects:
            raise StorageNotFound("missing")
        return ReadGrant(
            url=f"https://storage.test/read/{key}?signed=1",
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

    async def download_to_path(self, *, key: str, path: Path) -> None:
        body = await self.get(key=key)
        await asyncio.to_thread(path.write_bytes, body)

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        self.objects[key] = body

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        self.objects[key] = await asyncio.to_thread(path.read_bytes)

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        self.objects[destination_key] = await self.get(key=source_key)

    async def delete(self, *, key: str) -> None:
        self.objects.pop(key, None)


class TrackingS3Storage(S3ObjectStorage):
    """Real test storage with exact-key teardown and no bucket enumeration."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.written_keys: set[str] = set()

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        self.written_keys.add(key)
        await super().put(key=key, body=body, content_type=content_type)

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        self.written_keys.add(key)
        await super().put_path(key=key, path=path, content_type=content_type)

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        self.written_keys.add(destination_key)
        await super().copy(source_key=source_key, destination_key=destination_key)


class FailingDownloadStorage(MemoryStorage):
    async def download_to_path(self, *, key: str, path: Path) -> None:
        raise StorageError("synthetic private storage failure")


class NullEmail:
    async def send_verification_email(self, command: EmailCommand) -> str:
        return f"verification:{command.intent_id}"

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return f"reset:{command.intent_id}"


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def phase6_context(
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[AsyncClient, Database, Settings, MemoryStorage | TrackingS3Storage]]:
    storage_backend = getattr(request, "param", "memory")
    settings_kwargs: dict[str, object] = {}
    if storage_backend == "s3":
        bucket = isolated_s3_bucket()
        endpoint = os.getenv("SMC_S3_ENDPOINT_URL")
        access_key = os.getenv("SMC_S3_ACCESS_KEY")
        secret_key = os.getenv("SMC_S3_SECRET_KEY")
        if not endpoint or not access_key or not secret_key:
            pytest.skip("configure the isolated Garage service for Portable overlap")
        settings_kwargs = {
            "s3_endpoint_url": AnyHttpUrl(endpoint),
            "s3_public_endpoint_url": AnyHttpUrl(os.getenv("SMC_S3_PUBLIC_ENDPOINT_URL", endpoint)),
            "s3_region": os.getenv("SMC_S3_REGION", "garage"),
            "s3_bucket": bucket,
            "s3_access_key": SecretStr(access_key),
            "s3_secret_key": SecretStr(secret_key),
            "s3_manage_bucket": True,
        }
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="phase6-worker",
        worker_lease_seconds=10,
        **settings_kwargs,
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, users "
                "RESTART IDENTITY CASCADE"
            )
        )
    storage: MemoryStorage | TrackingS3Storage = (
        TrackingS3Storage(settings) if storage_backend == "s3" else MemoryStorage()
    )
    if isinstance(storage, TrackingS3Storage):
        await storage.ensure_bucket(allowed_origin=ORIGIN)
    app = create_app(settings=settings, database=database, storage=storage)
    app.include_router(historical_imports)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings, storage
    if isinstance(storage, TrackingS3Storage):
        failed_deletes: list[str] = []
        for key in sorted(storage.written_keys):
            try:
                await storage.delete(key=key)
            except StorageError:
                failed_deletes.append(key)
        remaining_keys: list[str] = []
        for key in sorted(storage.written_keys):
            try:
                await storage.head(key=key)
            except StorageNotFound:
                continue
            except StorageError:
                remaining_keys.append(key)
            else:
                remaining_keys.append(key)
        print(
            "R4B3_TEST_OBJECT_CLEANUP="
            + json.dumps(
                {
                    "node_id": request.node.nodeid,
                    "tracked_keys": len(storage.written_keys),
                    "failed_delete_keys": failed_deletes,
                    "remaining_keys": remaining_keys,
                },
                sort_keys=True,
            )
        )
        if failed_deletes or remaining_keys:
            raise AssertionError(
                "isolated Garage cleanup incomplete; exact retry keys: "
                f"{sorted(set(failed_deletes + remaining_keys))}"
            )
    await database.dispose()


async def _headers(client: AsyncClient) -> dict[str, str]:
    assert (await client.get("/api/v1/auth/csrf")).status_code == 200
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
                "password": "a secure password for phase six",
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
            json={"email": email, "password": "a secure password for phase six"},
        )
    ).status_code == 200
    return await _headers(client)


def _xlsx() -> bytes:
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    sheet = workbook.add_worksheet("Reference")
    sheet.write_string(0, 0, "Title above the header")
    sheet.write_row(2, 0, ["Name", "Production", "Category", "Serial", "Notes"])
    sheet.write_row(3, 0, ["Same release", "approx. 1980", "Rare", "A-1", "first"])
    sheet.write_row(4, 0, ["Same release", "1980-1982", "Rare", "A-2", "second"])
    workbook.close()
    return output.getvalue()


def _csv(rows: int = 2) -> bytes:
    body = ["Name;Brand;Condition;Type;Price;Currency;Category"]
    for index in range(1, rows + 1):
        category = "Late category" if index == rows else "Common"
        name = "Same CSV item" if index <= 2 else f"CSV item {index}"
        body.append(f'{name};Марка;excellent;purchase;"1 234,50";EUR;{category}')
    return ("\ufeff" + "\n".join(body) + "\n").encode()


def _simple_docx(rows: list[list[str]]) -> bytes:
    def cell(value: str) -> str:
        return f"<w:tc><w:p><w:r><w:t>{value}</w:t></w:r></w:p></w:tc>"

    table = "".join(f"<w:tr>{''.join(cell(value) for value in row)}</w:tr>" for row in rows)
    body = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>Ignored narrative</w:t></w:r></w:p>"
        f"<w:tbl>{table}</w:tbl></w:body></w:document>"
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archive.writestr("word/document.xml", body)
    return output.getvalue()


def _tag_source(source_format: str) -> bytes:
    if source_format == "csv":
        return b'Name,Tags\nTagged one,"Existing\nNew Tag\nnew tag"\nTagged two,"New Tag\nSecond"\n'
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    sheet = workbook.add_worksheet("Tags")
    sheet.write_row(0, 0, ["Name", "Tags"])
    sheet.write_row(1, 0, ["Tagged one", "Existing\nNew Tag\nnew tag"])
    sheet.write_row(2, 0, ["Tagged two", "New Tag\nSecond"])
    workbook.close()
    return output.getvalue()


async def _run_until(
    database: Database,
    settings: Settings,
    storage: MemoryStorage | TrackingS3Storage,
    model: type[ImportJob] | type[ExportJob] | type[PortableRestoreJob],
    resource_id: str,
    states: set[str],
) -> str:
    worker = Worker(database.sessions, settings, NullEmail(), storage)
    for _ in range(20):
        await worker.run_once()
        async with database.sessions() as session:
            current = await session.scalar(
                select(model.status).where(model.id == UUID(resource_id))
            )
        if current in states:
            return str(current)
    raise AssertionError("background transfer did not settle")


def _jpeg(colour: str = "orange") -> bytes:
    output = BytesIO()
    Image.new("RGB", (120, 80), colour).save(output, format="JPEG")
    return output.getvalue()


@dataclass(frozen=True)
class PreparedPortableRestore:
    owner_id: UUID
    source_collection_id: UUID
    source_item_id: UUID
    source_media_id: UUID
    source_body: bytes
    restore_id: UUID
    expected_sha256: bytes


@dataclass
class AdoptionExitBarrier:
    started: asyncio.Event
    release: asyncio.Event
    finished: asyncio.Event
    force_rollback: bool
    rollback_forced: bool = False


def _install_adoption_exit_barrier(
    monkeypatch: pytest.MonkeyPatch, *, force_rollback: bool
) -> AdoptionExitBarrier:
    """Pause the real SQLAlchemy transaction exit used by one Portable adoption."""

    adoption_context: ContextVar[bool] = ContextVar("portable_adoption_context", default=False)
    barrier = AdoptionExitBarrier(
        started=asyncio.Event(),
        release=asyncio.Event(),
        finished=asyncio.Event(),
        force_rollback=force_rollback,
    )
    original_apply_database = portable_restore_module._apply_database
    original_exit = AsyncSessionTransaction.__aexit__
    target_exit_claimed = False
    rollback_reported = False

    async def marked_apply_database(
        *args: object, **kwargs: object
    ) -> tuple[dict[str, object], bool]:
        nonlocal rollback_reported
        token = adoption_context.set(True)
        try:
            result = await original_apply_database(*args, **kwargs)  # type: ignore[arg-type]
            if barrier.rollback_forced and not rollback_reported:
                rollback_reported = True
                raise RuntimeError("controlled Portable adoption rollback")
            return result
        finally:
            adoption_context.reset(token)

    async def controlled_exit(transaction: AsyncSessionTransaction, *args: object) -> bool | None:
        nonlocal target_exit_claimed
        if not adoption_context.get() or target_exit_claimed:
            return await original_exit(transaction, *args)  # type: ignore[arg-type]
        target_exit_claimed = True
        barrier.started.set()
        await barrier.release.wait()
        try:
            if barrier.force_rollback:
                failure = RuntimeError("controlled Portable adoption rollback")
                result = await original_exit(
                    transaction,
                    type(failure),
                    failure,
                    failure.__traceback__,
                )
                barrier.rollback_forced = True
                return result
            return await original_exit(transaction, *args)  # type: ignore[arg-type]
        finally:
            barrier.finished.set()

    monkeypatch.setattr(portable_restore_module, "_apply_database", marked_apply_database)
    monkeypatch.setattr(AsyncSessionTransaction, "__aexit__", controlled_exit)
    return barrier


@dataclass(frozen=True)
class AdoptionCancellationProbe:
    cleanup_started: asyncio.Event
    cleanup_finished: asyncio.Event
    outcome_wait_started: asyncio.Event


def _install_adoption_cancellation_probe(
    monkeypatch: pytest.MonkeyPatch, *, restore_id: UUID
) -> AdoptionCancellationProbe:
    """Expose ordering without a timing sleep: outcome fence must precede cleanup."""

    probe = AdoptionCancellationProbe(
        cleanup_started=asyncio.Event(),
        cleanup_finished=asyncio.Event(),
        outcome_wait_started=asyncio.Event(),
    )
    original_cleanup = portable_restore_module._cleanup_unadopted_attempt_objects
    original_warning = portable_restore_module.LOGGER.warning

    async def observed_cleanup(*args: object, **kwargs: object) -> None:
        is_target = kwargs.get("restore_id") == restore_id
        if is_target:
            probe.cleanup_started.set()
        try:
            await original_cleanup(*args, **kwargs)  # type: ignore[arg-type]
        finally:
            if is_target:
                probe.cleanup_finished.set()

    def observed_warning(message: object, *args: object, **kwargs: object) -> None:
        extra = kwargs.get("extra")
        if (
            isinstance(extra, dict)
            and extra.get("event") == "portable_restore.adoption_outcome_wait"
            and extra.get("restore_id") == str(restore_id)
        ):
            probe.outcome_wait_started.set()
        original_warning(message, *args, **kwargs)

    monkeypatch.setattr(
        portable_restore_module,
        "_cleanup_unadopted_attempt_objects",
        observed_cleanup,
    )
    monkeypatch.setattr(portable_restore_module.LOGGER, "warning", observed_warning)
    return probe


async def _first_adoption_cancellation_event(probe: AdoptionCancellationProbe) -> str:
    cleanup = asyncio.create_task(probe.cleanup_started.wait())
    outcome = asyncio.create_task(probe.outcome_wait_started.wait())
    done, pending = await asyncio.wait({cleanup, outcome}, return_when=asyncio.FIRST_COMPLETED)
    first = "outcome" if outcome in done else "cleanup"
    for waiter in pending:
        waiter.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    return first


async def _prepare_deleted_portable_restore(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage | TrackingS3Storage,
    *,
    email: str,
    label: str,
) -> PreparedPortableRestore:
    """Create one real deleted-item Portable restore ready for direct apply_restore calls."""

    headers = await _register_login(client, database, settings, email)
    source_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    source_item_id = uuid4()
    source_media_id = uuid4()
    source_body = _jpeg("teal")
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == source_collection_id)
        )
        assert owner_id is not None
        source_key = f"originals/{owner_id}/{source_media_id}/original"
        await storage.put(key=source_key, body=source_body, content_type="image/jpeg")
        deleted_at = utcnow() - timedelta(days=10)
        session.add(
            CollectionItem(
                id=source_item_id,
                owner_user_id=owner_id,
                collection_id=source_collection_id,
                name=f"{label} deleted Portable source",
                lifecycle_status="owned",
                holding_role="collection",
                visibility="private",
                deleted_at=deleted_at,
                purge_after=deleted_at + timedelta(days=30),
                deletion_generation_id=uuid4(),
            )
        )
        session.add(
            Media(
                id=source_media_id,
                owner_user_id=owner_id,
                collection_item_id=source_item_id,
                quarantine_storage_key=f"quarantine/{owner_id}/{source_media_id}/consumed",
                original_storage_key=source_key,
                original_filename=f"{label}.jpg",
                declared_media_type="image/jpeg",
                detected_media_type="image/jpeg",
                byte_size=len(source_body),
                width=120,
                height=80,
                processing_status="ready",
                sort_order=0,
                is_primary=True,
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )

    export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": str(source_collection_id)},
    )
    assert export.status_code == 201, export.text
    export_id = export.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    archive_bytes = await storage.get(key=f"exports/{owner_id}/{export_id}/collection-export.zip")
    intent = await client.post(
        "/api/v1/restores", headers=headers, json={"filename": f"{label}.zip"}
    )
    assert intent.status_code == 201, intent.text
    restore_id = UUID(intent.json()["job"]["id"])
    await storage.put(
        key=intent.json()["upload"]["fields"]["key"],
        body=archive_bytes,
        content_type="application/zip",
    )
    assert (
        await client.post(f"/api/v1/restores/{restore_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            str(restore_id),
            {"ready_to_apply", "failed"},
        )
        == "ready_to_apply"
    )
    expected_sha256 = bytes.fromhex(
        (await client.get(f"/api/v1/restores/{restore_id}")).json()["source_sha256"]
    )
    return PreparedPortableRestore(
        owner_id=owner_id,
        source_collection_id=source_collection_id,
        source_item_id=source_item_id,
        source_media_id=source_media_id,
        source_body=source_body,
        restore_id=restore_id,
        expected_sha256=expected_sha256,
    )


def _portable_with_data(source: bytes, data: dict[str, object]) -> bytes:
    with zipfile.ZipFile(BytesIO(source)) as archive:
        members = {info.filename: archive.read(info.filename) for info in archive.infolist()}
    members["data.json"] = (
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()
    manifest = json.loads(members["manifest.json"])
    manifest["file_integrity"]["data.json"] = {
        "byte_size": len(members["data.json"]),
        "sha256": hashlib.sha256(members["data.json"]).hexdigest(),
    }
    members["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in members.items():
            archive.writestr(name, body)
    return output.getvalue()


async def _restore_portable_archive(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    headers: dict[str, str],
    body: bytes,
) -> dict[str, object]:
    intent = await client.post(
        "/api/v1/restores", headers=headers, json={"filename": "portable-v1.3.zip"}
    )
    assert intent.status_code == 201, intent.text
    restore_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = body
    finalized = await client.post(f"/api/v1/restores/{restore_id}/finalize", headers=headers)
    assert finalized.status_code == 200, finalized.text
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"ready_to_apply", "failed"},
        )
        == "ready_to_apply"
    )
    preview = (await client.get(f"/api/v1/restores/{restore_id}")).json()
    applied = await client.post(
        f"/api/v1/restores/{restore_id}/apply",
        headers=headers,
        json={"source_sha256": preview["source_sha256"]},
    )
    assert applied.status_code == 200, applied.text
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"completed", "failed"},
        )
        == "completed"
    )
    return (await client.get(f"/api/v1/restores/{restore_id}")).json()


@pytest.mark.integration
async def test_csv_uses_frozen_preview_paging_decisions_duplicates_and_atomic_apply(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "csv-owner@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    source = _csv(205)

    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={
            "target_collection_id": collection_id,
            "filename": "collection.csv",
            "delimiter_mode": "auto",
        },
    )
    assert intent.status_code == 201, intent.text
    assert intent.json()["job"]["source_format"] == "csv"
    assert intent.json()["job"]["mapping"] is None
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = source
    assert (
        await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    parsed = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert parsed["encoding"] == "utf-8-bom"
    assert parsed["delimiter_mode"] == "auto"
    assert parsed["delimiter"] == "semicolon"

    incomplete = await client.put(
        f"/api/v1/imports/{import_id}/mapping",
        headers=headers,
        json={
            "sheet_name": "CSV",
            "header_row": 1,
            "columns": [{"column": 1, "target": "item.name"}],
        },
    )
    assert incomplete.status_code == 422
    assert incomplete.json()["detail"]["code"] == "IMPORT_MAPPING_INCOMPLETE"

    mapping = {
        "sheet_name": "CSV",
        "header_row": 1,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.prototype_brand"},
            {"column": 3, "target": "item.condition"},
            {"column": 4, "target": "acquisition.type"},
            {"column": 5, "target": "acquisition.price"},
            {"column": 6, "target": "acquisition.currency"},
            {"column": 7, "target": "category"},
        ],
        "category_values": {
            "Common": {"new_name": "Imported common"},
            "Late category": {"new_name": "Imported late"},
        },
        "row_overrides": [
            {
                "source_row_number": 4,
                "target": "acquisition.price",
                "value": "999.95",
            }
        ],
    }
    mapped = await client.put(f"/api/v1/imports/{import_id}/mapping", headers=headers, json=mapping)
    assert mapped.status_code == 200, mapped.text
    assert mapped.json()["selected_sheet"] == "CSV"
    assert mapped.json()["header_row"] == 1
    assert mapped.json()["mapping"]["columns"] == mapping["columns"]
    assert mapped.json()["mapping"]["category_values"] == {
        "Common": {"category_id": None, "new_name": "Imported common"},
        "Late category": {"category_id": None, "new_name": "Imported late"},
    }
    assert mapped.json()["mapping"]["row_overrides"] == mapping["row_overrides"]
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert ready["mapping"]["columns"] == mapping["columns"]
    assert ready["summary"]["category_values"] == ["Common", "Late category"]
    assert ready["summary"]["duplicate_groups"] == 1
    assert ready["summary"]["duplicate_rows"] == 2
    second_page = await client.get(
        f"/api/v1/imports/{import_id}/preview", params={"page": 2, "page_size": 200}
    )
    assert second_page.status_code == 200
    assert second_page.json()["page"] == 2
    assert second_page.json()["total"] == 205
    assert second_page.json()["rows"][4]["source_row_number"] == 206
    counts = second_page.json()["counts"]
    assert counts["all"] == 205
    assert counts["attention"] == counts["warnings"] + counts["errors"]
    assert (
        counts["all"]
        == counts["ready"] + counts["warnings"] + counts["errors"] + counts["excluded"]
    )
    warnings_page = await client.get(
        f"/api/v1/imports/{import_id}/preview",
        params={"filter": "warnings", "page_size": 25},
    )
    assert warnings_page.status_code == 200
    assert warnings_page.json()["total"] == counts["warnings"]
    assert all(row["status"] == "warning" for row in warnings_page.json()["rows"])
    first_page = await client.get(f"/api/v1/imports/{import_id}/preview")
    corrected_row = first_page.json()["rows"][2]
    assert corrected_row["normalized"]["acquisition"]["price"] == "999.95"
    assert any(issue["code"] == "USER_VALUE_OVERRIDE_APPLIED" for issue in corrected_row["issues"])

    preview_hash = ready["summary"]["preview_hash"]
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/approve",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/apply",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await _run_until(database, settings, storage, ImportJob, import_id, {"completed", "failed"})
        == "completed"
    )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count(CollectionItem.id))) == 205

    repeated = await client.post(
        f"/api/v1/imports/{import_id}/apply",
        headers=headers,
        json={"preview_hash": preview_hash},
    )
    assert repeated.status_code == 200
    async with database.sessions() as session:
        assert await session.scalar(select(func.count(CollectionItem.id))) == 205

    duplicate_intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={
            "target_collection_id": collection_id,
            "filename": "again.csv",
            "delimiter_mode": "semicolon",
        },
    )
    duplicate_id = duplicate_intent.json()["job"]["id"]
    storage.objects[duplicate_intent.json()["upload"]["fields"]["key"]] = source
    await client.post(f"/api/v1/imports/{duplicate_id}/finalize", headers=headers)
    assert (
        await _run_until(
            database, settings, storage, ImportJob, duplicate_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    assert (await client.get(f"/api/v1/imports/{duplicate_id}")).json()["summary"][
        "same_source_duplicate"
    ] is True


@pytest.mark.integration
async def test_docx_simple_table_links_only_strong_catalogue_matches_atomically(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "docx-owner@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    suffix = uuid4().hex[:8]
    maker_name = f"DOCX Maker {suffix}"
    series_name = f"DOCX Series {suffix}"
    async with database.sessions() as session, session.begin():
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer(maker_name)
        series = await service.create_series(maker.id, series_name)
        first = await service.create_item(
            manufacturer_id=maker.id,
            series_id=series.id,
            name=f"DOCX First {suffix}",
            article_number=f"{suffix}-001",
        )
        second = await service.create_item(
            manufacturer_id=maker.id,
            series_id=series.id,
            name=f"DOCX Second {suffix}",
            article_number=f"{suffix}-002",
        )
        first_id, second_id = first.id, second.id
    source = _simple_docx(
        [
            ["Name", "Maker", "Series", "Article"],
            [f"DOCX First {suffix}", maker_name, series_name, f"{suffix}-001"],
            [f"DOCX Second {suffix}", maker_name, series_name, f"{suffix}-002"],
        ]
    )
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "inventory.docx"},
    )
    assert intent.status_code == 201, intent.text
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = source
    assert (
        await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    parsed = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert parsed["source_format"] == "docx"
    assert parsed["sheets"][0]["name"] == "Table 1"

    mapped = await client.put(
        f"/api/v1/imports/{import_id}/mapping",
        headers=headers,
        json={
            "sheet_name": "Table 1",
            "header_row": 1,
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "item.model_manufacturer"},
                {"column": 3, "target": "item.series"},
                {"column": 4, "target": "item.article_number"},
            ],
        },
    )
    assert mapped.status_code == 200, mapped.text
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert ready["summary"]["catalogue_linked"] == 2
    assert ready["summary"]["catalogue_review_required"] == 0
    preview = (await client.get(f"/api/v1/imports/{import_id}/preview")).json()
    assert {row["normalized"]["catalogue_match"]["selected"]["id"] for row in preview["rows"]} == {
        str(first_id),
        str(second_id),
    }
    preview_hash = ready["summary"]["preview_hash"]
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/approve",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/apply",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await _run_until(database, settings, storage, ImportJob, import_id, {"completed", "failed"})
        == "completed"
    )
    async with database.sessions() as session:
        imported = list(
            await session.scalars(
                select(CollectionItem)
                .where(CollectionItem.collection_id == UUID(collection_id))
                .order_by(CollectionItem.name)
            )
        )
    assert [(row.name, row.catalogue_item_id) for row in imported] == [
        (f"DOCX First {suffix}", first_id),
        (f"DOCX Second {suffix}", second_id),
    ]


@pytest.mark.integration
@pytest.mark.parametrize("source_format", ["xlsx", "csv"])
async def test_tag_import_preview_is_dry_and_apply_is_atomic_searchable_and_exportable(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    source_format: str,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(
        client, database, settings, f"tag-import-{source_format}@example.com"
    )
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    existing = await client.post("/api/v1/tags", headers=headers, json={"name": "Existing"})
    assert existing.status_code == 201
    existing_id = existing.json()["id"]
    filename = f"tag-import.{source_format}"
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": filename},
    )
    assert intent.status_code == 201
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _tag_source(source_format)
    await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    mapping = {
        "sheet_name": "CSV" if source_format == "csv" else "Tags",
        "header_row": 1,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "tags"},
        ],
    }
    assert (
        await client.put(f"/api/v1/imports/{import_id}/mapping", headers=headers, json=mapping)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Tag)) == 1
        assert await session.scalar(select(func.count()).select_from(CollectionItemTag)) == 0

    ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
    decisions = ready["summary"]["tag_decisions"]
    assert decisions["existing_count"] == 1
    assert decisions["planned_new_count"] == 2
    assert decisions["normalized_duplicate_count"] == 1
    assert {entry["display_name"] for entry in decisions["planned_new"]} == {
        "New Tag",
        "Second",
    }
    preview = (await client.get(f"/api/v1/imports/{import_id}/preview")).json()
    assert preview["rows"][0]["normalized"]["tags"][0] == {
        "state": "existing",
        "display_name": "Existing",
        "normalized_name": "existing",
        "tag_id": existing_id,
    }
    assert any(
        issue["code"] == "TAG_NORMALIZED_DUPLICATE" for issue in preview["rows"][0]["issues"]
    )

    # Rebuilding the same preview remains a dry run.
    assert (
        await client.put(f"/api/v1/imports/{import_id}/mapping", headers=headers, json=mapping)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Tag)) == 1

    ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
    preview_hash = ready["summary"]["preview_hash"]
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/approve",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    # Same identity display-only change is safe; a planned Tag created now is reused.
    assert (
        await client.patch(
            f"/api/v1/tags/{existing_id}", headers=headers, json={"name": "EXISTING"}
        )
    ).status_code == 200
    concurrent = await client.post("/api/v1/tags", headers=headers, json={"name": "Second"})
    assert concurrent.status_code == 201
    second_id = concurrent.json()["id"]
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/apply",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await _run_until(database, settings, storage, ImportJob, import_id, {"completed", "failed"})
        == "completed"
    )
    completed = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert completed["summary"]["tags_created"] == 1
    assert completed["summary"]["tags_reused"] == 2
    assert completed["summary"]["tag_assignments_created"] == 4
    tags = (await client.get("/api/v1/tags")).json()
    by_name = {tag["name"]: tag for tag in tags}
    assert by_name["EXISTING"]["usage_count"] == 1
    assert by_name["New Tag"]["usage_count"] == 2
    assert by_name["Second"]["usage_count"] == 1
    new_id = by_name["New Tag"]["id"]
    collection_search = await client.get(
        f"/api/v1/collections/{collection_id}/items", params={"tag_ids": new_id}
    )
    owner_search = await client.get(
        "/api/v1/search/items", params=[("tag_ids", new_id), ("tag_ids", second_id)]
    )
    assert collection_search.json()["total"] == 2
    assert owner_search.json()["total"] == 1

    export = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    assert export.status_code == 201
    async with database.sessions() as session:
        owner_id = await session.scalar(select(Tag.owner_user_id).where(Tag.id == UUID(new_id)))
    assert owner_id is not None
    tables, *_ = await _snapshot(
        database.sessions,
        export_id=UUID(export.json()["id"]),
        owner_user_id=owner_id,
    )
    assert {row["name"] for row in tables["Tags"]} >= {"EXISTING", "New Tag", "Second"}
    assert len(tables["ItemTags"]) == 4

    repeated = await client.post(
        f"/api/v1/imports/{import_id}/apply",
        headers=headers,
        json={"preview_hash": preview_hash},
    )
    assert repeated.status_code == 200
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Tag)) == 3
        assert await session.scalar(select(func.count()).select_from(CollectionItemTag)) == 4


@pytest.mark.integration
@pytest.mark.parametrize("mutation", ["delete", "rename"])
async def test_tag_import_changed_existing_definition_requires_new_preview_and_rolls_back(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    mutation: str,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "tag-import-stale@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    existing = await client.post("/api/v1/tags", headers=headers, json={"name": "Existing"})
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "stale.csv"},
    )
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = (
        b'Name,Tags\nStale model,"Existing\nPlanned"\n'
    )
    await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    await _run_until(
        database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
    )
    mapping = {
        "sheet_name": "CSV",
        "header_row": 1,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "tags"},
        ],
    }
    await client.put(f"/api/v1/imports/{import_id}/mapping", headers=headers, json=mapping)
    await _run_until(
        database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
    )
    ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
    preview_hash = ready["summary"]["preview_hash"]
    await client.post(
        f"/api/v1/imports/{import_id}/approve",
        headers=headers,
        json={"preview_hash": preview_hash},
    )
    if mutation == "delete":
        await client.delete(f"/api/v1/tags/{existing.json()['id']}", headers=headers)
    else:
        renamed = await client.patch(
            f"/api/v1/tags/{existing.json()['id']}",
            headers=headers,
            json={"name": "Different identity"},
        )
        assert renamed.status_code == 200
    await client.post(
        f"/api/v1/imports/{import_id}/apply",
        headers=headers,
        json={"preview_hash": preview_hash},
    )
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    stale = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert stale["error_code"] == "IMPORT_TAG_PREVIEW_STALE"
    assert stale["approved_at"] is None
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CollectionItem)) == 0
        assert await session.scalar(select(func.count()).select_from(CollectionItemTag)) == 0
        assert await session.scalar(select(func.count()).select_from(Tag)) == (
            0 if mutation == "delete" else 1
        )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("job_kind", "expected_code"),
    [
        ("parse_import", "IMPORT_PARSE_WORKER_FAILED"),
        ("preview_import", "IMPORT_PREVIEW_WORKER_FAILED"),
        ("apply_import", "IMPORT_APPLY_WORKER_FAILED"),
    ],
)
async def test_terminal_import_job_failure_uses_sanitized_stage_code(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    job_kind: str,
    expected_code: str,
) -> None:
    client, database, settings, _storage = phase6_context
    headers = await _register_login(
        client, database, settings, f"{job_kind.replace('_', '-')}@example.com"
    )
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "failure.csv"},
    )
    import_id = UUID(intent.json()["job"]["id"])
    async with database.sessions.begin() as session:
        row = await session.get(ImportJob, import_id)
        assert row is not None
        row.status = {
            "parse_import": "parsing",
            "preview_import": "previewing",
            "apply_import": "applying",
        }[job_kind]
        if job_kind == "apply_import":
            row.approved_snapshot_hash = bytes.fromhex("ab" * 32)
        await mark_import_terminal_failure(
            session,
            import_id=import_id,
            owner_user_id=row.owner_user_id,
            job_kind=job_kind,
            mapping_revision=row.mapping_revision if job_kind == "preview_import" else None,
            preview_hash=(
                row.approved_snapshot_hash.hex()
                if job_kind == "apply_import" and row.approved_snapshot_hash is not None
                else None
            ),
        )
    result = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert result["status"] == "failed"
    assert result["error_code"] == expected_code


@pytest.mark.integration
async def test_stale_terminal_preview_failure_cannot_fail_newer_mapping(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = phase6_context
    headers = await _register_login(client, database, settings, "stale-preview@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "failure.csv"},
    )
    import_id = UUID(intent.json()["job"]["id"])
    async with database.sessions.begin() as session:
        row = await session.get(ImportJob, import_id)
        assert row is not None
        row.status = "previewing"
        row.mapping_revision = 2
        await mark_import_terminal_failure(
            session,
            import_id=import_id,
            owner_user_id=row.owner_user_id,
            job_kind="preview_import",
            mapping_revision=1,
        )
    result = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert result["status"] == "previewing"
    assert result["error_code"] is None


@pytest.mark.integration
async def test_exhausted_worker_failure_synchronizes_import_job(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "dead-import-worker@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "worker.csv"},
    )
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _csv()
    assert (
        await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    ).status_code == 200
    failing = FailingDownloadStorage()
    failing.objects.update(storage.objects)
    terminal_settings = settings.model_copy(
        update={"worker_id": "terminal-import-worker", "worker_max_attempts": 1}
    )
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob).where(BackgroundJob.kind == "parse_import").values(max_attempts=1)
        )
    worker = Worker(database.sessions, terminal_settings, NullEmail(), failing)
    for _ in range(5):
        await worker.run_once()
        result = (await client.get(f"/api/v1/imports/{import_id}")).json()
        if result["status"] == "failed":
            break
    assert result["status"] == "failed"
    assert result["error_code"] == "IMPORT_PARSE_WORKER_FAILED"


@pytest.mark.integration
async def test_exhausted_export_worker_failure_settles_job_and_cleans_partial_artifact(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "dead-export-worker@example.com")
    created = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "all", "output_kind": "portable_backup", "locale": "en"},
    )
    assert created.status_code == 201
    export_id = created.json()["id"]
    async with database.sessions() as session:
        owner_user_id = await session.scalar(
            select(ExportJob.owner_user_id).where(ExportJob.id == UUID(export_id))
        )
    assert owner_user_id is not None
    artifact_key = f"exports/{owner_user_id}/{export_id}/collection-export.zip"
    storage.objects[artifact_key] = b"unpublished partial archive"

    async def fail_export(*args: object, **kwargs: object) -> str:
        raise OSError("synthetic exporter runtime detail")

    monkeypatch.setattr("scale_model_collection.jobs.generate_export", fail_export)
    terminal_settings = settings.model_copy(
        update={"worker_id": "terminal-export-worker", "worker_max_attempts": 1}
    )
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.kind == "generate_export")
            .values(max_attempts=1)
        )
    worker = Worker(database.sessions, terminal_settings, NullEmail(), storage)
    for _ in range(5):
        await worker.run_once()
        result = (await client.get(f"/api/v1/exports/{export_id}")).json()
        if result["status"] == "failed":
            break

    assert result["status"] == "failed"
    assert result["error_code"] == "EXPORT_GENERATION_FAILED"
    assert artifact_key not in storage.objects


@pytest.mark.integration
async def test_retryable_export_failure_retries_before_settling_export_job(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "retry-export-worker@example.com")
    created = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    export_id = created.json()["id"]

    async def fail_export(*args: object, **kwargs: object) -> str:
        raise OSError("synthetic retryable exporter failure")

    monkeypatch.setattr("scale_model_collection.jobs.generate_export", fail_export)
    retry_settings = settings.model_copy(
        update={"worker_id": "retry-export-worker", "worker_max_attempts": 2}
    )
    worker = Worker(database.sessions, retry_settings, NullEmail(), storage)
    queued_job: BackgroundJob | None = None
    for _ in range(5):
        assert await worker.run_once() is True
        async with database.sessions() as session:
            queued_job = (
                await session.execute(
                    select(BackgroundJob).where(
                        BackgroundJob.idempotency_key == f"export-generate:{export_id}"
                    )
                )
            ).scalar_one()
        if queued_job.attempts == 1:
            break

    export = (await client.get(f"/api/v1/exports/{export_id}")).json()
    assert export["status"] == "queued"
    assert export["error_code"] is None
    assert queued_job is not None
    assert queued_job.status == "retry_wait"
    assert queued_job.attempts == 1


@pytest.mark.integration
async def test_terminal_export_failure_never_overwrites_ready_job(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = phase6_context
    headers = await _register_login(client, database, settings, "ready-export-worker@example.com")
    created = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    export_id = UUID(created.json()["id"])
    async with database.sessions.begin() as session:
        row = await session.get(ExportJob, export_id)
        assert row is not None
        row.status = "ready"
        row.error_code = None
        cleanup_key = await mark_export_terminal_failure(
            session,
            export_id=export_id,
            owner_user_id=row.owner_user_id,
        )
    assert cleanup_key is None
    settled = (await client.get(f"/api/v1/exports/{export_id}")).json()
    assert settled["status"] == "ready"
    assert settled["error_code"] is None


@pytest.mark.integration
async def test_export_expiry_removes_only_artifact_and_denies_new_grant(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "expired-export@example.com")
    created = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    export_id = created.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    expected_expiry = datetime.now(UTC) - timedelta(minutes=1)
    async with database.sessions.begin() as session:
        row = await session.get(ExportJob, UUID(export_id))
        assert row is not None and row.storage_key is not None
        owner_user_id = row.owner_user_id
        storage_key = row.storage_key
        row.expires_at = expected_expiry

    assert (
        await expire_export(
            database.sessions,
            storage,
            export_id=UUID(export_id),
            owner_user_id=owner_user_id,
            expected_expiry=expected_expiry,
        )
        == "export-expired"
    )
    assert storage_key not in storage.objects
    expired = (await client.get(f"/api/v1/exports/{export_id}")).json()
    assert expired["status"] == "expired"
    assert (
        await client.post(f"/api/v1/exports/{export_id}/download-grant", headers=headers)
    ).status_code == 409


@pytest.mark.integration
@pytest.mark.parametrize(
    ("stage", "expected_code"),
    [
        ("preview", "IMPORT_PREVIEW_WORKER_FAILED"),
        ("apply", "IMPORT_APPLY_WORKER_FAILED"),
    ],
)
async def test_exhausted_preview_and_apply_workers_synchronize_import_job(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    expected_code: str,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, f"dead-{stage}@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": f"{stage}.csv"},
    )
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _csv()
    await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )
    mapping = {
        "sheet_name": "CSV",
        "header_row": 1,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.prototype_brand"},
            {"column": 3, "target": "item.condition"},
            {"column": 4, "target": "acquisition.type"},
            {"column": 5, "target": "acquisition.price"},
            {"column": 6, "target": "acquisition.currency"},
            {"column": 7, "target": "category"},
        ],
        "category_values": {
            "Common": {"new_name": "Common"},
            "Late category": {"new_name": "Late"},
        },
    }
    assert (
        await client.put(f"/api/v1/imports/{import_id}/mapping", headers=headers, json=mapping)
    ).status_code == 200

    async def fail_stage(*args: object, **kwargs: object) -> str:
        if stage == "preview":
            raise RuntimeError("synthetic unexpected worker failure with private detail")
        raise OSError("synthetic worker-stage failure with private detail")

    if stage == "apply":
        assert (
            await _run_until(
                database,
                settings,
                storage,
                ImportJob,
                import_id,
                {"ready_to_apply", "failed"},
            )
            == "ready_to_apply"
        )
        ready = (await client.get(f"/api/v1/imports/{import_id}")).json()
        preview_hash = ready["summary"]["preview_hash"]
        await client.post(
            f"/api/v1/imports/{import_id}/approve",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
        await client.post(
            f"/api/v1/imports/{import_id}/apply",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
        monkeypatch.setattr("scale_model_collection.jobs.apply_import", fail_stage)
    else:
        monkeypatch.setattr("scale_model_collection.jobs.preview_import", fail_stage)

    terminal_settings = settings.model_copy(
        update={"worker_id": f"terminal-{stage}-worker", "worker_max_attempts": 1}
    )
    job_kind = "preview_import" if stage == "preview" else "apply_import"
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob).where(BackgroundJob.kind == job_kind).values(max_attempts=1)
        )
    worker = Worker(database.sessions, terminal_settings, NullEmail(), storage)
    assert await worker.run_once()
    result = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert result["status"] == "failed"
    assert result["error_code"] == expected_code
    assert "private detail" not in result["error_code"]


@pytest.mark.integration
async def test_archived_collection_rejects_import_but_remains_exportable(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = phase6_context
    headers = await _register_login(client, database, settings, "archived-transfer@example.com")
    collection = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Archived records"}
    )
    collection_id = collection.json()["id"]
    pending_import = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "before-archive.xlsx"},
    )
    assert pending_import.status_code == 201
    assert (
        await client.post(f"/api/v1/collections/{collection_id}/archive", headers=headers, json={})
    ).status_code == 200

    rejected_import = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "archived.xlsx"},
    )
    assert rejected_import.status_code == 409
    assert rejected_import.json()["detail"]["code"] == "COLLECTION_ARCHIVED_TARGET_FORBIDDEN"

    snapshot = b"archived-target-snapshot"
    async with database.sessions() as session:
        row = await session.get(ImportJob, UUID(pending_import.json()["job"]["id"]))
        assert row is not None
        row.status = "applying"
        row.approved_at = datetime.now(UTC)
        row.approved_snapshot_hash = snapshot
        row.result_summary_json = {"preview_hash": snapshot.hex()}
        await session.commit()
        owner_id = row.owner_user_id
        import_id = row.id
    with pytest.raises(WorkbookRejected, match="IMPORT_TARGET_COLLECTION_INVALID"):
        async with database.sessions.begin() as session:
            await apply_import_snapshot(
                session,
                import_id=import_id,
                owner_user_id=owner_id,
                expected_snapshot_hash=snapshot,
            )

    export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": collection_id},
    )
    assert export.status_code == 201

    racing = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Import/delete race"}
    )
    racing_id = racing.json()["id"]
    created, deleted = await asyncio.gather(
        client.post(
            "/api/v1/imports",
            headers=headers,
            json={"target_collection_id": racing_id, "filename": "race.xlsx"},
        ),
        client.delete(f"/api/v1/collections/{racing_id}", headers=headers),
    )
    assert (created.status_code, deleted.status_code) in {(201, 409), (404, 204)}


@pytest.mark.integration
async def test_import_preview_atomic_exactly_once_export_and_tenant_isolation(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "phase6-owner@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]

    intent = await client.post(
        "/api/v1/imports",
        headers=headers,
        json={"target_collection_id": collection_id, "filename": "reference.xlsx"},
    )
    assert intent.status_code == 201, intent.text
    import_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _xlsx()
    assert (
        await client.post(f"/api/v1/imports/{import_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
        )
        == "mapping_required"
    )

    mapped = await client.put(
        f"/api/v1/imports/{import_id}/mapping",
        headers=headers,
        json={
            "sheet_name": "Reference",
            "header_row": 3,
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "item.production_date"},
                {"column": 3, "target": "category"},
                {"column": 4, "target": "custom-new:serial"},
                {"column": 5, "target": "item.private_notes"},
            ],
            "category_values": {"Rare": {"new_name": "Imported category"}},
            "new_characteristics": [
                {"key": "serial", "name": "Imported serial", "value_type": "text"}
            ],
        },
    )
    assert mapped.status_code == 200, mapped.text
    assert (
        await _run_until(
            database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    preview = await client.get(f"/api/v1/imports/{import_id}/preview")
    assert preview.status_code == 200
    assert [row["normalized"]["item"]["name"] for row in preview.json()["rows"]] == [
        "Same release",
        "Same release",
    ]
    preview_hash = (await client.get(f"/api/v1/imports/{import_id}")).json()["summary"][
        "preview_hash"
    ]
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/approve",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/imports/{import_id}/apply",
            headers=headers,
            json={"preview_hash": preview_hash},
        )
    ).status_code == 200
    assert (
        await _run_until(database, settings, storage, ImportJob, import_id, {"completed", "failed"})
        == "completed"
    )
    completed_import = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert completed_import["summary"] == {
        **completed_import["summary"],
        "applied": 2,
        "categories_created": 1,
        "characteristics_created": 1,
        "ignored_columns": 0,
    }
    async with database.sessions() as session:
        imported_count = await session.scalar(
            select(func.count())
            .select_from(CollectionItem)
            .where(CollectionItem.name == "Same release")
        )
    assert imported_count == 2
    repeated = await client.post(
        f"/api/v1/imports/{import_id}/apply",
        headers=headers,
        json={"preview_hash": preview_hash},
    )
    assert repeated.status_code == 200 and repeated.json()["status"] == "completed"

    original = b"byte-for-byte-original-photo"
    async with database.sessions.begin() as session:
        owner_item = (
            (
                await session.execute(
                    select(CollectionItem).where(CollectionItem.name == "Same release")
                )
            )
            .scalars()
            .first()
        )
        assert owner_item is not None
        long_private_notes = "Длинные личные заметки ж" * 4_000
        owner_item.private_notes = long_private_notes
        owner_item.colour_hex = "#1A2B3C"
        session.add(
            CollectionItemExchangeOffer(
                owner_user_id=owner_item.owner_user_id,
                collection_item_id=owner_item.id,
            )
        )
        photo_id = uuid4()
        original_key = f"originals/{owner_item.owner_user_id}/{photo_id}/original"
        storage.objects[original_key] = original
        session.add(
            Media(
                id=photo_id,
                owner_user_id=owner_item.owner_user_id,
                collection_item_id=owner_item.id,
                quarantine_storage_key=f"quarantine/{owner_item.owner_user_id}/{photo_id}/upload",
                original_storage_key=original_key,
                original_filename="phone.heic",
                declared_media_type="image/heic",
                detected_media_type="image/heic",
                byte_size=len(original),
                width=100,
                height=100,
                processing_status="ready",
                upload_expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
        session.add_all(
            [
                PackagingRecord(
                    owner_user_id=owner_item.owner_user_id,
                    collection_item_id=owner_item.id,
                    presence="present",
                    kind="original",
                    condition="damaged",
                    acquired_start=datetime(2024, 1, 1, tzinfo=UTC).date(),
                    acquired_precision="exact_day",
                    description="Original packaging — damaged",
                ),
                PackagingRecord(
                    owner_user_id=owner_item.owner_user_id,
                    collection_item_id=owner_item.id,
                    presence="present",
                    kind="replacement",
                    condition="normal",
                    acquired_start=datetime(2025, 1, 1, tzinfo=UTC).date(),
                    acquired_precision="exact_day",
                    description="Replacement packaging",
                ),
            ]
        )
        disposition = Disposition(
            owner_user_id=owner_item.owner_user_id,
            collection_item_id=owner_item.id,
            kind="other",
            occurred_start=datetime(2026, 1, 1, tzinfo=UTC).date(),
            occurred_precision="exact_day",
            prior_holding_role=owner_item.holding_role,
        )
        owner_item.lifecycle_status = "disposed"
        session.add(disposition)
        fulfilled_without_item = WishlistItem(
            user_id=owner_item.owner_user_id,
            name="Fulfilled item already purged",
            priority="normal",
            fulfilled_at=utcnow(),
            fulfilled_collection_item_id=None,
            notes="Fulfilment provenance survives without the physical item link",
        )
        session.add(fulfilled_without_item)
        exported_tag = Tag(
            owner_user_id=owner_item.owner_user_id,
            name="Избранное",
            normalized_name="избранное",
        )
        formula_tag = Tag(
            owner_user_id=owner_item.owner_user_id,
            name="=SUM(1,1)",
            normalized_name="=sum(1,1)",
        )
        unused_tag = Tag(
            owner_user_id=owner_item.owner_user_id,
            name="Unused private Tag",
            normalized_name="unused private tag",
        )
        session.add_all([exported_tag, formula_tag, unused_tag])
        await session.flush()
        session.add_all(
            [
                CollectionItemTag(
                    owner_user_id=owner_item.owner_user_id,
                    collection_item_id=owner_item.id,
                    tag_id=exported_tag.id,
                ),
                CollectionItemTag(
                    owner_user_id=owner_item.owner_user_id,
                    collection_item_id=owner_item.id,
                    tag_id=formula_tag.id,
                ),
            ]
        )
        await session.flush()
        fulfilled_without_item_id = fulfilled_without_item.id
        exported_tag_ids = {str(exported_tag.id), str(formula_tag.id)}
        unused_tag_id = str(unused_tag.id)

    export = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    assert export.status_code == 201
    export_id = export.json()["id"]
    tables, *_snapshot_metadata = await _snapshot(
        database.sessions,
        export_id=UUID(export_id),
        owner_user_id=owner_item.owner_user_id,
    )
    exported_wishlist = next(
        row for row in tables["Wishlist"] if row["id"] == str(fulfilled_without_item_id)
    )
    assert exported_wishlist["fulfilled_at"] is not None
    assert exported_wishlist["fulfilled_collection_item_id"] is None
    assert tables["PrivacySettings"] == [{"wishlist_visibility": "private"}]
    assert all(row["visibility"] == "private" for row in tables["Collections"])
    assert all(row["visibility"] == "private" for row in tables["CollectionItems"])
    assert len(tables["CollectionItemExchangeOffers"]) == 1
    assert set(tables["CollectionItemExchangeOffers"][0]) == {
        "collection_item_id",
        "created_at",
        "updated_at",
    }
    exported_packaging = [
        row for row in tables["Packaging"] if row["collection_item_id"] == str(owner_item.id)
    ]
    assert len(exported_packaging) == 2
    assert {(row["presence"], row["kind"], row["condition"]) for row in exported_packaging} == {
        ("present", "original", "damaged"),
        ("present", "replacement", "normal"),
    }
    assert all(row["status"] == row["presence"] for row in exported_packaging)
    assert any(row["kind"] == "other" for row in tables["Dispositions"])
    assert {str(row["id"]) for row in tables["Tags"]} == exported_tag_ids | {unused_tag_id}
    assert {str(row["tag_id"]) for row in tables["ItemTags"]} == exported_tag_ids
    assert all(row["created_at"] for row in tables["ItemTags"])
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    exported = (await client.get(f"/api/v1/exports/{export_id}")).json()
    assert (
        await generate_export(
            database.sessions,
            storage,
            settings,
            export_id=UUID(export_id),
            owner_user_id=owner_item.owner_user_id,
        )
        == "export-ready"
    )
    archive_bytes = next(
        body
        for key, body in storage.objects.items()
        if key.endswith(f"{export_id}/collection-export.zip")
    )
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        names = set(archive.namelist())
        assert {"manifest.json", "data.json", "collection.xlsx"} <= names
        portable_data = json.loads(archive.read("data.json").decode("utf-8"))
        assert portable_data["format"] == "scale-model-collection-portable-data"
        assert portable_data["version"] == "1.3"
        exported_item = next(
            row
            for row in portable_data["tables"]["CollectionItems"]
            if row["id"] == str(owner_item.id)
        )
        assert exported_item["private_notes"] == long_private_notes
        assert exported_item["colour_hex"] == "#1A2B3C"
        assert any(
            row["colour_hex"] is None
            for row in portable_data["tables"]["CollectionItems"]
            if row["id"] != str(owner_item.id)
        )
        assert portable_data["tables"] == tables
        photo_name = next(name for name in names if name.startswith("photos/"))
        assert archive.read(photo_name) == original
        assert not any(name.startswith(("/", "../")) or "/../" in name for name in names)
        with zipfile.ZipFile(BytesIO(archive.read("collection.xlsx"))) as workbook_archive:
            workbook_xml = workbook_archive.read("xl/workbook.xml")
            assert b"Wishlist" in workbook_xml
            portable_metadata = archive.read("manifest.json") + b"".join(
                workbook_archive.read(name)
                for name in workbook_archive.namelist()
                if name.endswith(".xml")
            )
            assert b"password_hash" not in portable_metadata
            assert b"session" not in portable_metadata.lower()
            assert b"storage_key" not in portable_metadata
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["version"] == "1.3"
        assert manifest["canonical_data"] == "data.json"
        assert manifest["convenience_workbook"] == "collection.xlsx"
        for path in ("data.json", "collection.xlsx", photo_name):
            body = archive.read(path)
            assert manifest["file_integrity"][path] == {
                "byte_size": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
            }
    assert exported["manifest"]["version"] == "1.3"
    grant = await client.post(f"/api/v1/exports/{export_id}/download-grant", headers=headers)
    assert grant.status_code == 200 and "signed=1" in grant.json()["url"]

    selected_export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": collection_id},
    )
    assert selected_export.status_code == 201
    selected_export_id = selected_export.json()["id"]
    selected_tables, *_ = await _snapshot(
        database.sessions,
        export_id=UUID(selected_export_id),
        owner_user_id=owner_item.owner_user_id,
    )
    assert {str(row["id"]) for row in selected_tables["Tags"]} == exported_tag_ids
    assert {str(row["tag_id"]) for row in selected_tables["ItemTags"]} == exported_tag_ids
    assert (
        await _run_until(
            database,
            settings,
            storage,
            ExportJob,
            selected_export_id,
            {"ready", "failed"},
        )
        == "ready"
    )
    selected_archive = storage.objects[
        f"exports/{owner_item.owner_user_id}/{selected_export_id}/collection-export.zip"
    ]
    with zipfile.ZipFile(BytesIO(selected_archive)) as archive:
        selected_data = json.loads(archive.read("data.json").decode("utf-8"))
        assert selected_data["scope"] == "collection"
        assert selected_data["collection_id"] == collection_id
        assert "Wishlist" not in selected_data["tables"]
        assert "PrivacySettings" not in selected_data["tables"]
        assert {row["id"] for row in selected_data["tables"]["Tags"]} == exported_tag_ids
        with zipfile.ZipFile(BytesIO(archive.read("collection.xlsx"))) as workbook_archive:
            assert b"Wishlist" not in workbook_archive.read("xl/workbook.xml")

    readable_export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "all", "output_kind": "readable_xlsx", "locale": "ru"},
    )
    assert readable_export.status_code == 201
    readable_export_id = readable_export.json()["id"]
    assert (
        await _run_until(
            database,
            settings,
            storage,
            ExportJob,
            readable_export_id,
            {"ready", "failed"},
        )
        == "ready"
    )
    readable_bytes = storage.objects[
        f"exports/{owner_item.owner_user_id}/{readable_export_id}/collection-readable.xlsx"
    ]
    with zipfile.ZipFile(BytesIO(readable_bytes)) as workbook_archive:
        workbook_xml = workbook_archive.read("xl/workbook.xml")
        assert "Коллекция".encode() in workbook_xml
        document_xml = b"".join(
            workbook_archive.read(name)
            for name in workbook_archive.namelist()
            if name.endswith(".xml")
        )
        assert b"owner_user_id" not in document_xml
        assert str(owner_item.id).encode() not in document_xml
        assert "В собственности".encode() in document_xml
        assert "Теги".encode() in document_xml
        assert "Избранное".encode() in document_xml
        assert b"<f>" not in document_xml
    readable_grant = await client.post(
        f"/api/v1/exports/{readable_export_id}/download-grant", headers=headers
    )
    assert readable_grant.status_code == 200
    assert readable_grant.json()["filename"] == "collection-readable.xlsx"
    readable_status = (await client.get(f"/api/v1/exports/{readable_export_id}")).json()
    assert readable_status["output_kind"] == "readable_xlsx"
    assert readable_status["manifest"]["photos_included"] is False

    storage.objects[original_key] = original + b"changed"
    changed_original_export = await client.post(
        "/api/v1/exports", headers=headers, json={"scope": "all"}
    )
    changed_export_id = changed_original_export.json()["id"]
    assert (
        await _run_until(
            database,
            settings,
            storage,
            ExportJob,
            changed_export_id,
            {"ready", "failed"},
        )
        == "failed"
    )
    assert (await client.get(f"/api/v1/exports/{changed_export_id}")).json()[
        "error_code"
    ] == "EXPORT_ORIGINAL_INTEGRITY"
    storage.objects[original_key] = original

    size_limit_export = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    size_limit_export_id = size_limit_export.json()["id"]
    limited_settings = settings.model_copy(update={"export_max_original_bytes": len(original) - 1})
    assert (
        await generate_export(
            database.sessions,
            storage,
            limited_settings,
            export_id=UUID(size_limit_export_id),
            owner_user_id=owner_item.owner_user_id,
        )
        == "rejected:EXPORT_ORIGINAL_SIZE_LIMIT"
    )
    assert (await client.get(f"/api/v1/exports/{size_limit_export_id}")).json()[
        "error_code"
    ] == "EXPORT_ORIGINAL_SIZE_LIMIT"

    del storage.objects[original_key]
    missing_original_export = await client.post(
        "/api/v1/exports", headers=headers, json={"scope": "all"}
    )
    missing_export_id = missing_original_export.json()["id"]
    assert (
        await _run_until(
            database,
            settings,
            storage,
            ExportJob,
            missing_export_id,
            {"ready", "failed"},
        )
        == "failed"
    )
    assert (await client.get(f"/api/v1/exports/{missing_export_id}")).json()["error_code"] == (
        "EXPORT_ORIGINAL_MISSING"
    )
    assert not any(
        key.endswith(f"{missing_export_id}/collection-export.zip") for key in storage.objects
    )

    app = client._transport.app  # type: ignore[attr-defined]
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other:
        other_headers = await _register_login(other, database, settings, "phase6-other@example.com")
        assert (await other.get(f"/api/v1/imports/{import_id}")).status_code == 404
        assert (await other.get(f"/api/v1/exports/{export_id}")).status_code == 404
        assert (
            await other.post(f"/api/v1/exports/{export_id}/download-grant", headers=other_headers)
        ).status_code == 404


@pytest.mark.integration
async def test_portable_v13_legacy_item_without_issue_number_restores_null(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "legacy-issue@example.com")
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    created = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": "Legacy issue-less model",
            "issue_number": "A-007",
            "series": "Issue 42 must not be inferred",
        },
    )
    assert created.status_code == 201, created.text
    export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": collection_id},
    )
    assert export.status_code == 201, export.text
    export_id = export.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    async with database.sessions() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == UUID(collection_id))
        )
    assert owner_id is not None
    current = storage.objects[f"exports/{owner_id}/{export_id}/collection-export.zip"]
    with zipfile.ZipFile(BytesIO(current)) as archive:
        data = json.loads(archive.read("data.json"))
    data["tables"]["CollectionItems"][0].pop("issue_number")
    legacy = _portable_with_data(current, data)

    completed = await _restore_portable_archive(
        client, database, settings, storage, headers, legacy
    )
    restored_collection_id = completed["result"]["collection_ids"][0]  # type: ignore[index]
    restored = await client.get(f"/api/v1/collections/{restored_collection_id}/items")
    assert restored.status_code == 200, restored.text
    item = next(row for row in restored.json()["items"] if row["name"] == "Legacy issue-less model")
    assert item["issue_number"] is None
    assert item["series"] == "Issue 42 must not be inferred"


@pytest.mark.integration
async def test_backup_skips_final_deletions_before_cleanup(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "backup-trash@example.com")
    collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == collection_id)
        )
        now = utcnow()
        for name, deadline in (("recoverable", now + timedelta(days=29)), ("purged", now)):
            session.add(
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name=name,
                    lifecycle_status="owned",
                    holding_role="collection",
                    visibility="private",
                    deleted_at=now - timedelta(days=1),
                    purge_after=deadline,
                    deletion_generation_id=uuid4(),
                )
            )

    result = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    assert result.status_code == 201
    job_id = result.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, job_id, {"ready", "failed"})
        == "ready"
    )
    archive_bytes = storage.objects[f"exports/{owner_id}/{job_id}/collection-export.zip"]
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        tables = json.loads(archive.read("data.json"))["tables"]
    assert [row["name"] for row in tables["CollectionItems"]] == ["recoverable"]


@pytest.mark.integration
async def test_portable_v13_restore_round_trip_photos_duplicates_and_tenant_isolation(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "restore-owner@example.com")
    default_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    source_collection_id = uuid4()
    original_photo = _jpeg("navy")
    second_photo = _jpeg("gold")
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == default_collection_id)
        )
        catalogue = CatalogueMutationService(session)
        maker = await catalogue.create_manufacturer(f"Backup maker {uuid4().hex}")
        model = await catalogue.create_item(manufacturer_id=maker.id, name="Exported model")
        catalogue_id = model.id
        selection = {
            "item_id": str(catalogue_id),
            "generation_key": "numbered",
            "generation": {"ru": "Номерные", "en": "Numbered"},
            "execution_id": "guide-civilian",
            "execution": {"ru": "Гражданское", "en": "Civilian"},
            "colour_id": "guide-blue",
            "colour": {"ru": "Синий", "en": "Blue"},
        }
        assert owner_id is not None
        session.add(
            Collection(
                id=source_collection_id,
                owner_user_id=owner_id,
                name="Round-trip source",
                slug="round-trip-source",
                is_default=False,
                visibility="private",
                showcase_image_mode="selected_photos",
            )
        )
        await session.flush()
        category = CollectionCategory(
            collection_id=source_collection_id,
            owner_user_id=owner_id,
            name="Die-cast",
            sort_order=1,
        )
        definition = CharacteristicDefinition(
            collection_id=source_collection_id,
            owner_user_id=owner_id,
            name="Shelf code",
            value_type="text",
            sort_order=1,
        )
        tag = Tag(owner_user_id=owner_id, name="Round trip", normalized_name="round trip")
        session.add_all([category, definition, tag])
        await session.flush()
        items: list[CollectionItem] = []
        for index in range(22):
            item = CollectionItem(
                owner_user_id=owner_id,
                collection_id=source_collection_id,
                catalogue_item_id=catalogue_id if index == 0 else None,
                catalogue_selection=selection if index == 0 else None,
                name="Duplicate physical model" if index < 2 else f"Round-trip item {index}",
                lifecycle_status="sold" if index == 21 else "owned",
                holding_role="duplicate" if index == 1 else "collection",
                visibility="private",
                category_id=category.id if index == 0 else None,
                private_notes=f"private-{index}",
                scale="1:43",
                issue_number="007" if index == 0 else None,
            )
            session.add(item)
            items.append(item)
        await session.flush()
        old_deleted_at = utcnow() - timedelta(days=10)
        old_purge_after = old_deleted_at + timedelta(days=30)
        source_owned_generation = uuid4()
        source_terminal_generation = uuid4()
        items[20].deleted_at = old_deleted_at
        items[20].purge_after = old_purge_after
        items[20].deletion_generation_id = source_owned_generation
        items[21].archived_at = datetime(2024, 1, 2, tzinfo=UTC)
        items[21].deleted_at = old_deleted_at
        items[21].purge_after = old_purge_after
        items[21].deletion_generation_id = source_terminal_generation
        session.add_all(
            [
                Acquisition(
                    collection_item_id=items[0].id,
                    owner_user_id=owner_id,
                    acquisition_type="purchase",
                    date_start=datetime(2024, 1, 1, tzinfo=UTC).date(),
                    date_precision="exact_day",
                    price="1200.50",
                    currency="RUB",
                ),
                Acquisition(
                    collection_item_id=items[1].id,
                    owner_user_id=owner_id,
                    acquisition_type="purchase",
                    date_start=datetime(2024, 2, 1, tzinfo=UTC).date(),
                    date_end=datetime(2024, 2, 29, tzinfo=UTC).date(),
                    date_precision="month",
                    price="25.00",
                    currency="EUR",
                ),
                Acquisition(
                    collection_item_id=items[2].id,
                    owner_user_id=owner_id,
                    acquisition_type="gift",
                    date_precision="unknown",
                    price=None,
                    currency=None,
                ),
                PackagingRecord(
                    collection_item_id=items[0].id,
                    owner_user_id=owner_id,
                    presence="present",
                    kind="original",
                    condition="normal",
                    acquired_precision="unknown",
                ),
                ItemCharacteristicValue(
                    collection_item_id=items[0].id,
                    definition_id=definition.id,
                    collection_id=source_collection_id,
                    owner_user_id=owner_id,
                    value_json="A-01",
                ),
                CollectionItemTag(
                    collection_item_id=items[0].id,
                    tag_id=tag.id,
                    owner_user_id=owner_id,
                ),
                Valuation(
                    collection_item_id=items[0].id,
                    owner_user_id=owner_id,
                    valued_start=datetime(2025, 1, 1, tzinfo=UTC).date(),
                    valued_end=datetime(2025, 12, 31, tzinfo=UTC).date(),
                    valued_precision="year",
                    amount="1750.00",
                    currency="RUB",
                ),
                CustomEvent(
                    collection_item_id=items[0].id,
                    owner_user_id=owner_id,
                    event_type="note",
                    occurred_start=datetime(2025, 3, 1, tzinfo=UTC).date(),
                    occurred_end=datetime(2025, 3, 31, tzinfo=UTC).date(),
                    occurred_precision="month",
                    title="Inspected",
                ),
                Disposition(
                    collection_item_id=items[21].id,
                    owner_user_id=owner_id,
                    kind="sale",
                    occurred_start=datetime(2026, 1, 2, tzinfo=UTC).date(),
                    occurred_precision="exact_day",
                    amount="3000",
                    currency="RUB",
                    prior_holding_role="collection",
                ),
            ]
        )
        media_ids = [uuid4(), uuid4()]
        for media_id, body, order, primary in (
            (media_ids[0], original_photo, 0, True),
            (media_ids[1], second_photo, 1, False),
        ):
            key = f"originals/{owner_id}/{media_id}/original"
            storage.objects[key] = body
            session.add(
                Media(
                    id=media_id,
                    owner_user_id=owner_id,
                    collection_item_id=items[0].id,
                    quarantine_storage_key=f"quarantine/{owner_id}/{media_id}/upload",
                    original_storage_key=key,
                    original_filename="same-name.jpg",
                    frame_x=0 if primary else None,
                    frame_y=75 if primary else None,
                    declared_media_type="image/jpeg",
                    detected_media_type="image/jpeg",
                    byte_size=len(body),
                    width=120,
                    height=80,
                    processing_status="ready",
                    sort_order=order,
                    is_primary=primary,
                    upload_expires_at=datetime.now(UTC) + timedelta(hours=1),
                )
            )

    source_export = await client.post("/api/v1/exports", headers=headers, json={"scope": "all"})
    assert source_export.status_code == 201, source_export.text
    source_export_id = source_export.json()["id"]
    assert (
        await _run_until(
            database, settings, storage, ExportJob, source_export_id, {"ready", "failed"}
        )
        == "ready"
    )
    archive_bytes = storage.objects[f"exports/{owner_id}/{source_export_id}/collection-export.zip"]
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        source_data = json.loads(archive.read("data.json"))
    assert all("showcase_image_mode" not in row for row in source_data["tables"]["Collections"])
    source_items = [
        row
        for row in source_data["tables"]["CollectionItems"]
        if row["collection_id"] == str(source_collection_id)
    ]
    assert len(source_items) == 22
    assert [row["catalogue_selection"] for row in source_items if row["catalogue_item_id"]] == [
        selection
    ]
    assert (
        next(row for row in source_items if row["private_notes"] == "private-0")["issue_number"]
        == "007"
    )

    for property_row in source_data["tables"]["Collections"]:
        property_row["showcase_image_mode"] = "invalid-portable-field"
    archive_bytes = _portable_with_data(archive_bytes, source_data)
    intent = await client.post("/api/v1/restores", headers=headers, json={"filename": "backup.zip"})
    assert intent.status_code == 201, intent.text
    restore_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = archive_bytes
    assert (
        await client.post(f"/api/v1/restores/{restore_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"ready_to_apply", "failed"},
        )
        == "ready_to_apply"
    )
    preview = (await client.get(f"/api/v1/restores/{restore_id}")).json()
    assert preview["preview"]["counts"]["CollectionItems"] == 22
    assert preview["preview"]["existing_items"] == 22
    assert preview["preview"]["already_restored"] is False
    assert preview["preview"]["sections"]["trash"] == 2
    assert sum(preview["preview"]["sections"].values()) == 22
    assert preview["preview"]["photos"] == 2
    assert preview["preview"]["publication_policy"] == "new_private_collections"
    apply = await client.post(
        f"/api/v1/restores/{restore_id}/apply",
        headers=headers,
        json={"source_sha256": preview["source_sha256"]},
    )
    assert apply.status_code == 200, apply.text
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"completed", "failed"},
        )
        == "completed"
    )
    completed = (await client.get(f"/api/v1/restores/{restore_id}")).json()
    assert completed["result"]["collections_created"] == 2
    assert completed["result"]["items_created"] == 22
    assert completed["result"]["photos_restored"] == 2
    assert (
        await client.post(
            f"/api/v1/restores/{restore_id}/apply",
            headers=headers,
            json={"source_sha256": preview["source_sha256"]},
        )
    ).json()["status"] == "completed"

    # Re-uploading the web bundle must not recreate rows already restored from its inner ZIP.
    package = BytesIO()
    with zipfile.ZipFile(package, "w") as outer:
        outer.writestr("backup.zip", archive_bytes)
        outer.writestr("report.pdf", b"view only")
    again = await client.post("/api/v1/restores", headers=headers, json={"filename": "web.zip"})
    second = again.json()["job"]["id"]
    storage.objects[again.json()["upload"]["fields"]["key"]] = package.getvalue()
    assert (
        await client.post(f"/api/v1/restores/{second}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database, settings, storage, PortableRestoreJob, second, {"ready_to_apply", "failed"}
        )
        == "ready_to_apply"
    )
    repeated = (await client.get(f"/api/v1/restores/{second}")).json()
    assert repeated["preview"]["already_restored"] is True
    assert repeated["source_sha256"] == preview["source_sha256"]
    rejected = await client.post(
        f"/api/v1/restores/{second}/apply",
        headers=headers,
        json={"source_sha256": repeated["source_sha256"]},
    )
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "RESTORE_ALREADY_APPLIED"

    restored_collection_ids = [UUID(value) for value in completed["result"]["collection_ids"]]
    async with database.sessions() as session:
        restored_collections = list(
            (
                await session.execute(
                    select(Collection).where(Collection.id.in_(restored_collection_ids))
                )
            )
            .scalars()
            .all()
        )
        assert all(
            row.owner_user_id == owner_id
            and row.visibility == "private"
            and row.showcase_image_mode == "catalogue_only"
            for row in restored_collections
        )
        restored_source = next(
            row for row in restored_collections if row.name.startswith("Round-trip source")
        )
        restored_items = list(
            (
                await session.execute(
                    select(CollectionItem).where(CollectionItem.collection_id == restored_source.id)
                )
            )
            .scalars()
            .all()
        )
        assert len(restored_items) == 22
        assert [item.catalogue_selection for item in restored_items if item.catalogue_item_id] == [
            selection
        ]
        assert all(
            item.catalogue_selection is None
            for item in restored_items
            if not item.catalogue_item_id
        )
        assert sum(item.name == "Duplicate physical model" for item in restored_items) == 2
        assert next(
            item for item in restored_items if item.private_notes == "private-0"
        ).issue_number == ("007")
        assert all(
            item.id not in {UUID(row["id"]) for row in source_items} for item in restored_items
        )
        restored_owned_deleted = next(
            item for item in restored_items if item.private_notes == "private-20"
        )
        restored_terminal_deleted = next(
            item for item in restored_items if item.private_notes == "private-21"
        )
        assert restored_owned_deleted.lifecycle_status == "owned"
        assert restored_owned_deleted.archived_at is None
        assert restored_terminal_deleted.lifecycle_status == "sold"
        assert restored_terminal_deleted.archived_at is not None
        for restored_deleted, source_generation in (
            (restored_owned_deleted, source_owned_generation),
            (restored_terminal_deleted, source_terminal_generation),
        ):
            assert restored_deleted.deleted_at is not None
            assert restored_deleted.purge_after is not None
            assert restored_deleted.deleted_at > old_deleted_at
            assert restored_deleted.purge_after - restored_deleted.deleted_at == timedelta(days=30)
            assert restored_deleted.deletion_generation_id is not None
            assert restored_deleted.deletion_generation_id != source_generation
        purge_jobs = list(
            (
                await session.execute(
                    select(BackgroundJob).where(
                        BackgroundJob.kind == "purge_collection_item",
                        BackgroundJob.idempotency_key.in_(
                            [
                                "collection_item:"
                                f"{restored_owned_deleted.id}:generation:"
                                f"{restored_owned_deleted.deletion_generation_id}",
                                "collection_item:"
                                f"{restored_terminal_deleted.id}:generation:"
                                f"{restored_terminal_deleted.deletion_generation_id}",
                            ]
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(purge_jobs) == 2
        restored_media = list(
            (
                await session.execute(
                    select(Media).where(
                        Media.owner_user_id == owner_id,
                        Media.original_storage_key.like(f"restores/{owner_id}/{restore_id}/%"),
                    )
                )
            )
            .scalars()
            .all()
        )
        assert [row.original_filename for row in restored_media] == [
            "same-name.jpg",
            "same-name.jpg",
        ]
        assert len({row.id for row in restored_media}) == 2
        assert {(row.is_primary, row.frame_x, row.frame_y) for row in restored_media} == {
            (True, 0, 75),
            (False, None, None),
        }
        assert {storage.objects[str(row.original_storage_key)] for row in restored_media} == {
            original_photo,
            second_photo,
        }

    profile = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": "portable-showcase",
            "display_name": "Restored photo collector",
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert profile.status_code == 201, profile.text
    restored_photo = restored_media[0]
    item_path = f"/api/v1/privacy/items/{restored_photo.collection_item_id}"
    collection_path = f"/api/v1/privacy/collections/{restored_source.id}"
    for path, props in (
        (collection_path, {"image_mode": "selected_photos"}),
        (item_path, {}),
    ):
        current = (await client.get(path)).json()
        result = await client.put(
            path,
            headers=headers,
            json={"visibility": "public", "expected_updated_at": current["updated_at"], **props},
        )
        assert result.status_code == 200, result.text
    selections = f"{item_path}/public-photos"
    previous = (await client.get(selections)).json()
    assert previous["selected_media_ids"] == []
    selected = await client.put(
        selections,
        headers=headers,
        json={
            "collection_id": previous["collection_id"],
            "expected_updated_at": previous["updated_at"],
            "selected_media_ids": [str(restored_photo.id)],
            "cover_media_id": str(restored_photo.id),
        },
    )
    assert selected.status_code == 200, selected.text
    app = client._transport.app  # type: ignore[attr-defined]
    public_item = (
        f"/api/v1/public-profiles/portable-showcase/items/{restored_photo.collection_item_id}"
    )
    published = await client.get(public_item)
    assert published.status_code == 200, published.text
    photo_url = published.json()["selected_photo"]["url"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest:
        for path in (public_item, photo_url):
            assert (await guest.get(path)).status_code == 401

    roundtrip_export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": str(restored_source.id)},
    )
    roundtrip_export_id = roundtrip_export.json()["id"]
    assert (
        await _run_until(
            database,
            settings,
            storage,
            ExportJob,
            roundtrip_export_id,
            {"ready", "failed"},
        )
        == "ready"
    )
    roundtrip_bytes = storage.objects[
        f"exports/{owner_id}/{roundtrip_export_id}/collection-export.zip"
    ]
    with zipfile.ZipFile(BytesIO(roundtrip_bytes)) as archive:
        roundtrip_data = json.loads(archive.read("data.json"))
        assert len(roundtrip_data["tables"]["CollectionItems"]) == 22
        assert len(roundtrip_data["tables"]["Media"]) == 2
        assert sorted(
            (
                row["name"],
                row["lifecycle_status"],
                row["holding_role"],
                row["private_notes"],
                row["issue_number"],
            )
            for row in roundtrip_data["tables"]["CollectionItems"]
        ) == sorted(
            (
                row["name"],
                row["lifecycle_status"],
                row["holding_role"],
                row["private_notes"],
                row["issue_number"],
            )
            for row in source_items
        )
        photo_paths = [row["archive_path"] for row in roundtrip_data["tables"]["Media"]]
        assert {hashlib.sha256(archive.read(path)).hexdigest() for path in photo_paths} == {
            hashlib.sha256(original_photo).hexdigest(),
            hashlib.sha256(second_photo).hexdigest(),
        }

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other:
        reader_headers = await _register_login(
            other, database, settings, "restore-other@example.com"
        )
        assert (await other.get(f"/api/v1/restores/{restore_id}")).status_code == 404
        assert (await other.get(f"/api/v1/collections/{restored_source.id}")).status_code == 404
        for path in (public_item, photo_url):
            denied = await other.get(path)
            assert denied.status_code == 403
            assert denied.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"

        await publish_profile(other, reader_headers)
        item = await other.get(public_item)
        assert item.status_code == 200, item.text
        assert item.json()["selected_photo"]["url"] == photo_url
        photo = await other.get(photo_url)
        assert photo.status_code == 200 and photo.headers["content-type"] == "image/webp"
        assert (await other.get(selections)).status_code == 404

        # Revoking visibility must also retire an already issued public photo URL.
        current = (await client.get(item_path)).json()
        hidden = await client.put(
            item_path,
            headers=headers,
            json={"visibility": "private", "expected_updated_at": current["updated_at"]},
        )
        assert hidden.status_code == 200, hidden.text
        for path in (public_item, photo_url):
            assert (await other.get(path)).status_code == 404


@pytest.mark.integration
async def test_portable_apply_commit_boundary_is_atomic_and_retry_preserves_deleted_media(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "restore-boundary@example.com")
    source_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    source_item_id = uuid4()
    source_media_id = uuid4()
    source_body = _jpeg("purple")
    old_deleted_at = utcnow() - timedelta(days=10)
    old_purge_after = old_deleted_at + timedelta(days=30)
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == source_collection_id)
        )
        assert owner_id is not None
        source_key = f"originals/{owner_id}/{source_media_id}/original"
        storage.objects[source_key] = source_body
        session.add(
            CollectionItem(
                id=source_item_id,
                owner_user_id=owner_id,
                collection_id=source_collection_id,
                name="Deleted source with photo",
                lifecycle_status="owned",
                holding_role="collection",
                visibility="private",
                deleted_at=old_deleted_at,
                purge_after=old_purge_after,
                deletion_generation_id=uuid4(),
            )
        )
        session.add(
            Media(
                id=source_media_id,
                owner_user_id=owner_id,
                collection_item_id=source_item_id,
                quarantine_storage_key=f"quarantine/{owner_id}/{source_media_id}/consumed",
                original_storage_key=source_key,
                original_filename="deleted-source.jpg",
                declared_media_type="image/jpeg",
                detected_media_type="image/jpeg",
                byte_size=len(source_body),
                width=120,
                height=80,
                processing_status="ready",
                sort_order=0,
                is_primary=True,
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )

    export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": str(source_collection_id)},
    )
    assert export.status_code == 201, export.text
    export_id = export.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    archive_bytes = storage.objects[f"exports/{owner_id}/{export_id}/collection-export.zip"]

    intent = await client.post(
        "/api/v1/restores", headers=headers, json={"filename": "deleted-boundary.zip"}
    )
    assert intent.status_code == 201, intent.text
    restore_id = intent.json()["job"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = archive_bytes
    assert (
        await client.post(f"/api/v1/restores/{restore_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"ready_to_apply", "failed"},
        )
        == "ready_to_apply"
    )
    preview = (await client.get(f"/api/v1/restores/{restore_id}")).json()

    original_apply_database = portable_restore_module._apply_database
    injected = False

    async def interrupt_after_atomic_commit(*args: object, **kwargs: object) -> dict[str, object]:
        nonlocal injected
        result = await original_apply_database(*args, **kwargs)  # type: ignore[arg-type]
        if not injected:
            injected = True
            raise RuntimeError("fault after atomic Portable commit")
        return result

    monkeypatch.setattr(
        portable_restore_module,
        "_apply_database",
        interrupt_after_atomic_commit,
    )
    apply = await client.post(
        f"/api/v1/restores/{restore_id}/apply",
        headers=headers,
        json={"source_sha256": preview["source_sha256"]},
    )
    assert apply.status_code == 200, apply.text
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            restore_id,
            {"completed", "failed"},
        )
        == "completed"
    )
    assert injected
    repeated = await client.post(
        f"/api/v1/restores/{restore_id}/apply",
        headers=headers,
        json={"source_sha256": preview["source_sha256"]},
    )
    assert repeated.status_code == 200
    assert repeated.json()["status"] == RestoreStatus.COMPLETED

    completed = (await client.get(f"/api/v1/restores/{restore_id}")).json()
    restored_collection_id = UUID(completed["result"]["collection_ids"][0])
    async with database.sessions() as session:
        restored_items = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.collection_id == restored_collection_id)
            )
        )
        assert len(restored_items) == 1
        restored_item = restored_items[0]
        assert restored_item.id != source_item_id
        assert restored_item.deleted_at is not None
        assert restored_item.deleted_at > old_deleted_at
        assert restored_item.purge_after == restored_item.deleted_at + timedelta(days=30)
        assert restored_item.deletion_generation_id is not None
        purge_jobs = list(
            await session.scalars(
                select(BackgroundJob).where(
                    BackgroundJob.kind == "purge_collection_item",
                    BackgroundJob.idempotency_key == "collection_item:"
                    f"{restored_item.id}:generation:{restored_item.deletion_generation_id}",
                )
            )
        )
        assert len(purge_jobs) == 1
        restored_media = list(
            await session.scalars(select(Media).where(Media.collection_item_id == restored_item.id))
        )
        assert len(restored_media) == 1
        assert restored_media[0].original_storage_key is not None
        assert storage.objects[restored_media[0].original_storage_key] == source_body


@pytest.mark.integration
@pytest.mark.parametrize(
    "phase6_context",
    ["memory", "s3"],
    indirect=True,
    ids=["memory", "garage"],
)
async def test_overlapping_portable_apply_failure_cannot_delete_winner_media(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage | TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reclaimed attempt must never clean objects adopted by another attempt."""

    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "restore-overlap@example.com")
    source_collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    source_item_id = uuid4()
    source_media_id = uuid4()
    source_body = _jpeg("navy")
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == source_collection_id)
        )
        assert owner_id is not None
        source_key = f"originals/{owner_id}/{source_media_id}/original"
        await storage.put(key=source_key, body=source_body, content_type="image/jpeg")
        session.add(
            CollectionItem(
                id=source_item_id,
                owner_user_id=owner_id,
                collection_id=source_collection_id,
                name="Overlapping Portable source",
                lifecycle_status="owned",
                holding_role="collection",
                visibility="private",
            )
        )
        session.add(
            Media(
                id=source_media_id,
                owner_user_id=owner_id,
                collection_item_id=source_item_id,
                quarantine_storage_key=f"quarantine/{owner_id}/{source_media_id}/consumed",
                original_storage_key=source_key,
                original_filename="overlap.jpg",
                declared_media_type="image/jpeg",
                detected_media_type="image/jpeg",
                byte_size=len(source_body),
                width=120,
                height=80,
                processing_status="ready",
                sort_order=0,
                is_primary=True,
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )

    export = await client.post(
        "/api/v1/exports",
        headers=headers,
        json={"scope": "collection", "collection_id": str(source_collection_id)},
    )
    assert export.status_code == 201, export.text
    export_id = export.json()["id"]
    assert (
        await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
        == "ready"
    )
    archive_bytes = await storage.get(key=f"exports/{owner_id}/{export_id}/collection-export.zip")
    intent = await client.post(
        "/api/v1/restores", headers=headers, json={"filename": "overlap.zip"}
    )
    assert intent.status_code == 201, intent.text
    restore_id = UUID(intent.json()["job"]["id"])
    await storage.put(
        key=intent.json()["upload"]["fields"]["key"],
        body=archive_bytes,
        content_type="application/zip",
    )
    assert (
        await client.post(f"/api/v1/restores/{restore_id}/finalize", headers=headers)
    ).status_code == 200
    assert (
        await _run_until(
            database,
            settings,
            storage,
            PortableRestoreJob,
            str(restore_id),
            {"ready_to_apply", "failed"},
        )
        == "ready_to_apply"
    )
    expected_sha256 = bytes.fromhex(
        (await client.get(f"/api/v1/restores/{restore_id}")).json()["source_sha256"]
    )

    loser_at_derivative = asyncio.Event()
    release_loser = asyncio.Event()
    original_put = storage.put
    attempt_keys: dict[str, set[str]] = {"portable-loser": set(), "portable-winner": set()}

    async def controlled_put(*, key: str, body: bytes, content_type: str) -> None:
        task = asyncio.current_task()
        if task is not None and task.get_name() in attempt_keys:
            attempt_keys[task.get_name()].add(key)
        if (
            task is not None
            and task.get_name() == "portable-loser"
            and key.endswith("/thumbnail.webp")
        ):
            loser_at_derivative.set()
            await release_loser.wait()
            raise StorageError("controlled overlapping derivative failure")
        await original_put(key=key, body=body, content_type=content_type)

    monkeypatch.setattr(storage, "put", controlled_put)
    loser = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,  # type: ignore[arg-type]
            settings,
            restore_id=restore_id,
            owner_user_id=owner_id,
            expected_sha256=expected_sha256,
        ),
        name="portable-loser",
    )
    await loser_at_derivative.wait()
    winner = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,  # type: ignore[arg-type]
            settings,
            restore_id=restore_id,
            owner_user_id=owner_id,
            expected_sha256=expected_sha256,
        ),
        name="portable-winner",
    )
    assert await winner == "restore-applied"
    release_loser.set()
    assert await loser == "restore-completed"

    async with database.sessions() as session:
        job = await session.get(PortableRestoreJob, restore_id)
        assert job is not None and job.status == RestoreStatus.COMPLETED
        restored_media = list(
            await session.scalars(
                select(Media).where(
                    Media.owner_user_id == owner_id,
                    Media.id != source_media_id,
                    Media.original_filename == "overlap.jpg",
                )
            )
        )
        assert len(restored_media) == 1
        restored = restored_media[0]
        derivatives = list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == restored.id)
            )
        )
        assert len(derivatives) == 3
        aggregate_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name == "Overlapping Portable source")
            )
            or 0
        )
    assert aggregate_count == 2  # source plus exactly one restored aggregate
    assert restored.original_storage_key is not None
    referenced = {restored.original_storage_key, *(row.storage_key for row in derivatives)}
    assert await storage.get(key=restored.original_storage_key) == source_body
    for derivative in derivatives:
        assert await storage.get(key=derivative.storage_key)
    assert attempt_keys["portable-loser"]
    assert attempt_keys["portable-winner"]
    assert attempt_keys["portable-loser"].isdisjoint(referenced)
    for key in attempt_keys["portable-loser"]:
        with pytest.raises(StorageNotFound):
            await storage.get(key=key)
    restore_prefix = f"restores/{owner_id}/{restore_id}/attempts/"
    if isinstance(storage, MemoryStorage):
        assert {key for key in storage.objects if key.startswith(restore_prefix)} == referenced


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_cleans_settled_attempt_objects(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cancellation after an actual PUT must reconcile that exact attempt before propagating."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-settled@example.com",
        label="cancel-settled",
    )
    original_put = storage.put
    original_written = asyncio.Event()
    release_put_return = asyncio.Event()
    attempt_keys: set[str] = set()

    async def pause_after_original_put(*, key: str, body: bytes, content_type: str) -> None:
        await original_put(key=key, body=body, content_type=content_type)
        if "/attempts/" in key:
            attempt_keys.add(key)
        if key.endswith("/original") and "/attempts/" in key:
            original_written.set()
            await release_put_return.wait()

    monkeypatch.setattr(storage, "put", pause_after_original_put)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
    )
    await original_written.wait()
    operation.cancel()
    await asyncio.sleep(0)
    cancellation_waited_for_put = not operation.done()
    release_put_return.set()
    with pytest.raises(asyncio.CancelledError):
        await operation

    assert cancellation_waited_for_put
    assert len(attempt_keys) == 1
    for key in attempt_keys:
        with pytest.raises(StorageNotFound):
            await storage.head(key=key)
    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.APPLYING
        assert not list(
            await session.scalars(
                select(Media).where(
                    Media.owner_user_id == prepared.owner_id,
                    Media.original_storage_key.in_(attempt_keys),
                )
            )
        )


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_waits_for_blocking_put_before_cleanup(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A to_thread PUT finishing after cancel cannot recreate an already-cleaned object."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-thread@example.com",
        label="cancel-thread",
    )
    s3_client = storage._client  # noqa: SLF001 - controlled real S3 blocking boundary
    original_put_object = s3_client.put_object
    blocking_put_started = threading.Event()
    release_blocking_put = threading.Event()
    blocking_put_finished = threading.Event()
    blocked_key: list[str] = []

    def blocking_put_object(**kwargs: object) -> object:
        key = str(kwargs["Key"])
        if "/attempts/" in key and key.endswith("/thumbnail.webp"):
            blocked_key.append(key)
            blocking_put_started.set()
            assert release_blocking_put.wait(timeout=10)
            try:
                return original_put_object(**kwargs)
            finally:
                blocking_put_finished.set()
        return original_put_object(**kwargs)

    monkeypatch.setattr(s3_client, "put_object", blocking_put_object)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
    )
    assert await asyncio.to_thread(blocking_put_started.wait, 10)
    operation.cancel()
    await asyncio.sleep(0)
    cancellation_waited_for_thread = not operation.done()
    release_blocking_put.set()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert await asyncio.to_thread(blocking_put_finished.wait, 10)

    assert cancellation_waited_for_thread
    assert len(blocked_key) == 1
    attempt_prefix = blocked_key[0].split("/media/", 1)[0]
    attempt_keys = {key for key in storage.written_keys if key.startswith(attempt_prefix)}
    assert len(attempt_keys) == 2
    for key in attempt_keys:
        with pytest.raises(StorageNotFound):
            await storage.head(key=key)


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_after_adoption_preserves_completed_deleted_copy(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cancellation after commit propagates without deleting adopted bytes or duplicating work."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-adopted@example.com",
        label="cancel-adopted",
    )
    original_apply_database = portable_restore_module._apply_database
    adoption_committed = asyncio.Event()
    release_after_commit = asyncio.Event()

    async def pause_after_adoption(
        *args: object, **kwargs: object
    ) -> tuple[dict[str, object], bool]:
        result = await original_apply_database(*args, **kwargs)  # type: ignore[arg-type]
        adoption_committed.set()
        await release_after_commit.wait()
        return result

    monkeypatch.setattr(portable_restore_module, "_apply_database", pause_after_adoption)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
    )
    await adoption_committed.wait()
    operation.cancel()
    release_after_commit.set()
    with pytest.raises(asyncio.CancelledError):
        await operation

    assert (
        await portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
        == "restore-completed"
    )
    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.COMPLETED
        restored_collection_id = UUID(str(restore.result_json["collection_ids"][0]))
        restored_items = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.collection_id == restored_collection_id)
            )
        )
        assert len(restored_items) == 1
        restored_item = restored_items[0]
        assert restored_item.deleted_at is not None
        assert restored_item.purge_after == restored_item.deleted_at + timedelta(days=30)
        assert restored_item.deletion_generation_id is not None
        purge_jobs = list(
            await session.scalars(
                select(BackgroundJob).where(
                    BackgroundJob.kind == "purge_collection_item",
                    BackgroundJob.idempotency_key == "collection_item:"
                    f"{restored_item.id}:generation:{restored_item.deletion_generation_id}",
                )
            )
        )
        assert len(purge_jobs) == 1
        restored_media = list(
            await session.scalars(select(Media).where(Media.collection_item_id == restored_item.id))
        )
        assert len(restored_media) == 1
        derivatives = list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == restored_media[0].id)
            )
        )
        assert len(derivatives) == 3
        aggregate_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name == "cancel-adopted deleted Portable source")
            )
            or 0
        )
    assert aggregate_count == 2
    assert restored_media[0].original_storage_key is not None
    assert await storage.get(key=restored_media[0].original_storage_key) == prepared.source_body
    for derivative in derivatives:
        assert await storage.get(key=derivative.storage_key)


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_waits_for_in_progress_adoption_commit(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cancellation cannot clean exact objects before the adoption commit resolves."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-commit@example.com",
        label="cancel-commit",
    )
    barrier = _install_adoption_exit_barrier(monkeypatch, force_rollback=False)
    probe = _install_adoption_cancellation_probe(monkeypatch, restore_id=prepared.restore_id)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        ),
        name="portable-adoption-commit-cancel",
    )
    await barrier.started.wait()
    attempt_prefix = f"restores/{prepared.owner_id}/{prepared.restore_id}/attempts/"
    attempt_keys = {key for key in storage.written_keys if key.startswith(attempt_prefix)}
    assert len(attempt_keys) == 4

    operation.cancel()
    first_boundary = await _first_adoption_cancellation_event(probe)
    if first_boundary == "cleanup":
        await probe.cleanup_finished.wait()
    else:
        for key in attempt_keys:
            assert (await storage.head(key=key)).byte_size > 0
    barrier.release.set()
    with pytest.raises(asyncio.CancelledError):
        await operation
    await barrier.finished.wait()

    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.COMPLETED
        restored_collection_id = UUID(str(restore.result_json["collection_ids"][0]))
        restored_items = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.collection_id == restored_collection_id)
            )
        )
        assert len(restored_items) == 1
        restored_item = restored_items[0]
        assert restored_item.deleted_at is not None
        assert restored_item.purge_after == restored_item.deleted_at + timedelta(days=30)
        assert restored_item.deletion_generation_id is not None
        original_deadline = restored_item.purge_after
        original_generation = restored_item.deletion_generation_id
        purge_jobs = list(
            await session.scalars(
                select(BackgroundJob).where(
                    BackgroundJob.kind == "purge_collection_item",
                    BackgroundJob.idempotency_key == "collection_item:"
                    f"{restored_item.id}:generation:{restored_item.deletion_generation_id}",
                )
            )
        )
        assert len(purge_jobs) == 1
        restored_media = list(
            await session.scalars(select(Media).where(Media.collection_item_id == restored_item.id))
        )
        assert len(restored_media) == 1
        derivatives = list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == restored_media[0].id)
            )
        )
        assert len(derivatives) == 3
        aggregate_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name == "cancel-commit deleted Portable source")
            )
            or 0
        )
    referenced_keys = {
        str(restored_media[0].original_storage_key),
        *(row.storage_key for row in derivatives),
    }
    missing_committed_keys: list[str] = []
    for key in sorted(referenced_keys):
        try:
            await storage.head(key=key)
        except StorageNotFound:
            missing_committed_keys.append(key)

    assert (first_boundary, missing_committed_keys) == ("outcome", [])
    assert aggregate_count == 2
    assert referenced_keys == attempt_keys
    assert (
        await storage.get(key=str(restored_media[0].original_storage_key)) == prepared.source_body
    )
    for derivative in derivatives:
        assert await storage.get(key=derivative.storage_key)

    assert (
        await portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
        == "restore-completed"
    )
    async with database.sessions() as session:
        repeated_item = await session.get(CollectionItem, restored_item.id)
        assert repeated_item is not None
        assert repeated_item.deletion_generation_id == original_generation
        assert repeated_item.purge_after == original_deadline
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(CollectionItem)
                    .where(CollectionItem.name == "cancel-commit deleted Portable source")
                )
                or 0
            )
            == 2
        )


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_cleans_only_after_adoption_rollback(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Confirmed rollback cleans only the losing attempt and cannot damage a later winner."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-rollback@example.com",
        label="cancel-rollback",
    )
    barrier = _install_adoption_exit_barrier(monkeypatch, force_rollback=True)
    probe = _install_adoption_cancellation_probe(monkeypatch, restore_id=prepared.restore_id)
    loser = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        ),
        name="portable-adoption-rollback-cancel",
    )
    await barrier.started.wait()
    attempt_prefix = f"restores/{prepared.owner_id}/{prepared.restore_id}/attempts/"
    loser_keys = {key for key in storage.written_keys if key.startswith(attempt_prefix)}
    assert len(loser_keys) == 4

    loser.cancel()
    first_boundary = await _first_adoption_cancellation_event(probe)
    if first_boundary == "cleanup":
        await probe.cleanup_finished.wait()
    barrier.release.set()
    with pytest.raises(asyncio.CancelledError):
        await loser
    await barrier.finished.wait()

    assert first_boundary == "outcome"
    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.APPLYING
        aggregate_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name == "cancel-rollback deleted Portable source")
            )
            or 0
        )
    assert aggregate_count == 1
    for key in loser_keys:
        with pytest.raises(StorageNotFound):
            await storage.head(key=key)

    assert (
        await portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
        == "restore-applied"
    )
    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.COMPLETED
        restored_collection_id = UUID(str(restore.result_json["collection_ids"][0]))
        restored_items = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.collection_id == restored_collection_id)
            )
        )
        assert len(restored_items) == 1
        restored_media = list(
            await session.scalars(
                select(Media).where(Media.collection_item_id == restored_items[0].id)
            )
        )
        assert len(restored_media) == 1
        derivatives = list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == restored_media[0].id)
            )
        )
        assert len(derivatives) == 3
    winner_keys = {
        str(restored_media[0].original_storage_key),
        *(row.storage_key for row in derivatives),
    }
    assert winner_keys.isdisjoint(loser_keys)
    loser_attempt_id = UUID(next(iter(loser_keys)).split("/attempts/", 1)[1].split("/", 1)[0])
    await portable_restore_module._cleanup_unadopted_attempt_objects(
        database.sessions,
        storage,
        restore_id=prepared.restore_id,
        attempt_id=loser_attempt_id,
        owner_user_id=prepared.owner_id,
        uploaded=sorted(loser_keys),
    )
    for key in loser_keys:
        with pytest.raises(StorageNotFound):
            await storage.head(key=key)
    assert (
        await storage.get(key=str(restored_media[0].original_storage_key)) == prepared.source_body
    )
    for derivative in derivatives:
        assert await storage.get(key=derivative.storage_key)


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_defers_cleanup_until_adoption_outcome(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unresolved adoption keeps exact keys until the transaction outcome becomes conclusive."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-adoption-deferred@example.com",
        label="cancel-adoption-deferred",
    )
    barrier = _install_adoption_exit_barrier(monkeypatch, force_rollback=False)
    monkeypatch.setattr(portable_restore_module, "PORTABLE_ADOPTION_SETTLE_SECONDS", 0.01)
    caplog.set_level("ERROR", logger=portable_restore_module.LOGGER.name)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        ),
        name="portable-adoption-deferred-cancel",
    )
    await barrier.started.wait()
    attempt_prefix = f"restores/{prepared.owner_id}/{prepared.restore_id}/attempts/"
    attempt_keys = {key for key in storage.written_keys if key.startswith(attempt_prefix)}
    assert len(attempt_keys) == 4
    attempt_id = UUID(next(iter(attempt_keys)).split("/attempts/", 1)[1].split("/", 1)[0])

    operation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await operation
    for key in attempt_keys:
        assert (await storage.head(key=key)).byte_size > 0
    deferred = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "portable_restore.adoption_cleanup_deferred"
    ]
    assert len(deferred) == 1
    assert deferred[0].restore_id == str(prepared.restore_id)
    assert deferred[0].attempt_id == str(attempt_id)
    assert set(deferred[0].outstanding_keys) == attempt_keys

    reconciliations = list(portable_restore_module._DEFERRED_RECONCILIATIONS)
    assert len(reconciliations) == 1
    barrier.release.set()
    await asyncio.gather(*reconciliations)
    await barrier.finished.wait()
    await asyncio.sleep(0)
    assert not portable_restore_module._DEFERRED_RECONCILIATIONS

    async with database.sessions() as session:
        restore = await session.get(PortableRestoreJob, prepared.restore_id)
        assert restore is not None and restore.status == RestoreStatus.COMPLETED
        restored_collection_id = UUID(str(restore.result_json["collection_ids"][0]))
        restored_items = list(
            await session.scalars(
                select(CollectionItem).where(CollectionItem.collection_id == restored_collection_id)
            )
        )
        assert len(restored_items) == 1
        restored_media = list(
            await session.scalars(
                select(Media).where(Media.collection_item_id == restored_items[0].id)
            )
        )
        assert len(restored_media) == 1
        derivatives = list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == restored_media[0].id)
            )
        )
        assert len(derivatives) == 3
    assert {
        str(restored_media[0].original_storage_key),
        *(row.storage_key for row in derivatives),
    } == attempt_keys
    assert (
        await storage.get(key=str(restored_media[0].original_storage_key)) == prepared.source_body
    )
    for derivative in derivatives:
        assert await storage.get(key=derivative.storage_key)


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_cleanup_failure_logs_exact_retry_identity(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failed exact delete remains identifiable and can be retried without touching a winner."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-cleanup@example.com",
        label="cancel-cleanup",
    )
    original_put = storage.put
    original_delete = storage.delete
    original_written = asyncio.Event()
    release_put_return = asyncio.Event()
    attempt_keys: set[str] = set()
    delete_failure_injected = False

    async def pause_after_original_put(*, key: str, body: bytes, content_type: str) -> None:
        await original_put(key=key, body=body, content_type=content_type)
        if "/attempts/" in key:
            attempt_keys.add(key)
        if key.endswith("/original") and "/attempts/" in key:
            original_written.set()
            await release_put_return.wait()

    async def fail_first_attempt_delete(*, key: str) -> None:
        nonlocal delete_failure_injected
        if key in attempt_keys and not delete_failure_injected:
            delete_failure_injected = True
            raise StorageError("controlled cancelled-attempt cleanup failure")
        await original_delete(key=key)

    monkeypatch.setattr(storage, "put", pause_after_original_put)
    monkeypatch.setattr(storage, "delete", fail_first_attempt_delete)
    caplog.set_level("ERROR", logger=portable_restore_module.LOGGER.name)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
    )
    await original_written.wait()
    operation.cancel()
    release_put_return.set()
    with pytest.raises(asyncio.CancelledError):
        await operation

    assert delete_failure_injected
    assert len(attempt_keys) == 1
    outstanding_key = next(iter(attempt_keys))
    assert await storage.get(key=outstanding_key) == prepared.source_body
    attempt_id = UUID(outstanding_key.split("/attempts/", 1)[1].split("/", 1)[0])
    recovery_records = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "portable_restore.cleanup_failed"
    ]
    assert len(recovery_records) == 1
    assert recovery_records[0].restore_id == str(prepared.restore_id)
    assert recovery_records[0].attempt_id == str(attempt_id)
    assert recovery_records[0].outstanding_keys == [outstanding_key]

    monkeypatch.setattr(storage, "delete", original_delete)
    await portable_restore_module._cleanup_unadopted_attempt_objects(
        database.sessions,
        storage,
        restore_id=prepared.restore_id,
        attempt_id=attempt_id,
        owner_user_id=prepared.owner_id,
        uploaded=[outstanding_key],
    )
    with pytest.raises(StorageNotFound):
        await storage.head(key=outstanding_key)


@pytest.mark.integration
@pytest.mark.parametrize("phase6_context", ["s3"], indirect=True, ids=["garage"])
async def test_cancelled_portable_apply_defers_exact_cleanup_after_bounded_settle_timeout(
    phase6_context: tuple[AsyncClient, Database, Settings, TrackingS3Storage],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A write exceeding the foreground bound retains exact identity and reconciles later."""

    client, database, settings, storage = phase6_context
    prepared = await _prepare_deleted_portable_restore(
        client,
        database,
        settings,
        storage,
        email="restore-cancel-deferred@example.com",
        label="cancel-deferred",
    )
    original_put = storage.put
    original_written = asyncio.Event()
    release_put_return = asyncio.Event()
    attempt_keys: set[str] = set()

    async def hold_after_original_put(*, key: str, body: bytes, content_type: str) -> None:
        await original_put(key=key, body=body, content_type=content_type)
        if "/attempts/" in key:
            attempt_keys.add(key)
        if key.endswith("/original") and "/attempts/" in key:
            original_written.set()
            await release_put_return.wait()

    monkeypatch.setattr(storage, "put", hold_after_original_put)
    monkeypatch.setattr(portable_restore_module, "PORTABLE_WRITE_SETTLE_SECONDS", 0.01)
    caplog.set_level("ERROR", logger=portable_restore_module.LOGGER.name)
    operation = asyncio.create_task(
        portable_restore_module.apply_restore(
            database.sessions,
            storage,
            settings,
            restore_id=prepared.restore_id,
            owner_user_id=prepared.owner_id,
            expected_sha256=prepared.expected_sha256,
        )
    )
    await original_written.wait()
    operation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await operation

    assert len(attempt_keys) == 1
    outstanding_key = next(iter(attempt_keys))
    attempt_id = UUID(outstanding_key.split("/attempts/", 1)[1].split("/", 1)[0])
    deferred = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == "portable_restore.cleanup_deferred"
    ]
    assert len(deferred) == 1
    assert deferred[0].restore_id == str(prepared.restore_id)
    assert deferred[0].attempt_id == str(attempt_id)
    assert deferred[0].outstanding_keys == [outstanding_key]
    assert await storage.get(key=outstanding_key) == prepared.source_body

    reconciliations = list(portable_restore_module._DEFERRED_RECONCILIATIONS)
    assert len(reconciliations) == 1
    release_put_return.set()
    await asyncio.gather(*reconciliations)
    await asyncio.sleep(0)
    assert not portable_restore_module._DEFERRED_RECONCILIATIONS
    with pytest.raises(StorageNotFound):
        await storage.head(key=outstanding_key)


@pytest.mark.integration
async def test_import_apply_rolls_back_fully_and_retry_after_commit_is_idempotent(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = phase6_context
    await _register_login(client, database, settings, "atomic@example.com")
    collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    async with database.sessions() as session:
        owner_id = await session.scalar(
            select(CollectionItem.owner_user_id).where(
                CollectionItem.collection_id == collection_id
            )
        )
        if owner_id is None:
            owner_id = await session.scalar(
                select(Collection.owner_user_id).where(Collection.id == collection_id)
            )
        assert owner_id is not None
    import_id = uuid4()
    snapshot = bytes.fromhex("ab" * 32)
    now = datetime.now(UTC)
    async with database.sessions.begin() as session:
        session.add(
            ImportJob(
                id=import_id,
                owner_user_id=owner_id,
                target_collection_id=collection_id,
                status="applying",
                original_filename="atomic.xlsx",
                source_storage_key=f"imports/{owner_id}/{import_id}/source.xlsx",
                source_sha256=bytes.fromhex("cd" * 32),
                source_byte_size=100,
                mapping_json={
                    "columns": [
                        {"column": 1, "target": "item.name"},
                        {"column": 2, "target": "custom-new:atomic-code"},
                    ],
                    "new_characteristics": [
                        {
                            "key": "atomic-code",
                            "name": "Atomic code",
                            "value_type": "number",
                            "options": None,
                        }
                    ],
                },
                mapping_revision=1,
                approved_snapshot_hash=snapshot,
                approved_at=now,
                result_summary_json={"preview_hash": snapshot.hex()},
                source_expires_at=now + timedelta(days=1),
            )
        )
        session.add_all(
            [
                ImportRow(
                    import_job_id=import_id,
                    owner_user_id=owner_id,
                    mapping_revision=1,
                    source_row_number=index,
                    status="ready",
                    source_json={"cells": []},
                    normalized_json={
                        "item": {"name": f"Atomic row {index}", "holding_role": "collection"},
                        "category": {"new_name": "Atomic category"},
                        "acquisition": {
                            "type": "purchase",
                            "price": "12.50",
                            "currency": "EUR",
                        },
                        "packaging": {"status": "present", "description": "Atomic box"},
                        "tags": [
                            {
                                "state": "planned_new",
                                "display_name": "Atomic Tag",
                                "normalized_name": "atomic tag",
                            }
                        ],
                        "custom": {"custom-new:atomic-code": str(index)},
                    },
                    issues_json=[],
                )
                for index in (2, 3)
            ]
        )
    with pytest.raises(RuntimeError, match="forced import apply failure"):
        async with database.sessions.begin() as session:
            await apply_import_snapshot(
                session,
                import_id=import_id,
                owner_user_id=owner_id,
                expected_snapshot_hash=snapshot,
                fail_after_rows=1,
            )
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name.like("Atomic row%"))
            )
        ) == 0
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CollectionCategory)
                .where(CollectionCategory.name == "Atomic category")
            )
            == 0
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CharacteristicDefinition)
                .where(CharacteristicDefinition.name == "Atomic code")
            )
            == 0
        )
        assert await session.scalar(select(func.count()).select_from(Acquisition)) == 0
        assert await session.scalar(select(func.count()).select_from(PackagingRecord)) == 0
        assert await session.scalar(select(func.count()).select_from(ItemCharacteristicValue)) == 0
        assert await session.scalar(select(func.count()).select_from(Tag)) == 0
        assert await session.scalar(select(func.count()).select_from(CollectionItemTag)) == 0
    async with database.sessions.begin() as session:
        assert (
            await apply_import_snapshot(
                session,
                import_id=import_id,
                owner_user_id=owner_id,
                expected_snapshot_hash=snapshot,
            )
        ) == 2
        imported_packaging = list((await session.execute(select(PackagingRecord))).scalars())
        assert len(imported_packaging) == 2
        assert all(
            row.presence == "present" and row.kind == "unknown" and row.condition == "unknown"
            for row in imported_packaging
        )
        assert await session.scalar(select(func.count()).select_from(Tag)) == 1
        assert await session.scalar(select(func.count()).select_from(CollectionItemTag)) == 2
    async with database.sessions.begin() as session:
        assert (
            await apply_import_snapshot(
                session,
                import_id=import_id,
                owner_user_id=owner_id,
                expected_snapshot_hash=snapshot,
            )
        ) == 2
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CollectionItem)
                .where(CollectionItem.name.like("Atomic row%"))
            )
        ) == 2


@pytest.mark.integration
async def test_completed_import_preview_reports_expired_row_detail_without_losing_summary(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = phase6_context
    await _register_login(client, database, settings, "expired-preview@example.com")
    collection_id = UUID((await client.get("/api/v1/collections")).json()[0]["id"])
    async with database.sessions() as session:
        owner_id = await session.scalar(
            select(Collection.owner_user_id).where(Collection.id == collection_id)
        )
    assert owner_id is not None
    import_id = uuid4()
    now = datetime.now(UTC)
    async with database.sessions.begin() as session:
        session.add(
            ImportJob(
                id=import_id,
                owner_user_id=owner_id,
                target_collection_id=collection_id,
                status="completed",
                original_filename="retained-summary.xlsx",
                source_storage_key=f"imports/{owner_id}/{import_id}/source.xlsx",
                source_sha256=bytes.fromhex("ab" * 32),
                source_byte_size=100,
                mapping_revision=1,
                applied_at=now,
                result_summary_json={
                    "source_rows": 166,
                    "ready": 61,
                    "warning": 54,
                    "error": 0,
                    "skipped": 51,
                    "catalogue_unlinked": 22,
                    "applied": 61,
                    "source_retained": False,
                },
                source_expires_at=now - timedelta(hours=1),
            )
        )

    preview = await client.get(f"/api/v1/imports/{import_id}/preview")

    assert preview.status_code == 200, preview.text
    assert preview.json() == {
        "rows": [],
        "page": 1,
        "page_size": 25,
        "total": 0,
        "counts": {
            "all": 0,
            "attention": 0,
            "errors": 0,
            "warnings": 0,
            "ready": 0,
            "unlinked": 0,
            "excluded": 0,
        },
        "details_retained": False,
    }
    completed = (await client.get(f"/api/v1/imports/{import_id}")).json()
    assert completed["summary"]["source_rows"] == 166
    assert completed["summary"]["applied"] == 61
    assert completed["summary"]["source_retained"] is False


@pytest.mark.integration
async def test_readable_xlsx_replays_imported_and_manual_item_fields(
    phase6_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = phase6_context
    headers = await _register_login(client, database, settings, "mila-transfer@example.com")
    original = (await client.get("/api/v1/collections")).json()[0]["id"]
    replay = (
        await client.post("/api/v1/collections", headers=headers, json={"name": "Replay"})
    ).json()["id"]
    field_targets = {
        "Название": "item.name",
        "Номер модели": "item.model_number",
        "Номер выпуска": "item.issue_number",
        "Период производства": "item.production_date",
        "Состояние": "item.condition",
        "Роль экземпляра": "item.holding_role",
        "Тип приобретения": "acquisition.type",
        "Валюта приобретения": "acquisition.currency",
        "Цена приобретения": "acquisition.price",
        "Упаковка": "packaging.status",
        "Тип упаковки": "packaging.kind",
        "Состояние упаковки": "packaging.condition",
        "Описание упаковки": "packaging.description",
        "Характеристика — Flag [OMA:boolean]": "custom-new:flag",
        "Характеристика — Historical [OMA:date]": "custom-new:historical",
        "Характеристика — Edition": "custom-new:edition",
        "Характеристика — Material [OMA:multi_select:%5B%22Metal%22%2C%22Glass%22%5D]": "custom-new:material",
    }
    definitions = [
        {"key": "flag", "name": "Flag", "value_type": "boolean"},
        {"key": "historical", "name": "Historical", "value_type": "date"},
        {"key": "edition", "name": "Edition", "value_type": "text"},
        {
            "key": "material",
            "name": "Material",
            "value_type": "multi_select",
            "options": ["Metal", "Glass"],
        },
    ]

    async def import_file(
        filename: str,
        contents: bytes,
        target: str,
        mapping: dict[str, object],
    ) -> list[dict[str, object]]:
        response = await client.post(
            "/api/v1/imports",
            headers=headers,
            json={"filename": filename, "target_collection_id": target},
        )
        assert response.status_code == 201, response.text
        intent = response.json()
        import_id = intent["job"]["id"]
        url = f"/api/v1/imports/{import_id}"
        storage.objects[intent["upload"]["fields"]["key"]] = contents
        assert (await client.post(f"{url}/finalize", headers=headers)).status_code == 200
        assert (
            await _run_until(
                database, settings, storage, ImportJob, import_id, {"mapping_required", "failed"}
            )
            == "mapping_required"
        )
        status = (await client.get(url)).json()
        sheet = status["sheets"][0]
        header_row = sheet["suggested_header_row"]
        response = await client.put(
            f"{url}/mapping",
            headers=headers,
            json={
                "sheet_name": sheet["name"],
                "header_row": header_row,
                "columns": [
                    {"column": i, "target": mapping.get(cell["value"], "ignore")}
                    for i, cell in enumerate(sheet["context"][header_row - 1], start=1)
                ],
                "new_characteristics": definitions,
                "catalogue_mode": "unlinked",
            },
        )
        assert response.status_code == 200, response.text
        assert (
            await _run_until(
                database, settings, storage, ImportJob, import_id, {"ready_to_apply", "failed"}
            )
            == "ready_to_apply"
        )
        status = (await client.get(url)).json()
        rows = (await client.get(f"{url}/preview")).json()["rows"]
        assert len(rows) == status["summary"]["catalogue_unlinked"]
        assert all(row["status"] in {"ready", "warning"} for row in rows), rows
        decision = {"preview_hash": status["summary"]["preview_hash"]}
        assert (
            await client.post(f"{url}/approve", headers=headers, json=decision)
        ).status_code == 200
        assert (
            await client.post(f"{url}/apply", headers=headers, json=decision)
        ).status_code == 200
        assert (
            await _run_until(
                database, settings, storage, ImportJob, import_id, {"completed", "failed"}
            )
            == "completed"
        )
        return rows

    source_map = {
        "Name": "item.name",
        "Number": "item.model_number",
        "Issue number": "item.issue_number",
        "Production": "item.production_date",
        "Condition": "item.condition",
        "Holding role": "item.holding_role",
        "Type": "acquisition.type",
        "Amount": "acquisition.price",
        "Currency": "acquisition.currency",
        "Коробка": "packaging.combined",
        "Flag": "custom-new:flag",
        "Historical": "custom-new:historical",
        "Edition": "custom-new:edition",
        "Material": "custom-new:material",
        "Exact Catalogue ID": "catalogue.id",
    }
    workbook = BytesIO()
    spreadsheet = xlsxwriter.Workbook(workbook, {"in_memory": True})
    sheet = spreadsheet.add_worksheet("Models")
    sheet.write_row(0, 0, list(source_map))
    sheet.write_row(
        1,
        0,
        [
            "Imported gift",
            "А2",
            "009",
            "1976",
            "Хорошее",
            "Дубликат",
            "Подарок",
            "0",
            "RUB",
            "оригинал: картон",
            None,
            "октябрь 1976 г.",
            "0012",
            '["Metal","Glass"]',
            "not a UUID",
        ],
    )
    sheet.write_row(
        2,
        0,
        [
            "Imported exchange",
            "007",
            "001",
            "середина 1976 г.",
            "Excellent",
            "Collection",
            "Exchange",
            "2.2500",
            "EUR",
            "нет",
            False,
        ],
    )
    sheet.write_row(
        3,
        0,
        [
            "Unknown price and box",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "Описание без статуса",
        ],
    )
    sheet.write_row(4, 0, ["Item name only"])
    spreadsheet.close()
    first = await import_file("models.xlsx", workbook.getvalue(), original, source_map)
    assert first[0]["normalized"]["catalogue_match"]["state"] == "unlinked"
    assert first[0]["normalized"]["acquisition"]["price"] == "0"
    assert first[0]["normalized"]["packaging"] == {
        "status": "present",
        "kind": "original",
        "description": "оригинал: картон",
    }
    assert first[2]["normalized"]["packaging"]["status"] == "unknown"

    async def by_name(collection: str) -> dict[str, dict[str, object]]:
        result = await client.get(f"/api/v1/collections/{collection}/items")
        assert result.status_code == 200, result.text
        return {item["name"]: item for item in result.json()["items"]}

    imported = (await by_name(original))["Imported gift"]
    def_ids = {
        row["name"]: row["id"]
        for row in (await client.get(f"/api/v1/collections/{original}/characteristics")).json()
    }
    existing = (await client.get(f"/api/v1/items/{imported['id']}/characteristics")).json()
    assert "Flag" in def_ids and all(row["definition_id"] != def_ids["Flag"] for row in existing)
    for row in existing:
        if row["definition_id"] == def_ids["Edition"]:
            row["value"] = "0007"
    amended = await client.put(
        f"/api/v1/items/{imported['id']}/characteristics",
        headers=headers,
        json={"values": existing},
    )
    assert amended.status_code == 200, amended.text

    created = await client.post(
        f"/api/v1/collections/{original}/items",
        headers=headers,
        json={
            "name": "Manual car",
            "model_number": "0002",
            "condition": "fair",
            "production_date": {
                "start": "1976-05-01",
                "end": "1976-08-30",
                "precision": "approximate",
                "display_text": "ручная подпись",
            },
        },
    )
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    packaging = await client.post(
        f"/api/v1/items/{item_id}/packaging",
        headers=headers,
        json={"presence": "present", "kind": "replacement", "condition": "damaged"},
    )
    assert packaging.status_code == 201, packaging.text
    for locale in ("ru", "en"):
        export = await client.post(
            "/api/v1/exports",
            headers=headers,
            json={
                "scope": "collection",
                "collection_id": original,
                "output_kind": "readable_xlsx",
                "locale": locale,
            },
        )
        assert export.status_code == 201, export.text
        export_id = export.json()["id"]
        assert (
            await _run_until(database, settings, storage, ExportJob, export_id, {"ready", "failed"})
            == "ready"
        )
        content = next(
            body
            for key, body in storage.objects.items()
            if key.endswith(f"{export_id}/collection-readable.xlsx")
        )
        if locale == "ru":
            await import_file("replay.xlsx", content, replay, field_targets)
        else:
            # The same replay creates fresh physical Items and must reuse existing definitions.
            break

    before, after = await by_name(original), await by_name(replay)
    assert set(before) == set(after)
    for name, item in before.items():
        other = after[name]
        for field in (
            "name",
            "model_number",
            "issue_number",
            "condition",
            "holding_role",
            "production_date",
        ):
            assert item[field] == other[field], (name, field, item[field], other[field])
        for suffix in ("acquisition", "packaging/current"):
            left = (await client.get(f"/api/v1/items/{item['id']}/{suffix}")).json()
            right = (await client.get(f"/api/v1/items/{other['id']}/{suffix}")).json()
            irrelevant = {"id", "collection_item_id", "created_at", "updated_at"}
            assert ({k: v for k, v in left.items() if k not in irrelevant} if left else None) == (
                {k: v for k, v in right.items() if k not in irrelevant} if right else None
            ), (name, suffix)

        async def values(collection: str, item_id: object) -> dict[str, object]:
            names = {
                row["id"]: row["name"]
                for row in (
                    await client.get(f"/api/v1/collections/{collection}/characteristics")
                ).json()
            }
            return {
                names[row["definition_id"]]: row["value"]
                for row in (await client.get(f"/api/v1/items/{item_id}/characteristics")).json()
            }

        assert await values(original, item["id"]) == await values(replay, other["id"])
