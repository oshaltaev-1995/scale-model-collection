"""Dry-run-first import into an explicitly named isolated local Catalogue target.

This command deliberately refuses production. The reviewed manifest and original
masters are portable; deploying the schema/UI does not copy local Catalogue data.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import UUID

from scale_model_collection.catalogue_execution_import import (
    ExecutionImportError,
    apply_execution_import,
    load_execution_manifest,
    preview_execution_import,
    review_execution_import_media,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database


def validate_execution_import_target(
    *,
    database_url: str,
    environment: str,
    bucket: str,
    expected_database: str,
    expected_bucket: str,
) -> None:
    parsed = urlsplit(database_url)
    database_name = unquote(parsed.path.lstrip("/"))
    if (
        environment != "test"
        or parsed.scheme != "postgresql+psycopg"
        or parsed.hostname not in {"127.0.0.1", "localhost"}
        or parsed.port != 55439
        or not database_name.endswith("_test")
        or not bucket.endswith("-test")
        or database_name != expected_database
        or bucket != expected_bucket
    ):
        raise ExecutionImportError("EXECUTION_IMPORT_ISOLATED_TARGET_REQUIRED")
    known = {
        "smc_logo_clear_test": "smc-logo-clear-test",
        "smc_account_ui_visual_test": "smc-account-ui-20261211-test",
    }
    if known.get(database_name) != bucket:
        raise ExecutionImportError("EXECUTION_IMPORT_TARGET_PAIR_NOT_REVIEWED")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-saratov-executions")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--owner", type=UUID, required=True)
    parser.add_argument("--expected-database", required=True)
    parser.add_argument("--expected-bucket", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expected-plan-sha256")
    return parser


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    validate_execution_import_target(
        database_url=settings.database_url.get_secret_value(),
        environment=settings.environment,
        bucket=settings.s3_bucket or "",
        expected_database=args.expected_database,
        expected_bucket=args.expected_bucket,
    )
    manifest = load_execution_manifest(args.manifest.resolve())
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions.begin() as session:
            plan = await preview_execution_import(session, manifest, owner_user_id=args.owner)
        if not args.apply:
            print(json.dumps({"dry_run": True, **asdict(plan)}, sort_keys=True))
            return 0
        if args.expected_plan_sha256 != plan.fingerprint:
            raise ExecutionImportError("EXECUTION_IMPORT_PLAN_CHANGED")
        async with database.sessions.begin() as session:
            await apply_execution_import(
                session,
                manifest,
                owner_user_id=args.owner,
                expected_fingerprint=args.expected_plan_sha256,
            )
        # Facts commit before the existing colour-review service takes its own
        # colour -> execution -> Item locks. A retry never changes existing facts.
        async with database.sessions.begin() as session:
            reviews = await review_execution_import_media(
                session,
                manifest,
                owner_user_id=args.owner,
                expected_fingerprint=args.expected_plan_sha256,
            )
        print(
            json.dumps(
                {"dry_run": False, **asdict(plan), "new_media_reviews": reviews}, sort_keys=True
            )
        )
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
