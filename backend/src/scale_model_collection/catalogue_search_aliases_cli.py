"""Operator CLI for reviewed Catalogue search aliases."""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from scale_model_collection.catalogue_search_aliases import (
    load_catalogue_search_alias_manifest,
    reconcile_catalogue_search_aliases,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database

DEFAULT_MANIFEST = (
    Path(__file__).resolve().parents[3] / "reference/catalogue/catalogue-search-aliases-v1.json"
)
APPLY_CONFIRMATION = "APPLY_CATALOGUE_SEARCH_ALIASES_V1"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-catalogue-search-aliases")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm")
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.apply and args.confirm != APPLY_CONFIRMATION:
        raise SystemExit(f"--apply requires --confirm {APPLY_CONFIRMATION}")
    manifest = load_catalogue_search_alias_manifest(args.manifest.resolve())
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions() as session, session.begin():
            result = await reconcile_catalogue_search_aliases(
                session,
                manifest,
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
