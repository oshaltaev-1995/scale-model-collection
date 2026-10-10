"""Privileged, low-detail Community recommendation inspection and maintenance CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from uuid import UUID

from scale_model_collection.community_recommendations import (
    purge_expired_post_impressions,
    recommendation_summary,
)
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="community-recommendation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    inspect = subparsers.add_parser("inspect")
    inspect.add_argument("--user-id", type=UUID, required=True)
    purge = subparsers.add_parser("purge-impressions")
    purge.add_argument("--batch-size", type=int, default=500, choices=range(1, 1001))
    purge.add_argument("--yes", action="store_true")
    return parser


async def run_cli(argv: Sequence[str]) -> int:
    args = _parser().parse_args(argv)
    if args.command == "purge-impressions" and not args.yes:
        print(json.dumps({"confirmation_required": True, "operation": args.command}))
        return 2
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions.begin() as session:
            if args.command == "inspect":
                result = await recommendation_summary(session, args.user_id)
            else:
                result = {
                    "purged_impressions": await purge_expired_post_impressions(
                        session, batch_size=args.batch_size
                    )
                }
        print(json.dumps(result, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(run_cli(tuple(__import__("sys").argv[1:]))))


if __name__ == "__main__":
    main()
