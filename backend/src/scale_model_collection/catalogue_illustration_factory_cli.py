"""Host-authorized operator CLI for the P3.6B production illustration factory."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import httpx
from sqlalchemy import and_, func, or_, select

from scale_model_collection.catalogue_illustration_backfill import (
    assess_job_reference,
    attach_reference_artifact,
    discover_job,
    persist_job_discovery,
)
from scale_model_collection.catalogue_illustration_factory import (
    CAMPAIGN_REVIEW_ACTION,
    build_plan,
    campaign_next_candidates,
    campaign_wave_summary,
    import_closed_experiment,
    import_generated_candidate,
    import_replacement_candidate,
    load_factory,
    metrics,
    reconcile_processing_states,
    record_campaign_review,
    record_research_dossier,
    remaining_workload,
    sanitized_closed_evidence,
)
from scale_model_collection.catalogue_illustration_poc import SemanticQaInput
from scale_model_collection.catalogue_illustration_r4 import R4CandidateQaInput
from scale_model_collection.catalogue_illustration_reaudit import (
    SourceReleaseReauditFinding,
    record_source_release_reaudit,
    source_release_reaudit_summary,
)
from scale_model_collection.catalogue_illustration_research import (
    IllustrationSourceRole,
    PrototypeResearchDossier,
    dossier_from_search_plan,
)
from scale_model_collection.catalogue_illustration_revision import (
    DeepReferenceClient,
    ReferenceVisualSemanticInput,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationReference,
    CatalogueMedia,
)
from scale_model_collection.storage import build_object_storage

DEFAULT_REPOSITORY = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = DEFAULT_REPOSITORY / "reference/catalogue/illustration-factory-v1.json"


def _default(value: object) -> str:
    if isinstance(value, UUID | datetime | date | Path):
        return str(value)
    raise TypeError


def _emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=_default))


def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected UUID") from exc


def _review_provenance(
    *,
    campaign_review: dict[str, object] | None,
    reviewer_user_id: UUID | None,
    reviewed_at: datetime | None,
    review_reason: str | None,
) -> dict[str, object] | None:
    if campaign_review is not None:
        return campaign_review
    if reviewer_user_id is None:
        return None
    return {
        "reviewer_type": "owner",
        "reviewer_user_id": reviewer_user_id,
        "timestamp": reviewed_at,
        "reason": review_reason,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-illustration-factory")
    parser.add_argument("--repository", type=Path, default=DEFAULT_REPOSITORY)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--apply", action="store_true")
    imported = commands.add_parser("import-r1")
    imported.add_argument("--submitter", type=_uuid, required=True)
    imported.add_argument("--apply", action="store_true")
    reconcile = commands.add_parser("reconcile")
    reconcile.add_argument("--apply", action="store_true")
    discover = commands.add_parser("discover")
    discover.add_argument("--job", action="append", default=[])
    discover.add_argument("--limit", type=int)
    discover.add_argument("--skip-html-fallback", action="store_true")
    discover.add_argument("--deep", action="store_true")
    discover.add_argument("--include-exhausted", action="store_true")
    discover.add_argument("--apply", action="store_true")
    assess = commands.add_parser("assess-reference")
    assess.add_argument("prototype_key")
    assess.add_argument("checksum")
    assess.add_argument("semantic_json", type=Path)
    assess.add_argument("--select", action="store_true")
    attach = commands.add_parser("attach-reference-artifact")
    attach.add_argument("prototype_key")
    attach.add_argument("checksum")
    attach.add_argument("candidate", type=Path)
    attach.add_argument("--apply", action="store_true")
    candidate = commands.add_parser("record-candidate")
    candidate.add_argument("prototype_key")
    candidate.add_argument("candidate", type=Path)
    candidate.add_argument("semantic_json", type=Path)
    candidate.add_argument("--submitter", type=_uuid, required=True)
    candidate.add_argument("--provider", default="openai-built-in-imagegen")
    candidate.add_argument("--model", default="configured-built-in-model")
    candidate.add_argument("--correction", action="append", default=[])
    candidate.add_argument("--recovery-reason")
    candidate.add_argument("--apply", action="store_true")
    replacement = commands.add_parser("record-r4-replacement")
    replacement.add_argument("prototype_key")
    replacement.add_argument("candidate", type=Path)
    replacement.add_argument("assessment_json", type=Path)
    replacement.add_argument("--submitter", type=_uuid, required=True)
    replacement.add_argument("--provider", default="openai-built-in-imagegen")
    replacement.add_argument("--model", default="configured-built-in-model")
    replacement.add_argument("--apply", action="store_true")
    commands.add_parser("metrics")
    commands.add_parser("workload")
    research = commands.add_parser("record-research")
    research.add_argument("prototype_key")
    research.add_argument("dossier_json", type=Path)
    research.add_argument("--apply", action="store_true")
    exported = commands.add_parser("export-evidence")
    exported.add_argument("--output", type=Path)
    bundle = commands.add_parser("review-bundle")
    bundle.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REPOSITORY / "artifacts/catalogue-illustration-factory/review.json",
    )
    campaign_next = commands.add_parser("campaign-next")
    campaign_next.add_argument("--limit", type=int, default=10)
    campaign_review = commands.add_parser("campaign-review")
    campaign_review.add_argument("prototype_key")
    campaign_review.add_argument(
        "decision", choices=("approved", "rejected", "retry", "deep_research_required")
    )
    campaign_review.add_argument("--reviewer", type=_uuid, required=True)
    campaign_review.add_argument("--campaign", required=True)
    campaign_review.add_argument("--confidence", choices=("high", "medium", "low"), required=True)
    campaign_review.add_argument("--evidence-fingerprint", required=True)
    campaign_review.add_argument("--reason", required=True)
    campaign_review.add_argument("--apply", action="store_true")
    campaign_summary = commands.add_parser("campaign-summary")
    campaign_summary.add_argument("--campaign", required=True)
    campaign_summary.add_argument("--limit", type=int, default=10)
    campaign_summary.add_argument("--output", type=Path)
    reaudit_record = commands.add_parser("reaudit-record")
    reaudit_record.add_argument("finding_json", type=Path)
    reaudit_record.add_argument("--actor", type=_uuid, required=True)
    reaudit_record.add_argument("--apply", action="store_true")
    commands.add_parser("reaudit-summary")
    return parser


def enforce_r7c_candidate_boundary(args: argparse.Namespace) -> None:
    """Keep historical record-candidate useful for read-only evaluation, never registration."""

    if args.command == "record-candidate" and args.apply:
        raise SystemExit(
            "record-candidate --apply is retired; register an eligible sealed R7 result "
            "through smc-r7-register-candidate"
        )


async def _review_bundle(session: object) -> dict[str, object]:
    from sqlalchemy.ext.asyncio import AsyncSession

    typed = session
    if not isinstance(typed, AsyncSession):
        raise TypeError("expected AsyncSession")
    jobs = list(
        await typed.scalars(
            select(CatalogueIllustrationJob).order_by(CatalogueIllustrationJob.prototype_key)
        )
    )
    plans = (
        await typed.execute(
            select(
                CatalogueIllustrationItemPlan.illustration_job_id,
                CatalogueIllustrationItemPlan.catalogue_item_id,
                CatalogueIllustrationItemPlan.planning_status,
                CatalogueIllustrationItemPlan.unresolved_reason,
            ).order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
        )
    ).all()
    references = (
        await typed.execute(
            select(
                CatalogueIllustrationReference.illustration_job_id,
                CatalogueIllustrationReference.source_page_url,
                CatalogueIllustrationReference.creator,
                CatalogueIllustrationReference.licence_identifier,
                CatalogueIllustrationReference.licence_url,
                CatalogueIllustrationReference.selected,
                CatalogueIllustrationReference.visual_qa_json,
            ).order_by(
                CatalogueIllustrationReference.illustration_job_id,
                CatalogueIllustrationReference.ordinal,
            )
        )
    ).all()
    attempts = (
        await typed.execute(
            select(
                CatalogueIllustrationAttempt.illustration_job_id,
                CatalogueIllustrationAttempt.attempt_number,
                CatalogueIllustrationAttempt.provider,
                CatalogueIllustrationAttempt.model,
                CatalogueIllustrationAttempt.qa_recommendation,
                CatalogueIllustrationAttempt.candidate_qa_json,
                CatalogueIllustrationAttempt.catalogue_media_id,
                CatalogueMedia.reviewer_user_id,
                CatalogueMedia.reviewed_at,
                CatalogueMedia.review_reason,
            )
            .order_by(
                CatalogueIllustrationAttempt.illustration_job_id,
                CatalogueIllustrationAttempt.attempt_number,
            )
            .outerjoin(
                CatalogueMedia,
                CatalogueMedia.id == CatalogueIllustrationAttempt.catalogue_media_id,
            )
        )
    ).all()
    campaign_events = list(
        await typed.scalars(
            select(AuditEvent)
            .where(AuditEvent.action == CAMPAIGN_REVIEW_ACTION)
            .order_by(AuditEvent.created_at, AuditEvent.id)
        )
    )
    campaign_review_by_media = {
        event.resource_id: {
            **event.metadata_json,
            "reviewer_type": "assistant_campaign",
            "reviewer_user_id": event.actor_user_id,
            "timestamp": event.created_at,
        }
        for event in campaign_events
        if event.resource_id is not None
    }
    plans_by_job: dict[UUID, list[dict[str, object]]] = {}
    unresolved: list[dict[str, object]] = []
    for job_id, item_id, status, reason in plans:
        value = {"catalogue_item_id": item_id, "status": status, "reason": reason}
        if job_id is None:
            unresolved.append(value)
        else:
            plans_by_job.setdefault(job_id, []).append(value)
    refs_by_job: dict[UUID, list[dict[str, object]]] = {}
    for job_id, page, creator, licence, licence_url, selected, qa in references:
        refs_by_job.setdefault(job_id, []).append(
            {
                "source_role": IllustrationSourceRole.GENERATION_INPUT,
                "source_page": page,
                "creator": creator,
                "licence": licence,
                "licence_url": licence_url,
                "selected": selected,
                "visual_qa": qa,
            }
        )
    attempts_by_job: dict[UUID, list[dict[str, object]]] = {}
    for (
        job_id,
        number,
        provider,
        model,
        recommendation,
        qa,
        media_id,
        reviewer_user_id,
        reviewed_at,
        review_reason,
    ) in attempts:
        review = _review_provenance(
            campaign_review=campaign_review_by_media.get(media_id),
            reviewer_user_id=reviewer_user_id,
            reviewed_at=reviewed_at,
            review_reason=review_reason,
        )
        attempts_by_job.setdefault(job_id, []).append(
            {
                "attempt": number,
                "provider": provider,
                "model": model,
                "qa_recommendation": recommendation,
                "candidate_qa": qa,
                "catalogue_media_id": media_id,
                "review": review,
            }
        )
    return {
        "notice": (
            "Generated Catalogue illustrations represent real vehicle prototypes or labelled "
            "base/family fallbacks, never a specific physical scale-model release."
        ),
        "jobs": [
            {
                "prototype_key": row.prototype_key,
                "canonical_name": row.canonical_name,
                "identity_confidence": row.identity_confidence,
                "granularity": row.target_granularity,
                "status": row.status,
                "catalogue_items": plans_by_job.get(row.id, []),
                "references": refs_by_job.get(row.id, []),
                "verification_sources": (
                    [source.model_dump(mode="json") for source in dossier.verification_sources]
                    if (dossier := dossier_from_search_plan(row.search_plan_json))
                    else []
                ),
                "prototype_facts": dossier.facts.model_dump(mode="json") if dossier else None,
                "attempts": attempts_by_job.get(row.id, []),
                "generation_packet": row.generation_packet_json,
                "warnings": row.discovery_diagnostics_json.get("warnings", []),
                "review_reason": row.review_reason,
            }
            for row in jobs
        ],
        "unresolved_items": unresolved,
    }


async def run(args: argparse.Namespace) -> int:
    enforce_r7c_candidate_boundary(args)
    repository = args.repository.resolve()
    manifest, paths = load_factory(repository, args.manifest.resolve())
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        if args.command == "plan":
            async with database.sessions.begin() as session:
                plan_result = await build_plan(session, manifest, paths, apply=args.apply)
            _emit(asdict(plan_result))
            return 0
        if args.command == "import-r1":
            storage = build_object_storage(settings)
            async with database.sessions.begin() as session:
                import_result = await import_closed_experiment(
                    session,
                    storage,
                    settings,
                    manifest,
                    paths,
                    submitter_user_id=args.submitter,
                    apply=args.apply,
                )
            _emit(asdict(import_result))
            return 0
        if args.command == "metrics":
            async with database.sessions() as session:
                _emit(await metrics(session))
            return 0
        if args.command == "workload":
            async with database.sessions() as session:
                _emit(await remaining_workload(session))
            return 0
        if args.command == "reaudit-record":
            payload = json.loads(args.finding_json.read_text(encoding="utf-8"))
            finding_payloads = payload if isinstance(payload, list) else [payload]
            findings = [
                SourceReleaseReauditFinding.model_validate(finding_payload)
                for finding_payload in finding_payloads
            ]
            async with database.sessions.begin() as session:
                reaudit_results = [
                    await record_source_release_reaudit(
                        session,
                        finding=finding,
                        actor_user_id=args.actor,
                        apply=args.apply,
                    )
                    for finding in findings
                ]
            _emit(
                reaudit_results[0]
                if len(reaudit_results) == 1
                else {"count": len(reaudit_results), "results": reaudit_results}
            )
            return 0
        if args.command == "reaudit-summary":
            async with database.sessions() as session:
                _emit(await source_release_reaudit_summary(session))
            return 0
        if args.command == "campaign-next":
            async with database.sessions() as session:
                candidates = await campaign_next_candidates(session, limit=args.limit)
            _emit({"candidates": candidates, "count": len(candidates)})
            return 0
        if args.command == "campaign-review":
            async with database.sessions.begin() as session:
                review_result = await record_campaign_review(
                    session,
                    settings,
                    prototype_key=args.prototype_key,
                    decision=args.decision,
                    reviewer_user_id=args.reviewer,
                    campaign_id=args.campaign,
                    confidence=args.confidence,
                    evidence_fingerprint=args.evidence_fingerprint,
                    reason=args.reason,
                    apply=args.apply,
                )
            _emit(asdict(review_result))
            return 0
        if args.command == "campaign-summary":
            async with database.sessions() as session:
                summary = await campaign_wave_summary(
                    session, campaign_id=args.campaign, next_limit=args.limit
                )
            if args.output is not None:
                output = args.output.resolve()
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(
                    json.dumps(
                        summary,
                        ensure_ascii=False,
                        sort_keys=True,
                        indent=2,
                        default=_default,
                    ),
                    encoding="utf-8",
                )
                _emit({"campaign_summary": output, "checkpoint": summary["checkpoint"]})
            else:
                _emit(summary)
            return 0
        if args.command == "record-research":
            dossier = PrototypeResearchDossier.model_validate_json(
                args.dossier_json.read_text(encoding="utf-8")
            )
            async with database.sessions.begin() as session:
                research_result = await record_research_dossier(
                    session,
                    prototype_key=args.prototype_key,
                    dossier=dossier,
                    apply=args.apply,
                )
            _emit(asdict(research_result))
            return 0
        if args.command == "discover":
            requested = set(args.job)
            async with database.sessions() as session:
                statement = (
                    select(CatalogueIllustrationJob.id)
                    .join(
                        CatalogueIllustrationItemPlan,
                        CatalogueIllustrationItemPlan.illustration_job_id
                        == CatalogueIllustrationJob.id,
                    )
                    .where(
                        or_(
                            CatalogueIllustrationJob.status.in_(["planned", "reference_searching"]),
                            and_(
                                CatalogueIllustrationJob.status == "reference_review_required",
                                ~select(CatalogueIllustrationReference.id)
                                .where(
                                    CatalogueIllustrationReference.illustration_job_id
                                    == CatalogueIllustrationJob.id
                                )
                                .exists(),
                            ),
                            and_(
                                args.include_exhausted,
                                CatalogueIllustrationJob.status == "no_lawful_reference",
                                CatalogueIllustrationJob.unresolved_reason
                                == "bounded_commons_discovery_exhausted",
                            ),
                        )
                    )
                    .group_by(CatalogueIllustrationJob.id)
                    .order_by(
                        func.count(CatalogueIllustrationItemPlan.id).desc(),
                        CatalogueIllustrationJob.prototype_key,
                    )
                )
                job_ids = list(await session.scalars(statement))
                if requested:
                    known = {
                        row.prototype_key: row.id
                        for row in await session.scalars(
                            select(CatalogueIllustrationJob).where(
                                CatalogueIllustrationJob.prototype_key.in_(requested)
                            )
                        )
                    }
                    missing = requested - set(known)
                    if missing:
                        raise ValueError(f"unknown prototype key(s): {', '.join(sorted(missing))}")
                    job_ids = [known[key] for key in sorted(requested)]
                if args.limit is not None:
                    if args.limit < 1:
                        raise ValueError("--limit must be positive")
                    job_ids = job_ids[: args.limit]
            if not args.apply:
                _emit({"queued_jobs": len(job_ids), "dry_run": True})
                return 0
            artifacts = repository / "artifacts/catalogue-illustration-factory/references-r1"
            results: list[dict[str, object]] = []
            async with httpx.AsyncClient(
                headers={
                    "User-Agent": ("ScaleModelCollection-P3.6B-R1/1.0 (github.com/oshaltaev-1995)"),
                    "Accept": "application/json",
                },
                timeout=httpx.Timeout(30.0, connect=8.0, read=30.0, write=8.0, pool=8.0),
                follow_redirects=False,
            ) as source_client:
                client = DeepReferenceClient(source_client)
                for index, job_id in enumerate(job_ids, start=1):
                    result_row: dict[str, object]
                    async with database.sessions.begin() as session:
                        job = await session.get(CatalogueIllustrationJob, job_id)
                        allowed_statuses = {
                            "planned",
                            "reference_searching",
                            "reference_review_required",
                        }
                        if args.include_exhausted:
                            allowed_statuses.add("no_lawful_reference")
                        if job is None or job.status not in allowed_statuses:
                            continue
                        job.status = "reference_searching"
                    try:
                        rows, diagnostics = await discover_job(
                            job,
                            client=client,
                            artifacts=artifacts,
                            html_fallback=not args.skip_html_fallback,
                            deep=args.deep,
                        )
                    except Exception as exc:  # noqa: BLE001 -- checkpoint the operator failure
                        async with database.sessions.begin() as session:
                            failed = await session.get(CatalogueIllustrationJob, job_id)
                            if failed is not None:
                                failed.status = "reference_review_required"
                                failed.unresolved_reason = "source_discovery_failed_safely"
                                failed.discovery_diagnostics_json = {
                                    **failed.discovery_diagnostics_json,
                                    "warnings": [f"Discovery failed safely: {type(exc).__name__}"],
                                }
                        result_row = {
                            "prototype_key": job.prototype_key,
                            "error": type(exc).__name__,
                        }
                    else:
                        async with database.sessions.begin() as session:
                            current = await session.get(CatalogueIllustrationJob, job_id)
                            if current is None:
                                continue
                            written = await persist_job_discovery(
                                session, current, rows, diagnostics
                            )
                        result_row = asdict(written)
                    results.append(result_row)
                    print(
                        json.dumps(
                            {"progress": f"{index}/{len(job_ids)}", **result_row},
                            ensure_ascii=False,
                            default=_default,
                        ),
                        flush=True,
                    )
            _emit(
                {
                    "processed_jobs": len(results),
                    "references_created": sum(
                        value if isinstance(value := row.get("created_references", 0), int) else 0
                        for row in results
                    ),
                    "failures": sum("error" in row for row in results),
                    "dry_run": False,
                }
            )
            return 0
        if args.command == "attach-reference-artifact":
            if not args.apply:
                _emit({"dry_run": True, "candidate": args.candidate.resolve()})
                return 0
            async with database.sessions.begin() as session:
                relative = await attach_reference_artifact(
                    session,
                    artifacts=(
                        repository / "artifacts/catalogue-illustration-factory/references-r1"
                    ),
                    prototype_key=args.prototype_key,
                    checksum=args.checksum,
                    candidate_path=args.candidate,
                )
            _emit({"artifact_relative_path": relative})
            return 0
        if args.command == "assess-reference":
            semantic = ReferenceVisualSemanticInput.model_validate_json(
                args.semantic_json.read_text(encoding="utf-8")
            )
            async with database.sessions.begin() as session:
                assessment = await assess_job_reference(
                    session,
                    artifacts=(
                        repository / "artifacts/catalogue-illustration-factory/references-r1"
                    ),
                    prototype_key=args.prototype_key,
                    checksum=args.checksum,
                    semantic=semantic,
                    select_for_generation=args.select,
                )
            _emit(asdict(assessment))
            return 0
        if args.command == "record-candidate":
            candidate_semantic = SemanticQaInput.model_validate_json(
                args.semantic_json.read_text(encoding="utf-8")
            )
            storage = build_object_storage(settings)
            async with database.sessions.begin() as session:
                result = await import_generated_candidate(
                    session,
                    storage,
                    settings,
                    prototype_key=args.prototype_key,
                    candidate_path=args.candidate.resolve(),
                    submitter_user_id=args.submitter,
                    semantic=candidate_semantic,
                    provider=args.provider,
                    model=args.model,
                    correction_instructions=args.correction,
                    recovery_reason=args.recovery_reason,
                    apply=args.apply,
                )
            _emit(asdict(result))
            return 0
        if args.command == "record-r4-replacement":
            r4_assessment = R4CandidateQaInput.model_validate_json(
                args.assessment_json.read_text(encoding="utf-8")
            )
            storage = build_object_storage(settings)
            async with database.sessions.begin() as session:
                replacement_result = await import_replacement_candidate(
                    session,
                    storage,
                    settings,
                    prototype_key=args.prototype_key,
                    candidate_path=args.candidate.resolve(),
                    submitter_user_id=args.submitter,
                    assessment=r4_assessment,
                    provider=args.provider,
                    model=args.model,
                    apply=args.apply,
                )
            _emit(asdict(replacement_result))
            return 0
        if args.command == "reconcile":
            async with database.sessions.begin() as session:
                reconcile_result = await reconcile_processing_states(session, apply=args.apply)
            _emit(asdict(reconcile_result))
            return 0
        if args.command == "export-evidence":
            output = (args.output or paths.sanitized_manifest).resolve()
            value = sanitized_closed_evidence(manifest, paths)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=_default),
                encoding="utf-8",
            )
            targets = value["targets"]
            if not isinstance(targets, list):
                raise TypeError("sanitized targets must be a list")
            _emit({"sanitized_evidence": output, "targets": len(targets)})
            return 0
        if args.command == "review-bundle":
            async with database.sessions() as session:
                value = await _review_bundle(session)
            output = args.output.resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=_default),
                encoding="utf-8",
            )
            jobs = value["jobs"]
            if not isinstance(jobs, list):
                raise TypeError("review bundle jobs must be a list")
            _emit({"review_bundle": output, "jobs": len(jobs)})
            return 0
        raise AssertionError("unreachable")
    finally:
        await database.dispose()


def run_cli(argv: Sequence[str]) -> int:
    return asyncio.run(run(build_parser().parse_args(argv)))


def main() -> None:
    raise SystemExit(run_cli(__import__("sys").argv[1:]))
