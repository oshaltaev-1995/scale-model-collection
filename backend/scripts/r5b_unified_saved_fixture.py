"""Seed, verify, and clean the isolated R5B Unified Saved browser fixture."""

# This guarded script is an executable acceptance fixture.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    PUBLIC_PROFILE_CONSENT_VERSION,
    PUBLIC_PROFILE_REQUIRED_FIELDS,
    TERMS_VERSION,
)
from scale_model_collection.models import (
    AuthRateLimit,
    Collection,
    CollectionItem,
    LegalAcceptance,
    Post,
    PublicProfile,
    PublicProfilePublicationConsent,
    SavedPost,
    SavedPublicContent,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

TARGET_USER_ID = UUID("75b00000-0000-4000-8000-000000000001")
TARGET_COLLECTION_ID = UUID("75b00000-0000-4000-8000-000000000002")
TARGET_ITEM_ID = UUID("75b00000-0000-4000-8000-000000000003")
TARGET_PROFILE_ID = UUID("75b00000-0000-4000-8000-000000000004")
TARGET_POST_ID = UUID("75b00000-0000-4000-8000-000000000005")
VIEWER_USER_ID = UUID("75b00000-0000-4000-8000-000000000006")
VIEWER_COLLECTION_ID = UUID("75b00000-0000-4000-8000-000000000007")
VIEWER_PROFILE_ID = UUID("75b00000-0000-4000-8000-000000000008")

TARGET_EMAIL = "r5b-target@example.com"
VIEWER_EMAIL = "r5b-viewer@example.com"
PASSWORD = "bounded R5B browser passphrase"  # noqa: S105 - synthetic account
TARGET_HANDLE = "r5b-target"
VIEWER_HANDLE = "r5b-viewer"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5B_REAL_SAVED") != "1":
        raise RuntimeError("R5B fixture requires SMC_R5B_REAL_SAVED=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5B fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5B fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5B fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _cleanup(database: Database) -> dict[str, int]:
    user_ids = (TARGET_USER_ID, VIEWER_USER_ID)
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await session.execute(delete(Post).where(Post.id == TARGET_POST_ID))
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    (token_digest(TARGET_EMAIL), token_digest(VIEWER_EMAIL))
                ),
            )
        )
    async with database.sessions() as session:
        remaining = {
            "remaining_users": int(
                await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0
            ),
            "remaining_collections": int(
                await session.scalar(
                    select(func.count()).where(
                        Collection.id.in_((TARGET_COLLECTION_ID, VIEWER_COLLECTION_ID))
                    )
                )
                or 0
            ),
            "remaining_items": int(
                await session.scalar(
                    select(func.count()).where(CollectionItem.owner_user_id == TARGET_USER_ID)
                )
                or 0
            ),
            "remaining_posts": int(
                await session.scalar(select(func.count()).where(Post.id == TARGET_POST_ID)) or 0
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
        raise RuntimeError(f"exact R5B fixture cleanup incomplete: {remaining}")
    return {
        **remaining,
        "targeted_users": len(user_ids),
        "storage_objects_created_by_fixture": 0,
    }


async def _assert_absent(database: Database) -> None:
    async with database.sessions() as session:
        existing = int(
            await session.scalar(
                select(func.count()).where(User.id.in_((TARGET_USER_ID, VIEWER_USER_ID)))
            )
            or 0
        )
    if existing:
        raise RuntimeError("exact R5B fixture already exists; run cleanup before reseeding")


async def _seed(database: Database) -> None:
    await _assert_absent(database)
    now = utcnow()
    settings = Settings()
    actors = (
        (
            TARGET_USER_ID,
            TARGET_COLLECTION_ID,
            TARGET_PROFILE_ID,
            TARGET_EMAIL,
            TARGET_HANDLE,
            "R5B Target Collector",
            "R5B Public Collection",
            "r5b-public-collection",
            "public",
        ),
        (
            VIEWER_USER_ID,
            VIEWER_COLLECTION_ID,
            VIEWER_PROFILE_ID,
            VIEWER_EMAIL,
            VIEWER_HANDLE,
            "R5B Saved Viewer",
            "R5B Private Collection",
            "r5b-private-collection",
            "private",
        ),
    )
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for (
            user_id,
            collection_id,
            _profile_id,
            email,
            _handle,
            _display_name,
            _collection_name,
            _collection_slug,
            _visibility,
        ) in actors:
            session.add(
                User(
                    id=user_id,
                    default_collection_id=collection_id,
                    email=email,
                    password_hash=hash_password(PASSWORD, settings),
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                )
            )
        await session.flush()
        for (
            user_id,
            collection_id,
            profile_id,
            _email,
            handle,
            display_name,
            collection_name,
            collection_slug,
            visibility,
        ) in actors:
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=collection_name,
                        slug=collection_slug,
                        is_default=True,
                        visibility=visibility,
                    ),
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
                    PublicProfile(
                        id=profile_id,
                        owner_user_id=user_id,
                        handle=handle,
                        normalized_handle=handle,
                        display_name=display_name,
                        interests_json=[],
                        links_json=[],
                        status="active",
                    ),
                    PublicProfilePublicationConsent(
                        user_id=user_id,
                        document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                        fields_json=sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                        action="grant",
                    ),
                ]
            )
        await session.flush()
        session.add_all(
            [
                CollectionItem(
                    id=TARGET_ITEM_ID,
                    owner_user_id=TARGET_USER_ID,
                    collection_id=TARGET_COLLECTION_ID,
                    name="R5B physical saved model",
                    description="Synthetic public physical item for Unified Saved.",
                    private_notes="R5B PRIVATE ITEM SENTINEL",
                    condition="excellent",
                    visibility="public",
                    lifecycle_status="owned",
                ),
                Post(
                    id=TARGET_POST_ID,
                    author_user_id=TARGET_USER_ID,
                    author_public_profile_id=TARGET_PROFILE_ID,
                    body="R5B Community Post saved through the real interface.",
                    audience="public",
                ),
            ]
        )


async def _verify(database: Database) -> dict[str, object]:
    async with database.sessions() as session:
        post = await session.get(Post, TARGET_POST_ID)
        public_saves = int(
            await session.scalar(
                select(func.count()).where(SavedPublicContent.user_id == VIEWER_USER_ID)
            )
            or 0
        )
        post_saves = int(
            await session.scalar(select(func.count()).where(SavedPost.user_id == VIEWER_USER_ID))
            or 0
        )
        assert post is not None
        assert post.deleted_at is not None
        assert post.body is None
        assert public_saves == 26
        assert post_saves == 0
        return {
            "target_item_id": str(TARGET_ITEM_ID),
            "target_post_id": str(TARGET_POST_ID),
            "post_soft_deleted": True,
            "surviving_public_relationships": public_saves,
            "surviving_post_relationships": post_saves,
            "storage_objects_created_by_fixture": 0,
        }


async def _run(action: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if action == "seed":
            await _seed(database)
            print(json.dumps({"seeded": True, "storage_objects_created_by_fixture": 0}, indent=2))
        elif action == "verify":
            print(json.dumps(await _verify(database), indent=2))
        else:
            print(json.dumps(await _cleanup(database), indent=2))
    finally:
        await database.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seed", "verify", "cleanup"))
    args = parser.parse_args(argv)
    asyncio.run(_run(args.action))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
