"""Sanitized internal operator transport for one exact R7D handoff."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from uuid import UUID

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.r7_handoff import (
    R7ActionResult,
    R7HandoffCommand,
    R7HandoffError,
    R7HandoffService,
    R7ResultFileIngressCommand,
    operator_status_payload,
)
from scale_model_collection.storage import build_object_storage

CONFIRMATION = "EXECUTE EXACT R7 HANDOFF"


def _uuid(value: str, field: str) -> UUID:
    try:
        result = UUID(value)
    except ValueError as exc:
        raise SystemExit(f"{field} must be a UUID") from exc
    if result.int == 0:
        raise SystemExit(f"{field} must be a non-zero UUID")
    return result


def _common(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument("--job-id", required=True)
    subparser.add_argument("--attempt-id", required=True)
    subparser.add_argument("--handoff-id", required=True)


def _mutation(subparser: argparse.ArgumentParser) -> None:
    subparser.add_argument("--apply", action="store_true")
    subparser.add_argument("--confirm")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-r7-handoff")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    _common(export)
    _mutation(export)
    export.add_argument("--output", type=Path, required=True)
    acknowledge = commands.add_parser("acknowledge")
    _common(acknowledge)
    _mutation(acknowledge)
    ingress = commands.add_parser("ingress")
    _common(ingress)
    _mutation(ingress)
    ingress.add_argument("--input", type=Path, required=True)
    ingress.add_argument("--media-type", required=True)
    ingress.add_argument("--provider-result-reference", required=True)
    ingress.add_argument("--idempotency-key", required=True)
    timeout = commands.add_parser("timeout")
    _common(timeout)
    _mutation(timeout)
    status = commands.add_parser("status")
    _common(status)
    return parser


def _command(args: argparse.Namespace) -> R7HandoffCommand:
    return R7HandoffCommand(
        job_id=_uuid(args.job_id, "job-id"),
        attempt_id=_uuid(args.attempt_id, "attempt-id"),
        handoff_id=_uuid(args.handoff_id, "handoff-id"),
    )


def _require_confirmation(args: argparse.Namespace) -> None:
    if not args.apply or args.confirm != CONFIRMATION:
        raise SystemExit(f"operation requires --apply --confirm '{CONFIRMATION}'")


def _action_payload(result: R7ActionResult) -> dict[str, object]:
    return {"ok": True, "replayed": result.replayed, "state": result.state}


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    service = R7HandoffService(database.sessions, build_object_storage(settings), settings)
    command = _command(args)
    try:
        if args.command == "status":
            payload = operator_status_payload(await service.status(command))
            print(json.dumps({"ok": True, **payload}, sort_keys=True))
            return 0
        _require_confirmation(args)
        if args.command == "export":
            bundle = await service.prepare_export(command)
            destination = args.output.resolve()
            temporary = destination.with_name(f".{destination.name}.{command.handoff_id}.tmp")
            if destination.exists() and destination.read_bytes() != bundle.body:
                raise R7HandoffError("export_destination_conflict")
            temporary.write_bytes(bundle.body)
            os.chmod(temporary, 0o600)
            try:
                dispatch_result = await service.dispatch(command)
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
            os.replace(temporary, destination)
            print(
                json.dumps(
                    {
                        "bundle_checksum": dispatch_result.bundle.checksum.hex(),
                        "handoff_id": str(command.handoff_id),
                        "ok": True,
                        "replayed": dispatch_result.replayed,
                        "state": dispatch_result.state,
                    },
                    sort_keys=True,
                )
            )
            return 0
        if args.command == "acknowledge":
            print(json.dumps(_action_payload(await service.acknowledge(command)), sort_keys=True))
            return 0
        if args.command == "timeout":
            print(json.dumps(_action_payload(await service.timeout(command)), sort_keys=True))
            return 0
        if args.command == "ingress":
            ingress_result = await service.enqueue_result_file(
                R7ResultFileIngressCommand(
                    job_id=command.job_id,
                    attempt_id=command.attempt_id,
                    handoff_id=command.handoff_id,
                    idempotency_key=_uuid(args.idempotency_key, "idempotency-key"),
                    input_path=args.input,
                    claimed_media_type=args.media_type,
                    provider_result_reference=args.provider_result_reference,
                )
            )
            print(
                json.dumps(
                    {
                        "background_job_id": str(ingress_result.background_job_id),
                        "byte_size": ingress_result.byte_size,
                        "external_result_id": str(ingress_result.external_result_id),
                        "height": ingress_result.height,
                        "media_type": ingress_result.media_type,
                        "ok": True,
                        "output_checksum": ingress_result.checksum.hex(),
                        "width": ingress_result.width,
                    },
                    sort_keys=True,
                )
            )
            return 0
        raise AssertionError("unreachable")
    except (OSError, R7HandoffError) as exc:
        code = exc.code if isinstance(exc, R7HandoffError) else "operator_io_failed"
        print(json.dumps({"code": code, "ok": False}, sort_keys=True))
        return 2
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
