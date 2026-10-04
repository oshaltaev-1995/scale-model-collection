"""MVP factual-research and source-role gates for prototype illustrations."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from scale_model_collection.catalogue_illustration_research import (
    IllustrationGenerationMode,
    IllustrationSourceRole,
    PrototypeResearchDossier,
    build_text_only_generation_packet,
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
    assert result.generation_mode == IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING
    assert result.missing_geometry == []
    assert result.verification_source_count == 1


def test_complete_research_can_use_text_only_generation_without_image_input() -> None:
    research = dossier(
        facts={
            "body": "station wagon",
            "production_era": "1970s early-series",
            "front_lamps": "two round",
            "grille": "early horizontal chrome",
            "bumper": "slim chrome bumper with overriders",
            "indicators": "small rectangular front indicators",
            "rear_lamps": "vertical",
            "roofline": "long wagon roof",
            "windows": "four side doors with long rear quarter glazing",
            "wheel_body_proportions": "compact 14-inch wheels beneath a long estate body",
            "canonical_view": "front-left three-quarter",
            "identity_notes": "early fascia; not the later facelift",
        }
    )

    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=research,
        selected_generation_inputs=0,
    )

    assert result.allowed is True
    assert result.generation_mode == IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY
    assert result.missing_fact_fields == []

    packet = build_text_only_generation_packet(
        prototype_key="gaz-24-02",
        canonical_name="ГАЗ-24-02 Волга",
        target_granularity="exact_modification",
        dossier=research,
    )
    assert packet["visual_conditioning_used"] is False
    assert packet["selected_references"] == []
    assert "https://example.org" not in str(packet["prompt"])
    assert packet["verification_provenance"]


def test_text_only_generation_blocks_when_visible_fact_record_is_incomplete() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(),
        selected_generation_inputs=0,
    )

    assert result.allowed is False
    assert "text_only_fact_record_incomplete" in result.reasons
    assert result.missing_fact_fields == [
        "bumper",
        "indicators",
        "roofline",
        "wheel_body_proportions",
        "windows",
    ]


def test_text_only_generation_requires_reproducible_verification_metadata() -> None:
    research = dossier(
        verification_sources=[],
        facts={
            "body": "station wagon",
            "front_lamps": "two round",
            "grille": "early horizontal chrome",
            "bumper": "slim chrome bumper with overriders",
            "indicators": "small rectangular front indicators",
            "roofline": "long wagon roof",
            "windows": "four side doors with long rear quarter glazing",
            "wheel_body_proportions": "compact wheels beneath a long estate body",
            "canonical_view": "front-left three-quarter",
            "identity_notes": "early fascia; not the later facelift",
        },
    )

    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=research,
        selected_generation_inputs=0,
    )

    assert result.allowed is False
    assert "visual_verification_source_required" in result.reasons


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


def test_specific_catalogue_release_requires_exact_release_anchor() -> None:
    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=dossier(),
        selected_generation_inputs=1,
        source_release_required=True,
    )

    assert result.allowed is False
    assert "source_release_anchor_required" in result.reasons


def test_source_release_anchor_is_visual_metadata_and_geometry_outranks_family_guess() -> None:
    research = dossier(
        source_release={
            "publisher": "Наш Автопром",
            "series": "Каталог НAП",
            "article_number": "Н908",
            "exact_release_title": "ЗИС-5 водомаслозаправщик (ВМЗ)",
            "catalogue_url": "https://example.org/catalogue/h908",
            "release_image_url": "https://example.org/catalogue/h908/photo.jpg",
            "visible_configuration_facts": [
                "early ZIS-5 cab with curved front fenders",
                "tall enclosed rectangular VMZ service body",
                "roof fittings and rear ladder",
            ],
            "full_size_prototype_identity": "ЗИС-5 ВМЗ in the H908 enclosed-body configuration",
            "historical_corroboration_urls": ["https://example.org/archive/zis-5-vmz"],
        }
    )

    result = evaluate_generation_gate(
        prototype_key="gaz-24-02",
        identity_confidence="high",
        dossier=research,
        selected_generation_inputs=1,
        source_release_required=True,
    )
    packet = build_text_only_generation_packet(
        prototype_key="gaz-24-02",
        canonical_name="ЗИС-5 ВМЗ",
        target_granularity="exact_modification",
        dossier=research,
    )

    assert result.allowed is True
    assert "tall enclosed rectangular VMZ service body" in str(packet["prompt"])
    assert "https://example.org" not in str(packet["prompt"])
    assert (
        packet["conditioning_contract"]["source_release_pixels_are_visual_verification_only"]
        is True
    )


def test_source_release_anchor_needs_preserved_issue_or_article_identifier() -> None:
    with pytest.raises(ValidationError):
        dossier(
            source_release={
                "publisher": "Наш Автопром",
                "exact_release_title": "ЗИС-5 водомаслозаправщик (ВМЗ)",
                "catalogue_url": "https://example.org/catalogue/h908",
                "visible_configuration_facts": ["enclosed rectangular body"],
                "full_size_prototype_identity": "ЗИС-5 ВМЗ",
                "historical_corroboration_urls": ["https://example.org/archive/zis-5-vmz"],
            }
        )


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
        assert (result.generation_mode.value if result.generation_mode else None) == case[
            "expected_generation_mode"
        ]

    assert outcomes == {
        "common-well-documented": True,
        "text-only-common-no-input": True,
        "rare-soviet-magazine-assisted": True,
        "facelift-conflict": False,
    }
