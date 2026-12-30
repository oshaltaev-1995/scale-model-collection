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
    PublicProfile,
    Session,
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
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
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
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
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
async def test_registration_metadata_distinguishes_ungated_community(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, _, settings = alpha_context
    settings.registration_invite_only = False
    settings.closed_alpha_enforced = False
    configuration = await client.get("/api/v1/legal/configuration")
    assert configuration.json()["registration_invite_only"] is False
    assert configuration.json()["closed_alpha_enforced"] is False


@pytest.mark.integration
async def test_open_admission_preserves_account_protections_and_invite_only_rollback(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    settings.registration_invite_only = False
    configuration = await client.get("/api/v1/legal/configuration")
    assert configuration.json()["registration_invite_only"] is False
    assert configuration.json()["closed_alpha_enforced"] is True
    assert configuration.json()["rkn_notification_status"] == "registry_included"

    email = "not-invited@example.com"
    password = "a secure password for phase two"
    headers = await _headers(client)
    registration = {
        "email": email,
        "password": password,
        "preferred_locale": "ru",
        "preferred_currency": "RUB",
        "terms_version": "2026-11-17",
        "accept_terms": True,
        "privacy_policy_version": "2026-11-17",
        "acknowledge_privacy_policy": True,
    }
    accepted = await client.post("/api/v1/auth/register", headers=headers, json=registration)
    duplicate = await client.post("/api/v1/auth/register", headers=headers, json=registration)
    assert accepted.status_code == duplicate.status_code == 202
    assert accepted.json() == duplicate.json() == {"code": "AUTH_REGISTRATION_ACCEPTED"}
    login = await client.post(
        "/api/v1/auth/login", headers=headers, json={"email": email, "password": password}
    )
    assert login.status_code == 403
    assert login.json()["detail"]["code"] == "AUTH_EMAIL_NOT_VERIFIED"
    async with database.sessions() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None and user.status == UserStatus.PENDING_VERIFICATION
        assert user.email_verified_at is None
        assert user.closed_alpha_participant
        assert not (
            user.is_owner_admin or user.is_catalogue_reviewer or user.is_community_moderator
        )
        assert (
            await session.scalar(
                select(PublicProfile).where(PublicProfile.owner_user_id == user.id)
            )
            is None
        )
        collection = await session.scalar(
            select(Collection).where(Collection.owner_user_id == user.id)
        )
        assert collection is not None and collection.visibility == "private"
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1

    # The existing helper recovers and uses the exact queued verification link.
    headers = await _register_verify_login(client, database, settings, email=email, locale="ru")
    assert (await client.get("/api/v1/follows")).status_code == 200
    assert (await client.get("/api/v1/collections")).status_code == 200
    assert (await client.get("/api/v1/admin/users")).status_code == 403

    settings.registration_invite_only = True
    configuration = await client.get("/api/v1/legal/configuration")
    assert configuration.json()["registration_invite_only"] is True
    assert (await client.get("/api/v1/follows")).status_code == 200
    assert (await client.get("/api/v1/collections")).status_code == 200
    assert (await client.post("/api/v1/auth/logout", headers=headers)).status_code == 200
    headers = await _headers(client)
    blocked_email = "attempt-after-rollback@example.com"
    blocked = await client.post(
        "/api/v1/auth/register", headers=headers, json={**registration, "email": blocked_email}
    )
    assert blocked.status_code == 202
    assert blocked.json() == accepted.json()
    async with database.sessions() as session:
        assert await session.scalar(select(User).where(User.email == blocked_email)) is None
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1
    signed_in = await client.post(
        "/api/v1/auth/login", headers=headers, json={"email": email, "password": password}
    )
    assert signed_in.status_code == 200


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
        legacy_receipts = [
            LegalAcceptance(user_id=user.id, document_type="terms", document_version="2026-10-17"),
            LegalAcceptance(
                user_id=user.id, document_type="privacy_notice", document_version="2026-11-10"
            ),
        ]
        session.add_all(legacy_receipts)
        await session.flush()
        legacy_evidence = {row.id: row.accepted_at for row in legacy_receipts}

    blocked = await client.get("/api/v1/follows")
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "LEGAL_ACCEPTANCE_REQUIRED"
    status_response = await client.get("/api/v1/legal/acceptance")
    assert status_response.status_code == 200
    assert status_response.json()["terms_accepted"] is False
    assert status_response.json()["privacy_policy_acknowledged"] is False

    obsolete = await client.post(
        "/api/v1/legal/acceptance",
        headers=headers,
        json={
            "terms_version": "2026-10-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-10",
            "acknowledge_privacy_policy": True,
        },
    )
    assert obsolete.status_code == 422
    assert (await client.get("/api/v1/follows")).status_code == 403

    accepted = await client.post(
        "/api/v1/legal/acceptance",
        headers=headers,
        json={
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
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
        ("privacy_notice", "2026-11-10"),
        ("terms", "2026-11-17"),
        ("privacy_notice", "2026-11-17"),
    }
    assert {row.id: row.accepted_at for row in rows if row.id in legacy_evidence} == legacy_evidence


@pytest.mark.integration
async def test_participant_legal_gate_closes_its_read_transaction_before_profile_creation(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    email = "profile-transaction@example.com"
    await _invite(database, settings, email)
    headers = await _register_verify_login(client, database, settings, email=email)

    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": "profile-transaction",
            "display_name": "Profile transaction",
            "bio": None,
            "location": None,
            "interests": [],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )

    assert created.status_code == 201, created.text
    assert created.json()["handle"] == "profile-transaction"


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

    for obsolete_field in ("is_catalogue_reviewer", "is_community_moderator"):
        rejected = await client.patch(
            f"/api/v1/admin/users/{target_id}/roles",
            headers=headers,
            json={obsolete_field: True, "closed_alpha_participant": True},
        )
        assert rejected.status_code == 422
    updated = await client.patch(
        f"/api/v1/admin/users/{target_id}/roles",
        headers=headers,
        json={
            "closed_alpha_participant": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json() == {
        "user_id": str(target_id),
        "is_site_admin": False,
        "closed_alpha_participant": True,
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


@pytest.mark.integration
async def test_owner_admin_panel_api_is_audited_and_protects_accounts(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    assert (await client.get("/api/v1/admin/users")).status_code == 401

    owner_email = "panel-owner@example.com"
    await _invite(database, settings, owner_email)
    headers = await _register_verify_login(client, database, settings, email=owner_email)
    target_id, collection_id = uuid4(), uuid4()
    now = utcnow()
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        owner.is_owner_admin = True
        owner.closed_alpha_participant = True
        session.add(
            User(
                id=target_id,
                default_collection_id=collection_id,
                email="alpha-user@example.com",
                password_hash="test-only-password-hash",
                email_verified_at=now,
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
                name="Alpha account",
                slug="alpha-account",
                is_default=True,
            )
        )
        session.add(
            Session(
                user_id=target_id,
                token_hash=b"t" * 32,
                csrf_hash=b"c" * 32,
                created_at=now,
                last_seen_at=now,
                idle_expires_at=now.replace(year=now.year + 1),
                absolute_expires_at=now.replace(year=now.year + 1),
            )
        )

    users = await client.get("/api/v1/admin/users", params={"q": "alpha-user"})
    assert users.status_code == 200
    assert users.json()["total"] == 1
    assert users.json()["users"][0]["email"] == "alpha-user@example.com"
    assert "password_hash" not in users.text

    roles = await client.patch(
        f"/api/v1/admin/users/{target_id}/roles",
        headers=headers,
        json={
            "closed_alpha_participant": True,
        },
    )
    assert roles.status_code == 200
    assert "is_catalogue_reviewer" not in roles.json()

    disabled = await client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers=headers,
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    async with database.sessions() as session:
        target_session = await session.scalar(select(Session).where(Session.user_id == target_id))
    assert target_session is not None and target_session.revoked_at is not None

    restored = await client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers=headers,
        json={"status": "active"},
    )
    assert restored.status_code == 200

    invitation = await client.post(
        "/api/v1/admin/invitations",
        headers=headers,
        json={"email": "new-alpha-user@example.com"},
    )
    assert invitation.status_code == 201
    assert "email" not in invitation.json()
    assert "digest" not in invitation.text
    invitation_id = invitation.json()["id"]
    listed = await client.get("/api/v1/admin/invitations")
    assert listed.status_code == 200
    assert any(row["id"] == invitation_id for row in listed.json()["invitations"])
    revoked = await client.delete(f"/api/v1/admin/invitations/{invitation_id}", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json()["state"] == "revoked"

    owner_id = (await client.get("/api/v1/auth/me")).json()["id"]
    assert (
        await client.patch(
            f"/api/v1/admin/users/{owner_id}/status",
            headers=headers,
            json={"status": "disabled"},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/admin/users/{owner_id}/roles",
            headers=headers,
            json={"closed_alpha_participant": False},
        )
    ).status_code == 403

    audit_response = await client.get("/api/v1/admin/audit")
    assert audit_response.status_code == 200
    actions = {event["action"] for event in audit_response.json()["events"]}
    assert {
        "owner_admin.delegated_roles_updated",
        "owner_admin.user_status_updated",
        "owner_admin.invitation_granted",
        "owner_admin.invitation_revoked",
    } <= actions

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == owner_email))
        assert owner is not None
        owner.is_owner_admin = False
        owner.is_catalogue_reviewer = True
        owner.is_community_moderator = True
    assert (await client.get("/api/v1/admin/users")).status_code == 403


@pytest.mark.integration
async def test_site_administration_is_delegated_by_owner_only(
    alpha_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = alpha_context
    email = "delegating-owner@example.com"
    await _invite(database, settings, email)
    headers = await _register_verify_login(client, database, settings, email=email)
    ids = [uuid4() for _ in range(3)]
    async with database.sessions.begin() as session:
        actor = await session.scalar(select(User).where(User.email == email))
        assert actor is not None
        actor.is_owner_admin = True
        actor_id = actor.id
        for index, uid in enumerate(ids):
            cid = uuid4()
            session.add(
                User(
                    id=uid,
                    default_collection_id=cid,
                    email=f"role-{index}@example.com",
                    password_hash="fixture",
                    email_verified_at=utcnow() if index < 2 else None,
                    status=UserStatus.ACTIVE if index < 2 else UserStatus.PENDING_VERIFICATION,
                )
            )
            await session.flush()
            session.add(
                Collection(
                    id=cid, owner_user_id=uid, name="Test", slug=f"fixture-{index}", is_default=True
                )
            )

    users = "/api/v1/admin/users"
    catalogue = "/api/v1/catalogue/authoring/overview"

    async def patch(target: object, **changes: str | bool) -> int:
        action = "status" if "status" in changes else "roles"
        res = await client.patch(f"{users}/{target}/{action}", headers=headers, json=changes)
        return res.status_code

    assert (await client.get(catalogue)).status_code == 200
    assert (await client.get(users, params={"q": "%"})).json()["total"] == 0
    assert (await client.get(users, params={"q": "ROLE-", "page_size": 2, "page": 2})).json()[
        "total"
    ] == 3
    assert await patch(ids[2], is_site_admin=True) == 409
    assert await patch(ids[0], is_site_admin=True) == 200
    assert (await client.get(f"{users}/{ids[0]}")).json()["is_site_admin"] is True
    assert await patch(ids[0], is_site_admin=False) == 200
    assert await patch(ids[0], is_site_admin=True) == 200
    async with database.sessions.begin() as session:
        actor = await session.get(User, actor_id)
        holder = await session.get(User, ids[2])
        assert actor and holder
        actor.is_site_admin, actor.is_owner_admin = True, False
        holder.is_owner_admin = True
    assert (await client.get(catalogue)).status_code == 200
    assert (await client.get(users)).status_code == 200
    assert await patch(ids[1], is_catalogue_reviewer=True) == 422
    assert await patch(ids[1], is_community_moderator=True) == 422
    assert await patch(ids[1], closed_alpha_participant=True) == 200
    assert await patch(ids[1], is_site_admin=True, closed_alpha_participant=False) == 403
    assert await patch(ids[1], is_owner_admin=True) == 422
    assert await patch(actor_id, is_site_admin=True) == 403
    for protected in (ids[0], ids[2]):
        assert await patch(protected, is_site_admin=False) == 403
        assert await patch(protected, closed_alpha_participant=True) == 403
        assert await patch(protected, status="disabled") == 403
    assert (await client.get(f"{users}/{ids[1]}")).json()["closed_alpha_participant"] is True
    assert await patch(ids[1], status="disabled") == 200
    assert await patch(ids[1], status="active") == 200
    async with database.sessions.begin() as session:
        actor = await session.get(User, actor_id)
        assert actor
        actor.is_site_admin = False
        actor.is_catalogue_reviewer = True
    assert (await client.get(users)).status_code == 403
    assert (await client.get(catalogue)).status_code == 403
    assert (await client.get("/api/v1/catalogue/review/r7-candidates")).status_code == 403
    assert await patch(ids[1], closed_alpha_participant=False) == 403
