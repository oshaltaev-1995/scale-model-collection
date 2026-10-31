"""Measure the private incoming Followers projection over 10,000 exact relationships."""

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
    LegalAcceptance,
    PublicProfile,
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import token_digest, utcnow

OWNER_USER_ID = UUID("75d00000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("75d00000-0000-4000-8000-000000000002")
OWNER_PROFILE_ID = UUID("75d00000-0000-4000-8000-000000000003")
OWNER_SESSION_ID = UUID("75d00000-0000-4000-8000-000000000004")
FOLLOWER_USER_BASE = UUID("75d10000-0000-4000-8000-000000000000").int
FOLLOWER_COLLECTION_BASE = UUID("75d20000-0000-4000-8000-000000000000").int
FOLLOWER_PROFILE_BASE = UUID("75d30000-0000-4000-8000-000000000000").int
FOLLOW_BASE = UUID("75d40000-0000-4000-8000-000000000000").int
CONSENT_BASE = UUID("75d50000-0000-4000-8000-000000000000").int
RAW_SESSION_TOKEN = "r5d-bounded-performance-session-token"  # noqa: S105
RAW_CSRF_TOKEN = "r5d-bounded-performance-csrf-token"  # noqa: S105
TOTAL_RELATIONSHIPS = 10_000
SMALL_RELATIONSHIPS = 100
VISIBLE_PROFILE_INTERVAL = 4
BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)


def _guarded_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5D_FOLLOWERS_PERF") != "1":
        raise RuntimeError("R5D performance fixture requires SMC_R5D_FOLLOWERS_PERF=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5D performance fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5D performance fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5D performance fixture requires a PostgreSQL *_test database")
    return database_url


def _uuid(base: int, index: int) -> UUID:
    return UUID(int=base + index + 1)


def _follower_user_ids() -> list[UUID]:
    return [_uuid(FOLLOWER_USER_BASE, index) for index in range(TOTAL_RELATIONSHIPS)]


async def _assert_absent(database: Database) -> None:
    async with database.sessions() as session:
        count = int(await session.scalar(select(func.count()).where(User.id == OWNER_USER_ID)) or 0)
    if count:
        raise RuntimeError("exact R5D performance fixture exists; run --cleanup first")


async def _seed_owner(database: Database) -> None:
    now = utcnow()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add(
            User(
                id=OWNER_USER_ID,
                default_collection_id=OWNER_COLLECTION_ID,
                email="r5d-performance-owner@example.com",
                password_hash="unused-isolated-fixture-hash",  # noqa: S106
                email_verified_at=now,
                preferred_locale="en",
                preferred_currency="EUR",
                status=UserStatus.ACTIVE,
                closed_alpha_participant=True,
            )
        )
        await session.flush()
        session.add_all(
            [
                Collection(
                    id=OWNER_COLLECTION_ID,
                    owner_user_id=OWNER_USER_ID,
                    name="R5D performance owner shelf",
                    slug="r5d-performance-owner-shelf",
                    is_default=True,
                    visibility="private",
                ),
                PublicProfile(
                    id=OWNER_PROFILE_ID,
                    owner_user_id=OWNER_USER_ID,
                    handle="r5d-performance-owner",
                    normalized_handle="r5d-performance-owner",
                    display_name="R5D Performance Owner",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                PublicProfilePublicationConsent(
                    id=_uuid(CONSENT_BASE, TOTAL_RELATIONSHIPS + 1),
                    user_id=OWNER_USER_ID,
                    document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                    fields_json=sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                    action="grant",
                ),
                Session(
                    id=OWNER_SESSION_ID,
                    user_id=OWNER_USER_ID,
                    token_hash=token_digest(RAW_SESSION_TOKEN),
                    csrf_hash=token_digest(RAW_CSRF_TOKEN),
                    created_at=now,
                    last_seen_at=now,
                    idle_expires_at=now + timedelta(days=7),
                    absolute_expires_at=now + timedelta(days=30),
                ),
                LegalAcceptance(
                    user_id=OWNER_USER_ID,
                    document_type="terms",
                    document_version=TERMS_VERSION,
                ),
                LegalAcceptance(
                    user_id=OWNER_USER_ID,
                    document_type="privacy_notice",
                    document_version=PRIVACY_POLICY_VERSION,
                ),
            ]
        )


async def _seed_range(database: Database, start: int, stop: int) -> None:
    for chunk_start in range(start, stop, 500):
        chunk_stop = min(chunk_start + 500, stop)
        users: list[dict[str, Any]] = []
        collections: list[dict[str, Any]] = []
        profiles: list[dict[str, Any]] = []
        consents: list[dict[str, Any]] = []
        follows: list[dict[str, Any]] = []
        for index in range(chunk_start, chunk_stop):
            user_id = _uuid(FOLLOWER_USER_BASE, index)
            collection_id = _uuid(FOLLOWER_COLLECTION_BASE, index)
            created_at = BASE_TIME + timedelta(seconds=index)
            users.append(
                {
                    "id": user_id,
                    "default_collection_id": collection_id,
                    "email": f"r5d-performance-{index:05d}@example.com",
                    "password_hash": "unused-isolated-fixture-hash",
                    "email_verified_at": created_at,
                    "preferred_locale": "en",
                    "preferred_currency": "EUR",
                    "status": "active",
                    "closed_alpha_participant": True,
                }
            )
            collections.append(
                {
                    "id": collection_id,
                    "owner_user_id": user_id,
                    "name": f"R5D performance shelf {index:05d}",
                    "slug": f"r5d-performance-shelf-{index:05d}",
                    "is_default": True,
                    "visibility": "private",
                }
            )
            if index % VISIBLE_PROFILE_INTERVAL == 0:
                handle = f"r5d-perf-{index:05d}"
                profiles.append(
                    {
                        "id": _uuid(FOLLOWER_PROFILE_BASE, index),
                        "owner_user_id": user_id,
                        "handle": handle,
                        "normalized_handle": handle,
                        "display_name": f"R5D Follower {index:05d}",
                        "interests_json": [],
                        "links_json": [],
                        "status": "active",
                    }
                )
                consents.append(
                    {
                        "id": _uuid(CONSENT_BASE, index),
                        "user_id": user_id,
                        "document_version": PUBLIC_PROFILE_CONSENT_VERSION,
                        "fields_json": sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                        "action": "grant",
                    }
                )
            follows.append(
                {
                    "id": _uuid(FOLLOW_BASE, index),
                    "follower_user_id": user_id,
                    "followed_public_profile_id": OWNER_PROFILE_ID,
                    "created_at": created_at,
                }
            )
        async with database.sessions() as session, session.begin():
            await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
            await session.execute(insert(User), users)
            await session.execute(insert(Collection), collections)
            if profiles:
                await session.execute(insert(PublicProfile), profiles)
                await session.execute(insert(PublicProfilePublicationConsent), consents)
            await session.execute(insert(PublicProfileFollow), follows)


async def _analyze(database: Database) -> None:
    async with database.engine.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        await connection.execute(
            text(
                "ANALYZE public_profile_follows, public_profiles, "
                "public_profile_publication_consents, users, user_blocks"
            )
        )


async def _measure(
    client: AsyncClient,
    database: Database,
    *,
    name: str,
    page_size: int,
    cursor: str | None = None,
) -> tuple[dict[str, Any], str | None]:
    statements = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    started = time.perf_counter()
    try:
        params = {"page_size": page_size}
        if cursor:
            params["cursor"] = cursor
        response = await client.get("/api/v1/follows/incoming", params=params)
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1_000
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert len(payload["items"]) <= page_size
    assert "@example.com" not in response.text
    return (
        {
            "name": name,
            "page_size": page_size,
            "query_count": statements,
            "elapsed_ms": round(elapsed_ms, 3),
            "response_bytes": len(response.content),
            "returned": len(payload["items"]),
            "total": payload["total"],
            "available_identities": sum(1 for row in payload["items"] if row["available"]),
            "has_next_cursor": payload["next_cursor"] is not None,
        },
        payload["next_cursor"],
    )


async def _plans(database: Database) -> dict[str, list[str]]:
    statements = {
        "incoming_count": """
            SELECT count(*)
            FROM public_profile_follows
            WHERE followed_public_profile_id = :profile
        """,
        "incoming_page": """
            SELECT id, follower_user_id, followed_public_profile_id, created_at
            FROM public_profile_follows
            WHERE followed_public_profile_id = :profile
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
                {"profile": OWNER_PROFILE_ID},
            )
            plans[name] = [str(row) for row in rows.scalars()]
    return plans


async def _cleanup(database: Database) -> dict[str, int]:
    user_ids = [OWNER_USER_ID, *_follower_user_ids()]
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for start in range(0, len(user_ids), 1_000):
            await session.execute(delete(User).where(User.id.in_(user_ids[start : start + 1_000])))
    async with database.sessions() as session:
        remaining = {
            "remaining_users": int(
                await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0
            ),
            "remaining_follows": int(
                await session.scalar(
                    select(func.count()).where(
                        PublicProfileFollow.followed_public_profile_id == OWNER_PROFILE_ID
                    )
                )
                or 0
            ),
            "remaining_profiles": int(
                await session.scalar(
                    select(func.count()).where(
                        PublicProfile.id.in_(
                            [
                                OWNER_PROFILE_ID,
                                *[
                                    _uuid(FOLLOWER_PROFILE_BASE, index)
                                    for index in range(
                                        0, TOTAL_RELATIONSHIPS, VISIBLE_PROFILE_INTERVAL
                                    )
                                ],
                            ]
                        )
                    )
                )
                or 0
            ),
        }
    if any(remaining.values()):
        raise RuntimeError(f"exact R5D performance cleanup incomplete: {remaining}")
    return remaining


async def _run(output: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        await _assert_absent(database)
        await _seed_owner(database)
        await _seed_range(database, 0, SMALL_RELATIONSHIPS)
        await _analyze(database)
        settings = Settings()
        app = create_app(settings=settings, database=database)
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
            cookies={settings.session_cookie_name: RAW_SESSION_TOKEN},
        ) as client:
            small, _ = await _measure(client, database, name="small_first_24", page_size=24)
            await _seed_range(database, SMALL_RELATIONSHIPS, TOTAL_RELATIONSHIPS)
            await _analyze(database)
            large_first_24, cursor = await _measure(
                client, database, name="large_first_24", page_size=24
            )
            assert cursor is not None
            large_later_24, _ = await _measure(
                client,
                database,
                name="large_later_24",
                page_size=24,
                cursor=cursor,
            )
            large_first_48, _ = await _measure(
                client, database, name="large_first_48", page_size=48
            )
            assert small["query_count"] == large_first_24["query_count"]
            assert large_first_24["query_count"] == large_later_24["query_count"]
            assert large_first_24["query_count"] == large_first_48["query_count"]
            assert large_first_24["total"] == TOTAL_RELATIONSHIPS
            plans = await _plans(database)
        cleanup = await _cleanup(database)
        payload = {
            "fixture": {
                "relationships": TOTAL_RELATIONSHIPS,
                "eligible_public_identities": TOTAL_RELATIONSHIPS // VISIBLE_PROFILE_INTERVAL,
                "storage_objects": 0,
            },
            "measurements": [small, large_first_24, large_later_24, large_first_48],
            "plans": plans,
            "cleanup": cleanup,
            "notes": [
                "Synthetic isolated PostgreSQL measurement; not a production latency SLA.",
                "Plans are representative executed equivalents of the count/page query shapes.",
            ],
        }
        await asyncio.to_thread(_write_json, output, payload)
    except Exception:
        try:
            await _cleanup(database)
        except Exception as cleanup_error:
            raise RuntimeError(
                f"R5D performance run failed and exact cleanup also failed: {cleanup_error}"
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
    parser.add_argument("--output", type=Path, default=Path("r5d-followers-performance.json"))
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
