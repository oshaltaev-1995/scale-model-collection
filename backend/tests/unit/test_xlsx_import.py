"""Synthetic security and normalization tests for untrusted XLSX input/output."""

import zipfile
from pathlib import Path

import pytest
import xlsxwriter  # type: ignore[import-untyped]

from scale_model_collection.config import Settings
from scale_model_collection.portable_export import _write_workbook
from scale_model_collection.xlsx_import import (
    WorkbookRejected,
    _historical_date,
    build_preview,
    inspect_workbook,
)


def _workbook(path: Path) -> None:
    workbook = xlsxwriter.Workbook(path)
    guide = workbook.add_worksheet("Guide")
    guide.write_string(0, 0, "Read before importing")
    sheet = workbook.add_worksheet("Inventory")
    sheet.merge_range(0, 0, 0, 9, "Reference inventory")
    sheet.write_row(
        2,
        0,
        [
            "Name",
            "Production",
            "Purchase",
            "Currency",
            "Packaging",
            "Packaging date",
            "Packaging price",
            "Packaging currency",
            "Notes",
            "Specialist field",
        ],
    )
    long_note = "Длинная заметка & <деталь> — " + "текст " * 100
    sheet.write_row(
        3,
        0,
        [
            "Same model",
            "approx. 1980",
            "12,50",
            "EUR",
            "Original box",
            "01/1981",
            "5.25",
            "USD",
            long_note,
            "special series",
        ],
    )
    sheet.write_string(4, 0, "Same model")
    sheet.write_string(4, 1, "1980-1982")
    sheet.write_formula(4, 2, "=10+15", None, 25)
    sheet.write_string(4, 3, "EUR")
    sheet.write_string(4, 4, "Replacement box")
    sheet.write_string(4, 8, "second physical item")
    sheet.write_string(4, 9, "special variant")
    workbook.close()


def test_header_selection_dates_duplicates_and_formula_are_explicit(
    tmp_path: Path, settings: Settings
) -> None:
    path = tmp_path / "input.xlsx"
    _workbook(path)
    inspected = inspect_workbook(path, settings)
    assert [sheet["name"] for sheet in inspected.sheets] == ["Guide", "Inventory"]
    inventory = next(sheet for sheet in inspected.sheets if sheet["name"] == "Inventory")
    assert inventory["suggested_header_row"] == 3
    assert inspected.formula_cells["Inventory"] == {(5, 3)}

    mapping: dict[str, object] = {
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.production_date"},
            {"column": 3, "target": "acquisition.price"},
            {"column": 4, "target": "acquisition.currency"},
            {"column": 5, "target": "packaging.description"},
            {"column": 6, "target": "packaging.date"},
            {"column": 7, "target": "packaging.price"},
            {"column": 8, "target": "packaging.currency"},
            {"column": 9, "target": "item.private_notes"},
            {"column": 10, "target": "custom-new:specialist"},
        ],
        "custom_types": {"custom-new:specialist": {"value_type": "text", "options": None}},
        "default_packaging_status": "present",
        "skip_invalid_rows": True,
    }
    preview = build_preview(
        path,
        sheet_name="Inventory",
        header_row=3,
        mapping=mapping,
        inspected=inspected,
        settings=settings,
    )
    assert len(preview.rows) == 2
    assert [row.normalized["item"]["name"] for row in preview.rows] == [  # type: ignore[index]
        "Same model",
        "Same model",
    ]
    assert preview.rows[0].normalized["item"]["production_date"]["precision"] == (  # type: ignore[index]
        "approximate"
    )
    assert preview.rows[1].normalized["item"]["production_date"]["precision"] == "range"  # type: ignore[index]
    assert preview.rows[0].normalized["acquisition"] == {  # type: ignore[index]
        "price": "12.50",
        "currency": "EUR",
        "type": "purchase",
    }
    assert preview.rows[0].normalized["packaging"]["currency"] == "USD"  # type: ignore[index]
    assert preview.rows[0].normalized["packaging"]["date"]["precision"] == "month"  # type: ignore[index]
    assert (
        preview.rows[0]
        .normalized["item"]["private_notes"]
        .startswith(  # type: ignore[index]
            "Длинная заметка & <деталь>"
        )
    )
    assert preview.rows[0].normalized["custom"] == {  # type: ignore[index]
        "custom-new:specialist": "special series"
    }
    assert preview.rows[1].status == "skipped"
    assert any(issue["code"] == "FORMULA_CELL_NOT_IMPORTED" for issue in preview.rows[1].issues)
    assert preview.rows[0].status == "warning"
    assert any(issue["code"] == "APPROXIMATE_DATE_PRESERVED" for issue in preview.rows[0].issues)
    assert preview.summary["warning"] == 1
    assert preview.summary["skipped"] == 1


@pytest.mark.parametrize(
    ("source", "start", "end", "precision"),
    [
        ("март 2001 г.", "2001-03-01", "2001-03-31", "month"),
        ("March 2001", "2001-03-01", "2001-03-31", "month"),
        ("03/2001", "2001-03-01", "2001-03-31", "month"),
        ("2001 год", "2001-01-01", "2001-12-31", "year"),
        ("2002 г..", "2002-01-01", "2002-12-31", "year"),
        (2001.0, "2001-01-01", "2001-12-31", "year"),
        ("1999–2001 гг.", "1999-01-01", "2001-12-31", "range"),
        ("1999/2001", "1999-01-01", "2001-12-31", "range"),
        ("март 1999/2001 г.", "1999-03-01", "2001-03-31", "range"),
        ("03/1999–04/2001", "1999-03-01", "2001-04-30", "range"),
        ("March 1999 to April 2001", "1999-03-01", "2001-04-30", "range"),
    ],
)
def test_historical_date_localized_exact_periods(
    source: object, start: str, end: str, precision: str
) -> None:
    issues: list[dict[str, object]] = []

    result = _historical_date(source, "item.production_date", issues)

    assert result == {
        "start": start,
        "end": end,
        "precision": precision,
        "display_text": str(int(source)) if isinstance(source, float) else str(source).strip(),
    }
    assert issues == []


@pytest.mark.parametrize(
    ("source", "start", "end"),
    [
        ("начало 2001 г.", "2001-01-01", "2001-04-30"),
        ("середина 2001 г.", "2001-05-01", "2001-08-31"),
        ("конец 2001 г.", "2001-09-01", "2001-12-31"),
        ("early 2001", "2001-01-01", "2001-04-30"),
        ("beginning 2001", "2001-01-01", "2001-04-30"),
        ("mid 2001", "2001-05-01", "2001-08-31"),
        ("late 2001", "2001-09-01", "2001-12-31"),
        ("середина 1990-х гг.", "1993-01-01", "1996-12-31"),
        ("середина 1980х гг.", "1983-01-01", "1986-12-31"),
        ("~2001 г.", "2001-01-01", "2001-12-31"),
        ("approx. 1999-2001", "1999-01-01", "2001-12-31"),
    ],
)
def test_historical_date_approximate_periods(source: str, start: str, end: str) -> None:
    issues: list[dict[str, object]] = []

    result = _historical_date(source, "item.production_date", issues)

    assert result == {
        "start": start,
        "end": end,
        "precision": "approximate",
        "display_text": source,
    }
    assert issues == [
        {
            "code": "APPROXIMATE_DATE_PRESERVED",
            "blocking": False,
            "field": "item.production_date",
        }
    ]


@pytest.mark.parametrize(
    "source",
    [
        "spring 2001",
        "2001/12",
        "март 2001/1999 г.",
        "approximately someday",
        "31.02.2001",
        "2001 г...",
        "Репринт",
        float("nan"),
        float("inf"),
    ],
)
def test_historical_date_ambiguous_or_invalid_values_fail_closed(source: object) -> None:
    issues: list[dict[str, object]] = []

    assert _historical_date(source, "packaging.date", issues) is None
    assert issues == [{"code": "DATE_UNRECOGNISED", "blocking": True, "field": "packaging.date"}]


def test_active_external_content_is_rejected(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "external.xlsx"
    _workbook(path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("xl/externalLinks/externalLink1.xml", b"<externalLink/>")
    with pytest.raises(WorkbookRejected, match="IMPORT_ACTIVE_OR_EXTERNAL_CONTENT"):
        inspect_workbook(path, settings)


def test_declared_resource_limits_fail_closed(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "large.xlsx"
    _workbook(path)
    constrained = settings.model_copy(update={"import_max_rows_per_sheet": 4})
    with pytest.raises(WorkbookRejected, match="IMPORT_ROW_LIMIT"):
        inspect_workbook(path, constrained)


def test_repeated_shared_strings_have_an_expanded_text_budget(
    tmp_path: Path, settings: Settings
) -> None:
    path = tmp_path / "shared-strings.xlsx"
    workbook = xlsxwriter.Workbook(path)
    sheet = workbook.add_worksheet("Data")
    sheet.write_row(0, 0, ["Name", "Notes"])
    for row in range(1, 4):
        sheet.write_row(row, 0, [f"Item {row}", "repeated text " * 20])
    workbook.close()
    constrained = settings.model_copy(update={"import_max_expanded_text_chars": 100})
    with pytest.raises(WorkbookRejected, match="IMPORT_EXPANDED_TEXT_LIMIT"):
        inspect_workbook(path, constrained)


def test_generated_xlsx_writes_user_strings_not_formulas(tmp_path: Path) -> None:
    path = tmp_path / "portable.xlsx"
    _write_workbook(
        path,
        {
            "CollectionItems": [
                {"name": '=HYPERLINK("https://invalid.example")', "notes": "@SUM(1)"}
            ]
        },
    )
    with zipfile.ZipFile(path) as archive:
        worksheet = archive.read("xl/worksheets/sheet1.xml")
    assert b"<f" not in worksheet
    assert b"HYPERLINK" in worksheet
