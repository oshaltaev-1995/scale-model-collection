from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image

from scale_model_collection.catalogue_illustration_poc import (
    LicenceMetadata,
    ReferenceCandidate,
    TargetGranularity,
    load_manifest,
    new_run,
    validate_remote_url,
)
from scale_model_collection.catalogue_illustration_revision import (
    BatchConsistencyInput,
    R1Reference,
    ReferenceVisualAssessment,
    ReferenceVisualSemanticInput,
    accepted_references,
    build_generation_packet_v2,
    commons_html_identity_queries,
    evaluate_batch_consistency,
    evaluate_reference_visual,
    initialize_r1_run,
    load_or_initialize_r1_run,
    merge_discoveries,
    parse_commons_file_page,
    parse_commons_search_links,
    parse_openverse_candidates,
    parse_openverse_pageids,
    render_contact_sheet,
    semantic_assessments_for_vehicle,
    shortlist_candidates,
    verify_commons_primary_page,
)

BACKEND_ROOT = Path(__file__).parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
MANIFEST_PATH = REPOSITORY_ROOT / "reference" / "catalogue" / "illustration-poc-v1.json"


def _licence(identifier: str = "cc-by") -> LicenceMetadata:
    return LicenceMetadata(
        identifier=identifier,
        name="CC BY 4.0" if identifier == "cc-by" else "CC0",
        url=("https://creativecommons.org/licenses/by/4.0/" if identifier == "cc-by" else None),
        author="Author" if identifier == "cc-by" else None,
        attribution_text="Author / CC BY 4.0" if identifier == "cc-by" else None,
        eligible=True,
    )


def _candidate(**changes: object) -> ReferenceCandidate:
    values: dict[str, object] = {
        "source_system": "wikimedia_commons",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:VAZ-2101.jpg",
        "original_file_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/VAZ-2101.jpg",
        "retrieval_url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/VAZ-2101.jpg/1600px-VAZ-2101.jpg",
        "canonical_entity_qid": "Q837297",
        "title": "VAZ-2101 front three-quarter.jpg",
        "description": "VAZ-2101 four-door sedan",
        "creator": "Author",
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


def _semantic(checksum: str, **changes: object) -> ReferenceVisualSemanticInput:
    values: dict[str, object] = {
        "vehicle_key": "vaz-2101",
        "candidate_checksum": checksum,
        "identity_match": 94,
        "body_type_match": 96,
        "single_dominant_vehicle": 95,
        "exterior_view": 100,
        "original_configuration": 92,
        "unobstructed_geometry": 90,
        "watermark_free": 100,
        "useful_angle": 90,
        "identity_granularity": "exact_modification",
        "confidence": "high",
    }
    values.update(changes)
    return ReferenceVisualSemanticInput.model_validate(values)


def test_thumb_wikimedia_is_an_approved_image_host() -> None:
    validate_remote_url(
        "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/x.jpg/1600px-x.jpg",
        purpose="image",
    )


def test_commons_html_queries_prioritize_discriminating_aliases() -> None:
    vehicle = next(row for row in load_manifest(MANIFEST_PATH).vehicles if row.key == "vaz-2109")

    queries = commons_html_identity_queries(vehicle)

    assert set(queries[:2]) == {"Lada Samara 5-door", "Lada Samara 5 door"}
    assert "VAZ-2109" not in queries[:2]


def test_openverse_results_require_primary_commons_identity() -> None:
    payload = {
        "results": [
            {
                "source": "wikimedia",
                "foreign_landing_url": "https://commons.wikimedia.org/w/index.php?curid=123",
            },
            {"source": "flickr", "foreign_landing_url": "https://www.flickr.com/photos/1"},
            {
                "source": "wikimedia",
                "foreign_landing_url": "https://commons.wikimedia.org/wiki/File:no-curid.jpg",
            },
        ]
    }

    pageids, total, unverifiable = parse_openverse_pageids(payload)

    assert pageids == {"123"}
    assert total == 3
    assert unverifiable == 2


def test_openverse_candidate_is_pending_until_commons_page_reverification() -> None:
    payload = {
        "results": [
            {
                "id": "image-1",
                "source": "wikimedia",
                "provider": "wikimedia",
                "foreign_landing_url": "https://commons.wikimedia.org/w/index.php?curid=123",
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/VAZ-2101.jpg",
                "title": "VAZ-2101",
                "creator": "Author",
                "license": "by",
                "license_version": "4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "attribution": "Author / CC BY 4.0",
                "filetype": "jpg",
                "width": 1800,
                "height": 1200,
            }
        ]
    }

    candidates, total, rejected = parse_openverse_candidates(
        payload, qid="Q837297", retrieved_at=datetime(2026, 9, 2, tzinfo=UTC)
    )
    verified = verify_commons_primary_page(
        candidates[0],
        '<span class="licensetpl_short">CC BY 4.0</span>'
        '<span class="licensetpl_link">https://creativecommons.org/licenses/by/4.0/</span>',
    )

    assert total == 1
    assert rejected == 0
    assert verified.licence.eligible
    assert verified.raw_metadata["primary_verification"]


def test_commons_primary_page_mismatch_fails_closed() -> None:
    candidate = _candidate(source_system="openverse")

    verified = verify_commons_primary_page(
        candidate,
        '<span class="licensetpl_short">CC BY-SA 4.0</span>'
        '<span class="licensetpl_link">https://creativecommons.org/licenses/by-sa/4.0/</span>',
    )

    assert not verified.licence.eligible
    assert verified.exclusion_reason == "primary_licence_not_allowlisted"


def test_commons_html_search_and_file_page_preserve_primary_rights() -> None:
    links = parse_commons_search_links(
        '<a href="/wiki/File:VAZ-2101.jpg">one</a><a href="/wiki/File:VAZ-2101.jpg">duplicate</a>'
    )
    page = """
    <meta property="og:image" content="https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/VAZ-2101.jpg/1280px-VAZ-2101.jpg">
    <div class="fullImageLink" id="file"><a href="https://upload.wikimedia.org/wikipedia/commons/a/ab/VAZ-2101.jpg"><img data-file-width="1800" data-file-height="1200"></a></div>
    <span class="mime-type">image/jpeg</span>
    <td id="fileinfotpl_aut">Author</td><td>Example Author</td>
    <span class="licensetpl_link">https://creativecommons.org/licenses/by/4.0/</span>
    <span class="licensetpl_short">CC BY 4.0</span>
    """

    candidate = parse_commons_file_page(
        links[0], page, qid="Q837297", retrieved_at=datetime(2026, 9, 2, tzinfo=UTC)
    )

    assert links == ["https://commons.wikimedia.org/wiki/File:VAZ-2101.jpg"]
    assert candidate is not None
    assert candidate.licence.eligible
    assert candidate.creator == "Example Author"
    assert candidate.retrieval_url and candidate.retrieval_url.startswith(
        "https://thumb.wikimedia.org/"
    )


def test_deep_discovery_deduplicates_and_retains_source_provenance() -> None:
    candidate = _candidate()

    merged, provenance = merge_discoveries(
        [("commons_category", [candidate]), ("openverse", [candidate])]
    )

    assert len(merged) == 1
    assert next(iter(provenance.values())) == ["commons_category", "openverse"]


def test_shortlist_remains_rights_allowlisted_and_ranked() -> None:
    vehicle = load_manifest(MANIFEST_PATH).vehicles[0]
    allowed = _candidate()
    rejected = _candidate(
        title="VAZ-2101 scale model.jpg",
        original_file_url="https://upload.wikimedia.org/wikipedia/commons/a/ac/model.jpg",
    )

    result = shortlist_candidates(vehicle, [rejected, allowed])

    assert [row.title for row in result] == [allowed.title]


def test_reference_gate_requires_semantic_assessment(tmp_path: Path) -> None:
    path = tmp_path / "reference.jpg"
    Image.new("RGB", (1600, 1000), "white").save(path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    candidate = _candidate(checksum=checksum)

    result = evaluate_reference_visual(
        vehicle_key="vaz-2101", candidate=candidate, candidate_path=path, semantic=None
    )

    assert result.recommendation == "review"
    assert "semantic reference assessment is required" in result.problems


def test_reference_semantic_assessment_is_bound_to_vehicle() -> None:
    checksum = "a" * 64
    rows = [_semantic(checksum), _semantic(checksum, vehicle_key="vaz-2109")]

    selected = semantic_assessments_for_vehicle(rows, "vaz-2101")

    assert selected == {checksum: rows[0]}


def test_reference_gate_passes_clean_exact_vehicle(tmp_path: Path) -> None:
    path = tmp_path / "reference.jpg"
    Image.new("RGB", (1600, 1000), "white").save(path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    candidate = _candidate(checksum=checksum)

    result = evaluate_reference_visual(
        vehicle_key="vaz-2101",
        candidate=candidate,
        candidate_path=path,
        semantic=_semantic(checksum),
    )

    assert result.recommendation == "pass"
    assert result.total_score >= 82
    assert result.identity_granularity == TargetGranularity.EXACT_MODIFICATION


def test_reference_gate_rejects_watermark_or_modified_vehicle(tmp_path: Path) -> None:
    path = tmp_path / "reference.jpg"
    Image.new("RGB", (1600, 1000), "white").save(path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    candidate = _candidate(checksum=checksum)

    result = evaluate_reference_visual(
        vehicle_key="vaz-2101",
        candidate=candidate,
        candidate_path=path,
        semantic=_semantic(
            checksum,
            watermark_free=20,
            original_configuration=30,
            problems=["visible watermark", "modified vehicle"],
        ),
    )

    assert result.recommendation == "reject"


def test_reference_gate_binds_assessment_to_exact_bytes(tmp_path: Path) -> None:
    path = tmp_path / "reference.jpg"
    Image.new("RGB", (1600, 1000), "white").save(path)
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    candidate = _candidate(checksum=checksum)

    with pytest.raises(ValueError, match="semantic assessment checksum"):
        evaluate_reference_visual(
            vehicle_key="vaz-2101",
            candidate=candidate,
            candidate_path=path,
            semantic=_semantic("0" * 64),
        )


def test_packet_v2_requires_passed_reference_and_standardizes_style() -> None:
    vehicle = load_manifest(MANIFEST_PATH).vehicles[0]
    candidate = _candidate(checksum="a" * 64)
    assessment = ReferenceVisualAssessment(
        assessment_version="p3.6a-r1-reference-qa-1",
        vehicle_key=vehicle.key,
        candidate_checksum="a" * 64,
        width=1800,
        height=1200,
        technical_score=100,
        semantic_score=94,
        total_score=96,
        identity_granularity="exact_modification",
        problems=[],
        confidence="high",
        recommendation="pass",
    )
    reference = R1Reference(
        candidate=candidate,
        local_path="references/vaz-2101/reference.jpg",
        discovered_via=["commons_search"],
        visual_assessment=assessment,
    )

    packet = build_generation_packet_v2(
        vehicle, [reference], provider="built-in", model="configured"
    )

    assert packet.packet_version == "p3.6a-r1-generation-packet-2"
    assert packet.generation_template_version == "COLLECTOR_CATALOGUE_ILLUSTRATION_V2"
    assert "uniform warm museum ivory #F3EAD8" in packet.style_anchor["background"]
    assert "nose on canvas left" in packet.style_anchor["viewpoint"]
    assert "driver's longitudinal side visible" in packet.style_anchor["viewpoint"]
    assert packet.output_specification["canvas"] == "1536×1024 pixels exactly; 3:2 landscape"
    assert "catalogue-illustration-visual-standard-v1" in packet.prompt
    assert "baked transparency grids" in packet.prompt


def test_accepted_references_excludes_unreviewed_candidates() -> None:
    baseline = new_run(load_manifest(MANIFEST_PATH))
    revision = initialize_r1_run(baseline, baseline_bytes=b"baseline")
    vehicle = revision.vehicles[0].model_copy(
        update={
            "reference_candidates": [
                R1Reference(
                    candidate=_candidate(checksum="a" * 64),
                    local_path="reference.jpg",
                    discovered_via=["commons_search"],
                )
            ],
            "accepted_reference_checksums": ["a" * 64],
        }
    )

    assert accepted_references(vehicle) == []


def test_batch_consistency_records_outliers_and_fails_low_dimension() -> None:
    value = BatchConsistencyInput(
        vehicle_keys=["vaz-2103", "vaz-2104"],
        viewpoint=90,
        framing_and_scale=88,
        background=40,
        lighting=85,
        rendering_detail=88,
        palette_cohesion=86,
        outlier_vehicle_keys=["vaz-2104"],
        problems=["background mismatch"],
        confidence="high",
    )

    result = evaluate_batch_consistency(value)

    assert result.recommendation == "fail"
    assert result.outlier_vehicle_keys == ["vaz-2104"]


def test_r1_state_initializes_with_baseline_metrics_and_exact_vehicle_set() -> None:
    baseline = new_run(load_manifest(MANIFEST_PATH))

    revision = initialize_r1_run(baseline, baseline_bytes=b"baseline-state")

    assert len(revision.vehicles) == 30
    assert revision.baseline_metrics["vehicle_count"] == 30
    assert revision.baseline_state_sha256 == hashlib.sha256(b"baseline-state").hexdigest()


def test_r1_state_rejects_changed_baseline_bytes(tmp_path: Path) -> None:
    baseline = new_run(load_manifest(MANIFEST_PATH))
    baseline_path = tmp_path / "poc-state.json"
    state_path = tmp_path / "r1-state.json"
    baseline_path.write_bytes(b"baseline-state")
    load_or_initialize_r1_run(baseline, baseline_path, state_path)

    baseline_path.write_bytes(b"changed-baseline-state")

    with pytest.raises(ValueError, match="baseline SHA-256 mismatch"):
        load_or_initialize_r1_run(baseline, baseline_path, state_path)


def test_contact_sheet_is_local_review_artifact(tmp_path: Path) -> None:
    image = tmp_path / "references" / "vaz-2101" / "reference.jpg"
    image.parent.mkdir(parents=True)
    Image.new("RGB", (1600, 1000), "white").save(image)
    candidate = _candidate(checksum=hashlib.sha256(image.read_bytes()).hexdigest())
    baseline = new_run(load_manifest(MANIFEST_PATH))
    revision = initialize_r1_run(baseline, baseline_bytes=b"baseline")
    vehicle = revision.vehicles[0].model_copy(
        update={
            "reference_candidates": [
                R1Reference(
                    candidate=candidate,
                    local_path="references/vaz-2101/reference.jpg",
                    discovered_via=["commons_search"],
                )
            ]
        }
    )
    destination = tmp_path / "contact.jpg"

    render_contact_sheet(vehicle, tmp_path, destination)

    assert destination.exists()
    with Image.open(destination) as sheet:
        assert sheet.width == 840


def test_revision_module_has_no_database_or_catalogue_write_dependency() -> None:
    module = (
        BACKEND_ROOT / "src" / "scale_model_collection" / "catalogue_illustration_revision.py"
    ).read_text(encoding="utf-8")

    assert "sqlalchemy" not in module
    assert "scale_model_collection.models" not in module
    assert "CatalogueMedia(" not in module
