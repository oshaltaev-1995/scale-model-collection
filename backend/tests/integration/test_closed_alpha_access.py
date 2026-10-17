"""Closed Alpha registration, participant-gate and Owner/Admin security coverage."""

from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _headers, _register_verify_login

from scale_model_collection.closed_alpha import invitation_email_digest
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    ClosedAlphaInvitation,
    Collection,
    LegalAcceptance,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"
TABLES = (
    "closed_alpha_invitations, auth_rate_limits, audit_events, background_jobs, "
    "password_reset_tokens, email_verification_tokens, sessions, collections, users"
)


@pytest.fixture
async def alpha_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        closed_alpha_enforced=True,
        community_network_enabled=True,
        messaging_exchange_enabled=True,
    )
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


async def _invite(database: Database, settings: Settings, email: str) -> None:
    async with database.sessions.begin() as session:
        session.add(ClosedAlphaInvitation(email_digest=invitation_email_digest(email, settings)))


@pytest.mark.integration
async def test_registration_is_generic_invite_only_and_cannot_self_escalate(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    headers = await _headers(client)
    denied = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "not-invited@example.com",
            "password": "a secure password for phase two",
            "preferred_locale": "en",
            "preferred_currency": "EUR",
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-10-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert denied.status_code == 202
    assert denied.json() == {"code": "AUTH_REGISTRATION_ACCEPTED"}
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(User)) == 0
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0

    email = "invited@example.com"
    await _invite(database, settings, email)
    headers = await _headers(client)
    accepted = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for phase two",
            "preferred_locale": "en",
            "preferred_currency": "EUR",
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-10-17",
            "acknowledge_privacy_policy": True,
            "is_owner_admin": True,
            "is_community_moderator": True,
        },
    )
    assert accepted.status_code == 202
    async with database.sessions() as session:
        user = await session.scalar(select(User).where(User.email == email))
        invitation = await session.scalar(select(ClosedAlphaInvitation))
    assert user is not None and invitation is not None
    assert user.closed_alpha_participant is True
    assert user.is_owner_admin is False
    assert user.is_catalogue_reviewer is False
    assert user.is_community_moderator is False
    assert invitation.accepted_user_id == user.id
    assert invitation.accepted_at is not None


@pytest.mark.integration
async def test_participant_gate_is_independent_from_collections_and_feature_flags(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    email = "participant@example.com"
    await _invite(database, settings, email)
    await _register_verify_login(client, database, settings, email=email)

    assert (await client.get("/api/v1/follows")).status_code == 200
    assert (await client.get("/api/v1/community/posting-restriction")).status_code == 200
    assert (await client.get("/api/v1/community/feed/latest")).status_code == 200
    assert (await client.get("/api/v1/direct-conversations")).status_code == 200
    assert (await client.get("/api/v1/collections")).status_code == 200

    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.closed_alpha_participant = False

    assert (await client.get("/api/v1/follows")).status_code == 404
    assert (await client.get("/api/v1/community/posting-restriction")).status_code == 404
    assert (await client.get("/api/v1/community/feed/latest")).status_code == 404
    assert (await client.get("/api/v1/direct-conversations")).status_code == 404
    assert (await client.get("/api/v1/collections")).status_code == 200

    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_owner_admin = True
    assert (await client.get("/api/v1/follows")).status_code == 200
    capabilities = await client.get("/api/v1/moderation/capabilities")
    assert capabilities.status_code == 200
    assert capabilities.json() == {"can_moderate_community": True}

    settings.community_network_enabled = False
    settings.messaging_exchange_enabled = False
    assert (await client.get("/api/v1/community/posting-restriction")).status_code == 404
    assert (await client.get("/api/v1/direct-conversations")).status_code == 404


@pytest.mark.integration
async def test_existing_participant_must_accept_current_legal_documents(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    email = "legacy-participant@example.com"
    await _invite(database, settings, email)
    headers = await _register_verify_login(client, database, settings, email=email)

    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        await session.execute(
            text("DELETE FROM legal_acceptances WHERE user_id = :user_id"),
            {"user_id": user.id},
        )

    blocked = await client.get("/api/v1/follows")
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "LEGAL_ACCEPTANCE_REQUIRED"
    status_response = await client.get("/api/v1/legal/acceptance")
    assert status_response.status_code == 200
    assert status_response.json()["terms_accepted"] is False
    assert status_response.json()["privacy_policy_acknowledged"] is False

    accepted = await client.post(
        "/api/v1/legal/acceptance",
        headers=headers,
        json={
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-10-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["terms_accepted"] is True
    assert accepted.json()["privacy_policy_acknowledged"] is True
    assert (await client.get("/api/v1/follows")).status_code == 200

    async with database.sessions() as session:
        rows = (
            (
                await session.execute(
                    select(LegalAcceptance).where(LegalAcceptance.user_id == user.id)
                )
            )
            .scalars()
            .all()
        )
    assert {(row.document_type, row.document_version) for row in rows} == {
        ("terms", "2026-10-17"),
        ("privacy_notice", "2026-10-17"),
    }


@pytest.mark.integration
async def test_guest_cannot_use_protected_social_operations(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, _database, _settings = alpha_context
    assert (await client.get("/api/v1/follows")).status_code == 401
    assert (await client.get("/api/v1/feed")).status_code == 401
    assert (await client.get("/api/v1/notifications")).status_code == 401
    assert (await client.get("/api/v1/community/feed/latest")).status_code == 200


@pytest.mark.integration
async def test_owner_can_delegate_only_narrow_roles_without_self_escalation(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    owner_email = "owner-admin@example.com"
    await _invite(database, settings, owner_email)
    headers = await _register_verify_login(client, database, settings, email=owner_email)
    target_id, collection_id = uuid4(), uuid4()
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        owner.is_owner_admin = True
        session.add(
            User(
                id=target_id,
                default_collection_id=collection_id,
                email="delegated-user@example.com",
                password_hash="test-only-password-hash",
                email_verified_at=utcnow(),
                preferred_locale="en",
                preferred_currency="EUR",
                status=UserStatus.ACTIVE,
            )
        )
        await session.flush()
        session.add(
            Collection(
                id=collection_id,
                owner_user_id=target_id,
                name="Delegated account",
                slug="delegated-account",
                is_default=True,
            )
        )

    updated = await client.patch(
        f"/api/v1/admin/users/{target_id}/roles",
        headers=headers,
        json={
            "closed_alpha_participant": True,
            "is_catalogue_reviewer": True,
            "is_community_moderator": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json() == {
        "user_id": str(target_id),
        "closed_alpha_participant": True,
        "is_catalogue_reviewer": True,
        "is_community_moderator": True,
    }
    async with database.sessions() as session:
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == "owner_admin.delegated_roles_updated")
        )
        owner = await session.scalar(select(User).where(User.email == owner_email))
    assert event is not None and owner is not None
    assert (
        await client.patch(
            f"/api/v1/admin/users/{owner.id}/roles",
            headers=headers,
            json={"closed_alpha_participant": False},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/admin/users/{target_id}/roles",
            headers=headers,
            json={"is_owner_admin": True},
        )
    ).status_code == 422

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        owner.is_owner_admin = False
        owner.is_community_moderator = True
    assert (
        await client.patch(
            f"/api/v1/admin/users/{target_id}/roles",
            headers=headers,
            json={"closed_alpha_participant": False},
        )
    ).status_code == 403
