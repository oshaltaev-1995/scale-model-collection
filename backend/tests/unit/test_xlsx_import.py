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
    inspect_csv,
    inspect_docx,
    inspect_workbook,
)


def _docx(path: Path, *, merged: bool = False) -> None:
    merge = '<w:gridSpan w:val="2"/>' if merged else ""
    body = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
      <w:body>
        <w:p><w:r><w:t>Ignore this narrative text</w:t></w:r></w:p>
        <w:tbl>
          <w:tr><w:tc><w:tcPr>{merge}</w:tcPr><w:p><w:r><w:t>Name</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Article</w:t></w:r></w:p></w:tc></w:tr>
          <w:tr><w:tc><w:p><w:r><w:t>New era one</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>0012</w:t></w:r></w:p></w:tc></w:tr>
          <w:tr><w:tc><w:p><w:r><w:t>New era two</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>0013</w:t></w:r></w:p></w:tc></w:tr>
        </w:tbl>
      </w:body>
    </w:document>""".encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        archive.writestr("word/document.xml", body)


def test_docx_imports_only_selected_simple_table(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "inventory.docx"
    _docx(path)
    inspected = inspect_docx(path, settings)
    assert inspected.source_format == "docx"
    assert [(sheet["name"], sheet["rows"], sheet["columns"]) for sheet in inspected.sheets] == [
        ("Table 1", 3, 2)
    ]
    preview = build_preview(
        path,
        sheet_name="Table 1",
        header_row=1,
        mapping={
            "source_format": "docx",
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "item.article_number"},
            ],
        },
        inspected=inspected,
        settings=settings,
    )
    assert [row.normalized["item"]["name"] for row in preview.rows] == [
        "New era one",
        "New era two",
    ]
    assert [row.normalized["item"]["article_number"] for row in preview.rows] == [
        "0012",
        "0013",
    ]


def test_docx_rejects_merged_table_cells(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "merged.docx"
    _docx(path, merged=True)
    with pytest.raises(WorkbookRejected, match="IMPORT_DOCX_COMPLEX_TABLE"):
        inspect_docx(path, settings)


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
    assert inspected.source_format == "xlsx"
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

    corrected_mapping = {
        **mapping,
        "skip_invalid_rows": False,
        "row_overrides": [
            {
                "source_row_number": 5,
                "target": "acquisition.price",
                "value": "25.00",
            }
        ],
    }
    corrected = build_preview(
        path,
        sheet_name="Inventory",
        header_row=3,
        mapping=corrected_mapping,
        inspected=inspected,
        settings=settings,
    )
    corrected_row = corrected.rows[1]
    assert corrected_row.normalized["acquisition"]["price"] == "25.00"  # type: ignore[index]
    assert not any(issue["code"] == "FORMULA_CELL_NOT_IMPORTED" for issue in corrected_row.issues)
    assert any(issue["code"] == "USER_VALUE_OVERRIDE_APPLIED" for issue in corrected_row.issues)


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


@pytest.mark.parametrize(
    ("delimiter_mode", "delimiter", "separator"),
    [("auto", "comma", ","), ("auto", "semicolon", ";"), ("tab", "tab", "\t")],
)
def test_csv_inspection_supports_bounded_delimiters_and_unicode(
    tmp_path: Path,
    settings: Settings,
    delimiter_mode: str,
    delimiter: str,
    separator: str,
) -> None:
    path = tmp_path / "inventory.csv"
    path.write_text(
        f"Вводная строка{separator}\nНазвание{separator}Масштаб\n"
        f'"Модель {separator} А"{separator}"1:43"\n',
        encoding="utf-8-sig",
    )

    inspected = inspect_csv(path, settings, delimiter_mode=delimiter_mode)

    assert inspected.source_format == "csv"
    assert inspected.sheets[0]["encoding"] == "utf-8-bom"
    assert inspected.sheets[0]["delimiter"] == delimiter
    assert inspected.sheets[0]["suggested_header_row"] == 2


def test_csv_preview_reuses_normalization_and_preserves_literal_formula_text(
    tmp_path: Path, settings: Settings
) -> None:
    path = tmp_path / "inventory.csv"
    path.write_text(
        "Name;Brand;Price;Currency;Production;Notes\n"
        '"=literal";"Марка";"1 234,50";EUR;"середина 1990-х гг.";"line 1\nline 2"\n'
        '"=literal";"Марка";"1 234,50";EUR;"середина 1990-х гг.";"line 1\nline 2"\n',
        encoding="utf-8",
    )
    inspected = inspect_csv(path, settings, delimiter_mode="semicolon")
    mapping: dict[str, object] = {
        "source_format": "csv",
        "csv_delimiter": "semicolon",
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.prototype_brand"},
            {"column": 3, "target": "acquisition.price"},
            {"column": 4, "target": "acquisition.currency"},
            {"column": 5, "target": "item.production_date"},
            {"column": 6, "target": "item.private_notes"},
        ],
    }

    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping=mapping,
        inspected=inspected,
        settings=settings,
    )

    assert preview.rows[0].normalized["item"]["name"] == "=literal"  # type: ignore[index]
    assert preview.rows[0].normalized["acquisition"]["price"] == "1234.50"  # type: ignore[index]
    assert preview.rows[0].normalized["item"]["private_notes"] == "line 1\nline 2"  # type: ignore[index]
    assert {issue["code"] for issue in preview.rows[0].issues} >= {
        "MONEY_FORMAT_NORMALIZED",
        "APPROXIMATE_DATE_PRESERVED",
        "DUPLICATE_NORMALIZED_ROW",
    }
    assert preview.summary["duplicate_groups"] == 1
    assert preview.summary["duplicate_rows"] == 2


def test_csv_rejects_ambiguous_delimiter_invalid_encoding_and_malformed_quotes(
    tmp_path: Path, settings: Settings
) -> None:
    ambiguous = tmp_path / "ambiguous.csv"
    ambiguous.write_text("Name,Scale;Series\nA,1:43;One\n", encoding="utf-8")
    with pytest.raises(WorkbookRejected, match="IMPORT_CSV_DELIMITER_AMBIGUOUS"):
        inspect_csv(ambiguous, settings)

    incoherent = tmp_path / "incoherent.csv"
    incoherent.write_text("A,B,C\n1,2,3\n4,5\n6,7,8,9\n", encoding="utf-8")
    with pytest.raises(WorkbookRejected, match="IMPORT_CSV_DELIMITER_AMBIGUOUS"):
        inspect_csv(incoherent, settings)

    invalid = tmp_path / "invalid.csv"
    invalid.write_bytes("Название;Масштаб".encode("cp1251"))
    with pytest.raises(WorkbookRejected, match="IMPORT_CSV_ENCODING"):
        inspect_csv(invalid, settings, delimiter_mode="semicolon")

    malformed = tmp_path / "malformed.csv"
    malformed.write_text('Name,Notes\nA,"unterminated\n', encoding="utf-8")
    with pytest.raises(WorkbookRejected, match="IMPORT_CSV_MALFORMED"):
        inspect_csv(malformed, settings, delimiter_mode="comma")

    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"\xef\xbb\xbf\n")
    with pytest.raises(WorkbookRejected, match="IMPORT_CSV_EMPTY"):
        inspect_csv(empty, settings)


def test_csv_shape_and_explicit_mapping_fail_closed(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "shape.csv"
    path.write_text("Name,Scale\nShort\nExtra,1:43,populated\n", encoding="utf-8")
    inspected = inspect_csv(path, settings, delimiter_mode="comma")
    incomplete: dict[str, object] = {
        "source_format": "csv",
        "csv_delimiter": "comma",
        "columns": [{"column": 1, "target": "item.name"}],
    }
    with pytest.raises(WorkbookRejected, match="IMPORT_MAPPING_INCOMPLETE"):
        build_preview(
            path,
            sheet_name="CSV",
            header_row=1,
            mapping=incomplete,
            inspected=inspected,
            settings=settings,
        )

    complete: dict[str, object] = {
        **incomplete,
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.scale"},
            {"column": 3, "target": "ignore"},
        ],
    }
    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping=complete,
        inspected=inspected,
        settings=settings,
    )
    assert preview.rows[0].status == "ready"
    assert preview.rows[1].status == "error"
    assert any(issue["code"] == "CSV_EXTRA_COLUMNS" for issue in preview.rows[1].issues)


def test_csv_preserves_personal_issue_number_as_text(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "issues.csv"
    path.write_text("Name,Issue\nMagazine model,007\n", encoding="utf-8")
    inspected = inspect_csv(path, settings, delimiter_mode="comma")
    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping={
            "source_format": "csv",
            "csv_delimiter": "comma",
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "item.issue_number"},
            ],
        },
        inspected=inspected,
        settings=settings,
    )
    assert preview.rows[0].normalized["item"]["issue_number"] == "007"  # type: ignore[index]


@pytest.mark.parametrize(
    ("setting", "limit", "source", "code"),
    [
        ("import_max_input_bytes", 8, "Name,Scale\nA,1:43\n", "IMPORT_FILE_SIZE"),
        ("import_max_rows_per_sheet", 2, "Name,Scale\nA,1:43\nB,1:87\n", "IMPORT_ROW_LIMIT"),
        ("import_max_columns", 2, "Name,Scale,Series\nA,1:43,One\n", "IMPORT_COLUMN_LIMIT"),
        ("import_max_cells", 3, "Name,Scale\nA,1:43\n", "IMPORT_CELL_LIMIT"),
        ("import_max_cell_text_chars", 4, "Name,Scale\nLonger,1:43\n", "IMPORT_CELL_TEXT_LIMIT"),
    ],
)
def test_csv_resource_limits_fail_closed(
    tmp_path: Path,
    settings: Settings,
    setting: str,
    limit: int,
    source: str,
    code: str,
) -> None:
    path = tmp_path / "limited.csv"
    path.write_text(source, encoding="utf-8")
    constrained = settings.model_copy(update={setting: limit})

    with pytest.raises(WorkbookRejected, match=code):
        inspect_csv(path, constrained, delimiter_mode="comma")


def test_csv_strict_quoting_and_date_normalization_match_xlsx(
    tmp_path: Path, settings: Settings
) -> None:
    path = tmp_path / "dates.csv"
    path.write_text(
        "Name,Notes,Production\n"
        'Exact,"quoted, delimiter and ""quote""",2026-08-29\n'
        'Month,"embedded\nnewline",08/2026\n'
        "Year,literal,2026\n"
        "Range,literal,2020-2022\n"
        "Approx,literal,approx. 2020\n"
        "Unknown,literal,unknown\n",
        encoding="utf-8",
    )
    inspected = inspect_csv(path, settings, delimiter_mode="comma")
    mapping: dict[str, object] = {
        "source_format": "csv",
        "csv_delimiter": "comma",
        "columns": [
            {"column": 1, "target": "item.name"},
            {"column": 2, "target": "item.description"},
            {"column": 3, "target": "item.production_date"},
        ],
    }

    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping=mapping,
        inspected=inspected,
        settings=settings,
    )

    assert preview.rows[0].normalized["item"]["description"] == 'quoted, delimiter and "quote"'  # type: ignore[index]
    assert preview.rows[1].normalized["item"]["description"] == "embedded\nnewline"  # type: ignore[index]
    assert [row.normalized["item"]["production_date"]["precision"] for row in preview.rows] == [  # type: ignore[index]
        "exact_day",
        "month",
        "year",
        "range",
        "approximate",
        "unknown",
    ]


@pytest.mark.parametrize("source_format", ["xlsx", "csv"])
def test_tag_cells_share_newline_grammar_normalization_and_preview_plan(
    tmp_path: Path, settings: Settings, source_format: str
) -> None:
    path = tmp_path / f"tags.{source_format}"
    tag_text = " Rare! \nСССР\nrare!\ncomma, tag\nsemicolon; tag\n\n"
    if source_format == "xlsx":
        workbook = xlsxwriter.Workbook(path)
        sheet = workbook.add_worksheet("Inventory")
        sheet.write_row(0, 0, ["Name", "Tags"])
        sheet.write_row(1, 0, ["Tagged model", tag_text])
        workbook.close()
        inspected = inspect_workbook(path, settings)
        sheet_name = "Inventory"
        mapping: dict[str, object] = {
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "tags"},
            ]
        }
    else:
        path.write_text(f'Name,Tags\nTagged model,"{tag_text}"\n', encoding="utf-8")
        inspected = inspect_csv(path, settings, delimiter_mode="comma")
        sheet_name = "CSV"
        mapping = {
            "source_format": "csv",
            "csv_delimiter": "comma",
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "tags"},
            ],
        }

    preview = build_preview(
        path,
        sheet_name=sheet_name,
        header_row=1,
        mapping=mapping,
        inspected=inspected,
        settings=settings,
        tag_catalog={
            "ссср": {
                "tag_id": "00000000-0000-0000-0000-000000000001",
                "display_name": "СССР",
            }
        },
    )

    assert preview.rows[0].normalized["tags"] == [
        {
            "state": "planned_new",
            "display_name": "Rare!",
            "normalized_name": "rare!",
        },
        {
            "state": "existing",
            "display_name": "СССР",
            "normalized_name": "ссср",
            "tag_id": "00000000-0000-0000-0000-000000000001",
        },
        {
            "state": "planned_new",
            "display_name": "comma, tag",
            "normalized_name": "comma, tag",
        },
        {
            "state": "planned_new",
            "display_name": "semicolon; tag",
            "normalized_name": "semicolon; tag",
        },
    ]
    assert any(issue["code"] == "TAG_NORMALIZED_DUPLICATE" for issue in preview.rows[0].issues)
    decisions = preview.summary["tag_decisions"]
    assert isinstance(decisions, dict)
    assert decisions["existing_count"] == 1
    assert decisions["planned_new_count"] == 3
    assert decisions["normalized_duplicate_count"] == 1


def test_tag_invalid_and_assignment_limit_are_blocking(tmp_path: Path, settings: Settings) -> None:
    path = tmp_path / "invalid-tags.csv"
    too_many = "\n".join(f"tag {index}" for index in range(51))
    path.write_text(f'Name,Tags\nInvalid,"bad\x01tag"\nToo many,"{too_many}"\n', encoding="utf-8")
    inspected = inspect_csv(path, settings, delimiter_mode="comma")
    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping={
            "source_format": "csv",
            "csv_delimiter": "comma",
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "tags"},
            ],
        },
        inspected=inspected,
        settings=settings,
    )

    assert preview.rows[0].status == "error"
    assert preview.rows[0].issues[0]["code"] == "TAG_INVALID"
    assert preview.rows[1].status == "error"
    assert any(issue["code"] == "TAG_LIMIT_EXCEEDED" for issue in preview.rows[1].issues)


def test_shared_money_and_packaging_rules_are_visible_before_apply(
    tmp_path: Path, settings: Settings
) -> None:
    path = tmp_path / "shared-rules.csv"
    path.write_text(
        "Name,Amount,Currency,Box,Flag\n"
        "Currency alone,,RUB,,\n"
        "Excess scale,0.00001,EUR,,\n"
        + "Excess magnitude,1e999999,EUR,,\n"
        + "None,,,,\n"
        + "Explicit zero,0,RUB,коробка с надписью,false\n"
        + "Replacement,,,репринт с надписью,\n",
        encoding="utf-8",
    )
    inspected = inspect_csv(path, settings, delimiter_mode="comma")
    preview = build_preview(
        path,
        sheet_name="CSV",
        header_row=1,
        mapping={
            "csv_delimiter": "comma",
            "columns": [
                {"column": 1, "target": "item.name"},
                {"column": 2, "target": "acquisition.price"},
                {"column": 3, "target": "acquisition.currency"},
                {"column": 4, "target": "packaging.combined"},
                {"column": 5, "target": "custom-new:flag"},
            ],
            "custom_types": {"custom-new:flag": {"value_type": "boolean"}},
            "row_overrides": [
                {"source_row_number": 6, "target": "packaging.status", "value": "present"}
            ],
        },
        inspected=inspected,
        settings=settings,
    )
    rows = preview.rows
    assert [row.status for row in rows] == [
        "error",
        "error",
        "error",
        "ready",
        "warning",
        "warning",
    ]
    assert rows[0].issues[0]["code"] == "PRICE_REQUIRED"
    assert rows[1].issues[0]["code"] == rows[2].issues[0]["code"] == "MONEY_INVALID"
    assert rows[3].normalized == {"item": {"name": "None", "holding_role": "collection"}}
    assert rows[4].normalized["custom"] == {"custom-new:flag": False}
    assert rows[4].normalized["acquisition"] == {
        "price": "0",
        "currency": "RUB",
        "type": "purchase",
    }
    assert rows[4].normalized["packaging"] == {
        "status": "present",
        "description": "коробка с надписью",
    }
    assert rows[5].normalized["packaging"] == {
        "status": "present",
        "kind": "replacement",
        "description": "репринт с надписью",
    }
