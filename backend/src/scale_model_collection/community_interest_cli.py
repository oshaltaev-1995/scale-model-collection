"""Internal operator CLI for deterministic Community interest reconciliation."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from uuid import UUID

from scale_model_collection.community_interests import rebuild_all_interests
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="community-interest")
    parser.add_argument("rebuild", nargs="?")
    parser.add_argument("--batch-size", type=int, default=200, choices=range(1, 1001))
    parser.add_argument("--after-post-id", type=UUID)
    parser.add_argument("--after-user-id", type=UUID)
    parser.add_argument("--yes", action="store_true")
    return parser


async def run_cli(argv: Sequence[str]) -> int:
    args = _parser().parse_args(argv)
    if not args.yes:
        print(
            json.dumps({"confirmation_required": True, "operation": "community-interest-rebuild"})
        )
        return 2
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    try:
        async with database.sessions.begin() as session:
            result = await rebuild_all_interests(
                session,
                batch_size=args.batch_size,
                after_post_id=args.after_post_id,
                after_user_id=args.after_user_id,
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    finally:
        await database.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(run_cli(tuple(__import__("sys").argv[1:]))))


if __name__ == "__main__":
    main()
