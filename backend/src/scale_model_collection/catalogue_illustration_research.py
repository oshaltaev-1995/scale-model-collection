"""MVP research policy for prototype-illustration generation.

The durable P3.6B work graph already stores licence-qualified image inputs.  This
module adds the missing factual-research layer without creating a broad vehicle
ontology: ordinary web sources are retained only as lightweight verification
metadata, while generation inputs keep the existing licence and checksum gate.
"""

from __future__ import annotations

import ipaddress
from enum import StrEnum
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from scale_model_collection.catalogue_illustration_visual_standard import (
    VISUAL_STANDARD_VERSION,
    apply_generation_instruction_block,
    canonical_output_specification,
    canonical_style_anchor,
)

RESEARCH_DOSSIER_KEY = "prototype_research_v1"


class IllustrationSourceRole(StrEnum):
    GENERATION_INPUT = "generation_input"
    VISUAL_VERIFICATION_ONLY = "visual_verification_only"
    PUBLISHABLE_ASSET = "publishable_asset"


class IllustrationGenerationMode(StrEnum):
    LICENSED_VISUAL_CONDITIONING = "licensed_visual_conditioning"
    RESEARCH_GROUNDED_TEXT_ONLY = "research_grounded_text_only"


class VerificationSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["visual_verification_only"] = "visual_verification_only"
    url: str = Field(min_length=1, max_length=2048)
    title: str = Field(min_length=1, max_length=300)
    verified_characteristics: list[str] = Field(min_length=1, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("url")
    @classmethod
    def public_https_metadata_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("verification source must be a credential-free HTTPS URL")
        hostname = parsed.hostname.casefold().rstrip(".")
        if hostname == "localhost" or hostname.endswith(".localhost"):
            raise ValueError("verification source must identify a public page")
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            pass
        else:
            if not address.is_global:
                raise ValueError("verification source must identify a public page")
        return value


class PrototypeFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=120)
    production_era: str | None = Field(default=None, max_length=160)
    front_lamps: str | None = Field(default=None, max_length=200)
    grille: str | None = Field(default=None, max_length=300)
    bumper: str | None = Field(default=None, max_length=300)
    indicators: str | None = Field(default=None, max_length=200)
    rear_lamps: str | None = Field(default=None, max_length=200)
    roofline: str | None = Field(default=None, max_length=200)
    windows: str | None = Field(default=None, max_length=300)
    wheel_arches: str | None = Field(default=None, max_length=200)
    wheel_body_proportions: str | None = Field(default=None, max_length=300)
    canonical_view: str = Field(min_length=1, max_length=120)
    identity_notes: str = Field(min_length=1, max_length=1000)
    additional: dict[str, str] = Field(default_factory=dict)

    @field_validator("additional")
    @classmethod
    def bounded_additional_facts(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 20:
            raise ValueError("at most 20 additional prototype facts are allowed")
        if any(
            not key.strip() or len(key) > 80 or not fact.strip() or len(fact) > 300
            for key, fact in value.items()
        ):
            raise ValueError("additional prototype facts must be bounded and nonblank")
        return value


class VariantConflict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=500)
    status: Literal["resolved", "unresolved"]
    resolution: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def resolved_conflict_has_reason(self) -> VariantConflict:
        if self.status == "resolved" and not (self.resolution or "").strip():
            raise ValueError("a resolved variant conflict requires its resolution")
        return self


class SourceReleaseAnchor(BaseModel):
    """Exact catalogue-release context used to disambiguate represented geometry.

    Release pages and miniature photographs remain provenance-only metadata here;
    they are never generation inputs unless they separately pass the licensed
    reference pipeline.
    """

    model_config = ConfigDict(extra="forbid")

    publisher: str = Field(min_length=1, max_length=200)
    series: str | None = Field(default=None, max_length=200)
    issue_number: str | None = Field(default=None, max_length=100)
    article_number: str | None = Field(default=None, max_length=100)
    exact_release_title: str = Field(min_length=1, max_length=300)
    catalogue_url: str = Field(min_length=1, max_length=2048)
    release_image_url: str | None = Field(default=None, max_length=2048)
    visible_configuration_facts: list[str] = Field(min_length=1, max_length=30)
    full_size_prototype_identity: str = Field(min_length=1, max_length=300)
    historical_corroboration_urls: list[str] = Field(min_length=1, max_length=20)
    conflict_assessment: str | None = Field(default=None, max_length=1000)

    @field_validator("catalogue_url", "release_image_url")
    @classmethod
    def public_release_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return VerificationSource.public_https_metadata_url(value)

    @field_validator("historical_corroboration_urls")
    @classmethod
    def public_corroboration_urls(cls, value: list[str]) -> list[str]:
        return [VerificationSource.public_https_metadata_url(url) for url in value]

    @model_validator(mode="after")
    def exact_release_identifier_present(self) -> SourceReleaseAnchor:
        if not (self.article_number or self.issue_number):
            raise ValueError("source release requires an article number or issue number")
        return self


class PrototypeResearchDossier(BaseModel):
    """Small, adaptive factual record that gates generation without source-count quotas."""

    model_config = ConfigDict(extra="forbid")

    dossier_version: Literal["prototype-research-v1"] = "prototype-research-v1"
    prototype_key: str = Field(min_length=1, max_length=160)
    generation_input_views: list[str] = Field(default_factory=list, max_length=12)
    target_geometry_requirements: list[str] = Field(min_length=1, max_length=12)
    verified_geometry: list[str] = Field(min_length=1, max_length=12)
    verification_sources: list[VerificationSource] = Field(default_factory=list, max_length=30)
    source_release: SourceReleaseAnchor | None = None
    facts: PrototypeFacts
    variant_conflicts: list[VariantConflict] = Field(default_factory=list, max_length=20)
    unknown_visible_characteristics: list[str] = Field(default_factory=list, max_length=20)
    research_complete: bool
    owner_review_required: bool = False

    @field_validator(
        "generation_input_views",
        "target_geometry_requirements",
        "verified_geometry",
        "unknown_visible_characteristics",
    )
    @classmethod
    def normalized_unique_terms(cls, value: list[str]) -> list[str]:
        cleaned = [term.strip().casefold().replace(" ", "_") for term in value]
        if any(not term or len(term) > 80 for term in cleaned):
            raise ValueError("geometry terms must be bounded and nonblank")
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("geometry terms must be unique")
        return cleaned


class GenerationGateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed: bool
    reasons: list[str]
    missing_geometry: list[str]
    missing_fact_fields: list[str]
    generation_input_count: int = Field(ge=0)
    verification_source_count: int = Field(ge=0)
    generation_mode: IllustrationGenerationMode | None


TEXT_ONLY_FACTS_BY_GEOMETRY: dict[str, tuple[str, ...]] = {
    "front": ("front_lamps", "grille", "bumper", "indicators"),
    "rear": ("rear_lamps",),
    "roofline": ("roofline",),
    "left_side": ("windows", "wheel_body_proportions"),
    "right_side": ("windows", "wheel_body_proportions"),
}


def dossier_from_search_plan(search_plan: dict[str, object]) -> PrototypeResearchDossier | None:
    value = search_plan.get(RESEARCH_DOSSIER_KEY)
    if not isinstance(value, dict):
        return None
    return PrototypeResearchDossier.model_validate(value)


def evaluate_generation_gate(
    *,
    prototype_key: str,
    identity_confidence: str,
    dossier: PrototypeResearchDossier | None,
    selected_generation_inputs: int,
    generation_packet_ready: bool = True,
    source_release_required: bool = False,
) -> GenerationGateResult:
    """Require a complete conditioned or text-only packet; never infer missing details."""

    reasons: list[str] = []
    missing_geometry: list[str] = []
    missing_fact_fields: list[str] = []
    generation_mode = (
        IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING
        if selected_generation_inputs > 0
        else IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY
    )
    if identity_confidence == "review_required":
        reasons.append("prototype_identity_requires_review")
    if not generation_packet_ready:
        reasons.append("generation_packet_required")
    if dossier is None:
        reasons.append("prototype_research_required")
        return GenerationGateResult(
            allowed=False,
            reasons=reasons,
            missing_geometry=[],
            missing_fact_fields=[],
            generation_input_count=selected_generation_inputs,
            verification_source_count=0,
            generation_mode=None,
        )
    if dossier.prototype_key != prototype_key:
        reasons.append("research_dossier_target_mismatch")
    if not dossier.research_complete:
        reasons.append("research_not_complete")
    if dossier.owner_review_required:
        reasons.append("owner_reference_review_required")
    if source_release_required and dossier.source_release is None:
        reasons.append("source_release_anchor_required")
    missing_geometry = sorted(
        set(dossier.target_geometry_requirements) - set(dossier.verified_geometry)
    )
    if missing_geometry:
        reasons.append("target_geometry_unresolved")
    if dossier.unknown_visible_characteristics:
        reasons.append("visible_characteristics_unresolved")
    if generation_mode == IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY:
        if not dossier.verification_sources:
            reasons.append("visual_verification_source_required")
        required_fields = {
            field
            for geometry in dossier.target_geometry_requirements
            for field in TEXT_ONLY_FACTS_BY_GEOMETRY.get(geometry, ())
        }
        facts = dossier.facts.model_dump()
        missing_fact_fields = sorted(
            field for field in required_fields if not str(facts.get(field) or "").strip()
        )
        if missing_fact_fields:
            reasons.append("text_only_fact_record_incomplete")
    if any(conflict.status == "unresolved" for conflict in dossier.variant_conflicts):
        reasons.append("variant_conflict_unresolved")
    return GenerationGateResult(
        allowed=not reasons,
        reasons=reasons,
        missing_geometry=missing_geometry,
        missing_fact_fields=missing_fact_fields,
        generation_input_count=selected_generation_inputs,
        verification_source_count=len(dossier.verification_sources),
        generation_mode=generation_mode,
    )


def build_text_only_generation_packet(
    *,
    prototype_key: str,
    canonical_name: str,
    target_granularity: str,
    dossier: PrototypeResearchDossier,
    provider: str = "openai-built-in-imagegen",
    model: str = "configured-built-in-model",
) -> dict[str, object]:
    """Build a pixel-free packet from verified facts; reference URLs stay provenance only."""

    facts = dossier.facts.model_dump(exclude_none=True)
    visible_facts = [
        f"{key.replace('_', ' ')}: {value}"
        for key, value in facts.items()
        if key not in {"canonical_view", "identity_notes", "additional"}
    ]
    visible_facts.extend(
        f"{key.replace('_', ' ')}: {value}" for key, value in dossier.facts.additional.items()
    )
    release_lines: list[str] = []
    if dossier.source_release is not None:
        release = dossier.source_release
        release_identifier = release.article_number or release.issue_number
        release_lines = [
            f"Exact source release: {release.publisher}; {release.series or 'series unspecified'}; {release_identifier}; {release.exact_release_title}",
            "Release-specific visible configuration: "
            + "; ".join(release.visible_configuration_facts),
            f"Corroborated full-size prototype: {release.full_size_prototype_identity}",
            "Source-release pages and miniature pixels are visual-verification-only metadata and are not generation conditioning",
        ]
    style_anchor = canonical_style_anchor()
    prompt = apply_generation_instruction_block(
        "\n".join(
            [
                "Use case: product-mockup",
                "Asset type: proprietary OMA VERSTAS Collector Catalogue vehicle illustration",
                f"Primary request: create a historically recognizable illustration of {canonical_name}",
                f"Subject identity: {canonical_name}",
                f"Canonical view: {dossier.facts.canonical_view}",
                f"Style/medium: {style_anchor['rendering']}",
                f"Scene/backdrop: {style_anchor['background']}",
                f"Composition/framing: {style_anchor['framing']}",
                f"Lighting/mood: {style_anchor['lighting']}",
                "Constraints: use only the verified textual facts below for vehicle identity and geometry; do not invent uncertain panels, lamps, trim, badges, or lettering",
                "Constraints: no third-party image is supplied or permitted as visual conditioning",
                "Avoid: toy/diecast appearance, tuning, custom wheels, special liveries, damage, registration text, watermark, random text, or mirrored geometry",
                f"Verified visual facts: {'; '.join(visible_facts)}",
                *release_lines,
                f"Identity interpretation: {dossier.facts.identity_notes}",
                f"Identity granularity: {target_granularity}",
            ]
        )
    )
    return {
        "packet_version": "prototype-research-text-packet-v1",
        "vehicle_key": prototype_key,
        "canonical_vehicle_name": canonical_name,
        "target_granularity": target_granularity,
        "generation_mode": IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY,
        "visual_conditioning_used": False,
        "selected_references": [],
        "generation_provider": provider,
        "generation_model": model,
        "generation_template_version": "COLLECTOR_CATALOGUE_ILLUSTRATION_TEXT_V1",
        "visual_standard_version": VISUAL_STANDARD_VERSION,
        "source_roles": {
            "generation_inputs": [],
            "verification_sources": IllustrationSourceRole.VISUAL_VERIFICATION_ONLY,
            "output": IllustrationSourceRole.PUBLISHABLE_ASSET,
        },
        "prototype_research": dossier.model_dump(mode="json"),
        "verification_provenance": [
            source.model_dump(mode="json") for source in dossier.verification_sources
        ],
        "conditioning_contract": {
            "third_party_pixels_supplied": False,
            "verification_sources_are_metadata_only": True,
            "source_release_pixels_are_visual_verification_only": True,
        },
        "style_anchor": style_anchor,
        "output_specification": canonical_output_specification(),
        "prompt": prompt,
    }
