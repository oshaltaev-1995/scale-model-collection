"""Seed isolated actors and published Catalogue parents for R2B.2C browser acceptance."""

from __future__ import annotations

import argparse
import asyncio
import os
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, or_, select, text
from sqlalchemy.engine import make_url

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.legal import PRIVACY_POLICY_VERSION, TERMS_VERSION
from scale_model_collection.models import (
    AuthRateLimit,
    BackgroundJob,
    CatalogueContentRevision,
    CatalogueContentRevisionItem,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    CatalogueScale,
    CatalogueSeries,
    Collection,
    LegalAcceptance,
    User,
    UserStatus,
    WishlistItem,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

OWNER_USER_ID = UUID("72b2c000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("72b2c000-0000-4000-8000-000000000002")
MANUFACTURER_ID = UUID("72b2c000-0000-4000-8000-000000000003")
SERIES_ID = UUID("72b2c000-0000-4000-8000-000000000004")
SCALE_ID = UUID("72b2c000-0000-4000-8000-000000000005")
REVIEWER_USER_ID = UUID("72b2c000-0000-4000-8000-000000000006")
REVIEWER_COLLECTION_ID = UUID("72b2c000-0000-4000-8000-000000000007")
ORDINARY_USER_ID = UUID("72b2c000-0000-4000-8000-000000000008")
ORDINARY_COLLECTION_ID = UUID("72b2c000-0000-4000-8000-000000000009")

OWNER_EMAIL = "r2b2c-owner@example.com"
REVIEWER_EMAIL = "r2b2c-reviewer@example.com"
ORDINARY_EMAIL = "r2b2c-ordinary@example.com"
PASSWORD = "bounded R2B2C browser passphrase"  # noqa: S105 - isolated synthetic account
MANUFACTURER_NAME = "R2B2C Browser Fixture Maker"
SERIES_NAME = "R2B2C Browser Fixture Series"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R2B2C_REAL_OWNER") != "1":
        raise RuntimeError("R2B.2C fixture requires SMC_R2B2C_REAL_OWNER=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R2B.2C fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R2B.2C fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R2B.2C fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _remove_fixture(database: Database) -> None:
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        item_ids = list(
            await session.scalars(
                select(CatalogueItem.id).where(CatalogueItem.manufacturer_id == MANUFACTURER_ID)
            )
        )
        media_ids = list(
            await session.scalars(
                select(CatalogueMedia.id).where(CatalogueMedia.catalogue_item_id.in_(item_ids))
            )
        )
        intent_ids = list(
            await session.scalars(
                select(CatalogueMediaQuickPublishIntent.id).where(
                    CatalogueMediaQuickPublishIntent.catalogue_item_id.in_(item_ids)
                )
            )
        )
        batch_ids = list(
            await session.scalars(
                select(CatalogueMediaBatchPublicationItem.batch_id).where(
                    CatalogueMediaBatchPublicationItem.catalogue_item_id.in_(item_ids)
                )
            )
        )
        job_keys = [
            *(f"catalogue-media-process:{media_id}" for media_id in media_ids),
            *(f"catalogue-media-expire:{media_id}" for media_id in media_ids),
            *(f"catalogue-media-quick-publish:{intent_id}" for intent_id in intent_ids),
            *(f"catalogue-media-batch-publication:{batch_id}" for batch_id in batch_ids),
        ]
        if job_keys or intent_ids:
            await session.execute(
                delete(BackgroundJob).where(
                    or_(
                        BackgroundJob.idempotency_key.in_(job_keys or ["none"]),
                        *(
                            BackgroundJob.idempotency_key.like(
                                f"catalogue-media-quick-verify:{intent_id}:%"
                            )
                            for intent_id in intent_ids
                        ),
                    )
                )
            )
        await session.execute(
            delete(CatalogueMediaQuickPublishStep).where(
                CatalogueMediaQuickPublishStep.intent_id.in_(intent_ids)
            )
        )
        await session.execute(
            delete(CatalogueMediaQuickPublishIntent).where(
                CatalogueMediaQuickPublishIntent.id.in_(intent_ids)
            )
        )
        await session.execute(
            delete(CatalogueMediaBatchPublicationItem).where(
                CatalogueMediaBatchPublicationItem.batch_id.in_(batch_ids)
            )
        )
        await session.execute(
            delete(CatalogueMediaBatchPublication).where(
                CatalogueMediaBatchPublication.id.in_(batch_ids)
            )
        )
        await session.execute(
            delete(WishlistItem).where(WishlistItem.catalogue_item_id.in_(item_ids))
        )
        revision_ids = list(
            await session.scalars(
                select(CatalogueContentRevision.id).where(
                    CatalogueContentRevision.scope_key.in_((str(MANUFACTURER_ID), str(SERIES_ID)))
                )
            )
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
        await session.execute(delete(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids)))
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id.in_(item_ids)))
        await session.execute(delete(CatalogueSeries).where(CatalogueSeries.id == SERIES_ID))
        await session.execute(
            delete(CatalogueManufacturer).where(CatalogueManufacturer.id == MANUFACTURER_ID)
        )
        await session.execute(delete(CatalogueScale).where(CatalogueScale.id == SCALE_ID))
        user_ids = (OWNER_USER_ID, REVIEWER_USER_ID, ORDINARY_USER_ID)
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    tuple(
                        token_digest(email)
                        for email in (OWNER_EMAIL, REVIEWER_EMAIL, ORDINARY_EMAIL)
                    )
                ),
            )
        )


async def _seed_fixture(database: Database) -> None:
    await _remove_fixture(database)
    now = utcnow()
    published_at = datetime.now(UTC)
    settings = Settings()
    users = (
        (OWNER_USER_ID, OWNER_COLLECTION_ID, OWNER_EMAIL, True, False, "owner"),
        (REVIEWER_USER_ID, REVIEWER_COLLECTION_ID, REVIEWER_EMAIL, False, True, "reviewer"),
        (ORDINARY_USER_ID, ORDINARY_COLLECTION_ID, ORDINARY_EMAIL, False, False, "ordinary"),
    )
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id, collection_id, email, owner, reviewer, _label in users:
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
                    is_catalogue_reviewer=reviewer,
                    is_owner_admin=owner,
                    closed_alpha_participant=True,
                    onboarding_version=1,
                    onboarding_outcome="skipped",
                    onboarding_completed_at=now,
                )
            )
        await session.flush()
        for user_id, collection_id, _email, _owner, _reviewer, label in users:
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=f"R2B2C {label} shelf",
                        slug=f"r2b2c-{label}-shelf",
                        is_default=True,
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
        session.add_all(
            [
                CatalogueManufacturer(
                    id=MANUFACTURER_ID,
                    name=MANUFACTURER_NAME,
                    normalized_name=MANUFACTURER_NAME.casefold(),
                    display_name_en=MANUFACTURER_NAME,
                    display_name_ru=MANUFACTURER_NAME,
                    editorial_state="published",
                    published_at=published_at,
                ),
                CatalogueScale(id=SCALE_ID, denominator=72245, display_name="1:72245"),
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


async def _run(command: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if command == "seed":
            await _seed_fixture(database)
            print("PASS R2B.2C Owner fixture seeded", flush=True)
        else:
            await _remove_fixture(database)
            print("PASS R2B.2C Owner fixture removed", flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("seed", "cleanup"))
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.command))


if __name__ == "__main__":
    main()
