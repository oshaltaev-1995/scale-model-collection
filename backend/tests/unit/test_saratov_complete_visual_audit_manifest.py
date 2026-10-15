"""Complete Saratov internal visual selection remains source-reconciled and non-public."""

import hashlib
import json
from pathlib import Path

from scale_model_collection.catalogue_illustration_visual_standard import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    VISUAL_STANDARD_VERSION,
)
from scale_model_collection.catalogue_media import PUBLIC_MEDIA_POLICY_VERSION

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-complete-visual-audit-v1.json"
SOURCE = REPOSITORY / "reference/catalogue/saratov-curated-v2.json"


def load(path: Path) -> dict[str, object]:
    return json.loads(path.read_bytes())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_complete_selection_matches_the_52_record_curated_scope() -> None:
    manifest = load(MANIFEST)
    source = load(SOURCE)
    selected = manifest["records"]

    assert manifest["schema_version"] == "saratov-complete-visual-audit-v1"
    assert manifest["source_manifest_sha256"] == sha256(SOURCE)
    assert manifest["visual_standard_version"] == VISUAL_STANDARD_VERSION
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert len(selected) == 52
    assert {row["source_record_key"] for row in selected} == {
        row["source_record_key"] for row in source["records"]
    }
    assert manifest["scope"] == {
        "records": 52,
        "numbered_records": 39,
        "unnumbered_records": 13,
        "reserved_unproduced_numbers": ["A28", "A29", "A30", "A33", "A43"],
        "current_assets_selected": 19,
        "staged_candidates_selected": 33,
    }


def test_every_selected_raster_passes_the_hard_visual_contract() -> None:
    manifest = load(MANIFEST)

    assert manifest["audit_summary"]["hard_failures"] == 0
    assert manifest["audit_summary"]["exact_canvas_pass"] == 52
    assert manifest["audit_summary"]["background_pass"] == 52
    assert manifest["audit_summary"]["opaque_canvas_pass"] == 52
    assert manifest["audit_summary"]["clipping_pass"] == 52
    for record in manifest["records"]:
        raster = record["raster"]
        assert raster["width"] == CANVAS_WIDTH
        assert raster["height"] == CANVAS_HEIGHT
        assert raster["exact_canvas"] is True
        assert raster["opaque_canvas"] is True
        assert raster["background_compliant"] is True
        assert raster["clipping"] == "pass"
        assert record["current_asset_retained"] is True
        assert record["public_eligible"] is False


def test_staged_paths_are_append_only_and_only_bounded_subset_is_local() -> None:
    staged = [
        row
        for row in load(MANIFEST)["records"]
        if row["selection_source"] == "staged_internal_candidate"
    ]
    locally_integrated = [
        row for row in staged if row["binding_status"] == "isolated_local_pending_review"
    ]

    assert len(staged) == 33
    assert len(locally_integrated) == 6
    assert len({row["local_media_id"] for row in locally_integrated}) == 6
    assert sum(row["binding_status"] == "not_imported" for row in staged) == 27
    assert all(not row["selected_path"].startswith("production-media://") for row in staged)


def test_complete_contact_sheet_is_checksum_pinned() -> None:
    manifest = load(MANIFEST)

    for key in ("contact_sheet", "normalization_contact_sheet"):
        contact_sheet = manifest[key]
        path = REPOSITORY / contact_sheet["path"]
        assert path.is_file()
        assert sha256(path) == contact_sheet["sha256"]


def test_complete_audit_records_no_mutations_or_public_activation() -> None:
    assert load(MANIFEST)["safety"] == {
        "isolated_local_database_mutations": True,
        "isolated_local_storage_mutations": True,
        "production_database_mutations": False,
        "production_storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "current_media_statuses_changed": False,
        "unrestricted_planner_run": False,
    }


def test_complete_contact_shadow_audit_covers_the_selected_cohort() -> None:
    audit = load(MANIFEST)["contact_shadow_audit"]

    assert audit["reviewed_records"] == 52
    assert audit["contact_shadow_present"] == 52
    assert audit["missing_contact_shadow"] == 0


def test_complete_audit_records_isolated_local_integration() -> None:
    integration = load(MANIFEST)["local_integration"]

    assert integration["environment"] == "isolated visual Compose project"
    assert integration["database"] == "smc_visual_test"
    assert integration["bucket"] == "smc-visual-private-media-test"
    assert integration["alembic_revision"] == "20261010_0051"
    assert integration["new_media_count"] == 7
    assert integration["new_derivative_count"] == 21
    assert integration["new_media_status"] == "pending_review"
    assert integration["new_media_primary"] is False
    assert integration["predecessor_media_preserved"] is True
    assert integration["source_database_unchanged"] is True
    assert integration["production_unchanged"] is True
