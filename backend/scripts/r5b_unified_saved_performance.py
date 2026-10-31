"""Measure Unified Saved over an isolated 10,000-relationship mixed fixture."""

# This guarded script owns exact synthetic identities and cleans them by ID.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, event, func, insert, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    PUBLIC_PROFILE_CONSENT_VERSION,
    PUBLIC_PROFILE_REQUIRED_FIELDS,
    TERMS_VERSION,
)
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    LegalAcceptance,
    Post,
    PublicProfile,
    PublicProfilePublicationConsent,
    SavedPost,
    SavedPublicContent,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import token_digest, utcnow

OWNER_USER_ID = UUID("75bf0000-0000-4000-8000-000000000001")
OWNER_PROFILE_ID = UUID("75bf0000-0000-4000-8000-000000000002")
VIEWER_USER_ID = UUID("75bf0000-0000-4000-8000-000000000003")
VIEWER_COLLECTION_ID = UUID("75bf0000-0000-4000-8000-000000000004")
VIEWER_SESSION_ID = UUID("75bf0000-0000-4000-8000-000000000005")
COLLECTION_BASE = UUID("75bf1000-0000-4000-8000-000000000000").int
ITEM_BASE = UUID("75bf2000-0000-4000-8000-000000000000").int
POST_BASE = UUID("75bf3000-0000-4000-8000-000000000000").int
PUBLIC_SAVE_BASE = UUID("75bf4000-0000-4000-8000-000000000000").int
POST_SAVE_BASE = UUID("75bf5000-0000-4000-8000-000000000000").int
RAW_SESSION_TOKEN = "r5b-bounded-performance-session-token"  # noqa: S105
RAW_CSRF_TOKEN = "r5b-bounded-performance-csrf-token"  # noqa: S105
TOTAL_RELATIONSHIPS = 10_000
SMALL_RELATIONSHIPS = 100
BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)


def _guarded_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5B_SAVED_PERF") != "1":
        raise RuntimeError("R5B performance fixture requires SMC_R5B_SAVED_PERF=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5B performance fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5B performance fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5B performance fixture requires a PostgreSQL *_test database")
    return database_url


def _uuid(base: int, index: int) -> UUID:
    return UUID(int=base + index + 1)


def _kind(index: int) -> str:
    if index % 50 == 0:
        return "collection"
    if index % 10 in {1, 2, 3}:
        return "post"
    return "item"


def _collection_index_for_item(index: int) -> int:
    return (index // 50) * 50


async def _assert_absent(database: Database) -> None:
    async with database.sessions() as session:
        count = int(
            await session.scalar(
                select(func.count()).where(User.id.in_((OWNER_USER_ID, VIEWER_USER_ID)))
            )
            or 0
        )
    if count:
        raise RuntimeError("exact R5B performance fixture exists; run --cleanup first")


async def _seed_identity(database: Database) -> None:
    now = utcnow()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add_all(
            [
                User(
                    id=OWNER_USER_ID,
                    default_collection_id=_uuid(COLLECTION_BASE, 0),
                    email="r5b-performance-owner@example.com",
                    password_hash="unused-isolated-fixture-hash",  # noqa: S106
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                ),
                User(
                    id=VIEWER_USER_ID,
                    default_collection_id=VIEWER_COLLECTION_ID,
                    email="r5b-performance-viewer@example.com",
                    password_hash="unused-isolated-fixture-hash",  # noqa: S106
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                ),
            ]
        )
        await session.flush()
        session.add_all(
            [
                Collection(
                    id=VIEWER_COLLECTION_ID,
                    owner_user_id=VIEWER_USER_ID,
                    name="R5B performance viewer shelf",
                    slug="r5b-performance-viewer-shelf",
                    is_default=True,
                    visibility="private",
                ),
                Collection(
                    id=_uuid(COLLECTION_BASE, 0),
                    owner_user_id=OWNER_USER_ID,
                    name="R5B performance collection 00000",
                    slug="r5b-performance-00000",
                    is_default=True,
                    visibility="public",
                ),
                PublicProfile(
                    id=OWNER_PROFILE_ID,
                    owner_user_id=OWNER_USER_ID,
                    handle="r5b-performance-owner",
                    normalized_handle="r5b-performance-owner",
                    display_name="R5B Performance Owner",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                PublicProfilePublicationConsent(
                    user_id=OWNER_USER_ID,
                    document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                    fields_json=sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                    action="grant",
                ),
                Session(
                    id=VIEWER_SESSION_ID,
                    user_id=VIEWER_USER_ID,
                    token_hash=token_digest(RAW_SESSION_TOKEN),
                    csrf_hash=token_digest(RAW_CSRF_TOKEN),
                    created_at=now,
                    last_seen_at=now,
                    idle_expires_at=now + timedelta(days=7),
                    absolute_expires_at=now + timedelta(days=30),
                ),
            ]
        )
        for user_id in (OWNER_USER_ID, VIEWER_USER_ID):
            session.add_all(
                [
                    LegalAcceptance(
                        user_id=user_id,
                        document_type="terms",
                        document_version=TERMS_VERSION,
                    ),
                    LegalAcceptance(
                        user_id=user_id,
                        document_type="privacy_notice",
                        document_version=PRIVACY_POLICY_VERSION,
                    ),
                ]
            )


async def _seed_range(database: Database, start: int, stop: int) -> None:
    for chunk_start in range(start, stop, 1_000):
        chunk_stop = min(chunk_start + 1_000, stop)
        collections: list[dict[str, Any]] = []
        items: list[dict[str, Any]] = []
        posts: list[dict[str, Any]] = []
        public_saves: list[dict[str, Any]] = []
        post_saves: list[dict[str, Any]] = []
        for index in range(chunk_start, chunk_stop):
            saved_at = BASE_TIME + timedelta(seconds=index)
            kind = _kind(index)
            if kind == "collection":
                collection_id = _uuid(COLLECTION_BASE, index)
                if index != 0:
                    collections.append(
                        {
                            "id": collection_id,
                            "owner_user_id": OWNER_USER_ID,
                            "name": f"R5B performance collection {index:05d}",
                            "slug": f"r5b-performance-{index:05d}",
                            "is_default": False,
                            "visibility": "public",
                        }
                    )
                public_saves.append(
                    {
                        "id": _uuid(PUBLIC_SAVE_BASE, index),
                        "user_id": VIEWER_USER_ID,
                        "collection_id": collection_id,
                        "collection_item_id": None,
                        "created_at": saved_at,
                    }
                )
            elif kind == "post":
                post_id = _uuid(POST_BASE, index)
                posts.append(
                    {
                        "id": post_id,
                        "author_user_id": OWNER_USER_ID,
                        "author_public_profile_id": OWNER_PROFILE_ID,
                        "body": f"R5B performance Community Post {index:05d}",
                        "audience": "public",
                        "created_at": saved_at,
                        "updated_at": saved_at,
                    }
                )
                post_saves.append(
                    {
                        "id": _uuid(POST_SAVE_BASE, index),
                        "user_id": VIEWER_USER_ID,
                        "post_id": post_id,
                        "created_at": saved_at,
                    }
                )
            else:
                item_id = _uuid(ITEM_BASE, index)
                items.append(
                    {
                        "id": item_id,
                        "owner_user_id": OWNER_USER_ID,
                        "collection_id": _uuid(COLLECTION_BASE, _collection_index_for_item(index)),
                        "name": f"R5B performance physical item {index:05d}",
                        "description": None,
                        "private_notes": f"R5B PRIVATE PERFORMANCE SENTINEL {index:05d}",
                        "visibility": "public",
                        "lifecycle_status": "owned",
                    }
                )
                public_saves.append(
                    {
                        "id": _uuid(PUBLIC_SAVE_BASE, index),
                        "user_id": VIEWER_USER_ID,
                        "collection_id": None,
                        "collection_item_id": item_id,
                        "created_at": saved_at,
                    }
                )
        async with database.sessions() as session, session.begin():
            if collections:
                await session.execute(insert(Collection), collections)
            if items:
                await session.execute(insert(CollectionItem), items)
            if posts:
                await session.execute(insert(Post), posts)
            if public_saves:
                await session.execute(insert(SavedPublicContent), public_saves)
            if post_saves:
                await session.execute(insert(SavedPost), post_saves)


async def _analyze(database: Database) -> None:
    async with database.engine.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        await connection.execute(
            text(
                "ANALYZE saved_public_content, saved_posts, collections, collection_items, "
                "posts, public_profiles, users"
            )
        )


async def _measure(
    client: AsyncClient,
    database: Database,
    *,
    name: str,
    kind: str,
    limit: int,
) -> dict[str, Any]:
    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = time.perf_counter()
    try:
        response = await client.get("/api/v1/saved/unified", params={"kind": kind, "limit": limit})
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1_000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["items"]) <= limit
    assert "PRIVATE PERFORMANCE SENTINEL" not in response.text
    return {
        "name": name,
        "kind": kind,
        "limit": limit,
        "query_count": statements,
        "elapsed_ms": round(elapsed_ms, 3),
        "response_bytes": len(response.content),
        "returned": len(payload["items"]),
        "filtered_total": payload["total"],
        "has_next_cursor": payload["next_cursor"] is not None,
    }


async def _plans(database: Database) -> dict[str, list[str]]:
    statements = {
        "mixed_page": """
            SELECT saved_id, saved_at, target_rank
            FROM (
              SELECT id AS saved_id, created_at AS saved_at, 0 AS target_rank
              FROM saved_public_content
              WHERE user_id = :viewer AND collection_id IS NOT NULL
              UNION ALL
              SELECT id, created_at, 1
              FROM saved_public_content
              WHERE user_id = :viewer AND collection_item_id IS NOT NULL
              UNION ALL
              SELECT id, created_at, 2
              FROM saved_posts
              WHERE user_id = :viewer
            ) AS relationships
            ORDER BY saved_at DESC, target_rank ASC, saved_id DESC
            LIMIT 49
        """,
        "mixed_count": """
            SELECT count(*)
            FROM (
              SELECT id FROM saved_public_content
              WHERE user_id = :viewer AND collection_id IS NOT NULL
              UNION ALL
              SELECT id FROM saved_public_content
              WHERE user_id = :viewer AND collection_item_id IS NOT NULL
              UNION ALL
              SELECT id FROM saved_posts WHERE user_id = :viewer
            ) AS relationships
        """,
        "post_page": """
            SELECT id, created_at
            FROM saved_posts
            WHERE user_id = :viewer
            ORDER BY created_at DESC, id DESC
            LIMIT 49
        """,
    }
    plans: dict[str, list[str]] = {}
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET LOCAL jit = off"))
        for name, statement in statements.items():
            rows = await session.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {statement}"),
                {"viewer": VIEWER_USER_ID},
            )
            plans[name] = [str(line) for line in rows.scalars()]
    return plans


async def _cleanup(database: Database) -> dict[str, int]:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await session.execute(delete(Post).where(Post.author_user_id == OWNER_USER_ID))
        await session.execute(delete(User).where(User.id.in_((OWNER_USER_ID, VIEWER_USER_ID))))
    async with database.sessions() as session:
        remaining = {
            "remaining_users": int(
                await session.scalar(
                    select(func.count()).where(User.id.in_((OWNER_USER_ID, VIEWER_USER_ID)))
                )
                or 0
            ),
            "remaining_collections": int(
                await session.scalar(
                    select(func.count()).where(
                        Collection.owner_user_id.in_((OWNER_USER_ID, VIEWER_USER_ID))
                    )
                )
                or 0
            ),
            "remaining_items": int(
                await session.scalar(
                    select(func.count()).where(CollectionItem.owner_user_id == OWNER_USER_ID)
                )
                or 0
            ),
            "remaining_posts": int(
                await session.scalar(
                    select(func.count()).where(Post.author_user_id == OWNER_USER_ID)
                )
                or 0
            ),
            "remaining_public_saves": int(
                await session.scalar(
                    select(func.count()).where(SavedPublicContent.user_id == VIEWER_USER_ID)
                )
                or 0
            ),
            "remaining_post_saves": int(
                await session.scalar(
                    select(func.count()).where(SavedPost.user_id == VIEWER_USER_ID)
                )
                or 0
            ),
        }
    if any(remaining.values()):
        raise RuntimeError(f"exact R5B performance cleanup incomplete: {remaining}")
    return remaining


async def _run(output: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        await _assert_absent(database)
        await _seed_identity(database)
        await _seed_range(database, 0, SMALL_RELATIONSHIPS)
        await _analyze(database)
        settings = Settings()
        app = create_app(settings=settings, database=database)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            cookies={settings.session_cookie_name: RAW_SESSION_TOKEN},
        ) as client:
            small = await _measure(
                client,
                database,
                name="small_mixed_24",
                kind="all",
                limit=24,
            )
            await _seed_range(database, SMALL_RELATIONSHIPS, TOTAL_RELATIONSHIPS)
            await _analyze(database)
            large = [
                await _measure(client, database, name="large_mixed_24", kind="all", limit=24),
                await _measure(client, database, name="large_mixed_48", kind="all", limit=48),
                await _measure(client, database, name="large_items_48", kind="items", limit=48),
                await _measure(
                    client,
                    database,
                    name="large_collections_48",
                    kind="collections",
                    limit=48,
                ),
                await _measure(client, database, name="large_posts_48", kind="posts", limit=48),
            ]
            assert small["query_count"] == large[0]["query_count"]
            assert large[0]["query_count"] == large[1]["query_count"]
            assert large[0]["filtered_total"] == TOTAL_RELATIONSHIPS
            assert large[2]["filtered_total"] == 6_800
            assert large[3]["filtered_total"] == 200
            assert large[4]["filtered_total"] == 3_000
            plans = await _plans(database)
        cleanup = await _cleanup(database)
        payload = {
            "fixture": {
                "relationships": TOTAL_RELATIONSHIPS,
                "collections": 200,
                "physical_items": 6_800,
                "community_posts": 3_000,
                "storage_objects": 0,
            },
            "measurements": [small, *large],
            "plans": plans,
            "cleanup": cleanup,
            "notes": [
                "Synthetic local PostgreSQL measurement; not a production latency SLA.",
                "Plans are representative hand-written equivalents of the union/count shapes.",
            ],
        }
        await asyncio.to_thread(_write_json, output, payload)
    except Exception:
        try:
            await _cleanup(database)
        except Exception as cleanup_error:
            raise RuntimeError(
                f"R5B performance run failed and exact cleanup also failed: {cleanup_error}"
            ) from cleanup_error
        raise
    finally:
        await database.dispose()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


async def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("r5b-saved-performance.json"))
    args = parser.parse_args()
    database = Database(_guarded_database_url()) if args.cleanup else None
    if args.cleanup:
        assert database is not None
        try:
            print(json.dumps(await _cleanup(database), sort_keys=True))
        finally:
            await database.dispose()
        return
    await _run(args.output)
    print(json.dumps({"status": "ok", "output": str(args.output)}, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(_main())
