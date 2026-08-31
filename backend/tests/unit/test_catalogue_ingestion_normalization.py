"""Deterministic normalization and adapter-contract coverage for P3.2a."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_ingestion import (
    CatalogueSourceConfig,
    CatalogueSourceFacts,
    CatalogueSourceRecordInput,
    DeterministicFixtureAdapter,
    SourceReleaseDateInput,
    SourceSnapshot,
    canonical_json_bytes,
    normalize_source_record,
    sha256_json,
    source_record_not_seen_in_latest_complete_batch,
)
from scale_model_collection.models import CatalogueItemSourceLink


def _record(**fact_overrides: object) -> CatalogueSourceRecordInput:
    facts: dict[str, object] = {
        "manufacturer": "  Наш Автопром ",
        "name": " ГАЗ-21 Волга ",
    }
    facts.update(fact_overrides)
    return CatalogueSourceRecordInput(
        source_record_key="article:0007-a",
        identity_kind="article",
        identity_stability="stable",
        external_key="0007-A",
        source_url="fixture://manufacturer/0007-a",
        raw_payload={"article": "0007-A"},
        facts=CatalogueSourceFacts.model_validate(facts),
    )


@pytest.mark.parametrize(
    ("raw", "canonical", "denominator"),
    [("1:43", "1:43", 43), ("1/43", "1:43", 43), ("scale 1:43", "1:43", 43)],
)
def test_scale_and_text_identifiers_are_normalized_without_losing_source_spelling(
    raw: str, canonical: str, denominator: int
) -> None:
    candidate, issues = normalize_source_record(
        _record(scale=raw, article_number="0007-A", issue_number="Special")
    )

    assert candidate is not None
    assert candidate.scale == canonical
    assert candidate.scale_denominator == denominator
    assert candidate.scale_raw == raw
    assert candidate.article_number == "0007-A"
    assert candidate.issue_number == "Special"
    assert candidate.manufacturer == "Наш Автопром"
    assert "nash" not in candidate.manufacturer.casefold()
    assert issues == []


def test_unusual_scale_and_imprecise_date_remain_staging_metadata() -> None:
    candidate, issues = normalize_source_record(
        _record(
            scale="about forty-third",
            release_date=SourceReleaseDateInput(value="1980-05", precision="month"),
        )
    )

    assert candidate is not None
    assert candidate.scale is None
    assert candidate.scale_denominator is None
    assert candidate.scale_raw == "about forty-third"
    assert candidate.release_date is None
    assert candidate.release_date_raw == "1980-05"
    assert candidate.release_date_precision == "month"
    assert [issue["code"] for issue in issues] == ["CATALOGUE_SCALE_UNRESOLVED"]


def test_exact_date_alias_deduplication_and_unicode_preservation() -> None:
    candidate, issues = normalize_source_record(
        _record(
            name="Москвич-407",
            release_date=SourceReleaseDateInput(value="1975-02-03", precision="exact_day"),
            aliases=[" Москвич 407 ", "МОСКВИЧ 407", "Moskvich 407"],
        )
    )

    assert candidate is not None
    assert candidate.release_date.isoformat() == "1975-02-03"
    assert candidate.aliases == ["Москвич 407", "Moskvich 407"]
    assert issues == []


def test_canonical_hash_serialization_is_order_independent_and_unicode_native() -> None:
    left = {"name": "ГАЗ-М20 Победа", "issue": "1A"}
    right = {"issue": "1A", "name": "ГАЗ-М20 Победа"}

    assert sha256_json(left) == sha256_json(right)
    assert canonical_json_bytes(left).decode() == '{"issue":"1A","name":"ГАЗ-М20 Победа"}'


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("source_type", "expected_keys"),
    [
        (
            "publication_list",
            {"series:autolegendy-sssr:issue:1", "series:autolegendy-sssr:issue:2"},
        ),
        ("manufacturer_catalogue", {"article:nap-gaz21", "article:0007-a"}),
    ],
)
async def test_deterministic_fixture_exercises_both_structural_forms(
    source_type: str, expected_keys: set[str]
) -> None:
    adapter = DeterministicFixtureAdapter()
    source = CatalogueSourceConfig(
        id=uuid4(),
        source_key="fixture",
        name="Fixture",
        source_type=source_type,
        adapter_key=adapter.adapter_key,
        base_url=None,
        locale="ru",
    )

    snapshot = await adapter.fetch(source)
    records = adapter.parse(source, snapshot)

    assert snapshot.complete is True
    assert snapshot.media_type == "application/json"
    assert len(snapshot.sha256) == 32
    assert {record.source_record_key for record in records} == expected_keys
    assert all(record.identity_stability == "stable" for record in records)


def test_absence_is_a_derived_non_mutating_question() -> None:
    seen_id = uuid4()
    link = CatalogueItemSourceLink(
        source_id=uuid4(),
        source_record_key="opaque:1",
        catalogue_item_id=uuid4(),
        first_seen_record_id=seen_id,
        latest_seen_record_id=seen_id,
    )

    assert source_record_not_seen_in_latest_complete_batch(
        link=link, latest_complete_batch_record_ids=set()
    )
    assert not source_record_not_seen_in_latest_complete_batch(
        link=link, latest_complete_batch_record_ids={seen_id}
    )


def test_snapshot_hash_is_over_exact_bytes() -> None:
    observed = datetime(2026, 8, 31, tzinfo=UTC)
    one = SourceSnapshot(observed, b'{"a":1}', "application/json", True)
    two = SourceSnapshot(observed, b'{ "a": 1 }', "application/json", True)

    assert one.sha256 != two.sha256
