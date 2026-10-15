"""Russo-Balt V2/R4 review evidence stays bounded and fail-closed."""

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
MANIFEST = REPOSITORY / "reference/catalogue/catalogue-v2r4-russo-balt-v1.json"


def load_manifest() -> dict[str, object]:
    return json.loads(MANIFEST.read_bytes())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_russo_balt_scope_and_generation_budget_are_bounded() -> None:
    manifest = load_manifest()

    assert manifest["schema_version"] == "catalogue-v2r4-russo-balt-v1"
    assert manifest["visual_standard_version"] == VISUAL_STANDARD_VERSION
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert manifest["scope"] == {
        "source": "saratov-curated-v2",
        "articles": ["A22", "A32", "A35", "A36", "A37"],
        "count": 5,
    }
    assert manifest["generation_budget"] == {
        "requests_used": 10,
        "initial_candidates": 5,
        "owner_directed_framing_revisions": 5,
        "automatic_retries": 0,
    }


def test_selected_russo_balt_candidates_meet_hard_raster_contract() -> None:
    manifest = load_manifest()
    records = manifest["records"]

    assert {record["article"] for record in records} == {
        "A22",
        "A32",
        "A35",
        "A36",
        "A37",
    }
    assert all(record["public_eligible"] is False for record in records)
    assert all(record["review_status"] == "owner_accepted" for record in records)
    assert all(record["factual_verification"] is False for record in records)
    assert {
        record["article"]
        for record in records
        if record["binding_status"] == "isolated_local_pending_review"
    } == {"A22", "A35", "A36", "A37"}

    for record in records:
        raster = record["selected_candidate"]["raster"]
        assert raster["width"] == CANVAS_WIDTH
        assert raster["height"] == CANVAS_HEIGHT
        assert raster["exact_canvas"] is True
        assert raster["opaque_canvas"] is True
        assert raster["background_compliant"] is True
        assert raster["clipping"] == "pass"


def test_a32_identity_is_corrected_without_rewriting_visual_history() -> None:
    record = next(row for row in load_manifest()["records"] if row["article"] == "A32")
    evidence = " ".join(record["known_evidence_and_uncertainty"])

    assert record["catalogue_name"] == "Руссо-Балт С24/35 Лимузин"
    assert record["source_record_key"] == "saratov:numbered:A32"
    assert record["article_codes"] == ["С-СО-229Д"]
    assert record["owner_reference"]["sha256"] == (
        "979753be4e858d60f8b2403a9ba19622e59024642278118864d1ae3fa0d03189"
    )
    assert record["identity_verification"] == "verified_C24_35_limousine"
    assert "VII-series" in evidence
    assert record["binding_status"] == "not_imported"


def test_russo_balt_contact_sheet_is_checksum_pinned() -> None:
    contact_sheet = load_manifest()["contact_sheet"]
    path = REPOSITORY / contact_sheet["path"]

    assert path.is_file()
    assert sha256(path) == contact_sheet["sha256"]


def test_russo_balt_work_records_no_external_or_public_mutations() -> None:
    assert load_manifest()["safety"] == {
        "isolated_local_database_mutations": True,
        "isolated_local_storage_mutations": True,
        "production_database_mutations": False,
        "production_storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "cross_series_rebindings": False,
        "unrestricted_planner_run": False,
    }


def test_only_unblocked_russo_balt_candidates_entered_local_review() -> None:
    manifest = load_manifest()
    integrated = [
        record
        for record in manifest["records"]
        if record["binding_status"] == "isolated_local_pending_review"
    ]

    assert len(integrated) == 4
    assert len({record["local_media_id"] for record in integrated}) == 4
    assert manifest["local_integration"] == {
        "environment": "isolated visual Compose project",
        "database": "smc_visual_test",
        "bucket": "smc-visual-private-media-test",
        "alembic_revision": "20261010_0051",
        "pre_import_dump_sha256": (
            "ebec7ca4e6d78808dcecbeca29490f1ef87457570f5f468ad77ec14f0a4be068"
        ),
        "new_media_count": 4,
        "new_derivative_count": 12,
        "new_media_status": "pending_review",
        "new_media_primary": False,
        "predecessor_media_preserved": True,
        "not_imported_article": "A32",
        "source_database_unchanged": True,
        "production_unchanged": True,
    }
