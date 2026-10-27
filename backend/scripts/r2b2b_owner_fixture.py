"""Seed the isolated Owner and published parents for the R2B.2B real browser flow."""

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import (
    AuthRateLimit,
    CatalogueContentRevision,
    CatalogueContentRevisionItem,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    LegalAcceptance,
    User,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

OWNER_USER_ID = UUID("72b2b000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("72b2b000-0000-4000-8000-000000000002")
MANUFACTURER_ID = UUID("72b2b000-0000-4000-8000-000000000003")
SERIES_ID = UUID("72b2b000-0000-4000-8000-000000000004")
SCALE_ID = UUID("72b2b000-0000-4000-8000-000000000005")
REVIEWER_USER_ID = UUID("72b2b000-0000-4000-8000-000000000006")
REVIEWER_COLLECTION_ID = UUID("72b2b000-0000-4000-8000-000000000007")
UNREADY_SIBLING_ID = UUID("72b2b000-0000-4000-8000-000000000008")

OWNER_EMAIL = "r2b2b-owner@example.com"
REVIEWER_EMAIL = "r2b2b-reviewer@example.com"
PASSWORD = "bounded R2B2B browser passphrase"  # noqa: S105 - isolated synthetic account
MANUFACTURER_NAME = "R2B2B Browser Fixture Maker"
SERIES_NAME = "R2B2B Browser Fixture Series"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2B2B_REAL_OWNER") != "1":
        raise RuntimeError("R2B.2B fixture requires SMC_R2B2B_REAL_OWNER=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2B.2B fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2B.2B fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2B.2B fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_fixture(database: Database) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        item_ids = select(CatalogueItem.id).where(CatalogueItem.manufacturer_id == MANUFACTURER_ID)
        media_ids = select(CatalogueMedia.id).where(CatalogueMedia.catalogue_item_id.in_(item_ids))
        revision_ids = select(CatalogueContentRevision.id).where(
            CatalogueContentRevision.scope_key.in_((str(MANUFACTURER_ID), str(SERIES_ID)))
        )
        await session.execute(
            delete(CatalogueContentRevisionItem).where(
                CatalogueContentRevisionItem.revision_id.in_(revision_ids)
            )
        )
        await session.execute(
            delete(CatalogueContentRevision).where(CatalogueContentRevision.id.in_(revision_ids))
        )
        await session.execute(
            delete(CatalogueMediaItemPublication).where(
                CatalogueMediaItemPublication.catalogue_item_id.in_(item_ids)
            )
        )
        await session.execute(
            delete(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id.in_(item_ids)
            )
        )
        await session.execute(
            delete(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id.in_(item_ids)
            )
        )
        await session.execute(
            delete(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(media_ids)
            )
        )
        await session.execute(
            delete(CatalogueMedia).where(CatalogueMedia.catalogue_item_id.in_(item_ids))
        )
        await session.execute(
            delete(CatalogueItem).where(CatalogueItem.manufacturer_id == MANUFACTURER_ID)
        )
        await session.execute(delete(CatalogueSeries).where(CatalogueSeries.id == SERIES_ID))
        await session.execute(
            delete(CatalogueManufacturer).where(CatalogueManufacturer.id == MANUFACTURER_ID)
        )
        await session.execute(delete(CatalogueScale).where(CatalogueScale.id == SCALE_ID))
        await session.execute(delete(User).where(User.id.in_((OWNER_USER_ID, REVIEWER_USER_ID))))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    (token_digest(OWNER_EMAIL), token_digest(REVIEWER_EMAIL))
                ),
            )
        )


async def _seed_fixture(database: Database) -> None:
    await _remove_fixture(database)
    now = utcnow()
    published_at = datetime.now(UTC)
    settings = Settings()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        session.add_all(
            [
                User(
                    id=OWNER_USER_ID,
                    default_collection_id=OWNER_COLLECTION_ID,
                    email=OWNER_EMAIL,
                    password_hash=hash_password(PASSWORD, settings),
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    is_catalogue_reviewer=False,
                    is_owner_admin=True,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                ),
                User(
                    id=REVIEWER_USER_ID,
                    default_collection_id=REVIEWER_COLLECTION_ID,
                    email=REVIEWER_EMAIL,
                    password_hash=hash_password(PASSWORD, settings),
                    email_verified_at=now,
                    preferred_locale="en",
                    preferred_currency="EUR",
                    status=UserStatus.ACTIVE,
                    is_catalogue_reviewer=True,
                    is_owner_admin=False,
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
                    id=OWNER_COLLECTION_ID,
                    owner_user_id=OWNER_USER_ID,
                    name="R2B2B owner shelf",
                    slug="r2b2b-owner-shelf",
                    is_default=True,
                ),
                Collection(
                    id=REVIEWER_COLLECTION_ID,
                    owner_user_id=REVIEWER_USER_ID,
                    name="R2B2B reviewer shelf",
                    slug="r2b2b-reviewer-shelf",
                    is_default=True,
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
                LegalAcceptance(
                    user_id=REVIEWER_USER_ID,
                    document_type="terms",
                    document_version=TERMS_VERSION,
                ),
                LegalAcceptance(
                    user_id=REVIEWER_USER_ID,
                    document_type="privacy_notice",
                    document_version=PRIVACY_POLICY_VERSION,
                ),
                CatalogueManufacturer(
                    id=MANUFACTURER_ID,
                    name=MANUFACTURER_NAME,
                    normalized_name=MANUFACTURER_NAME.casefold(),
                    display_name_en=MANUFACTURER_NAME,
                    display_name_ru=MANUFACTURER_NAME,
                    editorial_state="published",
                    published_at=published_at,
                ),
                CatalogueScale(id=SCALE_ID, denominator=72244, display_name="1:72244"),
            ]
        )
        await session.flush()
        session.add(
            CatalogueSeries(
                id=SERIES_ID,
                manufacturer_id=MANUFACTURER_ID,
                name=SERIES_NAME,
                normalized_name=SERIES_NAME.casefold(),
                display_name_en=SERIES_NAME,
                display_name_ru=SERIES_NAME,
                editorial_state="published",
                published_at=published_at,
                release_state="ongoing",
                catalogue_completeness="incomplete",
            )
        )
        await session.flush()
        session.add(
            CatalogueItem(
                id=UNREADY_SIBLING_ID,
                manufacturer_id=MANUFACTURER_ID,
                series_id=SERIES_ID,
                scale_id=SCALE_ID,
                name="R2B2B unready sibling",
                normalized_name="r2b2b unready sibling",
                display_name_en="R2B2B unready sibling",
                display_name_ru="R2B2B неготовая соседняя модель",
                normalized_display_name_ru="r2b2b неготовая соседняя модель",
                editorial_state="published",
                published_at=published_at,
                article_number="R2B2B-BLOCKED-SIBLING",
            )
        )


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            await _seed_fixture(database)
            print("PASS R2B.2B Owner fixture seeded", flush=True)
        else:
            await _remove_fixture(database)
            print("PASS R2B.2B Owner fixture removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
