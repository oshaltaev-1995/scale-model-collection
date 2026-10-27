"""Seed the bounded real-API identities used by the R1D browser regression."""

from __future__ import annotations

import argparse
import asyncio
import os
from uuid import UUID

from sqlalchemy import delete, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    PUBLIC_PROFILE_CONSENT_VERSION,
    TERMS_VERSION,
)
from scale_model_collection.models import (
    AuthRateLimit,
    Collection,
    LegalAcceptance,
    Post,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

OWNER_USER_ID = UUID("71d00000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("71d00000-0000-4000-8000-000000000002")
OWNER_PROFILE_ID = UUID("71d00000-0000-4000-8000-000000000003")
COMMENTER_USER_ID = UUID("71d00000-0000-4000-8000-000000000004")
COMMENTER_COLLECTION_ID = UUID("71d00000-0000-4000-8000-000000000005")
COMMENTER_PROFILE_ID = UUID("71d00000-0000-4000-8000-000000000006")

OWNER_EMAIL = "r1d-owner@example.com"
COMMENTER_EMAIL = "r1d-commenter@example.com"
PASSWORD = "bounded R1D browser passphrase"  # noqa: S105 - isolated synthetic accounts


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R1D_REAL_NAVIGATION") != "1":
        raise RuntimeError("R1D fixture requires SMC_R1D_REAL_NAVIGATION=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R1D fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R1D fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R1D fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_fixture(database: Database) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await session.execute(
            delete(Post).where(Post.author_user_id.in_((OWNER_USER_ID, COMMENTER_USER_ID)))
        )
        await session.execute(delete(User).where(User.id.in_((OWNER_USER_ID, COMMENTER_USER_ID))))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    (token_digest(OWNER_EMAIL), token_digest(COMMENTER_EMAIL))
                ),
            )
        )


async def _seed_fixture(database: Database) -> None:
    await _remove_fixture(database)
    now = utcnow()
    settings = Settings()
    owner_password_hash = hash_password(PASSWORD, settings)
    commenter_password_hash = hash_password(PASSWORD, settings)
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add_all(
            [
                User(
                    id=OWNER_USER_ID,
                    default_collection_id=OWNER_COLLECTION_ID,
                    email=OWNER_EMAIL,
                    password_hash=owner_password_hash,
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    closed_alpha_participant=True,
                ),
                User(
                    id=COMMENTER_USER_ID,
                    default_collection_id=COMMENTER_COLLECTION_ID,
                    email=COMMENTER_EMAIL,
                    password_hash=commenter_password_hash,
                    email_verified_at=now,
                    preferred_locale="ru",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    closed_alpha_participant=True,
                ),
            ]
        )
        await session.flush()
        session.add_all(
            [
                Collection(
                    id=OWNER_COLLECTION_ID,
                    owner_user_id=OWNER_USER_ID,
                    name="R1D owner shelf",
                    slug="r1d-owner-shelf",
                    is_default=True,
                ),
                Collection(
                    id=COMMENTER_COLLECTION_ID,
                    owner_user_id=COMMENTER_USER_ID,
                    name="R1D commenter shelf",
                    slug="r1d-commenter-shelf",
                    is_default=True,
                ),
                PublicProfile(
                    id=OWNER_PROFILE_ID,
                    owner_user_id=OWNER_USER_ID,
                    handle="r1d-owner",
                    normalized_handle="r1d-owner",
                    display_name="R1D Owner",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                PublicProfile(
                    id=COMMENTER_PROFILE_ID,
                    owner_user_id=COMMENTER_USER_ID,
                    handle="r1d-commenter",
                    normalized_handle="r1d-commenter",
                    display_name="R1D Commenter",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
            ]
        )
        for user_id in (OWNER_USER_ID, COMMENTER_USER_ID):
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
                    PublicProfilePublicationConsent(
                        user_id=user_id,
                        document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                        fields_json=["display_name", "handle"],
                        action="grant",
                    ),
                ]
            )


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            await _seed_fixture(database)
            print("PASS R1D navigation identities seeded", flush=True)
        else:
            await _remove_fixture(database)
            print("PASS R1D navigation identities removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
