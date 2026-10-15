"""Final owner decisions and complete Saratov cohort manifest."""

from pathlib import Path

import pytest

from scale_model_collection.catalogue_illustration_resolution import (
    _VERIFIED_SOURCE_RELEASE_TARGET_KEYS,
)
from scale_model_collection.catalogue_saratov_reconciliation import (
    load_reconciliation_manifest,
    validate_candidate_files,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-complete-reviewed-cohort-v1.json"


def test_complete_cohort_is_exactly_52_checksum_pinned_saratov_records() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)

    assert manifest.publication_status == "public-cohort-authorized"
    assert len(manifest.relationships) == 52
    assert len({row.releases[0].catalogue_item_id for row in manifest.relationships}) == 52
    assert len({row.releases[0].source_record_key for row in manifest.relationships}) == 52
    assert all(row.public_eligible for row in manifest.relationships)
    assert all(len(row.releases) == 1 for row in manifest.relationships)
    validate_candidate_files(manifest, REPOSITORY)
    assert {
        release.source_record_key: _VERIFIED_SOURCE_RELEASE_TARGET_KEYS[
            (release.source_key, release.source_record_key)
        ]
        for relationship in manifest.relationships
        for release in relationship.releases
    } == {
        relationship.releases[0].source_record_key: relationship.prototype_key
        for relationship in manifest.relationships
    }


def test_complete_cohort_preserves_final_three_owner_decisions() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)

    assert {str(row["source_record_key"]): row["decision"] for row in manifest.owner_decisions} == {
        "saratov:numbered:A7": "OWNER_VISUALLY_ACCEPTED",
        "saratov:numbered:A10": "OWNER_VISUALLY_ACCEPTED",
        "saratov:unnumbered:vaz-2109": "OWNER_VISUALLY_ACCEPTED",
    }


def test_complete_cohort_keeps_vaz_2101_and_vaz_21011_separate() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)
    a9 = next(
        row
        for row in manifest.relationships
        if row.releases[0].source_record_key == "saratov:numbered:A9"
    )

    assert a9.explicit_exclusion is not None
    assert a9.explicit_exclusion.source_record_key == "main:123"
    assert a9.explicit_exclusion.identity == "VAZ-21011"


def test_complete_cohort_rejects_tampered_final_owner_decision(tmp_path: Path) -> None:
    candidate = tmp_path / "tampered.json"
    candidate.write_text(
        MANIFEST.read_text(encoding="utf-8").replace(
            '"decision": "OWNER_VISUALLY_ACCEPTED"',
            '"decision": "PENDING"',
            1,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="three final owner decisions"):
        load_reconciliation_manifest(candidate)


def test_complete_cohort_rejects_unaccepted_record(tmp_path: Path) -> None:
    candidate = tmp_path / "tampered.json"
    candidate.write_text(
        MANIFEST.read_text(encoding="utf-8").replace(
            '"owner_visual_approval": "OWNER_VISUALLY_ACCEPTED_COMPLETE_COHORT"',
            '"owner_visual_approval": "NEEDS_OWNER_REVIEW"',
            1,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="requires owner visual acceptance"):
        load_reconciliation_manifest(candidate)
