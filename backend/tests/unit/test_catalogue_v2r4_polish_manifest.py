"""Focused provenance and safety coverage for the bounded Saratov polish pass."""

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
MANIFEST = REPOSITORY / "reference/catalogue/catalogue-v2r4-polish-v1.json"


def load() -> dict[str, object]:
    return json.loads(MANIFEST.read_bytes())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_polish_candidates_are_checksum_pinned_and_remain_internal() -> None:
    manifest = load()

    assert manifest["schema_version"] == "catalogue-v2r4-polish-v1"
    assert manifest["visual_standard_version"] == VISUAL_STANDARD_VERSION
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert manifest["generation"] == {
        "provider": "OpenAI built-in ImageGen",
        "requests_used": 4,
        "automatic_retries": 0,
        "scope": [
            "saratov:numbered:A7",
            "saratov:numbered:A9",
            "saratov:numbered:A10",
            "saratov:unnumbered:vaz-2109",
        ],
    }

    candidates = manifest["candidates"]
    assert len(candidates) == 4
    for candidate in candidates:
        path = REPOSITORY / candidate["candidate_path"]
        assert path.is_file()
        assert sha256(path) == candidate["candidate_sha256"]
        assert candidate["raster"]["width"] == CANVAS_WIDTH
        assert candidate["raster"]["height"] == CANVAS_HEIGHT
        assert candidate["raster"]["opaque_canvas"] is True
        assert candidate["raster"]["background_compliant"] is True
        assert candidate["raster"]["clipping"] == "pass"
        assert candidate["contact_shadow"] == "pass"
        assert candidate["binding_status"] == "not_imported"
        assert candidate["public_eligible"] is False


def test_polish_mapping_findings_preserve_release_boundaries() -> None:
    findings = load()["mapping_findings"]

    assert findings["moskvich_403"]["status"] == "distinct_releases_preserved"
    assert len(findings["moskvich_403"]["releases"]) == 3
    assert findings["zil_115_a42"] == {
        "selected_identity": "ЗИЛ-115 (ЗИЛ-4104)",
        "late_zil_41047_candidate": "blocked_identity_mismatch",
        "late_candidate_used": False,
    }
    assert findings["vaz_2101_a9"]["contact_shadow"] == "pass"
    assert findings["vaz_2101_a9"]["previous_asset_retained"] is True


def test_polish_contact_sheet_and_shadow_audit_are_complete() -> None:
    manifest = load()
    contact_sheet = manifest["contact_sheet"]
    path = REPOSITORY / contact_sheet["path"]

    assert path.is_file()
    assert sha256(path) == contact_sheet["sha256"]
    assert contact_sheet["record_count"] == 52
    assert manifest["cohort_shadow_audit"]["reviewed_records"] == 52
    assert manifest["cohort_shadow_audit"]["contact_shadow_present"] == 52
    assert manifest["cohort_shadow_audit"]["missing_contact_shadow"] == 0


def test_polish_pass_makes_no_public_or_persistent_mutation() -> None:
    assert load()["safety"] == {
        "database_mutations": False,
        "storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "current_media_statuses_changed": False,
        "unrestricted_planner_run": False,
        "cross_series_rebinding": False,
    }
