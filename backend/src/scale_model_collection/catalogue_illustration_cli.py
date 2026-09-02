"""Operator CLI for the isolated P3.6A illustration feasibility experiment."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
from PIL import Image

from scale_model_collection.catalogue_illustration_poc import (
    AttemptRecord,
    PocRun,
    PocState,
    SemanticQaInput,
    VehicleRunResult,
    WikimediaPocClient,
    build_generation_packet,
    compute_metrics,
    download_reference,
    evaluate_candidate,
    load_manifest,
    load_or_initialize_run,
    render_review_bundle,
    save_run,
    select_references,
)

DEFAULT_MANIFEST = Path("../reference/catalogue/illustration-poc-v1.json")
DEFAULT_ARTIFACTS = Path("../artifacts/catalogue-illustration-poc")


def _paths(args: argparse.Namespace) -> tuple[Path, Path, Path]:
    manifest = args.manifest.resolve()
    artifacts = args.artifacts.resolve()
    state = artifacts / "poc-state.json"
    return manifest, artifacts, state


def _emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-illustration-poc")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("discover")
    packet = commands.add_parser("packets")
    packet.add_argument("--provider", default="openai-built-in-imagegen")
    packet.add_argument("--model", default="configured-built-in-model")
    record = commands.add_parser("record-generation")
    record.add_argument("vehicle_key")
    record.add_argument("candidate", type=Path)
    record.add_argument("--provider", default="openai-built-in-imagegen")
    record.add_argument("--model", default="configured-built-in-model")
    record.add_argument("--correction", action="append", default=[])
    qa = commands.add_parser("qa")
    qa.add_argument("vehicle_key")
    qa.add_argument("--attempt", type=int)
    qa.add_argument("--semantic-json", type=Path)
    exclude = commands.add_parser("exclude-reference")
    exclude.add_argument("vehicle_key")
    exclude.add_argument("checksum")
    exclude.add_argument("--reason", required=True)
    commands.add_parser("report")
    commands.add_parser("metrics")
    return parser


def _replace_result(run: PocRun, replacement: VehicleRunResult) -> PocRun:
    vehicles = [
        replacement if row.vehicle_key == replacement.vehicle_key else row for row in run.vehicles
    ]
    return run.model_copy(update={"vehicles": vehicles, "updated_at": datetime.now(UTC)})


async def _discover(args: argparse.Namespace) -> int:
    manifest_path, artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    run = load_or_initialize_run(manifest, state_path)
    client = WikimediaPocClient()
    qids = [vehicle.qid for vehicle in manifest.vehicles if vehicle.qid]
    verified = await client.verify_qids(qids)
    for vehicle in manifest.vehicles:
        current = next(row for row in run.vehicles if row.vehicle_key == vehicle.key)
        if current.attempts:
            continue
        warnings = list(current.warnings)
        if vehicle.qid not in verified:
            warnings.append("Wikidata QID could not be verified during this run")
        try:
            raw = await client.commons_category(vehicle)
        except (ValueError, httpx.HTTPError) as exc:
            warnings.append(f"Commons metadata request failed safely: {type(exc).__name__}")
            raw = []
        selected = select_references(vehicle, raw, limit=2)
        stored = []
        for candidate in selected:
            suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[
                candidate.mime_type
            ]
            identity = hashlib.sha256(candidate.original_file_url.encode()).hexdigest()[:16]
            path = artifacts / "references" / vehicle.key / f"reference-{identity}{suffix}"
            try:
                stored.append(await download_reference(candidate, path))
            except ValueError as exc:
                warnings.append(
                    f"Reference {candidate.title!r} rejected during bounded download: {exc}"
                )
            await asyncio.sleep(0.5)
        state = PocState.REFERENCES_FOUND if stored else PocState.NO_ELIGIBLE_REFERENCE
        action = current.suggested_action if stored else "leave_missing"
        run = _replace_result(
            run,
            current.model_copy(
                update={
                    "state": state,
                    "references": stored,
                    "warnings": sorted(set(warnings)),
                    "suggested_action": action,
                }
            ),
        )
        save_run(run, state_path)
    _emit({"state": str(state_path), "metrics": compute_metrics(run)})
    return 0


def _packets(args: argparse.Namespace) -> int:
    manifest_path, _artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    run = load_or_initialize_run(manifest, state_path)
    for vehicle in manifest.vehicles:
        current = next(row for row in run.vehicles if row.vehicle_key == vehicle.key)
        if not current.references:
            continue
        packet = build_generation_packet(
            vehicle, current.references, provider=args.provider, model=args.model
        )
        run = _replace_result(
            run,
            current.model_copy(
                update={
                    "packet": packet,
                    "target_granularity": packet.target_granularity,
                    "state": PocState.GENERATION_READY,
                }
            ),
        )
    save_run(run, state_path)
    _emit({"packets": sum(row.packet is not None for row in run.vehicles), "state": state_path})
    return 0


def _record_generation(args: argparse.Namespace) -> int:
    manifest_path, artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    run = load_or_initialize_run(manifest, state_path)
    current = next((row for row in run.vehicles if row.vehicle_key == args.vehicle_key), None)
    if current is None or current.packet is None:
        raise ValueError("vehicle does not have a generation packet")
    source = args.candidate.resolve()
    with Image.open(source) as image:
        image.load()
        if image.format != "PNG":
            raise ValueError("generated master must be PNG")
        image.thumbnail((960, 960))
        derivative = image.convert("RGB")
    attempt_number = len(current.attempts) + 1
    if attempt_number > 3:
        raise ValueError("bounded attempt limit reached")
    output = artifacts / "generated" / current.vehicle_key / f"attempt-{attempt_number}.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(source.read_bytes())
    derivative.save(output.with_suffix(".webp"), "WEBP", quality=88, method=6)
    record = AttemptRecord(
        attempt=attempt_number,
        provider=args.provider,
        model=args.model,
        template_version=current.packet.generation_template_version,
        candidate_path=str(output.relative_to(artifacts)),
        correction_instructions=args.correction,
    )
    run = _replace_result(
        run,
        current.model_copy(
            update={"attempts": [*current.attempts, record], "state": PocState.GENERATED}
        ),
    )
    save_run(run, state_path)
    _emit({"vehicle_key": current.vehicle_key, "attempt": attempt_number, "path": output})
    return 0


def _qa(args: argparse.Namespace) -> int:
    manifest_path, artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    run = load_or_initialize_run(manifest, state_path)
    current = next((row for row in run.vehicles if row.vehicle_key == args.vehicle_key), None)
    if current is None or not current.attempts:
        raise ValueError("vehicle has no generated attempt")
    attempt_number = args.attempt or current.attempts[-1].attempt
    attempt = next(row for row in current.attempts if row.attempt == attempt_number)
    semantic = (
        SemanticQaInput.model_validate_json(args.semantic_json.read_text(encoding="utf-8"))
        if args.semantic_json
        else None
    )
    qa = evaluate_candidate(
        vehicle_key=current.vehicle_key,
        candidate_path=artifacts / attempt.candidate_path,
        semantic=semantic,
    )
    attempts = [
        row.model_copy(update={"qa": qa}) if row.attempt == attempt_number else row
        for row in current.attempts
    ]
    state = PocState.NEEDS_HUMAN_REVIEW if qa.recommendation == "pass" else PocState.QA_FAILED
    action = "approve_for_later_integration" if qa.recommendation == "pass" else "regenerate"
    run = _replace_result(
        run,
        current.model_copy(
            update={
                "attempts": attempts,
                "selected_attempt": attempt_number if qa.recommendation != "fail" else None,
                "state": state,
                "suggested_action": action,
            }
        ),
    )
    save_run(run, state_path)
    _emit(qa.model_dump(mode="json"))
    return 0


def _exclude_reference(args: argparse.Namespace) -> int:
    manifest_path, _artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    run = load_or_initialize_run(manifest, state_path)
    current = next((row for row in run.vehicles if row.vehicle_key == args.vehicle_key), None)
    if current is None:
        raise ValueError("unknown vehicle key")
    retained = [row for row in current.references if row.checksum != args.checksum]
    if len(retained) == len(current.references):
        raise ValueError("reference checksum is not selected for this vehicle")
    warning = f"Selected reference excluded after visual triage: {args.reason}"
    run = _replace_result(
        run,
        current.model_copy(
            update={
                "references": retained,
                "packet": None,
                "target_granularity": None,
                "state": (
                    PocState.REFERENCES_FOUND if retained else PocState.NO_ELIGIBLE_REFERENCE
                ),
                "warnings": sorted({*current.warnings, warning}),
            }
        ),
    )
    save_run(run, state_path)
    _emit({"vehicle_key": current.vehicle_key, "references": len(retained), "reason": args.reason})
    return 0


def run_cli(argv: Sequence[str]) -> int:
    args = build_parser().parse_args(argv)
    manifest_path, artifacts, state_path = _paths(args)
    manifest = load_manifest(manifest_path)
    if args.command == "init":
        run = load_or_initialize_run(manifest, state_path)
        _emit({"vehicles": len(run.vehicles), "state": state_path})
        return 0
    if args.command == "discover":
        return asyncio.run(_discover(args))
    if args.command == "packets":
        return _packets(args)
    if args.command == "record-generation":
        return _record_generation(args)
    if args.command == "qa":
        return _qa(args)
    if args.command == "exclude-reference":
        return _exclude_reference(args)
    run = load_or_initialize_run(manifest, state_path)
    if args.command == "report":
        destination = artifacts / "review" / "index.html"
        render_review_bundle(run, destination)
        _emit({"review_bundle": destination, "metrics": compute_metrics(run)})
        return 0
    if args.command == "metrics":
        _emit(compute_metrics(run))
        return 0
    raise AssertionError("unreachable command")


def main() -> None:
    raise SystemExit(run_cli(__import__("sys").argv[1:]))
