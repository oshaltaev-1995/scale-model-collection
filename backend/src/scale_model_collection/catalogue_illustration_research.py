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

RESEARCH_DOSSIER_KEY = "prototype_research_v1"


class IllustrationSourceRole(StrEnum):
    GENERATION_INPUT = "generation_input"
    VISUAL_VERIFICATION_ONLY = "visual_verification_only"
    PUBLISHABLE_ASSET = "publishable_asset"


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
    front_lamps: str | None = Field(default=None, max_length=200)
    grille: str | None = Field(default=None, max_length=300)
    indicators: str | None = Field(default=None, max_length=200)
    rear_lamps: str | None = Field(default=None, max_length=200)
    roofline: str | None = Field(default=None, max_length=200)
    wheel_arches: str | None = Field(default=None, max_length=200)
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


class PrototypeResearchDossier(BaseModel):
    """Small, adaptive factual record that gates generation without source-count quotas."""

    model_config = ConfigDict(extra="forbid")

    dossier_version: Literal["prototype-research-v1"] = "prototype-research-v1"
    prototype_key: str = Field(min_length=1, max_length=160)
    generation_input_views: list[str] = Field(default_factory=list, max_length=12)
    target_geometry_requirements: list[str] = Field(min_length=1, max_length=12)
    verified_geometry: list[str] = Field(min_length=1, max_length=12)
    verification_sources: list[VerificationSource] = Field(default_factory=list, max_length=30)
    facts: PrototypeFacts
    variant_conflicts: list[VariantConflict] = Field(default_factory=list, max_length=20)
    research_complete: bool
    owner_review_required: bool = False

    @field_validator("generation_input_views", "target_geometry_requirements", "verified_geometry")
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
    generation_input_count: int = Field(ge=0)
    verification_source_count: int = Field(ge=0)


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
) -> GenerationGateResult:
    """Require licensed input plus complete factual geometry; never infer missing details."""

    reasons: list[str] = []
    missing_geometry: list[str] = []
    if identity_confidence == "review_required":
        reasons.append("prototype_identity_requires_review")
    if selected_generation_inputs < 1:
        reasons.append("generation_input_required")
    if not generation_packet_ready:
        reasons.append("generation_packet_required")
    if dossier is None:
        reasons.append("prototype_research_required")
        return GenerationGateResult(
            allowed=False,
            reasons=reasons,
            missing_geometry=[],
            generation_input_count=selected_generation_inputs,
            verification_source_count=0,
        )
    if dossier.prototype_key != prototype_key:
        reasons.append("research_dossier_target_mismatch")
    if not dossier.research_complete:
        reasons.append("research_not_complete")
    if dossier.owner_review_required:
        reasons.append("owner_reference_review_required")
    missing_geometry = sorted(
        set(dossier.target_geometry_requirements) - set(dossier.verified_geometry)
    )
    if missing_geometry:
        reasons.append("target_geometry_unresolved")
    if any(conflict.status == "unresolved" for conflict in dossier.variant_conflicts):
        reasons.append("variant_conflict_unresolved")
    return GenerationGateResult(
        allowed=not reasons,
        reasons=reasons,
        missing_geometry=missing_geometry,
        generation_input_count=selected_generation_inputs,
        verification_source_count=len(dossier.verification_sources),
    )
