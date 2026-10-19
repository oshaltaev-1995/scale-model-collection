"""Focused P3.6B-R4 visual-contract and naming regression coverage."""

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageOps
from pydantic import ValidationError

from scale_model_collection.catalogue_illustration_factory import _is_horizontal_raster_mirror
from scale_model_collection.catalogue_illustration_r4 import (
    ImmutableLegacyResearchRecovery,
    OrientationAssessment,
    R4CandidateQaInput,
    ReplacementGenerationProvenance,
    r4_generation_packet,
    r4_qa_payload,
)
from scale_model_collection.catalogue_prototype_display import prototype_display_labels


def test_russian_maker_labels_are_localized_without_rewriting_identity() -> None:
    assert prototype_display_labels("VAZ-2101", []) == {"ru": "ВАЗ-2101", "en": "VAZ-2101"}
    assert prototype_display_labels("GAZ-24", []) == {"ru": "ГАЗ-24", "en": "GAZ-24"}
    assert prototype_display_labels("UAZ Profi", []) == {"ru": "УАЗ Profi", "en": "UAZ Profi"}
    assert prototype_display_labels("IZH-21251", []) == {"ru": "ИЖ-21251", "en": "IZH-21251"}
    assert prototype_display_labels("NAMI-013", []) == {"ru": "НАМИ-013", "en": "NAMI-013"}
    assert prototype_display_labels("Russo-Balt C24/35", []) == {
        "ru": "Руссо-Балт C24/35",
        "en": "Russo-Balt C24/35",
    }
    assert prototype_display_labels("ЕрАЗ-762Б", ["ErAZ-762B"]) == {
        "ru": "ЕрАЗ-762Б",
        "en": "ErAZ-762B",
    }


def test_foreign_latin_standard_identity_is_unchanged_in_both_locales() -> None:
    assert prototype_display_labels("ARO 240", []) == {"ru": "ARO 240", "en": "ARO 240"}
    assert prototype_display_labels("Dacia 1300", []) == {
        "ru": "Dacia 1300",
        "en": "Dacia 1300",
    }
    assert prototype_display_labels("FSO Warszawa", []) == {
        "ru": "FSO Warszawa",
        "en": "FSO Warszawa",
    }


def test_orientation_contract_is_explicit_and_rejects_a_reverse_claim() -> None:
    with pytest.raises(ValidationError):
        OrientationAssessment(
            classification="canonical",
            nose_direction="right",
            visible_side="passenger",
            viewpoint_compliant=True,
            framing_compliant=True,
        )
    packet = r4_generation_packet(
        prototype_key="vaz-2101",
        canonical_name="VAZ-2101",
        packet={"aliases": ["ВАЗ-2101"]},
    )
    assert packet["prototype_key"] == "vaz-2101"
    assert packet["display_names"] == {"ru": "ВАЗ-2101", "en": "VAZ-2101"}
    assert packet["orientation_contract"] == {
        "view": "three-quarter, driver side visible",
        "nose_canvas_side": "left",
        "rear_canvas_side": "right",
        "visible_vehicle_side": "driver",
        "camera_height": "approximately headlamp height",
        "complete_vehicle_visible": True,
        "horizontal_raster_mirroring_allowed": False,
    }


def test_immutable_legacy_research_requires_a_complete_typed_dossier() -> None:
    with pytest.raises(ValidationError):
        ImmutableLegacyResearchRecovery.model_validate(
            {
                "recovery_reason": "Legacy job evidence is immutable.",
                "source_release_context": "Exact source release identity was verified.",
                "preserved_prior_attempts": 1,
                "dossier": {"dossier_version": "prototype-research-v1"},
            }
        )


def test_finished_raster_horizontal_flip_is_detected(tmp_path: Path) -> None:
    source = Image.new("RGB", (64, 48), "ivory")
    ImageDraw.Draw(source).rectangle((4, 8, 21, 38), fill="navy")
    source_bytes = BytesIO()
    source.save(source_bytes, format="PNG")
    mirrored_path = tmp_path / "mirrored.png"
    ImageOps.mirror(source).save(mirrored_path)
    assert _is_horizontal_raster_mirror(mirrored_path, source_bytes.getvalue()) is True

    regenerated = ImageOps.mirror(source)
    ImageDraw.Draw(regenerated).ellipse((30, 10, 35, 15), fill="red")
    regenerated_path = tmp_path / "regenerated.png"
    regenerated.save(regenerated_path)
    assert _is_horizontal_raster_mirror(regenerated_path, source_bytes.getvalue()) is False


def test_replacement_provenance_distinguishes_generation_from_normalization() -> None:
    shared = {
        "source_sha256": "a" * 64,
        "inputs": [
            {
                "role": "previous_candidate",
                "path": "artifact://candidate.png",
                "sha256": "b" * 64,
                "rights_basis": "project-owned generated asset",
            }
        ],
    }
    generated = ReplacementGenerationProvenance.model_validate(
        {
            **shared,
            "method": "built_in_image_edit",
            "prompt": "Create a bounded corrected candidate.",
            "generation_request_number": 1,
        }
    )
    assert generated.generation_request_number == 1

    normalized = ReplacementGenerationProvenance.model_validate(
        {
            **shared,
            "method": "technical_normalization",
            "normalization_steps": ["uniform scale to 90 percent", "centre on canonical canvas"],
        }
    )
    assert normalized.prompt is None

    with pytest.raises(ValidationError):
        ReplacementGenerationProvenance.model_validate({**shared, "method": "built_in_image_edit"})


def test_reverse_orientation_and_cross_target_binding_fail_structured_r4_qa() -> None:
    assessment = R4CandidateQaInput.model_validate(
        {
            "semantic": {
                "overall_vehicle_identity": 98,
                "body_type": 98,
                "door_count": 98,
                "body_proportions": 98,
                "wheelbase_impression": 98,
                "window_geometry": 98,
                "roofline": 98,
                "bonnet_and_boot": 98,
                "grille": 98,
                "headlights": 98,
                "taillights": 98,
                "wheels_and_hubcaps": 98,
                "obvious_artifacts": 98,
                "registration_plates": 100,
                "random_text": 100,
                "watermarks": 100,
                "problems": [],
                "confidence": "high",
            },
            "correction_kind": "binding_mismatch",
            "correction_reason": "Candidate was bound to the wrong target",
            "supersedes_media_id": "a3a0b33b-207f-45fe-b8d2-f13f1c12d1e2",
            "orientation": {
                "classification": "reverse",
                "nose_direction": "right",
                "visible_side": "passenger",
                "viewpoint_compliant": True,
                "framing_compliant": True,
            },
            "bindings": {
                "candidate_prototype_key": "uaz-profi",
                "reference_prototype_key": "ural-375d",
                "media_prototype_key": "uaz-profi",
            },
            "front_fascia_correct": True,
            "headlight_arrangement_correct": True,
            "generation_provenance": {
                "method": "built_in_image_edit",
                "prompt": "Create the corrected candidate.",
                "generation_request_number": 1,
                "source_sha256": "a" * 64,
                "inputs": [
                    {
                        "role": "previous_candidate",
                        "path": "artifact://candidate.png",
                        "sha256": "b" * 64,
                        "rights_basis": "project-owned generated asset",
                    }
                ],
            },
        }
    )
    qa = r4_qa_payload(
        prototype_key="uaz-profi",
        assessment=assessment,
        base_qa={"recommendation": "pass", "detected_problems": [], "total_score": 95},
    )
    assert qa["recommendation"] == "fail"
    assert qa["r4"]["binding_consistent"] is False
    assert (
        "candidate does not meet the canonical nose-left orientation contract"
        in qa["detected_problems"]
    )
    assert (
        "candidate/reference/media prototype keys do not match the target"
        in qa["detected_problems"]
    )
    assert qa["r4"]["generation_provenance"]["generation_request_number"] == 1
