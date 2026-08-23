"""Consistent, private, portable collection export generation."""

from __future__ import annotations

import asyncio
import hashlib
import json
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import UUID

import xlsxwriter  # type: ignore[import-untyped]
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    BackgroundJob,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CustomEvent,
    Disposition,
    ExportJob,
    ExportStatus,
    ItemCharacteristicValue,
    JobStatus,
    Media,
    MediaStatus,
    PackagingRecord,
    Valuation,
    WishlistItem,
)
from scale_model_collection.security import encrypt_job_payload
from scale_model_collection.storage import ObjectStorage, StorageNotFound

EXPORT_FORMAT_VERSION = "1.0"


async def _database_now(session: AsyncSession) -> datetime:
    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


def _json_value(value: object) -> object:
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (UUID, date, datetime, Decimal)):
        return str(value)
    if isinstance(value, bytes):
        return value.hex()
    return json.loads(json.dumps(value, default=str))


def _row(model: object, *, exclude: set[str] | None = None) -> dict[str, object]:
    excluded = exclude or set()
    return {
        column.name: _json_value(getattr(model, column.name))
        for column in model.__table__.columns  # type: ignore[attr-defined]
        if column.name not in excluded
    }


async def _models(session: AsyncSession, model: Any, predicate: Any, *, order_by: Any) -> list[Any]:
    return list(
        (await session.execute(select(model).where(predicate).order_by(order_by))).scalars().all()
    )


async def _snapshot(
    sessions: async_sessionmaker[AsyncSession],
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> tuple[dict[str, list[dict[str, object]]], list[dict[str, object]], datetime, str, UUID | None]:
    async with sessions() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            job = (
                await session.execute(
                    select(ExportJob).where(
                        ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id
                    )
                )
            ).scalar_one_or_none()
            if job is None:
                raise ValueError("export job missing")
            snapshot_at = await _database_now(session)
            collection_predicate = Collection.owner_user_id == owner_user_id
            if job.scope == "collection":
                collection_predicate = collection_predicate & (Collection.id == job.collection_id)
            collections = await _models(
                session, Collection, collection_predicate, order_by=Collection.created_at
            )
            if job.scope == "collection" and not collections:
                raise ValueError("export collection missing")
            collection_ids = [collection.id for collection in collections]
            items = list(
                (
                    await session.execute(
                        select(CollectionItem)
                        .where(
                            CollectionItem.owner_user_id == owner_user_id,
                            CollectionItem.collection_id.in_(collection_ids),
                        )
                        .order_by(CollectionItem.created_at, CollectionItem.id)
                    )
                )
                .scalars()
                .all()
            )
            item_ids = [item.id for item in items]
            categories = list(
                (
                    await session.execute(
                        select(CollectionCategory)
                        .where(
                            CollectionCategory.owner_user_id == owner_user_id,
                            CollectionCategory.collection_id.in_(collection_ids),
                        )
                        .order_by(CollectionCategory.collection_id, CollectionCategory.sort_order)
                    )
                )
                .scalars()
                .all()
            )
            definitions = list(
                (
                    await session.execute(
                        select(CharacteristicDefinition)
                        .where(
                            CharacteristicDefinition.owner_user_id == owner_user_id,
                            CharacteristicDefinition.collection_id.in_(collection_ids),
                        )
                        .order_by(
                            CharacteristicDefinition.collection_id,
                            CharacteristicDefinition.sort_order,
                        )
                    )
                )
                .scalars()
                .all()
            )

            async def item_rows(model: Any, owner_column: Any, item_column: Any) -> list[Any]:
                if not item_ids:
                    return []
                return list(
                    (
                        await session.execute(
                            select(model)
                            .where(owner_column == owner_user_id, item_column.in_(item_ids))
                            .order_by(item_column, model.created_at, model.id)
                        )
                    )
                    .scalars()
                    .all()
                )

            acquisitions = await item_rows(
                Acquisition, Acquisition.owner_user_id, Acquisition.collection_item_id
            )
            packaging = await item_rows(
                PackagingRecord,
                PackagingRecord.owner_user_id,
                PackagingRecord.collection_item_id,
            )
            characteristic_values = await item_rows(
                ItemCharacteristicValue,
                ItemCharacteristicValue.owner_user_id,
                ItemCharacteristicValue.collection_item_id,
            )
            valuations = await item_rows(
                Valuation, Valuation.owner_user_id, Valuation.collection_item_id
            )
            dispositions = await item_rows(
                Disposition, Disposition.owner_user_id, Disposition.collection_item_id
            )
            custom_events = await item_rows(
                CustomEvent, CustomEvent.owner_user_id, CustomEvent.collection_item_id
            )
            media = (
                list(
                    (
                        await session.execute(
                            select(Media)
                            .where(
                                Media.owner_user_id == owner_user_id,
                                Media.collection_item_id.in_(item_ids),
                                Media.processing_status == MediaStatus.READY,
                                Media.deleted_at.is_(None),
                                Media.original_storage_key.is_not(None),
                            )
                            .order_by(Media.collection_item_id, Media.sort_order, Media.created_at)
                        )
                    )
                    .scalars()
                    .all()
                )
                if item_ids
                else []
            )
            wishlist = (
                list(
                    (
                        await session.execute(
                            select(WishlistItem)
                            .where(WishlistItem.user_id == owner_user_id)
                            .order_by(WishlistItem.created_at, WishlistItem.id)
                        )
                    )
                    .scalars()
                    .all()
                )
                if job.scope == "all"
                else []
            )

            item_collection = {item.id: item.collection_id for item in items}
            media_manifest: list[dict[str, object]] = []
            media_rows: list[dict[str, object]] = []
            for photo in media:
                extension = {
                    "image/jpeg": ".jpg",
                    "image/png": ".png",
                    "image/webp": ".webp",
                    "image/heic": ".heic",
                    "image/heif": ".heif",
                }.get(photo.detected_media_type or photo.declared_media_type, ".bin")
                archive_path = (
                    f"photos/{item_collection[photo.collection_item_id]}/"
                    f"{photo.collection_item_id}/{photo.id}{extension}"
                )
                exported = _row(photo, exclude={"quarantine_storage_key", "original_storage_key"})
                exported["archive_path"] = archive_path
                media_rows.append(exported)
                media_manifest.append(
                    {
                        "media_id": str(photo.id),
                        "object_key": str(photo.original_storage_key),
                        "archive_path": archive_path,
                        "expected_bytes": photo.byte_size,
                    }
                )

            tables = {
                "Collections": [_row(value) for value in collections],
                "CollectionItems": [_row(value) for value in items],
                "Categories": [_row(value) for value in categories],
                "CharacteristicDefinitions": [_row(value) for value in definitions],
                "CharacteristicValues": [_row(value) for value in characteristic_values],
                "Acquisitions": [_row(value) for value in acquisitions],
                "Packaging": [_row(value) for value in packaging],
                "Valuations": [_row(value) for value in valuations],
                "Dispositions": [_row(value) for value in dispositions],
                "CustomEvents": [_row(value) for value in custom_events],
                "Media": media_rows,
            }
            if job.scope == "all":
                tables["Wishlist"] = [_row(value) for value in wishlist]
            return tables, media_manifest, snapshot_at, job.scope, job.collection_id


def _write_workbook(path: Path, tables: dict[str, list[dict[str, object]]]) -> None:
    workbook = xlsxwriter.Workbook(
        path,
        {
            "constant_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
        },
    )
    header_format = workbook.add_format(
        {"bold": True, "bg_color": "#1F4E78", "font_color": "#FFFFFF"}
    )
    try:
        for sheet_name, rows in tables.items():
            worksheet = workbook.add_worksheet(sheet_name[:31])
            headers = list(rows[0]) if rows else ["no_records"]
            for column, header in enumerate(headers):
                worksheet.write_string(0, column, header, header_format)
            for row_number, row in enumerate(rows, start=1):
                for column, header in enumerate(headers):
                    value = row.get(header)
                    if value is None:
                        worksheet.write_blank(row_number, column, None)
                    elif isinstance(value, bool):
                        worksheet.write_boolean(row_number, column, value)
                    elif isinstance(value, (int, float)) and not isinstance(value, bool):
                        worksheet.write_number(row_number, column, value)
                    elif isinstance(value, (dict, list)):
                        worksheet.write_string(
                            row_number,
                            column,
                            json.dumps(value, ensure_ascii=False, sort_keys=True),
                        )
                    else:
                        # Explicit write_string plus disabled auto-conversion prevents formula/DDE
                        # injection even when private user text starts with =, +, -, or @.
                        worksheet.write_string(row_number, column, str(value))
            worksheet.freeze_panes(1, 0)
            worksheet.autofilter(0, 0, max(len(rows), 1), len(headers) - 1)
            worksheet.set_column(0, len(headers) - 1, 20)
    finally:
        workbook.close()


def _sha256(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.digest()


async def _mark_export_failed(
    sessions: async_sessionmaker[AsyncSession], export_id: UUID, owner_user_id: UUID, code: str
) -> None:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is not None and row.status != ExportStatus.READY:
            row.status = ExportStatus.FAILED
            row.error_code = code


def _export_lock_key(export_id: UUID) -> int:
    value = int.from_bytes(export_id.bytes[:8], "big", signed=False)
    return value if value < 2**63 else value - 2**64


async def generate_export(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> str:
    """Serialize external ZIP publication even if a queue lease is recovered concurrently."""

    lock_key = _export_lock_key(export_id)
    async with sessions() as lock_session:
        async with lock_session.begin():
            acquired = await lock_session.scalar(select(func.pg_try_advisory_xact_lock(lock_key)))
            if acquired is not True:
                raise OSError("export generation is already active")
            return await _generate_export_once(
                sessions,
                storage,
                settings,
                export_id=export_id,
                owner_user_id=owner_user_id,
            )


async def _generate_export_once(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "export-missing"
        if row.status == ExportStatus.READY:
            return "export-ready"
        if row.status in {ExportStatus.FAILED, ExportStatus.EXPIRED}:
            return "export-settled"
        row.status = ExportStatus.RUNNING
        row.error_code = None
    try:
        tables, photos, snapshot_at, scope, collection_id = await _snapshot(
            sessions, export_id=export_id, owner_user_id=owner_user_id
        )
    except ValueError:
        await _mark_export_failed(sessions, export_id, owner_user_id, "EXPORT_SCOPE_INVALID")
        return "rejected:EXPORT_SCOPE_INVALID"

    try:
        total_original_bytes = 0
        for photo in photos:
            metadata = await storage.head(key=str(photo["object_key"]))
            expected = photo.get("expected_bytes")
            if expected is not None and metadata.byte_size != int(str(expected)):
                raise StorageNotFound("original photo size changed")
            total_original_bytes += metadata.byte_size
            if total_original_bytes > settings.export_max_original_bytes:
                await _mark_export_failed(
                    sessions, export_id, owner_user_id, "EXPORT_ORIGINAL_SIZE_LIMIT"
                )
                return "rejected:EXPORT_ORIGINAL_SIZE_LIMIT"
        with TemporaryDirectory(prefix="smc-export-") as directory:
            root = Path(directory)
            workbook_path = root / "collection.xlsx"
            zip_path = root / "collection-export.zip"
            await asyncio.to_thread(_write_workbook, workbook_path, tables)
            manifest: dict[str, object] = {
                "format": "scale-model-collection-portable-export",
                "version": EXPORT_FORMAT_VERSION,
                "export_id": str(export_id),
                "scope": scope,
                "collection_id": str(collection_id) if collection_id else None,
                "snapshot_at": snapshot_at.isoformat(),
                "files": [
                    "manifest.json",
                    "collection.xlsx",
                    *[str(photo["archive_path"]) for photo in photos],
                ],
                "sheets": {name: len(rows) for name, rows in tables.items()},
                "photos": [],
            }
            with zipfile.ZipFile(
                zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
            ) as archive:
                archive.write(workbook_path, "collection.xlsx")
                photo_entries: list[dict[str, object]] = []
                for index, photo in enumerate(photos):
                    photo_path = root / f"photo-{index}"
                    await storage.download_to_path(key=str(photo["object_key"]), path=photo_path)
                    if photo_path.stat().st_size != int(str(photo["expected_bytes"])):
                        raise StorageNotFound("original photo changed during export")
                    archive.write(photo_path, str(photo["archive_path"]))
                    photo_entries.append(
                        {
                            "media_id": photo["media_id"],
                            "archive_path": photo["archive_path"],
                            "byte_size": photo["expected_bytes"],
                            "sha256": _sha256(photo_path).hex(),
                        }
                    )
                    photo_path.unlink()
                manifest["photos"] = photo_entries
                archive.writestr(
                    "manifest.json",
                    json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode(),
                )
            digest = await asyncio.to_thread(_sha256, zip_path)
            storage_key = f"exports/{owner_user_id}/{export_id}/collection-export.zip"
            await storage.put_path(
                key=storage_key,
                path=zip_path,
                content_type="application/zip",
            )
            byte_size = zip_path.stat().st_size
    except StorageNotFound:
        await _mark_export_failed(sessions, export_id, owner_user_id, "EXPORT_ORIGINAL_MISSING")
        return "rejected:EXPORT_ORIGINAL_MISSING"

    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            await storage.delete(key=storage_key)
            return "export-missing"
        if row.status == ExportStatus.READY:
            return "export-ready"
        ready_at = await _database_now(session)
        expires_at = ready_at + timedelta(hours=settings.export_retention_hours)
        row.status = ExportStatus.READY
        row.snapshot_at = snapshot_at
        row.storage_key = storage_key
        row.byte_size = byte_size
        row.sha256 = digest
        row.manifest_json = manifest
        row.warnings_json = []
        row.error_code = None
        row.expires_at = expires_at
        cleanup_id = UUID(bytes=hashlib.sha256(f"export-expiry:{export_id}".encode()).digest()[:16])
        cleanup_payload = {
            "export_id": str(export_id),
            "owner_user_id": str(owner_user_id),
            "expires_at": expires_at.isoformat(),
        }
        session.add(
            BackgroundJob(
                id=cleanup_id,
                kind="expire_export",
                payload_encrypted=encrypt_job_payload(
                    cleanup_payload, job_id=str(cleanup_id), settings=settings
                ),
                idempotency_key=f"export-expiry:{export_id}:{expires_at.isoformat()}",
                status=JobStatus.QUEUED,
                attempts=0,
                max_attempts=settings.worker_max_attempts,
                run_after=expires_at,
            )
        )
        session.add(
            AuditEvent(
                actor_user_id=owner_user_id,
                target_user_id=owner_user_id,
                action="export.completed",
                resource_type="export_job",
                resource_id=row.id,
                request_id=None,
            )
        )
    return "export-created"


async def expire_export(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    export_id: UUID,
    owner_user_id: UUID,
    expected_expiry: datetime,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or row.expires_at != expected_expiry:
            return "stale-export-expiry"
        now = await _database_now(session)
        if row.expires_at > now:
            raise OSError("export retention is not due")
        storage_key = row.storage_key
    if storage_key is not None:
        await storage.delete(key=storage_key)
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ExportJob)
                .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is not None and row.expires_at == expected_expiry:
            row.status = ExportStatus.EXPIRED
            row.storage_key = None
    return "export-expired"
