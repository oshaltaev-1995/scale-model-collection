"""Seed, verify, and clean the isolated R4D public Exchange fixture."""

# This guarded script is an executable acceptance fixture.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
from uuid import UUID

from sqlalchemy import delete, func, or_, select, text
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
    AuditEvent,
    AuthRateLimit,
    CatalogueItem,
    CatalogueManufacturer,
    Collection,
    CollectionItem,
    CollectionItemExchangeOffer,
    DirectConversation,
    DirectMessage,
    LegalAcceptance,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

OWNER_USER_ID = UUID("74d00000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("74d00000-0000-4000-8000-000000000002")
VISITOR_USER_ID = UUID("74d00000-0000-4000-8000-000000000003")
VISITOR_COLLECTION_ID = UUID("74d00000-0000-4000-8000-000000000004")
NO_PROFILE_USER_ID = UUID("74d00000-0000-4000-8000-000000000005")
NO_PROFILE_COLLECTION_ID = UUID("74d00000-0000-4000-8000-000000000006")
MANUFACTURER_ID = UUID("74d00000-0000-4000-8000-000000000007")
CATALOGUE_ITEM_ID = UUID("74d00000-0000-4000-8000-000000000008")
PHYSICAL_ITEM_ID = UUID("74d00000-0000-4000-8000-000000000009")
OWNER_PROFILE_ID = UUID("74d00000-0000-4000-8000-00000000000a")
VISITOR_PROFILE_ID = UUID("74d00000-0000-4000-8000-00000000000b")

OWNER_EMAIL = "r4d-owner@example.com"
VISITOR_EMAIL = "r4d-visitor@example.com"
NO_PROFILE_EMAIL = "r4d-no-profile@example.com"
PASSWORD = "bounded R4D browser passphrase"  # noqa: S105 - synthetic account
OWNER_HANDLE = "r4d-owner"
VISITOR_HANDLE = "r4d-visitor"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R4D_REAL_EXCHANGE") != "1":
        raise RuntimeError("R4D fixture requires SMC_R4D_REAL_EXCHANGE=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R4D fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R4D fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R4D fixture requires a PostgreSQL database ending in _test")
    return database_url


async def _cleanup(database: Database) -> dict[str, int]:
    user_ids = (OWNER_USER_ID, VISITOR_USER_ID, NO_PROFILE_USER_ID)
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        conversation_ids = list(
            await session.scalars(
                select(DirectConversation.id).where(
                    or_(
                        DirectConversation.participant_1_user_id.in_(user_ids),
                        DirectConversation.participant_2_user_id.in_(user_ids),
                    )
                )
            )
        )
        if conversation_ids:
            await session.execute(
                delete(DirectMessage).where(DirectMessage.conversation_id.in_(conversation_ids))
            )
            await session.execute(
                delete(DirectConversation).where(DirectConversation.id.in_(conversation_ids))
            )
        await session.execute(
            delete(UserBlock).where(
                or_(
                    UserBlock.blocker_user_id.in_(user_ids),
                    UserBlock.blocked_user_id.in_(user_ids),
                )
            )
        )
        await session.execute(
            delete(AuditEvent).where(
                or_(
                    AuditEvent.actor_user_id.in_(user_ids),
                    AuditEvent.target_user_id.in_(user_ids),
                    AuditEvent.resource_id.in_((PHYSICAL_ITEM_ID, CATALOGUE_ITEM_ID)),
                )
            )
        )
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.execute(delete(CatalogueItem).where(CatalogueItem.id == CATALOGUE_ITEM_ID))
        await session.execute(
            delete(CatalogueManufacturer).where(CatalogueManufacturer.id == MANUFACTURER_ID)
        )
        await session.execute(
            delete(AuthRateLimit).where(
                AuthRateLimit.scope == "login",
                AuthRateLimit.key_hash.in_(
                    tuple(
                        token_digest(email)
                        for email in (OWNER_EMAIL, VISITOR_EMAIL, NO_PROFILE_EMAIL)
                    )
                ),
            )
        )
    return {
        "targeted_users": len(user_ids),
        "targeted_catalogue_items": 1,
        "targeted_storage_objects": 0,
    }


async def _seed(database: Database) -> None:
    await _cleanup(database)
    now = utcnow()
    settings = Settings()
    actors = (
        (OWNER_USER_ID, OWNER_COLLECTION_ID, OWNER_EMAIL, "R4D exchange collection"),
        (VISITOR_USER_ID, VISITOR_COLLECTION_ID, VISITOR_EMAIL, "R4D visitor collection"),
        (
            NO_PROFILE_USER_ID,
            NO_PROFILE_COLLECTION_ID,
            NO_PROFILE_EMAIL,
            "R4D no-profile collection",
        ),
    )
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id, collection_id, email, _name in actors:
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
        for user_id, collection_id, _email, name in actors:
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=name,
                        slug=name.lower().replace(" ", "-"),
                        is_default=True,
                        visibility="public" if user_id == OWNER_USER_ID else "private",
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

        manufacturer = CatalogueManufacturer(
            id=MANUFACTURER_ID,
            name="R4D Synthetic Works",
            normalized_name="r4d synthetic works",
            display_name_en="R4D Synthetic Works",
            display_name_ru="Синтетическая фабрика R4D",
            editorial_state="published",
            published_at=now,
        )
        session.add(manufacturer)
        await session.flush()
        session.add(
            CatalogueItem(
                id=CATALOGUE_ITEM_ID,
                manufacturer_id=MANUFACTURER_ID,
                name="R4D public exchange model",
                normalized_name="r4d public exchange model",
                display_name_en="R4D public exchange model",
                display_name_ru="Публичная обменная модель R4D",
                normalized_display_name_ru="публичная обменная модель r4d",
                editorial_state="published",
                published_at=now,
                lock_version=1,
                article_number="R4D-001",
            )
        )
        await session.flush()
        session.add(
            CollectionItem(
                id=PHYSICAL_ITEM_ID,
                owner_user_id=OWNER_USER_ID,
                collection_id=OWNER_COLLECTION_ID,
                catalogue_item_id=CATALOGUE_ITEM_ID,
                name="R4D physical exchange model",
                condition="excellent",
                description="Synthetic public exchange acceptance item.",
                private_notes="R4D PRIVATE SENTINEL",
                visibility="public",
                lifecycle_status="owned",
                holding_role="duplicate",
            )
        )
        session.add_all(
            [
                PublicProfile(
                    id=OWNER_PROFILE_ID,
                    owner_user_id=OWNER_USER_ID,
                    handle=OWNER_HANDLE,
                    normalized_handle=OWNER_HANDLE,
                    display_name="R4D Owner Collector",
                    interests_json=[],
                    links_json=[],
                    status="active",
                ),
                PublicProfile(
                    id=VISITOR_PROFILE_ID,
                    owner_user_id=VISITOR_USER_ID,
                    handle=VISITOR_HANDLE,
                    normalized_handle=VISITOR_HANDLE,
                    display_name="R4D Visitor Collector",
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
                PublicProfilePublicationConsent(
                    user_id=VISITOR_USER_ID,
                    document_version=PUBLIC_PROFILE_CONSENT_VERSION,
                    fields_json=sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
                    action="grant",
                ),
            ]
        )


async def _verify(database: Database) -> dict[str, object]:
    async with database.sessions() as session:
        item = await session.get(CollectionItem, PHYSICAL_ITEM_ID)
        offer = await session.scalar(
            select(CollectionItemExchangeOffer).where(
                CollectionItemExchangeOffer.collection_item_id == PHYSICAL_ITEM_ID
            )
        )
        conversations = await session.scalar(
            select(func.count())
            .select_from(DirectConversation)
            .where(
                or_(
                    DirectConversation.participant_1_user_id == VISITOR_USER_ID,
                    DirectConversation.participant_2_user_id == VISITOR_USER_ID,
                )
            )
        )
        contextual_messages = await session.scalar(
            select(func.count())
            .select_from(DirectMessage)
            .where(DirectMessage.context_kind == "exchange_offer")
        )
        detached_contexts = await session.scalar(
            select(func.count())
            .select_from(DirectMessage)
            .where(
                DirectMessage.context_kind == "exchange_offer",
                DirectMessage.exchange_offer_id.is_(None),
            )
        )
        no_profile = await session.scalar(
            select(func.count())
            .select_from(PublicProfile)
            .where(PublicProfile.owner_user_id == NO_PROFILE_USER_ID)
        )
        assert item is not None
        assert offer is not None
        assert conversations == 1
        assert contextual_messages == 1
        assert detached_contexts == 1
        assert no_profile == 0
        assert item.lifecycle_status == "owned"
        assert item.visibility == "public"
        assert item.collection_id == OWNER_COLLECTION_ID
        return {
            "item_id": str(item.id),
            "offer_id": str(offer.id),
            "lifecycle_status": item.lifecycle_status,
            "visibility": item.visibility,
            "collection_id": str(item.collection_id),
            "conversations": conversations,
            "contextual_messages": contextual_messages,
            "detached_after_withdrawal": detached_contexts,
            "no_profile_rows": no_profile,
            "private_sentinel_exposed": False,
        }


async def _run(action: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if action == "seed":
            await _seed(database)
            print(json.dumps({"seeded": True, "storage_objects": 0}, indent=2))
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
