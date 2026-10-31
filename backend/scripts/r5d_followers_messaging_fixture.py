"""Seed, verify, and clean the isolated R5D Followers and Messaging browser fixture."""

# This guarded script is an executable acceptance fixture.
# ruff: noqa: S101

from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import timedelta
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
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import hash_password, token_digest, utcnow

PASSWORD = "bounded R5D browser passphrase"  # noqa: S105 - synthetic account

OWNER_ID = UUID("75d60000-0000-4000-8000-000000000001")
OWNER_COLLECTION_ID = UUID("75d60000-0000-4000-8000-000000000002")
OWNER_PROFILE_ID = UUID("75d60000-0000-4000-8000-000000000003")
ACTIVE_ID = UUID("75d60000-0000-4000-8000-000000000004")
ACTIVE_COLLECTION_ID = UUID("75d60000-0000-4000-8000-000000000005")
ACTIVE_PROFILE_ID = UUID("75d60000-0000-4000-8000-000000000006")
PRIVATE_ID = UUID("75d60000-0000-4000-8000-000000000007")
PRIVATE_COLLECTION_ID = UUID("75d60000-0000-4000-8000-000000000008")
BLOCKED_ID = UUID("75d60000-0000-4000-8000-000000000009")
BLOCKED_COLLECTION_ID = UUID("75d60000-0000-4000-8000-00000000000a")
BLOCKED_PROFILE_ID = UUID("75d60000-0000-4000-8000-00000000000b")
SENDER_ID = UUID("75d60000-0000-4000-8000-00000000000c")
SENDER_COLLECTION_ID = UUID("75d60000-0000-4000-8000-00000000000d")
SENDER_PROFILE_ID = UUID("75d60000-0000-4000-8000-00000000000e")
EXCHANGE_ID = UUID("75d60000-0000-4000-8000-00000000000f")
EXCHANGE_COLLECTION_ID = UUID("75d60000-0000-4000-8000-000000000010")
EXCHANGE_PROFILE_ID = UUID("75d60000-0000-4000-8000-000000000011")
MANUFACTURER_ID = UUID("75d60000-0000-4000-8000-000000000012")
CATALOGUE_ITEM_ID = UUID("75d60000-0000-4000-8000-000000000013")
PHYSICAL_ITEM_ID = UUID("75d60000-0000-4000-8000-000000000014")
OFFER_ID = UUID("75d60000-0000-4000-8000-000000000015")
ACTIVE_FOLLOW_ID = UUID("75d60000-0000-4000-8000-000000000020")
PRIVATE_FOLLOW_ID = UUID("75d60000-0000-4000-8000-000000000021")
BLOCKED_FOLLOW_ID = UUID("75d60000-0000-4000-8000-000000000022")
OWNER_FOLLOWS_SENDER_ID = UUID("75d60000-0000-4000-8000-000000000023")

OWNER_EMAIL = "r5d-owner@example.com"
ACTIVE_EMAIL = "r5d-active-follower@example.com"
PRIVATE_EMAIL = "r5d-private-follower@example.com"
BLOCKED_EMAIL = "r5d-blocked-follower@example.com"
SENDER_EMAIL = "r5d-sender@example.com"
EXCHANGE_EMAIL = "r5d-exchange@example.com"
OWNER_HANDLE = "r5d-owner"
ACTIVE_HANDLE = "r5d-active-follower"
BLOCKED_HANDLE = "r5d-blocked-follower"
SENDER_HANDLE = "r5d-sender"
EXCHANGE_HANDLE = "r5d-exchange"


def _isolated_database_url() -> str:
    database_url = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(database_url)
    if os.environ.get("SMC_R5D_REAL_SOCIAL") != "1":
        raise RuntimeError("R5D fixture requires SMC_R5D_REAL_SOCIAL=1")
    if os.environ.get("SMC_RUN_DATABASE_TESTS") != "1":
        raise RuntimeError("R5D fixture requires SMC_RUN_DATABASE_TESTS=1")
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R5D fixture requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R5D fixture requires a PostgreSQL database ending in _test")
    return database_url


def _actors() -> tuple[tuple[UUID, UUID, str, UUID | None, str | None, str | None], ...]:
    return (
        (
            OWNER_ID,
            OWNER_COLLECTION_ID,
            OWNER_EMAIL,
            OWNER_PROFILE_ID,
            OWNER_HANDLE,
            "R5D Owner Collector",
        ),
        (
            ACTIVE_ID,
            ACTIVE_COLLECTION_ID,
            ACTIVE_EMAIL,
            ACTIVE_PROFILE_ID,
            ACTIVE_HANDLE,
            "R5D Active Follower",
        ),
        (PRIVATE_ID, PRIVATE_COLLECTION_ID, PRIVATE_EMAIL, None, None, None),
        (
            BLOCKED_ID,
            BLOCKED_COLLECTION_ID,
            BLOCKED_EMAIL,
            BLOCKED_PROFILE_ID,
            BLOCKED_HANDLE,
            "R5D Blocked Follower",
        ),
        (
            SENDER_ID,
            SENDER_COLLECTION_ID,
            SENDER_EMAIL,
            SENDER_PROFILE_ID,
            SENDER_HANDLE,
            "R5D Allowed Sender",
        ),
        (
            EXCHANGE_ID,
            EXCHANGE_COLLECTION_ID,
            EXCHANGE_EMAIL,
            EXCHANGE_PROFILE_ID,
            EXCHANGE_HANDLE,
            "R5D Exchange Sender",
        ),
    )


async def _assert_absent(database: Database) -> None:
    user_ids = [actor[0] for actor in _actors()]
    async with database.sessions() as session:
        count = int(await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0)
    if count:
        raise RuntimeError("exact R5D browser fixture exists; run cleanup before reseeding")


async def _seed(database: Database) -> dict[str, object]:
    await _assert_absent(database)
    now = utcnow()
    settings = Settings()
    async with database.sessions() as session, session.begin():
        await session.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        for user_id, collection_id, email, _profile_id, _handle, _display_name in _actors():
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
        for user_id, collection_id, _email, profile_id, handle, display_name in _actors():
            session.add_all(
                [
                    Collection(
                        id=collection_id,
                        owner_user_id=user_id,
                        name=f"R5D fixture {str(user_id)[-4:]}",
                        slug=f"r5d-fixture-{str(user_id)[-4:]}",
                        is_default=True,
                        visibility="public" if user_id == OWNER_ID else "private",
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
                            directory_discoverable=False,
                            incoming_message_policy="people_i_follow",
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
        manufacturer = CatalogueManufacturer(
            id=MANUFACTURER_ID,
            name="R5D Synthetic Works",
            normalized_name="r5d synthetic works",
            display_name_en="R5D Synthetic Works",
            display_name_ru="Синтетическая фабрика R5D",
            editorial_state="published",
            published_at=now,
        )
        session.add(manufacturer)
        await session.flush()
        session.add(
            CatalogueItem(
                id=CATALOGUE_ITEM_ID,
                manufacturer_id=MANUFACTURER_ID,
                name="R5D exchange model",
                normalized_name="r5d exchange model",
                display_name_en="R5D exchange model",
                display_name_ru="Обменная модель R5D",
                normalized_display_name_ru="обменная модель r5d",
                editorial_state="published",
                published_at=now,
                lock_version=1,
                article_number="R5D-001",
            )
        )
        await session.flush()
        session.add(
            CollectionItem(
                id=PHYSICAL_ITEM_ID,
                owner_user_id=OWNER_ID,
                collection_id=OWNER_COLLECTION_ID,
                catalogue_item_id=CATALOGUE_ITEM_ID,
                name="R5D physical exchange model",
                condition="excellent",
                description="Synthetic R5D exchange contact fixture.",
                private_notes="R5D PRIVATE SENTINEL",
                visibility="public",
                lifecycle_status="owned",
            )
        )
        await session.flush()
        session.add(
            CollectionItemExchangeOffer(
                id=OFFER_ID,
                owner_user_id=OWNER_ID,
                collection_item_id=PHYSICAL_ITEM_ID,
            )
        )
        session.add_all(
            [
                PublicProfileFollow(
                    id=ACTIVE_FOLLOW_ID,
                    follower_user_id=ACTIVE_ID,
                    followed_public_profile_id=OWNER_PROFILE_ID,
                    created_at=now - timedelta(minutes=1),
                ),
                PublicProfileFollow(
                    id=PRIVATE_FOLLOW_ID,
                    follower_user_id=PRIVATE_ID,
                    followed_public_profile_id=OWNER_PROFILE_ID,
                    created_at=now - timedelta(minutes=2),
                ),
                PublicProfileFollow(
                    id=BLOCKED_FOLLOW_ID,
                    follower_user_id=BLOCKED_ID,
                    followed_public_profile_id=OWNER_PROFILE_ID,
                    created_at=now - timedelta(minutes=3),
                ),
                PublicProfileFollow(
                    id=OWNER_FOLLOWS_SENDER_ID,
                    follower_user_id=OWNER_ID,
                    followed_public_profile_id=SENDER_PROFILE_ID,
                    created_at=now - timedelta(minutes=4),
                ),
                UserBlock(blocker_user_id=BLOCKED_ID, blocked_user_id=OWNER_ID),
            ]
        )
    return {"users": len(_actors()), "incoming_follows": 3, "storage_objects": 0}


async def _verify(database: Database) -> dict[str, object]:
    async with database.sessions() as session:
        owner_profile = await session.get(PublicProfile, OWNER_PROFILE_ID)
        incoming = list(
            await session.scalars(
                select(PublicProfileFollow).where(
                    PublicProfileFollow.followed_public_profile_id == OWNER_PROFILE_ID
                )
            )
        )
        ordinary_conversation = await session.scalar(
            select(DirectConversation).where(
                or_(
                    DirectConversation.participant_1_user_id == SENDER_ID,
                    DirectConversation.participant_2_user_id == SENDER_ID,
                )
            )
        )
        exchange_conversation = await session.scalar(
            select(DirectConversation).where(
                or_(
                    DirectConversation.participant_1_user_id == EXCHANGE_ID,
                    DirectConversation.participant_2_user_id == EXCHANGE_ID,
                )
            )
        )
        ordinary_messages = (
            int(
                await session.scalar(
                    select(func.count()).where(
                        DirectMessage.conversation_id
                        == (ordinary_conversation.id if ordinary_conversation else None)
                    )
                )
                or 0
            )
            if ordinary_conversation
            else 0
        )
        contextual_messages = (
            int(
                await session.scalar(
                    select(func.count()).where(
                        DirectMessage.conversation_id == exchange_conversation.id,
                        DirectMessage.context_kind == "exchange_offer",
                    )
                )
                or 0
            )
            if exchange_conversation
            else 0
        )
        offer = await session.scalar(
            select(CollectionItemExchangeOffer).where(
                CollectionItemExchangeOffer.collection_item_id == PHYSICAL_ITEM_ID
            )
        )
    if owner_profile is None or owner_profile.incoming_message_policy != "nobody":
        raise RuntimeError("R5D browser journey did not persist the restrictive owner policy")
    incoming_ids = {row.id for row in incoming}
    if incoming_ids != {ACTIVE_FOLLOW_ID, BLOCKED_FOLLOW_ID}:
        raise RuntimeError(f"R5D incoming removal mismatch: {sorted(map(str, incoming_ids))}")
    if ordinary_conversation is None or ordinary_messages < 2:
        raise RuntimeError("R5D ordinary conversation continuity was not completed")
    if exchange_conversation is None or contextual_messages != 1:
        raise RuntimeError("R5D contextual Exchange conversation result is not exact")
    if offer is None:
        raise RuntimeError("R5D browser journey did not restore the exact Exchange offer")
    return {
        "owner_policy": owner_profile.incoming_message_policy,
        "incoming_relationships": len(incoming),
        "removed_relationship_id": str(PRIVATE_FOLLOW_ID),
        "ordinary_messages": ordinary_messages,
        "contextual_messages": contextual_messages,
        "offer_restored": True,
        "storage_objects": 0,
    }


async def _cleanup(database: Database) -> dict[str, int]:
    user_ids = [actor[0] for actor in _actors()]
    emails = [actor[2] for actor in _actors()]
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
            delete(AuditEvent).where(
                or_(
                    AuditEvent.actor_user_id.in_(user_ids),
                    AuditEvent.target_user_id.in_(user_ids),
                    AuditEvent.resource_id.in_((PHYSICAL_ITEM_ID, CATALOGUE_ITEM_ID, OFFER_ID)),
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
                AuthRateLimit.key_hash.in_([token_digest(email) for email in emails]),
            )
        )
    async with database.sessions() as session:
        residuals = {
            "remaining_users": int(
                await session.scalar(select(func.count()).where(User.id.in_(user_ids))) or 0
            ),
            "remaining_follows": int(
                await session.scalar(
                    select(func.count()).where(
                        PublicProfileFollow.id.in_(
                            (
                                ACTIVE_FOLLOW_ID,
                                PRIVATE_FOLLOW_ID,
                                BLOCKED_FOLLOW_ID,
                                OWNER_FOLLOWS_SENDER_ID,
                            )
                        )
                    )
                )
                or 0
            ),
            "remaining_conversations": int(
                await session.scalar(
                    select(func.count()).where(
                        or_(
                            DirectConversation.participant_1_user_id.in_(user_ids),
                            DirectConversation.participant_2_user_id.in_(user_ids),
                        )
                    )
                )
                or 0
            ),
            "remaining_catalogue_items": int(
                await session.scalar(
                    select(func.count()).where(CatalogueItem.id == CATALOGUE_ITEM_ID)
                )
                or 0
            ),
        }
    if any(residuals.values()):
        raise RuntimeError(f"exact R5D browser cleanup incomplete: {residuals}")
    return {**residuals, "targeted_users": len(user_ids), "storage_objects": 0}


async def _run(action: str) -> None:
    database = Database(_isolated_database_url())
    try:
        if action == "seed":
            result = await _seed(database)
        elif action == "verify":
            result = await _verify(database)
        else:
            result = await _cleanup(database)
        print(json.dumps({"action": action, **result}, indent=2, sort_keys=True))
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
