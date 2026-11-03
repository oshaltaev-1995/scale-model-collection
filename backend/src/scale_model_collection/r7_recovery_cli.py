"""Internal bounded operator transport for R7G planning and authorization."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import text

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.r7_recovery import (
    R7RecoveryError,
    R7RecoveryService,
    canonical_dry_run_plan_bytes,
    r7_schema_rollback_preflight,
)
from scale_model_collection.storage import build_object_storage

CONFIRMATION = "AUTHORIZE EXACT R7 RECOVERY"
CANCEL_CONFIRMATION = "CANCEL EXACT R7 RECOVERY"


def _uuid(value: str, field: str) -> UUID:
    try:
        result = UUID(value)
    except ValueError as exc:
        raise SystemExit(f"{field} must be a UUID") from exc
    if result.int == 0:
        raise SystemExit(f"{field} must be a non-zero UUID")
    return result


def _manifest(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit("manifest must be a readable JSON document") from exc


def _mutation(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-r7-recovery")
    commands = parser.add_subparsers(dest="command", required=True)
    dry_run = commands.add_parser("dry-run")
    dry_run.add_argument("--manifest", type=Path, required=True)
    authorize = commands.add_parser("authorize")
    authorize.add_argument("--manifest", type=Path, required=True)
    authorize.add_argument("--owner-user-id", required=True)
    authorize.add_argument("--resumes-event-id")
    authorize.add_argument(
        "--authorization-kind",
        choices=("execute", "resume", "extended_attempt"),
        default="execute",
    )
    _mutation(authorize)
    cancel = commands.add_parser("cancel")
    cancel.add_argument("--event-id", required=True)
    cancel.add_argument("--event-kind", choices=("cleanup", "rollback"), required=True)
    cancel.add_argument("--owner-user-id", required=True)
    cancel.add_argument("--idempotency-key", required=True)
    _mutation(cancel)
    commands.add_parser("schema-rollback-preflight")
    return parser


def _require_confirmation(args: argparse.Namespace, expected: str) -> None:
    if not args.apply or args.confirm != expected:
        raise SystemExit(f"operation requires --apply --confirm '{expected}'")


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    service = R7RecoveryService(database.sessions, build_object_storage(settings), settings)
    try:
        if args.command == "dry-run":
            plan = await service.dry_run(_manifest(args.manifest))
            sys.stdout.buffer.write(canonical_dry_run_plan_bytes(plan) + b"\n")
            return 0
        if args.command == "schema-rollback-preflight":
            async with database.sessions() as session, session.begin():
                await session.execute(text("SET TRANSACTION READ ONLY"))
                result = await r7_schema_rollback_preflight(session)
            print(
                json.dumps(
                    {
                        "active_compensation_events": result.active_compensation_events,
                        "attribution_v2_rows": result.attribution_v2_rows,
                        "ok": result.safe_below_0075,
                        "reason_codes": list(result.reason_codes),
                        "registration_v2_rows": result.registration_v2_rows,
                        "retained_r7_media_rows": result.retained_r7_media_rows,
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                )
            )
            return 0 if result.safe_below_0075 else 3
        if args.command == "authorize":
            _require_confirmation(args, CONFIRMATION)
            resume_id = (
                _uuid(args.resumes_event_id, "resumes-event-id")
                if args.resumes_event_id
                else None
            )
            results = await service.authorize(
                _manifest(args.manifest),
                owner_user_id=_uuid(args.owner_user_id, "owner-user-id"),
                resumes_event_id=resume_id,
                authorization_kind=args.authorization_kind,
            )
            print(
                json.dumps(
                    {
                        "events": [
                            {
                                "authorization_id": str(result.authorization_id),
                                "background_job_id": str(result.background_job_id),
                                "event_id": str(result.event_id),
                                "event_kind": result.event_kind,
                                "replayed": result.replayed,
                                "state": result.state,
                            }
                            for result in results
                        ],
                        "ok": True,
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                )
            )
            return 0
        if args.command == "cancel":
            _require_confirmation(args, CANCEL_CONFIRMATION)
            authorization_id = await service.request_cancellation(
                event_id=_uuid(args.event_id, "event-id"),
                event_kind=args.event_kind,
                owner_user_id=_uuid(args.owner_user_id, "owner-user-id"),
                idempotency_key=_uuid(args.idempotency_key, "idempotency-key"),
            )
            print(
                json.dumps(
                    {"authorization_id": str(authorization_id), "ok": True},
                    separators=(",", ":"),
                    sort_keys=True,
                )
            )
            return 0
        raise AssertionError("unreachable")
    except R7RecoveryError as exc:
        print(json.dumps({"code": exc.code, "ok": False}, sort_keys=True))
        return 2
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
