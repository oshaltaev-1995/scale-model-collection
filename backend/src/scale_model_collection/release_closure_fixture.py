"""Synthetic-only fixture for the RELEASE-CLOSURE-1 restore reconciliation drill."""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select

from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    CollectionItemExchangeOffer,
    DirectConversation,
    DirectMessage,
    InterestTerm,
    Media,
    Post,
    PostComment,
    PostImpression,
    PostReaction,
    PostViewerPreference,
    PublicProfile,
    SavedPost,
    User,
    UserInterestSignal,
)
from scale_model_collection.storage import StorageNotFound, build_object_storage

OBJECT_BODY = b"release-closure-private-synthetic-object-v1\n"
SYNTHETIC_PASSWORD_HASH = "synthetic-not-a-login-secret"  # noqa: S105 - isolated drill only


async def seed() -> dict[str, object]:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    storage = build_object_storage(settings)
    target_id = uuid4()
    survivor_id = uuid4()
    target_collection = uuid4()
    survivor_collection = uuid4()
    target_profile = uuid4()
    survivor_profile = uuid4()
    target_post = uuid4()
    survivor_post = uuid4()
    item_id = uuid4()
    media_id = uuid4()
    object_key = f"originals/{target_id}/{media_id}/original"
    now = datetime.now(UTC)
    first, second = sorted((target_id, survivor_id))
    try:
        async with database.sessions.begin() as session:
            session.add_all(
                [
                    User(
                        id=target_id,
                        default_collection_id=target_collection,
                        email=f"release-closure-{target_id}@example.invalid",
                        password_hash=SYNTHETIC_PASSWORD_HASH,
                        email_verified_at=now,
                        status="active",
                    ),
                    User(
                        id=survivor_id,
                        default_collection_id=survivor_collection,
                        email=f"release-closure-{survivor_id}@example.invalid",
                        password_hash=SYNTHETIC_PASSWORD_HASH,
                        email_verified_at=now,
                        status="active",
                    ),
                ]
            )
            await session.flush()
            session.add_all(
                [
                    Collection(
                        id=target_collection,
                        owner_user_id=target_id,
                        name="Synthetic erased collection",
                        slug="synthetic-erased-collection",
                        is_default=True,
                        visibility="private",
                    ),
                    Collection(
                        id=survivor_collection,
                        owner_user_id=survivor_id,
                        name="Synthetic survivor collection",
                        slug="synthetic-survivor-collection",
                        is_default=True,
                        visibility="private",
                    ),
                    PublicProfile(
                        id=target_profile,
                        owner_user_id=target_id,
                        handle=f"erased-{target_id.hex[:12]}",
                        normalized_handle=f"erased-{target_id.hex[:12]}",
                        display_name="Synthetic erased collector",
                        interests_json=[],
                        links_json=[],
                        status="active",
                    ),
                    PublicProfile(
                        id=survivor_profile,
                        owner_user_id=survivor_id,
                        handle=f"survivor-{survivor_id.hex[:12]}",
                        normalized_handle=f"survivor-{survivor_id.hex[:12]}",
                        display_name="Synthetic survivor collector",
                        interests_json=[],
                        links_json=[],
                        status="active",
                    ),
                ]
            )
            await session.flush()
            item = CollectionItem(
                id=item_id,
                owner_user_id=target_id,
                collection_id=target_collection,
                name="Synthetic private physical item",
                lifecycle_status="owned",
                holding_role="collection",
                visibility="public",
                condition="good",
                private_notes="synthetic private evidence",
            )
            session.add(item)
            session.add_all(
                [
                    CollectionItemExchangeOffer(
                        owner_user_id=target_id,
                        collection_item_id=item_id,
                    ),
                    Media(
                        id=media_id,
                        owner_user_id=target_id,
                        collection_item_id=item_id,
                        quarantine_storage_key=f"quarantine/{target_id}/{media_id}/upload",
                        original_storage_key=object_key,
                        original_filename="synthetic.png",
                        declared_media_type="image/png",
                        detected_media_type="image/png",
                        byte_size=len(OBJECT_BODY),
                        width=1,
                        height=1,
                        processing_status="ready",
                        sort_order=0,
                        is_primary=True,
                        upload_expires_at=now + timedelta(hours=24),
                    ),
                    Post(
                        id=target_post,
                        author_user_id=target_id,
                        author_public_profile_id=target_profile,
                        body="Synthetic authored Community content",
                        audience="public",
                    ),
                    Post(
                        id=survivor_post,
                        author_user_id=survivor_id,
                        author_public_profile_id=survivor_profile,
                        body="Synthetic survivor Community content",
                        audience="public",
                    ),
                ]
            )
            await session.flush()
            term = await session.scalar(
                select(InterestTerm).where(
                    InterestTerm.namespace == "scale-model",
                    InterestTerm.kind == "scale",
                    InterestTerm.stable_key == "1:43",
                )
            )
            if term is None:
                term = InterestTerm(
                    namespace="scale-model",
                    kind="scale",
                    stable_key="1:43",
                )
                session.add(term)
                await session.flush()
            session.add_all(
                [
                    PostComment(
                        post_id=survivor_post,
                        author_user_id=target_id,
                        author_public_profile_id=target_profile,
                        body="Synthetic erased comment",
                    ),
                    PostReaction(post_id=survivor_post, user_id=target_id),
                    SavedPost(post_id=survivor_post, user_id=target_id),
                    UserInterestSignal(
                        user_id=target_id,
                        term_id=term.id,
                        source_kind="collection",
                        evidence_count=1,
                        strength=Decimal("1.000"),
                        profile_version=1,
                    ),
                    PostImpression(
                        viewer_user_id=target_id,
                        post_id=survivor_post,
                        delivery_id=uuid4(),
                        feed_source="for_you",
                        ranking_version="for-you-v1",
                        delivered_position=1,
                    ),
                    PostViewerPreference(
                        viewer_user_id=target_id,
                        post_id=survivor_post,
                        kind="not_interested",
                    ),
                ]
            )
            conversation = DirectConversation(
                participant_1_user_id=first,
                participant_2_user_id=second,
                last_sequence=1,
                last_message_at=now,
                participant_1_last_read_sequence=0,
                participant_2_last_read_sequence=0,
                participant_1_last_incoming_sequence=0 if first == target_id else 1,
                participant_2_last_incoming_sequence=0 if second == target_id else 1,
            )
            session.add(conversation)
            await session.flush()
            session.add(
                DirectMessage(
                    conversation_id=conversation.id,
                    sequence_no=1,
                    sender_slot=1 if first == target_id else 2,
                    client_message_id=uuid4(),
                    body="Synthetic retained conversation body",
                )
            )
        await storage.put(key=object_key, body=OBJECT_BODY, content_type="image/png")
        return {
            "status": "seeded",
            "target_user_id": str(target_id),
            "survivor_user_id": str(survivor_id),
            "private_object_key": object_key,
            "private_object_bytes": len(OBJECT_BODY),
        }
    finally:
        await database.dispose()


async def restore_object(*, target_user_id: UUID, object_key: str) -> dict[str, object]:
    if str(target_user_id) not in object_key or not object_key.startswith("originals/"):
        raise ValueError("synthetic restore object key is not target-scoped")
    settings = get_settings()
    storage = build_object_storage(settings)
    await storage.put(key=object_key, body=OBJECT_BODY, content_type="image/png")
    return {"status": "object-restored", "object_bytes": len(OBJECT_BODY)}


async def verify_erased(
    *, target_user_id: UUID, survivor_user_id: UUID, object_key: str
) -> dict[str, object]:
    settings = get_settings()
    database = Database(settings.database_url.get_secret_value())
    storage = build_object_storage(settings)
    try:
        async with database.sessions() as session:
            target = await session.get(User, target_user_id)
            survivor = await session.get(User, survivor_user_id)
            owned_items = int(
                await session.scalar(
                    select(func.count())
                    .select_from(CollectionItem)
                    .where(CollectionItem.owner_user_id == target_user_id)
                )
                or 0
            )
            offers = int(
                await session.scalar(
                    select(func.count())
                    .select_from(CollectionItemExchangeOffer)
                    .where(CollectionItemExchangeOffer.owner_user_id == target_user_id)
                )
                or 0
            )
            live_authored = int(
                await session.scalar(
                    select(func.count())
                    .select_from(Post)
                    .where(Post.author_user_id == target_user_id)
                )
                or 0
            )
            live_comments = int(
                await session.scalar(
                    select(func.count())
                    .select_from(PostComment)
                    .where(PostComment.author_user_id == target_user_id)
                )
                or 0
            )
            live_conversation_slots = int(
                await session.scalar(
                    select(func.count())
                    .select_from(DirectConversation)
                    .where(
                        or_(
                            DirectConversation.participant_1_user_id == target_user_id,
                            DirectConversation.participant_2_user_id == target_user_id,
                        )
                    )
                )
                or 0
            )
            retained_message_count = int(
                await session.scalar(select(func.count()).select_from(DirectMessage)) or 0
            )
        try:
            await storage.head(key=object_key)
        except StorageNotFound:
            object_absent = True
        else:
            object_absent = False
        if not (
            target is None
            and survivor is not None
            and owned_items == 0
            and offers == 0
            and live_authored == 0
            and live_comments == 0
            and live_conversation_slots == 0
            and retained_message_count == 1
            and object_absent
        ):
            raise RuntimeError("synthetic erasure privacy invariants failed")
        return {
            "status": "verified",
            "target_absent": True,
            "survivor_present": True,
            "private_object_absent": True,
            "retained_message_count": retained_message_count,
        }
    finally:
        await database.dispose()


async def _run(arguments: argparse.Namespace) -> dict[str, object]:
    if arguments.command == "seed":
        return await seed()
    if arguments.command == "restore-object":
        return await restore_object(
            target_user_id=UUID(arguments.target_user_id), object_key=arguments.object_key
        )
    return await verify_erased(
        target_user_id=UUID(arguments.target_user_id),
        survivor_user_id=UUID(arguments.survivor_user_id),
        object_key=arguments.object_key,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("seed")
    restore = subcommands.add_parser("restore-object")
    restore.add_argument("--target-user-id", required=True)
    restore.add_argument("--object-key", required=True)
    verify = subcommands.add_parser("verify-erased")
    verify.add_argument("--target-user-id", required=True)
    verify.add_argument("--survivor-user-id", required=True)
    verify.add_argument("--object-key", required=True)
    try:
        print(json.dumps(asyncio.run(_run(parser.parse_args())), sort_keys=True))
        return 0
    except (RuntimeError, ValueError) as exc:
        print(f"release-closure fixture failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
