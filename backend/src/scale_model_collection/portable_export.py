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
from urllib.parse import quote
from uuid import UUID

import xlsxwriter  # type: ignore[import-untyped]
from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.account_data_export import generate_account_data_export
from scale_model_collection.catalogue_presentation_groups import (
    saratov_copy_ids,
    saratov_label,
    saratov_snapshot_labels,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    BackgroundJob,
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
    ExportJob,
    ExportStatus,
    ItemCharacteristicValue,
    JobStatus,
    Media,
    MediaStatus,
    PackagingRecord,
    Tag,
    User,
    Valuation,
    WishlistItem,
)
from scale_model_collection.personal_item_values import HistoricalDate, readable_label
from scale_model_collection.security import encrypt_job_payload
from scale_model_collection.storage import ObjectStorage, StorageNotFound
from scale_model_collection.xlsx_import import _historical_date

EXPORT_FORMAT_VERSION = "1.3"
XLSX_MAX_CELL_CHARACTERS = 32_767
PORTABLE_XLSX_OVERFLOW_MARKER = " … [full value in data.json]"
READABLE_XLSX_OVERFLOW_MARKERS = {
    "en": " … [truncated; full value available in portable backup]",
    "ru": " … [сокращено; полное значение доступно в переносимой резервной копии]",
}


class ExportOriginalIntegrityError(RuntimeError):
    """An authoritative original no longer matches its frozen database metadata."""


async def _database_now(session: AsyncSession) -> datetime:
    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


def _json_value(value: object) -> object:
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (UUID, Decimal)):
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
    ordering = order_by if isinstance(order_by, tuple) else (order_by,)
    return list(
        (await session.execute(select(model).where(predicate).order_by(*ordering))).scalars().all()
    )


async def _snapshot(
    sessions: async_sessionmaker[AsyncSession],
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> tuple[
    dict[str, list[dict[str, object]]],
    list[dict[str, object]],
    datetime,
    str,
    UUID | None,
    str,
    str,
]:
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
            owner = await session.scalar(select(User).where(User.id == owner_user_id))
            if owner is None:
                raise ValueError("export owner missing")
            snapshot_at = await _database_now(session)
            collection_predicate = Collection.owner_user_id == owner_user_id
            if job.scope == "collection":
                collection_predicate = collection_predicate & (Collection.id == job.collection_id)
            collections = await _models(
                session,
                Collection,
                collection_predicate,
                order_by=(Collection.created_at, Collection.id),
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
                            # Include recoverable trash, never a copy awaiting final cleanup.
                            (
                                CollectionItem.purge_after.is_(None)
                                | (CollectionItem.purge_after > snapshot_at)
                            ),
                        )
                        .order_by(CollectionItem.created_at, CollectionItem.id)
                    )
                )
                .scalars()
                .all()
            )
            item_ids = [item.id for item in items]
            catalogue_item_ids = list(
                dict.fromkeys(
                    item.catalogue_item_id for item in items if item.catalogue_item_id is not None
                )
            )
            catalogue_references: list[dict[str, object]] = []
            if catalogue_item_ids:
                catalogue_rows = (
                    await session.execute(
                        select(
                            CatalogueItem,
                            CatalogueManufacturer,
                            CatalogueBrand,
                            CatalogueSeries,
                            CatalogueScale,
                        )
                        .join(
                            CatalogueManufacturer,
                            CatalogueManufacturer.id == CatalogueItem.manufacturer_id,
                        )
                        .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
                        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                        .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
                        .where(CatalogueItem.id.in_(catalogue_item_ids))
                        .order_by(CatalogueItem.id)
                    )
                ).all()
                for catalogue_item, manufacturer, brand, series, scale in catalogue_rows:
                    catalogue_references.append(
                        {
                            "id": str(catalogue_item.id),
                            "manufacturer_name": manufacturer.name,
                            "brand_name": brand.name if brand else None,
                            "series_name": series.name if series else None,
                            "scale": scale.display_name if scale else None,
                            "name": catalogue_item.name,
                            "article_number": catalogue_item.article_number,
                            "issue_number": catalogue_item.issue_number,
                            "prototype_model": catalogue_item.prototype_model,
                            "colour_name": catalogue_item.colour_name,
                            "release_date": _json_value(catalogue_item.release_date),
                        }
                    )
            item_tags = (
                list(
                    (
                        await session.execute(
                            select(CollectionItemTag)
                            .where(
                                CollectionItemTag.owner_user_id == owner_user_id,
                                CollectionItemTag.collection_item_id.in_(item_ids),
                            )
                            .order_by(
                                CollectionItemTag.collection_item_id,
                                CollectionItemTag.tag_id,
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if item_ids
                else []
            )
            if job.scope == "all":
                tag_predicate = Tag.owner_user_id == owner_user_id
            else:
                referenced_tag_ids = [assignment.tag_id for assignment in item_tags]
                tag_predicate = (Tag.owner_user_id == owner_user_id) & Tag.id.in_(
                    referenced_tag_ids
                )
            tags = list(
                (
                    await session.execute(
                        select(Tag).where(tag_predicate).order_by(Tag.normalized_name, Tag.id)
                    )
                )
                .scalars()
                .all()
            )
            categories = list(
                (
                    await session.execute(
                        select(CollectionCategory)
                        .where(
                            CollectionCategory.owner_user_id == owner_user_id,
                            CollectionCategory.collection_id.in_(collection_ids),
                        )
                        .order_by(
                            CollectionCategory.collection_id,
                            CollectionCategory.sort_order,
                            CollectionCategory.id,
                        )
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
                            CharacteristicDefinition.id,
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
            exchange_offers = (
                list(
                    await session.scalars(
                        select(CollectionItemExchangeOffer)
                        .where(
                            CollectionItemExchangeOffer.owner_user_id == owner_user_id,
                            CollectionItemExchangeOffer.collection_item_id.in_(item_ids),
                        )
                        .order_by(
                            CollectionItemExchangeOffer.collection_item_id,
                            CollectionItemExchangeOffer.created_at,
                        )
                    )
                )
                if item_ids
                else []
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
                            .order_by(
                                Media.collection_item_id,
                                Media.sort_order,
                                Media.created_at,
                                Media.id,
                            )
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

            packaging_rows: list[dict[str, object]] = []
            for value in packaging:
                exported = _row(value)
                # Portable 1.0 already models Packaging as rows. Retain the legacy field as an
                # additive alias while exposing the reconciled orthogonal dimensions.
                exported["status"] = value.presence
                packaging_rows.append(exported)

            tables: dict[str, list[dict[str, object]]] = {
                "Collections": [
                    _row(value, exclude={"showcase_image_mode"}) for value in collections
                ],
                "CollectionItems": [_row(value) for value in items],
                "CatalogueReferences": catalogue_references,
                "Tags": [_row(value) for value in tags],
                "ItemTags": [_row(value) for value in item_tags],
                "Categories": [_row(value) for value in categories],
                "CharacteristicDefinitions": [_row(value) for value in definitions],
                "CharacteristicValues": [_row(value) for value in characteristic_values],
                "Acquisitions": [_row(value) for value in acquisitions],
                "Packaging": packaging_rows,
                "Valuations": [_row(value) for value in valuations],
                "Dispositions": [_row(value) for value in dispositions],
                "CustomEvents": [_row(value) for value in custom_events],
                "CollectionItemExchangeOffers": [
                    {
                        "collection_item_id": str(value.collection_item_id),
                        "created_at": value.created_at.isoformat(),
                        "updated_at": value.updated_at.isoformat(),
                    }
                    for value in exchange_offers
                ],
                "Media": media_rows,
            }
            if job.scope == "all":
                tables["Wishlist"] = [_row(value) for value in wishlist]
                tables["PrivacySettings"] = [{"wishlist_visibility": owner.wishlist_visibility}]
            if job.output_kind == "readable_xlsx":
                # Display labels belong only in the readable workbook. The portable
                # archive must retain exact personal snapshots and factory identities.
                saratov_ids = await saratov_copy_ids(session, items)
                linked = {i.catalogue_item_id for i in wishlist if i.catalogue_item_id}
                labels = await saratov_snapshot_labels(session, linked)
                for copy, data in zip(items, tables["CollectionItems"], strict=True):
                    if copy.id in saratov_ids:
                        data["model_manufacturer"] = saratov_label(job.locale)
                for wish, data in zip(wishlist, tables.get("Wishlist", []), strict=True):
                    if wish.catalogue_item_id in labels:
                        data["manufacturer"] = saratov_label(job.locale)
            return (
                tables,
                media_manifest,
                snapshot_at,
                job.scope,
                job.collection_id,
                job.output_kind,
                job.locale,
            )


def _portable_data_bytes(
    tables: dict[str, list[dict[str, object]]],
    *,
    snapshot_at: datetime,
    scope: str,
    collection_id: UUID | None,
) -> bytes:
    """Serialize the frozen relational snapshot as canonical portable UTF-8 JSON."""

    payload = {
        "format": "scale-model-collection-portable-data",
        "version": EXPORT_FORMAT_VERSION,
        "generated_at": snapshot_at.isoformat(),
        "scope": scope,
        "collection_id": str(collection_id) if collection_id else None,
        "tables": tables,
    }
    return (
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")


def _xlsx_text(value: str, overflow_marker: str) -> str:
    if len(value) <= XLSX_MAX_CELL_CHARACTERS:
        return value
    if len(overflow_marker) >= XLSX_MAX_CELL_CHARACTERS:
        raise ValueError("XLSX overflow marker is too long")
    return value[: XLSX_MAX_CELL_CHARACTERS - len(overflow_marker)] + overflow_marker


def _check_xlsx_write(result: int, *, operation: str) -> None:
    if result != 0:
        raise RuntimeError(f"XLSX {operation} failed with code {result}")


def _write_xlsx_string(
    worksheet: Any,
    row: int,
    column: int,
    value: str,
    *,
    overflow_marker: str,
    cell_format: Any = None,
) -> None:
    rendered = _xlsx_text(value, overflow_marker)
    result = worksheet.write_string(row, column, rendered, cell_format)
    _check_xlsx_write(result, operation="string write")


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
                _write_xlsx_string(
                    worksheet,
                    0,
                    column,
                    header,
                    overflow_marker=PORTABLE_XLSX_OVERFLOW_MARKER,
                    cell_format=header_format,
                )
            for row_number, row in enumerate(rows, start=1):
                for column, header in enumerate(headers):
                    value = row.get(header)
                    if value is None:
                        _check_xlsx_write(
                            worksheet.write_blank(row_number, column, None),
                            operation="blank write",
                        )
                    elif isinstance(value, bool):
                        _check_xlsx_write(
                            worksheet.write_boolean(row_number, column, value),
                            operation="boolean write",
                        )
                    elif isinstance(value, (int, float)) and not isinstance(value, bool):
                        _check_xlsx_write(
                            worksheet.write_number(row_number, column, value),
                            operation="number write",
                        )
                    elif isinstance(value, (dict, list)):
                        _write_xlsx_string(
                            worksheet,
                            row_number,
                            column,
                            json.dumps(value, ensure_ascii=False, sort_keys=True),
                            overflow_marker=PORTABLE_XLSX_OVERFLOW_MARKER,
                        )
                    else:
                        # Explicit write_string plus disabled auto-conversion prevents formula/DDE
                        # injection even when private user text starts with =, +, -, or @.
                        _write_xlsx_string(
                            worksheet,
                            row_number,
                            column,
                            str(value),
                            overflow_marker=PORTABLE_XLSX_OVERFLOW_MARKER,
                        )
            worksheet.freeze_panes(1, 0)
            worksheet.autofilter(0, 0, max(len(rows), 1), len(headers) - 1)
            worksheet.set_column(0, len(headers) - 1, 20)
    finally:
        workbook.close()


def _display_date(row: dict[str, object] | None, prefix: str) -> str:
    if row is None:
        return ""
    parts = {
        key: row.get(f"{prefix}_{key}") for key in ("start", "end", "precision", "display_text")
    }
    if parts["precision"] is None:
        return str(parts["display_text"] or parts["start"] or "")
    try:
        date_value = HistoricalDate.model_validate(parts)
    except ValidationError:
        # Earlier writers could retain a malformed pair. Keep its visible value readable.
        return str(parts["display_text"] or parts["start"] or "")
    display = date_value.display_text
    start, end = date_value.start, date_value.end
    if not display:
        if date_value.precision == "unknown":
            display = "?"
        elif start and date_value.precision == "year":
            display = str(start.year)
        elif start and date_value.precision == "month":
            display = f"{start.month:02d}/{start.year}"
        else:
            display = f"{start} – {end}" if start and end and start != end else str(start or "")
    parsed = _historical_date(display, prefix, [])
    authoritative = date_value.model_dump(mode="json")
    if parsed and all(parsed[key] == authoritative[key] for key in ("start", "end", "precision")):
        return display
    # Keep the readable label first when it cannot encode the original boundaries.
    return f"{display} ⟦{date_value.model_dump_json()}⟧"


def _human_tables(
    tables: dict[str, list[dict[str, object]]], locale: str
) -> dict[str, list[dict[str, object]]]:
    """Flatten canonical records into a readable workbook without internal identifiers."""

    ru = locale == "ru"
    labels = {
        "collection": "Коллекция" if ru else "Collection",
        "former": "Бывшие" if ru else "Former Items",
        "wishlist": "Желаемые модели" if ru else "Wishlist",
    }
    collections = {str(row["id"]): str(row["name"]) for row in tables["Collections"]}
    tag_names = {str(row["id"]): str(row["name"]) for row in tables["Tags"]}
    item_tags: dict[str, list[str]] = {}
    for assignment in tables["ItemTags"]:
        name = tag_names.get(str(assignment["tag_id"]))
        if name:
            item_tags.setdefault(str(assignment["collection_item_id"]), []).append(name)
    for names in item_tags.values():
        names.sort(key=str.casefold)
    categories = {str(row["id"]): str(row["name"]) for row in tables["Categories"]}
    acquisitions = {str(row["collection_item_id"]): row for row in tables["Acquisitions"]}
    packaging: dict[str, dict[str, object]] = {}
    for row in tables["Packaging"]:
        if row.get("voided_at"):
            continue
        item_id = str(row["collection_item_id"])
        candidate_key = (
            str(row.get("acquired_end") or row.get("acquired_start") or ""),
            str(row.get("created_at") or ""),
            str(row.get("id") or ""),
        )
        existing = packaging.get(item_id)
        existing_key = (
            (
                str(existing.get("acquired_end") or existing.get("acquired_start") or ""),
                str(existing.get("created_at") or ""),
                str(existing.get("id") or ""),
            )
            if existing
            else None
        )
        if existing_key is None or candidate_key > existing_key:
            packaging[item_id] = row
    dispositions = {
        str(row["collection_item_id"]): row
        for row in tables["Dispositions"]
        if not row.get("voided_at")
    }
    characteristic_prefix = "Характеристика — " if ru else "Characteristic — "
    definition_names = {}
    for row in tables["CharacteristicDefinitions"]:
        header = f"{characteristic_prefix}{row['name']}"
        value_type = row.get("value_type")
        if value_type and value_type != "text":
            options = row.get("options_json")
            encoded = (
                ":" + quote(json.dumps(options, ensure_ascii=False, separators=(",", ":")), safe="")
                if isinstance(options, list)
                else ""
            )
            # Full definitions stay in Portable. A bounded typed hint makes normal readable
            # workbooks replayable without dedicating an extra import sheet.
            suffix = f" [OMA:{value_type}{encoded}]"
            header += suffix if len(header) + len(suffix) <= 200 else f" [OMA:{value_type}]"
        definition_names[str(row["id"])] = header
    characteristic_headers = list(dict.fromkeys(definition_names.values()))
    characteristic_values: dict[str, dict[str, object]] = {}
    for row in tables["CharacteristicValues"]:
        name = definition_names.get(str(row["definition_id"]))
        if name:
            characteristic_values.setdefault(str(row["collection_item_id"]), {})[name] = row[
                "value_json"
            ]
    superseded_valuation_ids = {
        str(row["supersedes_valuation_id"])
        for row in tables["Valuations"]
        if row.get("supersedes_valuation_id")
    }
    valuations: dict[str, list[dict[str, object]]] = {}
    for row in tables["Valuations"]:
        if not row.get("voided_at") and str(row["id"]) not in superseded_valuation_ids:
            valuations.setdefault(str(row["collection_item_id"]), []).append(row)

    standard_headers = {
        "Collection": "Коллекция" if ru else "Collection",
        "Name": "Название" if ru else "Name",
        "Manufacturer": "Производитель модели" if ru else "Model manufacturer",
        "Vehicle type": "Тип транспорта" if ru else "Vehicle type",
        "Prototype brand": "Марка прототипа" if ru else "Prototype brand",
        "Prototype model": "Модель прототипа" if ru else "Prototype model",
        "Model number": "Номер модели" if ru else "Model number",
        "Issue number": "Номер выпуска" if ru else "Issue number",
        "Article number": "Артикул" if ru else "Article number",
        "Series": "Серия" if ru else "Series",
        "Colour": "Цвет" if ru else "Colour",
        "Production date": "Период производства" if ru else "Production date / period",
        "Scale": "Масштаб" if ru else "Scale",
        "Condition": "Состояние" if ru else "Condition",
        "Category": "Категория" if ru else "Collector category",
        "Tags": "Теги" if ru else "Tags",
        "Acquisition date": "Дата приобретения" if ru else "Acquisition date",
        "Acquisition type": "Тип приобретения" if ru else "Acquisition type",
        "Seller": "Продавец" if ru else "Seller",
        "Source": "Источник" if ru else "Source",
        "Acquisition price": "Цена приобретения" if ru else "Acquisition price",
        "Acquisition currency": "Валюта приобретения" if ru else "Acquisition currency",
        "Acquisition notes": "Заметки о приобретении" if ru else "Acquisition notes",
        "Packaging": "Упаковка" if ru else "Packaging",
        "Packaging kind": "Тип упаковки" if ru else "Packaging kind",
        "Packaging condition": "Состояние упаковки" if ru else "Packaging condition",
        "Packaging description": "Описание упаковки" if ru else "Packaging description",
        "Packaging acquired": "Приобретение упаковки" if ru else "Packaging acquired",
        "Packaging price": "Цена упаковки" if ru else "Packaging price",
        "Packaging currency": "Валюта упаковки" if ru else "Packaging currency",
        "Packaging seller": "Продавец упаковки" if ru else "Packaging seller",
        "Packaging source": "Источник упаковки" if ru else "Packaging source",
        "Packaging notes": "Заметки об упаковке" if ru else "Packaging notes",
        "Current valuations": "Текущие оценки" if ru else "Current valuations",
        "Description": "Описание" if ru else "Description",
        "Private notes": "Личные заметки" if ru else "Private notes",
        "Lifecycle": "Статус владения" if ru else "Lifecycle",
        "Holding role": "Роль экземпляра" if ru else "Holding role",
        "Disposition": "Выбытие" if ru else "Disposition",
        "Disposition date": "Дата выбытия" if ru else "Disposition date",
        "Archived": "В архиве" if ru else "Archived",
        "Recently deleted": "Недавно удалено" if ru else "Recently deleted",
    }

    current_rows: list[dict[str, object]] = []
    former_rows: list[dict[str, object]] = []
    for item in tables["CollectionItems"]:
        item_id = str(item["id"])
        acquired = acquisitions.get(item_id)
        box = packaging.get(item_id)
        disposition = dispositions.get(item_id)
        latest_by_currency: dict[str, dict[str, object]] = {}
        for valuation in sorted(
            valuations.get(item_id, []),
            key=lambda row: (
                str(row.get("valued_end") or row.get("valued_start") or ""),
                str(row.get("created_at") or ""),
                str(row.get("id") or ""),
            ),
        ):
            latest_by_currency[str(valuation["currency"])] = valuation
        export_row: dict[str, object] = {
            standard_headers["Collection"]: collections.get(str(item["collection_id"]), ""),
            standard_headers["Name"]: item.get("name"),
            standard_headers["Manufacturer"]: item.get("model_manufacturer"),
            standard_headers["Vehicle type"]: item.get("vehicle_type"),
            standard_headers["Prototype brand"]: item.get("prototype_brand"),
            standard_headers["Prototype model"]: item.get("prototype_model"),
            standard_headers["Model number"]: item.get("model_number"),
            standard_headers["Issue number"]: item.get("issue_number"),
            standard_headers["Article number"]: item.get("article_number"),
            standard_headers["Series"]: item.get("series"),
            standard_headers["Colour"]: item.get("colour"),
            standard_headers["Production date"]: _display_date(item, "production"),
            standard_headers["Scale"]: item.get("scale"),
            standard_headers["Condition"]: readable_label(
                locale, "condition", item.get("condition")
            ),
            standard_headers["Category"]: categories.get(str(item.get("category_id")), ""),
            standard_headers["Tags"]: "\n".join(item_tags.get(item_id, [])),
            standard_headers["Acquisition date"]: _display_date(acquired, "date"),
            standard_headers["Acquisition type"]: (
                readable_label(locale, "acquisition", acquired.get("acquisition_type"))
                if acquired
                else None
            ),
            standard_headers["Seller"]: acquired.get("seller_name") if acquired else None,
            standard_headers["Source"]: acquired.get("source") if acquired else None,
            standard_headers["Acquisition price"]: acquired.get("price") if acquired else None,
            standard_headers["Acquisition currency"]: acquired.get("currency")
            if acquired
            else None,
            standard_headers["Acquisition notes"]: acquired.get("notes") if acquired else None,
            standard_headers["Packaging"]: (
                readable_label(locale, "packaging", box.get("presence") or box.get("status"))
                if box
                else None
            ),
            standard_headers["Packaging kind"]: (
                readable_label(locale, "packaging_kind", box.get("kind")) if box else None
            ),
            standard_headers["Packaging condition"]: (
                readable_label(locale, "packaging_condition", box.get("condition")) if box else None
            ),
            standard_headers["Packaging description"]: box.get("description") if box else None,
            standard_headers["Packaging acquired"]: _display_date(box, "acquired"),
            standard_headers["Packaging price"]: box.get("acquisition_price") if box else None,
            standard_headers["Packaging currency"]: box.get("currency") if box else None,
            standard_headers["Packaging seller"]: box.get("seller_name") if box else None,
            standard_headers["Packaging source"]: box.get("source") if box else None,
            standard_headers["Packaging notes"]: box.get("notes") if box else None,
            standard_headers["Current valuations"]: "; ".join(
                f"{currency} {value['amount']}"
                for currency, value in sorted(latest_by_currency.items())
            ),
            standard_headers["Description"]: item.get("description"),
            standard_headers["Private notes"]: item.get("private_notes"),
            standard_headers["Lifecycle"]: readable_label(
                locale, "lifecycle", item.get("lifecycle_status")
            ),
            standard_headers["Holding role"]: readable_label(
                locale, "holding", item.get("holding_role")
            ),
            standard_headers["Disposition"]: (
                readable_label(locale, "disposition", disposition.get("kind"))
                if disposition
                else None
            ),
            standard_headers["Disposition date"]: _display_date(disposition, "occurred"),
            standard_headers["Archived"]: bool(item.get("archived_at")),
            standard_headers["Recently deleted"]: bool(item.get("deleted_at")),
            **{header: None for header in characteristic_headers},
            **characteristic_values.get(item_id, {}),
        }
        (current_rows if item.get("lifecycle_status") == "owned" else former_rows).append(
            export_row
        )

    result = {labels["collection"]: current_rows, labels["former"]: former_rows}
    if "Wishlist" in tables:
        wishlist_rows: list[dict[str, object]] = []
        for item in tables["Wishlist"]:
            state = (
                "fulfilled"
                if item.get("fulfilled_at")
                else "dismissed"
                if item.get("dismissed_at")
                else "active"
            )
            wishlist_rows.append(
                {
                    "ID позиции Catalogue" if ru else "Catalogue item ID": item.get(
                        "catalogue_item_id"
                    ),
                    "Название" if ru else "Name": item.get("name"),
                    "Производитель" if ru else "Manufacturer": item.get("manufacturer"),
                    "Серия" if ru else "Series": item.get("series"),
                    "Номер модели" if ru else "Model number": item.get("model_number"),
                    "Приоритет" if ru else "Priority": item.get("priority"),
                    "Целевая коллекция" if ru else "Target collection": collections.get(
                        str(item.get("target_collection_id")), ""
                    ),
                    "Максимальная цена" if ru else "Maximum price": item.get("maximum_price"),
                    "Валюта" if ru else "Currency": item.get("currency"),
                    "Статус" if ru else "State": readable_label(locale, "wishlist", state),
                    "Заметки" if ru else "Notes": item.get("notes"),
                }
            )
        result[labels["wishlist"]] = wishlist_rows
    return result


def _write_human_workbook(
    path: Path, tables: dict[str, list[dict[str, object]]], locale: str
) -> None:
    workbook = xlsxwriter.Workbook(
        path,
        {"constant_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    )
    title_format = workbook.add_format(
        {"bold": True, "font_size": 16, "font_color": "#17385F", "bottom": 2}
    )
    header_format = workbook.add_format(
        {
            "bold": True,
            "bg_color": "#1F4E78",
            "font_color": "#FFFFFF",
            "text_wrap": True,
            "valign": "vcenter",
        }
    )
    wrap_format = workbook.add_format({"text_wrap": True, "valign": "top"})
    overflow_marker = READABLE_XLSX_OVERFLOW_MARKERS[locale]
    try:
        for sheet_name, rows in tables.items():
            worksheet = workbook.add_worksheet(sheet_name[:31])
            headers = list(rows[0]) if rows else ["Нет записей" if locale == "ru" else "No records"]
            if len(headers) == 1:
                _write_xlsx_string(
                    worksheet,
                    0,
                    0,
                    sheet_name,
                    overflow_marker=overflow_marker,
                    cell_format=title_format,
                )
            else:
                _check_xlsx_write(
                    worksheet.merge_range(0, 0, 0, len(headers) - 1, sheet_name, title_format),
                    operation="title merge",
                )
            for column, header in enumerate(headers):
                _write_xlsx_string(
                    worksheet,
                    2,
                    column,
                    header,
                    overflow_marker=overflow_marker,
                    cell_format=header_format,
                )
            for row_number, row in enumerate(rows, start=3):
                for column, header in enumerate(headers):
                    value = row.get(header)
                    if value is None:
                        _check_xlsx_write(
                            worksheet.write_blank(row_number, column, None, wrap_format),
                            operation="blank write",
                        )
                    elif isinstance(value, bool):
                        _check_xlsx_write(
                            worksheet.write_boolean(row_number, column, value, wrap_format),
                            operation="boolean write",
                        )
                    elif isinstance(value, (int, float)) and not isinstance(value, bool):
                        _check_xlsx_write(
                            worksheet.write_number(row_number, column, value, wrap_format),
                            operation="number write",
                        )
                    elif isinstance(value, (dict, list)):
                        _write_xlsx_string(
                            worksheet,
                            row_number,
                            column,
                            json.dumps(value, ensure_ascii=False, sort_keys=True),
                            overflow_marker=overflow_marker,
                            cell_format=wrap_format,
                        )
                    else:
                        _write_xlsx_string(
                            worksheet,
                            row_number,
                            column,
                            str(value),
                            overflow_marker=overflow_marker,
                            cell_format=wrap_format,
                        )
            worksheet.freeze_panes(3, 0)
            worksheet.autofilter(2, 0, max(len(rows) + 2, 3), len(headers) - 1)
            for column, header in enumerate(headers):
                width = (
                    34
                    if any(
                        term in header.lower() for term in ("notes", "description", "замет", "опис")
                    )
                    else 20
                )
                worksheet.set_column(column, column, width)
            worksheet.set_row(2, 34)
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
        if row is not None and row.status in {ExportStatus.QUEUED, ExportStatus.RUNNING}:
            row.status = ExportStatus.FAILED
            row.error_code = code


async def mark_export_terminal_failure(
    session: AsyncSession,
    *,
    export_id: UUID,
    owner_user_id: UUID,
) -> str | None:
    """Settle an exhausted export generation job and return its deterministic artifact key."""

    row = (
        await session.execute(
            select(ExportJob)
            .where(ExportJob.id == export_id, ExportJob.owner_user_id == owner_user_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None or row.status not in {ExportStatus.QUEUED, ExportStatus.RUNNING}:
        return None
    row.status = ExportStatus.FAILED
    row.error_code = "EXPORT_GENERATION_FAILED"
    filename = (
        "collection-readable.xlsx"
        if row.output_kind == "readable_xlsx"
        else "collection-export.zip"
    )
    return f"exports/{owner_user_id}/{export_id}/{filename}"


def _export_lock_key(export_id: UUID) -> int:
    value = int.from_bytes(export_id.bytes[:8], "big", signed=False)
    return value if value < 2**63 else value - 2**64


async def _generate_human_export(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    export_id: UUID,
    owner_user_id: UUID,
    tables: dict[str, list[dict[str, object]]],
    snapshot_at: datetime,
    scope: str,
    collection_id: UUID | None,
    locale: str,
) -> str:
    with TemporaryDirectory(prefix="smc-readable-export-") as directory:
        workbook_path = Path(directory) / "collection-readable.xlsx"
        human_tables = _human_tables(tables, locale)
        await asyncio.to_thread(_write_human_workbook, workbook_path, human_tables, locale)
        digest = await asyncio.to_thread(_sha256, workbook_path)
        storage_key = f"exports/{owner_user_id}/{export_id}/collection-readable.xlsx"
        await storage.put_path(
            key=storage_key,
            path=workbook_path,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        byte_size = workbook_path.stat().st_size
    manifest: dict[str, object] = {
        "format": "scale-model-collection-readable-xlsx",
        "version": "1.0",
        "export_id": str(export_id),
        "scope": scope,
        "collection_id": str(collection_id) if collection_id else None,
        "locale": locale,
        "snapshot_at": snapshot_at.isoformat(),
        "sheets": {name: len(rows) for name, rows in human_tables.items()},
        "photos_included": False,
    }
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
        session.add(
            BackgroundJob(
                id=cleanup_id,
                kind="expire_export",
                payload_encrypted=encrypt_job_payload(
                    {
                        "export_id": str(export_id),
                        "owner_user_id": str(owner_user_id),
                        "expires_at": expires_at.isoformat(),
                    },
                    job_id=str(cleanup_id),
                    settings=settings,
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
        account_data = row.output_kind == "account_data"
    if account_data:
        return await generate_account_data_export(
            sessions,
            storage,
            settings,
            export_id=export_id,
            owner_user_id=owner_user_id,
        )
    try:
        tables, photos, snapshot_at, scope, collection_id, output_kind, locale = await _snapshot(
            sessions, export_id=export_id, owner_user_id=owner_user_id
        )
    except ValueError:
        await _mark_export_failed(sessions, export_id, owner_user_id, "EXPORT_SCOPE_INVALID")
        return "rejected:EXPORT_SCOPE_INVALID"

    if output_kind == "readable_xlsx":
        return await _generate_human_export(
            sessions,
            storage,
            settings,
            export_id=export_id,
            owner_user_id=owner_user_id,
            tables=tables,
            snapshot_at=snapshot_at,
            scope=scope,
            collection_id=collection_id,
            locale=locale,
        )

    try:
        total_original_bytes = 0
        for photo in photos:
            metadata = await storage.head(key=str(photo["object_key"]))
            expected = photo.get("expected_bytes")
            if expected is not None and metadata.byte_size != int(str(expected)):
                raise ExportOriginalIntegrityError("original photo size changed")
            total_original_bytes += metadata.byte_size
            if total_original_bytes > settings.export_max_original_bytes:
                await _mark_export_failed(
                    sessions, export_id, owner_user_id, "EXPORT_ORIGINAL_SIZE_LIMIT"
                )
                return "rejected:EXPORT_ORIGINAL_SIZE_LIMIT"
        with TemporaryDirectory(prefix="smc-export-") as directory:
            root = Path(directory)
            data_path = root / "data.json"
            workbook_path = root / "collection.xlsx"
            zip_path = root / "collection-export.zip"
            data_bytes = _portable_data_bytes(
                tables,
                snapshot_at=snapshot_at,
                scope=scope,
                collection_id=collection_id,
            )
            await asyncio.to_thread(data_path.write_bytes, data_bytes)
            await asyncio.to_thread(_write_workbook, workbook_path, tables)
            data_integrity = {
                "byte_size": data_path.stat().st_size,
                "sha256": _sha256(data_path).hex(),
            }
            workbook_integrity = {
                "byte_size": workbook_path.stat().st_size,
                "sha256": _sha256(workbook_path).hex(),
            }
            manifest: dict[str, object] = {
                "format": "scale-model-collection-portable-export",
                "version": EXPORT_FORMAT_VERSION,
                "export_id": str(export_id),
                "scope": scope,
                "collection_id": str(collection_id) if collection_id else None,
                "snapshot_at": snapshot_at.isoformat(),
                "generated_at": snapshot_at.isoformat(),
                "canonical_data": "data.json",
                "convenience_workbook": "collection.xlsx",
                "files": [
                    "manifest.json",
                    "data.json",
                    "collection.xlsx",
                    *[str(photo["archive_path"]) for photo in photos],
                ],
                "file_integrity": {
                    "data.json": data_integrity,
                    "collection.xlsx": workbook_integrity,
                },
                "sheets": {name: len(rows) for name, rows in tables.items()},
                "tables": {name: len(rows) for name, rows in tables.items()},
                "photos": [],
            }
            with zipfile.ZipFile(
                zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
            ) as archive:
                archive.write(data_path, "data.json")
                archive.write(workbook_path, "collection.xlsx")
                photo_entries: list[dict[str, object]] = []
                file_integrity = manifest["file_integrity"]
                if not isinstance(file_integrity, dict):
                    raise RuntimeError("portable manifest integrity map is invalid")
                for index, photo in enumerate(photos):
                    photo_path = root / f"photo-{index}"
                    await storage.download_to_path(key=str(photo["object_key"]), path=photo_path)
                    if photo_path.stat().st_size != int(str(photo["expected_bytes"])):
                        raise ExportOriginalIntegrityError("original photo changed during export")
                    photo_size = photo_path.stat().st_size
                    photo_sha256 = _sha256(photo_path).hex()
                    archive.write(photo_path, str(photo["archive_path"]))
                    photo_entries.append(
                        {
                            "media_id": photo["media_id"],
                            "archive_path": photo["archive_path"],
                            "byte_size": photo_size,
                            "sha256": photo_sha256,
                        }
                    )
                    file_integrity[str(photo["archive_path"])] = {
                        "byte_size": photo_size,
                        "sha256": photo_sha256,
                    }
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
    except ExportOriginalIntegrityError:
        await _mark_export_failed(sessions, export_id, owner_user_id, "EXPORT_ORIGINAL_INTEGRITY")
        return "rejected:EXPORT_ORIGINAL_INTEGRITY"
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
