"""Add and remove exact synthetic R5E Post/Saved rows around the accepted R5D fixture."""

# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, or_, select
from sqlalchemy.engine import make_url

from scale_model_collection.database import Database
from scale_model_collection.models import Post, SavedPost
from scale_model_collection.security import utcnow

OWNER_ID = UUID("75d60000-0000-4000-8000-000000000001")
SENDER_ID = UUID("75d60000-0000-4000-8000-00000000000c")
SENDER_PROFILE_ID = UUID("75d60000-0000-4000-8000-00000000000e")
POST_IDS = tuple(UUID(f"75e00000-0000-4000-8000-{index:012x}") for index in range(1, 27))
SAVE_IDS = tuple(UUID(f"75e10000-0000-4000-8000-{index:012x}") for index in range(1, 27))


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5E_REAL_SOCIAL") != "1":
        raise RuntimeError("R5E fixture requires SMC_R5E_REAL_SOCIAL=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5E fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5E fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5E fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _counts(database: Database) -> dict[str, int]:
    async with database.sessions() as session:
        return {
            "posts": int(
                await session.scalar(select(func.count()).where(Post.id.in_(POST_IDS))) or 0
            ),
            "saved_posts": int(
                await session.scalar(select(func.count()).where(SavedPost.id.in_(SAVE_IDS))) or 0
            ),
            "journey_posts": int(
                await session.scalar(
                    select(func.count()).where(
                        Post.author_user_id == OWNER_ID,
                    )
                )
                or 0
            ),
        }


async def _seed(database: Database) -> dict[str, int | str]:
    existing = await _counts(database)
    if any(existing.values()):
        raise RuntimeError(f"exact R5E fixture exists; run cleanup first: {existing}")
    now = utcnow()
    async with database.sessions() as session, session.begin():
        for index, (post_id, save_id) in enumerate(zip(POST_IDS, SAVE_IDS, strict=True), start=1):
            created_at = now - timedelta(minutes=index)
            session.add(
                Post(
                    id=post_id,
                    author_user_id=SENDER_ID,
                    author_public_profile_id=SENDER_PROFILE_ID,
                    body=f"R5E bounded journey post {index:02d}",
                    audience="public",
                    created_at=created_at,
                    updated_at=created_at,
                )
            )
            session.add(
                SavedPost(
                    id=save_id,
                    user_id=OWNER_ID,
                    post_id=post_id,
                    created_at=created_at,
                )
            )
    return {
        **(await _counts(database)),
        "oldest_post_id": str(POST_IDS[-1]),
        "storage_objects": 0,
    }


async def _cleanup(database: Database) -> dict[str, int]:
    async with database.sessions() as session, session.begin():
        await session.execute(delete(SavedPost).where(SavedPost.id.in_(SAVE_IDS)))
        await session.execute(
            delete(Post).where(
                or_(
                    Post.id.in_(POST_IDS),
                    Post.author_user_id.in_((OWNER_ID, SENDER_ID)),
                )
            )
        )
    residuals = await _counts(database)
    if any(residuals.values()):
        raise RuntimeError(f"exact R5E fixture cleanup incomplete: {residuals}")
    return {**residuals, "targeted_posts": len(POST_IDS), "storage_objects": 0}


async def _run(action: str) -> None:
    database = Database(_isolated_database_url())
    try:
        result = await (_seed(database) if action == "seed" else _cleanup(database))
        print(json.dumps({"action": action, **result}, indent=2, sort_keys=True))
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seed", "cleanup"))
    args = parser.parse_args(argv)
    asyncio.run(_run(args.action))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
