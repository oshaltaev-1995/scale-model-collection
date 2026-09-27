"""MVP factual-research and source-role gates for prototype illustrations."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from scale_model_collection.catalogue_illustration_research import (
    IllustrationSourceRole,
    PrototypeResearchDossier,
    evaluate_generation_gate,
)

REPOSITORY = Path(__file__).parents[3]


def dossier(**changes: object) -> PrototypeResearchDossier:
    value: dict[str, object] = {
        "prototype_key": "gaz-24-02",
        "generation_input_views": ["rear_three_quarter"],
        "target_geometry_requirements": ["front", "left_side", "roofline"],
        "verified_geometry": ["front", "left_side", "roofline", "rear"],
        "verification_sources": [
            {
                "url": "https://example.org/archive/gaz-24-02-front",
                "title": "Archive front view",
                "verified_characteristics": [
                    "four round headlights",
                    "early horizontal grille",
                ],
            }
        ],
        "facts": {
            "body": "station wagon",
            "front_lamps": "four round",
            "grille": "early horizontal chrome",
            "rear_lamps": "vertical",
            "canonical_view": "front-left three-quarter",
            "identity_notes": "early fascia; not the later facelift",
        },
        "variant_conflicts": [],
        "research_complete": True,
        "owner_review_required": False,
    }
    value.update(changes)
    return PrototypeResearchDossier.model_validate(value)


def test_source_roles_keep_research_and_publication_separate() -> None:
    assert (
        IllustrationSourceRole.GENERATION_INPUT != IllustrationSourceRole.VISUAL_VERIFICATION_ONLY
    )
    assert IllustrationSourceRole.PUBLISHABLE_ASSET != IllustrationSourceRole.GENERATION_INPUT

    with pytest.raises(ValidationError):
        dossier(
            verification_sources=[
                {
                    "role": "generation_input",
                    "url": "https://example.org/reference",
                    "title": "Not licensed for conditioning",
                    "verified_characteristics": ["front fascia"],
                }
            ]
        )


def test_missing_target_geometry_blocks_generation_instead_of_being_invented() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(verified_geometry=["rear", "roofline"]),
        selected_generation_inputs=1,
    )

    assert result.allowed is False
    assert result.missing_geometry == ["front", "left_side"]
    assert "target_geometry_unresolved" in result.reasons


def test_incomplete_generation_packet_blocks_generation() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(),
        selected_generation_inputs=1,
        generation_packet_ready=False,
    )

    assert result.allowed is False
    assert "generation_packet_required" in result.reasons


def test_opposite_angle_generation_input_is_allowed_when_geometry_is_separately_verified() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(),
        selected_generation_inputs=1,
    )

    assert result.allowed is True
    assert result.missing_geometry == []
    assert result.verification_source_count == 1


def test_unresolved_facelift_conflict_requires_review() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(
            variant_conflicts=[
                {
                    "description": "References disagree on early versus facelift grille",
                    "status": "unresolved",
                }
            ]
        ),
        selected_generation_inputs=1,
    )

    assert result.allowed is False
    assert "variant_conflict_unresolved" in result.reasons


def test_owner_reference_review_is_an_explicit_gate() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(owner_review_required=True),
        selected_generation_inputs=1,
    )

    assert result.allowed is False
    assert "owner_reference_review_required" in result.reasons


def test_verification_source_must_be_public_metadata_not_a_local_archive() -> None:
    with pytest.raises(ValidationError):
        dossier(
            verification_sources=[
                {
                    "url": "https://127.0.0.1/scans/autolegends.pdf",
                    "title": "Local copied scan",
                    "verified_characteristics": ["front fascia"],
                }
            ]
        )


def test_difficult_canary_cases_prove_search_before_generation() -> None:
    manifest = json.loads(
        (REPOSITORY / "reference/catalogue/illustration-mvp-canary-v1.json").read_text(
            encoding="utf-8"
        )
    )

    outcomes: dict[str, bool] = {}
    for case in manifest["cases"]:
        research = PrototypeResearchDossier.model_validate(case["dossier"])
        result = evaluate_generation_gate(
            prototype_key=case["prototype_key"],
            identity_confidence="high",
            dossier=research,
            selected_generation_inputs=len(case["generation_input_sources"]),
        )
        outcomes[case["case"]] = result.allowed
        assert result.allowed is case["expected_generation_allowed"]

    assert outcomes == {
        "common-well-documented": True,
        "opposite-angle-input": True,
        "rare-soviet-magazine-assisted": True,
        "facelift-conflict": False,
    }
