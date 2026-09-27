"""P3.6B-R2 reference discovery and reconciliation policy."""

import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_illustration_backfill import (
    _validated_artifact_relative,
    discover_job,
    persist_job_discovery,
    reconcile_reference_review_state,
)
from scale_model_collection.catalogue_illustration_poc import LicenceMetadata, ReferenceCandidate
from scale_model_collection.models import (
    CatalogueIllustrationJob,
    CatalogueIllustrationStatus,
)


class FakeDeepClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, bool]] = []

    async def discover(self, _vehicle: object, **kwargs: bool) -> object:
        self.calls.append(kwargs)
        counts = SimpleNamespace(model_dump=lambda: {"primary_verified_candidates": 0})
        return SimpleNamespace(candidates=[], warnings=[], counts=counts)


def illustration_job() -> CatalogueIllustrationJob:
    return CatalogueIllustrationJob(
        id=uuid4(),
        prototype_key="vaz-2101",
        canonical_name="ВАЗ-2101",
        identity_confidence="exact",
        target_granularity="exact_modification",
        search_plan_json={"aliases": ["ВАЗ-2101"]},
        generation_packet_json={},
        discovery_diagnostics_json={},
        status=CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE,
        unresolved_reason="bounded_commons_discovery_exhausted",
    )


@pytest.mark.asyncio
async def test_deep_discovery_exercises_all_proven_routes(tmp_path: Path) -> None:
    client = FakeDeepClient()

    rows, diagnostics = await discover_job(
        illustration_job(),
        client=client,  # type: ignore[arg-type]
        artifacts=tmp_path,
        html_fallback=True,
        deep=True,
    )

    assert rows == []
    assert client.calls == [{"direct_commons": True, "commons_html": True, "openverse": True}]
    assert diagnostics["discovery_mode"] == "deep"
    assert diagnostics["commons_html_fallback_attempted"] is True
    assert diagnostics["openverse_supplementary"] is True


def test_reference_artifact_attachment_is_checksum_and_root_bound(tmp_path: Path) -> None:
    root = tmp_path / "references"
    root.mkdir()
    candidate = root / "candidate.jpg"
    candidate.write_bytes(b"reference bytes")
    checksum = hashlib.sha256(candidate.read_bytes()).hexdigest()

    assert _validated_artifact_relative(root, candidate, checksum) == "candidate.jpg"
    with pytest.raises(ValueError, match="checksum"):
        _validated_artifact_relative(root, candidate, "0" * 64)
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"reference bytes")
    with pytest.raises(ValueError, match="inside"):
        _validated_artifact_relative(root, outside, checksum)


class FakeSession:
    def __init__(self, references: Sequence[object]) -> None:
        self.references = list(references)

    async def scalars(self, _statement: object) -> list[object]:
        return self.references


@pytest.mark.asyncio
async def test_all_rejected_references_have_a_distinct_exhaustion_reason() -> None:
    job = illustration_job()
    job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
    references: list[object] = [
        SimpleNamespace(selected=False, visual_qa_json={"recommendation": "reject"}),
        SimpleNamespace(selected=False, visual_qa_json={"recommendation": "reject"}),
    ]

    await reconcile_reference_review_state(cast(AsyncSession, FakeSession(references)), job)

    assert job.status == CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE
    assert job.unresolved_reason == "lawful_references_visually_rejected"


@pytest.mark.asyncio
async def test_selected_generation_input_does_not_bypass_factual_research() -> None:
    job = illustration_job()
    job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
    references: list[object] = [
        SimpleNamespace(selected=True, visual_qa_json={"recommendation": "pass"})
    ]

    await reconcile_reference_review_state(cast(AsyncSession, FakeSession(references)), job)

    assert job.status == CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
    assert job.unresolved_reason == "prototype_research_required"


@pytest.mark.asyncio
async def test_generated_job_state_is_not_reopened_by_reference_reassessment() -> None:
    job = illustration_job()
    job.status = CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW

    await reconcile_reference_review_state(cast(AsyncSession, FakeSession([])), job)

    assert job.status == CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW


class FakePersistSession:
    async def scalars(self, _statement: object) -> list[object]:
        return []

    async def scalar(self, _statement: object) -> int:
        return 0

    def add(self, _value: object) -> None:
        raise AssertionError("an invalid reference must not be persisted")

    async def flush(self) -> None:
        return None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("warnings", "expected_status", "expected_reason"),
    [
        (
            ["Commons search discovery unavailable: HTTP 429"],
            CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED,
            "source_discovery_incomplete",
        ),
        ([], CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE, "deep_discovery_exhausted"),
    ],
)
async def test_deep_transport_failure_is_not_misreported_as_search_exhaustion(
    warnings: list[str], expected_status: str, expected_reason: str
) -> None:
    job = illustration_job()

    await persist_job_discovery(
        cast(AsyncSession, FakePersistSession()),
        job,
        [],
        {"candidate_count": 0, "warnings": warnings, "discovery_mode": "deep"},
    )

    assert job.status == expected_status
    assert job.unresolved_reason == expected_reason


@pytest.mark.asyncio
async def test_invalid_deep_candidate_does_not_abort_checkpointed_discovery(
    tmp_path: Path,
) -> None:
    """Persistence validation failures are candidate-local, not batch-fatal."""

    checksum = hashlib.sha256(b"candidate").hexdigest()
    candidate = ReferenceCandidate(
        source_system="wikimedia_commons",
        source_page_url="https://commons.wikimedia.org/wiki/File:candidate.jpg",
        original_file_url="https://upload.wikimedia.org/candidate.jpg",
        title="Candidate",
        creator="Creator",
        licence=LicenceMetadata(
            identifier="public-domain",
            name="Public domain",
            url=None,
            author="Creator",
            attribution_text="Creator, CC BY 4.0",
            eligible=True,
        ),
        retrieved_at=datetime.now(UTC),
        width=1200,
        height=900,
        mime_type="image/jpeg",
        checksum=checksum,
        raw_metadata={},
        matching_confidence="high",
    )
    job = illustration_job()

    result = await persist_job_discovery(
        cast(AsyncSession, FakePersistSession()),
        job,
        [(candidate, tmp_path / "candidate.jpg", {})],
        {"candidate_count": 1, "warnings": [], "discovery_mode": "deep"},
    )

    assert result.created_references == 0
    assert result.warnings == (
        "Reference rejected during persistence validation: reference licence URL is missing or invalid",
    )
    assert job.status == CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
    assert job.unresolved_reason == "source_discovery_incomplete"
