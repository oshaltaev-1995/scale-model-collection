"""Defensive XLSX inspection, explicit mapping, and immutable preview normalization."""

from __future__ import annotations

import hashlib
import json
import math
import re
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath
from typing import Any

from defusedxml import ElementTree  # type: ignore[import-untyped]
from python_calamine import CalamineError, CalamineWorkbook

from scale_model_collection.config import Settings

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
_CURRENCY = re.compile(r"^[A-Z]{3}$")
_ALLOWED_CONDITIONS = {
    "mint",
    "excellent",
    "good",
    "fair",
    "poor",
    "damaged",
    "unknown",
    "other",
}
_ITEM_TEXT_LIMITS = {
    "name": 240,
    "vehicle_type": 100,
    "prototype_brand": 160,
    "prototype_model": 200,
    "model_manufacturer": 160,
    "model_number": 100,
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
    "packaging.description": 50_000,
    "packaging.seller_name": 200,
    "packaging.source": 300,
    "packaging.currency": 3,
    "packaging.notes": 50_000,
}

_HEADER_TERMS = re.compile(
    r"(?:name|item|model|manufacturer|maker|scale|colour|color|article|production|"
    r"purchase|acquisition|seller|category|notes|packaging|box|модель|название|"
    r"производитель|масштаб|цвет|артикул|год|покупка|продавец|категория|заметки|коробка)",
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
        sheets=sheets,
        formula_cells=formula_cells,
        embedded_media_count=embedded_media_count,
    )


def _issue(code: str, *, field: str | None = None, blocking: bool = False) -> dict[str, object]:
    value: dict[str, object] = {"code": code, "blocking": blocking}
    if field is not None:
        value["field"] = field
    return value


def _text(value: object, limit: int, field: str, issues: list[dict[str, object]]) -> str | None:
    if value is None:
        return None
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
    cleaned = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if cleaned.count(",") == 1 and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        issues.append(_issue("MONEY_INVALID", field=field, blocking=True))
        return None
    if not number.is_finite() or number < 0 or len(number.as_tuple().digits) > 20:
        issues.append(_issue("MONEY_INVALID", field=field, blocking=True))
        return None
    return format(number, "f")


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
    if display.casefold() in {"unknown", "неизвестно", "неизв.", "?"}:
        return {"start": None, "end": None, "precision": "unknown", "display_text": display}
    try:
        exact = date.fromisoformat(display)
    except ValueError:
        exact = None
    if exact is not None:
        return _date_result(exact, exact, "exact_day", display)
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
    type_map = mapping.get("custom_types")
    definition = type_map.get(target) if isinstance(type_map, dict) else None
    if not isinstance(definition, dict):
        issues.append(_issue("CUSTOM_DEFINITION_UNRESOLVED", field=target, blocking=True))
        return None
    value_type = definition.get("value_type")
    if value_type == "text":
        return _text(value, 50_000, target, issues)
    if value_type == "number":
        if value is None or str(value).strip() == "":
            return None
        cleaned = str(value).strip().replace("\u00a0", "").replace(" ", "")
        if cleaned.count(",") == 1 and "." not in cleaned:
            cleaned = cleaned.replace(",", ".")
        try:
            number = Decimal(cleaned)
        except InvalidOperation:
            issues.append(_issue("CUSTOM_NUMBER_INVALID", field=target, blocking=True))
            return None
        if not number.is_finite() or len(number.as_tuple().digits) > 30:
            issues.append(_issue("CUSTOM_NUMBER_INVALID", field=target, blocking=True))
            return None
        return format(number, "f")
    if value_type == "boolean":
        if isinstance(value, bool):
            return value
        cleaned = str(value).strip().casefold()
        if cleaned in {"1", "true", "yes", "да"}:
            return True
        if cleaned in {"0", "false", "no", "нет"}:
            return False
        if not cleaned:
            return None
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
    if value_type == "select":
        if option_text not in options:
            issues.append(_issue("CUSTOM_OPTION_UNMAPPED", field=target, blocking=True))
            return None
        return option_text
    if value_type == "multi_select":
        selected = [item.strip() for item in re.split(r"[;\n]", option_text) if item.strip()]
        if not selected or any(item not in options for item in selected):
            issues.append(_issue("CUSTOM_OPTION_UNMAPPED", field=target, blocking=True))
            return None
        return list(dict.fromkeys(selected))
    issues.append(_issue("CUSTOM_TYPE_UNSUPPORTED", field=target, blocking=True))
    return None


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
        if target == "ignore":
            continue
        allowed = (
            target in _DIRECT_ITEM_TARGETS
            or target in _DATE_TARGETS
            or target in _ACQUISITION_TARGETS
            or target in _PACKAGING_TARGETS
            or target == "category"
            or target.startswith("custom:")
            or target.startswith("custom-new:")
        )
        if not allowed or column in seen_columns or target in seen_targets:
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        seen_columns.add(column)
        seen_targets.add(target)
        cleaned.append({"column": column, "target": target})
    if "item.name" not in seen_targets:
        raise WorkbookRejected("IMPORT_NAME_MAPPING_REQUIRED")
    return cleaned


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
) -> PreviewRow:
    issues: list[dict[str, object]] = []
    source_cells: list[dict[str, object]] = []
    normalized: dict[str, Any] = {"item": {}, "custom": {}}
    for entry in columns:
        column = int(str(entry["column"]))
        target = str(entry["target"])
        value = values[column - 1] if column <= len(values) else None
        is_formula = (row_number, column) in formulas
        source_cells.append(
            {
                "column": column,
                "header": headers[column - 1] if column <= len(headers) else "",
                "value": _serialise_cell(value),
                "formula": is_formula,
                "target": target,
            }
        )
        if is_formula:
            issues.append(_issue("FORMULA_CELL_NOT_IMPORTED", field=target, blocking=True))
            continue
        if target.startswith("item.") and target in _DIRECT_ITEM_TARGETS:
            field = target.split(".", 1)[1]
            if field == "scale":
                item_result = _normalise_scale(value, issues)
            else:
                item_result = _text(value, _ITEM_TEXT_LIMITS[field], target, issues)
            if item_result is not None:
                if field == "condition" and item_result.lower() not in _ALLOWED_CONDITIONS:
                    issues.append(_issue("CONDITION_INVALID", field=target, blocking=True))
                elif field == "holding_role" and item_result not in {"collection", "duplicate"}:
                    issues.append(_issue("HOLDING_ROLE_INVALID", field=target, blocking=True))
                else:
                    normalized["item"][field] = (
                        item_result.lower() if field == "condition" else item_result
                    )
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
            default_currency = mapping.get("default_currency")
            if isinstance(default_currency, str) and _CURRENCY.fullmatch(default_currency.upper()):
                section_data["currency"] = default_currency.upper()
                issues.append(_issue("DEFAULT_CURRENCY_APPLIED", field=f"{section_name}.currency"))
            else:
                issues.append(
                    _issue("CURRENCY_REQUIRED", field=f"{section_name}.currency", blocking=True)
                )
        if currency is not None:
            cleaned_currency = str(currency).strip().upper()
            if not _CURRENCY.fullmatch(cleaned_currency):
                issues.append(
                    _issue("CURRENCY_INVALID", field=f"{section_name}.currency", blocking=True)
                )
            else:
                section_data["currency"] = cleaned_currency
    acquisition = normalized.get("acquisition")
    if isinstance(acquisition, dict) and acquisition:
        acquisition.setdefault("type", str(mapping.get("default_acquisition_type", "purchase")))
        if acquisition["type"] not in {"purchase", "gift", "exchange", "inheritance", "other"}:
            issues.append(_issue("ACQUISITION_TYPE_INVALID", blocking=True))
    packaging = normalized.get("packaging")
    if isinstance(packaging, dict) and packaging:
        if "status" not in packaging:
            default_status = mapping.get("default_packaging_status")
            if default_status in {"present", "none", "unknown"}:
                packaging["status"] = default_status
                issues.append(_issue("DEFAULT_PACKAGING_STATUS_APPLIED"))
            else:
                issues.append(_issue("PACKAGING_STATUS_REQUIRED", blocking=True))
        elif packaging["status"] not in {"present", "none", "unknown"}:
            issues.append(_issue("PACKAGING_STATUS_INVALID", blocking=True))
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


def build_preview(
    path: Path,
    *,
    sheet_name: str,
    header_row: int,
    mapping: dict[str, object],
    inspected: InspectedWorkbook,
    settings: Settings,
) -> PreviewResult:
    sheet_metadata = next(
        (sheet for sheet in inspected.sheets if sheet["name"] == sheet_name), None
    )
    if sheet_metadata is None or not 1 <= header_row <= int(str(sheet_metadata["rows"])):
        raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
    columns = _validate_mapping(mapping, int(str(sheet_metadata["columns"])))
    try:
        workbook = CalamineWorkbook.from_path(path)
        try:
            sheet = workbook.get_sheet_by_name(sheet_name)
            values = sheet.to_python(skip_empty_area=False)
        finally:
            workbook.close()
    except (CalamineError, OSError, RuntimeError, ValueError) as exc:
        raise WorkbookRejected("IMPORT_MALFORMED_XLSX") from exc
    if header_row > len(values):
        raise WorkbookRejected("IMPORT_SHEET_SELECTION_INVALID")
    headers = [str(value).strip() if value is not None else "" for value in values[header_row - 1]]
    rows: list[PreviewRow] = []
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
        rows.append(_normalise_row(row, formulas, row_number, mapping, columns, headers))
    counts = {
        state: sum(row.status == state for row in rows)
        for state in ("ready", "warning", "error", "skipped")
    }
    summary: dict[str, object] = {
        "source_rows": len(rows),
        **counts,
        "embedded_media_ignored": inspected.embedded_media_count,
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
