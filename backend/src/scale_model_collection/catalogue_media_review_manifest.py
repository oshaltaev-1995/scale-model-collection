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
SARATOV_MEDIA_OWNER_REVIEW_VERSION = "saratov-media-pilot-2a3"
SARATOV_MEDIA_CORRECTION_MODEL_NUMBERS = frozenset({"A8", "A23", "A26"})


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


class OwnerMediaDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_key: str = Field(pattern=r"^saratov:numbered:A\d+$")
    model_number: Literal["A8", "A17", "A23", "A26"]
    catalogue_item_id: UUID
    selected_media_id: UUID
    selected_media_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decision: Literal["requires_correction", "owner_visually_accepted"]
    factual_verification: Literal[False]
    preserve_existing_media: Literal[True]
    public_eligible: Literal[False]
    notes: list[str] = Field(min_length=1, max_length=20)


class CorrectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal[
        "current_internal_service_asset",
        "internal_project_geometry_anchor",
        "licensed_generation_input",
    ]
    path: str = Field(min_length=1, max_length=500)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    licence: str = Field(min_length=1, max_length=100)
    source_url: str | None = Field(default=None, max_length=1000)


class CorrectionCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_record_key: str = Field(pattern=r"^saratov:numbered:A\d+$")
    model_number: Literal["A8", "A23", "A26"]
    correction_target: str = Field(min_length=1, max_length=500)
    preserved_service_identity: list[str] = Field(min_length=1, max_length=20)
    generation_inputs: list[CorrectionInput] = Field(min_length=2, max_length=3)
    verification_sources: list[str] = Field(min_length=1, max_length=10)
    candidate_path: str = Field(pattern=r"^artifacts/catalogue-recovery-2a3/.+\.png$")
    candidate_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    generation_request_number: int = Field(ge=1, le=3)
    automatic_retries: Literal[0]
    status: Literal["internal_owner_review_required"]
    factually_verified: Literal[False]
    public_eligible: Literal[False]
    cross_series_rebindings: list[str] = Field(max_length=0)
    outstanding_verification: list[str] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def correction_inputs_are_bounded_and_provenanced(self) -> CorrectionCandidate:
        roles = [generation_input.role for generation_input in self.generation_inputs]
        if roles.count("current_internal_service_asset") != 1:
            raise ValueError("one current service asset is required")
        if roles.count("internal_project_geometry_anchor") != 1:
            raise ValueError("one internal geometry anchor is required")
        if roles.count("licensed_generation_input") > 1:
            raise ValueError("at most one licensed generation input is allowed")
        for generation_input in self.generation_inputs:
            if generation_input.role == "licensed_generation_input":
                if not generation_input.licence.startswith("CC BY"):
                    raise ValueError("licensed input is outside the generation allowlist")
                if generation_input.source_url is None:
                    raise ValueError("licensed input requires source provenance")
            elif generation_input.source_url is not None:
                raise ValueError("internal project inputs must not claim an external source")
        return self


class SaratovMediaOwnerReviewManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["catalogue-media-owner-review-v1"]
    review_version: Literal["saratov-media-pilot-2a3"]
    based_on_manifest: Literal["reference/catalogue/saratov-media-pilot-v1.json"]
    publication_policy_version: Literal["complete-reviewed-series-v1"]
    publication_status: Literal["internal-review-only"]
    generation_request_limit: Literal[3]
    generation_request_count: Literal[3]
    automatic_retry_count: Literal[0]
    owner_decisions: list[OwnerMediaDecision] = Field(min_length=4, max_length=4)
    correction_candidates: list[CorrectionCandidate] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def owner_review_is_exact_and_fail_closed(self) -> SaratovMediaOwnerReviewManifest:
        decisions = {decision.model_number: decision for decision in self.owner_decisions}
        if set(decisions) != {"A8", "A17", "A23", "A26"}:
            raise ValueError("owner decision set changed")
        if decisions["A17"].decision != "owner_visually_accepted":
            raise ValueError("A17 owner acceptance must be preserved")
        correction_decisions = (decisions["A8"], decisions["A23"], decisions["A26"])
        if any(decision.decision != "requires_correction" for decision in correction_decisions):
            raise ValueError("the three correction decisions must remain explicit")
        candidates = {candidate.model_number: candidate for candidate in self.correction_candidates}
        if set(candidates) != SARATOV_MEDIA_CORRECTION_MODEL_NUMBERS:
            raise ValueError("correction candidate scope changed")
        request_numbers = [candidate.generation_request_number for candidate in candidates.values()]
        if set(request_numbers) != {1, 2, 3}:
            raise ValueError("generation requests must be exactly the bounded initial three")
        return self


def load_saratov_media_owner_review_manifest(payload: bytes) -> SaratovMediaOwnerReviewManifest:
    try:
        return SaratovMediaOwnerReviewManifest.model_validate(json.loads(payload))
    except (json.JSONDecodeError, TypeError, ValueError, ValidationError) as exc:
        raise CatalogueMediaReviewManifestError from exc
