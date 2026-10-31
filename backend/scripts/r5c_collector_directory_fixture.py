"""Seed, verify, and clean the isolated R5C Collector Directory browser fixture."""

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
    LegalAcceptance,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

PASSWORD = "bounded R5C browser passphrase"  # noqa: S105 - synthetic account
VIEWER_ID = UUID("75c00000-0000-4000-8000-000000000001")
VIEWER_COLLECTION_ID = UUID("75c00000-0000-4000-8000-000000000002")
VIEWER_EMAIL = "r5c-viewer@example.com"
OWNER_ID = UUID("75c00000-0000-4000-8000-000000000003")
OWNER_COLLECTION_ID = UUID("75c00000-0000-4000-8000-000000000004")
OWNER_PROFILE_ID = UUID("75c00000-0000-4000-8000-000000000005")
OWNER_EMAIL = "r5c-owner@example.com"
OWNER_HANDLE = "r5c-z-target"

DECOYS = tuple(
    (
        UUID(f"75c00000-0000-4000-8000-{100 + index:012d}"),
        UUID(f"75c00000-0000-4000-8000-{200 + index:012d}"),
        UUID(f"75c00000-0000-4000-8000-{300 + index:012d}"),
        f"r5c-decoy-{index:02d}@example.com",
        (f"r5c-a{index:02d}" if index <= 12 else f"r5c-y{index - 12:02d}"),
        f"R5C Collector {index:02d}",
    )
    for index in range(1, 18)
)


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5C_REAL_DIRECTORY") != "1":
        raise RuntimeError("R5C fixture requires SMC_R5C_REAL_DIRECTORY=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5C fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5C fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5C fixture requires a PostgreSQL database ending in _test")
    return database_url


def _actors() -> tuple[tuple[UUID, UUID, UUID | None, str, str | None, str | None, bool], ...]:
    decoys = tuple(
        (user_id, collection_id, profile_id, email, handle, display_name, True)
        for user_id, collection_id, profile_id, email, handle, display_name in DECOYS
    )
    return (
        (
            VIEWER_ID,
            VIEWER_COLLECTION_ID,
            None,
            VIEWER_EMAIL,
            None,
            None,
            False,
        ),
        (
            OWNER_ID,
            OWNER_COLLECTION_ID,
            OWNER_PROFILE_ID,
            OWNER_EMAIL,
            OWNER_HANDLE,
            "R5C Target Collector",
            False,
        ),
        *decoys,
    )


async def _assert_absent(database: Database) -> None:
    user_ids = [actor[0] for actor in _actors()]
    async with database.sessions() as session:
        existing = int(await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0)
    if existing:
        raise RuntimeError("exact R5C fixture already exists; run cleanup before reseeding")


async def _seed(database: Database) -> dict[str, object]:
    await _assert_absent(database)
    now = utcnow()
    settings = Settings()
    actors = _actors()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id, collection_id, _profile_id, email, _handle, _name, _discoverable in actors:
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
            discoverable,
        ) in actors:
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=f"R5C Fixture {str(user_id)[-4:]}",
                        slug=f"r5c-fixture-{str(user_id)[-4:]}",
                        is_default=True,
                        visibility="private",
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
                ]
            )
            if profile_id is not None and handle is not None and display_name is not None:
                session.add_all(
                    [
                        PublicProfile(
                            id=profile_id,
                            owner_user_id=user_id,
                            handle=handle,
                            normalized_handle=handle,
                            display_name=display_name,
                            interests_json=[],
                            links_json=[],
                            status="active",
                            directory_discoverable=discoverable,
                        ),
                        PublicProfilePublicationConsent(
                            user_id=user_id,
                            document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                            fields_json=sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                            action="grant",
                        ),
                    ]
                )
    return {
        "users": len(actors),
        "profiles": len(actors) - 1,
        "discoverable_profiles": len(DECOYS),
        "storage_scope": "none_created",
    }


async def _verify(database: Database) -> dict[str, object]:
    async with database.sessions() as session:
        owner = await session.scalar(select(User).where(User.id == OWNER_ID))
        owner_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.id == OWNER_PROFILE_ID)
        )
        fixture_profiles = int(
            await session.scalar(
                select(func.count()).where(
                    PublicProfile.owner_user_id.in_([actor[0] for actor in _actors()])
                )
            )
            or 0
        )
        discoverable = int(
            await session.scalar(
                select(func.count()).where(
                    PublicProfile.owner_user_id.in_([actor[0] for actor in _actors()]),
                    PublicProfile.directory_discoverable.is_(True),
                )
            )
            or 0
        )
    if owner is None or owner_profile is None:
        raise RuntimeError("R5C owner fixture disappeared")
    if owner_profile.directory_discoverable:
        raise RuntimeError("R5C browser journey did not complete the owner opt-out")
    if owner_profile.status != "active":
        raise RuntimeError("R5C directory preference changed public-profile activation")
    if fixture_profiles != len(DECOYS) + 1 or discoverable != len(DECOYS):
        raise RuntimeError(
            f"R5C fixture state mismatch: profiles={fixture_profiles}, discoverable={discoverable}"
        )
    return {
        "profiles": fixture_profiles,
        "discoverable_after_owner_opt_out": discoverable,
        "owner_profile_active": True,
        "owner_directory_discoverable": False,
        "storage_scope": "none_created",
    }


async def _cleanup(database: Database) -> dict[str, object]:
    actors = _actors()
    user_ids = [actor[0] for actor in actors]
    emails = [actor[3] for actor in actors]
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_([token_digest(email) for email in emails]),
            )
        )
    async with database.sessions() as session:
        remaining_users = int(
            await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0
        )
        remaining_profiles = int(
            await session.scalar(
                select(func.count()).where(PublicProfile.owner_user_id.in_(user_ids))
            )
            or 0
        )
        remaining_collections = int(
            await session.scalar(select(func.count()).where(Collection.owner_user_id.in_(user_ids)))
            or 0
        )
    residuals = {
        "remaining_users": remaining_users,
        "remaining_profiles": remaining_profiles,
        "remaining_collections": remaining_collections,
    }
    if any(residuals.values()):
        raise RuntimeError(f"exact R5C fixture cleanup incomplete: {residuals}")
    return {
        **residuals,
        "targeted_users": len(user_ids),
        "storage_scope": "none_created",
    }


async def _main(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            result = await _seed(database)
        elif command == "verify":
            result = await _verify(database)
        else:
            result = await _cleanup(database)
        print(json.dumps({"command": command, **result}, sort_keys=True))
    finally:
        await database.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "verify", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_main(arguments.command))
