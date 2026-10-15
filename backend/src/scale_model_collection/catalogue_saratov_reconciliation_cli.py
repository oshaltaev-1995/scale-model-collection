"""Operator CLI for the bounded Saratov owner reconciliation."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from scale_model_collection.catalogue_saratov_reconciliation import (
    load_reconciliation_manifest,
    reconcile_saratov_owner_approved,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.storage import build_object_storage

DEFAULT_REPOSITORY = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = (
    DEFAULT_REPOSITORY / "reference/catalogue/saratov-owner-approved-reconciliation-v1.json"
)


def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected UUID") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-saratov-reconcile")
    parser.add_argument("--repository", type=Path, default=DEFAULT_REPOSITORY)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--submitter", type=_uuid, required=True)
    parser.add_argument("--reviewer", type=_uuid, required=True)
    parser.add_argument("--apply", action="store_true")
    return parser


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        result = await reconcile_saratov_owner_approved(
            database.sessions,
            build_object_storage(settings),
            settings,
            manifest=load_reconciliation_manifest(args.manifest.resolve()),
            repository=args.repository.resolve(),
            submitter_user_id=args.submitter,
            reviewer_user_id=args.reviewer,
            apply=args.apply,
        )
        print(json.dumps(asdict(result), sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_run(build_parser().parse_args())))


if __name__ == "__main__":
    main()
