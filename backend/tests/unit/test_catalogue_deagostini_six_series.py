"""Regression coverage for the bounded six-series Catalogue manifest."""

import json
from collections import Counter
from pathlib import Path

import pytest

from scale_model_collection.catalogue_deagostini_six_series import (
    deterministic_id,
    load_manifest,
)

REPOSITORY = Path(__file__).resolve().parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/deagostini-six-series-v1.json"


def test_manifest_has_exact_researched_composition_and_stable_operations() -> None:
    manifest = load_manifest(MANIFEST)
    counts = Counter((row.series_key, row.operation) for row in manifest.records)
    assert counts == {
        ("best", "create"): 148,
        ("sport", "reassign"): 9,
        ("militia", "reassign"): 11,
        ("socstran", "reassign"): 133,
        ("specials", "reassign"): 4,
        ("uaz", "create"): 8,
    }
    assert manifest.public_media_activation is False
    assert manifest.publication_policy_version == "complete-reviewed-series-v1"
    assert all(row.name_ru and not row.name_ru.startswith("Выпуск №") for row in manifest.records)


def test_best_research_gaps_are_resolved_without_placeholder_titles() -> None:
    manifest = load_manifest(MANIFEST)
    completions = [row for row in manifest.records if row.research_completion]
    assert len(completions) == 42
    assert {row.issue_number for row in completions} >= {"21", "33", "146"}
    assert next(row for row in completions if row.issue_number == "21").name_ru == "ГАЗ-М415"
    assert next(row for row in completions if row.issue_number == "146").name_ru == "СемАР-3234"


def test_uaz_keeps_only_base_issues_and_defers_conflicting_colours() -> None:
    manifest = load_manifest(MANIFEST)
    uaz = [row for row in manifest.records if row.series_key == "uaz"]
    assert [row.issue_number for row in uaz] == [str(value) for value in range(1, 9)]
    assert uaz[0].colour_name is None
    assert uaz[1].colour_name is None
    assert all(
        row.catalogue_item_id == deterministic_id("item", f"uaz:{row.issue_number}") for row in uaz
    )
    assert manifest.deferred[0]["candidate_rows_deferred"] == 2


def test_manifest_rejects_public_media_activation(tmp_path: Path) -> None:
    body = MANIFEST.read_text(encoding="utf-8").replace(
        '"public_media_activation": false', '"public_media_activation": true', 1
    )
    invalid = tmp_path / "invalid.json"
    invalid.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError):
        load_manifest(invalid)


def test_logo_manifest_appends_six_exact_series_targets() -> None:
    manifest = load_manifest(MANIFEST)
    logos = json.loads(
        (REPOSITORY / "reference/catalogue/catalogue-navigation-logos-v3.json").read_text(
            encoding="utf-8"
        )
    )
    assert logos["supersedes"] == "catalogue-navigation-logos-v2"
    assert len(logos["logos"]) == 15
    by_target = {(row["target_kind"], row["target_key"]): row for row in logos["logos"]}
    for series in manifest.series:
        logo = by_target[("series", str(series.id))]
        assert logo["filename"] == series.logo_filename
        assert logo["sha256"] == series.logo_sha256
