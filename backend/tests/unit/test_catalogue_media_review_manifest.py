"""Recovery 2A.1 Saratov mapping and internal review-manifest safety."""

import json
from pathlib import Path

import pytest

from scale_model_collection.catalogue_illustration_resolution import resolve_source_title
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    public_catalogue_media_is_eligible,
)
from scale_model_collection.catalogue_media_review_manifest import (
    SARATOV_MEDIA_CORRECTION_MODEL_NUMBERS,
    SARATOV_MEDIA_PILOT_MODEL_NUMBERS,
    CatalogueMediaReviewManifestError,
    load_saratov_media_owner_review_manifest,
    load_saratov_media_pilot_manifest,
    validate_saratov_media_pilot_source,
)
from scale_model_collection.catalogue_saratov import load_saratov_manifest

REPOSITORY = Path(__file__).parents[3]
PILOT = REPOSITORY / "reference/catalogue/saratov-media-pilot-v1.json"
SARATOV_SOURCE = REPOSITORY / "reference/catalogue/saratov-curated-v2.json"
OWNER_REVIEW = REPOSITORY / "reference/catalogue/saratov-media-pilot-owner-review-v1.json"


@pytest.mark.parametrize(
    ("record_key", "name", "target_key", "canonical_name", "granularity"),
    [
        (
            "saratov:numbered:A2",
            "Москвич-412",
            "resolved:moskvich-412-civilian-a2-al46:owner-v1",
            "Москвич-412",
            "base_vehicle",
        ),
        (
            "saratov:numbered:A8",
            "Москвич-412 ГАИ",
            "resolved:moskvich-412-patrulnyi-avtomobil-gai-sssr:7815ab456c",
            "Москвич-412 патрульный автомобиль ГАИ СССР",
            "exact_modification",
        ),
        (
            "saratov:numbered:A9",
            "ВАЗ-2101",
            "resolved:vaz-2101-civilian-a9-al25:owner-v1",
            "ВАЗ-2101",
            "exact_modification",
        ),
        (
            "saratov:numbered:A13",
            "ГАЗ-24-02 «Волга»",
            "gaz-24-02",
            "ГАЗ-24-02 Волга",
            "vehicle_family",
        ),
        (
            "saratov:numbered:A14",
            "ГАЗ-24 Волга",
            "gaz-24",
            "ГАЗ-24 Волга",
            "exact_modification",
        ),
        (
            "saratov:numbered:A17",
            "ВАЗ-2101 ГАИ",
            "resolved:vaz-2101-patrulnyi-avtomobil-gai-sssr:8217e77b1f",
            "ВАЗ-2101 патрульный автомобиль ГАИ СССР",
            "exact_modification",
        ),
        (
            "saratov:numbered:A23",
            "ГАЗ-24-02 «Аэрофлот-Эскорт»",
            "resolved:gaz-24-02-aeroflot-eskort-aerodromnyi:cd43890109",
            "ГАЗ-24-02 Аэрофлот-Эскорт аэродромный",
            "exact_modification",
        ),
        (
            "saratov:numbered:A26",
            "ГАЗ-24 Волга ГАИ",
            "resolved:gaz-24-patrulnyi-avtomobil-gai-sssr:701748b6f7",
            "ГАЗ-24 Волга патрульный автомобиль ГАИ СССР",
            "exact_modification",
        ),
        (
            "saratov:numbered:A32",
            "Руссо-Балт С24/35 Лимузин",
            "resolved:russo-balt-s24-40-limuzin:6281a1eee8",
            "Руссо-Балт С24/35 Лимузин",
            "exact_modification",
        ),
    ],
)
def test_saratov_canary_uses_exact_release_identity_without_replanning(
    record_key: str,
    name: str,
    target_key: str,
    canonical_name: str,
    granularity: str,
) -> None:
    result = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key=record_key,
        name=name,
    )

    assert result.prototype_key == target_key
    assert result.canonical_name == canonical_name
    assert result.granularity == granularity
    assert result.parser == "source-release-index-v1:saratov.project-curated-workbook"


def test_vaz_2101_civilian_gai_and_militsiya_releases_never_collapse() -> None:
    a9 = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key="saratov:numbered:A9",
        name="ВАЗ-2101",
    )
    a17 = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key="saratov:numbered:A17",
        name="ВАЗ-2101 ГАИ",
    )
    ans_18 = resolve_source_title(
        source_key="deagostini.car-in-service",
        source_record_key="main:18",
        name="ВАЗ-2101 ГАИ",
    )
    militsiya_5 = resolve_source_title(
        source_key="deagostini.autolegends-ussr",
        source_record_key="special:police:5",
        name="ВАЗ-2101 Милиция СССР",
    )

    assert a9.prototype_key == "resolved:vaz-2101-civilian-a9-al25:owner-v1"
    assert a17.prototype_key == ans_18.prototype_key
    assert len({a9.prototype_key, a17.prototype_key, militsiya_5.prototype_key}) == 3
    assert "жёлто-синяя" in (ans_18.canonical_name or "")
    assert "голубая" in (militsiya_5.canonical_name or "")


def test_saratov_pilot_is_source_reconciled_checksum_pinned_and_non_public() -> None:
    pilot = load_saratov_media_pilot_manifest(PILOT.read_bytes())
    source = load_saratov_manifest(SARATOV_SOURCE.read_bytes())

    validate_saratov_media_pilot_source(pilot, source)

    assert {release.model_number for release in pilot.releases} == (
        SARATOV_MEDIA_PILOT_MODEL_NUMBERS
    )
    assert pilot.cohort_completeness.expected_release_count == 52
    assert pilot.publication_status == "internal-review-only"
    assert all(release.public_eligible is False for release in pilot.releases)
    assert all(
        release.selected_media.approval_is_factual_verification is False
        for release in pilot.releases
    )
    assert all(release.media_review_status != "verified" for release in pilot.releases)
    assert PUBLIC_MEDIA_POLICY_VERSION == pilot.publication_policy_version
    assert public_catalogue_media_is_eligible(series_id=None) is False


def test_saratov_pilot_rejects_source_drift_and_public_promotion() -> None:
    payload = json.loads(PILOT.read_bytes())
    payload["releases"][0]["title"] = "drifted title"
    pilot = load_saratov_media_pilot_manifest(json.dumps(payload).encode())
    source = load_saratov_manifest(SARATOV_SOURCE.read_bytes())

    with pytest.raises(CatalogueMediaReviewManifestError, match="drifted"):
        validate_saratov_media_pilot_source(pilot, source)

    payload = json.loads(PILOT.read_bytes())
    payload["releases"][0]["public_eligible"] = True
    with pytest.raises(CatalogueMediaReviewManifestError):
        load_saratov_media_pilot_manifest(json.dumps(payload).encode())


def test_saratov_pilot_cannot_claim_verification_from_approval_alone() -> None:
    payload = json.loads(PILOT.read_bytes())
    payload["releases"][0]["media_review_status"] = "verified"
    payload["releases"][0]["verification_evidence"] = []

    with pytest.raises(CatalogueMediaReviewManifestError):
        load_saratov_media_pilot_manifest(json.dumps(payload).encode())


def test_owner_review_preserves_a17_and_bounds_exactly_three_corrections() -> None:
    review = load_saratov_media_owner_review_manifest(OWNER_REVIEW.read_bytes())
    pilot = load_saratov_media_pilot_manifest(PILOT.read_bytes())
    decisions = {decision.model_number: decision for decision in review.owner_decisions}
    candidates = {candidate.model_number: candidate for candidate in review.correction_candidates}
    pilot_releases = {release.model_number: release for release in pilot.releases}

    assert decisions["A17"].decision == "owner_visually_accepted"
    assert decisions["A17"].factual_verification is False
    assert decisions["A17"].selected_media_sha256 == (
        "876b4920b8531d92c821c930b6dd630a83164dd0de07229872ba16df9ba6d890"
    )
    assert set(candidates) == SARATOV_MEDIA_CORRECTION_MODEL_NUMBERS
    assert {candidate.generation_request_number for candidate in candidates.values()} == {1, 2, 3}
    assert all(candidate.automatic_retries == 0 for candidate in candidates.values())
    assert all(candidate.public_eligible is False for candidate in candidates.values())
    assert all(candidate.factually_verified is False for candidate in candidates.values())
    assert all(candidate.cross_series_rebindings == [] for candidate in candidates.values())
    for model_number, decision in decisions.items():
        pilot_release = pilot_releases[model_number]
        assert decision.catalogue_item_id == pilot_release.catalogue_item_id
        assert decision.selected_media_id == pilot_release.selected_media.media_id
        assert decision.selected_media_sha256 == pilot_release.selected_media.sha256
    for candidate in candidates.values():
        roles = {generation_input.role for generation_input in candidate.generation_inputs}
        assert roles >= {"current_internal_service_asset", "internal_project_geometry_anchor"}
        assert all(
            generation_input.licence.startswith("CC BY")
            for generation_input in candidate.generation_inputs
            if generation_input.role == "licensed_generation_input"
        )


def test_owner_review_rejects_public_promotion_retry_or_a17_regeneration() -> None:
    payload = json.loads(OWNER_REVIEW.read_bytes())
    payload["correction_candidates"][0]["public_eligible"] = True
    with pytest.raises(CatalogueMediaReviewManifestError):
        load_saratov_media_owner_review_manifest(json.dumps(payload).encode())

    payload = json.loads(OWNER_REVIEW.read_bytes())
    payload["correction_candidates"][0]["automatic_retries"] = 1
    with pytest.raises(CatalogueMediaReviewManifestError):
        load_saratov_media_owner_review_manifest(json.dumps(payload).encode())

    payload = json.loads(OWNER_REVIEW.read_bytes())
    payload["correction_candidates"].append(
        {
            **payload["correction_candidates"][0],
            "model_number": "A17",
            "source_record_key": "saratov:numbered:A17",
        }
    )
    with pytest.raises(CatalogueMediaReviewManifestError):
        load_saratov_media_owner_review_manifest(json.dumps(payload).encode())
