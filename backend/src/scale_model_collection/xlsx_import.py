"""Defensive tabular inspection, explicit mapping, and immutable preview normalization."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import zipfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path, PurePosixPath
from typing import Any, cast
from uuid import UUID

from defusedxml import ElementTree  # type: ignore[import-untyped]
from pydantic import ValidationError
from python_calamine import CalamineError, CalamineWorkbook

from scale_model_collection.config import Settings
from scale_model_collection.personal_item_values import (
    MONEY_AMOUNT,
    HistoricalDate,
    normalize_currency,
    readable_code,
    validate_amount_currency,
    validate_packaging_details,
    validated_characteristic_value,
)
from scale_model_collection.tag_domain import TAG_ASSIGNMENT_MAX_COUNT, normalize_tag_name

_CELL_REFERENCE = re.compile(rb'<c\b[^>]*\br="([A-Z]{1,4})([1-9][0-9]*)"[^>]*>', re.I)
_CELL_ELEMENT = re.compile(rb'<c\b[^>]*\br="([A-Z]{1,4})([1-9][0-9]*)"[^>]*>.*?</c>', re.I | re.S)
_DANGEROUS_XML = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.I)
_EXTERNAL_RELATIONSHIP = re.compile(rb'TargetMode\s*=\s*["\']External["\']', re.I)
_WORKSHEET_NAME = re.compile(r"^xl/worksheets/sheet([1-9][0-9]*)\.xml$")
_YEAR_VALUE = r"(?:1[0-9]{3}|20[0-9]{2}|21[0-9]{2})"
_SINGLE_YEAR_SUFFIX = r"(?:\s*(?:г(?:од(?:а)?)?\.{0,2}|year))?"
_RANGE_YEAR_SUFFIX = r"(?:\s*(?:гг\.{0,2}|years?))?"
_ANY_YEAR_SUFFIX = r"(?:\s*(?:г(?:од(?:а)?)?\.{0,2}|гг\.{0,2}|years?))?"
_YEAR = re.compile(rf"^(?P<year>{_YEAR_VALUE}){_SINGLE_YEAR_SUFFIX}$", re.I)
_MONTH_YEAR = re.compile(
    rf"^(?P<month>0?[1-9]|1[0-2])[./-](?P<year>[12][0-9]{{3}})"
    rf"{_SINGLE_YEAR_SUFFIX}$",
    re.I,
)
_DAY_MONTH_YEAR = re.compile(
    r"^(?P<day>0?[1-9]|[12][0-9]|3[01])[./-](?P<month>0?[1-9]|1[0-2])"
    r"[./-](?P<year>[12][0-9]{3})$"
)
_YEAR_RANGE = re.compile(
    rf"^(?P<start>{_YEAR_VALUE})\s*[-–—/]\s*(?P<end>{_YEAR_VALUE})"
    rf"{_RANGE_YEAR_SUFFIX}$",
    re.I,
)
_MONTH_YEAR_RANGE = re.compile(
    r"^(?P<start_month>0?[1-9]|1[0-2])[./-](?P<start_year>[12][0-9]{3})"
    r"\s*(?:[-–—]|to)\s*"
    rf"(?P<end_month>0?[1-9]|1[0-2])[./-](?P<end_year>[12][0-9]{{3}})"
    rf"{_ANY_YEAR_SUFFIX}$",
    re.I,
)
_MONTH_NAMES = {
    "январь": 1,
    "января": 1,
    "февраль": 2,
    "февраля": 2,
    "март": 3,
    "марта": 3,
    "апрель": 4,
    "апреля": 4,
    "май": 5,
    "мая": 5,
    "июнь": 6,
    "июня": 6,
    "июль": 7,
    "июля": 7,
    "август": 8,
    "августа": 8,
    "сентябрь": 9,
    "сентября": 9,
    "октябрь": 10,
    "октября": 10,
    "ноябрь": 11,
    "ноября": 11,
    "декабрь": 12,
    "декабря": 12,
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_NAME_VALUE = "|".join(sorted(map(re.escape, _MONTH_NAMES), key=len, reverse=True))
_NAMED_MONTH_YEAR = re.compile(
    rf"^(?P<month>{_MONTH_NAME_VALUE})\s+(?P<year>{_YEAR_VALUE})"
    rf"{_SINGLE_YEAR_SUFFIX}$",
    re.I,
)
_NAMED_MONTH_SAME_MONTH_YEAR_RANGE = re.compile(
    rf"^(?P<month>{_MONTH_NAME_VALUE})\s+(?P<start>{_YEAR_VALUE})\s*/\s*"
    rf"(?P<end>{_YEAR_VALUE}){_ANY_YEAR_SUFFIX}$",
    re.I,
)
_NAMED_MONTH_YEAR_RANGE = re.compile(
    rf"^(?P<start_month>{_MONTH_NAME_VALUE})\s+(?P<start_year>{_YEAR_VALUE})"
    rf"{_SINGLE_YEAR_SUFFIX}\s*(?:[-–—]|to)\s*"
    rf"(?P<end_month>{_MONTH_NAME_VALUE})\s+(?P<end_year>{_YEAR_VALUE})"
    rf"{_SINGLE_YEAR_SUFFIX}$",
    re.I,
)
_APPROXIMATE_YEAR_PART = re.compile(
    rf"^(?P<part>начало|середина|конец|early|beginning|start|mid(?:dle)?|late|end)\s+"
    rf"(?P<year>{_YEAR_VALUE}){_SINGLE_YEAR_SUFFIX}$",
    re.I,
)
_APPROXIMATE_DECADE_PART = re.compile(
    r"^(?P<part>начало|середина|конец|early|beginning|start|mid(?:dle)?|late|end)\s+"
    r"(?P<decade>(?:1[0-9]{2}|20[0-9])0)\s*-?х\s*(?:гг\.{0,2})?$",
    re.I,
)
_APPROXIMATE_YEAR = re.compile(
    rf"^(?:около|примерно|приблизительно|approx\.?|circa|c\.|[~≈])\s*"
    rf"(?P<start>{_YEAR_VALUE})(?:\s*[-–—/]\s*(?P<end>{_YEAR_VALUE}))?"
    rf"{_ANY_YEAR_SUFFIX}$",
    re.I,
)
_ISO_DATE_RANGE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s*[-–—]\s*(\d{4}-\d{2}-\d{2})$")
_DATE_DETAILS = " ⟦"
_BOX_PRESENCE = re.compile(
    r"^(да|есть|нет|неизвестно|yes|present|no|none|unknown)(?=$|[\s:.,;—–-])",
    re.I,
)
_BOX_KIND = re.compile(
    r"^(оригинал(?:ьная)?|репринт|заменяющая|original|reprint|replacement)(?=$|[\s:.,;—–-])",
    re.I,
)
_BOX_CONTRADICTORY_TEXT = re.compile(
    r"\b(?:без\s+коробки|нет\s+(?:коробки|упаковки)|не\s+оригинал\w*|no\s+box)\b",
    re.I,
)
_CSV_DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}
_CSV_SHEET_NAME = "CSV"
_DOCX_TABLE_PREFIX = "Table "
IMPORT_TAG_DISTINCT_MAX_COUNT = 10_000
_ITEM_TEXT_LIMITS = {
    "name": 240,
    "vehicle_type": 100,
    "prototype_brand": 160,
    "prototype_model": 200,
    "model_manufacturer": 160,
    "model_number": 100,
    "issue_number": 64,
    "article_number": 100,
    "series": 160,
    "scale": 32,
    "colour": 100,
    "condition": 20,
    "description": 50_000,
    "private_notes": 50_000,
    "holding_role": 20,
}
_DIRECT_ITEM_TARGETS = {f"item.{name}" for name in _ITEM_TEXT_LIMITS}
_DATE_TARGETS = {"item.production_date", "acquisition.date", "packaging.date"}
_ACQUISITION_TARGETS = {
    "acquisition.type",
    "acquisition.seller_name",
    "acquisition.source",
    "acquisition.price",
    "acquisition.currency",
    "acquisition.notes",
}
_PACKAGING_TARGETS = {
    "packaging.status",
    "packaging.description",
    "packaging.kind",
    "packaging.condition",
    "packaging.combined",
    "packaging.seller_name",
    "packaging.source",
    "packaging.price",
    "packaging.currency",
    "packaging.notes",
}
_TEXT_TARGET_LIMITS = {
    "acquisition.type": 20,
    "acquisition.seller_name": 200,
    "acquisition.source": 300,
    "acquisition.currency": 3,
    "acquisition.notes": 50_000,
    "packaging.status": 20,
    "packaging.kind": 20,
    "packaging.condition": 20,
    "packaging.combined": 50_000,
    "packaging.description": 50_000,
    "packaging.seller_name": 200,
    "packaging.source": 300,
    "packaging.currency": 3,
    "packaging.notes": 50_000,
}

_HEADER_TERMS = re.compile(
    r"(?:name|item|model|manufacturer|maker|scale|colour|color|article|issue|production|"
    r"purchase|acquisition|seller|category|tags?|notes|packaging|box|модель|название|"
    r"производитель|масштаб|цвет|артикул|год|покупка|продавец|категория|теги|заметки|коробка)",
    re.I,
)


class WorkbookRejected(Exception):
    """An untrusted workbook failed a stable safety or structure rule."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class InspectedWorkbook:
    source_sha256: bytes
    byte_size: int
    source_format: str
    sheets: list[dict[str, object]]
    formula_cells: dict[str, set[tuple[int, int]]]
    embedded_media_count: int


@dataclass(frozen=True)
class PreviewRow:
    source_row_number: int
    status: str
    source: dict[str, object]
    normalized: dict[str, object]
    issues: list[dict[str, object]]


@dataclass(frozen=True)
class PreviewResult:
    rows: list[PreviewRow]
    summary: dict[str, object]
    snapshot_hash: bytes


def _column_number(letters: bytes) -> int:
    value = 0
    for character in letters.upper():
        value = value * 26 + character - 64
    return value


def _safe_archive_name(name: str) -> bool:
    if "\\" in name or name.startswith("/"):
        return False
    path = PurePosixPath(name)
    return bool(path.parts) and all(part not in {"", ".", ".."} for part in path.parts)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _enforce_shared_string_expansion(
    shared_strings_xml: bytes | None,
    worksheet_xml: dict[int, bytes],
    settings: Settings,
) -> None:
    if shared_strings_xml is None:
        return
    try:
        shared_root = ElementTree.fromstring(shared_strings_xml)
        lengths = [
            sum(len(node.text or "") for node in item.iter() if _local_name(node.tag) == "t")
            for item in shared_root.iter()
            if _local_name(item.tag) == "si"
        ]
        expanded = 0
        for payload in worksheet_xml.values():
            root = ElementTree.fromstring(payload)
            for cell in root.iter():
                if _local_name(cell.tag) != "c" or cell.attrib.get("t") != "s":
                    continue
                value = next((node.text for node in cell if _local_name(node.tag) == "v"), None)
                if value is None:
                    continue
                index = int(value)
                if not 0 <= index < len(lengths):
                    raise ValueError("shared string index out of range")
                expanded += lengths[index]
                if expanded > settings.import_max_expanded_text_chars:
                    raise WorkbookRejected("IMPORT_EXPANDED_TEXT_LIMIT")
    except WorkbookRejected:
        raise
    except (ElementTree.ParseError, TypeError, ValueError) as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_XLSX") from exc


def _suggest_header_row(values: Sequence[Sequence[object]], context_rows: int) -> int:
    """Suggest a plausible header while leaving confirmation entirely to the user."""

    best_row = 1
    best_score = 0
    for row_number, row in enumerate(values[:context_rows], start=1):
        labels = [str(value).strip() for value in row if value is not None and str(value).strip()]
        if len(labels) < 2:
            continue
        recognized = sum(bool(_HEADER_TERMS.search(label)) for label in labels)
        unique = len({label.casefold() for label in labels})
        score = recognized * 10 + min(unique, 9)
        if recognized and score > best_score:
            best_row = row_number
            best_score = score
    return best_row


def _serialise_cell(value: object, *, max_chars: int | None = None) -> object:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    text = str(value)
    if max_chars is not None and len(text) > max_chars:
        return f"{text[:max_chars]}…"
    return text


def _archive_preflight(path: Path, settings: Settings) -> tuple[dict[int, bytes], int]:
    if not zipfile.is_zipfile(path):
        raise WorkbookRejected("IMPORT_NOT_XLSX")
    worksheet_xml: dict[int, bytes] = {}
    embedded_media_count = 0
    shared_strings_xml: bytes | None = None
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > settings.import_max_archive_members:
                raise WorkbookRejected("IMPORT_ARCHIVE_MEMBER_LIMIT")
            names = {info.filename for info in infos}
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise WorkbookRejected("IMPORT_NOT_XLSX")
            if any(
                name.lower().endswith("vbaproject.bin")
                or name.lower().startswith("xl/externallinks/")
                for name in names
            ):
                raise WorkbookRejected("IMPORT_ACTIVE_OR_EXTERNAL_CONTENT")
            total_uncompressed = 0
            total_cells = 0
            for info in infos:
                if not _safe_archive_name(info.filename) or info.flag_bits & 0x1:
                    raise WorkbookRejected("IMPORT_UNSAFE_ARCHIVE")
                if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                    raise WorkbookRejected("IMPORT_UNSUPPORTED_COMPRESSION")
                total_uncompressed += info.file_size
                if total_uncompressed > settings.import_max_uncompressed_bytes:
                    raise WorkbookRejected("IMPORT_UNCOMPRESSED_LIMIT")
                if info.file_size and info.compress_size == 0:
                    raise WorkbookRejected("IMPORT_UNSAFE_COMPRESSION_RATIO")
                if info.compress_size and info.file_size / info.compress_size > 100:
                    raise WorkbookRejected("IMPORT_UNSAFE_COMPRESSION_RATIO")
                if info.filename.startswith("xl/media/") and not info.is_dir():
                    embedded_media_count += 1
                worksheet_match = _WORKSHEET_NAME.match(info.filename)
                needs_scan = worksheet_match is not None or info.filename.endswith(
                    (".xml", ".rels")
                )
                if not needs_scan or info.file_size == 0:
                    continue
                payload = archive.read(info)
                if _DANGEROUS_XML.search(payload) or _EXTERNAL_RELATIONSHIP.search(payload):
                    raise WorkbookRejected("IMPORT_ACTIVE_OR_EXTERNAL_CONTENT")
                if worksheet_match is None:
                    if info.filename == "xl/sharedStrings.xml":
                        shared_strings_xml = payload
                    continue
                cells = list(_CELL_REFERENCE.finditer(payload))
                total_cells += len(cells)
                if total_cells > settings.import_max_cells:
                    raise WorkbookRejected("IMPORT_CELL_LIMIT")
                max_row = max((int(cell.group(2)) for cell in cells), default=0)
                max_column = max((_column_number(cell.group(1)) for cell in cells), default=0)
                if max_row > settings.import_max_rows_per_sheet:
                    raise WorkbookRejected("IMPORT_ROW_LIMIT")
                if max_column > settings.import_max_columns:
                    raise WorkbookRejected("IMPORT_COLUMN_LIMIT")
                worksheet_xml[int(worksheet_match.group(1))] = payload
            _enforce_shared_string_expansion(shared_strings_xml, worksheet_xml, settings)
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_XLSX") from exc
    return worksheet_xml, embedded_media_count


def inspect_workbook(path: Path, settings: Settings) -> InspectedWorkbook:
    byte_size = path.stat().st_size
    if byte_size <= 0 or byte_size > settings.import_max_input_bytes:
        raise WorkbookRejected("IMPORT_FILE_SIZE")
    worksheet_xml, embedded_media_count = _archive_preflight(path, settings)
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    try:
        workbook = CalamineWorkbook.from_path(path)
        try:
            if len(workbook.sheet_names) > settings.import_max_sheets:
                raise WorkbookRejected("IMPORT_SHEET_LIMIT")
            sheets: list[dict[str, object]] = []
            formula_cells: dict[str, set[tuple[int, int]]] = {}
            for index, metadata in enumerate(workbook.sheets_metadata, start=1):
                sheet = workbook.get_sheet_by_index(index - 1)
                formulas = {
                    (int(match.group(2)), _column_number(match.group(1)))
                    for match in _CELL_ELEMENT.finditer(worksheet_xml.get(index, b""))
                    if re.search(rb"<f(?:\s|>)", match.group(0), re.I)
                }
                formula_cells[metadata.name] = formulas
                all_values = sheet.to_python(skip_empty_area=False)
                actual_rows = len(all_values)
                actual_columns = max((len(row) for row in all_values), default=0)
                if actual_rows > settings.import_max_rows_per_sheet:
                    raise WorkbookRejected("IMPORT_ROW_LIMIT")
                if actual_columns > settings.import_max_columns:
                    raise WorkbookRejected("IMPORT_COLUMN_LIMIT")
                if any(
                    isinstance(value, str) and len(value) > settings.import_max_cell_text_chars
                    for row in all_values
                    for value in row
                ):
                    raise WorkbookRejected("IMPORT_CELL_TEXT_LIMIT")
                context: list[list[object]] = []
                for row_number, row in enumerate(all_values, start=1):
                    if row_number > settings.import_context_rows:
                        break
                    context.append(
                        [
                            {
                                "value": _serialise_cell(value, max_chars=200),
                                "formula": (row_number, column) in formulas,
                            }
                            for column, value in enumerate(row, start=1)
                        ]
                    )
                sheets.append(
                    {
                        "source_format": "xlsx",
                        "name": metadata.name,
                        "visibility": str(metadata.visible).rsplit(".", 1)[-1].lower(),
                        "type": str(metadata.typ).rsplit(".", 1)[-1].lower(),
                        "rows": actual_rows,
                        "columns": actual_columns,
                        "formula_cells": len(formulas),
                        "suggested_header_row": _suggest_header_row(
                            all_values, settings.import_context_rows
                        ),
                        "context": context,
                    }
                )
        finally:
            workbook.close()
    except WorkbookRejected:
        raise
    except (CalamineError, OSError, RuntimeError, ValueError) as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_XLSX") from exc
    return InspectedWorkbook(
        source_sha256=digest.digest(),
        byte_size=byte_size,
        source_format="xlsx",
        sheets=sheets,
        formula_cells=formula_cells,
        embedded_media_count=embedded_media_count,
    )


def _docx_tables(path: Path, settings: Settings) -> tuple[list[list[list[str]]], int]:
    """Read only simple Word tables; text outside tables is intentionally ignored."""

    if not zipfile.is_zipfile(path):
        raise WorkbookRejected("IMPORT_NOT_DOCX")
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > settings.import_max_archive_members:
                raise WorkbookRejected("IMPORT_ARCHIVE_MEMBER_LIMIT")
            names = {info.filename for info in infos}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise WorkbookRejected("IMPORT_NOT_DOCX")
            if any(
                name.lower().endswith("vbaproject.bin")
                or name.lower().startswith("word/embeddings/")
                for name in names
            ):
                raise WorkbookRejected("IMPORT_ACTIVE_OR_EXTERNAL_CONTENT")
            total_uncompressed = 0
            for info in infos:
                if not _safe_archive_name(info.filename) or info.flag_bits & 0x1:
                    raise WorkbookRejected("IMPORT_UNSAFE_ARCHIVE")
                if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                    raise WorkbookRejected("IMPORT_UNSUPPORTED_COMPRESSION")
                total_uncompressed += info.file_size
                if total_uncompressed > settings.import_max_uncompressed_bytes:
                    raise WorkbookRejected("IMPORT_UNCOMPRESSED_LIMIT")
                if info.file_size and info.compress_size == 0:
                    raise WorkbookRejected("IMPORT_UNSAFE_COMPRESSION_RATIO")
                if info.compress_size and info.file_size / info.compress_size > 100:
                    raise WorkbookRejected("IMPORT_UNSAFE_COMPRESSION_RATIO")
                if info.filename.endswith((".xml", ".rels")):
                    payload = archive.read(info)
                    if _DANGEROUS_XML.search(payload) or _EXTERNAL_RELATIONSHIP.search(payload):
                        raise WorkbookRejected("IMPORT_ACTIVE_OR_EXTERNAL_CONTENT")
            payload = archive.read("word/document.xml")
    except WorkbookRejected:
        raise
    except (OSError, zipfile.BadZipFile, KeyError, RuntimeError) as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_DOCX") from exc

    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_DOCX") from exc
    tables: list[list[list[str]]] = []
    total_cells = 0
    total_text = 0
    for table in (node for node in root.iter() if _local_name(node.tag) == "tbl"):
        if any(_local_name(node.tag) == "tbl" for child in table for node in child.iter()):
            raise WorkbookRejected("IMPORT_DOCX_COMPLEX_TABLE")
        if any(_local_name(node.tag) in {"gridSpan", "vMerge"} for node in table.iter()):
            raise WorkbookRejected("IMPORT_DOCX_COMPLEX_TABLE")
        rows: list[list[str]] = []
        for row in (node for node in table if _local_name(node.tag) == "tr"):
            cells: list[str] = []
            for cell in (node for node in row if _local_name(node.tag) == "tc"):
                paragraphs: list[str] = []
                for paragraph in (node for node in cell if _local_name(node.tag) == "p"):
                    value = "".join(
                        node.text or ""
                        for node in paragraph.iter()
                        if _local_name(node.tag) in {"t", "tab", "br"}
                    )
                    paragraphs.append(value)
                value = "\n".join(part for part in paragraphs if part)
                if len(value) > settings.import_max_cell_text_chars:
                    raise WorkbookRejected("IMPORT_CELL_TEXT_LIMIT")
                total_text += len(value)
                total_cells += 1
                cells.append(value)
            rows.append(cells)
        if rows:
            width = max((len(row) for row in rows), default=0)
            if len(rows) > settings.import_max_rows_per_sheet:
                raise WorkbookRejected("IMPORT_ROW_LIMIT")
            if width > settings.import_max_columns:
                raise WorkbookRejected("IMPORT_COLUMN_LIMIT")
            tables.append([row + [""] * (width - len(row)) for row in rows])
    if not tables:
        raise WorkbookRejected("IMPORT_DOCX_NO_TABLES")
    if len(tables) > settings.import_max_sheets:
        raise WorkbookRejected("IMPORT_SHEET_LIMIT")
    if total_cells > settings.import_max_cells:
        raise WorkbookRejected("IMPORT_CELL_LIMIT")
    if total_text > settings.import_max_expanded_text_chars:
        raise WorkbookRejected("IMPORT_EXPANDED_TEXT_LIMIT")
    return tables, total_text


def inspect_docx(path: Path, settings: Settings) -> InspectedWorkbook:
    byte_size = path.stat().st_size
    if byte_size <= 0 or byte_size > settings.import_max_input_bytes:
        raise WorkbookRejected("IMPORT_FILE_SIZE")
    payload = path.read_bytes()
    tables, _total_text = _docx_tables(path, settings)
    sheets = []
    for index, rows in enumerate(tables, start=1):
        width = max((len(row) for row in rows), default=0)
        context = [
            [{"value": _serialise_cell(value, max_chars=200), "formula": False} for value in row]
            for row in rows[: settings.import_context_rows]
        ]
        sheets.append(
            {
                "source_format": "docx",
                "name": f"{_DOCX_TABLE_PREFIX}{index}",
                "visibility": "visible",
                "type": "docx_table",
                "rows": len(rows),
                "columns": width,
                "formula_cells": 0,
                "suggested_header_row": _suggest_header_row(rows, settings.import_context_rows),
                "context": context,
            }
        )
    return InspectedWorkbook(
        source_sha256=hashlib.sha256(payload).digest(),
        byte_size=byte_size,
        source_format="docx",
        sheets=sheets,
        formula_cells={},
        embedded_media_count=0,
    )


def _decode_csv(path: Path, settings: Settings) -> tuple[str, int, bytes, str]:
    byte_size = path.stat().st_size
    if byte_size <= 0 or byte_size > settings.import_max_input_bytes:
        raise WorkbookRejected("IMPORT_FILE_SIZE")
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).digest()
    encoding = "utf-8-bom" if payload.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        return payload.decode("utf-8-sig"), byte_size, digest, encoding
    except UnicodeDecodeError as exc:
        raise WorkbookRejected("IMPORT_CSV_ENCODING") from exc


def _csv_sample_score(text: str, delimiter: str, context_rows: int) -> tuple[int, int, int] | None:
    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        rows: list[list[str]] = []
        for row in reader:
            if any(value.strip() for value in row):
                rows.append(row)
            if len(rows) >= context_rows:
                break
    except csv.Error:
        return None
    widths = [len(row) for row in rows]
    multi_column = [width for width in widths if width > 1]
    if not multi_column:
        return None
    width, count = Counter(multi_column).most_common(1)[0]
    if count < 2 and len(widths) > 1:
        return None
    if len(widths) > 2 and count * 2 <= len(widths):
        return None
    noise = sum(abs(candidate - width) for candidate in widths)
    return count, width, -noise


def _choose_csv_delimiter(text: str, mode: str, settings: Settings) -> tuple[str, str]:
    if mode in _CSV_DELIMITERS:
        return mode, _CSV_DELIMITERS[mode]
    if mode != "auto":
        raise WorkbookRejected("IMPORT_CSV_DELIMITER_INVALID")
    scored = {
        name: score
        for name, delimiter in _CSV_DELIMITERS.items()
        if (score := _csv_sample_score(text, delimiter, settings.import_context_rows)) is not None
    }
    if not scored:
        raise WorkbookRejected("IMPORT_CSV_DELIMITER_AMBIGUOUS")
    best = max(scored.values())
    winners = [name for name, score in scored.items() if score == best]
    if len(winners) != 1:
        raise WorkbookRejected("IMPORT_CSV_DELIMITER_AMBIGUOUS")
    name = winners[0]
    return name, _CSV_DELIMITERS[name]


def _read_csv_rows(text: str, delimiter: str, settings: Settings) -> list[list[str]]:
    rows: list[list[str]] = []
    cells = 0
    try:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        for row in reader:
            if len(rows) >= settings.import_max_rows_per_sheet:
                raise WorkbookRejected("IMPORT_ROW_LIMIT")
            if len(row) > settings.import_max_columns:
                raise WorkbookRejected("IMPORT_COLUMN_LIMIT")
            cells += len(row)
            if cells > settings.import_max_cells:
                raise WorkbookRejected("IMPORT_CELL_LIMIT")
            if any(len(value) > settings.import_max_cell_text_chars for value in row):
                raise WorkbookRejected("IMPORT_CELL_TEXT_LIMIT")
            rows.append(row)
    except WorkbookRejected:
        raise
    except csv.Error as exc:
        raise WorkbookRejected("IMPORT_CSV_MALFORMED") from exc
    return rows


def inspect_csv(
    path: Path, settings: Settings, *, delimiter_mode: str = "auto"
) -> InspectedWorkbook:
    text, byte_size, digest, encoding = _decode_csv(path, settings)
    if not text.strip():
        raise WorkbookRejected("IMPORT_CSV_EMPTY")
    delimiter_name, delimiter = _choose_csv_delimiter(text, delimiter_mode, settings)
    rows = _read_csv_rows(text, delimiter, settings)
    if not rows:
        raise WorkbookRejected("IMPORT_CSV_EMPTY")
    columns = max((len(row) for row in rows), default=0)
    context = [
        [{"value": _serialise_cell(value, max_chars=200), "formula": False} for value in row]
        for row in rows[: settings.import_context_rows]
    ]
    sheet = {
        "source_format": "csv",
        "encoding": encoding,
        "delimiter_mode": delimiter_mode,
        "delimiter": delimiter_name,
        "name": _CSV_SHEET_NAME,
        "visibility": "visible",
        "type": "csv",
        "rows": len(rows),
        "columns": columns,
        "formula_cells": 0,
        "suggested_header_row": _suggest_header_row(rows, settings.import_context_rows),
        "context": context,
    }
    return InspectedWorkbook(
        source_sha256=digest,
        byte_size=byte_size,
        source_format="csv",
        sheets=[sheet],
        formula_cells={_CSV_SHEET_NAME: set()},
        embedded_media_count=0,
    )


def inspect_tabular_source(
    path: Path,
    settings: Settings,
    *,
    source_format: str,
    delimiter_mode: str = "auto",
) -> InspectedWorkbook:
    if source_format == "xlsx":
        return inspect_workbook(path, settings)
    if source_format == "csv":
        return inspect_csv(path, settings, delimiter_mode=delimiter_mode)
    if source_format == "docx":
        return inspect_docx(path, settings)
    raise WorkbookRejected("IMPORT_SOURCE_FORMAT_INVALID")


def _issue(code: str, *, field: str | None = None, blocking: bool = False) -> dict[str, object]:
    value: dict[str, object] = {"code": code, "blocking": blocking}
    if field is not None:
        value["field"] = field
    return value


def _text(value: object, limit: int, field: str, issues: list[dict[str, object]]) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    cleaned = str(value).strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        issues.append(_issue("VALUE_TOO_LONG", field=field, blocking=True))
        return None
    return cleaned


def _decimal(value: object, field: str, issues: list[dict[str, object]]) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    source = str(value).strip()
    cleaned = source.replace("\u00a0", "").replace(" ", "")
    normalized_format = cleaned != source
    if cleaned.count(",") == 1 and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
        normalized_format = True
    try:
        number = MONEY_AMOUNT.validate_python(cleaned)
    except ValidationError:
        issues.append(_issue("MONEY_INVALID", field=field, blocking=True))
        return None
    if normalized_format:
        issues.append(_issue("MONEY_FORMAT_NORMALIZED", field=field))
    # Decimal preserves a scale even for zero. Never format an unbounded exponent.
    return format(number, "f") if number != 0 else "0"


def _month_boundaries(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return start, date.fromordinal(next_month.toordinal() - 1)


def _date_result(
    start: date | None,
    end: date | None,
    precision: str,
    display: str,
) -> dict[str, object]:
    return {
        "start": start.isoformat() if start else None,
        "end": end.isoformat() if end else None,
        "precision": precision,
        "display_text": display,
    }


def _approximate_result(
    *,
    start: date,
    end: date,
    display: str,
    field: str,
    issues: list[dict[str, object]],
) -> dict[str, object]:
    issues.append(_issue("APPROXIMATE_DATE_PRESERVED", field=field))
    return _date_result(start, end, "approximate", display)


def _historical_date(
    value: object, field: str, issues: list[dict[str, object]]
) -> dict[str, object] | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        iso = value.isoformat()
        return {"start": iso, "end": iso, "precision": "exact_day", "display_text": iso}
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        numeric_value = float(value)
        numeric_year = int(numeric_value) if math.isfinite(numeric_value) else 0
        if numeric_value.is_integer() and 1000 <= numeric_year <= 2199:
            display = str(numeric_year)
            return _date_result(
                date(numeric_year, 1, 1), date(numeric_year, 12, 31), "year", display
            )
    display = str(value).strip()
    if display.startswith("{") or (_DATE_DETAILS in display and display.endswith("⟧")):
        encoded = display if display.startswith("{") else display.rsplit(_DATE_DETAILS, 1)[1][:-1]
        try:
            return HistoricalDate.model_validate_json(encoded).model_dump(mode="json")
        except ValidationError:
            issues.append(_issue("DATE_UNRECOGNISED", field=field, blocking=True))
            return None
    if len(display) > 160:
        issues.append(_issue("VALUE_TOO_LONG", field=field, blocking=True))
        return None
    if display.casefold() in {"unknown", "неизвестно", "неизв.", "?"}:
        return {"start": None, "end": None, "precision": "unknown", "display_text": display}
    try:
        exact = date.fromisoformat(display)
    except ValueError:
        exact = None
    if exact is not None:
        return _date_result(exact, exact, "exact_day", display)
    if match := _ISO_DATE_RANGE.fullmatch(display):
        try:
            start, end = (date.fromisoformat(part) for part in match.groups())
        except ValueError:
            pass
        else:
            if end >= start:
                return _date_result(start, end, "range", display)
    if match := _DAY_MONTH_YEAR.match(display):
        try:
            exact = date(
                int(match.group("year")), int(match.group("month")), int(match.group("day"))
            )
        except ValueError:
            pass
        else:
            return _date_result(exact, exact, "exact_day", display)
    if match := _NAMED_MONTH_SAME_MONTH_YEAR_RANGE.match(display):
        month = _MONTH_NAMES[match.group("month").casefold()]
        start_year, end_year = int(match.group("start")), int(match.group("end"))
        if end_year >= start_year:
            start, _ = _month_boundaries(start_year, month)
            _, end = _month_boundaries(end_year, month)
            return _date_result(start, end, "range", display)
    if match := _NAMED_MONTH_YEAR_RANGE.match(display):
        start_month = _MONTH_NAMES[match.group("start_month").casefold()]
        end_month = _MONTH_NAMES[match.group("end_month").casefold()]
        start_year, end_year = int(match.group("start_year")), int(match.group("end_year"))
        start, _ = _month_boundaries(start_year, start_month)
        _, end = _month_boundaries(end_year, end_month)
        if end >= start:
            return _date_result(start, end, "range", display)
    if match := _MONTH_YEAR_RANGE.match(display):
        start_year, end_year = int(match.group("start_year")), int(match.group("end_year"))
        start_month, end_month = int(match.group("start_month")), int(match.group("end_month"))
        start, _ = _month_boundaries(start_year, start_month)
        _, end = _month_boundaries(end_year, end_month)
        if end >= start:
            return _date_result(start, end, "range", display)
    if match := _NAMED_MONTH_YEAR.match(display):
        year = int(match.group("year"))
        month = _MONTH_NAMES[match.group("month").casefold()]
        start, end = _month_boundaries(year, month)
        return _date_result(start, end, "month", display)
    if match := _MONTH_YEAR.match(display):
        year, month = int(match.group("year")), int(match.group("month"))
        start, end = _month_boundaries(year, month)
        return _date_result(start, end, "month", display)
    if match := _YEAR.match(display):
        year = int(match.group("year"))
        return _date_result(date(year, 1, 1), date(year, 12, 31), "year", display)
    if match := _YEAR_RANGE.match(display):
        start_year, end_year = int(match.group("start")), int(match.group("end"))
        if end_year >= start_year:
            return _date_result(date(start_year, 1, 1), date(end_year, 12, 31), "range", display)
    if match := _APPROXIMATE_YEAR_PART.match(display):
        year = int(match.group("year"))
        part = match.group("part").casefold()
        if part in {"начало", "early", "beginning", "start"}:
            start, end = date(year, 1, 1), date(year, 4, 30)
        elif part in {"середина", "mid", "middle"}:
            start, end = date(year, 5, 1), date(year, 8, 31)
        else:
            start, end = date(year, 9, 1), date(year, 12, 31)
        return _approximate_result(
            start=start, end=end, display=display, field=field, issues=issues
        )
    if match := _APPROXIMATE_DECADE_PART.match(display):
        decade = int(match.group("decade"))
        part = match.group("part").casefold()
        if part in {"начало", "early", "beginning", "start"}:
            start, end = date(decade, 1, 1), date(decade + 2, 12, 31)
        elif part in {"середина", "mid", "middle"}:
            start, end = date(decade + 3, 1, 1), date(decade + 6, 12, 31)
        else:
            start, end = date(decade + 7, 1, 1), date(decade + 9, 12, 31)
        return _approximate_result(
            start=start, end=end, display=display, field=field, issues=issues
        )
    if match := _APPROXIMATE_YEAR.match(display):
        start_year = int(match.group("start"))
        end_year = int(match.group("end") or start_year)
        if end_year >= start_year:
            return _approximate_result(
                start=date(start_year, 1, 1),
                end=date(end_year, 12, 31),
                display=display,
                field=field,
                issues=issues,
            )
    issues.append(_issue("DATE_UNRECOGNISED", field=field, blocking=True))
    return None


def _normalise_scale(value: object, issues: list[dict[str, object]]) -> str | None:
    cleaned = _text(value, 32, "item.scale", issues)
    if cleaned is None:
        return None
    match = re.fullmatch(r"1\s*[/,:xх]\s*([1-9][0-9]{0,3})", cleaned, re.I)
    return f"1:{match.group(1)}" if match else cleaned


def _normalise_custom(
    value: object,
    target: str,
    mapping: dict[str, object],
    issues: list[dict[str, object]],
) -> object | None:
    if value is None or not str(value).strip():
        return None
    type_map = mapping.get("custom_types")
    definition = type_map.get(target) if isinstance(type_map, dict) else None
    if not isinstance(definition, dict):
        issues.append(_issue("CUSTOM_DEFINITION_UNRESOLVED", field=target, blocking=True))
        return None
    value_type = str(definition.get("value_type"))
    if value_type == "text":
        return _text(value, 50_000, target, issues)
    if value_type == "number":
        cleaned = str(value).strip().replace("\u00a0", "").replace(" ", "")
        if cleaned.count(",") == 1 and "." not in cleaned:
            cleaned = cleaned.replace(",", ".")
        try:
            return validated_characteristic_value(value_type, cleaned)
        except ValueError:
            issues.append(_issue("CUSTOM_NUMBER_INVALID", field=target, blocking=True))
            return None
    if value_type == "boolean":
        cleaned = str(value).strip().casefold()
        if cleaned in {"1", "1.0", "true", "yes", "да"}:
            return True
        if cleaned in {"0", "0.0", "false", "no", "нет"}:
            return False
        issues.append(_issue("CUSTOM_BOOLEAN_INVALID", field=target, blocking=True))
        return None
    if value_type == "date":
        return _historical_date(value, target, issues)
    option_text = _text(value, 50_000, target, issues)
    if option_text is None:
        return None
    options = definition.get("options")
    if not isinstance(options, list) or not all(isinstance(option, str) for option in options):
        issues.append(_issue("CUSTOM_OPTIONS_INVALID", field=target, blocking=True))
        return None
    selected: object = option_text
    if value_type == "multi_select":
        try:
            parsed = json.loads(option_text) if option_text.startswith("[") else None
        except ValueError:
            parsed = None
        if isinstance(parsed, list):
            selected = parsed
        else:
            selected = list(
                dict.fromkeys(
                    item.strip() for item in re.split(r"[;\n]", option_text) if item.strip()
                )
            )
    elif value_type != "select":
        issues.append(_issue("CUSTOM_TYPE_UNSUPPORTED", field=target, blocking=True))
        return None
    try:
        return validated_characteristic_value(value_type, selected, options)
    except ValueError:
        issues.append(_issue("CUSTOM_OPTION_UNMAPPED", field=target, blocking=True))
        return None


def _normalise_tags(
    value: object,
    tag_catalog: dict[str, dict[str, str]],
    issues: list[dict[str, object]],
) -> list[dict[str, str]]:
    if value is None or not str(value).strip():
        return []
    decisions: list[dict[str, str]] = []
    seen: set[str] = set()
    for line in str(value).splitlines():
        if not line.strip():
            continue
        try:
            display_name, normalized_name = normalize_tag_name(line)
        except ValueError:
            issue = _issue("TAG_INVALID", field="tags", blocking=True)
            issue["display_name"] = line.strip()
            issues.append(issue)
            continue
        if normalized_name in seen:
            issue = _issue("TAG_NORMALIZED_DUPLICATE", field="tags")
            issue["display_name"] = display_name
            issue["normalized_name"] = normalized_name
            issues.append(issue)
            continue
        seen.add(normalized_name)
        existing = tag_catalog.get(normalized_name)
        decisions.append(
            {
                "state": "existing" if existing is not None else "planned_new",
                "display_name": (
                    existing["display_name"] if existing is not None else display_name
                ),
                "normalized_name": normalized_name,
                **({"tag_id": existing["tag_id"]} if existing is not None else {}),
            }
        )
    if len(decisions) > TAG_ASSIGNMENT_MAX_COUNT:
        issues.append(_issue("TAG_LIMIT_EXCEEDED", field="tags", blocking=True))
    return decisions


def _validate_mapping(mapping: dict[str, object], max_columns: int) -> list[dict[str, object]]:
    columns = mapping.get("columns")
    if not isinstance(columns, list) or not columns:
        raise WorkbookRejected("IMPORT_MAPPING_INVALID")
    seen_columns: set[int] = set()
    seen_targets: set[str] = set()
    cleaned: list[dict[str, object]] = []
    for entry in columns:
        if not isinstance(entry, dict):
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        column = entry.get("column")
        target = entry.get("target")
        if not isinstance(column, int) or not 1 <= column <= max_columns:
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        if not isinstance(target, str):
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        if column in seen_columns:
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        seen_columns.add(column)
        if target == "ignore":
            cleaned.append({"column": column, "target": target})
            continue
        allowed = (
            target in _DIRECT_ITEM_TARGETS
            or target in _DATE_TARGETS
            or target in _ACQUISITION_TARGETS
            or target in _PACKAGING_TARGETS
            or target in {"category", "tags"}
            or target == "catalogue.id"
            or target.startswith("custom:")
            or target.startswith("custom-new:")
        )
        if not allowed or target in seen_targets:
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        seen_targets.add(target)
        cleaned.append({"column": column, "target": target})
    if seen_columns != set(range(1, max_columns + 1)):
        raise WorkbookRejected("IMPORT_MAPPING_INCOMPLETE")
    if "item.name" not in seen_targets:
        raise WorkbookRejected("IMPORT_NAME_MAPPING_REQUIRED")
    return sorted(cleaned, key=lambda value: int(str(value["column"])))


def _category_value(
    value: object, mapping: dict[str, object], issues: list[dict[str, object]]
) -> dict[str, object] | None:
    cleaned = _text(value, 100, "category", issues)
    if cleaned is None:
        return None
    choices = mapping.get("category_values", {})
    if not isinstance(choices, dict):
        issues.append(_issue("CATEGORY_VALUE_UNMAPPED", field="category", blocking=True))
        return None
    choice = choices.get(cleaned)
    if not isinstance(choice, dict):
        issues.append(_issue("CATEGORY_VALUE_UNMAPPED", field="category", blocking=True))
        return None
    category_id = choice.get("category_id")
    new_name = choice.get("new_name")
    if isinstance(category_id, str):
        return {"category_id": category_id}
    if isinstance(new_name, str) and new_name.strip():
        return {"new_name": new_name.strip()[:100]}
    issues.append(_issue("CATEGORY_VALUE_UNMAPPED", field="category", blocking=True))
    return None


def _normalise_row(
    values: Sequence[object],
    formulas: set[tuple[int, int]],
    row_number: int,
    mapping: dict[str, object],
    columns: list[dict[str, object]],
    headers: list[str],
    tag_catalog: dict[str, dict[str, str]],
    extra_issues: Sequence[dict[str, object]] = (),
    catalogue_action: str | None = None,
) -> PreviewRow:
    issues: list[dict[str, object]] = list(extra_issues)
    source_cells: list[dict[str, object]] = []
    normalized: dict[str, Any] = {"item": {}, "custom": {}}
    override_entries = mapping.get("row_overrides", [])
    if not isinstance(override_entries, list):
        raise WorkbookRejected("IMPORT_MAPPING_INVALID")
    row_overrides = {
        str(entry["target"]): entry.get("value")
        for entry in override_entries
        if isinstance(entry, dict)
        and entry.get("source_row_number") == row_number
        and isinstance(entry.get("target"), str)
    }
    for entry in columns:
        column = int(str(entry["column"]))
        target = str(entry["target"])
        source_value = values[column - 1] if column <= len(values) else None
        overridden = target in row_overrides
        value = row_overrides[target] if overridden else source_value
        is_formula = (row_number, column) in formulas
        source_cells.append(
            {
                "column": column,
                "header": headers[column - 1] if column <= len(headers) else "",
                "value": _serialise_cell(source_value),
                "formula": is_formula,
                "target": target,
                **({"override_value": _serialise_cell(value)} if overridden else {}),
            }
        )
        if target == "ignore" or (
            target == "catalogue.id"
            and (
                catalogue_action in {"link", "unlinked", "exclude"}
                or mapping.get("catalogue_mode") == "unlinked"
            )
        ):
            continue
        if overridden:
            issues.append(_issue("USER_VALUE_OVERRIDE_APPLIED", field=target))
        elif is_formula:
            issues.append(_issue("FORMULA_CELL_NOT_IMPORTED", field=target, blocking=True))
            continue
        if target.startswith("item.") and target in _DIRECT_ITEM_TARGETS:
            field = target.split(".", 1)[1]
            if field == "scale":
                item_result = _normalise_scale(value, issues)
            else:
                item_result = _text(value, _ITEM_TEXT_LIMITS[field], target, issues)
            if item_result is not None:
                group = {"condition": "condition", "holding_role": "holding"}.get(field)
                code = readable_code(group, item_result) if group else item_result
                if code is None:
                    issues.append(_issue(f"{field.upper()}_INVALID", field=target, blocking=True))
                else:
                    normalized["item"][field] = code
        elif target in _DATE_TARGETS:
            date_result = _historical_date(value, target, issues)
            if date_result is not None:
                section, _ = target.split(".", 1)
                date_key = "production_date" if section == "item" else "date"
                normalized.setdefault(section, {})[date_key] = date_result
        elif target in {"acquisition.price", "packaging.price"}:
            decimal_result = _decimal(value, target, issues)
            if decimal_result is not None:
                section = target.split(".", 1)[0]
                normalized.setdefault(section, {})["price"] = decimal_result
        elif target in _TEXT_TARGET_LIMITS:
            text_result = _text(value, _TEXT_TARGET_LIMITS[target], target, issues)
            if text_result is not None:
                section, field = target.split(".", 1)
                normalized.setdefault(section, {})[field] = text_result
        elif target == "category":
            category_result = _category_value(value, mapping, issues)
            if category_result is not None:
                normalized["category"] = category_result
        elif target == "tags":
            tag_result = _normalise_tags(value, tag_catalog, issues)
            if tag_result:
                normalized["tags"] = tag_result
        elif target == "catalogue.id":
            cleaned_id = _text(value, 36, target, issues)
            if cleaned_id is not None:
                try:
                    normalized["catalogue_requested_id"] = str(UUID(cleaned_id))
                except ValueError:
                    issues.append(_issue("CATALOGUE_ID_INVALID", field=target, blocking=True))
        elif target.startswith(("custom:", "custom-new:")):
            custom_result = _normalise_custom(value, target, mapping, issues)
            if custom_result is not None:
                normalized["custom"][target] = custom_result

    item = normalized["item"]
    if not isinstance(item, dict) or not item.get("name"):
        issues.append(_issue("ITEM_NAME_REQUIRED", field="item.name", blocking=True))
    if isinstance(item, dict):
        item.setdefault("holding_role", "collection")
    for section_name in ("acquisition", "packaging"):
        section_data = normalized.get(section_name)
        if not isinstance(section_data, dict) or not section_data:
            continue
        price = section_data.get("price")
        currency = section_data.get("currency")
        if price is not None and currency is None:
            currency = mapping.get("default_currency")
            if isinstance(currency, str):
                issues.append(_issue("DEFAULT_CURRENCY_APPLIED", field=f"{section_name}.currency"))
        if isinstance(currency, str):
            try:
                currency = normalize_currency(currency)
            except ValueError:
                issues.append(
                    _issue("CURRENCY_INVALID", field=f"{section_name}.currency", blocking=True)
                )
                continue
        try:
            checked_currency = validate_amount_currency(
                Decimal(price) if isinstance(price, str) else None,
                currency if isinstance(currency, str) else None,
            )
        except ValueError:
            issues.append(
                _issue(
                    "CURRENCY_REQUIRED" if price is not None else "PRICE_REQUIRED",
                    field=f"{section_name}.{'currency' if price is not None else 'price'}",
                    blocking=True,
                )
            )
        else:
            if checked_currency is not None:
                section_data["currency"] = checked_currency
    acquisition = normalized.get("acquisition")
    if isinstance(acquisition, dict) and acquisition:
        acquisition_type = readable_code(
            "acquisition",
            str(acquisition.get("type", mapping.get("default_acquisition_type", "purchase"))),
        )
        if acquisition_type is None:
            issues.append(
                _issue("ACQUISITION_TYPE_INVALID", field="acquisition.type", blocking=True)
            )
        else:
            acquisition["type"] = acquisition_type
    packaging = normalized.get("packaging")
    if isinstance(packaging, dict) and packaging:
        if "packaging.status" in row_overrides and not any(
            entry["target"] == "packaging.status" for entry in columns
        ):
            status = _text(row_overrides["packaging.status"], 20, "packaging.status", issues)
            if status:
                packaging["status"] = status
                issues.append(_issue("USER_VALUE_OVERRIDE_APPLIED", field="packaging.status"))
        combined = packaging.pop("combined", None)
        if isinstance(combined, str):
            if description := packaging.get("description"):
                description = f"{description}\n{combined}"
                packaging["description"] = _text(
                    description, 50_000, "packaging.description", issues
                )
            else:
                packaging["description"] = combined
            inferred = None
            kind = None
            if match := _BOX_PRESENCE.match(combined):
                label = match.group()
                inferred = readable_code("packaging", label) or {
                    "да": "present",
                    "yes": "present",
                    "no": "none",
                }.get(label.casefold())
            elif (match := _BOX_KIND.match(combined)) and not _BOX_CONTRADICTORY_TEXT.search(
                combined
            ):
                label = match.group().casefold()
                inferred = "present"
                kind = (
                    "replacement"
                    if label in {"репринт", "заменяющая", "reprint", "replacement"}
                    else "original"
                )
            if inferred is not None and "status" not in packaging:
                packaging["status"] = inferred
                issues.append(_issue("PACKAGING_PRESENCE_INFERRED", field="packaging.status"))
            if kind and readable_code("packaging", str(packaging.get("status", ""))) == "present":
                packaging.setdefault("kind", kind)
        if "status" not in packaging:
            default_status = mapping.get("default_packaging_status")
            if default_status in {"present", "none", "unknown"}:
                packaging["status"] = default_status
                issues.append(_issue("DEFAULT_PACKAGING_STATUS_APPLIED", field="packaging.status"))
            else:
                packaging["status"] = "unknown"
                issues.append(_issue("PACKAGING_PRESENCE_UNCERTAIN", field="packaging.status"))
        for field, group in (
            ("status", "packaging"),
            ("kind", "packaging_kind"),
            ("condition", "packaging_condition"),
        ):
            if field not in packaging:
                continue
            code = readable_code(group, packaging[field])
            if code is None:
                issues.append(
                    _issue(
                        f"PACKAGING_{field.upper()}_INVALID",
                        field=f"packaging.{field}",
                        blocking=True,
                    )
                )
            else:
                packaging[field] = code
        try:
            validate_packaging_details(
                packaging["status"],
                packaging.get("kind", "unknown"),
                packaging.get("condition", "unknown"),
            )
        except ValueError:
            issues.append(
                _issue(
                    "PACKAGING_DETAILS_REQUIRE_PRESENCE", field="packaging.status", blocking=True
                )
            )
    if not normalized.get("custom"):
        normalized.pop("custom", None)
    blocking = any(bool(issue["blocking"]) for issue in issues)
    status = "error" if blocking else ("warning" if issues else "ready")
    if blocking and bool(mapping.get("skip_invalid_rows")):
        status = "skipped"
    return PreviewRow(
        source_row_number=row_number,
        status=status,
        source={"cells": source_cells},
        normalized=normalized,
        issues=issues,
    )


def _canonicalize_planned_tag_names(rows: list[PreviewRow]) -> list[PreviewRow]:
    first_display_names: dict[str, str] = {}
    canonical_rows: list[PreviewRow] = []
    for row in rows:
        tags = row.normalized.get("tags")
        if not isinstance(tags, list):
            canonical_rows.append(row)
            continue
        canonical_tags: list[dict[str, str]] = []
        for decision in tags:
            if not isinstance(decision, dict):
                canonical_tags.append(decision)
                continue
            normalized_name = decision.get("normalized_name")
            display_name = decision.get("display_name")
            if (
                decision.get("state") == "planned_new"
                and isinstance(normalized_name, str)
                and isinstance(display_name, str)
            ):
                display_name = first_display_names.setdefault(normalized_name, display_name)
                decision = {**decision, "display_name": display_name}
            canonical_tags.append(decision)
        canonical_rows.append(replace(row, normalized={**row.normalized, "tags": canonical_tags}))
    return canonical_rows


def _mark_normalized_duplicates(rows: list[PreviewRow]) -> tuple[list[PreviewRow], int, int]:
    groups: dict[str, list[int]] = {}
    for index, row in enumerate(rows):
        if row.status not in {"ready", "warning"} or not row.normalized:
            continue
        key = json.dumps(row.normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        groups.setdefault(key, []).append(index)
    duplicate_groups = [indices for indices in groups.values() if len(indices) > 1]
    flagged = 0
    for indices in duplicate_groups:
        source_rows = [rows[index].source_row_number for index in indices]
        for index in indices:
            row = rows[index]
            issue = _issue("DUPLICATE_NORMALIZED_ROW")
            issue["source_rows"] = source_rows
            rows[index] = replace(
                row,
                status="warning",
                issues=[*row.issues, issue],
            )
            flagged += 1
    return rows, len(duplicate_groups), flagged


def _category_values(rows: Sequence[PreviewRow]) -> list[str]:
    values: set[str] = set()
    for row in rows:
        cells = row.source.get("cells")
        if not isinstance(cells, list):
            continue
        for cell in cells:
            if (
                isinstance(cell, dict)
                and cell.get("target") == "category"
                and cell.get("value") is not None
                and str(cell["value"]).strip()
            ):
                values.add(str(cell["value"]).strip())
    return sorted(values, key=lambda value: (value.casefold(), value))


def _tag_decisions(rows: Sequence[PreviewRow]) -> dict[str, object]:
    existing: dict[str, dict[str, object]] = {}
    planned_new: dict[str, dict[str, object]] = {}
    invalid: list[dict[str, object]] = []
    duplicates: list[dict[str, object]] = []
    for row in rows:
        tags = row.normalized.get("tags")
        if isinstance(tags, list):
            for decision in tags:
                if not isinstance(decision, dict):
                    continue
                normalized_name = decision.get("normalized_name")
                display_name = decision.get("display_name")
                state = decision.get("state")
                if not isinstance(normalized_name, str) or not isinstance(display_name, str):
                    continue
                target = existing if state == "existing" else planned_new
                entry = target.setdefault(
                    normalized_name,
                    {
                        "display_name": display_name,
                        "normalized_name": normalized_name,
                        "source_rows": [],
                        **(
                            {"tag_id": decision["tag_id"]}
                            if state == "existing" and isinstance(decision.get("tag_id"), str)
                            else {}
                        ),
                    },
                )
                source_rows = entry["source_rows"]
                if isinstance(source_rows, list):
                    source_rows.append(row.source_row_number)
        for issue in row.issues:
            if issue.get("code") not in {"TAG_INVALID", "TAG_NORMALIZED_DUPLICATE"}:
                continue
            entry = {
                "display_name": str(issue.get("display_name", "")),
                "source_rows": [row.source_row_number],
            }
            if isinstance(issue.get("normalized_name"), str):
                entry["normalized_name"] = issue["normalized_name"]
            (invalid if issue["code"] == "TAG_INVALID" else duplicates).append(entry)
    distinct_count = len(existing) + len(planned_new)
    if distinct_count > IMPORT_TAG_DISTINCT_MAX_COUNT:
        raise WorkbookRejected("IMPORT_TAG_DISTINCT_LIMIT")
    return {
        "existing": list(existing.values()),
        "planned_new": list(planned_new.values()),
        "invalid": invalid,
        "normalized_duplicates": duplicates,
        "existing_count": len(existing),
        "planned_new_count": len(planned_new),
        "invalid_count": len(invalid),
        "normalized_duplicate_count": len(duplicates),
    }


def build_preview(
    path: Path,
    *,
    sheet_name: str,
    header_row: int,
    mapping: dict[str, object],
    inspected: InspectedWorkbook,
    settings: Settings,
    tag_catalog: dict[str, dict[str, str]] | None = None,
) -> PreviewResult:
    sheet_metadata = next(
        (sheet for sheet in inspected.sheets if sheet["name"] == sheet_name), None
    )
    if sheet_metadata is None or not 1 <= header_row <= int(str(sheet_metadata["rows"])):
        raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
    if mapping.get("source_format") not in {None, inspected.source_format}:
        raise WorkbookRejected("IMPORT_SOURCE_CHANGED")
    if inspected.source_format == "csv" and mapping.get("csv_delimiter") != sheet_metadata.get(
        "delimiter"
    ):
        raise WorkbookRejected("IMPORT_SOURCE_CHANGED")
    columns = _validate_mapping(mapping, int(str(sheet_metadata["columns"])))
    values: list[list[object]]
    if inspected.source_format == "xlsx":
        try:
            workbook = CalamineWorkbook.from_path(path)
            try:
                sheet = workbook.get_sheet_by_name(sheet_name)
                values = cast(list[list[object]], sheet.to_python(skip_empty_area=False))
            finally:
                workbook.close()
        except (CalamineError, OSError, RuntimeError, ValueError) as exc:
            raise WorkbookRejected("IMPORT_MALFORMED_XLSX") from exc
    elif inspected.source_format == "csv":
        text, _, _, _ = _decode_csv(path, settings)
        delimiter_name = sheet_metadata.get("delimiter")
        if delimiter_name not in _CSV_DELIMITERS:
            raise WorkbookRejected("IMPORT_CSV_DELIMITER_INVALID")
        values = [
            list(row)
            for row in _read_csv_rows(text, _CSV_DELIMITERS[str(delimiter_name)], settings)
        ]
    elif inspected.source_format == "docx":
        if not sheet_name.startswith(_DOCX_TABLE_PREFIX):
            raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
        try:
            table_index = int(sheet_name.removeprefix(_DOCX_TABLE_PREFIX)) - 1
        except ValueError as exc:
            raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID") from exc
        tables, _total_text = _docx_tables(path, settings)
        if not 0 <= table_index < len(tables):
            raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
        values = cast(list[list[object]], tables[table_index])
    else:
        raise WorkbookRejected("IMPORT_SOURCE_FORMAT_INVALID")
    if header_row > len(values):
        raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
    headers = [str(value).strip() if value is not None else "" for value in values[header_row - 1]]
    headers.extend([""] * (int(str(sheet_metadata["columns"])) - len(headers)))
    csv_header_width = len(headers)
    if inspected.source_format == "csv":
        csv_header_width = max(
            (index for index, value in enumerate(headers, start=1) if value),
            default=0,
        )
    decisions = mapping.get("catalogue_decisions", [])
    row_actions = (
        {
            decision["source_row_number"]: str(decision.get("action"))
            for decision in decisions
            if isinstance(decision, dict) and isinstance(decision.get("source_row_number"), int)
        }
        if isinstance(decisions, list)
        else {}
    )
    rows: list[PreviewRow] = []
    tag_catalog = tag_catalog or {}
    formulas = inspected.formula_cells.get(sheet_name, set())
    for row_number, row in enumerate(values[header_row:], start=header_row + 1):
        if all(value is None or str(value).strip() == "" for value in row):
            rows.append(
                PreviewRow(
                    source_row_number=row_number,
                    status="skipped",
                    source={"cells": []},
                    normalized={},
                    issues=[_issue("BLANK_ROW_SKIPPED")],
                )
            )
            continue
        extra_issues: list[dict[str, object]] = []
        if inspected.source_format == "csv" and any(
            str(value).strip() for value in row[csv_header_width:]
        ):
            extra_issues.append(_issue("CSV_EXTRA_COLUMNS", blocking=True))
        rows.append(
            _normalise_row(
                row,
                formulas,
                row_number,
                mapping,
                columns,
                headers,
                tag_catalog,
                extra_issues,
                row_actions.get(row_number),
            )
        )
    rows = _canonicalize_planned_tag_names(rows)
    rows, duplicate_groups, duplicate_rows = _mark_normalized_duplicates(rows)
    counts = {
        state: sum(row.status == state for row in rows)
        for state in ("ready", "warning", "error", "skipped")
    }
    summary: dict[str, object] = {
        "source_rows": len(rows),
        **counts,
        "embedded_media_ignored": inspected.embedded_media_count,
        "category_values": _category_values(rows),
        "tag_decisions": _tag_decisions(rows),
        "duplicate_groups": duplicate_groups,
        "duplicate_rows": duplicate_rows,
    }
    canonical = {
        "source_sha256": inspected.source_sha256.hex(),
        "sheet": sheet_name,
        "header_row": header_row,
        "mapping": mapping,
        "rows": [
            {
                "row": row.source_row_number,
                "status": row.status,
                "normalized": row.normalized,
                "issues": row.issues,
            }
            for row in rows
        ],
    }
    snapshot_hash = hashlib.sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    summary["preview_hash"] = snapshot_hash.hex()
    return PreviewResult(rows=rows, summary=summary, snapshot_hash=snapshot_hash)
