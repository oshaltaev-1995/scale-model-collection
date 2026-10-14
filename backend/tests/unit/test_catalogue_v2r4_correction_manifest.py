"""Bounded V2/R4 correction manifest and publication-safety contract."""

import json
from pathlib import Path
from uuid import UUID

from scale_model_collection.catalogue_illustration_r4 import R4CandidateQaInput
from scale_model_collection.catalogue_illustration_visual_standard import (
    BACKGROUND_HEX,
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    PASSENGER_CAR_HEIGHT_TARGET,
    PASSENGER_CAR_WIDTH_TARGET,
)
from scale_model_collection.catalogue_media import PUBLIC_MEDIA_POLICY_VERSION

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/catalogue-v2r4-correction-v1.json"


def load_manifest() -> dict[str, object]:
    return json.loads(MANIFEST.read_bytes())


def test_corrected_contract_and_generation_budget_are_bounded() -> None:
    manifest = load_manifest()

    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert manifest["corrected_contract"] == {
        "canvas": f"{CANVAS_WIDTH}x{CANVAS_HEIGHT}",
        "background": BACKGROUND_HEX,
        "passenger_width": (
            f"{PASSENGER_CAR_WIDTH_TARGET[0] * 100:.0f}-"
            f"{PASSENGER_CAR_WIDTH_TARGET[1] * 100:.0f}% advisory"
        ),
        "passenger_height": (
            f"{PASSENGER_CAR_HEIGHT_TARGET[0] * 100:.0f}-"
            f"{PASSENGER_CAR_HEIGHT_TARGET[1] * 100:.0f}% natural and advisory"
        ),
        "small_background_rgb_variation_allowed": True,
    }
    assert manifest["generation_budget"] == {
        "maximum": 8,
        "used": 6,
        "automatic_retries": 0,
    }


def test_candidate_set_is_traceable_pending_review_and_non_public() -> None:
    manifest = load_manifest()
    candidates = manifest["candidates"]
    assert isinstance(candidates, list)
    by_article = {candidate["article"]: candidate for candidate in candidates}

    assert set(by_article) == {"A3", "A4", "A5", "A6", "A12", "A13", "A19"}
    assert manifest["recalculated_classification"]["retained_no_action"] == [
        "A2",
        "A8",
        "A14",
        "A17",
        "A23",
        "A26",
    ]
    assert all(candidate["owner_review_status"] == "pending" for candidate in candidates)
    assert all(candidate["public_eligible"] is False for candidate in candidates)
    assert all(candidate["local_media_id"] for candidate in candidates)
    assert len({UUID(candidate["local_media_id"]) for candidate in candidates}) == 7
    assert len({candidate["staged_candidate"]["sha256"] for candidate in candidates}) == 7

    request_numbers: set[int] = set()
    for candidate in candidates:
        assessment = R4CandidateQaInput.model_validate(candidate["assessment"])
        provenance = assessment.generation_provenance
        assert provenance is not None
        if candidate["article"] == "A13":
            assert provenance.method == "technical_normalization"
            assert provenance.prompt is None
            assert provenance.generation_request_number is None
        else:
            assert provenance.method == "built_in_image_edit"
            assert provenance.generation_request_number is not None
            request_numbers.add(provenance.generation_request_number)
            assert provenance.prompt is not None
    assert request_numbers == {1, 2, 3, 4, 5, 6}


def test_saratov_body_and_headlamp_identities_stay_split() -> None:
    manifest = load_manifest()
    candidates = manifest["candidates"]
    assert isinstance(candidates, list)
    keys = {
        candidate["article"]: candidate["prototype_key"]
        for candidate in candidates
        if candidate["article"] in {"A3", "A4", "A5", "A6"}
    }

    assert len(set(keys.values())) == 4
    assert keys["A3"] != keys["A4"]
    assert keys["A5"] != keys["A6"]
