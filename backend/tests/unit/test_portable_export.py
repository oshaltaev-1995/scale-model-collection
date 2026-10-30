"""Focused lossless portable-1.3 and readable-workbook tests."""

import json
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from scale_model_collection.portable_export import (
    PORTABLE_XLSX_OVERFLOW_MARKER,
    READABLE_XLSX_OVERFLOW_MARKERS,
    XLSX_MAX_CELL_CHARACTERS,
    _check_xlsx_write,
    _human_tables,
    _json_value,
    _portable_data_bytes,
    _write_human_workbook,
    _write_workbook,
)


def _tables() -> dict[str, list[dict[str, object]]]:
    return {
        "Collections": [],
        "CollectionItems": [],
        "CollectionItemExchangeOffers": [],
        "CatalogueReferences": [],
        "Tags": [],
        "ItemTags": [],
        "Categories": [],
        "CharacteristicDefinitions": [],
        "CharacteristicValues": [],
        "Acquisitions": [],
        "Packaging": [],
        "Valuations": [],
        "Dispositions": [],
        "CustomEvents": [],
        "Media": [],
        "Wishlist": [],
        "PrivacySettings": [],
    }


def _worksheet_xml(path: Path) -> bytes:
    with zipfile.ZipFile(path) as archive:
        return b"".join(
            archive.read(name)
            for name in archive.namelist()
            if name.startswith("xl/worksheets/") and name.endswith(".xml")
        )


def test_portable_data_json_is_deterministic_lossless_utf8() -> None:
    long_text = "Длинная заметка ж" * 5_000
    tables = _tables()
    tables["Collections"] = [{"id": "collection-1", "name": "Коллекция"}]
    tables["CollectionItems"] = [
        {
            "id": "item-1",
            "collection_id": "collection-1",
            "description": long_text,
            "private_notes": long_text,
            "nullable": None,
        }
    ]
    tables["Acquisitions"] = [
        {"id": "acquisition-1", "collection_item_id": "item-1", "notes": long_text}
    ]
    tables["Packaging"] = [
        {
            "id": "packaging-1",
            "collection_item_id": "item-1",
            "description": long_text,
            "notes": long_text,
            "voided_at": "2026-08-29T12:00:00+00:00",
        }
    ]
    tables["Valuations"] = [
        {
            "id": "valuation-1",
            "collection_item_id": "item-1",
            "amount": "123.4500",
            "currency": "EUR",
            "notes": long_text,
            "supersedes_valuation_id": None,
        }
    ]
    tables["Dispositions"] = [
        {"id": "disposition-1", "collection_item_id": "item-1", "notes": long_text}
    ]
    tables["CustomEvents"] = [{"id": "event-1", "collection_item_id": "item-1", "notes": long_text}]
    tables["CharacteristicDefinitions"] = [{"id": "definition-1", "name": "История"}]
    tables["CharacteristicValues"] = [
        {
            "id": "value-1",
            "collection_item_id": "item-1",
            "definition_id": "definition-1",
            "value_json": {"text": long_text},
        }
    ]
    tables["Tags"] = [{"id": "unused-tag", "name": "неиспользуемый"}]
    tables["Wishlist"] = [
        {
            "id": "wish-1",
            "notes": long_text,
            "fulfilled_at": "2026-08-29T12:00:00+00:00",
            "fulfilled_collection_item_id": None,
        }
    ]
    tables["Media"] = [
        {
            "id": "media-1",
            "collection_item_id": "item-1",
            "archive_path": "photos/collection-1/item-1/media-1.jpg",
        }
    ]

    first = _portable_data_bytes(
        tables,
        snapshot_at=datetime(2026, 8, 29, 12, tzinfo=UTC),
        scope="all",
        collection_id=None,
    )
    second = _portable_data_bytes(
        tables,
        snapshot_at=datetime(2026, 8, 29, 12, tzinfo=UTC),
        scope="all",
        collection_id=None,
    )

    assert first == second
    payload = json.loads(first.decode("utf-8"))
    assert payload["version"] == "1.3"
    assert payload["tables"] == tables
    assert payload["tables"]["CollectionItems"][0]["private_notes"] == long_text
    assert payload["tables"]["Wishlist"][0]["fulfilled_collection_item_id"] is None
    assert payload["tables"]["Media"][0]["archive_path"].startswith("photos/")


def test_json_scalars_preserve_exact_portable_types() -> None:
    assert _json_value(Decimal("123.4500")) == "123.4500"
    assert _json_value(UUID("11111111-1111-4111-8111-111111111111")) == (
        "11111111-1111-4111-8111-111111111111"
    )
    assert _json_value(date(2026, 8, 29)) == "2026-08-29"
    assert _json_value(datetime(2026, 8, 29, 12, tzinfo=UTC)) == "2026-08-29T12:00:00+00:00"
    assert _json_value(None) is None
    assert _json_value(True) is True
    assert _json_value(7) == 7


def test_readable_wishlist_preserves_catalogue_identity() -> None:
    tables = _tables()
    catalogue_item_id = "11111111-1111-4111-8111-111111111111"
    tables["Wishlist"] = [
        {
            "id": "wish-1",
            "catalogue_item_id": catalogue_item_id,
            "name": "Exact catalogue release",
            "manufacturer": "Publisher",
            "series": "Series A",
            "priority": "normal",
            "fulfilled_at": None,
            "dismissed_at": None,
            "target_collection_id": None,
        }
    ]

    en = _human_tables(tables, "en")["Wishlist"][0]
    ru = _human_tables(tables, "ru")["Желаемые модели"][0]
    assert en["Catalogue item ID"] == catalogue_item_id
    assert en["Series"] == "Series A"
    assert ru["ID позиции Catalogue"] == catalogue_item_id


def test_portable_and_readable_workbooks_mark_oversized_text(tmp_path: Path) -> None:
    exact = "x" * XLSX_MAX_CELL_CHARACTERS
    oversized = "Я" * (XLSX_MAX_CELL_CHARACTERS + 100)
    portable_path = tmp_path / "portable.xlsx"
    readable_path = tmp_path / "readable.xlsx"

    _write_workbook(portable_path, {"Items": [{"exact": exact, "oversized": oversized}]})
    _write_human_workbook(
        readable_path,
        {"Collection": [{"Notes": oversized}]},
        "ru",
    )

    portable_xml = _worksheet_xml(portable_path).decode("utf-8")
    readable_xml = _worksheet_xml(readable_path).decode("utf-8")
    assert exact in portable_xml
    assert PORTABLE_XLSX_OVERFLOW_MARKER.strip() in portable_xml
    assert READABLE_XLSX_OVERFLOW_MARKERS["ru"].strip() in readable_xml
    assert oversized not in portable_xml
    assert oversized not in readable_xml


def test_xlsx_writer_failure_code_is_not_ignored() -> None:
    with pytest.raises(RuntimeError, match="code -2"):
        _check_xlsx_write(-2, operation="synthetic write")


def test_readable_projection_uses_canonical_valuation_and_namespaced_characteristics() -> None:
    tables = _tables()
    tables["Collections"] = [{"id": "collection-1", "name": "Main"}]
    tables["CollectionItems"] = [
        {
            "id": "item-1",
            "collection_id": "collection-1",
            "name": "Model",
            "model_manufacturer": "Maker",
            "vehicle_type": "Bus",
            "prototype_brand": "Ikarus",
            "prototype_model": "260",
            "model_number": "M-1",
            "issue_number": "007",
            "article_number": "A-1",
            "series": "Classic",
            "colour": "Red",
            "scale": "1:43",
            "condition": "good",
            "category_id": None,
            "description": "standard description",
            "private_notes": None,
            "lifecycle_status": "owned",
            "holding_role": "collection",
            "archived_at": None,
            "deleted_at": None,
        }
    ]
    tables["CharacteristicDefinitions"] = [
        {"id": "definition-1", "name": "Description"},
        {"id": "definition-2", "name": "Edition"},
    ]
    tables["CharacteristicValues"] = [
        {
            "collection_item_id": "item-1",
            "definition_id": "definition-1",
            "value_json": "custom description",
        }
    ]
    tables["Valuations"] = [
        {
            "id": "old",
            "collection_item_id": "item-1",
            "valued_start": "2025-01-01",
            "valued_end": None,
            "created_at": "2025-01-01T00:00:00+00:00",
            "amount": "100",
            "currency": "EUR",
            "voided_at": None,
            "supersedes_valuation_id": None,
        },
        {
            "id": "corrected",
            "collection_item_id": "item-1",
            "valued_start": "2024-01-01",
            "valued_end": None,
            "created_at": "2026-01-01T00:00:00+00:00",
            "amount": "90",
            "currency": "EUR",
            "voided_at": None,
            "supersedes_valuation_id": "old",
        },
        {
            "id": "rub",
            "collection_item_id": "item-1",
            "valued_start": None,
            "valued_end": None,
            "created_at": "2026-01-02T00:00:00+00:00",
            "amount": "9000",
            "currency": "RUB",
            "voided_at": None,
            "supersedes_valuation_id": None,
        },
    ]
    tables["Acquisitions"] = [
        {
            "collection_item_id": "item-1",
            "acquisition_type": "purchase",
            "seller_name": "Seller",
            "source": "Shop",
            "price": "42.00",
            "currency": "EUR",
            "notes": "Acquisition note",
        }
    ]
    tables["Packaging"] = [
        {
            "id": "packaging-1",
            "collection_item_id": "item-1",
            "presence": "present",
            "kind": "original",
            "condition": "normal",
            "seller_name": "Box seller",
            "source": "Box source",
            "notes": "Box note",
            "created_at": "2026-01-01T00:00:00+00:00",
            "voided_at": None,
        }
    ]

    row = _human_tables(tables, "en")["Collection"][0]

    assert row["Description"] == "standard description"
    assert row["Characteristic — Description"] == "custom description"
    assert "Characteristic — Edition" in row
    assert row["Current valuations"] == "EUR 90; RUB 9000"
    assert row["Vehicle type"] == "Bus"
    assert row["Prototype brand"] == "Ikarus"
    assert row["Prototype model"] == "260"
    assert row["Issue number"] == "007"
    assert row["Series"] == "Classic"
    assert row["Acquisition type"] == "Purchase"
    assert row["Acquisition notes"] == "Acquisition note"
    assert row["Packaging seller"] == "Box seller"
    assert row["Packaging source"] == "Box source"
    assert row["Packaging notes"] == "Box note"
