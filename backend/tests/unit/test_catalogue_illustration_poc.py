from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError

from scale_model_collection.catalogue_illustration_poc import (
    ILLUSTRATION_TEMPLATE_VERSION,
    AttemptRecord,
    LicenceMetadata,
    PocManifest,
    ReferenceCandidate,
    SemanticQaInput,
    TargetGranularity,
    VehicleSpec,
    build_generation_packet,
    classify_licence,
    compute_metrics,
    correction_prompt,
    evaluate_candidate,
    load_manifest,
    load_or_initialize_run,
    normalize_identity,
    parse_commons_candidates,
    render_review_bundle,
    search_aliases,
    select_references,
    validate_remote_url,
    verify_openverse_candidate,
)

BACKEND_ROOT = Path(__file__).parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
MANIFEST_PATH = REPOSITORY_ROOT / "reference" / "catalogue" / "illustration-poc-v1.json"


def _vehicle() -> VehicleSpec:
    return load_manifest(MANIFEST_PATH).vehicles[20]


def _licence(identifier: str = "public-domain") -> LicenceMetadata:
    return LicenceMetadata(
        identifier=identifier,
        name="Public Domain" if identifier == "public-domain" else "CC BY 4.0",
        url=None
        if identifier == "public-domain"
        else "https://creativecommons.org/licenses/by/4.0/",
        author=None if identifier == "public-domain" else "Photographer",
        attribution_text=None if identifier == "public-domain" else "Photographer / CC BY 4.0",
        eligible=True,
    )


def _reference(**changes: object) -> ReferenceCandidate:
    values: dict[str, object] = {
        "source_system": "wikimedia_commons",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:GAZ-24.jpg",
        "original_file_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/GAZ-24.jpg",
        "canonical_entity_qid": "Q694866",
        "title": "GAZ-24 Volga front three-quarter.jpg",
        "description": "GAZ-24 Volga sedan",
        "creator": None,
        "licence": _licence(),
        "retrieved_at": datetime(2026, 9, 2, tzinfo=UTC),
        "width": 1800,
        "height": 1200,
        "mime_type": "image/jpeg",
        "raw_metadata": {},
        "matching_confidence": "high",
    }
    values.update(changes)
    return ReferenceCandidate.model_validate(values)


def test_manifest_is_exact_reviewed_thirty_vehicle_set() -> None:
    manifest = load_manifest(MANIFEST_PATH)
    requested = [vehicle.requested_name for vehicle in manifest.vehicles]

    assert len(requested) == 30
    assert len(set(requested)) == 30
    assert "Москвич-2140" in requested
    assert "Москвич Пикап" not in requested
    assert "Москвич-2335" not in requested


def test_manifest_rejects_missing_or_duplicate_selected_identity() -> None:
    payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    payload["vehicles"][-1] = payload["vehicles"][0]

    with pytest.raises(ValidationError):
        PocManifest.model_validate(payload)


def test_unicode_normalization_preserves_script_boundary() -> None:
    assert normalize_identity("  ВАЗ‑2121   НИВА ") == "ваз‐2121 нива"
    assert normalize_identity("VAZ-2121") != normalize_identity("ВАЗ-2121")


def test_alias_generation_is_deterministic_and_includes_latin_and_cyrillic() -> None:
    vehicle = load_manifest(MANIFEST_PATH).vehicles[13]

    first = search_aliases(vehicle)
    second = search_aliases(vehicle)

    assert first == second
    assert "ВАЗ-2121 Нива" in first
    assert "VAZ-2121" in first
    assert "Lada Niva" in first
    assert len(first) == len({normalize_identity(value) for value in first})


@pytest.mark.parametrize(
    ("identifier", "name", "eligible", "canonical"),
    [
        ("PD", "Public Domain", True, "public-domain"),
        ("CC0 1.0", "CC0 1.0", True, "cc0"),
        ("CC BY 4.0", "CC BY 4.0", True, "cc-by"),
        ("CC BY-SA 4.0", "CC BY-SA 4.0", False, "CC BY-SA 4.0"),
        ("CC BY-NC 4.0", "CC BY-NC 4.0", False, "CC BY-NC 4.0"),
        ("CC BY-ND 4.0", "CC BY-ND 4.0", False, "CC BY-ND 4.0"),
        (None, None, False, ""),
    ],
)
def test_licence_allowlist(
    identifier: str | None, name: str | None, eligible: bool, canonical: str
) -> None:
    licence = classify_licence(
        identifier=identifier,
        name=name,
        url="https://creativecommons.org/licenses/by/4.0/",
        author="Author",
        attribution_text="Author / licence",
        copyright_status=None,
    )

    assert licence.eligible is eligible
    assert licence.identifier == canonical


def test_cc_by_requires_complete_attribution() -> None:
    licence = classify_licence(
        identifier="CC BY 4.0",
        name="CC BY 4.0",
        url="https://creativecommons.org/licenses/by/4.0/",
        author=None,
        attribution_text=None,
        copyright_status="true",
    )

    assert not licence.eligible
    assert licence.exclusion_reason == "cc_by_attribution_incomplete"


@pytest.mark.parametrize(
    ("url", "purpose"),
    [
        ("http://commons.wikimedia.org/wiki/File:x.jpg", "reference_page"),
        ("https://attacker.test/x.jpg", "image"),
        ("https://user:pass@upload.wikimedia.org/x.jpg", "image"),
        ("https://commons.wikimedia.org:444/wiki/File:x.jpg", "reference_page"),
        ("https://commons.wikimedia.org/wiki/File:x.jpg#fragment", "reference_page"),
    ],
)
def test_source_host_restrictions(url: str, purpose: str) -> None:
    with pytest.raises(ValueError):
        validate_remote_url(url, purpose=purpose)  # type: ignore[arg-type]


def test_commons_metadata_parsing_preserves_primary_source_and_rights() -> None:
    payload = {
        "query": {
            "pages": {
                "1": {
                    "pageid": 1,
                    "title": "File:GAZ-24 Volga.jpg",
                    "imageinfo": [
                        {
                            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/GAZ-24.jpg",
                            "descriptionurl": "https://commons.wikimedia.org/wiki/File:GAZ-24_Volga.jpg",
                            "width": 1800,
                            "height": 1200,
                            "mime": "image/jpeg",
                            "mediatype": "BITMAP",
                            "sha1": "source-sha1",
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY 4.0"},
                                "License": {"value": "CC BY 4.0"},
                                "LicenseUrl": {
                                    "value": "https://creativecommons.org/licenses/by/4.0/"
                                },
                                "Artist": {"value": "<b>Example Author</b>"},
                                "Credit": {"value": "Example Author / CC BY 4.0"},
                                "ImageDescription": {"value": "GAZ-24 sedan"},
                            },
                        }
                    ],
                }
            }
        }
    }

    candidates = parse_commons_candidates(
        payload, qid="Q694866", retrieved_at=datetime(2026, 9, 2, tzinfo=UTC)
    )

    assert len(candidates) == 1
    assert candidates[0].licence.eligible
    assert candidates[0].creator == "Example Author"
    assert candidates[0].raw_metadata["imageinfo"]


def test_openverse_requires_verified_primary_source() -> None:
    candidate = _reference(
        source_system="openverse",
        source_page_url="https://example.test/photo/1",
    )

    result = verify_openverse_candidate(candidate)

    assert not result.licence.eligible
    assert result.exclusion_reason == "openverse_primary_source_not_verified"


def test_candidate_ranking_filters_models_drawings_and_small_files() -> None:
    vehicle = _vehicle()
    good = _reference()
    toy = _reference(title="GAZ-24 scale model.jpg")
    custom = _reference(title="GAZ-24 custom.jpg")
    small = _reference(title="GAZ-24 side.jpg", width=400, height=300)

    selected = select_references(vehicle, [small, toy, custom, good])

    assert [candidate.title for candidate in selected] == [good.title]


def test_generation_packet_is_structured_versioned_and_exact() -> None:
    packet = build_generation_packet(
        _vehicle(), [_reference()], provider="built-in", model="configured"
    )

    assert packet.generation_template_version == ILLUSTRATION_TEMPLATE_VERSION
    assert packet.target_granularity == TargetGranularity.EXACT_MODIFICATION
    assert packet.body_type == "four-door sedan"
    assert "no registration plate text" in packet.prompt
    assert packet.selected_references[0].licence.eligible


def test_family_fallback_is_explicit_for_ambiguous_family() -> None:
    vehicle = load_manifest(MANIFEST_PATH).vehicles[28]
    packet = build_generation_packet(
        vehicle, [_reference()], provider="built-in", model="configured"
    )

    assert packet.target_granularity == TargetGranularity.VEHICLE_FAMILY
    assert packet.known_ambiguity


def test_low_confidence_identity_cannot_generate() -> None:
    vehicle = _vehicle().model_copy(update={"resolution_confidence": "low"})

    with pytest.raises(ValueError, match="low-confidence"):
        build_generation_packet(vehicle, [_reference()], provider="built-in", model="configured")


def test_qa_structure_and_bounded_retry(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    Image.new("RGBA", (1024, 1024), (243, 234, 216, 255)).save(candidate)
    semantic = SemanticQaInput(
        overall_vehicle_identity=90,
        body_type=90,
        door_count=90,
        body_proportions=85,
        wheelbase_impression=85,
        window_geometry=85,
        roofline=85,
        bonnet_and_boot=85,
        grille=55,
        headlights=85,
        taillights=80,
        wheels_and_hubcaps=75,
        obvious_artifacts=90,
        registration_plates=100,
        random_text=100,
        watermarks=100,
        problems=["incorrect grille"],
        confidence="high",
    )

    result = evaluate_candidate(vehicle_key="gaz-24", candidate_path=candidate, semantic=semantic)

    assert result.qa_version == "p3.6a-qa-1"
    assert {category.category for category in result.categories} >= {
        "overall_vehicle_identity",
        "body_type",
        "door_count",
        "crop",
        "background",
    }
    assert correction_prompt(result, prior_attempts=2)
    assert correction_prompt(result, prior_attempts=3) == []


def test_qa_without_semantic_assessment_never_auto_passes(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.png"
    Image.new("RGB", (1024, 1024), "white").save(candidate)

    result = evaluate_candidate(vehicle_key="gaz-24", candidate_path=candidate, semantic=None)

    assert result.recommendation != "pass"
    assert "semantic vehicle QA requires a recorded vision assessment" in result.detected_problems


def test_manifest_state_is_idempotent_and_restart_safe(tmp_path: Path) -> None:
    manifest = load_manifest(MANIFEST_PATH)
    state = tmp_path / "state.json"

    first = load_or_initialize_run(manifest, state)
    first_bytes = state.read_bytes()
    second = load_or_initialize_run(manifest, state)

    assert first == second
    assert state.read_bytes() == first_bytes


def test_metrics_and_static_review_bundle(tmp_path: Path) -> None:
    run = load_or_initialize_run(load_manifest(MANIFEST_PATH), tmp_path / "state.json")
    destination = tmp_path / "review" / "index.html"

    unresolved_target = run.vehicles[0].model_copy(
        update={"target_granularity": TargetGranularity.EXACT_MODIFICATION}
    )
    run = run.model_copy(update={"vehicles": [unresolved_target, *run.vehicles[1:]]})

    metrics = compute_metrics(run)
    assert metrics["exact_illustration_coverage"] == 0

    generated_target = unresolved_target.model_copy(
        update={
            "attempts": [
                AttemptRecord(
                    attempt=1,
                    provider="test",
                    model="test",
                    template_version=ILLUSTRATION_TEMPLATE_VERSION,
                    candidate_path="candidate.png",
                )
            ]
        }
    )
    run = run.model_copy(update={"vehicles": [generated_target, *run.vehicles[1:]]})
    metrics = compute_metrics(run)
    render_review_bundle(run, destination)

    assert metrics["vehicle_count"] == 30
    assert metrics["exact_illustration_coverage"] == 1 / 30
    assert metrics["human_seconds_per_approved_asset"] is None
    assert destination.exists()
    assert "Nothing here is approved or published Catalogue media" in destination.read_text()


def test_poc_module_has_no_production_catalogue_write_dependency() -> None:
    module = (
        BACKEND_ROOT / "src" / "scale_model_collection" / "catalogue_illustration_poc.py"
    ).read_text(encoding="utf-8")

    assert "scale_model_collection.models" not in module
    assert "sqlalchemy" not in module
    assert "CatalogueMedia(" not in module
