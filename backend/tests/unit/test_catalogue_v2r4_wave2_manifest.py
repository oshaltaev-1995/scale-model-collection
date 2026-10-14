"""Bounded V2/R4 wave-two evidence and publication-safety contract."""

import json
from pathlib import Path

from scale_model_collection.catalogue_illustration_visual_standard import (
    BACKGROUND_HEX,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    VISUAL_STANDARD_VERSION,
)
from scale_model_collection.catalogue_media import PUBLIC_MEDIA_POLICY_VERSION

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/catalogue-v2r4-wave2-v1.json"


def load_manifest() -> dict[str, object]:
    return json.loads(MANIFEST.read_bytes())


def test_wave_two_is_bounded_internal_and_fail_closed() -> None:
    manifest = load_manifest()

    assert manifest["schema_version"] == "catalogue-v2r4-wave2-v1"
    assert manifest["visual_standard_version"] == VISUAL_STANDARD_VERSION
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert manifest["generation_budget"] == {
        "requests_used": 11,
        "staged_review_candidates": 8,
        "identity_review_candidates": 1,
        "owner_directed_revisions": 2,
        "automatic_retries": 0,
    }
    assert manifest["normalization"]["canvas"] == f"{CANVAS_WIDTH}x{CANVAS_HEIGHT}"
    assert manifest["normalization"]["background"] == BACKGROUND_HEX


def test_wave_two_candidate_set_and_raster_contract_are_explicit() -> None:
    manifest = load_manifest()
    candidates = manifest["candidates"]
    assert isinstance(candidates, list)
    by_article = {candidate["article"]: candidate for candidate in candidates}

    assert set(by_article) == {
        "A18",
        "A21",
        "A24",
        "A25",
        "A27",
        "A41",
        "A42",
        "VAZ2108",
        "VAZ2109",
    }
    assert all(candidate["public_eligible"] is False for candidate in candidates)
    assert len({candidate["staged_sha256"] for candidate in candidates}) == 9

    for article, candidate in by_article.items():
        raster = candidate["raster"]
        assert raster["width"] == CANVAS_WIDTH
        assert raster["height"] == CANVAS_HEIGHT
        if article != "A42":
            assert raster["contract"] == "pass"
            assert 0.80 <= raster["subject_width_ratio"] <= 0.88
            assert 0.55 <= raster["subject_height_ratio"] <= 0.75
            assert candidate["review_status"] == "pending_owner_review"
            assert candidate["binding_status"] == "not_imported"


def test_uaz_owner_revision_is_preserved_and_only_bare_roof_candidate_survives() -> None:
    manifest = load_manifest()
    candidate = next(row for row in manifest["candidates"] if row["article"] == "A41")
    rejected = manifest["rejected_attempts"]

    assert candidate["request_numbers"] == [6, 7]
    assert "bare roof" in candidate["owner_constraint"]
    assert "no beacon" in candidate["owner_constraint"]
    assert len(rejected) == 2
    uaz_rejected = next(row for row in rejected if row["article"] == "A41")
    assert uaz_rejected["request_number"] == 6
    assert uaz_rejected["preservation"].startswith("append-only")


def test_vaz_2108_owner_revision_requires_the_early_scoop_grille() -> None:
    manifest = load_manifest()
    candidate = next(row for row in manifest["candidates"] if row["article"] == "VAZ2108")
    rejected = next(
        row for row in manifest["rejected_attempts"] if row["article"] == "VAZ2108"
    )

    assert candidate["request_numbers"] == [8, 11]
    assert "scoop/beak grille" in candidate["owner_constraint"]
    assert candidate["staged_path"].endswith("early-scoop-grille-candidate-2-normalized.png")
    assert rejected["request_number"] == 8
    assert "flat black grille" in rejected["reason"]


def test_late_zil_candidate_cannot_bind_to_early_a42_identity() -> None:
    manifest = load_manifest()
    candidate = next(row for row in manifest["candidates"] if row["article"] == "A42")

    assert candidate["canonical_identity"] == "ЗИЛ-115 (ЗИЛ-4104) серийный лимузин"
    assert candidate["candidate_identity"] == "поздний ЗИЛ-41047 по owner reference"
    assert candidate["review_status"] == "identity_review_required"
    assert candidate["binding_status"] == "blocked_identity_mismatch"
    assert candidate["raster"]["contract"] == "long-limousine-height-exemption-review"


def test_wave_two_records_no_external_or_public_mutations() -> None:
    safety = load_manifest()["safety"]

    assert safety == {
        "database_mutations": False,
        "storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "unrestricted_planner_run": False,
    }
