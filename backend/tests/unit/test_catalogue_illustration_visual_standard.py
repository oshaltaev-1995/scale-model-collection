"""Canonical visual-standard prompt, raster and audit regression coverage."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

from scale_model_collection.catalogue_illustration_poc import (
    SemanticQaInput,
    evaluate_candidate,
)
from scale_model_collection.catalogue_illustration_visual_standard import (
    BACKGROUND_RGB,
    VISUAL_STANDARD_CHECKSUM,
    VISUAL_STANDARD_VERSION,
    ManualVisualStandardAssessment,
    apply_generation_instruction_block,
    canonical_output_specification,
    canonical_style_anchor,
    generation_instruction_block,
    inspect_visual_standard_raster,
)

REPOSITORY = Path(__file__).parents[3]
STYLE_AUDIT = REPOSITORY / "reference/catalogue/catalogue-illustration-style-audit-v1.json"


def _manual_review() -> ManualVisualStandardAssessment:
    return ManualVisualStandardAssessment(
        orientation="compliant",
        camera_at_headlamp_height=True,
        complete_vehicle_visible=True,
        balanced_framing=True,
        restrained_catalogue_lighting=True,
        uniform_studio_background=True,
        calibrated_against_late_v2_r4=True,
    )


def _semantic() -> SemanticQaInput:
    return SemanticQaInput(
        overall_vehicle_identity=95,
        body_type=95,
        door_count=95,
        body_proportions=95,
        wheelbase_impression=95,
        window_geometry=95,
        roofline=95,
        bonnet_and_boot=95,
        grille=95,
        headlights=95,
        taillights=95,
        wheels_and_hubcaps=95,
        obvious_artifacts=95,
        registration_plates=100,
        random_text=100,
        watermarks=100,
        confidence="high",
        visual_standard=_manual_review(),
    )


def test_generation_block_is_versioned_exact_and_idempotent() -> None:
    block = generation_instruction_block()

    assert VISUAL_STANDARD_VERSION in block
    assert "1536×1024 pixels exactly" in block
    assert "nose on canvas left" in block
    assert "never mirror a finished raster" in block
    assert "no gradient" in block
    assert "approximately 69% canvas width and 56% canvas height" in block
    assert VISUAL_STANDARD_CHECKSUM in block
    assert apply_generation_instruction_block("Subject: test").count(VISUAL_STANDARD_VERSION) == 1
    assert apply_generation_instruction_block(block) == block
    assert canonical_output_specification()["visual_standard"] == VISUAL_STANDARD_VERSION
    assert canonical_output_specification()["visual_standard_checksum"] == VISUAL_STANDARD_CHECKSUM
    assert canonical_style_anchor()["background"].startswith("uniform warm museum ivory")


def test_exact_canonical_raster_passes_reliable_checks(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    image = Image.new("RGB", (1536, 1024), BACKGROUND_RGB)
    ImageDraw.Draw(image).rectangle((223, 200, 1313, 774), fill="navy")
    image.save(candidate)

    result = inspect_visual_standard_raster(candidate)

    assert result.exact_canvas is True
    assert result.background_compliant is True
    assert result.passenger_car_target == "pass"
    assert result.clipping == "pass"


def test_naturally_low_sedan_and_minor_ivory_variation_pass(tmp_path: Path) -> None:
    candidate = tmp_path / "low-sedan.png"
    image = Image.new("RGB", (1536, 1024), (242, 235, 215))
    ImageDraw.Draw(image).rectangle((223, 215, 1313, 789), fill="navy")
    image.save(candidate)

    result = inspect_visual_standard_raster(candidate)

    assert result.background_compliant is True
    assert result.subject_width_ratio == 0.7188
    assert result.subject_height_ratio == 0.5703
    assert result.passenger_car_target == "pass"


def test_wrong_canvas_and_transparency_fail_closed(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    Image.new("RGBA", (1024, 1024), (*BACKGROUND_RGB, 0)).save(candidate)

    result = inspect_visual_standard_raster(candidate)

    assert result.exact_canvas is False
    assert result.opaque_canvas is False
    assert result.background_compliant is False
    assert any("exactly 1536×1024" in problem for problem in result.problems)


def test_factory_enforcement_requires_manual_visual_review(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    image = Image.new("RGB", (1536, 1024), BACKGROUND_RGB)
    ImageDraw.Draw(image).rectangle((223, 200, 1313, 774), fill="navy")
    image.save(candidate)
    semantic = _semantic().model_copy(update={"visual_standard": None})

    result = evaluate_candidate(
        vehicle_key="fixture",
        candidate_path=candidate,
        semantic=semantic,
        enforce_visual_standard=True,
    )

    assert result.recommendation == "review"
    assert "canonical visual-standard review must be recorded" in result.detected_problems


def test_factory_enforcement_passes_complete_recorded_contract(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    image = Image.new("RGB", (1536, 1024), BACKGROUND_RGB)
    ImageDraw.Draw(image).rectangle((223, 200, 1313, 774), fill="navy")
    image.save(candidate)

    result = evaluate_candidate(
        vehicle_key="fixture",
        candidate_path=candidate,
        semantic=_semantic(),
        enforce_visual_standard=True,
    )

    assert result.recommendation == "pass"
    categories = {category.category: category.result for category in result.categories}
    assert categories["canonical_canvas"] == "pass"
    assert categories["canonical_background"] == "pass"
    assert categories["canonical_visual_review"] == "pass"


def test_factory_enforcement_rejects_reverse_orientation(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    image = Image.new("RGB", (1536, 1024), BACKGROUND_RGB)
    ImageDraw.Draw(image).rectangle((125, 150, 1410, 880), fill="navy")
    image.save(candidate)
    reversed_review = _manual_review().model_copy(update={"orientation": "noncompliant"})
    semantic = _semantic().model_copy(update={"visual_standard": reversed_review})

    result = evaluate_candidate(
        vehicle_key="fixture",
        candidate_path=candidate,
        semantic=semantic,
        enforce_visual_standard=True,
    )

    assert result.recommendation == "fail"
    categories = {category.category: category.result for category in result.categories}
    assert categories["canonical_visual_review"] == "fail"


def test_recent_candidate_style_audit_is_bounded_and_checksum_bound() -> None:
    audit = json.loads(STYLE_AUDIT.read_text(encoding="utf-8"))
    candidates = audit["candidates"]

    assert audit["visual_standard_version"] == "catalogue-illustration-visual-standard-v1"
    assert {candidate["article"] for candidate in candidates} == {
        "A2",
        "A3",
        "A4",
        "A5",
        "A6",
        "A8",
        "A12",
        "A13",
        "A14",
        "A17",
        "A19",
        "A23",
        "A26",
    }
    assert all(len(candidate["sha256"]) == 64 for candidate in candidates)
    assert all(
        candidate["style_classification"]
        in {"STYLE_PASS", "TECHNICAL_NORMALIZATION_POSSIBLE", "STYLE_REGEN_REQUIRED"}
        for candidate in candidates
    )
    assert all(
        candidate["evidence_classification"] == "HISTORICAL_REVIEW_REQUIRED"
        for candidate in candidates
    )
    pickup = next(candidate for candidate in candidates if candidate["article"] == "A19")
    assert pickup["orientation"] == "noncompliant"
