"""Real-PostgreSQL Phase 1 identity, CSRF, tenant, transaction, and queue tests."""

import asyncio
import json
import os
import re
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import FileEmailService, SMTPEmailService
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker, claim_job, complete_job, renew_lease
from scale_model_collection.models import (
    AuditEvent,
    AuthRateLimit,
    BackgroundJob,
    Collection,
    EmailVerificationToken,
    JobStatus,
    LegalAcceptance,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import (
    decrypt_job_payload,
    encrypt_job_payload,
    token_digest,
    utcnow,
)

ORIGIN = "http://testserver"
TABLES = (
    "auth_rate_limits, audit_events, background_jobs, password_reset_tokens, "
    "email_verification_tokens, sessions, collections, users"
)


def _database_url() -> str:
    return isolated_database_url()


@pytest.fixture
async def identity_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=50,
        worker_id="test-worker",
    )
    database = Database(_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


async def _bootstrap(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    csrf = client.cookies.get("XSRF-TOKEN")
    assert csrf
    return {"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"}


async def _register(
    client: AsyncClient, email: str = "owner@example.com", locale: str = "en"
) -> dict[str, str]:
    headers = await _bootstrap(client)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": email,
            "password": "a secure password for tests",
            "preferred_locale": locale,
            "preferred_currency": "EUR",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert response.status_code == 202
    return headers


async def _latest_token(database: Database, settings: Settings, kind: str) -> str:
    async with database.sessions() as session:
        job = (
            (
                await session.execute(
                    select(BackgroundJob)
                    .where(BackgroundJob.kind == kind)
                    .order_by(BackgroundJob.created_at.desc())
                )
            )
            .scalars()
            .first()
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
    return parse_qs(urlparse(str(payload["link"])).query)["token"][0]


async def _verify(client: AsyncClient, database: Database, settings: Settings) -> None:
    token = await _latest_token(database, settings, "send_verification_email")
    csrf = client.cookies.get("XSRF-TOKEN")
    response = await client.post(
        "/api/v1/auth/verify-email",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
        json={"token": token},
    )
    assert response.status_code == 200


async def _login(client: AsyncClient, *, analytics_excluded: bool = False) -> None:
    csrf = client.cookies.get("XSRF-TOKEN")
    response = await client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
        json={"email": "owner@example.com", "password": "a secure password for tests"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["analytics_excluded"] is analytics_excluded


@pytest.mark.integration
async def test_site_analytics_exclusion_is_private_and_account_specific(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    async with database.sessions() as session:
        user_id = (await session.scalars(select(User.id))).one()
    other_id = uuid4()
    settings.analytics_excluded_user_ids = frozenset({user_id, other_id})
    await _login(client, analytics_excluded=True)
    me = await client.get("/api/v1/auth/me")
    assert me.json()["analytics_excluded"] is True
    assert str(other_id) not in me.text
    settings.analytics_excluded_user_ids = frozenset({other_id})
    assert (await client.get("/api/v1/auth/me")).json()["analytics_excluded"] is False


@pytest.mark.integration
@pytest.mark.parametrize("header", ["Origin", "Referer"])
@pytest.mark.parametrize("value", ["http://[", "http://[::1"])
async def test_malformed_origin_or_referer_rejects_registration_without_mutation(
    identity_context: tuple[AsyncClient, Database, Settings], header: str, value: str
) -> None:
    _, database, settings = identity_context
    app = create_app(settings, database)
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url=ORIGIN
    ) as anonymous:
        headers = await _bootstrap(anonymous)
        headers.pop("Origin")
        headers[header] = value
        if header == "Origin":
            # An invalid Origin must not silently fall back to a valid Referer.
            headers["Referer"] = f"{ORIGIN}/en/register"
        response = await anonymous.post(
            "/api/v1/auth/register",
            headers=headers,
            json={
                "email": "denied-registration@example.com",
                "password": "a secure password for tests",
                "preferred_locale": "en",
                "terms_version": "2026-11-17",
                "accept_terms": True,
                "privacy_policy_version": "2026-11-17",
                "acknowledge_privacy_policy": True,
            },
        )
    assert response.status_code == 403
    assert response.json() == {"detail": {"code": "AUTH_ORIGIN_INVALID"}}
    async with database.sessions() as observer:
        for model in (
            User,
            Collection,
            LegalAcceptance,
            EmailVerificationToken,
            Session,
            BackgroundJob,
            AuditEvent,
            AuthRateLimit,
        ):
            assert await observer.scalar(select(func.count()).select_from(model)) == 0


@pytest.mark.integration
async def test_registration_is_atomic_and_creates_one_default_collection(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _ = identity_context
    await _register(client, "  Owner@Example.COM ")
    duplicate = await client.post(
        "/api/v1/auth/register",
        headers={
            "Origin": ORIGIN,
            "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN"),
            "Content-Type": "application/json",
        },
        json={
            "email": "owner@example.com",
            "password": "another valid test password",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert duplicate.status_code == 202
    async with database.sessions() as session:
        users = await session.scalar(select(func.count()).select_from(User))
        collections = await session.scalar(select(func.count()).select_from(Collection))
        jobs = await session.scalar(select(func.count()).select_from(BackgroundJob))
        user = (await session.execute(select(User))).scalar_one()
        default = (await session.execute(select(Collection))).scalar_one()
        acceptances = (
            (await session.execute(select(LegalAcceptance).order_by(LegalAcceptance.document_type)))
            .scalars()
            .all()
        )
    assert (users, collections, jobs) == (1, 1, 1)
    assert user.email == "owner@example.com"
    assert user.status == UserStatus.PENDING_VERIFICATION
    assert default.name == "My Collection" and default.is_default
    assert [row.document_type for row in acceptances] == ["privacy_notice", "terms"]
    assert {(row.document_type, row.document_version) for row in acceptances} == {
        ("privacy_notice", "2026-11-17"),
        ("terms", "2026-11-17"),
    }
    assert all(row.user_id == user.id and row.accepted_at is not None for row in acceptances)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("accept_terms", False),
        ("acknowledge_privacy_policy", False),
        ("terms_version", "2026-10-17"),
        ("privacy_policy_version", "2026-11-10"),
    ],
)
async def test_registration_rejects_missing_or_wrong_current_legal_acceptance(
    identity_context: tuple[AsyncClient, Database, Settings], field: str, value: object
) -> None:
    client, database, _ = identity_context
    headers = await _bootstrap(client)
    payload: dict[str, object] = {
        "email": "legal-boundary@example.com",
        "password": "a secure password for tests",
        "preferred_locale": "en",
        "preferred_currency": "EUR",
        "terms_version": "2026-11-17",
        "accept_terms": True,
        "privacy_policy_version": "2026-11-17",
        "acknowledge_privacy_policy": True,
    }
    payload[field] = value

    response = await client.post("/api/v1/auth/register", headers=headers, json=payload)

    assert response.status_code == 422
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(User)) == 0
        assert await session.scalar(select(func.count()).select_from(LegalAcceptance)) == 0


@pytest.mark.integration
async def test_russian_registration_persists_localized_default_name(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, _ = identity_context
    headers = await _bootstrap(client)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "ru-owner@example.com",
            "password": "a secure password for tests",
            "preferred_locale": "ru",
            "preferred_currency": "RUB",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert response.status_code == 202
    async with database.sessions() as session:
        collection = (await session.execute(select(Collection))).scalar_one()
    assert collection.name == "Моя коллекция"


@pytest.mark.integration
async def test_authenticated_locale_preference_update_is_csrf_protected_and_persisted(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)

    rejected = await client.patch("/api/v1/auth/me/locale", json={"preferred_locale": "ru"})
    assert rejected.status_code == 403

    csrf = client.cookies.get("XSRF-TOKEN")
    updated = await client.patch(
        "/api/v1/auth/me/locale",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
        json={"preferred_locale": "ru"},
    )
    assert updated.status_code == 200
    assert updated.json() == {"code": "AUTH_LOCALE_UPDATED"}
    assert (await client.get("/api/v1/auth/me")).json()["preferred_locale"] == "ru"

    invalid = await client.patch(
        "/api/v1/auth/me/locale",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
        json={"preferred_locale": "de"},
    )
    assert invalid.status_code == 422


@pytest.mark.integration
async def test_account_onboarding_state_is_csrf_protected_and_persisted(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)

    initial = await client.get("/api/v1/account/onboarding")
    assert initial.status_code == 200
    assert initial.json() == {"version": 1, "outcome": None, "completed_at": None}

    rejected = await client.put(
        "/api/v1/account/onboarding",
        json={"version": 1, "outcome": "skipped"},
    )
    assert rejected.status_code == 403

    csrf = client.cookies.get("XSRF-TOKEN")
    headers = {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": csrf,
        "Content-Type": "application/json",
    }
    updated = await client.put(
        "/api/v1/account/onboarding",
        headers=headers,
        json={"version": 1, "outcome": "skipped"},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 1
    assert updated.json()["outcome"] == "skipped"
    assert updated.json()["completed_at"] is not None

    repeated = await client.put(
        "/api/v1/account/onboarding",
        headers=headers,
        json={"version": 1, "outcome": "skipped"},
    )
    assert repeated.status_code == 200
    assert repeated.json() == updated.json()
    assert (await client.get("/api/v1/account/onboarding")).json() == updated.json()


@pytest.mark.integration
async def test_verification_login_session_csrf_logout_and_tenant_boundary(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    guest = await client.get("/api/v1/auth/csrf")
    assert guest.status_code == 200
    assert guest.headers["X-OMA-Guest"] == "1"
    assert "no-store" in guest.headers["Cache-Control"]
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)
    assert client.cookies.get(settings.session_cookie_name)
    session_csrf = client.cookies.get("XSRF-TOKEN")
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    collection_id = me.json()["default_collection_id"]
    own = await client.get(f"/api/v1/auth/collections/{collection_id}")
    assert own.status_code == 200
    signed_in = await client.get("/api/v1/auth/csrf")
    assert signed_in.status_code == 200
    assert "X-OMA-Guest" not in signed_in.headers
    session_csrf = client.cookies.get("XSRF-TOKEN")
    second_client = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        await _register(second_client, "other@example.com")
        async with database.sessions() as session:
            foreign_collection_id = (
                await session.execute(
                    select(Collection.id)
                    .join(User, User.id == Collection.owner_user_id)
                    .where(User.email == "other@example.com")
                )
            ).scalar_one()
        foreign = await client.get(f"/api/v1/auth/collections/{foreign_collection_id}")
        assert foreign.status_code == 404
        async with database.sessions.begin() as session:
            result = await session.execute(
                update(Collection)
                .where(
                    Collection.id == foreign_collection_id,
                    Collection.owner_user_id == me.json()["id"],
                )
                .values(name="must not change")
            )
            assert result.rowcount == 0
    finally:
        await second_client.aclose()

    missing_csrf = await client.post(
        "/api/v1/auth/logout",
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
        json={},
    )
    wrong_origin = await client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "https://evil.example",
            "X-XSRF-TOKEN": session_csrf,
            "Content-Type": "application/json",
        },
        json={},
    )
    malformed_origin = await client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": f"{ORIGIN}/not-an-origin",
            "Referer": f"{ORIGIN}/account",
            "X-XSRF-TOKEN": session_csrf,
            "Content-Type": "application/json",
        },
        json={},
    )
    wrong_referer = await client.post(
        "/api/v1/auth/logout",
        headers={
            "Referer": "https://evil.example/account",
            "X-XSRF-TOKEN": session_csrf,
            "Content-Type": "application/json",
        },
        json={},
    )
    assert missing_csrf.status_code == 403
    assert wrong_origin.status_code == 403
    assert malformed_origin.status_code == 403
    assert wrong_referer.status_code == 403

    logout = await client.post(
        "/api/v1/auth/logout",
        headers={
            "Referer": f"{ORIGIN}/account",
            "X-XSRF-TOKEN": session_csrf,
            "Content-Type": "application/json",
        },
        json={},
    )
    assert logout.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    anonymous_csrf = client.cookies.get("XSRF-TOKEN")
    assert anonymous_csrf
    register_after_logout = await client.post(
        "/api/v1/auth/register",
        headers={
            "Origin": ORIGIN,
            "X-XSRF-TOKEN": anonymous_csrf,
            "Content-Type": "application/json",
        },
        json={
            "email": "after-logout@example.com",
            "password": "a secure password for tests",
            "preferred_locale": "en",
            "terms_version": "2026-11-17",
            "accept_terms": True,
            "privacy_policy_version": "2026-11-17",
            "acknowledge_privacy_policy": True,
        },
    )
    assert register_after_logout.status_code == 202


@pytest.mark.integration
async def test_password_reset_is_single_use_and_revokes_sessions(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)
    old_session = client.cookies.get("smc-session")

    reset_client = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        headers = await _bootstrap(reset_client)
        requested = await reset_client.post(
            "/api/v1/auth/request-password-reset",
            headers=headers,
            json={"email": "owner@example.com"},
        )
        assert requested.status_code == 202
        token = await _latest_token(database, settings, "send_password_reset_email")
        reset = await reset_client.post(
            "/api/v1/auth/reset-password",
            headers=headers,
            json={"token": token, "password": "the replacement password"},
        )
        assert reset.status_code == 200
        reused = await reset_client.post(
            "/api/v1/auth/reset-password",
            headers=headers,
            json={"token": token, "password": "the replacement password"},
        )
        assert reused.status_code == 400
    finally:
        await reset_client.aclose()
    client.cookies.set("smc-session", old_session)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.integration
async def test_expired_and_disabled_sessions_are_rejected(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)
    async with database.sessions.begin() as session:
        await session.execute(
            update(Session).values(absolute_expires_at=utcnow() - timedelta(seconds=1))
        )
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    client.cookies.clear()
    await _bootstrap(client)
    await _login(client)
    async with database.sessions.begin() as session:
        await session.execute(update(User).values(status=UserStatus.DISABLED))
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.integration
async def test_database_default_constraint_and_competing_job_claims(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    async with database.sessions() as session:
        user_id = (await session.execute(select(User.id))).scalar_one()
        session.add(
            Collection(
                owner_user_id=user_id,
                name="Second default",
                slug="second-default",
                is_default=True,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

    async def claim(worker: str):
        async with database.sessions.begin() as session:
            return await claim_job(
                session, worker_id=worker, lease_seconds=settings.worker_lease_seconds
            )

    first, second = await asyncio.gather(claim("worker-a"), claim("worker-b"))
    claimed = [job for job in (first, second) if job is not None]
    assert len(claimed) == 1
    job = claimed[0]
    async with database.sessions.begin() as session:
        old_expiry = await session.scalar(
            select(BackgroundJob.lease_expires_at).where(BackgroundJob.id == job.id)
        )
        assert await renew_lease(
            session,
            job_id=job.id,
            worker_id="worker-a" if first is not None else "worker-b",
            lease_token=job.lease_token,
            lease_seconds=settings.worker_lease_seconds,
        )
        renewed_expiry = await session.scalar(
            select(BackgroundJob.lease_expires_at).where(BackgroundJob.id == job.id)
        )
        assert old_expiry is not None and renewed_expiry is not None
        assert renewed_expiry >= old_expiry
    async with database.sessions.begin() as session:
        await session.execute(
            update(BackgroundJob)
            .where(BackgroundJob.id == job.id)
            .values(lease_expires_at=utcnow() - timedelta(seconds=1))
        )
    async with database.sessions.begin() as session:
        reclaimed = await claim_job(
            session, worker_id="worker-c", lease_seconds=settings.worker_lease_seconds
        )
    assert (
        reclaimed is not None
        and reclaimed.id == job.id
        and reclaimed.lease_token != job.lease_token
    )
    async with database.sessions.begin() as session:
        stale_result = await complete_job(
            session, job=job, worker_id="worker-a", provider_message_id="never"
        )
    assert not stale_result
    async with database.sessions.begin() as session:
        assert await complete_job(
            session, job=reclaimed, worker_id="worker-c", provider_message_id="accepted"
        )


@pytest.mark.integration
async def test_token_expiry_and_malformed_csrf_fail_closed(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    token = await _latest_token(database, settings, "send_verification_email")
    async with database.sessions.begin() as session:
        await session.execute(
            update(EmailVerificationToken).values(expires_at=utcnow() - timedelta(seconds=1))
        )
    csrf = client.cookies.get("XSRF-TOKEN")
    expired = await client.post(
        "/api/v1/auth/verify-email",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
        json={"token": token},
    )
    assert expired.status_code == 400
    malformed = await client.post(
        "/api/v1/auth/verify-email",
        headers={"Origin": ORIGIN, "X-XSRF-TOKEN": "wrong", "Content-Type": "application/json"},
        json={"token": "x" * 30},
    )
    assert malformed.status_code == 403


@pytest.mark.integration
async def test_pending_and_invalid_login_and_unambiguous_verification_resend(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    first_token = await _latest_token(database, settings, "send_verification_email")
    csrf = client.cookies.get("XSRF-TOKEN")
    headers = {"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"}
    pending = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "owner@example.com", "password": "a secure password for tests"},
    )
    wrong = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "owner@example.com", "password": "the wrong password is here"},
    )
    unknown = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "unknown@example.com", "password": "the wrong password is here"},
    )
    assert pending.status_code == 403
    assert wrong.status_code == 401 and unknown.status_code == 401

    resend = await client.post(
        "/api/v1/auth/resend-verification",
        headers=headers,
        json={"email": "owner@example.com"},
    )
    assert resend.status_code == 202
    second_token = await _latest_token(database, settings, "send_verification_email")
    assert second_token != first_token
    old = await client.post(
        "/api/v1/auth/verify-email", headers=headers, json={"token": first_token}
    )
    current = await client.post(
        "/api/v1/auth/verify-email", headers=headers, json={"token": second_token}
    )
    repeated = await client.post(
        "/api/v1/auth/verify-email", headers=headers, json={"token": second_token}
    )
    assert old.status_code == 400
    assert current.status_code == repeated.status_code == 200
    assert current.json() == {"code": "AUTH_EMAIL_VERIFIED"}
    assert repeated.json() == {"code": "AUTH_EMAIL_VERIFIED", "already_verified": True}


@pytest.mark.integration
async def test_failed_login_rate_limit_survives_authentication_rollbacks(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    settings.auth_rate_limit_count = 2
    csrf = client.cookies.get("XSRF-TOKEN")
    headers = {"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"}
    statuses = []
    for _ in range(3):
        response = await client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": "owner@example.com", "password": "the wrong password is here"},
        )
        statuses.append(response.status_code)
    assert statuses == [401, 401, 429]


@pytest.mark.integration
async def test_concurrent_resend_leaves_one_live_token_and_verification_is_idempotent(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    app = create_app(settings, database)
    first = AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
    second = AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN)
    try:
        first_headers, second_headers = await asyncio.gather(_bootstrap(first), _bootstrap(second))
        responses = await asyncio.gather(
            first.post(
                "/api/v1/auth/resend-verification",
                headers=first_headers,
                json={"email": "owner@example.com"},
            ),
            second.post(
                "/api/v1/auth/resend-verification",
                headers=second_headers,
                json={"email": "owner@example.com"},
            ),
        )
        assert [response.status_code for response in responses] == [202, 202]
        async with database.sessions() as session:
            live_count = await session.scalar(
                select(func.count())
                .select_from(EmailVerificationToken)
                .where(
                    EmailVerificationToken.used_at.is_(None),
                    EmailVerificationToken.invalidated_at.is_(None),
                )
            )
        assert live_count == 1

        token = await _latest_token(database, settings, "send_verification_email")
        verified = await asyncio.gather(
            first.post("/api/v1/auth/verify-email", headers=first_headers, json={"token": token}),
            second.post("/api/v1/auth/verify-email", headers=second_headers, json={"token": token}),
        )
        assert [response.status_code for response in verified] == [200, 200]
        assert sorted(response.json().get("already_verified", False) for response in verified) == [
            False,
            True,
        ]
    finally:
        await first.aclose()
        await second.aclose()


@pytest.mark.integration
async def test_logout_all_revokes_other_sessions_and_idle_expiry_is_recorded(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)
    second = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        await _bootstrap(second)
        await _login(second)
        csrf = client.cookies.get("XSRF-TOKEN")
        logout_all = await client.post(
            "/api/v1/auth/logout-all",
            headers={"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"},
            json={},
        )
        assert logout_all.status_code == 200
        assert (await second.get("/api/v1/auth/me")).status_code == 401
        anonymous_csrf = client.cookies.get("XSRF-TOKEN")
        assert anonymous_csrf
        register_after_logout_all = await client.post(
            "/api/v1/auth/register",
            headers={
                "Origin": ORIGIN,
                "X-XSRF-TOKEN": anonymous_csrf,
                "Content-Type": "application/json",
            },
            json={
                "email": "after-logout-all@example.com",
                "password": "a secure password for tests",
                "preferred_locale": "en",
                "terms_version": "2026-11-17",
                "accept_terms": True,
                "privacy_policy_version": "2026-11-17",
                "acknowledge_privacy_policy": True,
            },
        )
        assert register_after_logout_all.status_code == 202
    finally:
        await second.aclose()

    client.cookies.clear()
    await _bootstrap(client)
    await _login(client)
    raw_session = client.cookies.get(settings.session_cookie_name)
    async with database.sessions.begin() as session:
        await session.execute(
            update(Session)
            .where(Session.token_hash == token_digest(raw_session))
            .values(idle_expires_at=utcnow() - timedelta(seconds=1))
        )
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    async with database.sessions() as session:
        revoked_at = await session.scalar(
            select(Session.revoked_at).where(Session.token_hash == token_digest(raw_session))
        )
    assert revoked_at is not None


@pytest.mark.integration
async def test_registration_failure_rolls_back_user_collection_token_and_job(
    identity_context: tuple[AsyncClient, Database, Settings], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, database, _ = identity_context
    from scale_model_collection.api import auth as auth_api

    async def fail_issue(*args: object, **kwargs: object) -> None:
        raise RuntimeError("synthetic queue creation failure")

    monkeypatch.setattr(auth_api, "issue_verification", fail_issue)
    headers = await _bootstrap(client)
    with pytest.raises(RuntimeError, match="synthetic queue"):
        await client.post(
            "/api/v1/auth/register",
            headers=headers,
            json={
                "email": "rollback@example.com",
                "password": "a safe transactional password",
                "terms_version": "2026-11-17",
                "accept_terms": True,
                "privacy_policy_version": "2026-11-17",
                "acknowledge_privacy_policy": True,
            },
        )
    async with database.sessions() as session:
        counts = [
            await session.scalar(select(func.count()).select_from(table))
            for table in (User, Collection, EmailVerificationToken, BackgroundJob)
        ]
    assert counts == [0, 0, 0, 0]


@pytest.mark.integration
async def test_concurrent_same_email_registration_creates_one_account(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    _, database, settings = identity_context
    app = create_app(settings, database)

    async def attempt() -> int:
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            headers = await _bootstrap(client)
            response = await client.post(
                "/api/v1/auth/register",
                headers=headers,
                json={
                    "email": "race@example.com",
                    "password": "a concurrent safe password",
                    "terms_version": "2026-11-17",
                    "accept_terms": True,
                    "privacy_policy_version": "2026-11-17",
                    "acknowledge_privacy_policy": True,
                },
            )
            return response.status_code

    assert await asyncio.gather(attempt(), attempt()) == [202, 202]
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(User)) == 1
        assert await session.scalar(select(func.count()).select_from(Collection)) == 1
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 1


@pytest.mark.integration
async def test_worker_processes_auth_email_once_and_erases_sensitive_payload(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)

    class RecordingEmailService:
        def __init__(self) -> None:
            self.intents: list[str] = []

        async def send_verification_email(self, command) -> str:
            self.intents.append(str(command.intent_id))
            return "provider-message"

        async def send_password_reset_email(self, command) -> str:
            raise AssertionError("unexpected reset email")

    email = RecordingEmailService()
    worker = Worker(database.sessions, settings, email)
    assert await worker.run_once()
    assert not await worker.run_once()
    async with database.sessions() as session:
        job = (await session.execute(select(BackgroundJob))).scalar_one()
    assert job.status == JobStatus.SUCCEEDED
    assert job.payload_encrypted is None
    assert len(email.intents) == 1


@pytest.mark.integration
async def test_local_file_verification_link_verifies_and_allows_login(
    identity_context: tuple[AsyncClient, Database, Settings], tmp_path: Path
) -> None:
    client, database, settings = identity_context
    headers = await _register(client)
    worker = Worker(database.sessions, settings, FileEmailService(str(tmp_path)))

    assert await worker.run_once()
    previews = await asyncio.to_thread(lambda: list(tmp_path.glob("*.json")))
    assert len(previews) == 1
    preview_text = await asyncio.to_thread(previews[0].read_text, encoding="utf-8")
    preview = json.loads(preview_text)
    link = urlparse(preview["link"])
    token = parse_qs(link.query)["token"][0]
    assert preview["kind"] == "verification"
    assert link.path in {"/verify-email", "/en/verify-email"}
    assert token and not token.startswith('"') and not token.endswith('"')

    verified = await client.post(
        "/api/v1/auth/verify-email", headers=headers, json={"token": token}
    )
    assert verified.status_code == 200
    assert verified.json() == {"code": "AUTH_EMAIL_VERIFIED"}

    logged_in = await client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "owner@example.com", "password": "a secure password for tests"},
    )
    assert logged_in.status_code == 200


@pytest.mark.integration
async def test_local_smtp_verification_and_reset_reach_mailpit(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    if os.getenv("SMC_RUN_MAIL_TESTS") != "1":
        pytest.skip("set SMC_RUN_MAIL_TESTS=1 in the isolated automation stack")
    mailpit_url = os.getenv("SMC_MAILPIT_API_URL", "")
    if mailpit_url != "http://mailpit:8025":
        pytest.fail("mail integration must target the isolated Compose Mailpit service")

    client, database, settings = identity_context
    assert settings.email_provider == "smtp"
    recipients = {
        "en": f"mail-flow-en-{uuid4()}@example.com",
        "ru": f"mail-flow-ru-{uuid4()}@example.com",
    }
    await _register(client, recipients["en"], "en")
    headers = await _register(client, recipients["ru"], "ru")
    worker = Worker(database.sessions, settings, SMTPEmailService(settings))
    assert await worker.run_once()
    assert await worker.run_once()

    async def latest_link(recipient: str, path: str) -> str:
        async with AsyncClient(base_url=mailpit_url) as mailpit:
            for _ in range(20):
                response = await mailpit.get(
                    "/view/latest.txt", params={"query": f"to:{recipient}"}
                )
                if response.status_code == 200:
                    links = re.findall(r"http://[^\s]+", response.text)
                    matches = [link for link in links if urlparse(link).path.endswith(path)]
                    if matches:
                        return matches[0]
                await asyncio.sleep(0.1)
        raise AssertionError(f"Mailpit did not receive {path}")

    for locale, recipient in recipients.items():
        verification_link = await latest_link(recipient, "/verify-email")
        assert urlparse(verification_link).path == f"/{locale}/verify-email"
        verification_token = parse_qs(urlparse(verification_link).query)["token"][0]
        verified = await client.post(
            "/api/v1/auth/verify-email", headers=headers, json={"token": verification_token}
        )
        assert verified.status_code == 200

    for locale, recipient in recipients.items():
        reset_requested = await client.post(
            "/api/v1/auth/request-password-reset",
            headers=headers,
            json={"email": recipient},
        )
        assert reset_requested.status_code == 202
        assert await worker.run_once()
        reset_link = await latest_link(recipient, "/reset-password")
        assert urlparse(reset_link).path == f"/{locale}/reset-password"
        assert parse_qs(urlparse(reset_link).query)["token"][0]


@pytest.mark.integration
async def test_worker_discards_expired_auth_email_without_delivery(
    identity_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = identity_context
    await _register(client)

    async with database.sessions.begin() as session:
        job = (await session.execute(select(BackgroundJob))).scalar_one()
        assert job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
        payload["expires_at"] = (utcnow() - timedelta(seconds=1)).isoformat()
        job.payload_encrypted = encrypt_job_payload(payload, job_id=str(job.id), settings=settings)

    class NoDeliveryEmailService:
        async def send_verification_email(self, command) -> str:
            raise AssertionError("expired verification email must not be delivered")

        async def send_password_reset_email(self, command) -> str:
            raise AssertionError("expired reset email must not be delivered")

    worker = Worker(database.sessions, settings, NoDeliveryEmailService())
    assert await worker.run_once()
    async with database.sessions() as session:
        job = (await session.execute(select(BackgroundJob))).scalar_one()
    assert job.status == JobStatus.DEAD
    assert job.payload_encrypted is None
    assert job.last_error_summary == "authentication email intent expired"
