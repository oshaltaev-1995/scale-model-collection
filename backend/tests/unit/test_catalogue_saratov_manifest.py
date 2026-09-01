"""Sanitized Saratov manifest and adapter coverage for P3.2c."""

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_ingestion import (
    AdapterParseFailed,
    CatalogueSourceConfig,
    SaratovCatalogueCandidate,
    SourceSnapshot,
    normalize_source_record,
)
from scale_model_collection.catalogue_saratov import (
    SARATOV_ADAPTER_KEY,
    SARATOV_PARSER_VERSION,
    SARATOV_SOURCE_KEY,
    SARATOV_WORKBOOK_SHA256,
    SaratovCuratedWorkbookAdapter,
    load_saratov_manifest,
)

MANIFEST = Path(__file__).parents[3] / "reference" / "catalogue" / "saratov-curated-v1.json"


def _source() -> CatalogueSourceConfig:
    return CatalogueSourceConfig(
        id=uuid4(),
        source_key=SARATOV_SOURCE_KEY,
        name="Saratov curated project workbook",
        source_type="structured_file",
        adapter_key=SARATOV_ADAPTER_KEY,
        base_url=None,
        locale="ru",
    )


def test_manifest_is_sanitized_complete_for_scope_and_reserves_planned_numbers() -> None:
    payload = MANIFEST.read_bytes()
    manifest = load_saratov_manifest(payload)
    approved = [record for record in manifest.records if record.curation_status == "approved"]
    conflicts = [record for record in manifest.records if record.curation_status == "conflict"]
    workbook_confirmed = {
        record.model_number
        for record in approved
        if record.model_number is not None and record.model_number not in {"A21", "A38", "A41"}
    }

    assert manifest.source_workbook_sha256 == SARATOV_WORKBOOK_SHA256
    assert manifest.source_complete is False
    assert manifest.reserved_numbers == ["A28", "A29", "A30", "A33", "A43"]
    assert len(approved) == 44
    assert len(conflicts) == 6
    assert len(workbook_confirmed) == 35
    assert len({record.source_record_key for record in manifest.records}) == 50
    assert len({record.catalogue_key for record in manifest.records}) == 50
    assert not set(manifest.reserved_numbers) & {
        record.model_number for record in approved if record.model_number
    }
    serialized = payload.decode().casefold()
    for forbidden in (
        "seller",
        "acquisition",
        "valuation",
        "purchase_amount",
        "private_note",
        "restoration",
    ):
        assert forbidden not in serialized


@pytest.mark.asyncio
async def test_adapter_falls_back_to_manifest_without_private_workbook_and_is_incomplete(
    tmp_path: Path,
) -> None:
    missing_private = tmp_path / "private.xlsx"
    adapter = SaratovCuratedWorkbookAdapter(
        manifest_path=MANIFEST,
        private_workbook_path=missing_private,
    )

    snapshot = await adapter.fetch(_source())
    records = adapter.parse(_source(), snapshot)

    assert snapshot.complete is False
    assert snapshot.media_type == "application/json"
    assert snapshot.warnings[0]["code"] == "SARATOV_SANITIZED_MANIFEST_FALLBACK"
    assert len(records) == 50
    assert len({record.source_record_key for record in records}) == 50
    assert all(record.identity_stability == "stable" for record in records)
    assert all("seller" not in json.dumps(record.raw_payload).casefold() for record in records)


@pytest.mark.asyncio
async def test_adapter_rejects_unreviewed_private_workbook_bytes(tmp_path: Path) -> None:
    workbook = tmp_path / "private.xlsx"
    workbook.write_bytes(b"not-the-reviewed-workbook")
    adapter = SaratovCuratedWorkbookAdapter(
        manifest_path=MANIFEST,
        private_workbook_path=workbook,
    )

    with pytest.raises(AdapterParseFailed):
        await adapter.fetch(_source())


def test_saratov_normalization_preserves_article_script_punctuation_and_conflicts() -> None:
    adapter = SaratovCuratedWorkbookAdapter(manifest_path=MANIFEST)
    manifest = load_saratov_manifest(MANIFEST.read_bytes())
    source = _source()
    snapshot = SourceSnapshot(
        observed_at=datetime.now(UTC),
        payload=MANIFEST.read_bytes(),
        media_type="application/json",
        complete=False,
        parse_payload=MANIFEST.read_bytes(),
    )
    records = adapter.parse(source, snapshot)
    a6 = next(record for record in records if record.source_record_key == "saratov:numbered:A6")
    conflict = next(
        record
        for record in records
        if record.source_record_key == "saratov:conflict:a18-a27-ambulance"
    )

    candidate, issues = normalize_source_record(a6)
    conflict_candidate, conflict_issues = normalize_source_record(conflict)

    assert isinstance(candidate, SaratovCatalogueCandidate)
    assert issues == []
    assert [fact.article_code for fact in candidate.article_assignments] == [
        "С-СО-51Д",
        "Ф20%С-СО-51Д",
    ]
    assert "F20" not in candidate.article_assignments[1].article_code
    assert isinstance(conflict_candidate, SaratovCatalogueCandidate)
    assert conflict_candidate.curation_status == "conflict"
    assert conflict_issues == [{"code": "SARATOV_CURATED_CONFLICT", "blocking": True}]
    assert manifest.parser_version == SARATOV_PARSER_VERSION


def test_a_numbers_variants_and_relative_article_history_are_explicit() -> None:
    manifest = load_saratov_manifest(MANIFEST.read_bytes())
    records = {record.source_record_key: record for record in manifest.records}

    a8 = records["saratov:numbered:A8"]
    a11 = records["saratov:numbered:A11"]
    a17 = records["saratov:numbered:A17"]
    a19 = records["saratov:numbered:A19"]
    a21 = records["saratov:numbered:A21"]

    assert a8.model_number == "A8"
    assert a17.model_number == "A17"
    assert [variant.key for variant in a11.variants] == ["variant:olympic-bos"]
    assert {article.code: article.sequence_ordinal for article in a19.articles} == {
        "С-СО-98Д": 1,
        "С-СО-51Д": 2,
    }
    assert all(article.period is None for article in a19.articles)
    assert a21.articles[0].code == "С-СО-134д-ОЛ"
    assert a21.articles[0].prices[0].raw_price_text == "8р.50к"
