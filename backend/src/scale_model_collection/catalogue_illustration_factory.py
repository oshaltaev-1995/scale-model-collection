"""Production P3.6B prototype-illustration planning, provenance, and import.

The factory deliberately models only illustration work. Catalogue release identity remains in
``CatalogueItem`` and publication remains in the P3.6 ``CatalogueMedia`` lifecycle.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlparse
from uuid import UUID, uuid5

from PIL import Image, ImageChops, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_illustration_poc import SemanticQaInput, evaluate_candidate
from scale_model_collection.catalogue_illustration_r4 import (
    R4_TEMPLATE_VERSION,
    ImmutableLegacyResearchRecovery,
    R4CandidateQaInput,
    r4_generation_packet,
    r4_qa_payload,
)
from scale_model_collection.catalogue_illustration_research import (
    RESEARCH_DOSSIER_KEY,
    GenerationGateResult,
    IllustrationGenerationMode,
    IllustrationSourceRole,
    PrototypeResearchDossier,
    build_text_only_generation_packet,
    dossier_from_search_plan,
    evaluate_generation_gate,
)
from scale_model_collection.catalogue_illustration_resolution import (
    PrototypeResolution,
    resolve_source_title,
)
from scale_model_collection.catalogue_media import catalogue_media_keys, review_row
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationPlanningStatus,
    CatalogueIllustrationReference,
    CatalogueIllustrationStatus,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueMedia,
    CatalogueMediaContentKind,
    CatalogueMediaDerivative,
    CatalogueMediaRightsBasis,
    CatalogueMediaStatus,
    CatalogueSource,
    JobStatus,
    User,
    UserStatus,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import ObjectStorage

FACTORY_NAMESPACE = UUID("899ae699-334f-42a0-80ed-8aac074a17a7")
FACTORY_RIGHTS_VERSION = "catalogue-prototype-illustration-v1"
MAX_ATTEMPTS = 3
MAX_RECORDED_ATTEMPTS = 99
CAMPAIGN_REVIEW_ACTION = "catalogue_illustration.assistant_campaign_review"
CAMPAIGN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$")
ALLOWED_REFERENCE_LICENCES = frozenset({"public-domain", "cc0", "cc-by"})
ALLOWED_REFERENCE_HOSTS = frozenset(
    {"commons.wikimedia.org", "upload.wikimedia.org", "thumb.wikimedia.org"}
)
GENERIC_CORRECTION_REQUESTS = frozenset(
    {
        "make the car more accurate",
        "make it more accurate",
        "improve accuracy",
        "fix the car",
        "сделай машину точнее",
        "исправь машину",
    }
)


class FactoryError(RuntimeError):
    """Stable operator-visible factory failure."""


class ProductionTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_key: str = Field(min_length=1, max_length=120)
    match: str = Field(min_length=1, max_length=500)
    granularity: Literal["exact_modification", "base_vehicle", "vehicle_family"]


class ProductionEvidencePaths(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_state: str
    revision_state: str
    sanitized_manifest: str
    generation_template: str
    reference_qa_version: str
    candidate_qa_version: str
    batch_qa_version: str


class ProductionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest_version: str
    planner_version: str
    identity_manifest: str
    evidence: ProductionEvidencePaths
    targets: list[ProductionTarget] = Field(min_length=1)

    @model_validator(mode="after")
    def stable_target_keys(self) -> ProductionManifest:
        keys = [row.vehicle_key for row in self.targets]
        if len(keys) != len(set(keys)):
            raise ValueError("production target keys must be unique")
        for row in self.targets:
            re.compile(row.match, re.IGNORECASE)
        return self


@dataclass(frozen=True)
class FactoryPaths:
    repository: Path
    manifest: Path
    identity_manifest: Path
    baseline_state: Path
    revision_state: Path
    sanitized_manifest: Path
    baseline_artifacts: Path
    revision_artifacts: Path


@dataclass(frozen=True)
class PlannedItem:
    item_id: UUID
    target_key: str | None
    status: str
    granularity: str | None
    source_key: str | None
    source_record_key: str | None
    unresolved_reason: str | None


@dataclass(frozen=True)
class PlanResult:
    scanned: int
    target_items: int
    unresolved_items: int
    unique_targets: int
    created_jobs: int
    superseded_jobs: int
    created_item_plans: int
    changed_item_plans: int
    dry_run: bool


@dataclass(frozen=True)
class ImportResult:
    jobs: int
    references: int
    selected_references: int
    attempts: int
    media_candidates: int
    already_present: int
    dry_run: bool


@dataclass(frozen=True)
class CampaignReviewResult:
    prototype_key: str
    attempt_number: int
    media_id: UUID
    decision: str
    reviewer_type: str
    reviewer_user_id: UUID
    campaign_id: str
    coverage_gain: int
    evidence_fingerprint: str
    already_recorded: bool
    dry_run: bool


@dataclass(frozen=True)
class CandidateImportResult:
    prototype_key: str
    attempt_number: int
    recommendation: str
    total_score: int
    media_candidate: bool
    already_present: bool
    dry_run: bool


@dataclass(frozen=True)
class ReplacementImportResult:
    prototype_key: str
    attempt_number: int
    recommendation: str
    total_score: int
    media_candidate: bool
    replaced_media_id: UUID
    replacement_media_id: UUID | None
    already_present: bool
    dry_run: bool


@dataclass(frozen=True)
class ReconcileResult:
    inspected: int
    changed: int
    dry_run: bool


@dataclass(frozen=True)
class ResearchRecordResult:
    prototype_key: str
    generation_allowed: bool
    reasons: tuple[str, ...]
    missing_geometry: tuple[str, ...]
    missing_fact_fields: tuple[str, ...]
    generation_inputs: int
    verification_sources: int
    generation_mode: str | None
    status: str
    dry_run: bool


def deterministic_id(kind: str, key: str) -> UUID:
    return uuid5(FACTORY_NAMESPACE, f"{kind}:{key}")


def load_factory(repository: Path, manifest_path: Path) -> tuple[ProductionManifest, FactoryPaths]:
    manifest = ProductionManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    reference_root = manifest_path.parent
    baseline_state = repository / manifest.evidence.baseline_state
    revision_state = repository / manifest.evidence.revision_state
    paths = FactoryPaths(
        repository=repository,
        manifest=manifest_path,
        identity_manifest=reference_root / manifest.identity_manifest,
        baseline_state=baseline_state,
        revision_state=revision_state,
        sanitized_manifest=repository / manifest.evidence.sanitized_manifest,
        baseline_artifacts=baseline_state.parent,
        revision_artifacts=revision_state.parent,
    )
    if not paths.identity_manifest.is_file():
        raise FactoryError(
            f"production identity manifest is unavailable: {paths.identity_manifest.name}"
        )
    return manifest, paths


def _identity_specs(paths: FactoryPaths) -> dict[str, dict[str, object]]:
    value = cast(dict[str, Any], json.loads(paths.identity_manifest.read_text(encoding="utf-8")))
    return {str(row["key"]): cast(dict[str, object], row) for row in value["vehicles"]}


def _state(path: Path) -> dict[str, dict[str, object]]:
    value = cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))
    return {str(row["vehicle_key"]): cast(dict[str, object], row) for row in value["vehicles"]}


def _compact_reference(value: Mapping[str, object]) -> dict[str, object]:
    licence = cast(dict[str, object], value["licence"])
    return {
        "source_system": value["source_system"],
        "source_page_url": value["source_page_url"],
        "original_file_url": value["original_file_url"],
        "retrieval_url": value.get("retrieval_url"),
        "creator": value.get("creator"),
        "licence": {
            "identifier": licence["identifier"],
            "name": licence["name"],
            "url": licence["url"],
            "author": licence.get("author"),
            "attribution_text": licence.get("attribution_text"),
        },
        "retrieved_at": value["retrieved_at"],
        "width": value["width"],
        "height": value["height"],
        "mime_type": value["mime_type"],
        "checksum": value["checksum"],
        "matching_confidence": value.get("matching_confidence"),
    }


def sanitized_closed_evidence(
    manifest: ProductionManifest, paths: FactoryPaths
) -> dict[str, object]:
    """Remove downloaded bytes and bulky source payloads from the closed-run evidence."""

    identities = _identity_specs(paths)
    baseline = _state(paths.baseline_state)
    revision = _state(paths.revision_state)
    revision_root = cast(
        dict[str, object], json.loads(paths.revision_state.read_text(encoding="utf-8"))
    )
    targets: list[dict[str, object]] = []
    for target in manifest.targets:
        packet, references, attempts, selected, root_selector = _evidence_for_target(
            target.vehicle_key, baseline, revision
        )
        selected_checksums = {
            str(row.get("checksum"))
            for row in cast(list[dict[str, object]], packet.get("selected_references", []))
        }
        assessments = {
            str(row.get("candidate_checksum")): row
            for row in cast(list[dict[str, object]], packet.get("reference_assessments", []))
        }
        compact_packet = dict(packet)
        compact_packet["selected_references"] = [
            _compact_reference(row)
            for row in cast(list[dict[str, object]], packet.get("selected_references", []))
        ]
        targets.append(
            {
                "vehicle_key": target.vehicle_key,
                "identity": identities[target.vehicle_key],
                "granularity": target.granularity,
                "generation_packet": compact_packet,
                "discovery_counts": revision[target.vehicle_key].get("discovery_counts", {}),
                "warnings": revision[target.vehicle_key].get("warnings", []),
                "references": [
                    {
                        **_compact_reference(row),
                        "selected": str(row.get("checksum")) in selected_checksums,
                        "visual_qa": assessments.get(str(row.get("checksum"))),
                    }
                    for row in references
                    if str(row.get("checksum")) in selected_checksums
                ],
                "attempts": attempts,
                "selected_attempt": selected,
                "artifact_root": str(root_selector),
            }
        )
    return {
        "evidence_version": "p3.6b-production-evidence-1",
        "source_manifest_version": manifest.manifest_version,
        "generation_template": manifest.evidence.generation_template,
        "batch_qa": revision_root.get("batch_consistency"),
        "targets": targets,
    }


def _sanitized_document(paths: FactoryPaths) -> dict[str, object]:
    if not paths.sanitized_manifest.is_file():
        raise FactoryError(
            f"sanitized production evidence is unavailable: {paths.sanitized_manifest.name}"
        )
    return cast(
        dict[str, object],
        json.loads(paths.sanitized_manifest.read_text(encoding="utf-8")),
    )


def _sanitized_targets(paths: FactoryPaths) -> dict[str, dict[str, object]]:
    value = _sanitized_document(paths)
    return {str(row["vehicle_key"]): row for row in cast(list[dict[str, object]], value["targets"])}


def normalize_for_planning(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    return re.sub(r"\s+", " ", normalized).strip()


def resolve_target(
    name: str, prototype_model: str | None, targets: Sequence[ProductionTarget]
) -> str | None:
    """Return a target only when exactly one curated rule matches the Catalogue facts."""

    candidate = normalize_for_planning(" ".join(filter(None, [name, prototype_model])))
    matches = [row.vehicle_key for row in targets if re.search(row.match, candidate, re.IGNORECASE)]
    return matches[0] if len(matches) == 1 else None


def validate_reference_licence(
    identifier: str, attribution_text: str | None, licence_url: str | None = None
) -> None:
    if identifier not in ALLOWED_REFERENCE_LICENCES:
        raise FactoryError(f"reference licence is not production-eligible: {identifier}")
    if identifier == "cc-by" and not (attribution_text or "").strip():
        raise FactoryError("CC BY reference is missing attribution")
    if licence_url is not None and not licence_url.startswith(("https://", "http://")):
        raise FactoryError("reference licence URL is missing or invalid")


def validate_reference_url(value: object) -> str:
    url = str(value or "")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_REFERENCE_HOSTS:
        raise FactoryError("reference URL is outside the production HTTPS host allowlist")
    return url


def clean_credit(value: object, *, fallback: str, maximum_length: int) -> str:
    """Keep human credit text while removing Commons template CSS leakage."""

    credit = html.unescape(str(value or ""))
    if ".mw-parser-output" in credit and "}}" in credit:
        credit = credit.rsplit("}}", maxsplit=1)[1]
    credit = re.sub(r"<[^>]+>", " ", credit)
    credit = re.sub(r"\s+", " ", credit).strip() or fallback
    if len(credit) > maximum_length:
        return fallback
    return credit


def _evidence_for_target(
    vehicle_key: str,
    baseline: Mapping[str, dict[str, object]],
    revision: Mapping[str, dict[str, object]],
) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]], int | None, Path]:
    base = baseline[vehicle_key]
    revised = revision[vehicle_key]
    packet = cast(dict[str, object] | None, revised.get("packet_v2"))
    if packet is None:
        raise FactoryError(f"{vehicle_key} has no production V2 packet")
    revised_attempts = cast(list[dict[str, object]], revised.get("attempts", []))
    base_attempts = cast(list[dict[str, object]], base.get("attempts", []))
    if revised_attempts:
        attempts = revised_attempts
        selected = cast(int | None, revised.get("selected_attempt"))
        root_selector = Path("r1")
    else:
        attempts = base_attempts
        selected = cast(int | None, base.get("selected_attempt"))
        root_selector = Path("baseline")
    references = [
        cast(dict[str, object], row["candidate"])
        for row in cast(list[dict[str, object]], revised.get("reference_candidates", []))
    ]
    if not references:
        references = cast(list[dict[str, object]], base.get("references", []))
    return packet, references, attempts, selected, root_selector


async def _source_refs(session: AsyncSession) -> dict[UUID, tuple[str, str]]:
    rows = (
        await session.execute(
            select(
                CatalogueItemSourceLink.catalogue_item_id,
                CatalogueSource.source_key,
                CatalogueItemSourceLink.source_record_key,
            )
            .join(CatalogueSource, CatalogueSource.id == CatalogueItemSourceLink.source_id)
            .order_by(
                CatalogueItemSourceLink.catalogue_item_id,
                CatalogueSource.source_key,
                CatalogueItemSourceLink.source_record_key,
            )
        )
    ).all()
    result: dict[UUID, tuple[str, str]] = {}
    for item_id, source_key, source_record_key in rows:
        result.setdefault(item_id, (source_key, source_record_key))
    return result


async def build_plan(
    session: AsyncSession,
    manifest: ProductionManifest,
    paths: FactoryPaths,
    *,
    apply: bool,
) -> PlanResult:
    evidence_document = _sanitized_document(paths)
    evidence = {
        str(row["vehicle_key"]): row
        for row in cast(list[dict[str, object]], evidence_document["targets"])
    }
    batch_qa = cast(dict[str, object] | None, evidence_document.get("batch_qa"))
    identities = {key: cast(dict[str, object], row["identity"]) for key, row in evidence.items()}
    target_by_key = {row.vehicle_key: row for row in manifest.targets}
    if set(target_by_key) != set(identities):
        raise FactoryError("production and identity manifests have different target sets")
    source_refs = await _source_refs(session)
    items = list(
        await session.scalars(
            select(CatalogueItem)
            .where(CatalogueItem.merged_into_id.is_(None))
            .order_by(CatalogueItem.id)
        )
    )
    planned: list[PlannedItem] = []
    expanded: dict[str, PrototypeResolution] = {}
    for item in items:
        target_key = resolve_target(item.name, item.prototype_model, manifest.targets)
        source_ref = source_refs.get(item.id)
        target = target_by_key.get(target_key or "")
        resolution: PrototypeResolution | None = None
        source_resolution = resolve_source_title(
            source_key=source_ref[0] if source_ref else None,
            name=item.name,
            prototype_model=item.prototype_model,
            source_record_key=source_ref[1] if source_ref else None,
        )
        if source_resolution.prototype_key is not None and source_resolution.parser.startswith(
            "source-release-index-v1:"
        ):
            # Independently verified issue/article mappings outrank a broad legacy
            # manifest family match. This is the source-release-first identity gate.
            resolution = source_resolution
            target_key = resolution.prototype_key
            target = None
        elif target_key is None:
            resolution = source_resolution
        if target is None and resolution is not None:
            if target_key is None:
                target_key = resolution.prototype_key
            if target_key is not None:
                previous_resolution = expanded.get(target_key)
                if previous_resolution is None or (resolution.canonical_name or "") < (
                    previous_resolution.canonical_name or ""
                ):
                    expanded[target_key] = resolution
        planned.append(
            PlannedItem(
                item_id=item.id,
                target_key=target_key,
                status=(
                    CatalogueIllustrationPlanningStatus.TARGETED
                    if target_key
                    else CatalogueIllustrationPlanningStatus.IDENTITY_REVIEW_REQUIRED
                ),
                granularity=(
                    target.granularity if target else resolution.granularity if resolution else None
                ),
                source_key=source_ref[0] if source_ref else None,
                source_record_key=source_ref[1] if source_ref else None,
                unresolved_reason=(
                    None
                    if target_key
                    else resolution.unresolved_reason
                    if resolution
                    else "identity_resolution_not_attempted"
                ),
            )
        )
    item_by_id = {item.id: item for item in items}
    source_releases_by_target: dict[str, list[dict[str, object]]] = {}
    for candidate in planned:
        if not candidate.target_key or not candidate.source_key:
            continue
        item = item_by_id[candidate.item_id]
        release: dict[str, object] = {
            "source_key": candidate.source_key,
            "source_record_key": candidate.source_record_key,
            "article_number": item.article_number,
            "issue_number": item.issue_number,
            "exact_release_title": item.name,
        }
        bucket = source_releases_by_target.setdefault(candidate.target_key, [])
        if release not in bucket:
            bucket.append(release)
    target_keys = sorted({row.target_key for row in planned if row.target_key})
    existing_jobs = {
        row.prototype_key: row
        for row in await session.scalars(
            select(CatalogueIllustrationJob).where(
                CatalogueIllustrationJob.prototype_key.in_(target_keys)
            )
        )
    }
    existing_plans = {
        row.catalogue_item_id: row
        for row in await session.scalars(select(CatalogueIllustrationItemPlan))
    }
    created_jobs = 0
    created_plans = 0
    changed_plans = 0
    jobs = dict(existing_jobs)
    for key in target_keys:
        target = target_by_key.get(key)
        if target is not None:
            identity = identities[key]
            evidence_row = evidence[key]
            packet = cast(dict[str, object], evidence_row["generation_packet"])
            attempts = cast(list[dict[str, object]], evidence_row["attempts"])
            selected = cast(int | None, evidence_row.get("selected_attempt"))
            status = (
                CatalogueIllustrationStatus.GENERATION_READY
                if selected is not None and attempts
                else CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
            )
            confidence = str(identity["resolution_confidence"])
            granularity: str = target.granularity
            canonical_name = str(identity["canonical_name"])
            diagnostics = {
                "source": "closed-p3.6a-r1",
                "identity_resolved": True,
                "commons_exact_complete": True,
                "commons_aliases_complete": True,
                "commons_category_complete": True,
                "primary_page_verification": True,
                "openverse_supplementary": True,
                "counts": evidence_row.get("discovery_counts", {}),
                "warnings": evidence_row.get("warnings", []),
            }
            search_plan = {
                "qid": identity.get("qid"),
                "commons_category": identity.get("commons_category"),
                "aliases": identity.get("aliases", []),
                "canonical_name": canonical_name,
            }
        else:
            resolution = expanded[key]
            if resolution.canonical_name is None or resolution.granularity is None:
                raise FactoryError("expanded resolution is incomplete")
            canonical_name = resolution.canonical_name
            confidence = resolution.identity_confidence or "high"
            granularity = resolution.granularity
            packet = None
            selected = None
            status = CatalogueIllustrationStatus.PLANNED
            search_plan = {
                "qid": None,
                "commons_category": None,
                "aliases": list(resolution.aliases),
                "canonical_name": canonical_name,
                "production_period": resolution.production_period,
                "manufacturer": resolution.manufacturer,
                "model": resolution.model,
                "body_type": resolution.body_type,
                "resolver": resolution.parser,
            }
            diagnostics = {
                "source": "catalogue-source-title",
                "identity_resolved": True,
                "commons_exact_complete": False,
                "commons_aliases_complete": False,
                "commons_category_complete": False,
                "primary_page_verification": False,
                "openverse_supplementary": False,
                "counts": {},
                "warnings": [],
            }
        source_releases = source_releases_by_target.get(key, [])
        if source_releases:
            search_plan = {
                **search_plan,
                "source_release_required": True,
                "source_releases": source_releases,
                "source_release_policy": "source-release-first-v1",
            }
        row = jobs.get(key)
        if row is None:
            row = CatalogueIllustrationJob(
                id=deterministic_id("job", key),
                prototype_key=key,
                canonical_name=canonical_name,
                normalized_identity=normalize_catalogue_name(canonical_name, maximum_length=300)[1],
                identity_confidence=confidence,
                target_granularity=granularity,
                status=status,
                manifest_version=manifest.manifest_version,
                planner_version=manifest.planner_version,
                search_plan_json=search_plan,
                discovery_diagnostics_json=diagnostics,
                generation_packet_json=packet,
                batch_qa_json=batch_qa,
                selected_attempt_number=selected,
            )
            jobs[key] = row
            created_jobs += 1
            if apply:
                session.add(row)
        elif apply:
            # Batch QA is immutable closed-run provenance and can be repaired without
            # rewinding a moderation/publication state.
            row.batch_qa_json = batch_qa
            if row.status not in {
                CatalogueIllustrationStatus.PUBLISHED,
                CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
                CatalogueIllustrationStatus.REJECTED,
            }:
                row.manifest_version = manifest.manifest_version
                row.planner_version = manifest.planner_version
                row.canonical_name = canonical_name
                row.normalized_identity = normalize_catalogue_name(
                    canonical_name, maximum_length=300
                )[1]
                row.identity_confidence = confidence
                row.target_granularity = granularity
                existing_research = row.search_plan_json.get(RESEARCH_DOSSIER_KEY)
                row.search_plan_json = {
                    **search_plan,
                    **(
                        {RESEARCH_DOSSIER_KEY: existing_research}
                        if isinstance(existing_research, dict)
                        else {}
                    ),
                }
                if target is not None:
                    row.discovery_diagnostics_json = diagnostics
                    existing_packet = row.generation_packet_json or {}
                    row.generation_packet_json = {
                        **cast(dict[str, object], packet),
                        **(
                            {"source_roles": existing_packet["source_roles"]}
                            if "source_roles" in existing_packet
                            else {}
                        ),
                        **(
                            {"prototype_research": existing_packet["prototype_research"]}
                            if "prototype_research" in existing_packet
                            else {}
                        ),
                    }
                    row.selected_attempt_number = selected
                    if not isinstance(existing_research, dict) or row.status == (
                        CatalogueIllustrationStatus.SUPERSEDED
                    ):
                        row.status = status
                elif row.status in {
                    CatalogueIllustrationStatus.PLANNED,
                    CatalogueIllustrationStatus.SUPERSEDED,
                }:
                    # A repeat planning pass may refresh unresolved source metadata,
                    # and a target restored by a revised resolver must be reactivated. It
                    # must never rewind live discovery, assessment, generation, or moderation
                    # evidence for a source-resolved target.
                    row.discovery_diagnostics_json = diagnostics
                    row.generation_packet_json = packet
                    row.selected_attempt_number = selected
                    row.status = status
    if apply:
        await session.flush()
    superseded_jobs = 0
    for row in await session.scalars(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.status == CatalogueIllustrationStatus.PLANNED
        )
    ):
        if row.prototype_key not in target_keys:
            superseded_jobs += 1
            if apply:
                row.status = CatalogueIllustrationStatus.SUPERSEDED
    if apply:
        await session.flush()
    for candidate in planned:
        current = existing_plans.get(candidate.item_id)
        job = jobs.get(candidate.target_key or "")
        planning_status = (
            CatalogueIllustrationPlanningStatus.COVERED
            if job is not None and job.status == CatalogueIllustrationStatus.PUBLISHED
            else candidate.status
        )
        values = (
            job.id if job else None,
            planning_status,
            candidate.granularity,
            candidate.source_key,
            candidate.source_record_key,
            manifest.planner_version,
            candidate.unresolved_reason,
        )
        if current is None:
            created_plans += 1
            if apply:
                session.add(
                    CatalogueIllustrationItemPlan(
                        id=deterministic_id("item-plan", str(candidate.item_id)),
                        catalogue_item_id=candidate.item_id,
                        original_catalogue_item_id=candidate.item_id,
                        illustration_job_id=values[0],
                        planning_status=values[1],
                        coverage_granularity=values[2],
                        source_key=values[3],
                        source_record_key=values[4],
                        planner_version=values[5],
                        unresolved_reason=values[6],
                    )
                )
        else:
            old = (
                current.illustration_job_id,
                current.planning_status,
                current.coverage_granularity,
                current.source_key,
                current.source_record_key,
                current.planner_version,
                current.unresolved_reason,
            )
            if old != values:
                changed_plans += 1
                if apply:
                    (
                        current.illustration_job_id,
                        current.planning_status,
                        current.coverage_granularity,
                        current.source_key,
                        current.source_record_key,
                        current.planner_version,
                        current.unresolved_reason,
                    ) = values
    if apply:
        await session.flush()
    return PlanResult(
        scanned=len(items),
        target_items=sum(row.target_key is not None for row in planned),
        unresolved_items=sum(row.target_key is None for row in planned),
        unique_targets=len(target_keys),
        created_jobs=created_jobs,
        superseded_jobs=superseded_jobs,
        created_item_plans=created_plans,
        changed_item_plans=changed_plans,
        dry_run=not apply,
    )


def _reference_rows(
    packet: Mapping[str, object], references: Sequence[dict[str, object]]
) -> list[tuple[dict[str, object], bool, dict[str, object] | None]]:
    selected = {
        str(row.get("checksum"))
        for row in cast(list[dict[str, object]], packet.get("selected_references", []))
    }
    assessments = {
        str(row.get("candidate_checksum")): row
        for row in cast(list[dict[str, object]], packet.get("reference_assessments", []))
    }
    return [
        (row, str(row.get("checksum")) in selected, assessments.get(str(row.get("checksum"))))
        for row in references
    ]


def _attempt_path(
    paths: FactoryPaths, root_selector: Path, vehicle_key: str, attempt: Mapping[str, object]
) -> Path:
    relative = Path(str(attempt["candidate_path"]))
    root = paths.revision_artifacts if root_selector == Path("r1") else paths.baseline_artifacts
    path = (root / relative).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        raise FactoryError(f"candidate path is unavailable or outside artifacts: {vehicle_key}")
    return path


def _candidate_metadata(path: Path) -> tuple[bytes, int, int, int, str]:
    body = path.read_bytes()
    with Image.open(path) as image:
        image.load()
        if image.format != "PNG":
            raise FactoryError("production candidate must be PNG")
        width, height = image.size
    return hashlib.sha256(body).digest(), len(body), width, height, "image/png"


def validate_correction_instructions(
    instructions: Sequence[str], *, attempt_number: int
) -> list[str]:
    """Require retries to state bounded, evidence-directed differences."""

    cleaned = [" ".join(value.split()) for value in instructions]
    if len(cleaned) > 5 or any(not value or len(value) > 500 for value in cleaned):
        raise FactoryError("correction instructions must be nonblank and bounded")
    if attempt_number > 1 and not cleaned:
        raise FactoryError("a retry requires evidence-directed correction instructions")
    if any(value.casefold().rstrip(".! ") in GENERIC_CORRECTION_REQUESTS for value in cleaned):
        raise FactoryError("generic correction instructions are not sufficient factual evidence")
    return cleaned


def workload_readiness_bucket(gate: GenerationGateResult, *, dossier_present: bool) -> str:
    """Map a gate result to one mutually exclusive operator workload bucket."""

    if gate.allowed:
        return (
            "licensed_visual_conditioning_ready"
            if gate.generation_mode == IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING
            else "research_grounded_text_only_ready"
        )
    if not dossier_present or any(
        reason
        in {
            "prototype_research_required",
            "research_not_complete",
            "target_geometry_unresolved",
            "visual_verification_source_required",
            "visible_characteristics_unresolved",
            "text_only_fact_record_incomplete",
            "source_release_anchor_required",
        }
        for reason in gate.reasons
    ):
        return "needs_factual_dossier"
    return "genuinely_blocked"


async def _selected_generation_input_count(session: AsyncSession, job_id: UUID) -> int:
    """Count only licence-qualified, visually passed references selected for conditioning."""

    rows = list(
        await session.scalars(
            select(CatalogueIllustrationReference).where(
                CatalogueIllustrationReference.illustration_job_id == job_id,
                CatalogueIllustrationReference.selected.is_(True),
            )
        )
    )
    return sum(
        row.licence_identifier in ALLOWED_REFERENCE_LICENCES
        and cast(dict[str, object], row.visual_qa_json or {}).get("recommendation") == "pass"
        for row in rows
    )


async def record_research_dossier(
    session: AsyncSession,
    *,
    prototype_key: str,
    dossier: PrototypeResearchDossier,
    apply: bool,
) -> ResearchRecordResult:
    """Record factual research and derive the generation gate without fetching source bytes."""

    job = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == prototype_key
        )
    )
    if job is None:
        raise FactoryError("unknown prototype key")
    if dossier.prototype_key != prototype_key:
        raise FactoryError("research dossier does not match the prototype target")
    if job.status in {
        CatalogueIllustrationStatus.PUBLISHED,
        CatalogueIllustrationStatus.REJECTED,
        CatalogueIllustrationStatus.SUPERSEDED,
        CatalogueIllustrationStatus.GENERATED,
        CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
    }:
        raise FactoryError("reviewed or generated illustration evidence is immutable")
    generation_inputs = await _selected_generation_input_count(session, job.id)
    prospective_text_packet = generation_inputs == 0
    gate = evaluate_generation_gate(
        prototype_key=job.prototype_key,
        identity_confidence=job.identity_confidence,
        dossier=dossier,
        selected_generation_inputs=generation_inputs,
        generation_packet_ready=job.generation_packet_json is not None or prospective_text_packet,
        source_release_required=bool(job.search_plan_json.get("source_release_required")),
    )
    next_status = (
        CatalogueIllustrationStatus.GENERATION_READY
        if gate.allowed
        else CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
    )
    if apply:
        job.search_plan_json = {
            **job.search_plan_json,
            "prototype_research_v1": dossier.model_dump(mode="json"),
        }
        if prospective_text_packet and gate.allowed:
            job.generation_packet_json = build_text_only_generation_packet(
                prototype_key=job.prototype_key,
                canonical_name=job.canonical_name,
                target_granularity=job.target_granularity,
                dossier=dossier,
            )
        elif prospective_text_packet:
            job.generation_packet_json = None
        elif job.generation_packet_json is not None:
            job.generation_packet_json = {
                **job.generation_packet_json,
                "generation_mode": IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING,
                "visual_conditioning_used": True,
                "source_roles": {
                    "generation_inputs": IllustrationSourceRole.GENERATION_INPUT,
                    "verification_sources": IllustrationSourceRole.VISUAL_VERIFICATION_ONLY,
                    "output": IllustrationSourceRole.PUBLISHABLE_ASSET,
                },
                "prototype_research": dossier.model_dump(mode="json"),
            }
        job.status = next_status
        job.unresolved_reason = None if gate.allowed else gate.reasons[0]
        await session.flush()
    return ResearchRecordResult(
        prototype_key=prototype_key,
        generation_allowed=gate.allowed,
        reasons=tuple(gate.reasons),
        missing_geometry=tuple(gate.missing_geometry),
        missing_fact_fields=tuple(gate.missing_fact_fields),
        generation_inputs=generation_inputs,
        verification_sources=len(dossier.verification_sources),
        generation_mode=gate.generation_mode,
        status=next_status,
        dry_run=not apply,
    )


async def generation_gate_for_job(
    session: AsyncSession, job: CatalogueIllustrationJob
) -> GenerationGateResult:
    return evaluate_generation_gate(
        prototype_key=job.prototype_key,
        identity_confidence=job.identity_confidence,
        dossier=dossier_from_search_plan(job.search_plan_json),
        selected_generation_inputs=await _selected_generation_input_count(session, job.id),
        generation_packet_ready=job.generation_packet_json is not None,
        source_release_required=bool(job.search_plan_json.get("source_release_required")),
    )


def _is_horizontal_raster_mirror(candidate_path: Path, source_body: bytes) -> bool:
    """Reject the prohibited pixel-mirror shortcut regardless of PNG encoding metadata."""

    with Image.open(candidate_path) as candidate_image, Image.open(BytesIO(source_body)) as source:
        candidate = candidate_image.convert("RGB")
        mirrored = ImageOps.mirror(source.convert("RGB"))
        return (
            candidate.size == mirrored.size
            and ImageChops.difference(candidate, mirrored).getbbox() is None
        )


async def import_generated_candidate(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    prototype_key: str,
    candidate_path: Path,
    submitter_user_id: UUID,
    semantic: SemanticQaInput,
    provider: str,
    model: str,
    correction_instructions: Sequence[str] = (),
    recovery_reason: str | None = None,
    apply: bool,
) -> CandidateImportResult:
    """Record one bounded attempt, including explicit retry-exhaustion recovery."""

    job = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == prototype_key
        )
    )
    if job is None:
        raise FactoryError("unknown prototype key")
    checksum, byte_size, width, height, mime_type = _candidate_metadata(candidate_path)
    existing = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.illustration_job_id == job.id,
            CatalogueIllustrationAttempt.candidate_checksum == checksum,
        )
    )
    if existing is not None:
        return CandidateImportResult(
            prototype_key=prototype_key,
            attempt_number=existing.attempt_number,
            recommendation=existing.qa_recommendation,
            total_score=cast(int, existing.candidate_qa_json.get("total_score", 0)),
            media_candidate=existing.catalogue_media_id is not None,
            already_present=True,
            dry_run=not apply,
        )
    if job.status not in {
        CatalogueIllustrationStatus.GENERATION_READY,
        CatalogueIllustrationStatus.RETRY_QUEUED,
        CatalogueIllustrationStatus.QA_FAILED,
    }:
        raise FactoryError("job is not ready for a generation attempt")
    gate = await generation_gate_for_job(session, job)
    if not gate.allowed:
        raise FactoryError("generation research gate failed: " + ", ".join(gate.reasons))
    if job.generation_packet_json is None:
        raise FactoryError("generation requires a mode-specific generation packet")
    qa = evaluate_candidate(
        vehicle_key=prototype_key,
        candidate_path=candidate_path,
        semantic=semantic,
        enforce_visual_standard=True,
    )
    attempt_number = (
        int(
            await session.scalar(
                select(func.max(CatalogueIllustrationAttempt.attempt_number)).where(
                    CatalogueIllustrationAttempt.illustration_job_id == job.id
                )
            )
            or 0
        )
        + 1
    )
    recovery_mode = attempt_number > MAX_ATTEMPTS
    cleaned_recovery_reason = (recovery_reason or "").strip()
    if recovery_mode:
        if attempt_number > MAX_RECORDED_ATTEMPTS:
            raise FactoryError("generation recovery history bound exhausted")
        if not cleaned_recovery_reason:
            raise FactoryError("retry-exhaustion recovery requires an explicit reason")
        if len(cleaned_recovery_reason) > 1000:
            raise FactoryError("retry-exhaustion recovery reason is too long")
        prior_recommendations = list(
            await session.scalars(
                select(CatalogueIllustrationAttempt.qa_recommendation).where(
                    CatalogueIllustrationAttempt.illustration_job_id == job.id
                )
            )
        )
        if len(prior_recommendations) < MAX_ATTEMPTS or any(
            recommendation != "fail" for recommendation in prior_recommendations
        ):
            raise FactoryError("retry-exhaustion recovery requires only failed prior attempts")
    elif recovery_reason is not None:
        raise FactoryError("retry-exhaustion recovery is valid only after the normal bound")
    corrections = validate_correction_instructions(
        correction_instructions, attempt_number=attempt_number
    )
    dossier = dossier_from_search_plan(job.search_plan_json)
    if dossier is None:  # Kept explicit even though the gate above already fails closed.
        raise FactoryError("generation requires a factual prototype-research dossier")
    qa_payload = qa.model_dump(mode="json")
    qa_payload["verified_prototype_facts"] = dossier.facts.model_dump(mode="json")
    qa_payload["target_geometry_requirements"] = dossier.target_geometry_requirements
    qa_payload["verified_geometry"] = dossier.verified_geometry
    qa_payload["generation_mode"] = gate.generation_mode
    qa_payload["visual_conditioning_used"] = (
        gate.generation_mode == IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING
    )
    qa_payload["verification_sources"] = [
        source.model_dump(mode="json") for source in dossier.verification_sources
    ]
    if recovery_mode:
        qa_payload["retry_exhaustion_recovery"] = {
            "reason": cleaned_recovery_reason,
            "normal_attempt_bound": MAX_ATTEMPTS,
            "preserved_prior_attempts": attempt_number - 1,
        }
    candidate_key = f"catalogue-illustration/candidates/{job.id}/attempt-{attempt_number}.png"
    media_candidate = qa.recommendation == "pass"
    attempt_identity = (
        prototype_key if attempt_number == 1 else f"{prototype_key}:attempt:{attempt_number}"
    )
    media_id = deterministic_id("media", attempt_identity) if media_candidate else None
    if apply:
        await storage.put_path(key=candidate_key, path=candidate_path, content_type=mime_type)
        attempt = CatalogueIllustrationAttempt(
            id=deterministic_id("attempt", f"{prototype_key}:{attempt_number}"),
            illustration_job_id=job.id,
            attempt_number=attempt_number,
            provider=provider[:100],
            model=model[:160],
            template_version=(
                "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_RECOVERY1"
                if recovery_mode
                else "COLLECTOR_CATALOGUE_ILLUSTRATION_V2"
            ),
            candidate_storage_key=candidate_key,
            candidate_checksum=checksum,
            byte_size=byte_size,
            width=width,
            height=height,
            mime_type=mime_type,
            correction_instructions_json=corrections,
            candidate_qa_json=qa_payload,
            qa_recommendation=qa.recommendation,
            catalogue_media_id=None,
        )
        session.add(attempt)
        if media_candidate:
            item_id = await session.scalar(
                select(CatalogueIllustrationItemPlan.catalogue_item_id)
                .where(CatalogueIllustrationItemPlan.illustration_job_id == job.id)
                .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
                .limit(1)
            )
            if item_id is None or media_id is None:
                raise FactoryError("generation target has no representative Catalogue item")
            existing_media = await session.get(CatalogueMedia, media_id)
            if existing_media is None:
                quarantine_key, _original, _derivatives = catalogue_media_keys(
                    media_id, submitter_user_id
                )
                await storage.put_path(
                    key=quarantine_key, path=candidate_path, content_type=mime_type
                )
                now = utcnow()
                media = CatalogueMedia(
                    id=media_id,
                    catalogue_item_id=item_id,
                    original_target_catalogue_item_id=item_id,
                    submitter_user_id=submitter_user_id,
                    quarantine_storage_key=quarantine_key,
                    original_filename=f"{prototype_key}-attempt-{attempt_number}.png",
                    declared_media_type=mime_type,
                    processing_status=CatalogueMediaStatus.QUARANTINED,
                    media_type="general",
                    content_kind=CatalogueMediaContentKind.PROTOTYPE_ILLUSTRATION,
                    prototype_granularity=job.target_granularity,
                    caption=f"Prototype illustration — {job.canonical_name}",
                    rights_basis=CatalogueMediaRightsBasis.GENERATED,
                    rights_declaration_version=FACTORY_RIGHTS_VERSION,
                    rights_declared_at=now,
                    rights_confirmed=True,
                    evidence_note=(
                        "Generated candidate; reference rights and QA are retained in the "
                        "P3.6B illustration evidence records. Publication requires moderation."
                    ),
                    attribution_required=False,
                    sort_order=0,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=3650),
                )
                session.add(media)
                background_id = deterministic_id("background-job", attempt_identity)
                session.add(
                    BackgroundJob(
                        id=background_id,
                        kind="process_catalogue_media",
                        payload_encrypted=encrypt_job_payload(
                            {
                                "catalogue_media_id": str(media_id),
                                "submitter_user_id": str(submitter_user_id),
                            },
                            job_id=str(background_id),
                            settings=settings,
                        ),
                        idempotency_key=f"catalogue-illustration-process:{attempt_identity}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=settings.worker_max_attempts,
                        run_after=now,
                    )
                )
                await session.flush([media])
            attempt.catalogue_media_id = media_id
            job.selected_attempt_number = attempt_number
            job.status = CatalogueIllustrationStatus.QUEUED
        else:
            job.status = (
                CatalogueIllustrationStatus.RETRY_QUEUED
                if attempt_number < MAX_ATTEMPTS and not recovery_mode
                else CatalogueIllustrationStatus.QA_FAILED
            )
        await session.flush()
    return CandidateImportResult(
        prototype_key=prototype_key,
        attempt_number=attempt_number,
        recommendation=qa.recommendation,
        total_score=qa.total_score,
        media_candidate=media_candidate,
        already_present=False,
        dry_run=not apply,
    )


async def import_replacement_candidate(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    *,
    prototype_key: str,
    candidate_path: Path,
    submitter_user_id: UUID,
    assessment: R4CandidateQaInput,
    provider: str,
    model: str,
    apply: bool,
) -> ReplacementImportResult:
    """Import one human-directed R4 replacement without rewriting reviewed evidence."""

    job = await session.scalar(
        select(CatalogueIllustrationJob)
        .where(CatalogueIllustrationJob.prototype_key == prototype_key)
        .with_for_update()
    )
    if job is None:
        raise FactoryError("unknown prototype key")
    source_media = await session.get(CatalogueMedia, assessment.supersedes_media_id)
    source_attempt = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.catalogue_media_id == assessment.supersedes_media_id
        )
    )
    source_job = (
        await session.get(CatalogueIllustrationJob, source_attempt.illustration_job_id)
        if source_attempt is not None
        else None
    )
    split_target_ids = list(assessment.target_catalogue_item_ids)
    is_split_replacement = bool(split_target_ids)
    split_plans: list[CatalogueIllustrationItemPlan] = []
    if is_split_replacement and source_attempt is not None:
        split_plans = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan)
                .where(CatalogueIllustrationItemPlan.catalogue_item_id.in_(split_target_ids))
                .with_for_update()
            )
        )
    checksum, byte_size, width, height, mime_type = _candidate_metadata(candidate_path)
    existing = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.illustration_job_id == job.id,
            CatalogueIllustrationAttempt.candidate_checksum == checksum,
        )
    )
    if existing is not None:
        existing_r4 = existing.candidate_qa_json.get("r4")
        if (
            source_media is None
            or source_attempt is None
            or (
                not is_split_replacement
                and (
                    source_attempt.illustration_job_id != job.id
                    or job.selected_attempt_number != source_attempt.attempt_number
                )
            )
            or (
                is_split_replacement
                and (
                    source_job is None
                    or source_job.id == job.id
                    or source_job.selected_attempt_number != source_attempt.attempt_number
                    or len(split_plans) != len(split_target_ids)
                    or any(
                        row.illustration_job_id != source_job.id
                        or row.planning_status != CatalogueIllustrationPlanningStatus.COVERED
                        for row in split_plans
                    )
                )
            )
            or not isinstance(existing_r4, dict)
            or existing_r4.get("supersedes_media_id") != str(assessment.supersedes_media_id)
        ):
            raise FactoryError("idempotent replacement does not match the current target history")
        return ReplacementImportResult(
            prototype_key=prototype_key,
            attempt_number=existing.attempt_number,
            recommendation=existing.qa_recommendation,
            total_score=cast(int, existing.candidate_qa_json.get("total_score", 0)),
            media_candidate=existing.catalogue_media_id is not None,
            replaced_media_id=assessment.supersedes_media_id,
            replacement_media_id=existing.catalogue_media_id,
            already_present=True,
            dry_run=not apply,
        )
    if (
        source_media is None
        or source_attempt is None
        or source_media.processing_status
        not in {CatalogueMediaStatus.APPROVED, CatalogueMediaStatus.REJECTED}
    ):
        raise FactoryError("replacement source is not the selected reviewed candidate")
    if not is_split_replacement and (
        source_attempt.illustration_job_id != job.id
        or job.selected_attempt_number != source_attempt.attempt_number
    ):
        raise FactoryError("replacement source is not the selected reviewed candidate")
    if is_split_replacement and (
        source_job is None
        or source_job.id == job.id
        or source_job.selected_attempt_number != source_attempt.attempt_number
        or source_media.processing_status != CatalogueMediaStatus.APPROVED
        or len(split_plans) != len(split_target_ids)
        or any(
            row.illustration_job_id != source_job.id
            or row.planning_status != CatalogueIllustrationPlanningStatus.COVERED
            for row in split_plans
        )
    ):
        raise FactoryError("split replacement source does not cover every requested CatalogueItem")
    cross_target = await session.scalar(
        select(CatalogueIllustrationAttempt.id).where(
            CatalogueIllustrationAttempt.candidate_checksum == checksum,
            CatalogueIllustrationAttempt.illustration_job_id != job.id,
        )
    )
    if cross_target is not None:
        raise FactoryError("candidate checksum is already bound to a different prototype target")
    source_body = await storage.get(key=source_attempt.candidate_storage_key)
    if _is_horizontal_raster_mirror(candidate_path, source_body):
        raise FactoryError("horizontal mirroring of a reviewed raster is prohibited")
    if job.generation_packet_json is None:
        raise FactoryError("replacement requires an existing generation packet")
    attempt_number = (
        int(
            await session.scalar(
                select(func.max(CatalogueIllustrationAttempt.attempt_number)).where(
                    CatalogueIllustrationAttempt.illustration_job_id == job.id
                )
            )
            or 0
        )
        + 1
    )
    if attempt_number > MAX_RECORDED_ATTEMPTS:
        raise FactoryError("human-directed correction history bound exhausted")
    legacy_research = assessment.immutable_legacy_research
    if legacy_research is not None:
        if dossier_from_search_plan(job.search_plan_json) is not None:
            raise FactoryError("immutable legacy research is valid only when no dossier exists")
        if legacy_research.preserved_prior_attempts != attempt_number - 1:
            raise FactoryError("immutable legacy research must preserve every prior attempt")
        if legacy_research.dossier.prototype_key != prototype_key:
            raise FactoryError("immutable legacy research target does not match the job")
        recovery_gate = evaluate_generation_gate(
            prototype_key=prototype_key,
            identity_confidence=job.identity_confidence,
            dossier=legacy_research.dossier,
            selected_generation_inputs=0,
            generation_packet_ready=True,
        )
        if not recovery_gate.allowed:
            raise FactoryError(
                "immutable legacy research does not pass the generation gate: "
                + ", ".join(recovery_gate.reasons)
            )
    base_qa = evaluate_candidate(
        vehicle_key=prototype_key,
        candidate_path=candidate_path,
        semantic=assessment.semantic,
        enforce_visual_standard=True,
    ).model_dump(mode="json")
    qa = r4_qa_payload(prototype_key=prototype_key, assessment=assessment, base_qa=base_qa)
    candidate_key = f"catalogue-illustration/candidates/{job.id}/attempt-{attempt_number}.png"
    media_candidate = qa["recommendation"] == "pass"
    media_id = (
        deterministic_id("media", f"{prototype_key}:attempt:{attempt_number}")
        if media_candidate
        else None
    )
    if apply:
        await storage.put_path(key=candidate_key, path=candidate_path, content_type=mime_type)
        packet = r4_generation_packet(
            prototype_key=prototype_key,
            canonical_name=job.canonical_name,
            packet=job.generation_packet_json,
        )
        qa["generation_packet"] = packet
        attempt = CatalogueIllustrationAttempt(
            id=deterministic_id("attempt", f"{prototype_key}:{attempt_number}"),
            illustration_job_id=job.id,
            attempt_number=attempt_number,
            provider=provider[:100],
            model=model[:160],
            template_version=R4_TEMPLATE_VERSION,
            candidate_storage_key=candidate_key,
            candidate_checksum=checksum,
            byte_size=byte_size,
            width=width,
            height=height,
            mime_type=mime_type,
            correction_instructions_json=[
                assessment.correction_reason,
                "Regenerate; do not horizontally mirror the prior raster.",
                "Front/nose on canvas left; driver side visible; headlamp-height camera.",
            ],
            candidate_qa_json=qa,
            qa_recommendation=cast(Literal["pass", "fail", "review"], qa["recommendation"]),
            catalogue_media_id=None,
        )
        session.add(attempt)
        if media_candidate:
            item_id = (
                split_target_ids[0]
                if is_split_replacement
                else await session.scalar(
                    select(CatalogueIllustrationItemPlan.catalogue_item_id)
                    .where(CatalogueIllustrationItemPlan.illustration_job_id == job.id)
                    .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
                    .limit(1)
                )
            )
            if item_id is None or media_id is None:
                raise FactoryError("replacement target has no representative Catalogue item")
            quarantine_key, _original, _derivatives = catalogue_media_keys(
                media_id, submitter_user_id
            )
            await storage.put_path(key=quarantine_key, path=candidate_path, content_type=mime_type)
            now = utcnow()
            media = CatalogueMedia(
                id=media_id,
                catalogue_item_id=item_id,
                original_target_catalogue_item_id=item_id,
                submitter_user_id=submitter_user_id,
                quarantine_storage_key=quarantine_key,
                original_filename=f"{prototype_key}-r4-{attempt_number}.png",
                declared_media_type=mime_type,
                processing_status=CatalogueMediaStatus.QUARANTINED,
                media_type="general",
                content_kind=CatalogueMediaContentKind.PROTOTYPE_ILLUSTRATION,
                prototype_granularity=job.target_granularity,
                caption=f"Prototype illustration — {job.canonical_name}",
                rights_basis=CatalogueMediaRightsBasis.GENERATED,
                rights_declaration_version=FACTORY_RIGHTS_VERSION,
                rights_declared_at=now,
                rights_confirmed=True,
                evidence_note=(
                    "P3.6B-R4 generated replacement; lawful references and structured visual "
                    "verification remain attached to the illustration job. Fresh moderation is "
                    "required."
                ),
                attribution_required=False,
                sort_order=0,
                is_primary=False,
                upload_expires_at=now + timedelta(days=3650),
            )
            session.add(media)
            background_id = deterministic_id(
                "background-job", f"{prototype_key}:attempt:{attempt_number}"
            )
            session.add(
                BackgroundJob(
                    id=background_id,
                    kind="process_catalogue_media",
                    payload_encrypted=encrypt_job_payload(
                        {
                            "catalogue_media_id": str(media_id),
                            "submitter_user_id": str(submitter_user_id),
                        },
                        job_id=str(background_id),
                        settings=settings,
                    ),
                    idempotency_key=(
                        f"catalogue-illustration-process:{prototype_key}:{attempt_number}"
                    ),
                    status=JobStatus.QUEUED,
                    attempts=0,
                    max_attempts=settings.worker_max_attempts,
                    run_after=now,
                )
            )
            await session.flush([media])
            attempt.catalogue_media_id = media_id
            if is_split_replacement:
                job.selected_attempt_number = attempt_number
                job.status = CatalogueIllustrationStatus.QUEUED
            # Keep the approved predecessor selected and published while the R4 candidate is
            # processed and moderated. Approval performs the source hide, attempt switch and
            # plan remap in one transaction; rejection leaves live coverage untouched.
        await session.flush()
    return ReplacementImportResult(
        prototype_key=prototype_key,
        attempt_number=attempt_number,
        recommendation=str(qa["recommendation"]),
        total_score=cast(int, qa["total_score"]),
        media_candidate=media_candidate,
        replaced_media_id=assessment.supersedes_media_id,
        replacement_media_id=media_id,
        already_present=False,
        dry_run=not apply,
    )


async def import_closed_experiment(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    manifest: ProductionManifest,
    paths: FactoryPaths,
    *,
    submitter_user_id: UUID,
    apply: bool,
) -> ImportResult:
    """Import accepted P3.6A/R1 evidence as moderated production candidates, idempotently."""

    for path in (paths.baseline_state, paths.revision_state):
        if not path.is_file():
            raise FactoryError(f"required P3.6A evidence is unavailable: {path.name}")
    baseline = _state(paths.baseline_state)
    revision = _state(paths.revision_state)
    jobs = list(
        await session.scalars(
            select(CatalogueIllustrationJob)
            .where(CatalogueIllustrationJob.selected_attempt_number.is_not(None))
            .order_by(CatalogueIllustrationJob.prototype_key)
        )
    )
    plan_rows = (
        await session.execute(
            select(
                CatalogueIllustrationItemPlan.illustration_job_id,
                CatalogueIllustrationItemPlan.catalogue_item_id,
            )
            .where(CatalogueIllustrationItemPlan.illustration_job_id.is_not(None))
            .order_by(
                CatalogueIllustrationItemPlan.illustration_job_id,
                CatalogueIllustrationItemPlan.catalogue_item_id,
            )
        )
    ).all()
    representative: dict[UUID, UUID] = {}
    for job_id, item_id in plan_rows:
        representative.setdefault(job_id, item_id)
    existing_refs = set(await session.scalars(select(CatalogueIllustrationReference.id)))
    existing_attempts = set(await session.scalars(select(CatalogueIllustrationAttempt.id)))
    existing_media = set(await session.scalars(select(CatalogueMedia.id)))
    reference_count = selected_reference_count = attempt_count = media_count = already = 0
    for job in jobs:
        target = next(row for row in manifest.targets if row.vehicle_key == job.prototype_key)
        packet, references, attempts, selected, root_selector = _evidence_for_target(
            job.prototype_key, baseline, revision
        )
        for ordinal, (reference, is_selected, visual_qa) in enumerate(
            _reference_rows(packet, references), start=1
        ):
            checksum_text = str(reference.get("checksum", ""))
            if not re.fullmatch(r"[a-f0-9]{64}", checksum_text):
                continue
            licence = cast(dict[str, object], reference["licence"])
            identifier = str(licence["identifier"])
            creator = clean_credit(
                reference.get("creator") or licence.get("author"),
                fallback="Creator identified on source page",
                maximum_length=500,
            )
            attribution = clean_credit(
                licence.get("attribution_text"),
                fallback=creator,
                maximum_length=1000,
            )
            licence_url = cast(str | None, licence.get("url"))
            validate_reference_licence(identifier, attribution, licence_url)
            if licence_url is None:
                raise FactoryError("reference licence URL is missing")
            source_page_url = validate_reference_url(reference.get("source_page_url"))
            original_file_url = validate_reference_url(reference.get("original_file_url"))
            retrieval_url = (
                validate_reference_url(reference.get("retrieval_url"))
                if reference.get("retrieval_url")
                else None
            )
            row_id = deterministic_id("reference", f"{job.prototype_key}:{checksum_text}")
            if row_id in existing_refs:
                already += 1
                continue
            reference_count += 1
            selected_reference_count += int(is_selected)
            if apply:
                session.add(
                    CatalogueIllustrationReference(
                        id=row_id,
                        illustration_job_id=job.id,
                        ordinal=ordinal,
                        selected=is_selected,
                        source_system=str(reference["source_system"]),
                        source_page_url=source_page_url,
                        original_file_url=original_file_url,
                        retrieval_url=retrieval_url,
                        creator=creator,
                        licence_identifier=identifier,
                        licence_name=str(licence["name"]),
                        licence_url=licence_url,
                        attribution_text=attribution,
                        attribution_required=identifier == "cc-by",
                        retrieved_at=datetime.fromisoformat(str(reference["retrieved_at"])),
                        reference_checksum=bytes.fromhex(checksum_text),
                        width=int(cast(int, reference["width"])),
                        height=int(cast(int, reference["height"])),
                        mime_type=str(reference["mime_type"]),
                        reference_granularity=target.granularity,
                        primary_verified=True,
                        visual_qa_json=visual_qa,
                        selection_reason=(
                            "Selected by the closed P3.6A-R1 ranked visual-reference gate"
                            if is_selected
                            else None
                        ),
                    )
                )
        for attempt in attempts:
            attempt_number = int(cast(int, attempt["attempt"]))
            if not 1 <= attempt_number <= MAX_ATTEMPTS:
                raise FactoryError("closed experiment exceeds production retry bound")
            row_id = deterministic_id("attempt", f"{job.prototype_key}:{attempt_number}")
            if row_id in existing_attempts:
                already += 1
                continue
            path = _attempt_path(paths, root_selector, job.prototype_key, attempt)
            checksum, byte_size, width, height, mime_type = _candidate_metadata(path)
            qa = cast(dict[str, object] | None, attempt.get("qa"))
            recommendation = str((qa or {}).get("recommendation", "review"))
            if recommendation not in {"pass", "review", "fail"}:
                raise FactoryError("candidate QA recommendation is invalid")
            candidate_key = (
                f"catalogue-illustration/candidates/{job.id}/attempt-{attempt_number}.png"
            )
            selected_attempt = attempt_number == selected
            media_id = deterministic_id("media", job.prototype_key) if selected_attempt else None
            attempt_count += 1
            attempt_row: CatalogueIllustrationAttempt | None = None
            if apply:
                await storage.put_path(key=candidate_key, path=path, content_type=mime_type)
                attempt_row = CatalogueIllustrationAttempt(
                    id=row_id,
                    illustration_job_id=job.id,
                    attempt_number=attempt_number,
                    provider=str(attempt["provider"]),
                    model=str(attempt["model"]),
                    template_version=str(attempt["template_version"]),
                    candidate_storage_key=candidate_key,
                    candidate_checksum=checksum,
                    byte_size=byte_size,
                    width=width,
                    height=height,
                    mime_type=mime_type,
                    correction_instructions_json=cast(
                        list[object], attempt.get("correction_instructions", [])
                    ),
                    candidate_qa_json=qa or {"recommendation": "review"},
                    qa_recommendation=recommendation,
                    catalogue_media_id=(media_id if media_id in existing_media else None),
                )
                session.add(attempt_row)
            if not selected_attempt or media_id in existing_media:
                if selected_attempt and media_id in existing_media:
                    already += 1
                continue
            if media_id is None:
                raise FactoryError("selected attempt has no deterministic media identity")
            item_id = representative.get(job.id)
            if item_id is None:
                raise FactoryError(f"{job.prototype_key} has no Catalogue item mapping")
            media_count += 1
            if apply:
                quarantine_key, _original, _derivatives = catalogue_media_keys(
                    media_id, submitter_user_id
                )
                await storage.put_path(key=quarantine_key, path=path, content_type=mime_type)
                now = utcnow()
                media = CatalogueMedia(
                    id=media_id,
                    catalogue_item_id=item_id,
                    original_target_catalogue_item_id=item_id,
                    submitter_user_id=submitter_user_id,
                    quarantine_storage_key=quarantine_key,
                    original_filename=f"{job.prototype_key}.png",
                    declared_media_type=mime_type,
                    processing_status=CatalogueMediaStatus.QUARANTINED,
                    media_type="general",
                    content_kind=CatalogueMediaContentKind.PROTOTYPE_ILLUSTRATION,
                    prototype_granularity=job.target_granularity,
                    caption=f"Prototype illustration — {job.canonical_name}",
                    rights_basis=CatalogueMediaRightsBasis.GENERATED,
                    rights_declaration_version=FACTORY_RIGHTS_VERSION,
                    rights_declared_at=now,
                    rights_confirmed=True,
                    evidence_note=(
                        "Generated candidate; reference rights and QA are retained in the "
                        "P3.6B illustration evidence records. Publication requires moderation."
                    ),
                    attribution_required=False,
                    sort_order=0,
                    is_primary=False,
                    upload_expires_at=now + timedelta(days=3650),
                )
                session.add(media)
                background_id = deterministic_id("background-job", job.prototype_key)
                session.add(
                    BackgroundJob(
                        id=background_id,
                        kind="process_catalogue_media",
                        payload_encrypted=encrypt_job_payload(
                            {
                                "catalogue_media_id": str(media_id),
                                "submitter_user_id": str(submitter_user_id),
                            },
                            job_id=str(background_id),
                            settings=settings,
                        ),
                        idempotency_key=f"catalogue-illustration-process:{job.prototype_key}",
                        status=JobStatus.QUEUED,
                        attempts=0,
                        max_attempts=settings.worker_max_attempts,
                        run_after=now,
                    )
                )
                # The attempt-to-media FK has no ORM relationship to establish insert
                # ordering. Flush the new media first, then attach the selected attempt.
                await session.flush([media])
                if attempt_row is None:
                    raise FactoryError("selected attempt was not prepared for import")
                attempt_row.catalogue_media_id = media_id
                job.status = CatalogueIllustrationStatus.QUEUED
    if apply:
        await session.flush()
    return ImportResult(
        jobs=len(jobs),
        references=reference_count,
        selected_references=selected_reference_count,
        attempts=attempt_count,
        media_candidates=media_count,
        already_present=already,
        dry_run=not apply,
    )


async def sync_illustration_moderation(
    session: AsyncSession,
    media: CatalogueMedia,
    *,
    reviewer_user_id: UUID,
    decision: Literal[
        "approved", "rejected", "regenerate", "identity_review", "reference_review", "missing"
    ],
    reason: str,
) -> None:
    attempt = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.catalogue_media_id == media.id
        )
    )
    if attempt is None:
        return
    job = await session.get(CatalogueIllustrationJob, attempt.illustration_job_id)
    if job is None:
        raise FactoryError("illustration attempt has no job")
    states = {
        "approved": CatalogueIllustrationStatus.PUBLISHED,
        "rejected": CatalogueIllustrationStatus.REJECTED,
        "regenerate": CatalogueIllustrationStatus.RETRY_QUEUED,
        "identity_review": CatalogueIllustrationStatus.IDENTITY_REVIEW_REQUIRED,
        "reference_review": CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED,
        "missing": CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE,
    }
    job.status = states[decision]
    job.reviewer_user_id = reviewer_user_id
    job.reviewed_at = utcnow()
    job.review_reason = reason.strip()
    planning_status = (
        CatalogueIllustrationPlanningStatus.COVERED
        if decision == "approved"
        else CatalogueIllustrationPlanningStatus.TARGETED
    )
    for row in await session.scalars(
        select(CatalogueIllustrationItemPlan).where(
            CatalogueIllustrationItemPlan.illustration_job_id == job.id
        )
    ):
        row.planning_status = planning_status


async def reconcile_processing_states(session: AsyncSession, *, apply: bool) -> ReconcileResult:
    """Recover durable factory state after media-worker or deployment interruption."""

    rows = (
        await session.execute(
            select(CatalogueIllustrationJob, CatalogueMedia.processing_status)
            .join(
                CatalogueIllustrationAttempt,
                CatalogueIllustrationAttempt.illustration_job_id == CatalogueIllustrationJob.id,
            )
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id,
            )
            .where(
                CatalogueIllustrationAttempt.catalogue_media_id.is_not(None),
                CatalogueIllustrationAttempt.attempt_number
                == CatalogueIllustrationJob.selected_attempt_number,
            )
        )
    ).all()
    desired = {
        CatalogueMediaStatus.QUARANTINED: CatalogueIllustrationStatus.QUEUED,
        CatalogueMediaStatus.PROCESSING: CatalogueIllustrationStatus.QUEUED,
        CatalogueMediaStatus.PENDING_REVIEW: CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
        CatalogueMediaStatus.DUPLICATE: CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
        CatalogueMediaStatus.APPROVED: CatalogueIllustrationStatus.PUBLISHED,
        CatalogueMediaStatus.REJECTED: CatalogueIllustrationStatus.REJECTED,
        CatalogueMediaStatus.FAILED: CatalogueIllustrationStatus.QA_FAILED,
    }
    changed = 0
    for job, media_status in rows:
        target = desired.get(media_status)
        if target is not None and job.status != target:
            changed += 1
            if apply:
                job.status = target
    if apply:
        await session.flush()
    return ReconcileResult(inspected=len(rows), changed=changed, dry_run=not apply)


async def metrics(session: AsyncSession) -> dict[str, object]:
    job_rows = list(await session.scalars(select(CatalogueIllustrationJob)))
    active_job_rows = [
        row for row in job_rows if row.status != CatalogueIllustrationStatus.SUPERSEDED
    ]
    reference_rows = list(await session.scalars(select(CatalogueIllustrationReference)))
    attempt_rows = list(await session.scalars(select(CatalogueIllustrationAttempt)))
    scanned = int(
        await session.scalar(select(func.count()).select_from(CatalogueIllustrationItemPlan)) or 0
    )
    plans: dict[str, int] = {
        key: int(count)
        for key, count in (
            await session.execute(
                select(
                    CatalogueIllustrationItemPlan.planning_status,
                    func.count(),
                ).group_by(CatalogueIllustrationItemPlan.planning_status)
            )
        ).all()
    }
    jobs: dict[str, int] = {
        key: int(count)
        for key, count in (
            await session.execute(
                select(CatalogueIllustrationJob.status, func.count()).group_by(
                    CatalogueIllustrationJob.status
                )
            )
        ).all()
    }
    granularities: dict[str, int] = {
        key: int(count)
        for key, count in (
            await session.execute(
                select(CatalogueIllustrationJob.target_granularity, func.count())
                .where(CatalogueIllustrationJob.status != CatalogueIllustrationStatus.SUPERSEDED)
                .group_by(CatalogueIllustrationJob.target_granularity)
            )
        ).all()
    }
    media: dict[str, int] = {
        key: int(count)
        for key, count in (
            await session.execute(
                select(CatalogueMedia.processing_status, func.count())
                .where(
                    CatalogueMedia.content_kind == CatalogueMediaContentKind.PROTOTYPE_ILLUSTRATION
                )
                .group_by(CatalogueMedia.processing_status)
            )
        ).all()
    }
    attempts = len(attempt_rows)
    references = len(reference_rows)
    selected_references = sum(row.selected for row in reference_rows)
    generated_jobs = {row.illustration_job_id for row in attempt_rows}
    first_passes = sum(
        row.attempt_number == 1 and row.qa_recommendation == "pass" for row in attempt_rows
    )
    selected_attempts = {(row.illustration_job_id, row.attempt_number): row for row in attempt_rows}
    final_passes = sum(
        (selected := selected_attempts.get((row.id, row.selected_attempt_number or 0))) is not None
        and selected.qa_recommendation == "pass"
        for row in active_job_rows
    )
    licence_counts: dict[str, int] = {}
    for row in reference_rows:
        if row.selected:
            licence_counts[row.licence_identifier] = (
                licence_counts.get(row.licence_identifier, 0) + 1
            )
    primary_verified = sum(row.primary_verified for row in reference_rows)
    reference_recommendations = {
        "pass": 0,
        "review": 0,
        "reject": 0,
        "unassessed": 0,
    }
    for row in reference_rows:
        recommendation = cast(dict[str, object], row.visual_qa_json or {}).get("recommendation")
        key = recommendation if recommendation in {"pass", "review", "reject"} else "unassessed"
        reference_recommendations[key] += 1
    potential_job_ids = {
        row.illustration_job_id for row in attempt_rows if row.catalogue_media_id is not None
    }
    potential_items = int(
        await session.scalar(
            select(func.count())
            .select_from(CatalogueIllustrationItemPlan)
            .where(CatalogueIllustrationItemPlan.illustration_job_id.in_(potential_job_ids))
        )
        or 0
    )
    covered = plans.get(CatalogueIllustrationPlanningStatus.COVERED, 0)
    return {
        "catalogue_items_scanned": scanned,
        "item_plan_states": dict(plans),
        "unique_prototype_targets": len(active_job_rows),
        "superseded_prototype_targets": jobs.get(CatalogueIllustrationStatus.SUPERSEDED, 0),
        "job_states": dict(jobs),
        "target_granularities": dict(granularities),
        "references": references,
        "selected_references": selected_references,
        "selected_reference_licences": licence_counts,
        "primary_verified_candidates": primary_verified,
        "lawful_reference_coverage_percent": (
            round(
                100
                * len({row.illustration_job_id for row in reference_rows if row.selected})
                / len(active_job_rows),
                2,
            )
            if active_job_rows
            else 0.0
        ),
        "reference_qa_outcomes": reference_recommendations,
        "reference_qa_rejections": reference_recommendations["reject"],
        "generated_unique_prototypes": len(generated_jobs),
        "generation_attempts": attempts,
        "first_attempt_qa_passes": first_passes,
        "first_attempt_qa_pass_percent": (
            round(100 * first_passes / len(generated_jobs), 2) if generated_jobs else 0.0
        ),
        "retry_count": attempts - len(generated_jobs),
        "average_retries": (
            round((attempts - len(generated_jobs)) / len(generated_jobs), 2)
            if generated_jobs
            else 0.0
        ),
        "final_qa_passes": final_passes,
        "final_qa_pass_percent": (
            round(100 * final_passes / len(generated_jobs), 2) if generated_jobs else 0.0
        ),
        "media_states": dict(media),
        "published_catalogue_items_covered": covered,
        "visual_coverage_percent": round(100 * covered / scanned, 2) if scanned else 0.0,
        "potential_catalogue_items_covered": potential_items,
        "potential_visual_coverage_percent": (
            round(100 * potential_items / scanned, 2) if scanned else 0.0
        ),
        "average_catalogue_items_per_pending_or_published_illustration": (
            round(potential_items / len(potential_job_ids), 2) if potential_job_ids else None
        ),
        "average_catalogue_items_per_published_illustration": (
            round(covered / media[CatalogueMediaStatus.APPROVED], 2)
            if media.get(CatalogueMediaStatus.APPROVED, 0)
            else None
        ),
        "human_seconds_per_approved_asset": None,
    }


async def remaining_workload(session: AsyncSession) -> dict[str, object]:
    """Report illustration work by reusable prototype, never by release count alone."""

    total_items = int(
        await session.scalar(
            select(func.count())
            .select_from(CatalogueItem)
            .where(CatalogueItem.merged_into_id.is_(None))
        )
        or 0
    )
    plans = list(await session.scalars(select(CatalogueIllustrationItemPlan)))
    jobs = list(
        await session.scalars(
            select(CatalogueIllustrationJob).where(
                CatalogueIllustrationJob.status != CatalogueIllustrationStatus.SUPERSEDED
            )
        )
    )
    references = list(await session.scalars(select(CatalogueIllustrationReference)))
    job_by_id = {job.id: job for job in jobs}
    refs_by_job: dict[UUID, list[CatalogueIllustrationReference]] = {}
    for reference in references:
        refs_by_job.setdefault(reference.illustration_job_id, []).append(reference)

    covered_items = sum(
        plan.planning_status == CatalogueIllustrationPlanningStatus.COVERED for plan in plans
    )
    uncovered_plans = [
        plan
        for plan in plans
        if plan.planning_status != CatalogueIllustrationPlanningStatus.COVERED
    ]
    unresolved_items = sum(
        plan.planning_status == CatalogueIllustrationPlanningStatus.IDENTITY_REVIEW_REQUIRED
        for plan in uncovered_plans
    )
    targeted_plans = [plan for plan in uncovered_plans if plan.illustration_job_id in job_by_id]
    target_ids = {cast(UUID, plan.illustration_job_id) for plan in targeted_plans}
    published_target_ids = {
        job.id for job in jobs if job.status == CatalogueIllustrationStatus.PUBLISHED
    }
    direct_reuse_target_ids = target_ids & published_target_ids
    direct_reuse_items = sum(
        plan.illustration_job_id in direct_reuse_target_ids for plan in targeted_plans
    )

    # A normalized identity match is an advisory reuse candidate, not an automatic merge.
    # Body/facelift/version conflicts still require explicit resolution before reassignment.
    published_by_identity: dict[str, set[UUID]] = {}
    for job in jobs:
        if job.status == CatalogueIllustrationStatus.PUBLISHED:
            published_by_identity.setdefault(job.normalized_identity, set()).add(job.id)
    advisory_reuse_target_ids = {
        job_id
        for job_id in target_ids - direct_reuse_target_ids
        if job_by_id[job_id].normalized_identity in published_by_identity
    }
    advisory_reuse_items = sum(
        plan.illustration_job_id in advisory_reuse_target_ids for plan in targeted_plans
    )

    new_target_ids = target_ids - direct_reuse_target_ids - advisory_reuse_target_ids
    visual_conditioned_ready_ids: set[UUID] = set()
    text_only_ready_ids: set[UUID] = set()
    factual_dossier_needed_ids: set[UUID] = set()
    genuinely_blocked_ids: set[UUID] = set()
    unresolved_geometry_ids: set[UUID] = set()
    variant_conflict_ids: set[UUID] = set()
    for job_id in new_target_ids:
        job = job_by_id[job_id]
        selected_inputs = sum(
            row.selected
            and row.licence_identifier in ALLOWED_REFERENCE_LICENCES
            and cast(dict[str, object], row.visual_qa_json or {}).get("recommendation") == "pass"
            for row in refs_by_job.get(job_id, [])
        )
        dossier = dossier_from_search_plan(job.search_plan_json)
        gate = evaluate_generation_gate(
            prototype_key=job.prototype_key,
            identity_confidence=job.identity_confidence,
            dossier=dossier,
            selected_generation_inputs=selected_inputs,
            generation_packet_ready=(job.generation_packet_json is not None or dossier is not None),
            source_release_required=bool(job.search_plan_json.get("source_release_required")),
        )
        bucket = workload_readiness_bucket(gate, dossier_present=dossier is not None)
        if bucket == "licensed_visual_conditioning_ready":
            visual_conditioned_ready_ids.add(job_id)
        elif bucket == "research_grounded_text_only_ready":
            text_only_ready_ids.add(job_id)
        elif bucket == "needs_factual_dossier":
            factual_dossier_needed_ids.add(job_id)
        else:
            genuinely_blocked_ids.add(job_id)
        if "target_geometry_unresolved" in gate.reasons:
            unresolved_geometry_ids.add(job_id)
        if "variant_conflict_unresolved" in gate.reasons:
            variant_conflict_ids.add(job_id)

    grouped_release_savings = max(0, len(targeted_plans) - len(target_ids))
    return {
        "catalogue_items_total": total_items,
        "items_covered_by_approved_prototype_illustration": covered_items,
        "catalogue_items_uncovered": total_items - covered_items,
        "uncovered_identity_review_items": unresolved_items,
        "uncovered_items_with_resolved_prototype": len(targeted_plans),
        "unique_visually_relevant_prototypes_uncovered": len(target_ids),
        "items_reusing_a_shared_uncovered_prototype": grouped_release_savings,
        "items_can_reuse_existing_approved_illustration": direct_reuse_items,
        "items_advisory_reuse_after_identity_normalization": advisory_reuse_items,
        "advisory_reuse_prototypes_require_variant_review": len(advisory_reuse_target_ids),
        "prototypes_truly_requiring_new_illustration": len(new_target_ids),
        "prototypes_ready_for_licensed_visual_conditioning": len(visual_conditioned_ready_ids),
        "prototypes_ready_for_research_grounded_text_only": len(text_only_ready_ids),
        "prototypes_needing_factual_dossiers": len(factual_dossier_needed_ids),
        "prototypes_with_unresolved_target_geometry": len(unresolved_geometry_ids),
        "prototypes_with_unresolved_variant_conflicts": len(variant_conflict_ids),
        "prototypes_genuinely_blocked": len(genuinely_blocked_ids),
        "policy_note": (
            "Counts are grouped by prototype target. Advisory normalized-identity matches are "
            "never applied automatically; a licensed visual input is preferred but not required "
            "for a complete research-grounded text-only packet."
        ),
    }


def _campaign_id(value: str) -> str:
    cleaned = value.strip()
    if not CAMPAIGN_ID_PATTERN.fullmatch(cleaned):
        raise FactoryError(
            "campaign id must be 3-80 characters using letters, digits, dot, underscore, or dash"
        )
    return cleaned


def _owner_review_requested(job: CatalogueIllustrationJob) -> bool:
    for payload in (
        job.discovery_diagnostics_json,
        job.generation_packet_json or {},
        job.batch_qa_json or {},
    ):
        if (
            payload.get("owner_review_required") is True
            or payload.get("requires_owner_review") is True
        ):
            return True
    return False


def assistant_approval_blockers(
    *,
    job: CatalogueIllustrationJob,
    attempt: CatalogueIllustrationAttempt,
    selected_generation_inputs: int,
    attempt_count: int,
    confidence: str,
) -> list[str]:
    """Return stable fail-closed reasons for delegated approval."""

    blockers: list[str] = []
    dossier = dossier_from_search_plan(job.search_plan_json)
    r4 = attempt.candidate_qa_json.get("r4")
    immutable_legacy_research: ImmutableLegacyResearchRecovery | None = None
    if attempt.template_version == R4_TEMPLATE_VERSION and isinstance(r4, dict):
        raw_legacy_research = r4.get("immutable_legacy_research")
        if isinstance(raw_legacy_research, dict):
            try:
                immutable_legacy_research = ImmutableLegacyResearchRecovery.model_validate(
                    raw_legacy_research
                )
            except ValueError:
                immutable_legacy_research = None
    effective_dossier = (
        dossier
        if dossier is not None
        else (
            immutable_legacy_research.dossier
            if immutable_legacy_research is not None
            and immutable_legacy_research.preserved_prior_attempts == attempt_count - 1
            else None
        )
    )
    gate = evaluate_generation_gate(
        prototype_key=job.prototype_key,
        identity_confidence=job.identity_confidence,
        dossier=effective_dossier,
        selected_generation_inputs=selected_generation_inputs,
        generation_packet_ready=job.generation_packet_json is not None,
        source_release_required=bool(job.search_plan_json.get("source_release_required")),
    )
    if confidence != "high":
        blockers.append("delegated_approval_requires_high_confidence")
    pending_atomic_r4 = (
        attempt.template_version == R4_TEMPLATE_VERSION
        and isinstance(r4, dict)
        and attempt.attempt_number != job.selected_attempt_number
        and job.status == CatalogueIllustrationStatus.PUBLISHED
    )
    if job.status != CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW and not pending_atomic_r4:
        blockers.append("candidate_not_pending_review")
    if job.identity_confidence not in {"exact", "high"}:
        blockers.append("prototype_identity_unresolved")
    if effective_dossier is None:
        blockers.append("prototype_research_incomplete")
    blockers.extend(gate.reasons)
    if (
        effective_dossier is not None and effective_dossier.owner_review_required
    ) or _owner_review_requested(job):
        blockers.append("explicit_owner_review_required")
    recovery = attempt.candidate_qa_json.get("retry_exhaustion_recovery")
    explicit_recovery_is_audited = (
        isinstance(recovery, dict)
        and isinstance(recovery.get("reason"), str)
        and bool(cast(str, recovery["reason"]).strip())
        and recovery.get("normal_attempt_bound") == MAX_ATTEMPTS
        and recovery.get("preserved_prior_attempts") == attempt_count - 1
        and attempt.template_version == "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_RECOVERY1"
    )
    r4_recovery_is_audited = (
        attempt.template_version == R4_TEMPLATE_VERSION
        and isinstance(r4, dict)
        and isinstance(r4.get("supersedes_media_id"), str)
        and bool(cast(str, r4["supersedes_media_id"]).strip())
    )
    recovery_is_audited = explicit_recovery_is_audited or r4_recovery_is_audited
    if attempt_count > MAX_ATTEMPTS and not recovery_is_audited:
        blockers.append("bounded_retry_policy_exceeded")
    if attempt.qa_recommendation != "pass":
        blockers.append("candidate_qa_not_passed")
    qa = attempt.candidate_qa_json
    if qa.get("recommendation") != "pass":
        blockers.append("candidate_technical_or_factual_qa_not_passed")
    categories = qa.get("categories")
    if not isinstance(categories, list) or not categories:
        blockers.append("candidate_qa_categories_missing")
    elif any(
        isinstance(category, dict) and category.get("result") != "pass" for category in categories
    ):
        blockers.append("candidate_qa_contains_nonpassing_category")
    r4 = qa.get("r4")
    if isinstance(r4, dict) and (
        r4.get("binding_consistent") is not True
        or r4.get("front_fascia_correct") is not True
        or r4.get("headlight_arrangement_correct") is not True
        or not isinstance(r4.get("orientation"), dict)
        or cast(dict[str, object], r4["orientation"]).get("classification")
        not in {"canonical", "exempt"}
    ):
        blockers.append("r4_factual_or_orientation_gate_not_passed")
    return sorted(set(blockers))


async def campaign_next_candidates(
    session: AsyncSession, *, limit: int = 10
) -> list[dict[str, object]]:
    """Return deterministic high-value pending candidates without mutating factory state."""

    if not 1 <= limit <= 100:
        raise FactoryError("campaign candidate limit must be between 1 and 100")
    coverage = (
        select(
            CatalogueIllustrationItemPlan.illustration_job_id.label("job_id"),
            func.count(CatalogueIllustrationItemPlan.id).label("coverage_gain"),
        )
        .where(CatalogueIllustrationItemPlan.planning_status.in_(["targeted", "covered"]))
        .group_by(CatalogueIllustrationItemPlan.illustration_job_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(
                CatalogueIllustrationJob,
                CatalogueIllustrationAttempt,
                CatalogueMedia,
                func.coalesce(coverage.c.coverage_gain, 0),
            )
            .join(
                CatalogueIllustrationAttempt,
                CatalogueIllustrationAttempt.illustration_job_id == CatalogueIllustrationJob.id,
            )
            .join(
                CatalogueMedia, CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id
            )
            .outerjoin(coverage, coverage.c.job_id == CatalogueIllustrationJob.id)
            .where(
                CatalogueMedia.processing_status == CatalogueMediaStatus.PENDING_REVIEW,
                or_(
                    and_(
                        CatalogueIllustrationJob.status
                        == CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
                        CatalogueIllustrationAttempt.attempt_number
                        == CatalogueIllustrationJob.selected_attempt_number,
                    ),
                    and_(
                        CatalogueIllustrationJob.status == CatalogueIllustrationStatus.PUBLISHED,
                        CatalogueIllustrationAttempt.template_version == R4_TEMPLATE_VERSION,
                        CatalogueIllustrationAttempt.attempt_number
                        != CatalogueIllustrationJob.selected_attempt_number,
                    ),
                ),
            )
            .order_by(
                func.coalesce(coverage.c.coverage_gain, 0).desc(),
                CatalogueIllustrationJob.identity_confidence,
                CatalogueIllustrationJob.prototype_key,
            )
            .limit(limit)
        )
    ).all()
    values: list[dict[str, object]] = []
    for job, attempt, media, coverage_gain in rows:
        dossier = dossier_from_search_plan(job.search_plan_json)
        selected_inputs = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueIllustrationReference)
                .where(
                    CatalogueIllustrationReference.illustration_job_id == job.id,
                    CatalogueIllustrationReference.selected.is_(True),
                )
            )
            or 0
        )
        attempt_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueIllustrationAttempt)
                .where(CatalogueIllustrationAttempt.illustration_job_id == job.id)
            )
            or 0
        )
        blockers = assistant_approval_blockers(
            job=job,
            attempt=attempt,
            selected_generation_inputs=selected_inputs,
            attempt_count=attempt_count,
            confidence="high",
        )
        derivative_kinds = set(
            await session.scalars(
                select(CatalogueMediaDerivative.kind).where(
                    CatalogueMediaDerivative.catalogue_media_id == media.id
                )
            )
        )
        if derivative_kinds != {"thumbnail", "gallery", "detail"}:
            blockers.append("publication_derivatives_incomplete")
        values.append(
            {
                "prototype_key": job.prototype_key,
                "canonical_name": job.canonical_name,
                "identity_confidence": job.identity_confidence,
                "research_state": "complete" if dossier is not None else "missing",
                "generation_mode": (job.generation_packet_json or {}).get("generation_mode"),
                "attempt": attempt.attempt_number,
                "candidate_id": attempt.id,
                "catalogue_media_id": media.id,
                "qa_recommendation": attempt.qa_recommendation,
                "qa_score": attempt.candidate_qa_json.get("total_score"),
                "evidence_fingerprint": (
                    media.review_fingerprint.hex() if media.review_fingerprint else None
                ),
                "coverage_gain": int(coverage_gain),
                "owner_review_required": (
                    (dossier is not None and dossier.owner_review_required)
                    or _owner_review_requested(job)
                ),
                "delegated_approval_eligible": not blockers,
                "delegated_approval_blockers": sorted(set(blockers)),
            }
        )
    return values


async def record_campaign_review(
    session: AsyncSession,
    settings: Settings,
    *,
    prototype_key: str,
    decision: Literal["approved", "rejected", "retry", "deep_research_required"],
    reviewer_user_id: UUID,
    campaign_id: str,
    confidence: Literal["high", "medium", "low"],
    evidence_fingerprint: str,
    reason: str,
    apply: bool,
) -> CampaignReviewResult:
    """Preview or apply one legacy campaign decision; product effect is Owner-only."""

    campaign_id = _campaign_id(campaign_id)
    reason = reason.strip()
    if not reason or len(reason) > 1000:
        raise FactoryError("campaign review reason must contain 1-1000 characters")
    if not re.fullmatch(r"[a-f0-9]{64}", evidence_fingerprint):
        raise FactoryError("evidence fingerprint must be 64 lowercase hexadecimal characters")

    reviewer = await session.get(User, reviewer_user_id)
    if (
        reviewer is None
        or reviewer.status != UserStatus.ACTIVE
        or not (reviewer.is_catalogue_reviewer or reviewer.is_owner_admin)
    ):
        raise FactoryError("campaign review requires an active Catalogue reviewer or Owner")
    # This fence intentionally precedes replay lookup.  A Reviewer cannot obtain an apparent
    # successful apply result for a historical event, and no product-effect row is read or locked.
    if apply and not reviewer.is_owner_admin:
        raise FactoryError("campaign review apply requires an active Owner Admin")

    prior_events = list(
        await session.scalars(
            select(AuditEvent)
            .where(AuditEvent.action == CAMPAIGN_REVIEW_ACTION)
            .order_by(AuditEvent.created_at, AuditEvent.id)
        )
    )
    for event in prior_events:
        metadata = event.metadata_json
        if (
            metadata.get("campaign_id") == campaign_id
            and metadata.get("prototype_key") == prototype_key
        ):
            if (
                metadata.get("decision") != decision
                or event.actor_user_id != reviewer_user_id
                or metadata.get("evidence_fingerprint") != evidence_fingerprint
            ):
                raise FactoryError("campaign prototype already has a different recorded decision")
            attempt_number = metadata.get("attempt_number")
            coverage_gain = metadata.get("coverage_gain", 0)
            if (
                not isinstance(attempt_number, int)
                or not isinstance(coverage_gain, int)
                or event.resource_id is None
                or event.actor_user_id is None
            ):
                raise FactoryError("campaign review audit record is malformed")
            return CampaignReviewResult(
                prototype_key=prototype_key,
                attempt_number=attempt_number,
                media_id=event.resource_id,
                decision=str(metadata["decision"]),
                reviewer_type="assistant_campaign",
                reviewer_user_id=event.actor_user_id,
                campaign_id=campaign_id,
                coverage_gain=coverage_gain,
                evidence_fingerprint=str(metadata["evidence_fingerprint"]),
                already_recorded=True,
                dry_run=not apply,
            )

    job = await session.scalar(
        select(CatalogueIllustrationJob)
        .where(CatalogueIllustrationJob.prototype_key == prototype_key)
        .with_for_update()
    )
    if job is None or job.selected_attempt_number is None:
        raise FactoryError("prototype has no selected candidate")
    attempt = await session.scalar(
        select(CatalogueIllustrationAttempt).where(
            CatalogueIllustrationAttempt.illustration_job_id == job.id,
            CatalogueIllustrationAttempt.attempt_number == job.selected_attempt_number,
        )
    )
    if job.status == CatalogueIllustrationStatus.PUBLISHED:
        pending_r4_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt)
            .join(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id,
            )
            .where(
                CatalogueIllustrationAttempt.illustration_job_id == job.id,
                CatalogueIllustrationAttempt.template_version == R4_TEMPLATE_VERSION,
                CatalogueIllustrationAttempt.attempt_number != job.selected_attempt_number,
                CatalogueMedia.processing_status == CatalogueMediaStatus.PENDING_REVIEW,
            )
            .order_by(CatalogueIllustrationAttempt.attempt_number.desc())
            .limit(1)
        )
        if pending_r4_attempt is not None:
            attempt = pending_r4_attempt
    if attempt is None or attempt.catalogue_media_id is None:
        raise FactoryError("prototype selected attempt has no moderation candidate")
    media = await session.scalar(
        select(CatalogueMedia)
        .where(CatalogueMedia.id == attempt.catalogue_media_id)
        .with_for_update()
    )
    if media is None or media.review_fingerprint is None:
        raise FactoryError("moderation candidate has no review fingerprint")
    if media.submitter_user_id == reviewer_user_id:
        raise FactoryError("assistant campaign reviewer cannot review its own submission")
    if media.review_fingerprint.hex() != evidence_fingerprint:
        raise FactoryError("campaign review evidence is stale")
    if media.processing_status != CatalogueMediaStatus.PENDING_REVIEW:
        raise FactoryError("moderation candidate is not pending review")

    attempt_count = int(
        await session.scalar(
            select(func.count())
            .select_from(CatalogueIllustrationAttempt)
            .where(CatalogueIllustrationAttempt.illustration_job_id == job.id)
        )
        or 0
    )
    selected_inputs = int(
        await session.scalar(
            select(func.count())
            .select_from(CatalogueIllustrationReference)
            .where(
                CatalogueIllustrationReference.illustration_job_id == job.id,
                CatalogueIllustrationReference.selected.is_(True),
            )
        )
        or 0
    )
    if decision == "approved":
        blockers = assistant_approval_blockers(
            job=job,
            attempt=attempt,
            selected_generation_inputs=selected_inputs,
            attempt_count=attempt_count,
            confidence=confidence,
        )
        if blockers:
            raise FactoryError("delegated approval blocked: " + ", ".join(blockers))
        derivative_kinds = set(
            await session.scalars(
                select(CatalogueMediaDerivative.kind).where(
                    CatalogueMediaDerivative.catalogue_media_id == media.id
                )
            )
        )
        if derivative_kinds != {"thumbnail", "gallery", "detail"}:
            raise FactoryError("delegated approval requires all publication derivatives")
    elif decision == "retry" and attempt_count >= MAX_ATTEMPTS:
        raise FactoryError("delegated retry limit exhausted")

    is_atomic_r4 = (
        attempt.template_version == R4_TEMPLATE_VERSION
        and attempt.attempt_number != job.selected_attempt_number
        and job.status == CatalogueIllustrationStatus.PUBLISHED
    )
    r4_payload = attempt.candidate_qa_json.get("r4")
    raw_split_ids = (
        r4_payload.get("target_catalogue_item_ids", []) if isinstance(r4_payload, dict) else []
    )
    split_target_ids = (
        [UUID(value) for value in raw_split_ids]
        if isinstance(raw_split_ids, list)
        and all(isinstance(value, str) for value in raw_split_ids)
        else []
    )
    is_atomic_split = bool(split_target_ids) and attempt.template_version == R4_TEMPLATE_VERSION
    if is_atomic_split:
        split_r4 = cast(dict[str, object], r4_payload)
        source_media_id = UUID(cast(str, split_r4["supersedes_media_id"]))
        source_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.catalogue_media_id == source_media_id
            )
        )
        source_job = (
            await session.get(CatalogueIllustrationJob, source_attempt.illustration_job_id)
            if source_attempt is not None
            else None
        )
        split_plans = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan)
                .where(CatalogueIllustrationItemPlan.catalogue_item_id.in_(split_target_ids))
                .with_for_update()
            )
        )
        if (
            source_attempt is None
            or source_job is None
            or source_job.id == job.id
            or source_job.selected_attempt_number != source_attempt.attempt_number
            or len(split_plans) != len(split_target_ids)
            or any(
                row.illustration_job_id != source_job.id
                or row.planning_status != CatalogueIllustrationPlanningStatus.COVERED
                for row in split_plans
            )
        ):
            raise FactoryError("split replacement mapping is stale")
        validated_source_job = source_job
        covered_item_ids = sorted(split_target_ids)
    else:
        source_job = None
        validated_source_job = None
        split_plans = []
        covered_item_ids = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan.catalogue_item_id)
                .where(
                    CatalogueIllustrationItemPlan.illustration_job_id == job.id,
                    CatalogueIllustrationItemPlan.planning_status
                    == (
                        CatalogueIllustrationPlanningStatus.COVERED
                        if is_atomic_r4
                        else CatalogueIllustrationPlanningStatus.TARGETED
                    ),
                )
                .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
            )
        )
    legacy_superseded_item_ids: list[UUID] = []
    if not covered_item_ids and decision == "rejected":
        legacy_superseded_item_ids = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan.catalogue_item_id)
                .join(
                    CatalogueIllustrationJob,
                    CatalogueIllustrationJob.id
                    == CatalogueIllustrationItemPlan.illustration_job_id,
                )
                .where(
                    CatalogueIllustrationItemPlan.catalogue_item_id == media.catalogue_item_id,
                    CatalogueIllustrationItemPlan.illustration_job_id != job.id,
                    CatalogueIllustrationItemPlan.planning_status == "covered",
                    CatalogueIllustrationJob.status == CatalogueIllustrationStatus.PUBLISHED,
                )
                .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
            )
        )
    if not covered_item_ids and not legacy_superseded_item_ids:
        raise FactoryError("campaign candidate no longer covers a current targeted CatalogueItem")
    audit_item_ids = covered_item_ids or legacy_superseded_item_ids
    detected_problems = attempt.candidate_qa_json.get("detected_problems", [])
    qa_summary = {
        "recommendation": attempt.qa_recommendation,
        "score": attempt.candidate_qa_json.get("total_score"),
        "problems": detected_problems[:10] if isinstance(detected_problems, list) else [],
    }
    if apply:
        factory_decision: Literal[
            "approved", "rejected", "regenerate", "identity_review", "reference_review", "missing"
        ]
        if decision == "approved":
            media.processing_status = CatalogueMediaStatus.APPROVED
            media.is_primary = False
            factory_decision = "approved"
        else:
            media.processing_status = CatalogueMediaStatus.REJECTED
            media.is_primary = False
            if decision == "rejected":
                factory_decision = "rejected"
            elif decision == "retry":
                factory_decision = "regenerate"
            else:
                factory_decision = "reference_review"
        review_row(media, reviewer_user_id=reviewer_user_id, reason=reason)
        if (is_atomic_r4 or is_atomic_split) and decision == "approved":
            r4 = attempt.candidate_qa_json.get("r4")
            supersedes_media_id = (
                UUID(cast(str, r4["supersedes_media_id"])) if isinstance(r4, dict) else None
            )
            source_media = (
                await session.get(CatalogueMedia, supersedes_media_id)
                if supersedes_media_id is not None
                else None
            )
            if (
                source_media is None
                or source_media.processing_status != CatalogueMediaStatus.APPROVED
            ):
                raise FactoryError("atomic replacement predecessor is no longer approved")
            if is_atomic_split:
                if validated_source_job is None:
                    raise FactoryError("split replacement source job is unavailable")
                for plan in split_plans:
                    plan.illustration_job_id = job.id
                    plan.planning_status = CatalogueIllustrationPlanningStatus.COVERED
                    plan.coverage_granularity = job.target_granularity
                await session.flush(split_plans)
                remaining_source_plans = int(
                    await session.scalar(
                        select(func.count(CatalogueIllustrationItemPlan.id)).where(
                            CatalogueIllustrationItemPlan.illustration_job_id
                            == validated_source_job.id,
                            CatalogueIllustrationItemPlan.planning_status
                            == CatalogueIllustrationPlanningStatus.COVERED,
                        )
                    )
                    or 0
                )
                if remaining_source_plans == 0:
                    source_media.processing_status = CatalogueMediaStatus.HIDDEN
                    source_media.hidden_at = utcnow()
                    source_media.is_primary = False
                    validated_source_job.status = CatalogueIllustrationStatus.SUPERSEDED
            else:
                source_media.processing_status = CatalogueMediaStatus.HIDDEN
                source_media.hidden_at = utcnow()
                source_media.is_primary = False
            job.selected_attempt_number = attempt.attempt_number
            packet = attempt.candidate_qa_json.get("generation_packet")
            if isinstance(packet, dict):
                job.generation_packet_json = packet
            await sync_illustration_moderation(
                session,
                media,
                reviewer_user_id=reviewer_user_id,
                decision="approved",
                reason=reason,
            )
        elif not is_atomic_r4:
            await sync_illustration_moderation(
                session,
                media,
                reviewer_user_id=reviewer_user_id,
                decision=factory_decision,
                reason=reason,
            )
        if decision != "approved":
            deletion_id = deterministic_id("campaign-delete", str(media.id))
            session.add(
                BackgroundJob(
                    id=deletion_id,
                    kind="delete_catalogue_media_objects",
                    payload_encrypted=encrypt_job_payload(
                        {
                            "catalogue_media_id": str(media.id),
                            "submitter_user_id": str(media.submitter_user_id),
                        },
                        job_id=str(deletion_id),
                        settings=settings,
                    ),
                    idempotency_key=f"catalogue-media-delete:{media.id}",
                    status=JobStatus.QUEUED,
                    attempts=0,
                    max_attempts=settings.worker_max_attempts,
                    run_after=utcnow(),
                )
            )
        session.add(
            AuditEvent(
                actor_user_id=reviewer_user_id,
                target_user_id=media.submitter_user_id,
                action=CAMPAIGN_REVIEW_ACTION,
                resource_type="catalogue_media",
                resource_id=media.id,
                request_id=f"campaign:{campaign_id}",
                metadata_json={
                    "schema_version": "assistant-campaign-review-v1",
                    "reviewer_type": "assistant_campaign",
                    "reviewer_identity": f"assistant_campaign:{campaign_id}",
                    "campaign_id": campaign_id,
                    "prototype_key": prototype_key,
                    "candidate_id": str(attempt.id),
                    "attempt_number": attempt.attempt_number,
                    "decision": decision,
                    "confidence": confidence,
                    "reason": reason,
                    "factual_qa_summary": qa_summary,
                    "evidence_fingerprint": evidence_fingerprint,
                    "catalogue_item_ids": [str(item_id) for item_id in audit_item_ids],
                    "coverage_gain": len(covered_item_ids),
                    "legacy_superseded_candidate": bool(legacy_superseded_item_ids),
                },
            )
        )
    return CampaignReviewResult(
        prototype_key=prototype_key,
        attempt_number=attempt.attempt_number,
        media_id=media.id,
        decision=decision,
        reviewer_type="assistant_campaign",
        reviewer_user_id=reviewer_user_id,
        campaign_id=campaign_id,
        coverage_gain=len(covered_item_ids),
        evidence_fingerprint=evidence_fingerprint,
        already_recorded=False,
        dry_run=not apply,
    )


async def campaign_wave_summary(
    session: AsyncSession, *, campaign_id: str, next_limit: int = 10
) -> dict[str, object]:
    """Return a compact resumable checkpoint backed by append-only review events."""

    campaign_id = _campaign_id(campaign_id)
    events = list(
        await session.scalars(
            select(AuditEvent)
            .where(AuditEvent.action == CAMPAIGN_REVIEW_ACTION)
            .order_by(AuditEvent.created_at, AuditEvent.id)
        )
    )
    decisions = [
        {
            **event.metadata_json,
            "reviewer_user_id": event.actor_user_id,
            "media_id": event.resource_id,
            "timestamp": event.created_at,
        }
        for event in events
        if event.metadata_json.get("campaign_id") == campaign_id
    ]
    next_candidates = await campaign_next_candidates(session, limit=next_limit)
    deep_research = list(
        await session.scalars(
            select(CatalogueIllustrationJob.prototype_key)
            .where(
                CatalogueIllustrationJob.status.in_(
                    [
                        CatalogueIllustrationStatus.IDENTITY_REVIEW_REQUIRED,
                        CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED,
                        CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE,
                    ]
                )
            )
            .order_by(CatalogueIllustrationJob.prototype_key)
        )
    )
    terminal_rows = (
        await session.execute(
            select(CatalogueIllustrationJob.prototype_key, CatalogueIllustrationJob.status)
            .where(
                CatalogueIllustrationJob.status.in_(
                    [
                        CatalogueIllustrationStatus.PUBLISHED,
                        CatalogueIllustrationStatus.REJECTED,
                        CatalogueIllustrationStatus.QA_FAILED,
                    ]
                )
            )
            .order_by(CatalogueIllustrationJob.prototype_key)
        )
    ).all()
    canonical = json.dumps(decisions, sort_keys=True, default=str, separators=(",", ":"))
    return {
        "schema_version": "assistant-campaign-wave-v1",
        "campaign_id": campaign_id,
        "checkpoint": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "decision_counts": {
            decision: sum(row.get("decision") == decision for row in decisions)
            for decision in ("approved", "rejected", "retry", "deep_research_required")
        },
        "decisions": decisions,
        "completed_prototypes": [
            prototype_key for prototype_key, status in terminal_rows if status == "published"
        ],
        "rejected_or_exhausted_prototypes": [
            {"prototype_key": prototype_key, "status": status}
            for prototype_key, status in terminal_rows
            if status != "published"
        ],
        "deep_research_queue": deep_research,
        "next_candidates": next_candidates,
    }
