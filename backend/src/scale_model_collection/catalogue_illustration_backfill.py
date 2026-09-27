"""Live, resumable discovery for source-resolved P3.6B prototype targets."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_illustration_factory import (
    FactoryError,
    clean_credit,
    deterministic_id,
    validate_reference_licence,
    validate_reference_url,
)
from scale_model_collection.catalogue_illustration_poc import (
    ReferenceCandidate,
    ResolutionConfidence,
    VehicleSpec,
    download_reference,
)
from scale_model_collection.catalogue_illustration_research import (
    IllustrationGenerationMode,
    dossier_from_search_plan,
    evaluate_generation_gate,
)
from scale_model_collection.catalogue_illustration_revision import (
    MAX_DEEP_CANDIDATES,
    DeepReferenceClient,
    R1Reference,
    ReferenceVisualAssessment,
    ReferenceVisualSemanticInput,
    build_generation_packet_v2,
    evaluate_reference_visual,
    shortlist_candidates,
)
from scale_model_collection.models import (
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationReference,
    CatalogueIllustrationStatus,
)

MAX_STORED_REFERENCES = min(4, MAX_DEEP_CANDIDATES)


@dataclass(frozen=True)
class DiscoveryWriteResult:
    prototype_key: str
    candidates: int
    downloaded: int
    created_references: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ReferenceAssessmentResult:
    prototype_key: str
    checksum: str
    recommendation: str
    selected: bool
    total_score: int


def vehicle_spec_for_job(job: CatalogueIllustrationJob) -> VehicleSpec:
    """Adapt durable resolved identity data to the proven R1 discovery contract."""

    search = job.search_plan_json
    aliases = [str(value) for value in cast(list[object], search.get("aliases", []))]
    canonical = job.canonical_name[:160]
    if canonical not in aliases:
        aliases.insert(0, canonical)
    aliases = list(dict.fromkeys(value[:160] for value in aliases if value.strip()))[:30]
    manufacturer = str(search.get("manufacturer") or canonical.split(maxsplit=1)[0])[:120]
    model = str(search.get("model") or canonical)[:80]
    body_type = str(search.get("body_type") or "complete vehicle exterior")[:120]
    key = "target-" + hashlib.sha256(job.prototype_key.encode()).hexdigest()[:24]
    return VehicleSpec(
        key=key,
        requested_name=canonical,
        canonical_name=canonical,
        manufacturer=manufacturer,
        model=model,
        modification=cast(str | None, search.get("modification")),
        family=cast(str | None, search.get("family")),
        production_years=cast(str | None, search.get("production_period")),
        body_type=body_type,
        aliases=aliases,
        qid=cast(str | None, search.get("qid")),
        commons_category=cast(str | None, search.get("commons_category")),
        resolution_confidence=ResolutionConfidence(job.identity_confidence),
        ambiguity_notes=cast(str | None, search.get("ambiguity_notes")),
    )


def _reference_path(
    root: Path, job: CatalogueIllustrationJob, candidate: ReferenceCandidate
) -> Path:
    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[candidate.mime_type]
    identity = hashlib.sha256(candidate.original_file_url.encode()).hexdigest()[:20]
    return root / str(job.id) / f"reference-{identity}{suffix}"


async def discover_job(
    job: CatalogueIllustrationJob,
    *,
    client: DeepReferenceClient,
    artifacts: Path,
    html_fallback: bool,
    deep: bool = False,
) -> tuple[list[tuple[ReferenceCandidate, Path, dict[str, object]]], dict[str, object]]:
    vehicle = vehicle_spec_for_job(job)
    if deep:
        result = await client.discover(
            vehicle,
            direct_commons=True,
            commons_html=True,
            openverse=True,
        )
        candidates = result.candidates
        warnings = list(result.warnings)
        counts = result.counts.model_dump()
        deep_downloaded: list[tuple[ReferenceCandidate, Path, dict[str, object]]] = []
        for candidate in shortlist_candidates(vehicle, candidates, limit=MAX_STORED_REFERENCES):
            destination = _reference_path(artifacts, job, candidate)
            try:
                value = await download_reference(candidate, destination)
                technical = evaluate_reference_visual(
                    vehicle_key=job.prototype_key,
                    candidate=value,
                    candidate_path=destination,
                    semantic=None,
                ).model_dump(mode="json")
                deep_downloaded.append((value, destination, cast(dict[str, object], technical)))
            except ValueError as exc:
                warnings.append(f"{candidate.title!r} failed bounded retrieval: {exc}")
        return deep_downloaded, {
            "counts": counts,
            "warnings": sorted(set(warnings)),
            "commons_api_complete": not any(
                warning.startswith("Commons category discovery unavailable")
                or warning.startswith("Commons search discovery unavailable")
                for warning in warnings
            ),
            "commons_html_fallback_attempted": True,
            "openverse_supplementary": True,
            "discovery_mode": "deep",
            "candidate_count": len(candidates),
            "downloaded_count": len(deep_downloaded),
        }
    result = await client.discover(
        vehicle,
        direct_commons=True,
        commons_html=False,
        openverse=False,
    )
    candidates = result.candidates
    warnings = list(result.warnings)
    html_attempted = False
    if not candidates and html_fallback:
        html_attempted = True
        fallback = await client.discover(
            vehicle,
            direct_commons=False,
            commons_html=True,
            openverse=False,
        )
        candidates = fallback.candidates
        warnings.extend(fallback.warnings)
        counts = fallback.counts.model_dump()
    else:
        counts = result.counts.model_dump()
    shortlist = shortlist_candidates(vehicle, candidates, limit=MAX_STORED_REFERENCES)
    downloaded: list[tuple[ReferenceCandidate, Path, dict[str, object]]] = []
    for candidate in shortlist:
        destination = _reference_path(artifacts, job, candidate)
        try:
            value = await download_reference(candidate, destination)
            technical = evaluate_reference_visual(
                vehicle_key=job.prototype_key,
                candidate=value,
                candidate_path=destination,
                semantic=None,
            ).model_dump(mode="json")
            downloaded.append((value, destination, cast(dict[str, object], technical)))
        except ValueError as exc:
            warnings.append(f"{candidate.title!r} failed bounded retrieval: {exc}")
    return downloaded, {
        "counts": counts,
        "warnings": sorted(set(warnings)),
        "commons_api_complete": True,
        "commons_html_fallback_attempted": html_attempted,
        "openverse_supplementary": False,
        "discovery_mode": "bounded",
        "candidate_count": len(candidates),
        "downloaded_count": len(downloaded),
    }


async def persist_job_discovery(
    session: AsyncSession,
    job: CatalogueIllustrationJob,
    rows: list[tuple[ReferenceCandidate, Path, dict[str, object]]],
    diagnostics: dict[str, object],
) -> DiscoveryWriteResult:
    existing = set(
        await session.scalars(
            select(CatalogueIllustrationReference.reference_checksum).where(
                CatalogueIllustrationReference.illustration_job_id == job.id
            )
        )
    )
    ordinal = int(
        await session.scalar(
            select(func.max(CatalogueIllustrationReference.ordinal)).where(
                CatalogueIllustrationReference.illustration_job_id == job.id
            )
        )
        or 0
    )
    created = 0
    warnings = list(cast(list[str], diagnostics.get("warnings", [])))
    for candidate, path, technical_qa in rows:
        if candidate.checksum is None:
            continue
        checksum = bytes.fromhex(candidate.checksum)
        if checksum in existing:
            continue
        attribution = clean_credit(
            candidate.licence.attribution_text,
            fallback=clean_credit(
                candidate.creator,
                fallback="Creator identified on source page",
                maximum_length=500,
            ),
            maximum_length=1000,
        )
        licence_url = candidate.licence.url
        try:
            validate_reference_licence(candidate.licence.identifier, attribution, licence_url)
            if licence_url is None:
                raise FactoryError("reference licence URL is missing or invalid")
            source_page_url = validate_reference_url(candidate.source_page_url)
            original_file_url = validate_reference_url(candidate.original_file_url)
            retrieval_url = (
                validate_reference_url(candidate.retrieval_url) if candidate.retrieval_url else None
            )
        except (FactoryError, ValueError) as exc:
            warnings.append(f"Reference rejected during persistence validation: {exc}")
            continue
        ordinal += 1
        created += 1
        session.add(
            CatalogueIllustrationReference(
                id=deterministic_id("reference", f"{job.prototype_key}:{candidate.checksum}"),
                illustration_job_id=job.id,
                ordinal=ordinal,
                selected=False,
                source_system=candidate.source_system,
                source_page_url=source_page_url,
                original_file_url=original_file_url,
                retrieval_url=retrieval_url,
                creator=clean_credit(
                    candidate.creator,
                    fallback="Creator identified on source page",
                    maximum_length=500,
                ),
                licence_identifier=candidate.licence.identifier,
                licence_name=candidate.licence.name,
                licence_url=licence_url,
                attribution_text=attribution,
                attribution_required=candidate.licence.identifier == "cc-by",
                retrieved_at=candidate.retrieved_at,
                reference_checksum=checksum,
                width=candidate.width,
                height=candidate.height,
                mime_type=candidate.mime_type,
                reference_granularity=job.target_granularity,
                primary_verified=True,
                visual_qa_json={
                    **technical_qa,
                    "artifact_relative_path": f"{job.id}/{path.name}",
                },
                selection_reason=None,
            )
        )
    job.discovery_diagnostics_json = {
        **job.discovery_diagnostics_json,
        **diagnostics,
        "warnings": sorted(set(warnings)),
        "identity_resolved": True,
        "primary_page_verification": True,
    }
    if existing or created:
        job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
        job.unresolved_reason = "semantic_reference_assessment_required"
    elif warnings:
        job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
        job.unresolved_reason = "source_discovery_incomplete"
    else:
        job.status = CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE
        job.unresolved_reason = (
            "deep_discovery_exhausted"
            if diagnostics.get("discovery_mode") == "deep"
            else "bounded_commons_discovery_exhausted"
        )
    await session.flush()
    candidate_count = diagnostics.get("candidate_count", 0)
    if not isinstance(candidate_count, int):
        candidate_count = 0
    return DiscoveryWriteResult(
        prototype_key=job.prototype_key,
        candidates=candidate_count,
        downloaded=len(rows),
        created_references=created,
        warnings=tuple(sorted(set(warnings))),
    )


def _candidate_from_row(row: CatalogueIllustrationReference) -> ReferenceCandidate:
    return ReferenceCandidate.model_validate(
        {
            "source_system": row.source_system,
            "source_page_url": row.source_page_url,
            "original_file_url": row.original_file_url,
            "retrieval_url": row.retrieval_url,
            "canonical_entity_qid": None,
            "title": row.source_page_url.rsplit("/", maxsplit=1)[-1],
            "creator": row.creator,
            "licence": {
                "identifier": row.licence_identifier,
                "name": row.licence_name,
                "url": row.licence_url,
                "author": row.creator,
                "attribution_text": row.attribution_text,
                "eligible": True,
            },
            "retrieved_at": row.retrieved_at,
            "width": row.width,
            "height": row.height,
            "mime_type": row.mime_type,
            "checksum": row.reference_checksum.hex(),
            "raw_metadata": {"primary_verified": row.primary_verified},
            "matching_confidence": "high",
        }
    )


async def assess_job_reference(
    session: AsyncSession,
    *,
    artifacts: Path,
    prototype_key: str,
    checksum: str,
    semantic: ReferenceVisualSemanticInput,
    select_for_generation: bool,
) -> ReferenceAssessmentResult:
    job = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == prototype_key
        )
    )
    if job is None:
        raise ValueError("unknown prototype key")
    if semantic.vehicle_key != prototype_key or semantic.candidate_checksum != checksum:
        raise ValueError("semantic assessment must match the target and reference checksum")
    row = await session.scalar(
        select(CatalogueIllustrationReference).where(
            CatalogueIllustrationReference.illustration_job_id == job.id,
            CatalogueIllustrationReference.reference_checksum == bytes.fromhex(checksum),
        )
    )
    if row is None:
        raise ValueError("unknown reference checksum")
    relative = cast(dict[str, object], row.visual_qa_json or {}).get("artifact_relative_path")
    if (
        not isinstance(relative, str)
        or Path(relative).is_absolute()
        or ".." in Path(relative).parts
    ):
        raise ValueError("reference artifact path is invalid")
    candidate_path = artifacts / relative
    assessment = evaluate_reference_visual(
        vehicle_key=prototype_key,
        candidate=_candidate_from_row(row),
        candidate_path=candidate_path,
        semantic=semantic,
    )
    if select_for_generation and assessment.recommendation != "pass":
        raise ValueError("only a passed reference may be selected")
    row.visual_qa_json = {
        **assessment.model_dump(mode="json"),
        "artifact_relative_path": relative,
    }
    row.reference_granularity = assessment.identity_granularity
    if assessment.recommendation != "pass":
        row.selected = False
    elif select_for_generation:
        row.selected = True
    row.selection_reason = (
        "Selected after checksum-bound production image-level reference QA"
        if select_for_generation
        else row.selection_reason
    )
    if select_for_generation:
        selected = list(
            await session.scalars(
                select(CatalogueIllustrationReference)
                .where(
                    CatalogueIllustrationReference.illustration_job_id == job.id,
                    CatalogueIllustrationReference.selected.is_(True),
                )
                .order_by(CatalogueIllustrationReference.ordinal)
            )
        )
        references: list[R1Reference] = []
        for selected_row in selected:
            qa_json = cast(dict[str, object], selected_row.visual_qa_json or {})
            references.append(
                R1Reference(
                    candidate=_candidate_from_row(selected_row),
                    local_path=str(qa_json["artifact_relative_path"]),
                    discovered_via=["commons_search"],
                    visual_assessment=ReferenceVisualAssessment.model_validate(
                        {
                            key: value
                            for key, value in qa_json.items()
                            if key != "artifact_relative_path"
                        }
                    ),
                )
            )
        packet = build_generation_packet_v2(
            vehicle_spec_for_job(job),
            references,
            provider="openai-built-in-imagegen",
            model="configured-built-in-model",
        ).model_dump(mode="json")
        packet["vehicle_key"] = job.prototype_key
        packet["generation_mode"] = IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING
        packet["visual_conditioning_used"] = True
        job.generation_packet_json = packet
        job.target_granularity = assessment.identity_granularity
        for plan in await session.scalars(
            select(CatalogueIllustrationItemPlan).where(
                CatalogueIllustrationItemPlan.illustration_job_id == job.id
            )
        ):
            plan.coverage_granularity = assessment.identity_granularity
    await reconcile_reference_review_state(session, job)
    await session.flush()
    return ReferenceAssessmentResult(
        prototype_key=prototype_key,
        checksum=checksum,
        recommendation=assessment.recommendation,
        selected=select_for_generation,
        total_score=assessment.total_score,
    )


async def attach_reference_artifact(
    session: AsyncSession,
    *,
    artifacts: Path,
    prototype_key: str,
    checksum: str,
    candidate_path: Path,
) -> str:
    """Attach an existing local reference binary after strict checksum/path validation."""

    relative = _validated_artifact_relative(artifacts, candidate_path, checksum)
    job = await session.scalar(
        select(CatalogueIllustrationJob).where(
            CatalogueIllustrationJob.prototype_key == prototype_key
        )
    )
    if job is None:
        raise ValueError("unknown prototype key")
    row = await session.scalar(
        select(CatalogueIllustrationReference).where(
            CatalogueIllustrationReference.illustration_job_id == job.id,
            CatalogueIllustrationReference.reference_checksum == bytes.fromhex(checksum),
        )
    )
    if row is None:
        raise ValueError("unknown reference checksum")
    row.visual_qa_json = {
        **cast(dict[str, object], row.visual_qa_json or {}),
        "artifact_relative_path": relative,
    }
    await session.flush()
    return relative


def _validated_artifact_relative(artifacts: Path, candidate_path: Path, checksum: str) -> str:
    root = artifacts.resolve()
    path = candidate_path.resolve()
    if not path.is_file() or not path.is_relative_to(root):
        raise ValueError("reference artifact must be a file inside the reference artifact root")
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("reference artifact checksum does not match the stored reference")
    return path.relative_to(root).as_posix()


async def reconcile_reference_review_state(
    session: AsyncSession, job: CatalogueIllustrationJob
) -> None:
    """Derive reference-stage state without disturbing generated/reviewed jobs."""

    if job.status not in {
        CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED,
        CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE,
        CatalogueIllustrationStatus.GENERATION_READY,
    }:
        return
    references = list(
        await session.scalars(
            select(CatalogueIllustrationReference)
            .where(CatalogueIllustrationReference.illustration_job_id == job.id)
            .order_by(CatalogueIllustrationReference.ordinal)
        )
    )
    outcomes = [
        cast(dict[str, object], row.visual_qa_json or {}).get("recommendation")
        for row in references
    ]
    selected_passes = sum(
        row.selected and outcome == "pass"
        for row, outcome in zip(references, outcomes, strict=True)
    )
    dossier = dossier_from_search_plan(job.search_plan_json)
    if dossier is not None:
        gate = evaluate_generation_gate(
            prototype_key=job.prototype_key,
            identity_confidence=job.identity_confidence,
            dossier=dossier,
            selected_generation_inputs=selected_passes,
            generation_packet_ready=job.generation_packet_json is not None,
        )
        if gate.allowed:
            job.status = CatalogueIllustrationStatus.GENERATION_READY
            job.unresolved_reason = None
        else:
            job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
            job.unresolved_reason = gate.reasons[0]
    elif selected_passes:
        job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
        job.unresolved_reason = "prototype_research_required"
    elif any(outcome in {None, "review"} for outcome in outcomes):
        job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
        job.unresolved_reason = "semantic_reference_assessment_required"
    elif any(outcome == "pass" for outcome in outcomes):
        job.status = CatalogueIllustrationStatus.REFERENCE_REVIEW_REQUIRED
        job.unresolved_reason = "generation_reference_selection_required"
    elif references and all(outcome == "reject" for outcome in outcomes):
        job.status = CatalogueIllustrationStatus.NO_LAWFUL_REFERENCE
        job.unresolved_reason = "lawful_references_visually_rejected"
