"""Operator CLI for the isolated P3.6A-R1 reference-coverage revision."""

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
from pydantic import TypeAdapter

from scale_model_collection.catalogue_illustration_poc import (
    AttemptRecord,
    PocRun,
    SemanticQaInput,
    download_reference,
    evaluate_candidate,
    load_manifest,
)
from scale_model_collection.catalogue_illustration_revision import (
    MAX_DEEP_CANDIDATES,
    MAX_SELECTED_REFERENCES,
    BatchConsistencyInput,
    DeepReferenceClient,
    R1Reference,
    R1Run,
    R1VehicleResult,
    ReferenceVisualSemanticInput,
    accepted_references,
    build_generation_packet_v2,
    compute_r1_metrics,
    discovery_totals,
    evaluate_batch_consistency,
    evaluate_reference_visual,
    load_or_initialize_r1_run,
    merge_discoveries,
    render_contact_sheet,
    render_r1_review_bundle,
    save_r1_run,
    semantic_assessments_for_vehicle,
    shortlist_candidates,
)

DEFAULT_MANIFEST = Path("../reference/catalogue/illustration-poc-v1.json")
DEFAULT_BASELINE_ARTIFACTS = Path("../artifacts/catalogue-illustration-poc")
DEFAULT_ARTIFACTS = DEFAULT_BASELINE_ARTIFACTS / "r1"


def _emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=str))


def _paths(args: argparse.Namespace) -> tuple[Path, Path, Path, Path, Path]:
    manifest = args.manifest.resolve()
    baseline_artifacts = args.baseline_artifacts.resolve()
    baseline_state = baseline_artifacts / "poc-state.json"
    artifacts = args.artifacts.resolve()
    state = artifacts / "r1-state.json"
    return manifest, baseline_artifacts, baseline_state, artifacts, state


def _load_baseline(path: Path) -> PocRun:
    return PocRun.model_validate_json(path.read_text(encoding="utf-8"))


def _load(args: argparse.Namespace) -> tuple[object, PocRun, R1Run, Path, Path, Path]:
    manifest_path, baseline_artifacts, baseline_state, artifacts, state = _paths(args)
    manifest = load_manifest(manifest_path)
    baseline = _load_baseline(baseline_state)
    revision = load_or_initialize_r1_run(baseline, baseline_state, state)
    return manifest, baseline, revision, baseline_artifacts, artifacts, state


def _replace_vehicle(run: R1Run, replacement: R1VehicleResult) -> R1Run:
    return run.model_copy(
        update={
            "vehicles": [
                replacement if row.vehicle_key == replacement.vehicle_key else row
                for row in run.vehicles
            ],
            "updated_at": datetime.now(UTC),
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-illustration-poc-r1")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--baseline-artifacts", type=Path, default=DEFAULT_BASELINE_ARTIFACTS)
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    discover = commands.add_parser("discover-deep")
    discover.add_argument("--refresh", action="store_true")
    discover.add_argument("--openverse-only", action="store_true")
    discover.add_argument("--html-only", action="store_true")
    discover.add_argument(
        "--vehicle",
        action="append",
        default=[],
        help="refresh only the named manifest vehicle key (repeatable)",
    )
    commands.add_parser("contact-sheets")
    assess = commands.add_parser("assess-references")
    assess.add_argument("vehicle_key")
    assess.add_argument("assessment_json", type=Path)
    packets = commands.add_parser("packets-v2")
    packets.add_argument("--provider", default="openai-built-in-imagegen")
    packets.add_argument("--model", default="configured-built-in-model")
    record = commands.add_parser("record-generation")
    record.add_argument("vehicle_key")
    record.add_argument("candidate", type=Path)
    record.add_argument("--provider", default="openai-built-in-imagegen")
    record.add_argument("--model", default="configured-built-in-model")
    record.add_argument("--correction", action="append", default=[])
    qa = commands.add_parser("qa")
    qa.add_argument("vehicle_key")
    qa.add_argument("--attempt", type=int)
    qa.add_argument("--semantic-json", type=Path, required=True)
    batch = commands.add_parser("batch-consistency")
    batch.add_argument("assessment_json", type=Path)
    commands.add_parser("report")
    commands.add_parser("metrics")
    return parser


def _baseline_reference_path(
    baseline_artifacts: Path, vehicle_key: str, checksum: str | None
) -> Path | None:
    if checksum is None:
        return None
    for path in sorted((baseline_artifacts / "references" / vehicle_key).glob("*")):
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == checksum:
            return path
    return None


async def _discover(args: argparse.Namespace) -> int:
    manifest, baseline, revision, baseline_artifacts, artifacts, state_path = _load(args)
    baseline_by_key = {row.vehicle_key: row for row in baseline.vehicles}
    async with httpx.AsyncClient(
        headers={
            "User-Agent": "ScaleModelCollection-P3.6A-R1/1.0 (github.com/oshaltaev-1995)",
            "Accept": "application/json",
        },
        timeout=httpx.Timeout(25.0, connect=8.0, read=25.0, write=8.0, pool=8.0),
        follow_redirects=False,
    ) as source_client:
        client = DeepReferenceClient(source_client)
        requested = set(args.vehicle)
        known = {vehicle.key for vehicle in manifest.vehicles}  # type: ignore[attr-defined]
        unknown = requested - known
        if unknown:
            raise ValueError(f"unknown vehicle key(s): {', '.join(sorted(unknown))}")
        for vehicle in manifest.vehicles:  # type: ignore[attr-defined]
            if requested and vehicle.key not in requested:
                continue
            current = next(row for row in revision.vehicles if row.vehicle_key == vehicle.key)
            if current.discovery_completed and not args.refresh:
                continue
            warnings = [
                value
                for value in current.warnings
                if not value.startswith("Deep discovery failed safely:")
            ]
            try:
                result = await client.discover(
                    vehicle,
                    direct_commons=not (args.openverse_only or args.html_only),
                    commons_html=not args.openverse_only,
                    openverse=not args.html_only,
                )
            except (ValueError, httpx.HTTPError) as exc:
                warnings.append(f"Deep discovery failed safely: {type(exc).__name__}")
                revision = _replace_vehicle(
                    revision,
                    current.model_copy(
                        update={
                            "discovery_completed": True,
                            "warnings": sorted(set(warnings)),
                        }
                    ),
                )
                save_r1_run(revision, state_path)
                continue
            warnings.extend(result.warnings)
            baseline_rows = baseline_by_key[vehicle.key].references
            merged, via = merge_discoveries(
                [("baseline", baseline_rows), ("commons_search", result.candidates)]
            )
            for identity, sources in result.discovered_via.items():
                via[identity] = sorted(set(via.get(identity, [])) | set(sources))
            shortlist = shortlist_candidates(vehicle, merged, limit=MAX_DEEP_CANDIDATES)
            stored: list[R1Reference] = []
            for candidate in shortlist:
                suffix = {
                    "image/jpeg": ".jpg",
                    "image/png": ".png",
                    "image/webp": ".webp",
                }[candidate.mime_type]
                identity = hashlib.sha256(candidate.original_file_url.encode()).hexdigest()[:16]
                destination = (
                    artifacts / "references" / vehicle.key / f"reference-{identity}{suffix}"
                )
                baseline_path = _baseline_reference_path(
                    baseline_artifacts, vehicle.key, candidate.checksum
                )
                try:
                    if baseline_path is not None:
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        if not destination.exists():
                            destination.write_bytes(baseline_path.read_bytes())
                        downloaded = candidate
                    else:
                        downloaded = await download_reference(candidate, destination)
                    candidate_identity = f"{downloaded.original_file_url.split('?', 1)[0]}"
                    sources = via.get(candidate_identity, via.get(candidate.original_file_url, []))
                    stored.append(
                        R1Reference(
                            candidate=downloaded,
                            local_path=str(destination.relative_to(artifacts)),
                            discovered_via=sources or ["commons_search"],
                        )
                    )
                except ValueError as exc:
                    warnings.append(f"{candidate.title!r} failed bounded download: {exc}")
                await asyncio.sleep(0.15)
            counts = result.counts.model_copy(update={"downloaded_shortlist": len(stored)})
            revision = _replace_vehicle(
                revision,
                current.model_copy(
                    update={
                        "discovery_completed": True,
                        "discovery_counts": counts,
                        "reference_candidates": stored,
                        "accepted_reference_checksums": [],
                        "packet_v2": None,
                        "warnings": sorted(set(warnings)),
                    }
                ),
            )
            save_r1_run(revision, state_path)
    _emit({"state": state_path, "discovery_totals": discovery_totals(revision)})
    return 0


def _contact_sheets(args: argparse.Namespace) -> int:
    _manifest, _baseline, revision, _baseline_artifacts, artifacts, _state = _load(args)
    written = []
    for row in revision.vehicles:
        if not row.reference_candidates:
            continue
        destination = artifacts / "contact-sheets" / f"{row.vehicle_key}.jpg"
        render_contact_sheet(row, artifacts, destination)
        written.append(str(destination))
    _emit({"contact_sheets": written, "count": len(written)})
    return 0


def _assess_references(args: argparse.Namespace) -> int:
    _manifest, _baseline, revision, _baseline_artifacts, artifacts, state_path = _load(args)
    current = next((row for row in revision.vehicles if row.vehicle_key == args.vehicle_key), None)
    if current is None:
        raise ValueError("unknown vehicle key")
    semantic_rows = TypeAdapter(list[ReferenceVisualSemanticInput]).validate_json(
        args.assessment_json.read_text(encoding="utf-8")
    )
    by_checksum = semantic_assessments_for_vehicle(semantic_rows, current.vehicle_key)
    assessed: list[R1Reference] = []
    for reference in current.reference_candidates:
        checksum = reference.candidate.checksum
        semantic = by_checksum.get(checksum) if checksum else None
        assessment = evaluate_reference_visual(
            vehicle_key=current.vehicle_key,
            candidate=reference.candidate,
            candidate_path=artifacts / reference.local_path,
            semantic=semantic,
        )
        assessed.append(reference.model_copy(update={"visual_assessment": assessment}))
    accepted = sorted(
        [
            row
            for row in assessed
            if row.visual_assessment and row.visual_assessment.recommendation == "pass"
        ],
        key=lambda row: -row.visual_assessment.total_score,  # type: ignore[union-attr]
    )[:MAX_SELECTED_REFERENCES]
    replacement = current.model_copy(
        update={
            "reference_candidates": assessed,
            "accepted_reference_checksums": [
                row.candidate.checksum for row in accepted if row.candidate.checksum
            ],
            "packet_v2": None,
        }
    )
    revision = _replace_vehicle(revision, replacement)
    save_r1_run(revision, state_path)
    _emit(
        {
            "vehicle_key": current.vehicle_key,
            "assessed": len(assessed),
            "accepted": len(accepted),
        }
    )
    return 0


def _packets(args: argparse.Namespace) -> int:
    manifest, _baseline, revision, _baseline_artifacts, _artifacts, state_path = _load(args)
    manifest_by_key = {row.key: row for row in manifest.vehicles}  # type: ignore[attr-defined]
    for current in revision.vehicles:
        references = accepted_references(current)
        packet = (
            build_generation_packet_v2(
                manifest_by_key[current.vehicle_key],
                references,
                provider=args.provider,
                model=args.model,
            )
            if references
            else None
        )
        revision = _replace_vehicle(revision, current.model_copy(update={"packet_v2": packet}))
    save_r1_run(revision, state_path)
    _emit({"packets_v2": sum(row.packet_v2 is not None for row in revision.vehicles)})
    return 0


def _record_generation(args: argparse.Namespace) -> int:
    _manifest, baseline, revision, _baseline_artifacts, artifacts, state_path = _load(args)
    current = next((row for row in revision.vehicles if row.vehicle_key == args.vehicle_key), None)
    base = next(row for row in baseline.vehicles if row.vehicle_key == args.vehicle_key)
    if current is None or current.packet_v2 is None:
        raise ValueError("vehicle does not have a V2 generation packet")
    if base.attempts:
        raise ValueError("baseline success is preserved; consistency regeneration is not enabled")
    attempt_number = len(current.attempts) + 1
    if attempt_number > 3:
        raise ValueError("bounded attempt limit reached")
    source = args.candidate.resolve()
    with Image.open(source) as image:
        image.load()
        if image.format != "PNG":
            raise ValueError("generated master must be PNG")
        derivative = image.copy()
        derivative.thumbnail((960, 960))
        derivative = derivative.convert("RGB")
    output = artifacts / "generated" / current.vehicle_key / f"attempt-{attempt_number}.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(source.read_bytes())
    derivative.save(output.with_suffix(".webp"), "WEBP", quality=88, method=6)
    record = AttemptRecord(
        attempt=attempt_number,
        provider=args.provider,
        model=args.model,
        template_version=current.packet_v2.generation_template_version,
        candidate_path=str(output.relative_to(artifacts)),
        correction_instructions=args.correction,
    )
    revision = _replace_vehicle(
        revision,
        current.model_copy(update={"attempts": [*current.attempts, record]}),
    )
    save_r1_run(revision, state_path)
    _emit({"vehicle_key": current.vehicle_key, "attempt": attempt_number, "path": output})
    return 0


def _qa(args: argparse.Namespace) -> int:
    _manifest, _baseline, revision, _baseline_artifacts, artifacts, state_path = _load(args)
    current = next((row for row in revision.vehicles if row.vehicle_key == args.vehicle_key), None)
    if current is None or not current.attempts:
        raise ValueError("vehicle has no R1 generated attempt")
    attempt_number = args.attempt or current.attempts[-1].attempt
    attempt = next(row for row in current.attempts if row.attempt == attempt_number)
    semantic = SemanticQaInput.model_validate_json(args.semantic_json.read_text(encoding="utf-8"))
    result = evaluate_candidate(
        vehicle_key=current.vehicle_key,
        candidate_path=artifacts / attempt.candidate_path,
        semantic=semantic,
        enforce_visual_standard=True,
    )
    attempts = [
        row.model_copy(update={"qa": result}) if row.attempt == attempt_number else row
        for row in current.attempts
    ]
    selected = attempt_number if result.recommendation != "fail" else current.selected_attempt
    revision = _replace_vehicle(
        revision,
        current.model_copy(update={"attempts": attempts, "selected_attempt": selected}),
    )
    save_r1_run(revision, state_path)
    _emit(result.model_dump(mode="json"))
    return 0


def _batch_consistency(args: argparse.Namespace) -> int:
    _manifest, _baseline, revision, _baseline_artifacts, _artifacts, state_path = _load(args)
    value = BatchConsistencyInput.model_validate_json(
        args.assessment_json.read_text(encoding="utf-8")
    )
    generated = {row.vehicle_key for row in revision.vehicles if row.attempts}
    if not set(value.vehicle_keys).issubset(generated):
        raise ValueError("batch consistency can reference only R1 generated vehicles")
    result = evaluate_batch_consistency(value)
    revision = revision.model_copy(
        update={"batch_consistency": result, "updated_at": datetime.now(UTC)}
    )
    save_r1_run(revision, state_path)
    _emit(result.model_dump(mode="json"))
    return 0


def run_cli(argv: Sequence[str]) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "discover-deep":
        return asyncio.run(_discover(args))
    if args.command == "contact-sheets":
        return _contact_sheets(args)
    if args.command == "assess-references":
        return _assess_references(args)
    if args.command == "packets-v2":
        return _packets(args)
    if args.command == "record-generation":
        return _record_generation(args)
    if args.command == "qa":
        return _qa(args)
    if args.command == "batch-consistency":
        return _batch_consistency(args)
    _manifest, baseline, revision, _baseline_artifacts, artifacts, _state = _load(args)
    if args.command == "init":
        _emit({"vehicles": len(revision.vehicles), "state": artifacts / "r1-state.json"})
        return 0
    if args.command == "metrics":
        _emit(
            {
                "metrics": compute_r1_metrics(baseline, revision),
                "discovery_totals": discovery_totals(revision),
            }
        )
        return 0
    if args.command == "report":
        destination = artifacts / "review" / "index.html"
        render_r1_review_bundle(baseline, revision, artifacts, destination)
        _emit({"review_bundle": destination, "metrics": compute_r1_metrics(baseline, revision)})
        return 0
    raise AssertionError("unreachable command")


def main() -> None:
    raise SystemExit(run_cli(__import__("sys").argv[1:]))
