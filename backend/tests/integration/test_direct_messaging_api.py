"""M3 participant-scoped direct-messaging HTTP and security coverage."""

import asyncio
import json
import zipfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_feed import _logout
from tests.integration.test_public_collection_views import MemoryStorage
from tests.integration.test_public_exchange import _catalogue, _item
from tests.integration.test_saved_content import _login

from scale_model_collection.account_erasure import permanently_erase_account
from scale_model_collection.api import direct_messaging as direct_messaging_api
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.direct_message_reports import (
    purge_due_direct_message_report_evidence,
)
from scale_model_collection.messaging import append_message
from scale_model_collection.models import (
    CollectionItem,
    CollectionItemExchangeOffer,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
    DirectMessageReportResolution,
    ExportJob,
    ExportStatus,
    InterestTerm,
    LifecycleStatus,
    PublicProfile,
    PublicProfileFollow,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserBlock,
    UserInterestSignal,
)
from scale_model_collection.portable_export import generate_export
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"


async def _register_profile(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
    moderator: bool = False,
    incoming_message_policy: str = "any_active_profile",
) -> tuple[dict[str, str], UUID]:
    headers = await _register_verify_login(client, database, settings, email=email)
    response = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": handle,
            "display_name": f"Display {handle}",
            "bio": "PRIVATE BIO",
            "location": "PRIVATE LOCATION",
            "interests": ["PRIVATE INTEREST"],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "bio", "location", "interests"],
            },
        },
    )
    assert response.status_code == 201, response.text
    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_site_admin = moderator
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == user.id)
        )
        assert profile is not None
        profile.incoming_message_policy = incoming_message_policy
        return headers, user.id


async def _follow_sender(database: Database, recipient: UUID, sender: UUID) -> None:
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile.id).where(PublicProfile.owner_user_id == sender)
        )
        assert profile is not None
        session.add(
            PublicProfileFollow(follower_user_id=recipient, followed_public_profile_id=profile)
        )


async def _two_users(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    prefix: str,
) -> tuple[UUID, UUID, dict[str, str]]:
    first_headers, first_id = await _register_profile(
        client,
        database,
        settings,
        email=f"{prefix}-first@example.com",
        handle=f"{prefix}-first",
    )
    await _logout(client, first_headers)
    second_headers, second_id = await _register_profile(
        client,
        database,
        settings,
        email=f"{prefix}-second@example.com",
        handle=f"{prefix}-second",
    )
    return first_id, second_id, second_headers


async def _start(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    target_handle: str,
    body: str,
    client_message_id: UUID | None = None,
):
    return await client.post(
        "/api/v1/direct-conversations",
        headers=headers,
        json={
            "target_handle": target_handle,
            "body": body,
            "client_message_id": str(client_message_id or uuid4()),
        },
    )


@pytest.mark.integration
async def test_existing_conversation_can_be_resolved_without_sending_or_creating(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, _second_id, second_headers = await _two_users(
        client, database, settings, prefix="lookup"
    )
    empty = await client.get("/api/v1/direct-conversations/by-participant/lookup-first")
    assert empty.status_code == 200
    assert empty.json() == {
        "conversation": None,
        "new_conversation_available": True,
        "reason": "available",
    }

    started = await _start(
        client,
        second_headers,
        target_handle="lookup-first",
        body="First and only message",
    )
    assert started.status_code == 201, started.text
    conversation_id = started.json()["conversation"]["id"]

    found = await client.get("/api/v1/direct-conversations/by-participant/LOOKUP-FIRST")
    assert found.status_code == 200, found.text
    assert found.json()["conversation"]["id"] == conversation_id
    assert found.json()["reason"] == "existing"
    assert found.json()["new_conversation_available"] is False
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 1
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 1


@pytest.mark.integration
async def test_new_ordinary_conversation_uses_recipient_follow_direction_and_existing_history(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    recipient_headers, recipient_id = await _register_profile(
        client,
        database,
        settings,
        email="r5d-recipient@example.com",
        handle="r5d-recipient",
        incoming_message_policy="people_i_follow",
    )
    await _logout(client, recipient_headers)
    sender_headers, _sender_id = await _register_profile(
        client,
        database,
        settings,
        email="r5d-sender@example.com",
        handle="r5d-sender",
    )

    denied_preflight = await client.get("/api/v1/direct-conversations/by-participant/r5d-recipient")
    assert denied_preflight.json() == {
        "conversation": None,
        "new_conversation_available": False,
        "reason": "unavailable",
    }
    denied = await _start(
        client,
        sender_headers,
        target_handle="r5d-recipient",
        body="The recipient does not follow this sender yet.",
    )
    assert denied.status_code == 409
    assert denied.json()["detail"]["code"] == "MESSAGING_UNAVAILABLE"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0

    # The opposite direction is deliberately insufficient.
    assert (
        await client.post(
            "/api/v1/follows/profiles/r5d-recipient",
            headers=sender_headers,
            json={},
        )
    ).status_code == 200
    assert (
        await _start(
            client,
            sender_headers,
            target_handle="r5d-recipient",
            body="Wrong Follow direction remains denied.",
        )
    ).status_code == 409

    await _logout(client, sender_headers)
    recipient_headers = await _login(client, email="r5d-recipient@example.com")
    assert (
        await client.post(
            "/api/v1/follows/profiles/r5d-sender",
            headers=recipient_headers,
            json={},
        )
    ).status_code == 200
    await _logout(client, recipient_headers)
    sender_headers = await _login(client, email="r5d-sender@example.com")

    allowed_preflight = await client.get(
        "/api/v1/direct-conversations/by-participant/r5d-recipient"
    )
    assert allowed_preflight.json()["new_conversation_available"] is True

    # Preflight is advisory: losing the exact recipient -> sender Follow before Send
    # must fail atomically instead of falling back to the opposite Follow direction.
    await _logout(client, sender_headers)
    recipient_headers = await _login(client, email="r5d-recipient@example.com")
    assert (
        await client.request(
            "DELETE",
            "/api/v1/follows/profiles/r5d-sender",
            headers=recipient_headers,
            json={},
        )
    ).status_code == 200
    await _logout(client, recipient_headers)
    sender_headers = await _login(client, email="r5d-sender@example.com")
    stale_follow = await _start(
        client,
        sender_headers,
        target_handle="r5d-recipient",
        body="A stale Follow preflight cannot authorize Send.",
    )
    assert stale_follow.status_code == 409
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0

    await _logout(client, sender_headers)
    recipient_headers = await _login(client, email="r5d-recipient@example.com")
    assert (
        await client.post(
            "/api/v1/follows/profiles/r5d-sender",
            headers=recipient_headers,
            json={},
        )
    ).status_code == 200
    await _logout(client, recipient_headers)
    sender_headers = await _login(client, email="r5d-sender@example.com")
    assert (await client.get("/api/v1/direct-conversations/by-participant/r5d-recipient")).json()[
        "new_conversation_available"
    ] is True

    # The recipient policy is rechecked under its row lock immediately before commit.
    async with database.sessions.begin() as session:
        recipient_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == recipient_id)
        )
        assert recipient_profile is not None
        recipient_profile.incoming_message_policy = "nobody"
    stale_policy = await _start(
        client,
        sender_headers,
        target_handle="r5d-recipient",
        body="A stale policy preflight cannot authorize Send.",
    )
    assert stale_policy.status_code == 409
    async with database.sessions.begin() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0
        recipient_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == recipient_id)
        )
        assert recipient_profile is not None
        recipient_profile.incoming_message_policy = "people_i_follow"

    created = await _start(
        client,
        sender_headers,
        target_handle="r5d-recipient",
        body="Recipient follows sender, so this is allowed.",
    )
    assert created.status_code == 201, created.text
    conversation_id = created.json()["conversation"]["id"]

    # Preference changes do not retroactively close an established conversation.
    async with database.sessions.begin() as session:
        recipient_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == recipient_id)
        )
        assert recipient_profile is not None
        recipient_profile.incoming_message_policy = "nobody"
    lookup = await client.get("/api/v1/direct-conversations/by-participant/r5d-recipient")
    assert lookup.json()["conversation"]["id"] == conversation_id
    assert lookup.json()["reason"] == "existing"
    continued = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=sender_headers,
        json={"body": "Existing history continues.", "client_message_id": str(uuid4())},
    )
    assert continued.status_code == 200, continued.text


@pytest.mark.integration
async def test_new_conversation_rechecks_committed_recipient_policy_after_initial_profile_read(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    recipient_headers, _recipient_id = await _register_profile(
        client,
        database,
        settings,
        email="policy-fresh-recipient@example.com",
        handle="policy-fresh-recipient",
        incoming_message_policy="any_active_profile",
    )
    await _logout(client, recipient_headers)
    sender_headers, sender_id = await _register_profile(
        client,
        database,
        settings,
        email="policy-fresh-sender@example.com",
        handle="policy-fresh-sender",
    )

    initial_profiles_read = asyncio.Event()
    resume_send = asyncio.Event()
    original = direct_messaging_api._require_send_profiles

    async def controlled_profiles(
        session: AsyncSession,
        *,
        first_user_id: UUID,
        second_user_id: UUID,
        lock: bool,
    ) -> dict[UUID, PublicProfile]:
        profiles = await original(
            session,
            first_user_id=first_user_id,
            second_user_id=second_user_id,
            lock=lock,
        )
        task = asyncio.current_task()
        if not lock and task is not None and task.get_name() == "policy-fresh-send":
            initial_profiles_read.set()
            await asyncio.wait_for(resume_send.wait(), timeout=5)
        return profiles

    monkeypatch.setattr(direct_messaging_api, "_require_send_profiles", controlled_profiles)
    app = client._transport.app  # type: ignore[attr-defined]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as owner:
        owner_headers = await _login(owner, email="policy-fresh-recipient@example.com")
        send_task = asyncio.create_task(
            _start(
                client,
                sender_headers,
                target_handle="policy-fresh-recipient",
                body="Must observe the committed restrictive policy.",
            ),
            name="policy-fresh-send",
        )
        await asyncio.wait_for(initial_profiles_read.wait(), timeout=5)
        current = await owner.get("/api/v1/public-profile")
        assert current.status_code == 200, current.text
        restricted = await owner.patch(
            "/api/v1/public-profile",
            headers=owner_headers,
            json={
                "expected_updated_at": current.json()["updated_at"],
                "incoming_message_policy": "nobody",
            },
        )
        assert restricted.status_code == 200, restricted.text
        resume_send.set()
        denied = await asyncio.wait_for(send_task, timeout=10)

    assert denied.status_code == 409, denied.text
    assert denied.json()["detail"]["code"] == "MESSAGING_UNAVAILABLE"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(CommunityAbuseEvent.user_id == sender_id)
            )
            == 0
        )


@pytest.mark.integration
async def test_new_conversation_never_combines_stale_policy_with_new_follow_edge(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    recipient_headers, _recipient_id = await _register_profile(
        client,
        database,
        settings,
        email="mixed-state-recipient@example.com",
        handle="mixed-state-recipient",
        incoming_message_policy="people_i_follow",
    )
    await _logout(client, recipient_headers)
    sender_headers, sender_id = await _register_profile(
        client,
        database,
        settings,
        email="mixed-state-sender@example.com",
        handle="mixed-state-sender",
    )

    preflight = await client.get(
        "/api/v1/direct-conversations/by-participant/mixed-state-recipient"
    )
    assert preflight.json()["new_conversation_available"] is False

    initial_profiles_read = asyncio.Event()
    resume_send = asyncio.Event()
    original = direct_messaging_api._require_send_profiles

    async def controlled_profiles(
        session: AsyncSession,
        *,
        first_user_id: UUID,
        second_user_id: UUID,
        lock: bool,
    ) -> dict[UUID, PublicProfile]:
        profiles = await original(
            session,
            first_user_id=first_user_id,
            second_user_id=second_user_id,
            lock=lock,
        )
        task = asyncio.current_task()
        if not lock and task is not None and task.get_name() == "mixed-state-send":
            initial_profiles_read.set()
            await asyncio.wait_for(resume_send.wait(), timeout=5)
        return profiles

    monkeypatch.setattr(direct_messaging_api, "_require_send_profiles", controlled_profiles)
    app = client._transport.app  # type: ignore[attr-defined]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as owner:
        owner_headers = await _login(owner, email="mixed-state-recipient@example.com")
        send_task = asyncio.create_task(
            _start(
                client,
                sender_headers,
                target_handle="mixed-state-recipient",
                body="Old policy plus a new Follow must not authorize contact.",
            ),
            name="mixed-state-send",
        )
        await asyncio.wait_for(initial_profiles_read.wait(), timeout=5)
        current = await owner.get("/api/v1/public-profile")
        assert current.status_code == 200, current.text
        restricted = await owner.patch(
            "/api/v1/public-profile",
            headers=owner_headers,
            json={
                "expected_updated_at": current.json()["updated_at"],
                "incoming_message_policy": "nobody",
            },
        )
        assert restricted.status_code == 200, restricted.text
        followed = await owner.post(
            "/api/v1/follows/profiles/mixed-state-sender",
            headers=owner_headers,
            json={},
        )
        assert followed.status_code == 200, followed.text
        resume_send.set()
        denied = await asyncio.wait_for(send_task, timeout=10)

    assert denied.status_code == 409, denied.text
    assert denied.json()["detail"]["code"] == "MESSAGING_UNAVAILABLE"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(CommunityAbuseEvent.user_id == sender_id)
            )
            == 0
        )


@pytest.mark.integration
async def test_preflight_explains_only_the_viewers_missing_public_profile(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, _target_id = await _register_profile(
        client,
        database,
        settings,
        email="r5d-preflight-target@example.com",
        handle="r5d-preflight-target",
    )
    await _logout(client, target_headers)
    no_profile_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="r5d-no-profile@example.com",
    )
    preflight = await client.get("/api/v1/direct-conversations/by-participant/r5d-preflight-target")
    assert preflight.status_code == 403
    assert preflight.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    rejected = await _start(
        client,
        no_profile_headers,
        target_handle="r5d-preflight-target",
        body="No public identity must still fail server-side.",
    )
    assert rejected.status_code == 403
    assert rejected.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"


@pytest.mark.integration
async def test_c1_permanent_erasure_preserves_history_and_minimizes_identity(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_views_context
    owner_headers, owner_id = await _register_profile(
        client,
        database,
        settings,
        email="c1-erased-owner@example.com",
        handle="c1-erased-owner",
    )
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        collection_id = owner.default_collection_id
    catalogue_id = await _catalogue(database, "C1 erased reference")
    _item_id, offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="C1 erased physical item",
    )
    assert offer_id is not None
    await _logout(client, owner_headers)

    sender_headers, sender_id = await _register_profile(
        client,
        database,
        settings,
        email="c1-survivor@example.com",
        handle="c1-survivor",
    )
    sent = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json={
            "target_handle": "c1-erased-owner",
            "body": "Retained participant-visible history",
            "client_message_id": str(uuid4()),
            "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
        },
    )
    assert sent.status_code == 201, sent.text
    conversation_id = sent.json()["conversation"]["id"]
    message_id = sent.json()["message"]["id"]
    await _logout(client, sender_headers)

    owner_headers = await _login(client, email="c1-erased-owner@example.com")
    reported = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=owner_headers,
        json={"reason": "spam", "details": "Reporter detail retained by policy"},
    )
    assert reported.status_code == 201, reported.text
    blocked = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=owner_headers,
        json={},
    )
    assert blocked.status_code == 200
    await _logout(client, owner_headers)

    storage.objects[f"exports/{owner_id}/private.zip"] = b"private"
    async with database.sessions.begin() as session:
        session.add(
            ExportJob(
                owner_user_id=owner_id,
                scope="all",
                output_kind="account_data",
                locale="en",
                status=ExportStatus.READY,
                storage_key=f"exports/{owner_id}/private.zip",
                byte_size=7,
                sha256=b"x" * 32,
                expires_at=utcnow() + timedelta(hours=1),
            )
        )

    erased = await permanently_erase_account(
        database.sessions,
        storage,
        settings,
        user_id=owner_id,
        confirmation=f"ERASE:{owner_id}",
        operator_label="c1-test",
        reason="Owner-confirmed permanent erasure test",
    )
    assert erased.conversations_redacted == 1
    assert erased.exchange_offers_deleted == 1
    assert erased.blocks_deleted == 1
    assert erased.private_objects_deleted == 1
    assert f"exports/{owner_id}/private.zip" not in storage.objects
    repeated = await permanently_erase_account(
        database.sessions,
        storage,
        settings,
        user_id=owner_id,
        confirmation=f"ERASE:{owner_id}",
        operator_label="c1-test",
        reason="Idempotent retry",
    )
    assert repeated.already_erased is True

    sender_headers = await _login(client, email="c1-survivor@example.com")
    conversation = await client.get(
        f"/api/v1/direct-conversations/{conversation_id}", headers=sender_headers
    )
    assert conversation.status_code == 200
    assert conversation.json()["other_participant"] == {
        "state": "deleted",
        "handle": None,
        "display_name": None,
        "label_code": "DELETED_COLLECTOR",
    }
    assert conversation.json()["send_available"] is False
    history = await client.get(
        f"/api/v1/direct-conversations/{conversation_id}/messages", headers=sender_headers
    )
    assert history.status_code == 200
    exported_message = history.json()["messages"][0]
    assert exported_message["body"] == "Retained participant-visible history"
    assert exported_message["context"] == {
        "kind": "exchange_offer",
        "state": "unavailable",
    }
    assert "C1 erased physical item" not in history.text

    async with database.sessions() as session:
        assert await session.get(User, owner_id) is None
        assert await session.get(CollectionItemExchangeOffer, offer_id) is None
        assert (
            await session.scalar(
                select(UserBlock).where(
                    or_(
                        UserBlock.blocker_user_id == owner_id,
                        UserBlock.blocked_user_id == owner_id,
                    )
                )
            )
            is None
        )
        report = await session.scalar(select(DirectMessageReport))
        assert report is not None
        assert report.reporter_user_id is None
        assert report.evidence_message_body == "Retained participant-visible history"
        assert report.evidence_sender_handle == "c1-survivor"

    await _logout(client, sender_headers)
    erased_sender = await permanently_erase_account(
        database.sessions,
        storage,
        settings,
        user_id=sender_id,
        confirmation=f"ERASE:{sender_id}",
        operator_label="c1-test",
        reason="Second participant erasure test",
    )
    assert erased_sender.conversations_redacted == 1
    async with database.sessions() as session:
        conversation_row = await session.get(DirectConversation, UUID(conversation_id))
        assert conversation_row is not None
        assert conversation_row.participant_1_user_id is None
        assert conversation_row.participant_2_user_id is None
        report = await session.scalar(select(DirectMessageReport))
        assert report is not None
        assert report.evidence_sender_handle is None
        assert report.evidence_sender_display_name is None
        assert report.evidence_message_body == "Retained participant-visible history"


@pytest.mark.integration
async def test_c1_account_data_export_is_private_bounded_and_context_safe(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_views_context
    owner_headers, owner_id = await _register_profile(
        client,
        database,
        settings,
        email="c1-export-owner@example.com",
        handle="c1-export-owner",
    )
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        collection_id = owner.default_collection_id
    async with database.sessions.begin() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        owner.account_name = "Private account name"
    catalogue_id = await _catalogue(database, "C1 export reference")
    item_id, offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="C1 stale private item name",
    )
    assert offer_id is not None
    await _logout(client, owner_headers)

    sender_headers, _sender_id = await _register_profile(
        client,
        database,
        settings,
        email="c1-export-other@example.com",
        handle="c1-export-other",
    )
    started = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json={
            "target_handle": "c1-export-owner",
            "body": "Incoming contextual body <script>inert()</script>",
            "client_message_id": str(uuid4()),
            "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
        },
    )
    assert started.status_code == 201, started.text
    conversation_id = started.json()["conversation"]["id"]
    incoming_message_id = started.json()["message"]["id"]
    await _logout(client, sender_headers)

    owner_headers = await _login(client, email="c1-export-owner@example.com")
    reply = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=owner_headers,
        json={"body": "Generic owner reply", "client_message_id": str(uuid4())},
    )
    assert reply.status_code == 200
    reported = await client.post(
        f"/api/v1/direct-messages/{incoming_message_id}/reports",
        headers=owner_headers,
        json={"reason": "other", "details": "My submitted report details"},
    )
    assert reported.status_code == 201
    assert (
        await client.put(
            f"/api/v1/direct-conversations/{conversation_id}/block-other",
            headers=owner_headers,
            json={},
        )
    ).status_code == 200

    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.visibility = ResourceVisibility.PRIVATE
        term = await session.scalar(
            select(InterestTerm).where(
                InterestTerm.namespace == "scale-model",
                InterestTerm.kind == "scale",
                InterestTerm.stable_key == "1:43",
            )
        )
        if term is None:
            term = InterestTerm(namespace="scale-model", kind="scale", stable_key="1:43")
            session.add(term)
            await session.flush()
        session.add(
            UserInterestSignal(
                user_id=owner_id,
                term_id=term.id,
                source_kind="collection",
                evidence_count=2,
                strength=Decimal("7.500"),
                profile_version=1,
            )
        )
        report = await session.scalar(
            select(DirectMessageReport).where(DirectMessageReport.reporter_user_id == owner_id)
        )
        assert report is not None
        session.add(
            DirectMessageReportResolution(
                direct_message_report_id=report.id,
                moderator_user_id=None,
                outcome="no_action",
                note="SECRET MODERATOR NOTE MUST NOT EXPORT",
            )
        )

    created = await client.post(
        "/api/v1/exports",
        headers=owner_headers,
        json={
            "scope": "all",
            "collection_id": None,
            "output_kind": "account_data",
            "locale": "en",
        },
    )
    assert created.status_code == 201, created.text
    export_id = UUID(created.json()["id"])
    outcome = await generate_export(
        database.sessions,
        storage,
        settings,
        export_id=export_id,
        owner_user_id=owner_id,
    )
    assert outcome == "export-created"
    async with database.sessions() as session:
        job = await session.get(ExportJob, export_id)
        assert job is not None and job.storage_key is not None
        archive_bytes = storage.objects[job.storage_key]
        assert job.manifest_json["format"] == "account-data-export"
        assert job.manifest_json["version"] == "1.4"
    with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
        payload = json.loads(archive.read("account-data.json"))
        assert set(archive.namelist()) == {"manifest.json", "account-data.json"}
    assert payload["format"] == "account-data-export"
    assert payload["version"] == "1.4"
    assert payload["account_profile"]["account_name"] == "Private account name"
    assert payload["account_profile"]["email"] == "c1-export-owner@example.com"
    assert "password_hash" not in payload["account_profile"]
    assert len(payload["conversations"]) == 1
    exported_messages = payload["conversations"][0]["messages"]
    assert [message["sender"] for message in exported_messages] == ["other", "self"]
    assert exported_messages[0]["body"] == "Incoming contextual body <script>inert()</script>"
    assert exported_messages[0]["context"] == {
        "kind": "exchange_offer",
        "state": "unavailable",
    }
    assert len(payload["outgoing_blocks"]) == 1
    assert payload["community"]["recommendation_profile"] == [
        {
            "term": {"namespace": "scale-model", "kind": "scale", "stable_key": "1:43"},
            "source": "collection",
            "evidence_count": 2,
            "profile_version": 1,
        }
    ]
    assert "strength" not in payload["community"]["recommendation_profile"][0]
    assert payload["submitted_direct_message_reports"] == [
        {
            "id": payload["submitted_direct_message_reports"][0]["id"],
            "created_at": payload["submitted_direct_message_reports"][0]["created_at"],
            "reason": "other",
            "submitted_details": "My submitted report details",
            "reported_message_id": incoming_message_id,
            "outcome": "no_action",
            "resolved_at": payload["submitted_direct_message_reports"][0]["resolved_at"],
        }
    ]
    serialized = json.dumps(payload)
    assert "C1 stale private item name" not in serialized
    assert str(offer_id) not in serialized
    assert "SECRET MODERATOR NOTE MUST NOT EXPORT" not in serialized
    assert "evidence_message_body" not in serialized

    await _logout(client, owner_headers)
    foreign_headers = await _login(client, email="c1-export-other@example.com")
    forbidden = await client.post(
        f"/api/v1/exports/{export_id}/download-grant",
        headers=foreign_headers,
        json={},
    )
    assert forbidden.status_code == 404


@pytest.mark.integration
async def test_contextual_exchange_message_is_authorized_live_retry_safe_and_set_wise(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, owner_id = await _register_profile(
        client,
        database,
        settings,
        email="i1-owner@example.com",
        handle="i1-owner",
        incoming_message_policy="nobody",
    )
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        collection_id = owner.default_collection_id
    catalogue_id = await _catalogue(database, "I1 public reference")
    item_id, offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="I1 physical item",
    )
    assert offer_id is not None
    await _logout(client, owner_headers)

    third_headers, third_id = await _register_profile(
        client,
        database,
        settings,
        email="i1-third@example.com",
        handle="i1-third",
    )
    async with database.sessions() as session:
        third = await session.get(User, third_id)
        assert third is not None
        third_collection_id = third.default_collection_id
    third_item_id, third_offer_id = await _item(
        database,
        owner_id=third_id,
        collection_id=third_collection_id,
        catalogue_item_id=catalogue_id,
        name="Third party item",
    )
    assert third_item_id and third_offer_id is not None
    await _logout(client, third_headers)

    sender_headers, sender_id = await _register_profile(
        client,
        database,
        settings,
        email="i1-sender@example.com",
        handle="i1-sender",
    )
    await _follow_sender(database, owner_id, sender_id)
    client_message_id = uuid4()
    request_body = {
        "target_handle": "i1-owner",
        "body": "Could we discuss this model?",
        "client_message_id": str(client_message_id),
        "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
    }
    mismatched_start = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json={
            **request_body,
            "target_handle": "i1-third",
            "client_message_id": str(uuid4()),
        },
    )
    assert mismatched_start.status_code == 409
    assert mismatched_start.json()["detail"]["code"] == "EXCHANGE_CONTEXT_UNAVAILABLE"
    unsupported = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json={**request_body, "context": {"kind": "trade", "offer_id": str(offer_id)}},
    )
    assert unsupported.status_code == 422
    created = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json=request_body,
    )
    assert created.status_code == 201, created.text
    payload = created.json()
    assert payload["message_created"] is True
    assert payload["message"]["context"]["state"] == "available"
    assert payload["message"]["context"]["offer"]["offer_id"] == str(offer_id)
    assert payload["message"]["context"]["offer"]["item"]["name"] == "I1 physical item"
    forbidden = ("owner_user_id", "email", "collection", "private_notes", "item_private")
    assert all(value not in created.text for value in forbidden)
    conversation_id = payload["conversation"]["id"]
    message_id = payload["message"]["id"]

    for invalid_offer_id in (third_offer_id, uuid4()):
        rejected = await client.post(
            f"/api/v1/direct-conversations/{conversation_id}/messages",
            headers=sender_headers,
            json={
                "body": "This must not be attached",
                "client_message_id": str(uuid4()),
                "context": {
                    "kind": "exchange_offer",
                    "offer_id": str(invalid_offer_id),
                },
            },
        )
        assert rejected.status_code == 409
        assert rejected.json()["detail"]["code"] == "EXCHANGE_CONTEXT_UNAVAILABLE"

    second = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=sender_headers,
        json={
            "body": "A second contextual note",
            "client_message_id": str(uuid4()),
            "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["context"]["state"] == "available"

    exchange_selects = 0

    def count_exchange_selects(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal exchange_selects
        if (
            statement.lstrip().upper().startswith("SELECT")
            and "collection_item_exchange_offers" in statement
        ):
            exchange_selects += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_exchange_selects)
    try:
        history = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_exchange_selects)
    assert history.status_code == 200
    assert exchange_selects == 1
    assert all(row["context"]["state"] == "available" for row in history.json()["messages"])

    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.visibility = ResourceVisibility.PRIVATE
    hidden = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(
        row["context"] == {"kind": "exchange_offer", "state": "unavailable"}
        for row in hidden.json()["messages"]
    )
    assert "I1 physical item" not in hidden.text

    ineligible_send = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=sender_headers,
        json={
            "body": "Do not silently downgrade this",
            "client_message_id": str(uuid4()),
            "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
        },
    )
    assert ineligible_send.status_code == 409
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.visibility = ResourceVisibility.PUBLIC
    restored = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(row["context"]["state"] == "available" for row in restored.json()["messages"])

    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.lifecycle_status = LifecycleStatus.EXCHANGED
    non_owned = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(row["context"]["state"] == "unavailable" for row in non_owned.json()["messages"])
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.lifecycle_status = LifecycleStatus.OWNED
        item.catalogue_item_id = None
    unlinked = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(row["context"]["state"] == "unavailable" for row in unlinked.json()["messages"])
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.catalogue_item_id = catalogue_id
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    inactive_profile = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(
        row["context"]["state"] == "unavailable" for row in inactive_profile.json()["messages"]
    )
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert profile is not None
        profile.status = PublicProfileStatus.ACTIVE
    restored_again = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert all(row["context"]["state"] == "available" for row in restored_again.json()["messages"])

    async with database.sessions() as session:
        event_count_before = int(
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(CommunityAbuseEvent.user_id == sender_id)
            )
            or 0
        )
    async with database.sessions.begin() as session:
        offer = await session.get(CollectionItemExchangeOffer, offer_id)
        assert offer is not None
        await session.delete(offer)
    retry = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json=request_body,
    )
    assert retry.status_code == 201, retry.text
    assert retry.json()["message_created"] is False
    assert retry.json()["message"]["id"] == message_id
    assert retry.json()["message"]["context"] == {
        "kind": "exchange_offer",
        "state": "unavailable",
    }
    async with database.sessions.begin() as session:
        message = await session.get(DirectMessage, UUID(message_id))
        assert message is not None
        assert message.context_kind == "exchange_offer"
        assert message.exchange_offer_id is None
        recreated = CollectionItemExchangeOffer(owner_user_id=owner_id, collection_item_id=item_id)
        session.add(recreated)
        await session.flush()
        assert recreated.id != offer_id
    after_recreation = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    original = next(row for row in after_recreation.json()["messages"] if row["id"] == message_id)
    assert original["context"] == {"kind": "exchange_offer", "state": "unavailable"}
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 2
        event_count_after = int(
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(CommunityAbuseEvent.user_id == sender_id)
            )
            or 0
        )
    assert event_count_after == event_count_before


@pytest.mark.integration
async def test_exchange_context_constraints_report_evidence_and_moderation_redaction(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    owner_headers, owner_id = await _register_profile(
        client, database, settings, email="i1-report-owner@example.com", handle="i1-report-owner"
    )
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        collection_id = owner.default_collection_id
    catalogue_id = await _catalogue(database, "I1 report reference")
    _item_id, offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Reported context item",
    )
    assert offer_id is not None
    await _logout(client, owner_headers)
    sender_headers, _sender_id = await _register_profile(
        client, database, settings, email="i1-report-sender@example.com", handle="i1-report-sender"
    )
    sent = await client.post(
        "/api/v1/direct-conversations",
        headers=sender_headers,
        json={
            "target_handle": "i1-report-owner",
            "body": "Contextual report evidence",
            "client_message_id": str(uuid4()),
            "context": {"kind": "exchange_offer", "offer_id": str(offer_id)},
        },
    )
    message_id = sent.json()["message"]["id"]
    conversation_id = sent.json()["conversation"]["id"]
    assert sent.json()["conversation"]["contact_request"] == "outgoing"
    for context in [None, {"kind": "exchange_offer", "offer_id": str(offer_id)}]:
        extra = await client.post(
            "/api/v1/direct-conversations",
            headers=sender_headers,
            json={
                "target_handle": "i1-report-owner",
                "body": "Another offer",
                "client_message_id": str(uuid4()),
                "context": context,
            },
        )
        assert extra.status_code == 409
        assert extra.json()["detail"]["code"] == "MESSAGING_AWAITING_REPLY"
    await _logout(client, sender_headers)
    owner_headers = await _login(client, email="i1-report-owner@example.com")
    reported = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=owner_headers,
        json={"reason": "spam"},
    )
    assert reported.status_code == 201
    async with database.sessions() as session:
        report = await session.scalar(select(DirectMessageReport))
        assert report is not None
        report_id = str(report.id)
        assert report.evidence_context_kind == "exchange_offer"
        assert report.evidence_context_state == "available"
        assert str(offer_id) not in str(report.__dict__)

    await _logout(client, owner_headers)
    moderator_headers, _moderator_id = await _register_profile(
        client,
        database,
        settings,
        email="i1-report-moderator@example.com",
        handle="i1-report-moderator",
        moderator=True,
    )
    detail = await client.get(f"/api/v1/moderation/direct-message-reports/{report_id}")
    assert detail.json()["evidence_context"] == {
        "kind": "exchange_offer",
        "state": "available",
    }
    assert "offer_id" not in detail.text
    removed = await client.post(
        f"/api/v1/moderation/direct-message-reports/{report_id}/resolve",
        headers=moderator_headers,
        json={"outcome": "message_removed"},
    )
    assert removed.status_code == 200
    async with database.sessions() as session:
        message = await session.get(DirectMessage, UUID(message_id))
        assert message is not None
        assert message.body is None
        assert message.context_kind is None
        assert message.exchange_offer_id is None

    await _logout(client, moderator_headers)
    await _login(client, email="i1-report-owner@example.com")
    history = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert history.json()["messages"][0]["context"] is None
    assert history.json()["messages"][0]["state"] == "removed"

    async with database.sessions.begin() as session:
        report = await session.get(DirectMessageReport, UUID(report_id))
        assert report is not None
        assert report.evidence_purge_after is not None
        purge_now = report.evidence_purge_after + timedelta(seconds=1)
        assert (
            await purge_due_direct_message_report_evidence(
                session,
                batch_size=10,
                now=purge_now,
            )
            == 1
        )
        assert report.evidence_context_kind is None
        assert report.evidence_context_state is None

    async with database.sessions.begin() as session:
        message = await session.get(DirectMessage, UUID(message_id))
        assert message is not None
        message.context_kind = "unsupported"
        with pytest.raises(IntegrityError):
            await session.flush()


@pytest.mark.integration
async def test_start_retry_plaintext_and_private_dto_contract(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    assert (await client.get("/api/v1/direct-conversations")).status_code == 401
    _first_id, second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-start"
    )
    await _follow_sender(database, _first_id, second_id)
    body = '<script>alert("x")</script>\nA & "B"\nПривет'
    client_id = uuid4()
    missing_csrf = await client.post(
        "/api/v1/direct-conversations",
        headers={"Origin": "http://testserver", "Content-Type": "application/json"},
        json={
            "target_handle": "dm-start-first",
            "body": body,
            "client_message_id": str(client_id),
        },
    )
    assert missing_csrf.status_code == 403

    created = await _start(
        client,
        second_headers,
        target_handle="DM-START-FIRST",
        body=body,
        client_message_id=client_id,
    )
    assert created.status_code == 201, created.text
    payload = created.json()
    assert payload["conversation_created"] is True
    assert payload["message_created"] is True
    assert payload["message"]["body"] == body
    assert payload["message"]["sender"] == "self"
    assert payload["conversation"]["other_participant"] == {
        "state": "available",
        "handle": "dm-start-first",
        "display_name": "Display dm-start-first",
        "label_code": None,
    }
    forbidden = (
        "email",
        "owner_user_id",
        "participant_1",
        "participant_2",
        "sender_slot",
        "client_message_id",
        "PRIVATE BIO",
        "PRIVATE LOCATION",
        "PRIVATE INTEREST",
        "PRIVATE LINK",
    )
    assert all(value not in created.text for value in forbidden)

    retry = await _start(
        client,
        second_headers,
        target_handle="dm-start-first",
        body="retry does not edit the authoritative message",
        client_message_id=client_id,
    )
    assert retry.status_code == 201
    assert retry.json()["conversation_created"] is False
    assert retry.json()["message_created"] is False
    assert retry.json()["message"] == payload["message"]
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 1
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 1
        events = list(
            await session.scalars(
                select(CommunityAbuseEvent.event_type).where(
                    CommunityAbuseEvent.user_id == second_id
                )
            )
        )
    assert sorted(events) == sorted(
        [
            CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value,
            CommunityAbuseEventType.NEW_DIRECT_CONVERSATION.value,
        ]
    )
    conversation_id = payload["conversation"]["id"]
    boundary = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=second_headers,
        json={"body": "Ю" * 4000, "client_message_id": str(uuid4())},
    )
    assert boundary.status_code == 200
    assert len(boundary.json()["body"]) == 4000
    for invalid_body in (" \n\t ", "x" * 4001):
        invalid = await client.post(
            f"/api/v1/direct-conversations/{conversation_id}/messages",
            headers=second_headers,
            json={"body": invalid_body, "client_message_id": str(uuid4())},
        )
        assert invalid.status_code == 422
        assert invalid.json()["detail"]["code"] == "MESSAGE_BODY_INVALID"
    async with database.sessions() as session:
        event_counts = dict(
            (
                await session.execute(
                    select(
                        CommunityAbuseEvent.event_type,
                        func.count(),
                    )
                    .where(CommunityAbuseEvent.user_id == second_id)
                    .group_by(CommunityAbuseEvent.event_type)
                )
            ).all()
        )
    assert event_counts == {
        CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value: 2,
        CommunityAbuseEventType.NEW_DIRECT_CONVERSATION.value: 1,
    }


@pytest.mark.integration
async def test_private_block_list_can_restore_contact_without_exposing_other_blocks(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    first_id, second_id, second_headers = await _two_users(
        client, database, settings, prefix="block-list"
    )
    root = "/api/v1/direct-conversations"
    listing = f"{root}/blocked"
    started = await _start(
        client, second_headers, target_handle="block-list-first", body="Private history"
    )
    conversation = started.json()["conversation"]["id"]
    action = f"{root}/{conversation}/block-other"
    assert (await client.put(action, headers=second_headers, json={})).status_code == 200
    own = (await client.get(listing)).json()
    assert own["next_cursor"] is None
    assert len(own["items"]) == 1
    row = own["items"][0]
    assert set(row) == {"conversation_id", "blocked_at", "other_participant"}
    assert row["conversation_id"] == conversation
    assert row["other_participant"] == {
        "state": "available",
        "handle": "block-list-first",
        "display_name": "Display block-list-first",
        "label_code": None,
    }
    await _logout(client, second_headers)

    first_headers = await _login(client, email="block-list-first@example.com")
    empty = {"items": [], "next_cursor": None}
    assert (await client.get(listing)).json() == empty
    assert (await client.put(action, headers=first_headers, json={})).status_code == 200
    assert (await client.get(listing)).json()["items"][0]["other_participant"][
        "handle"
    ] == "block-list-second"
    reciprocal = await client.delete(action, headers=first_headers)
    assert reciprocal.json() == {"viewer_blocked_other": False, "send_available": False}
    assert (await client.get(listing)).json() == empty
    await _logout(client, first_headers)

    third_headers, _ = await _register_profile(
        client,
        database,
        settings,
        email="block-list-third@example.com",
        handle="block-list-third",
    )
    assert (await client.get(listing)).json() == empty
    started = await _start(
        client, third_headers, target_handle="block-list-second", body="Another private chat"
    )
    another = started.json()["conversation"]["id"]
    await _logout(client, third_headers)
    second_headers = await _login(client, email="block-list-second@example.com")
    another_action = f"{root}/{another}/block-other"
    assert (await client.put(another_action, headers=second_headers, json={})).status_code == 200
    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == first_id)
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE

    page = (await client.get(listing, params={"limit": 1})).json()
    assert len(page["items"]) == 1
    assert page["items"][0]["conversation_id"] == another
    assert page["next_cursor"]
    assert (await client.delete(another_action, headers=second_headers)).status_code == 200
    last = (await client.get(listing, params={"limit": 1, "cursor": page["next_cursor"]})).json()
    assert last["next_cursor"] is None
    assert len(last["items"]) == 1
    assert last["items"][0]["conversation_id"] == conversation
    assert last["items"][0]["other_participant"] == {
        "state": "inactive",
        "handle": None,
        "display_name": None,
        "label_code": "COLLECTOR_UNAVAILABLE",
    }
    assert str(first_id) not in json.dumps(last)
    assert str(second_id) not in json.dumps(last)
    assert (await client.delete(action, headers=second_headers)).status_code == 200
    assert (await client.get(listing)).json() == empty


@pytest.mark.integration
async def test_inbox_history_read_block_and_lifecycle_authorization(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-flow"
    )
    started = await _start(
        client,
        second_headers,
        target_handle="dm-flow-first",
        body="first incoming",
    )
    assert started.status_code == 201
    conversation_id = started.json()["conversation"]["id"]
    await _logout(client, second_headers)
    first_headers = await _login(client, email="dm-flow-first@example.com")

    inbox = await client.get("/api/v1/direct-conversations")
    assert inbox.status_code == 200
    assert len(inbox.json()["conversations"]) == 1
    inbox_entry = inbox.json()["conversations"][0]
    assert inbox_entry["unread"] is True
    assert inbox_entry["latest_message"]["sender"] == "other"
    assert inbox_entry["latest_message"]["body"] == "first incoming"
    assert (await client.get("/api/v1/direct-conversations/unread-count")).json() == {
        "unread_conversation_count": 1
    }
    assert (await client.get(f"/api/v1/direct-conversations/{conversation_id}")).json()[
        "unread"
    ] is True

    history = await client.get(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        params={"limit": 1},
    )
    assert history.status_code == 200
    assert history.json()["messages"][0]["sequence"] == 1
    assert history.json()["messages"][0]["sender"] == "other"
    too_far = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/read",
        headers=first_headers,
        json={"through_sequence": 2},
    )
    assert too_far.status_code == 422
    read = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/read",
        headers=first_headers,
        json={"through_sequence": 1},
    )
    assert read.status_code == 200
    assert read.json() == {
        "last_read_sequence": 1,
        "last_incoming_sequence": 1,
        "unread": False,
    }
    repeated = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/read",
        headers=first_headers,
        json={"through_sequence": 0},
    )
    assert repeated.json()["last_read_sequence"] == 1

    blocked = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=first_headers,
        json={},
    )
    assert blocked.json() == {"viewer_blocked_other": True, "send_available": False}
    duplicate_block = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=first_headers,
        json={},
    )
    assert duplicate_block.json() == blocked.json()
    assert (
        await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    ).status_code == 200
    rejected_send = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=first_headers,
        json={"body": "blocked", "client_message_id": str(uuid4())},
    )
    assert rejected_send.status_code == 409
    assert rejected_send.json()["detail"]["code"] == "MESSAGING_UNAVAILABLE"
    unblocked = await client.delete(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=first_headers,
    )
    assert unblocked.json() == {"viewer_blocked_other": False, "send_available": True}

    await _logout(client, first_headers)
    second_headers = await _login(client, email="dm-flow-second@example.com")
    opposite = await client.put(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=second_headers,
        json={},
    )
    assert opposite.json()["viewer_blocked_other"] is True
    await _logout(client, second_headers)
    first_headers = await _login(client, email="dm-flow-first@example.com")
    own_delete_only = await client.delete(
        f"/api/v1/direct-conversations/{conversation_id}/block-other",
        headers=first_headers,
    )
    assert own_delete_only.json() == {
        "viewer_blocked_other": False,
        "send_available": False,
    }

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == second_id)
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    detail = await client.get(f"/api/v1/direct-conversations/{conversation_id}")
    assert detail.status_code == 200
    assert detail.json()["send_available"] is False
    assert detail.json()["other_participant"] == {
        "state": "inactive",
        "handle": None,
        "display_name": None,
        "label_code": "COLLECTOR_UNAVAILABLE",
    }
    unavailable_send = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=first_headers,
        json={"body": "profile inactive", "client_message_id": str(uuid4())},
    )
    assert unavailable_send.status_code == 409


@pytest.mark.integration
async def test_cross_user_ids_are_non_authorizing_and_start_failures_are_neutral(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, _second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-idor"
    )
    started = await _start(
        client,
        second_headers,
        target_handle="dm-idor-first",
        body="private",
    )
    conversation_id = started.json()["conversation"]["id"]
    message_id = started.json()["message"]["id"]
    await _logout(client, second_headers)
    stranger_headers, _stranger_id = await _register_profile(
        client,
        database,
        settings,
        email="dm-idor-stranger@example.com",
        handle="dm-idor-stranger",
    )
    for path in (
        f"/api/v1/direct-conversations/{conversation_id}",
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        f"/api/v1/direct-conversations/{uuid4()}",
    ):
        response = await client.get(path)
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "CONVERSATION_NOT_FOUND"
    stranger_send = await client.post(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        headers=stranger_headers,
        json={"body": "intrusion", "client_message_id": str(uuid4())},
    )
    assert stranger_send.status_code == 404
    stranger_report = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=stranger_headers,
        json={"reason": "spam"},
    )
    assert stranger_report.status_code == 404
    assert stranger_report.json()["detail"]["code"] == "MESSAGE_NOT_FOUND"
    for target in ("missing-target", "dm-idor-stranger", "bad handle !!!"):
        response = await _start(
            client,
            stranger_headers,
            target_handle=target,
            body="neutral failure",
        )
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "MESSAGING_UNAVAILABLE"


@pytest.mark.integration
async def test_report_state_moderation_tombstone_and_evidence_purge(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, _second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-report"
    )
    evidence = "Exact <b>private</b> evidence & details"
    started = await _start(
        client,
        second_headers,
        target_handle="dm-report-first",
        body=evidence,
    )
    conversation_id = started.json()["conversation"]["id"]
    message_id = started.json()["message"]["id"]
    own_report = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=second_headers,
        json={"reason": "spam"},
    )
    assert own_report.status_code == 404
    await _logout(client, second_headers)
    first_headers = await _login(client, email="dm-report-first@example.com")
    created = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=first_headers,
        json={"reason": "harassment_or_abuse", "details": "Private reporter details"},
    )
    assert created.status_code == 201
    assert created.json()["created"] is True
    duplicate = await client.post(
        f"/api/v1/direct-messages/{message_id}/reports",
        headers=first_headers,
        json={"reason": "other", "details": "ignored duplicate"},
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["created"] is False
    state = await client.get(
        "/api/v1/direct-message-reports/state",
        params=[("message_ids", message_id), ("message_ids", str(uuid4()))],
    )
    assert state.json() == {"reported_message_ids": [message_id]}
    async with database.sessions() as session:
        report = await session.scalar(select(DirectMessageReport))
        assert report is not None
        report_id = str(report.id)
        report_event_count = await session.scalar(
            select(func.count())
            .select_from(CommunityAbuseEvent)
            .where(
                CommunityAbuseEvent.event_type
                == CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED.value
            )
        )
    assert report_event_count == 1
    assert (await client.get("/api/v1/moderation/direct-message-reports")).status_code == 403

    await _logout(client, first_headers)
    moderator_headers, _moderator_id = await _register_profile(
        client,
        database,
        settings,
        email="dm-report-moderator@example.com",
        handle="dm-report-moderator",
        moderator=True,
    )
    queue = await client.get("/api/v1/moderation/direct-message-reports")
    assert queue.status_code == 200
    assert queue.json()["total"] == 1
    assert evidence not in queue.text
    assert "Private reporter details" not in queue.text
    priority = "/api/v1/moderation/direct-message-reports?status=priority"
    assert (await client.get(priority)).json() == queue.json()
    detail = await client.get(f"/api/v1/moderation/direct-message-reports/{report_id}")
    assert detail.status_code == 200
    assert detail.json()["evidence_message_body"] == evidence
    assert detail.json()["details"] == "Private reporter details"
    assert "email" not in detail.text
    resolved = await client.post(
        f"/api/v1/moderation/direct-message-reports/{report_id}/resolve",
        headers=moderator_headers,
        json={"outcome": "message_removed", "note": "Private moderator note"},
    )
    assert resolved.status_code == 200
    assert (await client.get(priority)).json()["total"] == 0
    conflict = await client.post(
        f"/api/v1/moderation/direct-message-reports/{report_id}/resolve",
        headers=moderator_headers,
        json={"outcome": "no_action"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "MODERATION_CONFLICT"

    await _logout(client, moderator_headers)
    first_headers = await _login(client, email="dm-report-first@example.com")
    history = await client.get(f"/api/v1/direct-conversations/{conversation_id}/messages")
    assert history.json()["messages"][0] == {
        "id": message_id,
        "sequence": 1,
        "sender": "other",
        "state": "removed",
        "body": None,
        "label_code": "MESSAGE_REMOVED",
        "created_at": history.json()["messages"][0]["created_at"],
        "context": None,
    }
    inbox = await client.get("/api/v1/direct-conversations")
    assert inbox.json()["conversations"][0]["latest_message"]["body"] is None
    assert inbox.json()["conversations"][0]["latest_message"]["label_code"] == "MESSAGE_REMOVED"
    assert evidence not in inbox.text

    async with database.sessions.begin() as session:
        report = await session.scalar(
            select(DirectMessageReport).where(DirectMessageReport.id == UUID(report_id))
        )
        assert report is not None and report.evidence_purge_after is not None
        purged = await purge_due_direct_message_report_evidence(
            session,
            batch_size=10,
            now=report.evidence_purge_after + timedelta(seconds=1),
        )
        assert purged == 1
    await _logout(client, first_headers)
    moderator_headers = await _login(client, email="dm-report-moderator@example.com")
    purged_detail = await client.get(
        f"/api/v1/moderation/direct-message-reports/{report_id}",
        headers=moderator_headers,
    )
    assert purged_detail.json()["evidence_state"] == "purged"
    assert purged_detail.json()["evidence_message_body"] is None
    assert purged_detail.json()["details"] is None
    assert purged_detail.json()["resolution"]["note"] is None
    await _logout(client, moderator_headers)
    sender_headers = await _login(client, email="dm-report-second@example.com")
    cases = await client.get("/api/v1/me/moderation-decisions")
    assert cases.json()[0]["kind"] == "direct_message"
    assert evidence not in cases.text and "Private reporter details" not in cases.text
    appeal = await client.post(
        f"/api/v1/me/moderation-decisions/direct_message/{report_id}/appeal",
        headers=sender_headers,
        json={"basis": "wrong_context"},
    )
    assert appeal.status_code == 200, appeal.text
    await _logout(client, sender_headers)
    other, _ = await _register_profile(
        client,
        database,
        settings,
        email="dm-appeal@example.com",
        handle="dm-appeal",
        moderator=True,
    )
    endpoint = f"/api/v1/moderation/appeals/direct_message/{report_id}/decide"
    refused = await client.post(
        endpoint, headers=other, json={"decision": "overturned", "explanation": "context_changed"}
    )
    assert refused.status_code == 409
    done = await client.post(
        endpoint,
        headers=other,
        json={"decision": "insufficient_evidence", "explanation": "missing_evidence"},
    )
    assert done.status_code == 200
    assert done.json()["explanation"] == "missing_evidence"


@pytest.mark.integration
async def test_rate_limit_rolls_back_new_conversation_and_all_requested_capacity(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-rate"
    )
    now = utcnow()
    async with database.sessions.begin() as session:
        session.add_all(
            [
                CommunityAbuseEvent(
                    id=uuid4(),
                    user_id=second_id,
                    event_type=CommunityAbuseEventType.NEW_DIRECT_CONVERSATION.value,
                    created_at=now - timedelta(seconds=index),
                )
                for index in range(5)
            ]
        )
    response = await _start(
        client,
        second_headers,
        target_handle="dm-rate-first",
        body="must roll back",
    )
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "RATE_LIMITED"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 0
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 0
        send_events = await session.scalar(
            select(func.count())
            .select_from(CommunityAbuseEvent)
            .where(
                CommunityAbuseEvent.user_id == second_id,
                CommunityAbuseEvent.event_type == CommunityAbuseEventType.DIRECT_MESSAGE_SENT.value,
            )
        )
        assert send_events == 0


@pytest.mark.integration
async def test_simultaneous_start_preserves_one_conversation(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    _first_id, _second_id, second_headers = await _two_users(
        client, database, settings, prefix="dm-race"
    )
    await _follow_sender(database, _first_id, _second_id)
    first, second = await asyncio.gather(
        _start(
            client,
            second_headers,
            target_handle="dm-race-first",
            body="race one",
        ),
        _start(
            client,
            second_headers,
            target_handle="dm-race-first",
            body="race two",
        ),
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["conversation"]["id"] == second.json()["conversation"]["id"]
    assert sorted(
        [first.json()["conversation_created"], second.json()["conversation_created"]]
    ) == [False, True]
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectConversation)) == 1
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 2


@pytest.mark.integration
async def test_inbox_and_history_keyset_pagination_are_deterministic(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    first_headers, _first_id = await _register_profile(
        client,
        database,
        settings,
        email="dm-page-first@example.com",
        handle="dm-page-first",
    )
    await _logout(client, first_headers)
    second_headers, _second_id = await _register_profile(
        client,
        database,
        settings,
        email="dm-page-second@example.com",
        handle="dm-page-second",
    )
    await _follow_sender(database, _first_id, _second_id)
    first_conversation = await _start(
        client,
        second_headers,
        target_handle="dm-page-first",
        body="one",
    )
    conversation_id = first_conversation.json()["conversation"]["id"]
    for body in ("two", "three"):
        response = await client.post(
            f"/api/v1/direct-conversations/{conversation_id}/messages",
            headers=second_headers,
            json={"body": body, "client_message_id": str(uuid4())},
        )
        assert response.status_code == 200
    first_page = await client.get(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        params={"limit": 2},
    )
    assert [row["sequence"] for row in first_page.json()["messages"]] == [3, 2]
    assert first_page.json()["next_before_sequence"] == 2
    second_page = await client.get(
        f"/api/v1/direct-conversations/{conversation_id}/messages",
        params={"limit": 2, "before_sequence": 2},
    )
    assert [row["sequence"] for row in second_page.json()["messages"]] == [1]
    assert second_page.json()["next_before_sequence"] is None
    invalid_cursor = await client.get("/api/v1/direct-conversations", params={"cursor": "bad"})
    assert invalid_cursor.status_code == 422
    assert invalid_cursor.json()["detail"]["code"] == "MESSAGING_CURSOR_INVALID"

    await _logout(client, second_headers)
    third_headers, _third_id = await _register_profile(
        client,
        database,
        settings,
        email="dm-page-third@example.com",
        handle="dm-page-third",
    )
    second_conversation = await _start(
        client,
        third_headers,
        target_handle="dm-page-second",
        body="newest inbox conversation",
    )
    assert second_conversation.status_code == 201
    await _logout(client, third_headers)
    await _login(client, email="dm-page-second@example.com")
    inbox_first = await client.get("/api/v1/direct-conversations", params={"limit": 1})
    assert inbox_first.status_code == 200
    assert (
        inbox_first.json()["conversations"][0]["id"]
        == second_conversation.json()["conversation"]["id"]
    )
    assert inbox_first.json()["next_cursor"] is not None
    inbox_second = await client.get(
        "/api/v1/direct-conversations",
        params={"limit": 1, "cursor": inbox_first.json()["next_cursor"]},
    )
    assert inbox_second.status_code == 200
    assert inbox_second.json()["conversations"][0]["id"] == conversation_id
    assert inbox_second.json()["next_cursor"] is None


@pytest.mark.integration
async def test_inbox_preview_and_unread_share_the_same_snapshot_during_a_reply(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    recipient, _, headers = await _two_users(client, database, settings, prefix="dm-snapshot")
    created = await _start(client, headers, target_handle="dm-snapshot-first", body="question")
    conversation_id = UUID(created.json()["conversation"]["id"])
    execute = AsyncSession.execute
    replied = False

    async def reply_after_page_read(
        session: AsyncSession, statement: Any, *args: Any, **kwargs: Any
    ) -> Any:
        nonlocal replied
        result = await execute(session, statement, *args, **kwargs)
        if not replied and any(
            column.get("entity") is DirectConversation
            for column in getattr(statement, "column_descriptions", ())
        ):
            # Commit a reply in a different connection after PostgreSQL returns the page.
            replied = True
            async with database.sessions.begin() as writer:
                await append_message(
                    writer,
                    conversation_id=conversation_id,
                    sender_user_id=recipient,
                    client_message_id=uuid4(),
                    body="reply",
                )
        return result

    with monkeypatch.context() as patch:
        patch.setattr(AsyncSession, "execute", reply_after_page_read)
        response = await client.get("/api/v1/direct-conversations")
    assert replied and response.status_code == 200
    (before,) = response.json()["conversations"]
    assert before["latest_message"]["sequence"] == before["last_sequence"] == 1
    assert before["latest_message"]["body"] == "question"
    assert not before["unread"]
    (after,) = (await client.get("/api/v1/direct-conversations")).json()["conversations"]
    assert after["latest_message"]["sequence"] == after["last_sequence"] == 2
    assert after["latest_message"]["body"] == "reply"
    assert after["unread"]


@pytest.mark.integration
async def test_stranger_race_retry_read_block_then_reply(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    recipient, sender, headers = await _two_users(client, database, settings, prefix="guard")
    # Following the recipient must not let a stranger authorise their own contact.
    await _follow_sender(database, sender, recipient)
    ids = [uuid4() for _ in range(5)]
    responses = await asyncio.gather(
        *[
            _start(
                client,
                headers,
                target_handle="guard-first",
                body=f"Message {n}",
                client_message_id=key,
            )
            for n, key in enumerate(ids)
        ]
    )
    assert sorted(row.status_code for row in responses) == [201, 409, 409, 409, 409]
    n = next(i for i, row in enumerate(responses) if row.status_code == 201)
    payload = responses[n].json()
    detail = payload["conversation"]
    assert detail["contact_request"] == "outgoing" and not detail["send_available"]
    base = "/api/v1/direct-conversations/" + detail["id"]
    replay = await _start(
        client, headers, target_handle="guard-first", body=f"Message {n}", client_message_id=ids[n]
    )
    assert replay.status_code == 201 and not replay.json()["message_created"]
    assert replay.json()["message"]["id"] == payload["message"]["id"]
    await _logout(client, headers)
    owner = await _login(client, email="guard-first@example.com")
    inbox = (await client.get("/api/v1/direct-conversations")).json()["conversations"]
    assert (
        len(inbox) == 1 and inbox[0]["contact_request"] == "incoming" and inbox[0]["send_available"]
    )
    assert (
        await client.put(base + "/read", headers=owner, json={"through_sequence": 1})
    ).status_code == 200
    assert (await client.put(base + "/block-other", headers=owner, json={})).status_code == 200
    assert (await client.delete(base + "/block-other", headers=owner)).status_code == 200
    await _logout(client, owner)
    headers = await _login(client, email="guard-second@example.com")
    for _ in range(2):
        second = await client.post(
            base + "/messages",
            headers=headers,
            json={"body": "still waiting", "client_message_id": str(uuid4())},
        )
        assert second.status_code == 409
        assert second.json()["detail"]["code"] == "MESSAGING_AWAITING_REPLY"
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(DirectMessage)) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CommunityAbuseEvent)
                .where(
                    CommunityAbuseEvent.user_id == sender,
                    CommunityAbuseEvent.event_type == CommunityAbuseEventType.DIRECT_MESSAGE_SENT,
                )
            )
            == 1
        )
    await _logout(client, headers)
    owner = await _login(client, email="guard-first@example.com")
    reply = await client.post(
        base + "/messages", headers=owner, json={"body": "Hello", "client_message_id": str(uuid4())}
    )
    assert reply.status_code == 200
    assert (await client.get(base)).json()["contact_request"] is None
    await _logout(client, owner)
    headers = await _login(client, email="guard-second@example.com")
    assert (await client.get(base)).json()["send_available"]
    for seq in (3, 4):
        sent = await client.post(
            base + "/messages",
            headers=headers,
            json={"body": "Continued", "client_message_id": str(uuid4())},
        )
        assert sent.status_code == 200 and sent.json()["sequence"] == seq
