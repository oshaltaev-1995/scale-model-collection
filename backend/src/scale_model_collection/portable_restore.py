"""Strict, tenant-safe restore of the canonical Portable ZIP v1.3 format."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import Date, DateTime, LargeBinary, Numeric, func, select
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.collection_item_recovery import (
    RECOVERY_PERIOD,
    DeletionPurpose,
    enqueue_collection_item_purge,
)
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import ImageRejected, ProcessedImage, process_image
from scale_model_collection.models import (
    Acquisition,
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSeries,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CollectionItemExchangeOffer,
    CollectionItemTag,
    CustomEvent,
    Disposition,
    ItemCharacteristicValue,
    Media,
    MediaDerivative,
    MediaStatus,
    PackagingRecord,
    PortableRestoreJob,
    RestoreStatus,
    Tag,
    Valuation,
    WishlistItem,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound

PORTABLE_FORMAT = "scale-model-collection-portable-export"
PORTABLE_DATA_FORMAT = "scale-model-collection-portable-data"
PORTABLE_VERSION = "1.3"
REQUIRED_TABLES = {
    "Collections",
    "CollectionItems",
    "CatalogueReferences",
    "Tags",
    "ItemTags",
    "Categories",
    "CharacteristicDefinitions",
    "CharacteristicValues",
    "Acquisitions",
    "Packaging",
    "Valuations",
    "Dispositions",
    "CustomEvents",
    "CollectionItemExchangeOffers",
    "Media",
}
OPTIONAL_TABLES = {"Wishlist", "PrivacySettings"}
LOGGER = logging.getLogger(__name__)
PORTABLE_WRITE_SETTLE_SECONDS = 30.0
PORTABLE_ADOPTION_SETTLE_SECONDS = 30.0
_DEFERRED_RECONCILIATIONS: set[asyncio.Task[None]] = set()


class RestoreRejected(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class RestoreAttemptCleanupFailed(StorageError):
    """An isolated upload attempt left exact objects requiring an operator retry."""

    def __init__(self, attempt_id: UUID, failed_keys: list[str]) -> None:
        self.attempt_id = attempt_id
        self.failed_keys = tuple(failed_keys)
        self.failed_count = len(failed_keys)
        super().__init__(
            "portable restore attempt cleanup failed "
            f"for attempt {attempt_id}; outstanding keys: {', '.join(failed_keys)}"
        )


@dataclass(frozen=True)
class PendingAttemptWrite:
    """One exact attempt write still running after the bounded cancellation wait."""

    key: str
    task: asyncio.Task[None]


class RestoreUploadCancelled(asyncio.CancelledError):
    """Cancellation carrying exact writes that could not settle within the bound."""

    def __init__(self, pending_writes: tuple[PendingAttemptWrite, ...]) -> None:
        self.pending_writes = pending_writes
        super().__init__("portable restore upload cancelled with pending writes")


@dataclass(frozen=True)
class InspectedArchive:
    sha256: bytes
    byte_size: int
    manifest: dict[str, Any]
    data: dict[str, Any]
    tables: dict[str, list[dict[str, Any]]]
    warnings: tuple[dict[str, object], ...]


@dataclass(frozen=True)
class PreparedPhoto:
    old_media_id: UUID
    new_media_id: UUID
    old_item_id: UUID
    archive_path: str
    source: dict[str, Any]
    body: bytes
    processed: ProcessedImage


def _safe_member_name(name: str) -> bool:
    if not name or "\\" in name or "\x00" in name or name.startswith("/"):
        return False
    path = PurePosixPath(name)
    return not path.is_absolute() and all(part not in {"", ".", ".."} for part in path.parts)


def _read_json(archive: zipfile.ZipFile, name: str, *, maximum: int) -> dict[str, Any]:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise RestoreRejected("RESTORE_REQUIRED_FILE_MISSING") from exc
    if info.file_size > maximum:
        raise RestoreRejected("RESTORE_METADATA_TOO_LARGE")
    try:
        value = json.loads(archive.read(info))
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        raise RestoreRejected("RESTORE_METADATA_INVALID") from exc
    if not isinstance(value, dict):
        raise RestoreRejected("RESTORE_METADATA_INVALID")
    return value


def _hex_digest(value: object) -> str:
    text = str(value)
    if len(text) != 64:
        raise RestoreRejected("RESTORE_MANIFEST_INVALID")
    try:
        bytes.fromhex(text)
    except ValueError as exc:
        raise RestoreRejected("RESTORE_MANIFEST_INVALID") from exc
    return text


def _require_uuid(value: object, code: str = "RESTORE_DATA_INVALID") -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise RestoreRejected(code) from exc


def inspect_archive(path: Path, settings: Settings) -> InspectedArchive:
    """Validate archive shape, limits, canonical payload and every frozen digest."""

    digest = hashlib.sha256()
    byte_size = 0
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            byte_size += len(block)
            if byte_size > settings.restore_max_input_bytes:
                raise RestoreRejected("RESTORE_FILE_TOO_LARGE")
            digest.update(block)
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise RestoreRejected("RESTORE_ARCHIVE_INVALID") from exc
    with archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if len(infos) > settings.restore_max_archive_members:
            raise RestoreRejected("RESTORE_ARCHIVE_MEMBER_LIMIT")
        names: set[str] = set()
        expanded = 0
        for info in infos:
            if not _safe_member_name(info.filename) or info.filename in names:
                raise RestoreRejected("RESTORE_ARCHIVE_PATH_INVALID")
            if info.flag_bits & 0x1:
                raise RestoreRejected("RESTORE_ARCHIVE_ENCRYPTED")
            names.add(info.filename)
            expanded += info.file_size
            if expanded > settings.restore_max_uncompressed_bytes:
                raise RestoreRejected("RESTORE_ARCHIVE_SIZE_LIMIT")
            if info.file_size and (
                info.compress_size == 0
                or info.file_size / info.compress_size > settings.restore_max_compression_ratio
            ):
                raise RestoreRejected("RESTORE_ARCHIVE_COMPRESSION_LIMIT")

        if "manifest.json" not in names:
            # Account-data exports intentionally use another contract and must not be guessed.
            if "account-data.json" in names:
                raise RestoreRejected("RESTORE_ACCOUNT_DATA_UNSUPPORTED")
            raise RestoreRejected("RESTORE_MANIFEST_MISSING")
        manifest = _read_json(archive, "manifest.json", maximum=2 * 1024 * 1024)
        if manifest.get("format") != PORTABLE_FORMAT:
            raise RestoreRejected("RESTORE_FORMAT_UNSUPPORTED")
        if str(manifest.get("version")) != PORTABLE_VERSION:
            raise RestoreRejected("RESTORE_VERSION_UNSUPPORTED")
        if manifest.get("canonical_data") != "data.json":
            raise RestoreRejected("RESTORE_MANIFEST_INVALID")
        listed = manifest.get("files")
        integrity = manifest.get("file_integrity")
        if not isinstance(listed, list) or not all(isinstance(value, str) for value in listed):
            raise RestoreRejected("RESTORE_MANIFEST_INVALID")
        if set(listed) != names or not isinstance(integrity, dict):
            raise RestoreRejected("RESTORE_UNKNOWN_OR_MISSING_FILE")
        if any(
            name not in {"manifest.json", "data.json", "collection.xlsx"}
            and not name.startswith("photos/")
            for name in names
        ):
            raise RestoreRejected("RESTORE_UNKNOWN_OR_MISSING_FILE")
        if "data.json" not in names or "collection.xlsx" not in names:
            raise RestoreRejected("RESTORE_REQUIRED_FILE_MISSING")
        if set(integrity) != names - {"manifest.json"}:
            raise RestoreRejected("RESTORE_MANIFEST_INVALID")
        for name, expected in integrity.items():
            if not isinstance(expected, dict):
                raise RestoreRejected("RESTORE_MANIFEST_INVALID")
            info = archive.getinfo(name)
            if int(expected.get("byte_size", -1)) != info.file_size:
                raise RestoreRejected("RESTORE_CHECKSUM_MISMATCH")
            actual = hashlib.sha256(archive.read(info)).hexdigest()
            if actual != _hex_digest(expected.get("sha256")):
                raise RestoreRejected("RESTORE_CHECKSUM_MISMATCH")

        data = _read_json(
            archive,
            "data.json",
            maximum=min(settings.restore_max_uncompressed_bytes, 512 * 1024 * 1024),
        )
        if data.get("format") != PORTABLE_DATA_FORMAT:
            raise RestoreRejected("RESTORE_DATA_FORMAT_UNSUPPORTED")
        if str(data.get("version")) != PORTABLE_VERSION:
            raise RestoreRejected("RESTORE_VERSION_UNSUPPORTED")
        if data.get("scope") != manifest.get("scope") or data.get("collection_id") != manifest.get(
            "collection_id"
        ):
            raise RestoreRejected("RESTORE_MANIFEST_DATA_MISMATCH")
        raw_tables = data.get("tables")
        if not isinstance(raw_tables, dict):
            raise RestoreRejected("RESTORE_DATA_INVALID")
        if not REQUIRED_TABLES.issubset(raw_tables) or not set(raw_tables).issubset(
            REQUIRED_TABLES | OPTIONAL_TABLES
        ):
            raise RestoreRejected("RESTORE_TABLES_UNSUPPORTED")
        tables: dict[str, list[dict[str, Any]]] = {}
        for name, rows in raw_tables.items():
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                raise RestoreRejected("RESTORE_DATA_INVALID")
            tables[name] = rows
            if int(dict(manifest.get("tables") or {}).get(name, -1)) != len(rows):
                raise RestoreRejected("RESTORE_MANIFEST_DATA_MISMATCH")

        _validate_relationships(tables, manifest)
        warnings: list[dict[str, object]] = []
        if tables.get("PrivacySettings"):
            warnings.append(
                {
                    "code": "RESTORE_PRIVACY_SETTINGS_NOT_APPLIED",
                    "count": len(tables["PrivacySettings"]),
                }
            )
        return InspectedArchive(
            sha256=digest.digest(),
            byte_size=byte_size,
            manifest=manifest,
            data=data,
            tables=tables,
            warnings=tuple(warnings),
        )


def _validate_relationships(
    tables: dict[str, list[dict[str, Any]]], manifest: dict[str, Any]
) -> None:
    collections = {_require_uuid(row.get("id")) for row in tables["Collections"]}
    items = {_require_uuid(row.get("id")): row for row in tables["CollectionItems"]}
    categories = {_require_uuid(row.get("id")): row for row in tables["Categories"]}
    definitions = {_require_uuid(row.get("id")): row for row in tables["CharacteristicDefinitions"]}
    tags = {_require_uuid(row.get("id")) for row in tables["Tags"]}
    if not collections or len(items) != len(tables["CollectionItems"]):
        raise RestoreRejected("RESTORE_DATA_INVALID")
    for row in tables["CollectionItems"]:
        if _require_uuid(row.get("collection_id")) not in collections:
            raise RestoreRejected("RESTORE_RELATIONSHIP_INVALID")
        category = row.get("category_id")
        if category is not None and _require_uuid(category) not in categories:
            raise RestoreRejected("RESTORE_RELATIONSHIP_INVALID")
    item_ids = set(items)
    for name in (
        "Acquisitions",
        "Packaging",
        "Valuations",
        "Dispositions",
        "CustomEvents",
        "CharacteristicValues",
        "CollectionItemExchangeOffers",
        "Media",
    ):
        for row in tables[name]:
            if _require_uuid(row.get("collection_item_id")) not in item_ids:
                raise RestoreRejected("RESTORE_RELATIONSHIP_INVALID")
    for row in tables["ItemTags"]:
        if (
            _require_uuid(row.get("collection_item_id")) not in item_ids
            or _require_uuid(row.get("tag_id")) not in tags
        ):
            raise RestoreRejected("RESTORE_RELATIONSHIP_INVALID")
    for row in tables["CharacteristicValues"]:
        if _require_uuid(row.get("definition_id")) not in definitions:
            raise RestoreRejected("RESTORE_RELATIONSHIP_INVALID")
    media_by_id = {_require_uuid(row.get("id")): row for row in tables["Media"]}
    photos = manifest.get("photos")
    if not isinstance(photos, list) or len(photos) != len(media_by_id):
        raise RestoreRejected("RESTORE_MEDIA_MANIFEST_INVALID")
    seen_paths: set[str] = set()
    for photo in photos:
        if not isinstance(photo, dict):
            raise RestoreRejected("RESTORE_MEDIA_MANIFEST_INVALID")
        media_id = _require_uuid(photo.get("media_id"))
        path = str(photo.get("archive_path", ""))
        media = media_by_id.get(media_id)
        if media is None or media.get("archive_path") != path or path in seen_paths:
            raise RestoreRejected("RESTORE_MEDIA_MANIFEST_INVALID")
        seen_paths.add(path)


def preview_payload(archive: InspectedArchive) -> dict[str, object]:
    tables = archive.tables
    sections = {"collection": 0, "duplicates": 0, "archive": 0, "trash": 0}
    for item in tables["CollectionItems"]:
        if item.get("deleted_at"):
            sections["trash"] += 1
        elif item.get("archived_at") or item.get("lifecycle_status") != "owned":
            sections["archive"] += 1
        elif item.get("holding_role") == "duplicate":
            sections["duplicates"] += 1
        else:
            sections["collection"] += 1
    return {
        "sections": sections,
        "format": PORTABLE_FORMAT,
        "version": PORTABLE_VERSION,
        "scope": archive.manifest.get("scope"),
        "source_sha256": archive.sha256.hex(),
        "collections": [
            {
                "source_id": row.get("id"),
                "name": row.get("name"),
                "items": sum(
                    item.get("collection_id") == row.get("id") for item in tables["CollectionItems"]
                ),
            }
            for row in tables["Collections"]
        ],
        "counts": {name: len(rows) for name, rows in tables.items()},
        "photos": len(tables["Media"]),
        "warnings": list(archive.warnings),
        "publication_policy": "new_private_collections",
    }


def _portable_file(path: Path, settings: Settings) -> Path:
    """Accept the web download or the standalone Portable ZIP, never recursive archives."""
    if path.stat().st_size > settings.restore_max_input_bytes:
        raise RestoreRejected("RESTORE_FILE_TOO_LARGE")
    try:
        with zipfile.ZipFile(path) as outer:
            names = outer.namelist()
            if "backup.zip" not in names:
                return path
            allowed = {
                "report.pdf",
                "collection.pdf",
                "duplicates.pdf",
                "archive.pdf",
                "backup.zip",
            }
            if (
                len(names) != len(set(names))
                or "report.pdf" not in names
                or not set(names) <= allowed
                or any(
                    info.compress_type != zipfile.ZIP_STORED
                    or info.flag_bits & 1
                    or info.file_size != info.compress_size
                    or info.file_size > settings.restore_max_input_bytes
                    or info.orig_filename != info.filename
                    for info in outer.infolist()
                )
            ):
                raise RestoreRejected("RESTORE_ARCHIVE_INVALID")
            # The web writer stores this member verbatim. Ignore PDF contents and
            # validate the extracted file using the exact same portable reader.
            target = path.with_name("portable.zip")
            with outer.open("backup.zip") as source, target.open("xb") as dest:
                shutil.copyfileobj(source, dest, length=1024 * 1024)
            return target
    except (zipfile.BadZipFile, NotImplementedError, EOFError) as exc:
        raise RestoreRejected("RESTORE_ARCHIVE_INVALID") from exc


async def _download_and_inspect(
    storage: ObjectStorage,
    settings: Settings,
    *,
    key: str,
) -> tuple[TemporaryDirectory[str], Path, InspectedArchive]:
    directory = TemporaryDirectory(prefix="smc-restore-")
    path = Path(directory.name) / "restore.zip"
    try:
        await storage.download_to_path(key=key, path=path)
        path = await asyncio.to_thread(_portable_file, path, settings)
        inspected = await asyncio.to_thread(inspect_archive, path, settings)
    except Exception:
        directory.cleanup()
        raise
    return directory, path, inspected


async def prior_restore_present(session: AsyncSession, owner: UUID, digest: bytes) -> bool:
    """A second upload is redundant while its restored records still exist, even in trash."""
    previous = await session.scalars(
        select(PortableRestoreJob).where(
            PortableRestoreJob.owner_user_id == owner,
            PortableRestoreJob.source_sha256 == digest,
            PortableRestoreJob.status.in_([RestoreStatus.APPLYING, RestoreStatus.COMPLETED]),
        )
    )
    for job in previous:
        if job.status == RestoreStatus.APPLYING or not job.result_json.get("items_created"):
            return True
        # A real loss after the copies were permanently purged must still be recoverable.
        collections = job.result_json.get("collection_ids")
        if not isinstance(collections, list):
            return True
        if await session.scalar(
            select(CollectionItem.id)
            .where(
                CollectionItem.owner_user_id == owner,
                CollectionItem.collection_id.in_([UUID(str(key)) for key in collections]),
            )
            .limit(1)
        ):
            return True
    return False


async def inspect_restore(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    restore_id: UUID,
    owner_user_id: UUID,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(PortableRestoreJob)
                .where(
                    PortableRestoreJob.id == restore_id,
                    PortableRestoreJob.owner_user_id == owner_user_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "restore-missing"
        if row.status == RestoreStatus.READY_TO_APPLY:
            return "restore-ready"
        if row.status not in {RestoreStatus.UPLOADED, RestoreStatus.INSPECTING}:
            return "restore-settled"
        row.status = RestoreStatus.INSPECTING
        source_key = row.source_storage_key
    try:
        directory, _, archive = await _download_and_inspect(storage, settings, key=source_key)
    except RestoreRejected as exc:
        async with sessions.begin() as session:
            row = await session.scalar(
                select(PortableRestoreJob).where(
                    PortableRestoreJob.id == restore_id,
                    PortableRestoreJob.owner_user_id == owner_user_id,
                )
            )
            if row is not None:
                row.status = RestoreStatus.FAILED
                row.error_code = exc.code
        return f"rejected:{exc.code}"
    try:
        async with sessions.begin() as session:
            row = (
                await session.execute(
                    select(PortableRestoreJob)
                    .where(
                        PortableRestoreJob.id == restore_id,
                        PortableRestoreJob.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is None:
                return "restore-missing"
            row.source_sha256 = archive.sha256
            row.source_byte_size = archive.byte_size
            # Compare only physical-copy IDs in this account. Two matching catalogue
            # entries may be entirely different copies and must not be deduplicated.
            ids = [_require_uuid(item["id"]) for item in archive.tables["CollectionItems"]]
            existing = 0
            for offset in range(0, len(ids), 5000):
                existing += (
                    await session.scalar(
                        select(func.count())
                        .select_from(CollectionItem)
                        .where(
                            CollectionItem.owner_user_id == owner_user_id,
                            CollectionItem.id.in_(ids[offset : offset + 5000]),
                        )
                    )
                    or 0
                )
            row.preview_json = {
                **preview_payload(archive),
                "existing_items": existing,
                "already_restored": await prior_restore_present(
                    session, owner_user_id, archive.sha256
                ),
            }
            row.error_code = None
            row.status = RestoreStatus.READY_TO_APPLY
    finally:
        directory.cleanup()
    return "restore-inspected"


def _converted(model: Any, source: dict[str, Any], *, exclude: set[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for column in model.__table__.columns:
        if column.name in exclude or column.name not in source:
            continue
        value = source[column.name]
        if value is None:
            values[column.name] = None
        elif isinstance(column.type, PGUUID):
            values[column.name] = _require_uuid(value)
        elif isinstance(column.type, DateTime):
            values[column.name] = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        elif isinstance(column.type, Date):
            values[column.name] = date.fromisoformat(str(value))
        elif isinstance(column.type, Numeric):
            values[column.name] = Decimal(str(value))
        elif isinstance(column.type, LargeBinary):
            values[column.name] = bytes.fromhex(str(value))
        else:
            values[column.name] = value
    return values


async def _compatible_catalogue_ids(
    session: AsyncSession, references: list[dict[str, Any]]
) -> tuple[set[UUID], list[dict[str, object]]]:
    expected = {_require_uuid(row.get("id")): row for row in references}
    if not expected:
        return set(), []
    rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer,
                CatalogueBrand,
                CatalogueSeries,
                CatalogueScale,
            )
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
            .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
            .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
            .where(CatalogueItem.id.in_(expected))
        )
    ).all()
    compatible: set[UUID] = set()
    warnings: list[dict[str, object]] = []
    found: set[UUID] = set()
    for item, manufacturer, brand, series, scale in rows:
        found.add(item.id)
        source = expected[item.id]
        actual = {
            "manufacturer_name": manufacturer.name,
            "brand_name": brand.name if brand else None,
            "series_name": series.name if series else None,
            "scale": scale.display_name if scale else None,
            "name": item.name,
            "article_number": item.article_number,
            "issue_number": item.issue_number,
            "prototype_model": item.prototype_model,
            "colour_name": item.colour_name,
            "release_date": item.release_date.isoformat() if item.release_date else None,
        }
        if all(actual[key] == source.get(key) for key in actual):
            compatible.add(item.id)
        else:
            warnings.append({"code": "RESTORE_CATALOGUE_IDENTITY_CHANGED", "id": str(item.id)})
    for missing in expected.keys() - found:
        warnings.append({"code": "RESTORE_CATALOGUE_IDENTITY_MISSING", "id": str(missing)})
    return compatible, warnings


def _deterministic_id(restore_id: UUID, kind: str, old_id: object) -> UUID:
    return uuid5(restore_id, f"{kind}:{old_id}")


def _source_deletion_purpose(source: dict[str, Any]) -> DeletionPurpose | None:
    """Validate one Portable item state and classify only what its row proves."""

    lifecycle = source.get("lifecycle_status")
    archived = source.get("archived_at") is not None
    deleted = source.get("deleted_at") is not None
    purge_after = source.get("purge_after") is not None
    if deleted != purge_after:
        raise RestoreRejected("RESTORE_ITEM_DELETION_STATE_INVALID")
    if lifecycle == "owned" and archived:
        raise RestoreRejected("RESTORE_ITEM_ARCHIVE_STATE_INVALID")
    if not deleted:
        return None
    if lifecycle == "owned" and not archived:
        return "mistaken_entry"
    if lifecycle in {"sold", "exchanged", "gifted", "lost", "disposed"} and archived:
        return "terminal_archive"
    raise RestoreRejected("RESTORE_ITEM_DELETION_STATE_INVALID")


def _validate_source_item_states(archive: InspectedArchive) -> dict[UUID, DeletionPurpose | None]:
    return {
        _require_uuid(source["id"]): _source_deletion_purpose(source)
        for source in archive.tables["CollectionItems"]
    }


async def _completed_restore_result(
    sessions: async_sessionmaker[AsyncSession],
    *,
    restore_id: UUID,
    owner_user_id: UUID,
) -> dict[str, object] | None:
    async with sessions() as session:
        row = await session.scalar(
            select(PortableRestoreJob).where(
                PortableRestoreJob.id == restore_id,
                PortableRestoreJob.owner_user_id == owner_user_id,
                PortableRestoreJob.status == RestoreStatus.COMPLETED,
                PortableRestoreJob.applied_at.is_not(None),
            )
        )
        if row is None:
            return None
        return dict(row.result_json)


def _unique_restore_name(source: str, requested: str | None, index: int, total: int) -> str:
    base = requested.strip() if requested and total == 1 else f"{source} — restored"
    if total > 1 and requested:
        base = f"{requested.strip()} — {source}"
    return base[:200]


def _prepare_photos(
    path: Path,
    archive: InspectedArchive,
    settings: Settings,
    *,
    restore_id: UUID,
) -> list[PreparedPhoto]:
    photos: list[PreparedPhoto] = []
    with zipfile.ZipFile(path) as bundle:
        for source in archive.tables["Media"]:
            old_id = _require_uuid(source.get("id"))
            old_item_id = _require_uuid(source.get("collection_item_id"))
            archive_path = str(source.get("archive_path"))
            body = bundle.read(archive_path)
            declared = str(source.get("detected_media_type") or source.get("declared_media_type"))
            try:
                processed = process_image(body, declared, settings)
            except ImageRejected as exc:
                raise RestoreRejected(f"RESTORE_{exc.code}") from exc
            photos.append(
                PreparedPhoto(
                    old_media_id=old_id,
                    new_media_id=_deterministic_id(restore_id, "media", old_id),
                    old_item_id=old_item_id,
                    archive_path=archive_path,
                    source=source,
                    body=body,
                    processed=processed,
                )
            )
    return photos


async def _upload_photos(
    storage: ObjectStorage,
    photos: list[PreparedPhoto],
    *,
    restore_id: UUID,
    owner_user_id: UUID,
    attempt_id: UUID,
    uploaded: list[str],
) -> list[str]:
    for photo in photos:
        prefix = _attempt_media_prefix(
            owner_user_id=owner_user_id,
            restore_id=restore_id,
            attempt_id=attempt_id,
            media_id=photo.new_media_id,
        )
        original_key = f"{prefix}/original"
        # Record the intended key before PUT so an ambiguous storage failure still gets an
        # idempotent delete attempt. The namespace belongs only to this invocation.
        uploaded.append(original_key)
        await _put_attempt_object(
            storage,
            key=original_key,
            body=photo.body,
            content_type=photo.processed.detected_media_type,
        )
        for derivative in photo.processed.derivatives:
            key = f"{prefix}/{derivative.kind}.webp"
            uploaded.append(key)
            await _put_attempt_object(
                storage,
                key=key,
                body=derivative.body,
                content_type=derivative.media_type,
            )
    return uploaded


async def _put_attempt_object(
    storage: ObjectStorage,
    *,
    key: str,
    body: bytes,
    content_type: str,
) -> None:
    """Fence a blocking storage PUT so cancellation cannot race an earlier delete.

    S3ObjectStorage delegates the blocking client call to a thread. Cancelling its
    coroutine does not stop that thread, so the PUT task is shielded and given a
    bounded chance to settle before the caller reconciles the attempt namespace.
    """

    parent = asyncio.current_task()
    write = asyncio.create_task(
        storage.put(key=key, body=body, content_type=content_type),
        # Preserve the worker/attempt task identity for existing tracing and fault fencing.
        name=parent.get_name() if parent is not None else f"portable-restore-put:{key}",
    )
    try:
        await asyncio.shield(write)
    except asyncio.CancelledError as cancellation:
        try:
            async with asyncio.timeout(PORTABLE_WRITE_SETTLE_SECONDS):
                await asyncio.shield(write)
        except TimeoutError:
            pending = PendingAttemptWrite(key=key, task=write)
            raise RestoreUploadCancelled((pending,)) from cancellation
        except Exception as error:
            # A settled storage error is reconciled by the exact-key cleanup path.
            LOGGER.warning(
                "Portable restore write settled with an error during cancellation",
                extra={
                    "event": "portable_restore.cancelled_write_failed",
                    "storage_key": key,
                    "error_type": type(error).__name__,
                },
            )
        raise


def _attempt_media_prefix(
    *, owner_user_id: UUID, restore_id: UUID, attempt_id: UUID, media_id: UUID
) -> str:
    return f"restores/{owner_user_id}/{restore_id}/attempts/{attempt_id}/media/{media_id}"


async def _referenced_attempt_keys(
    sessions: async_sessionmaker[AsyncSession],
    *,
    owner_user_id: UUID,
    uploaded: list[str],
) -> set[str]:
    if not uploaded:
        return set()
    referenced: set[str] = set()
    async with sessions() as session:
        for offset in range(0, len(uploaded), 500):
            keys = uploaded[offset : offset + 500]
            referenced.update(
                key
                for key in await session.scalars(
                    select(Media.original_storage_key).where(
                        Media.owner_user_id == owner_user_id,
                        Media.original_storage_key.in_(keys),
                    )
                )
                if key is not None
            )
            referenced.update(
                await session.scalars(
                    select(MediaDerivative.storage_key)
                    .join(Media, Media.id == MediaDerivative.media_id)
                    .where(
                        Media.owner_user_id == owner_user_id,
                        MediaDerivative.storage_key.in_(keys),
                    )
                )
            )
    return referenced


async def _cleanup_unadopted_attempt_objects(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    attempt_id: UUID,
    owner_user_id: UUID,
    uploaded: list[str],
) -> None:
    """Delete only keys from this attempt that no committed Media row adopted."""

    referenced = await _referenced_attempt_keys(
        sessions, owner_user_id=owner_user_id, uploaded=uploaded
    )
    failed_keys: list[str] = []
    for key in reversed(list(dict.fromkeys(uploaded))):
        if key in referenced:
            continue
        try:
            await storage.delete(key=key)
        except StorageNotFound:
            continue
        except StorageError:
            failed_keys.append(key)
    if failed_keys:
        LOGGER.error(
            "Portable restore attempt cleanup requires an operator retry: "
            "restore=%s attempt=%s outstanding_keys=%s",
            restore_id,
            attempt_id,
            failed_keys,
            extra={
                "event": "portable_restore.cleanup_failed",
                "restore_id": str(restore_id),
                "attempt_id": str(attempt_id),
                "failed_object_count": len(failed_keys),
                "outstanding_keys": failed_keys,
            },
        )
        raise RestoreAttemptCleanupFailed(attempt_id, failed_keys)


async def _reconcile_deferred_attempt_writes(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    attempt_id: UUID,
    owner_user_id: UUID,
    uploaded: list[str],
    pending_writes: tuple[PendingAttemptWrite, ...],
) -> None:
    """Best-effort exact reconciliation after the foreground wait expires."""

    for pending in pending_writes:
        try:
            await pending.task
        except Exception as error:
            # Whether the ambiguous PUT succeeded or failed, exact deletion is idempotent.
            LOGGER.warning(
                "Deferred Portable restore write settled with an error",
                extra={
                    "event": "portable_restore.deferred_write_failed",
                    "restore_id": str(restore_id),
                    "attempt_id": str(attempt_id),
                    "storage_key": pending.key,
                    "error_type": type(error).__name__,
                },
            )
    try:
        await _cleanup_unadopted_attempt_objects(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=uploaded,
        )
    except RestoreAttemptCleanupFailed:
        # The cleanup helper already emitted the exact actionable recovery identity.
        return
    LOGGER.info(
        "Deferred Portable restore attempt cleanup reconciled exact objects",
        extra={
            "event": "portable_restore.cleanup_reconciled",
            "restore_id": str(restore_id),
            "attempt_id": str(attempt_id),
        },
    )


def _schedule_deferred_attempt_reconciliation(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    attempt_id: UUID,
    owner_user_id: UUID,
    uploaded: list[str],
    pending_writes: tuple[PendingAttemptWrite, ...],
) -> None:
    outstanding_keys = [pending.key for pending in pending_writes]
    LOGGER.error(
        "Portable restore cancellation exceeded the bounded write-settle wait: "
        "restore=%s attempt=%s outstanding_keys=%s",
        restore_id,
        attempt_id,
        outstanding_keys,
        extra={
            "event": "portable_restore.cleanup_deferred",
            "restore_id": str(restore_id),
            "attempt_id": str(attempt_id),
            "outstanding_keys": outstanding_keys,
        },
    )
    reconciliation = asyncio.create_task(
        _reconcile_deferred_attempt_writes(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=list(uploaded),
            pending_writes=pending_writes,
        ),
        name=f"portable-restore-reconcile:{restore_id}:{attempt_id}",
    )
    _DEFERRED_RECONCILIATIONS.add(reconciliation)

    def settled(task: asyncio.Task[None]) -> None:
        _DEFERRED_RECONCILIATIONS.discard(task)
        if task.cancelled():
            error_type = "CancelledError"
        else:
            error = task.exception()
            if error is None:
                return
            error_type = type(error).__name__
        LOGGER.error(
            "Deferred Portable restore reconciliation did not finish: "
            "restore=%s attempt=%s outstanding_keys=%s",
            restore_id,
            attempt_id,
            outstanding_keys,
            extra={
                "event": "portable_restore.cleanup_deferred_failed",
                "restore_id": str(restore_id),
                "attempt_id": str(attempt_id),
                "outstanding_keys": outstanding_keys,
                "error_type": error_type,
            },
        )

    reconciliation.add_done_callback(settled)


async def _reconcile_deferred_adoption(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    attempt_id: UUID,
    owner_user_id: UUID,
    uploaded: list[str],
    adoption: asyncio.Task[tuple[dict[str, object], bool]],
) -> None:
    """Wait for a conclusive commit/rollback before exact destructive cleanup."""

    try:
        await adoption
    except asyncio.CancelledError:
        # A cancelled adoption task can outlive SQLAlchemy's shielded transaction exit. Its
        # outcome is therefore ambiguous and is never treated as proof of rollback.
        LOGGER.error(
            "Deferred Portable adoption outcome remains unresolved: "
            "restore=%s attempt=%s outstanding_keys=%s",
            restore_id,
            attempt_id,
            uploaded,
            extra={
                "event": "portable_restore.adoption_outcome_unresolved",
                "restore_id": str(restore_id),
                "attempt_id": str(attempt_id),
                "outstanding_keys": uploaded,
            },
        )
        return
    except Exception as error:
        # A non-cancelled _apply_database task can raise only after its transaction context has
        # completed rollback, so reference-aware cleanup is now safe.
        LOGGER.warning(
            "Deferred Portable adoption rolled back before cleanup",
            extra={
                "event": "portable_restore.adoption_rolled_back",
                "restore_id": str(restore_id),
                "attempt_id": str(attempt_id),
                "error_type": type(error).__name__,
            },
        )
    try:
        await _cleanup_unadopted_attempt_objects(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=uploaded,
        )
    except RestoreAttemptCleanupFailed:
        # The cleanup helper emitted exact restore/attempt/key recovery identity.
        return
    LOGGER.info(
        "Deferred Portable adoption cleanup reconciled exact objects",
        extra={
            "event": "portable_restore.adoption_cleanup_reconciled",
            "restore_id": str(restore_id),
            "attempt_id": str(attempt_id),
        },
    )


def _schedule_deferred_adoption_reconciliation(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    attempt_id: UUID,
    owner_user_id: UUID,
    uploaded: list[str],
    adoption: asyncio.Task[tuple[dict[str, object], bool]],
) -> None:
    outstanding_keys = list(dict.fromkeys(uploaded))
    LOGGER.error(
        "Portable restore cancellation exceeded the bounded adoption-outcome wait: "
        "restore=%s attempt=%s outstanding_keys=%s",
        restore_id,
        attempt_id,
        outstanding_keys,
        extra={
            "event": "portable_restore.adoption_cleanup_deferred",
            "restore_id": str(restore_id),
            "attempt_id": str(attempt_id),
            "outstanding_keys": outstanding_keys,
        },
    )
    reconciliation = asyncio.create_task(
        _reconcile_deferred_adoption(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=list(uploaded),
            adoption=adoption,
        ),
        name=f"portable-restore-adoption-reconcile:{restore_id}:{attempt_id}",
    )
    _DEFERRED_RECONCILIATIONS.add(reconciliation)

    def settled(task: asyncio.Task[None]) -> None:
        _DEFERRED_RECONCILIATIONS.discard(task)
        if task.cancelled():
            error_type = "CancelledError"
        else:
            error = task.exception()
            if error is None:
                return
            error_type = type(error).__name__
        LOGGER.error(
            "Deferred Portable adoption reconciliation did not finish: "
            "restore=%s attempt=%s outstanding_keys=%s",
            restore_id,
            attempt_id,
            outstanding_keys,
            extra={
                "event": "portable_restore.adoption_cleanup_deferred_failed",
                "restore_id": str(restore_id),
                "attempt_id": str(attempt_id),
                "outstanding_keys": outstanding_keys,
                "error_type": error_type,
            },
        )

    reconciliation.add_done_callback(settled)


async def apply_restore(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    restore_id: UUID,
    owner_user_id: UUID,
    expected_sha256: bytes,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(PortableRestoreJob)
                .where(
                    PortableRestoreJob.id == restore_id,
                    PortableRestoreJob.owner_user_id == owner_user_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "restore-missing"
        if row.status == RestoreStatus.COMPLETED:
            return "restore-completed"
        if row.status not in {RestoreStatus.READY_TO_APPLY, RestoreStatus.APPLYING}:
            return "restore-settled"
        if row.source_sha256 != expected_sha256:
            row.status = RestoreStatus.FAILED
            row.error_code = "RESTORE_SOURCE_CHANGED"
            return "rejected:RESTORE_SOURCE_CHANGED"
        row.status = RestoreStatus.APPLYING
        source_key = row.source_storage_key
        requested_name = row.requested_collection_name

    directory: TemporaryDirectory[str] | None = None
    uploaded: list[str] = []
    attempt_id = uuid4()
    adoption_task: asyncio.Task[tuple[dict[str, object], bool]] | None = None
    try:
        directory, path, archive = await _download_and_inspect(storage, settings, key=source_key)
        if archive.sha256 != expected_sha256:
            raise RestoreRejected("RESTORE_SOURCE_CHANGED")
        source_deletion_purposes = _validate_source_item_states(archive)
        photos = await asyncio.to_thread(
            _prepare_photos, path, archive, settings, restore_id=restore_id
        )
        await _upload_photos(
            storage,
            photos,
            restore_id=restore_id,
            owner_user_id=owner_user_id,
            attempt_id=attempt_id,
            uploaded=uploaded,
        )
        adoption_task = asyncio.create_task(
            _apply_database(
                sessions,
                archive,
                photos,
                settings=settings,
                source_deletion_purposes=source_deletion_purposes,
                restore_id=restore_id,
                owner_user_id=owner_user_id,
                requested_name=requested_name,
                attempt_id=attempt_id,
            ),
            name=f"portable-restore-adopt:{restore_id}:{attempt_id}",
        )
        # ``asyncio.wait`` fences caller cancellation without forwarding it to the
        # adoption task.  Unlike a discarded ``shield`` wrapper, it also leaves no
        # cancelled proxy future that can report the later rollback exception as
        # unobserved while we inspect the exact task outcome below.
        await asyncio.wait({adoption_task})
        _, adopted = adoption_task.result()
        if not adopted:
            await _cleanup_unadopted_attempt_objects(
                sessions,
                storage,
                restore_id=restore_id,
                attempt_id=attempt_id,
                owner_user_id=owner_user_id,
                uploaded=uploaded,
            )
            return "restore-completed"
    except asyncio.CancelledError as cancellation:
        pending_writes = (
            cancellation.pending_writes if isinstance(cancellation, RestoreUploadCancelled) else ()
        )
        pending_keys = {pending.key for pending in pending_writes}
        settled_keys = [key for key in uploaded if key not in pending_keys]
        adoption_outcome_pending = False
        if adoption_task is not None:
            LOGGER.warning(
                "Portable restore cancellation is waiting for the exact adoption outcome",
                extra={
                    "event": "portable_restore.adoption_outcome_wait",
                    "restore_id": str(restore_id),
                    "attempt_id": str(attempt_id),
                    "outstanding_keys": uploaded,
                },
            )
            if adoption_task.cancelled():
                adoption_outcome_pending = True
                LOGGER.error(
                    "Portable adoption task was cancelled with an ambiguous transaction outcome: "
                    "restore=%s attempt=%s outstanding_keys=%s",
                    restore_id,
                    attempt_id,
                    uploaded,
                    extra={
                        "event": "portable_restore.adoption_outcome_unresolved",
                        "restore_id": str(restore_id),
                        "attempt_id": str(attempt_id),
                        "outstanding_keys": uploaded,
                    },
                )
                cancellation.add_note(
                    "portable restore adoption outcome unresolved for "
                    f"attempt {attempt_id}; outstanding keys: {', '.join(uploaded)}"
                )
            else:
                try:
                    done, _ = await asyncio.wait(
                        {adoption_task}, timeout=PORTABLE_ADOPTION_SETTLE_SECONDS
                    )
                    if adoption_task not in done:
                        adoption_outcome_pending = True
                        _schedule_deferred_adoption_reconciliation(
                            sessions,
                            storage,
                            restore_id=restore_id,
                            attempt_id=attempt_id,
                            owner_user_id=owner_user_id,
                            uploaded=uploaded,
                            adoption=adoption_task,
                        )
                    else:
                        adoption_task.result()
                except asyncio.CancelledError:
                    adoption_outcome_pending = True
                    if not adoption_task.done():
                        _schedule_deferred_adoption_reconciliation(
                            sessions,
                            storage,
                            restore_id=restore_id,
                            attempt_id=attempt_id,
                            owner_user_id=owner_user_id,
                            uploaded=uploaded,
                            adoption=adoption_task,
                        )
                    else:
                        LOGGER.error(
                            "Portable adoption outcome became ambiguous during cancellation: "
                            "restore=%s attempt=%s outstanding_keys=%s",
                            restore_id,
                            attempt_id,
                            uploaded,
                            extra={
                                "event": "portable_restore.adoption_outcome_unresolved",
                                "restore_id": str(restore_id),
                                "attempt_id": str(attempt_id),
                                "outstanding_keys": uploaded,
                            },
                        )
                except Exception as adoption_failure:
                    # Completion of the non-cancelled task means SQLAlchemy finished rollback.
                    LOGGER.warning(
                        "Portable adoption rolled back before cancellation cleanup",
                        extra={
                            "event": "portable_restore.adoption_rolled_back",
                            "restore_id": str(restore_id),
                            "attempt_id": str(attempt_id),
                            "error_type": type(adoption_failure).__name__,
                        },
                    )
        if not adoption_outcome_pending:
            try:
                await _cleanup_unadopted_attempt_objects(
                    sessions,
                    storage,
                    restore_id=restore_id,
                    attempt_id=attempt_id,
                    owner_user_id=owner_user_id,
                    uploaded=settled_keys,
                )
            except RestoreAttemptCleanupFailed as cleanup_failure:
                cancellation.add_note(str(cleanup_failure))
            except Exception as cleanup_failure:
                LOGGER.error(
                    "Portable restore cancellation cleanup could not complete: "
                    "restore=%s attempt=%s outstanding_keys=%s",
                    restore_id,
                    attempt_id,
                    settled_keys,
                    extra={
                        "event": "portable_restore.cleanup_failed",
                        "restore_id": str(restore_id),
                        "attempt_id": str(attempt_id),
                        "outstanding_keys": settled_keys,
                        "error_type": type(cleanup_failure).__name__,
                    },
                )
                cancellation.add_note(
                    "portable restore cancellation cleanup failed for "
                    f"attempt {attempt_id}; outstanding keys: {', '.join(settled_keys)}"
                )
        if pending_writes:
            _schedule_deferred_attempt_reconciliation(
                sessions,
                storage,
                restore_id=restore_id,
                attempt_id=attempt_id,
                owner_user_id=owner_user_id,
                uploaded=uploaded,
                pending_writes=pending_writes,
            )
        raise
    except RestoreRejected as exc:
        await _cleanup_unadopted_attempt_objects(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=uploaded,
        )
        completed = await _completed_restore_result(
            sessions, restore_id=restore_id, owner_user_id=owner_user_id
        )
        if completed is not None:
            return "restore-completed"
        async with sessions.begin() as session:
            row = (
                await session.execute(
                    select(PortableRestoreJob)
                    .where(
                        PortableRestoreJob.id == restore_id,
                        PortableRestoreJob.owner_user_id == owner_user_id,
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            if row is not None and row.status != RestoreStatus.COMPLETED:
                row.status = RestoreStatus.FAILED
                row.error_code = exc.code
        return f"rejected:{exc.code}"
    except Exception:
        await _cleanup_unadopted_attempt_objects(
            sessions,
            storage,
            restore_id=restore_id,
            attempt_id=attempt_id,
            owner_user_id=owner_user_id,
            uploaded=uploaded,
        )
        completed = await _completed_restore_result(
            sessions, restore_id=restore_id, owner_user_id=owner_user_id
        )
        if completed is not None:
            return "restore-completed"
        raise
    finally:
        if directory is not None:
            directory.cleanup()

    return "restore-applied"


async def _apply_database(
    sessions: async_sessionmaker[AsyncSession],
    archive: InspectedArchive,
    photos: list[PreparedPhoto],
    *,
    settings: Settings,
    source_deletion_purposes: dict[UUID, DeletionPurpose | None],
    restore_id: UUID,
    owner_user_id: UUID,
    requested_name: str | None,
    attempt_id: UUID,
) -> tuple[dict[str, object], bool]:
    tables = archive.tables
    collection_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "collection", row["id"])
        for row in tables["Collections"]
    }
    item_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "item", row["id"])
        for row in tables["CollectionItems"]
    }
    category_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "category", row["id"])
        for row in tables["Categories"]
    }
    definition_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "definition", row["id"])
        for row in tables["CharacteristicDefinitions"]
    }
    tag_map: dict[UUID, UUID] = {}
    valuation_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "valuation", row["id"])
        for row in tables["Valuations"]
    }
    disposition_map = {
        _require_uuid(row["id"]): _deterministic_id(restore_id, "disposition", row["id"])
        for row in tables["Dispositions"]
    }
    warnings = list(archive.warnings)
    restored_wishlist = 0
    async with sessions.begin() as session:
        restore_job = (
            await session.execute(
                select(PortableRestoreJob)
                .where(
                    PortableRestoreJob.id == restore_id,
                    PortableRestoreJob.owner_user_id == owner_user_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if restore_job is None:
            raise RestoreRejected("RESTORE_JOB_MISSING")
        if restore_job.status == RestoreStatus.COMPLETED and restore_job.applied_at is not None:
            return dict(restore_job.result_json), False
        if restore_job.status != RestoreStatus.APPLYING:
            raise RestoreRejected("RESTORE_APPLY_STATE_INVALID")
        compatible_catalogue, catalogue_warnings = await _compatible_catalogue_ids(
            session, tables["CatalogueReferences"]
        )
        warnings.extend(catalogue_warnings)
        collection_rows = tables["Collections"]
        for index, source in enumerate(collection_rows):
            old_id = _require_uuid(source["id"])
            session.add(
                Collection(
                    **_converted(
                        Collection,
                        source,
                        exclude={
                            "id",
                            "owner_user_id",
                            "name",
                            "slug",
                            "is_default",
                            "visibility",
                            "showcase_image_mode",
                        },
                    ),
                    id=collection_map[old_id],
                    owner_user_id=owner_user_id,
                    name=_unique_restore_name(
                        str(source.get("name") or "Restored collection"),
                        requested_name,
                        index,
                        len(collection_rows),
                    ),
                    slug=f"restored-{restore_id.hex[:12]}-{index + 1}",
                    is_default=False,
                    visibility="private",
                )
            )
        # These models intentionally do not declare ORM relationships.  Flush each
        # dependency layer explicitly so PostgreSQL sees the remapped parent rows
        # before the child inserts below.
        await session.flush()
        for source in tables["Categories"]:
            old_id = _require_uuid(source["id"])
            old_collection = _require_uuid(source["collection_id"])
            session.add(
                CollectionCategory(
                    **_converted(
                        CollectionCategory,
                        source,
                        exclude={"id", "collection_id", "owner_user_id"},
                    ),
                    id=category_map[old_id],
                    collection_id=collection_map[old_collection],
                    owner_user_id=owner_user_id,
                )
            )
        for source in tables["CharacteristicDefinitions"]:
            old_id = _require_uuid(source["id"])
            old_collection = _require_uuid(source["collection_id"])
            session.add(
                CharacteristicDefinition(
                    **_converted(
                        CharacteristicDefinition,
                        source,
                        exclude={"id", "collection_id", "owner_user_id"},
                    ),
                    id=definition_map[old_id],
                    collection_id=collection_map[old_collection],
                    owner_user_id=owner_user_id,
                )
            )
        await session.flush()
        existing_tags = {
            tag.normalized_name: tag.id
            for tag in (
                await session.execute(select(Tag).where(Tag.owner_user_id == owner_user_id))
            )
            .scalars()
            .all()
        }
        for source in tables["Tags"]:
            old_id = _require_uuid(source["id"])
            normalized_name = str(source["normalized_name"])
            if normalized_name in existing_tags:
                tag_map[old_id] = existing_tags[normalized_name]
                continue
            new_id = _deterministic_id(restore_id, "tag", old_id)
            tag_map[old_id] = new_id
            session.add(
                Tag(
                    **_converted(Tag, source, exclude={"id", "owner_user_id"}),
                    id=new_id,
                    owner_user_id=owner_user_id,
                )
            )
        await session.flush()
        restore_now = utcnow()
        for source in tables["CollectionItems"]:
            old_id = _require_uuid(source["id"])
            old_collection = _require_uuid(source["collection_id"])
            old_catalogue = (
                _require_uuid(source["catalogue_item_id"])
                if source.get("catalogue_item_id") is not None
                else None
            )
            old_category = (
                _require_uuid(source["category_id"])
                if source.get("category_id") is not None
                else None
            )
            deletion_purpose = source_deletion_purposes[old_id]
            deletion_generation_id = (
                _deterministic_id(restore_id, "deletion-generation", old_id)
                if deletion_purpose is not None
                else None
            )
            deleted_at = restore_now if deletion_purpose is not None else None
            purge_after = restore_now + RECOVERY_PERIOD if deletion_purpose is not None else None
            session.add(
                CollectionItem(
                    **_converted(
                        CollectionItem,
                        source,
                        exclude={
                            "id",
                            "owner_user_id",
                            "collection_id",
                            "catalogue_item_id",
                            "category_id",
                            "visibility",
                            "deleted_at",
                            "purge_after",
                            "deletion_generation_id",
                        },
                    ),
                    id=item_map[old_id],
                    owner_user_id=owner_user_id,
                    collection_id=collection_map[old_collection],
                    catalogue_item_id=(
                        old_catalogue if old_catalogue in compatible_catalogue else None
                    ),
                    category_id=category_map.get(old_category) if old_category else None,
                    visibility="private",
                    deleted_at=deleted_at,
                    purge_after=purge_after,
                    deletion_generation_id=deletion_generation_id,
                )
            )
            if (
                deletion_purpose is not None
                and deletion_generation_id is not None
                and deleted_at is not None
                and purge_after is not None
            ):
                enqueue_collection_item_purge(
                    session,
                    settings=settings,
                    item_id=item_map[old_id],
                    owner_user_id=owner_user_id,
                    generation_id=deletion_generation_id,
                    purpose=deletion_purpose,
                    deleted_at=deleted_at,
                    purge_after=purge_after,
                )
        await session.flush()

        for source in tables["ItemTags"]:
            session.add(
                CollectionItemTag(
                    collection_item_id=item_map[_require_uuid(source["collection_item_id"])],
                    tag_id=tag_map[_require_uuid(source["tag_id"])],
                    owner_user_id=owner_user_id,
                    **_converted(
                        CollectionItemTag,
                        source,
                        exclude={"collection_item_id", "tag_id", "owner_user_id"},
                    ),
                )
            )
        for source in tables["CharacteristicValues"]:
            old_collection = _require_uuid(source["collection_id"])
            session.add(
                ItemCharacteristicValue(
                    **_converted(
                        ItemCharacteristicValue,
                        source,
                        exclude={
                            "id",
                            "collection_item_id",
                            "definition_id",
                            "collection_id",
                            "owner_user_id",
                        },
                    ),
                    id=_deterministic_id(restore_id, "characteristic-value", source["id"]),
                    collection_item_id=item_map[_require_uuid(source["collection_item_id"])],
                    definition_id=definition_map[_require_uuid(source["definition_id"])],
                    collection_id=collection_map[old_collection],
                    owner_user_id=owner_user_id,
                )
            )
        simple_specs = (
            ("Acquisitions", Acquisition, "acquisition"),
            ("Packaging", PackagingRecord, "packaging"),
            ("CustomEvents", CustomEvent, "event"),
        )
        for table_name, model, namespace in simple_specs:
            for source in tables[table_name]:
                clean_source = dict(source)
                clean_source.pop("status", None)  # v1.3 legacy Packaging alias.
                session.add(
                    model(
                        **_converted(
                            model,
                            clean_source,
                            exclude={"id", "collection_item_id", "owner_user_id"},
                        ),
                        id=_deterministic_id(restore_id, namespace, source["id"]),
                        collection_item_id=item_map[_require_uuid(source["collection_item_id"])],
                        owner_user_id=owner_user_id,
                    )
                )
        for source in tables["Valuations"]:
            old_id = _require_uuid(source["id"])
            supersedes = source.get("supersedes_valuation_id")
            session.add(
                Valuation(
                    **_converted(
                        Valuation,
                        source,
                        exclude={
                            "id",
                            "collection_item_id",
                            "owner_user_id",
                            "supersedes_valuation_id",
                        },
                    ),
                    id=valuation_map[old_id],
                    collection_item_id=item_map[_require_uuid(source["collection_item_id"])],
                    owner_user_id=owner_user_id,
                    supersedes_valuation_id=(
                        valuation_map[_require_uuid(supersedes)] if supersedes else None
                    ),
                )
            )
        for source in tables["Dispositions"]:
            old_id = _require_uuid(source["id"])
            correction = source.get("correction_of_id")
            session.add(
                Disposition(
                    **_converted(
                        Disposition,
                        source,
                        exclude={
                            "id",
                            "collection_item_id",
                            "owner_user_id",
                            "correction_of_id",
                        },
                    ),
                    id=disposition_map[old_id],
                    collection_item_id=item_map[_require_uuid(source["collection_item_id"])],
                    owner_user_id=owner_user_id,
                    correction_of_id=(
                        disposition_map[_require_uuid(correction)] if correction else None
                    ),
                )
            )
        for source in tables["CollectionItemExchangeOffers"]:
            old_item = _require_uuid(source["collection_item_id"])
            session.add(
                CollectionItemExchangeOffer(
                    **_converted(
                        CollectionItemExchangeOffer,
                        source,
                        exclude={"id", "collection_item_id", "owner_user_id"},
                    ),
                    id=_deterministic_id(restore_id, "exchange-offer", old_item),
                    collection_item_id=item_map[old_item],
                    owner_user_id=owner_user_id,
                )
            )
        photo_by_old = {photo.old_media_id: photo for photo in photos}
        for source in tables["Media"]:
            old_id = _require_uuid(source["id"])
            photo = photo_by_old[old_id]
            prefix = _attempt_media_prefix(
                owner_user_id=owner_user_id,
                restore_id=restore_id,
                attempt_id=attempt_id,
                media_id=photo.new_media_id,
            )
            session.add(
                Media(
                    **_converted(
                        Media,
                        source,
                        exclude={
                            "id",
                            "owner_user_id",
                            "collection_item_id",
                            "quarantine_storage_key",
                            "original_storage_key",
                            "detected_media_type",
                            "byte_size",
                            "width",
                            "height",
                            "processing_status",
                            "error_code",
                            "upload_expires_at",
                            "deleted_at",
                            "objects_deleted_at",
                        },
                    ),
                    id=photo.new_media_id,
                    owner_user_id=owner_user_id,
                    collection_item_id=item_map[photo.old_item_id],
                    quarantine_storage_key=f"{prefix}/quarantine-consumed",
                    original_storage_key=f"{prefix}/original",
                    detected_media_type=photo.processed.detected_media_type,
                    byte_size=photo.processed.byte_size,
                    width=photo.processed.width,
                    height=photo.processed.height,
                    processing_status=MediaStatus.READY,
                    error_code=None,
                    upload_expires_at=utcnow(),
                    deleted_at=None,
                    objects_deleted_at=None,
                )
            )
            for derivative in photo.processed.derivatives:
                session.add(
                    MediaDerivative(
                        id=_deterministic_id(restore_id, f"media-{derivative.kind}", old_id),
                        media_id=photo.new_media_id,
                        kind=derivative.kind,
                        storage_key=f"{prefix}/{derivative.kind}.webp",
                        media_type=derivative.media_type,
                        byte_size=len(derivative.body),
                        width=derivative.width,
                        height=derivative.height,
                    )
                )

        # Account-wide privacy is deliberately not overwritten by a collection restore.
        # Wishlist rows are restored only when they cannot collide with an active identity.
        for source in tables.get("Wishlist", []):
            catalogue_id = (
                _require_uuid(source["catalogue_item_id"])
                if source.get("catalogue_item_id") is not None
                else None
            )
            if catalogue_id is not None and catalogue_id not in compatible_catalogue:
                catalogue_id = None
            if (
                catalogue_id is not None
                and source.get("fulfilled_at") is None
                and source.get("dismissed_at") is None
            ):
                collision = await session.scalar(
                    select(WishlistItem.id).where(
                        WishlistItem.user_id == owner_user_id,
                        WishlistItem.catalogue_item_id == catalogue_id,
                        WishlistItem.fulfilled_at.is_(None),
                        WishlistItem.dismissed_at.is_(None),
                        WishlistItem.deleted_at.is_(None),
                    )
                )
                if collision is not None:
                    warnings.append(
                        {"code": "RESTORE_WISHLIST_DUPLICATE_SKIPPED", "id": str(source["id"])}
                    )
                    continue
            target = source.get("target_collection_id")
            fulfilled = source.get("fulfilled_collection_item_id")
            session.add(
                WishlistItem(
                    **_converted(
                        WishlistItem,
                        source,
                        exclude={
                            "id",
                            "user_id",
                            "target_collection_id",
                            "catalogue_item_id",
                            "fulfilled_collection_item_id",
                        },
                    ),
                    id=_deterministic_id(restore_id, "wishlist", source["id"]),
                    user_id=owner_user_id,
                    target_collection_id=(
                        collection_map.get(_require_uuid(target)) if target else None
                    ),
                    catalogue_item_id=catalogue_id,
                    fulfilled_collection_item_id=(
                        item_map.get(_require_uuid(fulfilled)) if fulfilled else None
                    ),
                )
            )
            restored_wishlist += 1
        await session.flush()
        result: dict[str, object] = {
            "source_sha256": archive.sha256.hex(),
            "collection_ids": [str(value) for value in collection_map.values()],
            "collections_created": len(collection_map),
            "items_created": len(item_map),
            "photos_restored": len(photos),
            "catalogue_links_restored": sum(
                row.get("catalogue_item_id") is not None
                and _require_uuid(row["catalogue_item_id"]) in compatible_catalogue
                for row in tables["CollectionItems"]
            ),
            "wishlist_rows_restored": restored_wishlist,
            "warnings": warnings,
        }
        restore_job.result_json = result
        restore_job.applied_at = utcnow()
        restore_job.status = RestoreStatus.COMPLETED
        restore_job.error_code = None
    return result, True


async def expire_restore(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    restore_id: UUID,
    owner_user_id: UUID,
    expected_expiry: datetime,
) -> str:
    source_key: str | None = None
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(PortableRestoreJob)
                .where(
                    PortableRestoreJob.id == restore_id,
                    PortableRestoreJob.owner_user_id == owner_user_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "restore-missing"
        if row.source_expires_at != expected_expiry or utcnow() < expected_expiry:
            return "restore-expiry-not-due"
        source_key = row.source_storage_key
        if row.status not in {RestoreStatus.COMPLETED, RestoreStatus.FAILED}:
            row.status = RestoreStatus.EXPIRED
            row.error_code = "RESTORE_SOURCE_EXPIRED"
    if source_key is not None:
        try:
            await storage.delete(key=source_key)
        except StorageNotFound:
            pass
    return "restore-expired"


async def mark_restore_terminal_failure(
    session: AsyncSession,
    *,
    restore_id: UUID,
    owner_user_id: UUID,
    job_kind: str,
) -> None:
    row = (
        await session.execute(
            select(PortableRestoreJob)
            .where(
                PortableRestoreJob.id == restore_id,
                PortableRestoreJob.owner_user_id == owner_user_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None or row.status in {
        RestoreStatus.COMPLETED,
        RestoreStatus.FAILED,
        RestoreStatus.EXPIRED,
    }:
        return
    row.status = RestoreStatus.FAILED
    row.error_code = f"RESTORE_{job_kind.upper()}_FAILED"
