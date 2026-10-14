"""Versioned, non-public Catalogue media review manifests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from scale_model_collection.catalogue_saratov import SaratovManifest

SARATOV_MEDIA_PILOT_VERSION = "saratov-media-pilot-2a1"
SARATOV_MEDIA_COHORT_KEY = "saratov-historical-v2"
SARATOV_MEDIA_PILOT_MODEL_NUMBERS = frozenset({"A2", "A8", "A9", "A13", "A14", "A17", "A23", "A26"})


class CatalogueMediaReviewManifestError(RuntimeError):
    """Raised when a source-controlled review manifest is invalid."""


class ReviewTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    illustration_job_id: UUID
    prototype_key: str = Field(min_length=1, max_length=200)
    canonical_name: str = Field(min_length=1, max_length=300)
    granularity: Literal["exact_modification", "base_vehicle", "vehicle_family"]
    template_version: str = Field(min_length=1, max_length=100)


class SelectedMedia(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    processing_status: Literal["approved"]
    approval_is_factual_verification: Literal[False]


class CrossSeriesCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_key: str = Field(min_length=1, max_length=160)
    source_record_key: str = Field(min_length=1, max_length=500)
    current_binding: Literal["not_bound", "bound_to_this_asset", "bound_to_other_asset"]
    assessment: Literal[
        "reuse_candidate",
        "wrong_current_binding",
        "manual_visual_review",
    ]
    requirements: list[str] = Field(min_length=1, max_length=20)


class SaratovPilotRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_key: str = Field(pattern=r"^saratov:numbered:A\d+$")
    catalogue_key: str = Field(pattern=r"^numbered:A\d+$")
    model_number: str = Field(pattern=r"^A\d+$")
    catalogue_item_id: UUID
    title: str = Field(min_length=1, max_length=240)
    primary_manufacturer: str = Field(min_length=1, max_length=200)
    identity_status: Literal["source_verified"]
    selected_media: SelectedMedia
    illustration_target: ReviewTarget
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    known_facts: list[str] = Field(min_length=1, max_length=30)
    service_specific_differences: list[str] = Field(default_factory=list, max_length=30)
    cross_series_candidates: list[CrossSeriesCandidate] = Field(default_factory=list, max_length=30)
    media_review_status: Literal[
        "candidate_retain",
        "needs_visual_review",
        "presentation_normalization_candidate",
        "verified",
    ]
    verification_evidence: list[str] = Field(default_factory=list, max_length=30)
    outstanding_verification: list[str] = Field(min_length=1, max_length=30)
    public_eligible: Literal[False]

    @model_validator(mode="after")
    def verified_media_requires_independent_evidence(self) -> SaratovPilotRecord:
        if self.media_review_status == "verified" and not self.verification_evidence:
            raise ValueError("verified media requires independent factual evidence")
        return self


class CohortCompletenessContract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cohort_key: Literal["saratov-historical-v2"]
    expected_release_count: Literal[52]
    identity_basis: Literal["exact-source-record-set"]
    requirements: list[str] = Field(min_length=1, max_length=30)
    cross_series_rule: Literal["destination-release-must-pass-its-own-cohort-gate"]


class SaratovMediaPilotManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["catalogue-media-review-manifest-v1"]
    pilot_version: Literal["saratov-media-pilot-2a1"]
    source_key: Literal["saratov.project-curated-workbook"]
    source_manifest: Literal["reference/catalogue/saratov-curated-v2.json"]
    publication_policy_version: Literal["complete-reviewed-series-v1"]
    publication_status: Literal["internal-review-only"]
    cohort_completeness: CohortCompletenessContract
    releases: list[SaratovPilotRecord] = Field(min_length=8, max_length=8)

    @model_validator(mode="after")
    def pilot_is_exact_and_non_public(self) -> SaratovMediaPilotManifest:
        model_numbers = [release.model_number for release in self.releases]
        if set(model_numbers) != SARATOV_MEDIA_PILOT_MODEL_NUMBERS:
            raise ValueError("Saratov pilot release set changed without review")
        if len(model_numbers) != len(set(model_numbers)):
            raise ValueError("duplicate Saratov pilot release")
        item_ids = [release.catalogue_item_id for release in self.releases]
        media_ids = [release.selected_media.media_id for release in self.releases]
        if len(item_ids) != len(set(item_ids)) or len(media_ids) != len(set(media_ids)):
            raise ValueError("Saratov pilot identities must be unique")
        if any(release.public_eligible for release in self.releases):
            raise ValueError("an internal pilot cannot make media public")
        return self


def load_saratov_media_pilot_manifest(payload: bytes) -> SaratovMediaPilotManifest:
    try:
        return SaratovMediaPilotManifest.model_validate(json.loads(payload))
    except (json.JSONDecodeError, TypeError, ValueError, ValidationError) as exc:
        raise CatalogueMediaReviewManifestError from exc


def validate_saratov_media_pilot_source(
    pilot: SaratovMediaPilotManifest, source: SaratovManifest
) -> None:
    """Prove that pilot identities and factual provenance come from curated Saratov v2."""

    source_records = {record.source_record_key: record for record in source.records}
    if len(source_records) != pilot.cohort_completeness.expected_release_count:
        raise CatalogueMediaReviewManifestError("Saratov cohort size does not match source")
    for release in pilot.releases:
        source_record = source_records.get(release.source_record_key)
        if source_record is None:
            raise CatalogueMediaReviewManifestError("pilot release is absent from Saratov source")
        expected = (
            source_record.catalogue_key,
            source_record.model_number,
            source_record.name,
            source_record.primary_manufacturer,
            source_record.evidence_ids,
        )
        actual = (
            release.catalogue_key,
            release.model_number,
            release.title,
            release.primary_manufacturer,
            release.evidence_ids,
        )
        if actual != expected:
            raise CatalogueMediaReviewManifestError(
                f"pilot release drifted from Saratov source: {release.source_record_key}"
            )


def load_saratov_media_pilot_file(path: Path) -> SaratovMediaPilotManifest:
    return load_saratov_media_pilot_manifest(path.read_bytes())
