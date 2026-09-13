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

from sqlalchemy import select

from scale_model_collection.catalogue_illustration_factory import (
    build_plan,
    import_closed_experiment,
    load_factory,
    metrics,
    reconcile_processing_states,
    sanitized_closed_evidence,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationReference,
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
    commands.add_parser("metrics")
    exported = commands.add_parser("export-evidence")
    exported.add_argument("--output", type=Path)
    bundle = commands.add_parser("review-bundle")
    bundle.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_REPOSITORY / "artifacts/catalogue-illustration-factory/review.json",
    )
    return parser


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
            ).order_by(
                CatalogueIllustrationAttempt.illustration_job_id,
                CatalogueIllustrationAttempt.attempt_number,
            )
        )
    ).all()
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
                "source_page": page,
                "creator": creator,
                "licence": licence,
                "licence_url": licence_url,
                "selected": selected,
                "visual_qa": qa,
            }
        )
    attempts_by_job: dict[UUID, list[dict[str, object]]] = {}
    for job_id, number, provider, model, recommendation, qa, media_id in attempts:
        attempts_by_job.setdefault(job_id, []).append(
            {
                "attempt": number,
                "provider": provider,
                "model": model,
                "qa_recommendation": recommendation,
                "candidate_qa": qa,
                "catalogue_media_id": media_id,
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
        if args.command == "reconcile":
            async with database.sessions.begin() as session:
                result = await reconcile_processing_states(session, apply=args.apply)
            _emit(asdict(result))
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
