"""Deterministic P3.6B factory policy and curated planning coverage."""

from pathlib import Path

import pytest

from scale_model_collection.catalogue_illustration_factory import (
    FactoryError,
    assistant_approval_blockers,
    clean_credit,
    load_factory,
    resolve_target,
    validate_correction_instructions,
    validate_reference_licence,
    validate_reference_url,
    workload_readiness_bucket,
)
from scale_model_collection.catalogue_illustration_research import (
    RESEARCH_DOSSIER_KEY,
    GenerationGateResult,
    IllustrationGenerationMode,
)
from scale_model_collection.catalogue_illustration_resolution import resolve_source_title
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    RightsDeclaration,
    validate_rights,
)
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationJob,
    CatalogueIllustrationStatus,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/illustration-factory-v1.json"


def test_production_manifest_reuses_the_complete_closed_r1_vehicle_set() -> None:
    manifest, paths = load_factory(REPOSITORY, MANIFEST)

    assert len(manifest.targets) == 30
    assert paths.baseline_state.name == "poc-state.json"
    assert paths.revision_state.name == "r1-state.json"
    assert {row.granularity for row in manifest.targets} == {
        "exact_modification",
        "base_vehicle",
        "vehicle_family",
    }


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("ВАЗ-2101 милиция", "vaz-2101"),
        ("ГАЗ-24-02 Волга Аэрофлот", "gaz-24-02"),
        ("ГАЗ-24 Волга", "gaz-24"),
        ("УАЗ-452 санитарный", "uaz-452"),
        ("Unknown catalogue release", None),
    ],
)
def test_curated_rules_group_releases_without_merging_items(
    name: str, expected: str | None
) -> None:
    manifest, _paths = load_factory(REPOSITORY, MANIFEST)

    assert resolve_target(name, None, manifest.targets) == expected


def test_reference_rights_allowlist_keeps_cc_by_attribution_and_rejects_sharealike() -> None:
    validate_reference_licence(
        "cc-by", "Example creator / CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"
    )
    validate_reference_licence("cc0", None, "https://creativecommons.org/publicdomain/zero/1.0/")

    with pytest.raises(FactoryError):
        validate_reference_licence("cc-by", None)
    with pytest.raises(FactoryError):
        validate_reference_licence("cc-by-sa", "Example creator")


def test_collectors_cannot_declare_an_upload_as_internally_generated() -> None:
    with pytest.raises(CatalogueMediaError):
        validate_rights(RightsDeclaration(rights_basis="generated", confirmed=True))


def test_commons_creator_template_css_is_not_persisted_as_credit() -> None:
    leaked = ".mw-parser-output .creator{color:inherit}} Artyom Svetlov (1986–)"

    assert clean_credit(leaked, fallback="source page", maximum_length=500) == (
        "Artyom Svetlov (1986–)"
    )
    assert clean_credit("x" * 501, fallback="source page", maximum_length=500) == "source page"


def test_reference_urls_require_an_approved_https_host() -> None:
    assert validate_reference_url("https://commons.wikimedia.org/wiki/File:Example.jpg")

    with pytest.raises(FactoryError):
        validate_reference_url("http://commons.wikimedia.org/wiki/File:Example.jpg")
    with pytest.raises(FactoryError):
        validate_reference_url("https://example.test/reference.jpg")


@pytest.mark.parametrize(
    ("source_key", "name", "canonical", "reason"),
    [
        (
            "deagostini.autolegends-ussr",
            'GAZ-31029 "Volga" (1992-1997)',
            'GAZ-31029 "Volga"',
            None,
        ),
        (
            "nash-avtoprom.catalogue",
            "БелАЗ-540А карьерный самосвал - красный/жёлтый",
            "БелАЗ-540А карьерный самосвал",
            None,
        ),
        (
            "nash-avtoprom.catalogue",
            "Самосвал 503А (1975)",
            "Самосвал 503А",
            "ambiguous_chassis_or_body_designation",
        ),
        (
            "nash-avtoprom.catalogue",
            "п/прицеп 9380 (1986)",
            "п/прицеп 9380",
            "ambiguous_chassis_or_body_designation",
        ),
    ],
)
def test_source_aware_resolution_preserves_identity_and_classifies_ambiguity(
    source_key: str, name: str, canonical: str, reason: str | None
) -> None:
    result = resolve_source_title(source_key=source_key, name=name)

    assert result.canonical_name == canonical
    assert result.unresolved_reason == reason
    assert (result.prototype_key is None) == (reason is not None)


def test_source_aware_keys_group_latin_and_cyrillic_maker_spellings() -> None:
    latin = resolve_source_title(
        source_key="deagostini.autolegends-ussr", name="GAZ-3302 (1995-1998)"
    )
    cyrillic = resolve_source_title(source_key="nash-avtoprom.catalogue", name="ГАЗ-3302 - белый")

    assert latin.prototype_key == cyrillic.prototype_key
    assert latin.granularity == cyrillic.granularity == "exact_modification"


def test_source_aware_keys_do_not_duplicate_gaz_model_family_nickname() -> None:
    plain = resolve_source_title(source_key="deagostini.autolegends-ussr", name="GAZ-21")
    named = resolve_source_title(source_key="deagostini.autolegends-ussr", name='GAZ-21 "Volga"')
    m21 = resolve_source_title(source_key="deagostini.autolegends-ussr", name='GAZ-M21 "Volga"')
    short_m21 = resolve_source_title(source_key="deagostini.autolegends-ussr", name='M-21 "Volga"')
    rally = resolve_source_title(
        source_key="deagostini.autolegends-ussr", name='GAZ-21 "Volga" Rally'
    )

    assert (
        plain.prototype_key == named.prototype_key == m21.prototype_key == short_m21.prototype_key
    )
    assert rally.prototype_key != plain.prototype_key


def test_source_aware_resolution_does_not_use_article_or_miniature_manufacturer() -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue", name="Модель 21И - светло-зелёный"
    )

    assert result.prototype_key is None
    assert result.unresolved_reason == "ambiguous_chassis_or_body_designation"


@pytest.mark.parametrize(
    ("source_record_key", "name", "canonical"),
    [
        ("article:H2830", "500 бортовой, светло-зеленый", "МАЗ-500 бортовой"),
        ("article:500A.01", "500А бортовой - голубой/серый", "МАЗ-500А бортовой"),
        ("article:H2841", "500А бортовой Автоэкспорт", "МАЗ-500А бортовой Автоэкспорт"),
        ("article:H7571", "503А самосвал - голубой/зелёный", "МАЗ-503А самосвал"),
        ("article:H7560", "503Б самосвал - горчично-жёлтый", "МАЗ-503Б самосвал"),
    ],
)
def test_verified_source_release_indices_resolve_identity_review_items(
    source_record_key: str, name: str, canonical: str
) -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue",
        source_record_key=source_record_key,
        name=name,
    )

    assert result.canonical_name == canonical
    assert result.identity_confidence == "high"
    assert result.granularity == "exact_modification"
    assert result.unresolved_reason is None
    assert result.parser == "source-release-index-v1:nash-avtoprom.catalogue"


def test_unverified_article_never_infers_a_maker_from_the_release_name() -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue",
        source_record_key="article:H9999",
        name="500 бортовой, светло-зеленый",
    )

    assert result.prototype_key is None
    assert result.unresolved_reason == "source_title_lacks_explicit_manufacturer_or_model"


def test_retry_requires_targeted_evidence_directed_correction() -> None:
    with pytest.raises(FactoryError, match="requires evidence-directed"):
        validate_correction_instructions([], attempt_number=2)
    with pytest.raises(FactoryError, match="generic correction"):
        validate_correction_instructions(["Make the car more accurate."], attempt_number=2)

    assert validate_correction_instructions(
        [
            "The verified prototype has four round headlights and the earlier horizontal grille. "
            "Preserve the body geometry and correct only the front fascia."
        ],
        attempt_number=2,
    ) == [
        "The verified prototype has four round headlights and the earlier horizontal grille. "
        "Preserve the body geometry and correct only the front fascia."
    ]


@pytest.mark.parametrize(
    ("allowed", "mode", "reasons", "dossier_present", "expected"),
    [
        (
            True,
            IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING,
            [],
            True,
            "licensed_visual_conditioning_ready",
        ),
        (
            True,
            IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY,
            [],
            True,
            "research_grounded_text_only_ready",
        ),
        (False, None, ["prototype_research_required"], False, "needs_factual_dossier"),
        (False, None, ["variant_conflict_unresolved"], True, "genuinely_blocked"),
    ],
)
def test_workload_readiness_distinguishes_generation_modes_and_blockers(
    allowed: bool,
    mode: IllustrationGenerationMode | None,
    reasons: list[str],
    dossier_present: bool,
    expected: str,
) -> None:
    gate = GenerationGateResult(
        allowed=allowed,
        reasons=reasons,
        missing_geometry=[],
        missing_fact_fields=[],
        generation_input_count=1 if mode == "licensed_visual_conditioning" else 0,
        verification_source_count=1,
        generation_mode=mode,
    )

    assert workload_readiness_bucket(gate, dossier_present=dossier_present) == expected


def _delegated_review_fixture() -> tuple[CatalogueIllustrationJob, CatalogueIllustrationAttempt]:
    dossier = {
        "dossier_version": "prototype-research-v1",
        "prototype_key": "vaz-2101",
        "generation_input_views": ["front_left_three_quarter"],
        "target_geometry_requirements": ["front", "left_side"],
        "verified_geometry": ["front", "left_side"],
        "verification_sources": [],
        "facts": {
            "body": "sedan",
            "front_lamps": "two round",
            "grille": "narrow horizontal grille",
            "bumper": "slim chrome bumper",
            "indicators": "small rectangular indicators",
            "windows": "four-door glazing",
            "wheel_body_proportions": "compact three-box body",
            "canonical_view": "front-left three-quarter",
            "identity_notes": "Resolved exact production variant",
        },
        "variant_conflicts": [],
        "unknown_visible_characteristics": [],
        "research_complete": True,
        "owner_review_required": False,
    }
    job = CatalogueIllustrationJob(
        prototype_key="vaz-2101",
        identity_confidence="exact",
        status=CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
        search_plan_json={RESEARCH_DOSSIER_KEY: dossier},
        generation_packet_json={"generation_mode": "licensed_visual_conditioning"},
        discovery_diagnostics_json={},
        batch_qa_json={},
    )
    attempt = CatalogueIllustrationAttempt(
        attempt_number=1,
        qa_recommendation="pass",
        candidate_qa_json={
            "recommendation": "pass",
            "categories": [{"category": "technical", "result": "pass"}],
            "r4": {
                "binding_consistent": True,
                "front_fascia_correct": True,
                "headlight_arrangement_correct": True,
                "orientation": {"classification": "canonical"},
            },
        },
    )
    return job, attempt


def test_assistant_campaign_approval_accepts_only_fully_verified_high_confidence_candidate() -> (
    None
):
    job, attempt = _delegated_review_fixture()

    assert (
        assistant_approval_blockers(
            job=job,
            attempt=attempt,
            selected_generation_inputs=1,
            attempt_count=1,
            confidence="high",
        )
        == []
    )


def test_assistant_campaign_approval_accepts_audited_retry_exhaustion_recovery() -> None:
    job, attempt = _delegated_review_fixture()
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_RECOVERY1"
    attempt.candidate_qa_json["retry_exhaustion_recovery"] = {
        "reason": "Research resolved the repeated body-topology failure.",
        "normal_attempt_bound": 3,
        "preserved_prior_attempts": 3,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=4,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" not in blockers


def test_assistant_campaign_approval_rejects_unaudited_over_bound_attempt() -> None:
    job, attempt = _delegated_review_fixture()

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=4,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" in blockers


def test_assistant_campaign_approval_accepts_reviewed_r4_over_bound_replacement() -> None:
    job, attempt = _delegated_review_fixture()
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=5,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" not in blockers


def test_assistant_campaign_approval_accepts_audited_immutable_legacy_research() -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json.pop(RESEARCH_DOSSIER_KEY)
    dossier["verification_sources"] = [
        {
            "role": "visual_verification_only",
            "url": "https://example.com/verified-vaz-2101",
            "title": "Verified VAZ-2101 reference",
            "verified_characteristics": ["front fascia", "four-door body"],
        }
    ]
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"
    r4["immutable_legacy_research"] = {
        "recovery_version": "immutable-legacy-research-v1",
        "recovery_reason": "The generated legacy record cannot accept a dossier in place.",
        "source_release_context": "The source release names the exact production modification.",
        "preserved_prior_attempts": 4,
        "dossier": dossier,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=0,
        attempt_count=5,
        confidence="high",
    )

    assert blockers == []


def test_assistant_campaign_approval_rejects_incomplete_immutable_legacy_research() -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json.pop(RESEARCH_DOSSIER_KEY)
    dossier["unknown_visible_characteristics"] = ["front_fascia"]
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"
    r4["immutable_legacy_research"] = {
        "recovery_version": "immutable-legacy-research-v1",
        "recovery_reason": "The generated legacy record cannot accept a dossier in place.",
        "source_release_context": "The source release names the exact production modification.",
        "preserved_prior_attempts": 4,
        "dossier": dossier,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=0,
        attempt_count=5,
        confidence="high",
    )

    assert "visible_characteristics_unresolved" in blockers


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("identity", "prototype_identity_unresolved"),
        ("geometry", "target_geometry_unresolved"),
        ("variant", "variant_conflict_unresolved"),
        ("owner", "explicit_owner_review_required"),
        ("qa", "candidate_technical_or_factual_qa_not_passed"),
    ],
)
def test_assistant_campaign_approval_fails_closed_for_ambiguous_or_failed_cases(
    mutation: str, expected: str
) -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json[RESEARCH_DOSSIER_KEY]
    assert isinstance(dossier, dict)
    if mutation == "identity":
        job.identity_confidence = "review_required"
    elif mutation == "geometry":
        dossier["verified_geometry"] = ["left_side"]
    elif mutation == "variant":
        dossier["variant_conflicts"] = [
            {"description": "Early or facelift fascia", "status": "unresolved"}
        ]
    elif mutation == "owner":
        dossier["owner_review_required"] = True
    else:
        attempt.candidate_qa_json["recommendation"] = "fail"

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=1,
        confidence="high",
    )

    assert expected in blockers
