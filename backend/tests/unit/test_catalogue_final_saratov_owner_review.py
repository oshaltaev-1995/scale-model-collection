"""Preserved pre-decision Saratov owner-review snapshot."""

import hashlib
import json
from pathlib import Path
from typing import Any, cast

from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    public_catalogue_media_is_eligible,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = (
    REPOSITORY
    / "reference/catalogue/saratov-final-cross-series-owner-review-v1.json"
)


def load_manifest() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(MANIFEST.read_bytes()))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_final_owner_review_is_bounded_and_fail_closed() -> None:
    manifest = load_manifest()

    assert manifest["schema_version"] == "saratov-final-cross-series-owner-review-v1"
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-owner-review-only"
    assert manifest["status"] == "superseded-owner-review-snapshot"
    assert manifest["superseded_by"] == "saratov-owner-approved-reconciliation-v1"
    assert len(manifest["relationships"]) == 12
    assert len(manifest["owner_checklist"]) == 8
    assert public_catalogue_media_is_eligible(series_id=None) is False


def test_a25_owner_decision_supersedes_prior_review_without_rebinding_now() -> None:
    manifest = load_manifest()
    a25 = next(row for row in manifest["relationships"] if row["key"] == "A25_to_service_25")

    assert a25["classification"] == "OWNER_APPROVED_COMPATIBLE_REUSE"
    assert a25["owner_decision"] == (
        "OWNER_DIRECTED_SHARED_ASSET_SUPERSEDES_PRIOR_BLOCK"
    )
    assert a25["action"] == "REPLACE_BOTH_APPEND_ONLY_IN_NEXT_PACKAGE"
    assert a25["proposed_asset"]["sha256"] == (
        "614219cfa8a29be4549d878989f04152a6a3d80b92076227b87b849114b0a586"
    )
    assert manifest["safety"]["resolver_changes"] is False


def test_only_three_relationships_are_evidence_supported_exact_reuse() -> None:
    relationships = load_manifest()["relationships"]
    exact = {row["key"] for row in relationships if row["classification"] == "EXACT_VISUAL_REUSE"}

    assert exact == {
        "A21_to_service_33",
        "A24_to_service_15",
        "A27_to_service_61",
    }


def test_snapshot_preserves_the_pre_approval_red_a9_decision() -> None:
    relationships = load_manifest()["relationships"]
    a9 = next(row for row in relationships if row["key"] == "A9_to_autolegends_25")

    assert a9["classification"] == "NEEDS_OWNER_REVIEW"
    assert a9["owner_decision"] == "NEW_RED_CANDIDATE_NOT_APPROVED"
    assert a9["action"] == "NO_REBIND"


def test_all_52_saratov_records_have_internal_visuals_but_require_placeholders() -> None:
    cohort = load_manifest()["cohort_readiness"]
    records = cohort["records"]

    assert cohort["total_records"] == 52
    assert cohort["selected_internal_visuals"] == 52
    assert cohort["current_approved_internal_assets"] == 19
    assert cohort["staged_internal_candidates"] == 33
    assert cohort["public_validated"] == 0
    assert cohort["placeholder_required"] == 52
    assert len(records) == 52
    assert len({row["source_record_key"] for row in records}) == 52
    assert all(row["internal_visual_available"] is True for row in records)
    assert all(row["public_validated"] is False for row in records)
    assert all(row["public_delivery"] == "PLACEHOLDER_REQUIRED" for row in records)


def test_final_review_sheet_is_checksum_pinned() -> None:
    sheet = load_manifest()["contact_sheet"]
    path = REPOSITORY / sheet["path"]

    assert sheet["relationship_rows"] == 12
    assert path.is_file()
    assert digest(path) == sheet["sha256"]


def test_review_records_no_external_mutations() -> None:
    assert load_manifest()["safety"] == {
        "database_mutations": False,
        "storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "new_images_generated": False,
        "resolver_changes": False,
        "unrestricted_planner_run": False,
    }
