"""P3.6B-R4 visual contract and structured correction evidence."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from scale_model_collection.catalogue_illustration_poc import SemanticQaInput
from scale_model_collection.catalogue_illustration_research import PrototypeResearchDossier
from scale_model_collection.catalogue_illustration_visual_standard import (
    VISUAL_STANDARD_VERSION,
    apply_generation_instruction_block,
    canonical_output_specification,
    canonical_style_anchor,
    generation_instruction_block,
)
from scale_model_collection.catalogue_prototype_display import prototype_display_labels

R4_TEMPLATE_VERSION = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
R4_PACKET_VERSION = "p3.6b-r4-generation-packet-3"


class OrientationAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    classification: Literal["canonical", "reverse", "ambiguous", "exempt"]
    nose_direction: Literal["right", "left", "ambiguous"]
    visible_side: Literal["driver", "passenger", "ambiguous"]
    viewpoint_compliant: bool
    framing_compliant: bool
    exemption_reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def coherent_classification(self) -> OrientationAssessment:
        if self.classification == "canonical" and (
            self.nose_direction != "left"
            or self.visible_side != "driver"
            or not self.viewpoint_compliant
            or not self.framing_compliant
        ):
            raise ValueError("canonical orientation requires nose-left, driver-side compliance")
        if self.classification == "exempt" and not (self.exemption_reason or "").strip():
            raise ValueError("an orientation exemption requires a reason")
        if self.classification != "exempt" and self.exemption_reason is not None:
            raise ValueError("exemption reason is valid only for an exempt candidate")
        return self


class CorrectionBindingAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_prototype_key: str = Field(min_length=1, max_length=300)
    reference_prototype_key: str = Field(min_length=1, max_length=300)
    media_prototype_key: str = Field(min_length=1, max_length=300)


class ReplacementInputProvenance(BaseModel):
    """One immutable input used by a bounded correction attempt."""

    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=1, max_length=100)
    path: str = Field(min_length=1, max_length=1000)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rights_basis: str = Field(min_length=1, max_length=500)


class ReplacementGenerationProvenance(BaseModel):
    """Record the actual generation or technical-normalization operation."""

    model_config = ConfigDict(extra="forbid")

    method: Literal["built_in_image_edit", "technical_normalization"]
    prompt: str | None = Field(default=None, max_length=12_000)
    generation_request_number: int | None = Field(default=None, ge=1, le=8)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    inputs: list[ReplacementInputProvenance] = Field(min_length=1, max_length=8)
    normalization_steps: list[str] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def coherent_method(self) -> ReplacementGenerationProvenance:
        if self.method == "built_in_image_edit":
            if not (self.prompt or "").strip() or self.generation_request_number is None:
                raise ValueError("image-edit provenance requires prompt and request number")
        elif self.prompt is not None or self.generation_request_number is not None:
            raise ValueError("technical normalization cannot claim a generation request")
        if self.method == "technical_normalization" and not self.normalization_steps:
            raise ValueError("technical normalization requires explicit steps")
        return self


class ImmutableLegacyResearchRecovery(BaseModel):
    """Append-only research evidence for jobs whose original evidence is immutable."""

    model_config = ConfigDict(extra="forbid")

    recovery_version: Literal["immutable-legacy-research-v1"] = "immutable-legacy-research-v1"
    recovery_reason: str = Field(min_length=1, max_length=1000)
    source_release_context: str = Field(min_length=1, max_length=1000)
    preserved_prior_attempts: int = Field(ge=1, le=9)
    dossier: PrototypeResearchDossier


class R4CandidateQaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    semantic: SemanticQaInput
    correction_kind: Literal[
        "binding_mismatch",
        "identity_correction",
        "front_fascia",
        "orientation",
        "technical_normalization",
    ]
    correction_reason: str = Field(min_length=1, max_length=1000)
    supersedes_media_id: UUID
    target_catalogue_item_ids: list[UUID] = Field(default_factory=list, max_length=50)
    orientation: OrientationAssessment
    bindings: CorrectionBindingAssessment
    front_fascia_correct: bool
    headlight_arrangement_correct: bool
    verified_visual_traits: list[str] = Field(default_factory=list, max_length=30)
    visual_verification_sources: list[str] = Field(default_factory=list, max_length=20)
    generation_provenance: ReplacementGenerationProvenance | None = None
    immutable_legacy_research: ImmutableLegacyResearchRecovery | None = None

    @model_validator(mode="after")
    def unique_split_targets(self) -> R4CandidateQaInput:
        if len(set(self.target_catalogue_item_ids)) != len(self.target_catalogue_item_ids):
            raise ValueError("split replacement CatalogueItem targets must be unique")
        return self


def r4_generation_packet(
    *, prototype_key: str, canonical_name: str, packet: dict[str, object]
) -> dict[str, object]:
    raw_aliases = packet.get("aliases", [])
    aliases = (
        [str(value) for value in raw_aliases if str(value).strip()]
        if isinstance(raw_aliases, list)
        else []
    )
    raw_prompt = packet.get("prompt")
    prompt = (
        apply_generation_instruction_block(raw_prompt)
        if isinstance(raw_prompt, str)
        else generation_instruction_block()
    )
    return {
        **packet,
        "packet_version": R4_PACKET_VERSION,
        "prototype_key": prototype_key,
        "source_canonical_identity": canonical_name,
        "display_names": prototype_display_labels(canonical_name, aliases),
        "aliases": aliases,
        "generation_template_version": R4_TEMPLATE_VERSION,
        "visual_standard_version": VISUAL_STANDARD_VERSION,
        "style_anchor": canonical_style_anchor(),
        "output_specification": canonical_output_specification(),
        "prompt": prompt,
        "orientation_contract": {
            "view": "three-quarter, driver side visible",
            "nose_canvas_side": "left",
            "rear_canvas_side": "right",
            "visible_vehicle_side": "driver",
            "camera_height": "approximately headlamp height",
            "complete_vehicle_visible": True,
            "horizontal_raster_mirroring_allowed": False,
        },
    }


def r4_qa_payload(
    *, prototype_key: str, assessment: R4CandidateQaInput, base_qa: dict[str, object]
) -> dict[str, object]:
    keys = {
        assessment.bindings.candidate_prototype_key,
        assessment.bindings.reference_prototype_key,
        assessment.bindings.media_prototype_key,
    }
    binding_consistent = keys == {prototype_key}
    orientation_pass = assessment.orientation.classification in {"canonical", "exempt"}
    semantic_pass = base_qa.get("recommendation") == "pass"
    passes = (
        binding_consistent
        and orientation_pass
        and assessment.front_fascia_correct
        and assessment.headlight_arrangement_correct
        and semantic_pass
    )
    raw_problems = base_qa.get("detected_problems", [])
    problems = list(raw_problems) if isinstance(raw_problems, list) else []
    if not binding_consistent:
        problems.append("candidate/reference/media prototype keys do not match the target")
    if not orientation_pass:
        problems.append("candidate does not meet the canonical nose-left orientation contract")
    if not assessment.front_fascia_correct:
        problems.append("front fascia is not verified as correct")
    if not assessment.headlight_arrangement_correct:
        problems.append("headlight arrangement is not verified as correct")
    return {
        **base_qa,
        "qa_version": "p3.6b-r4-qa-1",
        "recommendation": "pass" if passes else "fail",
        "detected_problems": sorted(set(str(value) for value in problems)),
        "r4": {
            "correction_kind": assessment.correction_kind,
            "correction_reason": assessment.correction_reason,
            "supersedes_media_id": str(assessment.supersedes_media_id),
            "target_catalogue_item_ids": [
                str(value) for value in assessment.target_catalogue_item_ids
            ],
            "orientation": assessment.orientation.model_dump(mode="json"),
            "bindings": assessment.bindings.model_dump(mode="json"),
            "binding_consistent": binding_consistent,
            "front_fascia_correct": assessment.front_fascia_correct,
            "headlight_arrangement_correct": assessment.headlight_arrangement_correct,
            "verified_visual_traits": assessment.verified_visual_traits,
            "visual_verification_sources": assessment.visual_verification_sources,
            "generation_provenance": (
                assessment.generation_provenance.model_dump(mode="json")
                if assessment.generation_provenance is not None
                else None
            ),
            "immutable_legacy_research": (
                assessment.immutable_legacy_research.model_dump(mode="json")
                if assessment.immutable_legacy_research is not None
                else None
            ),
            "visual_verification_rights_boundary": (
                "Verification-only URLs are not generation references and confer no reuse rights."
            ),
        },
    }
