"""Owner-approved Saratov manifest and fail-closed reconciliation boundary."""

import hashlib
from pathlib import Path
from uuid import UUID

import pytest

from scale_model_collection.catalogue_media import public_catalogue_media_is_eligible
from scale_model_collection.catalogue_saratov_reconciliation import (
    load_reconciliation_manifest,
    plan_binding_matches,
    validate_candidate_files,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-owner-approved-reconciliation-v1.json"


def test_owner_manifest_is_bounded_checksum_pinned_and_fail_closed() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)

    assert len(manifest.relationships) == 12
    assert sum(len(row.releases) for row in manifest.relationships) == 24
    assert {row.classification for row in manifest.relationships} == {
        "PROTOTYPE_REPRESENTATIVE",
        "RELEASE_EXACT",
    }
    assert all(row.public_eligible is False for row in manifest.relationships)
    assert manifest.cohort_readiness == {
        "total_records": 52,
        "reviewed_internal_visuals": 49,
        "pending_owner_review": 3,
        "pending_records": [
            "saratov:numbered:A7",
            "saratov:numbered:A10",
            "saratov:unnumbered:vaz-2109",
        ],
        "public_validated": 0,
        "placeholder_required": 52,
        "publication_gate": "BLOCKED",
    }
    assert manifest.unresolved_legacy_mappings
    validate_candidate_files(manifest, REPOSITORY)
    assert public_catalogue_media_is_eligible(series_id=None) is False


def test_owner_manifest_pins_red_a9_and_excludes_vaz_21011() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)
    a9 = next(row for row in manifest.relationships if row.key == "A9_to_autolegends_25")

    assert a9.selected_asset.sha256 == (
        "61d3b34315a99d693c5bbc0dc54f36068a890a6cc2ed2a47c475f3aa5dbeaf52"
    )
    assert a9.explicit_exclusion is not None
    assert a9.explicit_exclusion.source_record_key == "main:123"


def test_owner_manifest_rejects_tampered_candidate(tmp_path: Path) -> None:
    manifest = load_reconciliation_manifest(MANIFEST)
    candidate = next(
        row
        for row in manifest.relationships
        if row.selected_asset.mode == "APPEND_ONLY_REPLACEMENT"
    )
    tampered = tmp_path / candidate.selected_asset.path
    tampered.parent.mkdir(parents=True)
    tampered.write_bytes(b"not the approved candidate")

    with pytest.raises(ValueError, match="checksum mismatch"):
        validate_candidate_files(
            manifest.model_copy(update={"relationships": [candidate.model_copy()]}),
            tmp_path,
        )


def test_owner_manifest_schema_rejects_public_activation(tmp_path: Path) -> None:
    raw = MANIFEST.read_text(encoding="utf-8").replace(
        '"public_eligible": false', '"public_eligible": true', 1
    )
    candidate = tmp_path / "tampered.json"
    candidate.write_text(raw, encoding="utf-8")
    with pytest.raises(ValueError, match="cannot activate public media"):
        load_reconciliation_manifest(candidate)


def test_all_append_only_candidate_hashes_match_repository_bytes() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)
    for row in manifest.relationships:
        if row.selected_asset.mode != "APPEND_ONLY_REPLACEMENT":
            continue
        path = REPOSITORY / row.selected_asset.path
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row.selected_asset.sha256


def test_plan_binding_update_is_idempotent() -> None:
    old_job = UUID("11111111-1111-1111-1111-111111111111")
    target_job = UUID("22222222-2222-2222-2222-222222222222")

    assert not plan_binding_matches(
        current_job_id=old_job,
        current_status="covered",
        current_granularity="exact_modification",
        target_job_id=target_job,
        target_granularity="exact_modification",
    )
    assert plan_binding_matches(
        current_job_id=target_job,
        current_status="covered",
        current_granularity="exact_modification",
        target_job_id=target_job,
        target_granularity="exact_modification",
    )


def test_reconciliation_scope_contains_only_the_24_approved_items() -> None:
    manifest = load_reconciliation_manifest(MANIFEST)
    approved_ids = {
        release.catalogue_item_id
        for relationship in manifest.relationships
        for release in relationship.releases
    }
    excluded_ids = {
        relationship.explicit_exclusion.catalogue_item_id
        for relationship in manifest.relationships
        if relationship.explicit_exclusion is not None
    }

    assert len(approved_ids) == 24
    assert approved_ids.isdisjoint(excluded_ids)
