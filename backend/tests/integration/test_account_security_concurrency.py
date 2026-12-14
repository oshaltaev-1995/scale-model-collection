"""Real PostgreSQL races at the account credential and public-capability boundaries."""

import asyncio
from datetime import timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text, update
from tests.integration.test_account_settings import NEW_PASSWORD, PASSWORD, headers, ready
from tests.integration.test_identity import ORIGIN, _bootstrap, _latest_token, _login, _register

from scale_model_collection.api import account_settings as account_api
from scale_model_collection.api import auth as auth_api
from scale_model_collection.auth import issue_password_reset
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AccountDeletionRequest,
    AccountEmailChange,
    AuditEvent,
    BackgroundJob,
    EmailVerificationToken,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import decrypt_job_payload, hash_password, utcnow

pytest_plugins = "tests.integration.test_identity"


async def wait_for_blocked_request(database: Database, blocking_pid: int) -> None:
    """Observe an actual PostgreSQL lock wait instead of relying on task timing."""
    async with asyncio.timeout(5):
        while True:
            async with database.sessions() as observer:
                blocked = await observer.scalar(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                        "WHERE :blocking_pid = ANY(pg_blocking_pids(pid)))"
                    ),
                    {"blocking_pid": blocking_pid},
                )
            if blocked:
                return
            await asyncio.sleep(0.01)


@pytest.mark.integration
@pytest.mark.parametrize("cookie_kind", ["revoked", "unknown"])
@pytest.mark.parametrize("action", ["confirm_email", "recover"])
async def test_public_actions_allow_anonymous_csrf_with_stale_session_cookie(
    identity_context, cookie_kind, action
):
    owner = await ready(identity_context)
    _, database, settings = identity_context
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as stale:
        await _bootstrap(stale)
        await _login(stale)
        if action == "recover":
            response = await owner.post(
                "/api/v1/account/deletion",
                headers=headers(owner),
                json={"current_password": PASSWORD, "confirm": True},
            )
            assert response.status_code == 202
            token = await _latest_token(database, settings, "send_account_deletion_email")
        else:
            assert (
                await owner.post(
                    "/api/v1/account/email-change",
                    headers=headers(owner),
                    json={"current_password": PASSWORD, "email": "new@example.com"},
                )
            ).status_code == 202
            first = await _latest_token(database, settings, "send_email_change_email")
            assert (
                await owner.post(
                    "/api/v1/account/email-change/confirm",
                    headers=headers(owner),
                    json={"token": first},
                )
            ).status_code == 200
            await _bootstrap(owner)
            assert (
                await owner.post(
                    "/api/v1/auth/login",
                    headers=headers(owner),
                    json={"email": "new@example.com", "password": PASSWORD},
                )
            ).status_code == 200
            assert (
                await owner.post(
                    "/api/v1/account/email-change",
                    headers=headers(owner),
                    json={"current_password": PASSWORD, "email": "final@example.com"},
                )
            ).status_code == 202
            token = await _latest_token(database, settings, "send_email_change_email")
        if cookie_kind == "unknown":
            stale.cookies.set(
                settings.session_cookie_name, "unrecognised-session", domain="testserver.local"
            )
        old_cookie = stale.cookies.get(settings.session_cookie_name)
        await _bootstrap(stale)
        assert stale.cookies.get(settings.session_cookie_name) == old_cookie
        if action == "recover":
            assert (
                await stale.post(
                    "/api/v1/account/deletion/status",
                    headers=headers(stale),
                    json={"token": token},
                )
            ).status_code == 200
            response = await stale.post(
                "/api/v1/account/deletion/cancel",
                headers=headers(stale),
                json={"token": token},
            )
        else:
            response = await stale.post(
                "/api/v1/account/email-change/confirm",
                headers=headers(stale),
                json={"token": token},
            )
        assert response.status_code == 200
        assert (await stale.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.integration
@pytest.mark.parametrize("change", ["password", "email", "deletion"])
async def test_account_change_waits_for_inflight_login_and_revokes_its_new_session(
    identity_context, monkeypatch, change
):
    owner = await ready(identity_context)
    _, database, settings = identity_context
    if change == "email":
        assert (
            await owner.post(
                "/api/v1/account/email-change",
                headers=headers(owner),
                json={"current_password": PASSWORD, "email": "new@example.com"},
            )
        ).status_code == 202
        token = await _latest_token(database, settings, "send_email_change_email")
    reached_session_creation = asyncio.Event()
    release_login = asyncio.Event()
    original_create_session = auth_api.create_session
    login_pid = 0

    async def delayed_create_session(user, session, configuration):
        nonlocal login_pid
        login_pid = await session.scalar(text("SELECT pg_backend_pid()"))
        reached_session_creation.set()
        await release_login.wait()
        return await original_create_session(user, session, configuration)

    monkeypatch.setattr(auth_api, "create_session", delayed_create_session)
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as incoming:
        await _bootstrap(incoming)
        login_task = asyncio.create_task(
            incoming.post(
                "/api/v1/auth/login",
                headers=headers(incoming),
                json={"email": "owner@example.com", "password": PASSWORD},
            )
        )
        tasks = [login_task]
        try:
            await asyncio.wait_for(reached_session_creation.wait(), timeout=5)
            if change == "password":
                path = "/api/v1/account/password"
                payload = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
            elif change == "email":
                path = "/api/v1/account/email-change/confirm"
                payload = {"token": token}
            else:
                path = "/api/v1/account/deletion"
                payload = {"current_password": PASSWORD, "confirm": True}
            change_task = asyncio.create_task(
                owner.post(path, headers=headers(owner), json=payload)
            )
            tasks.append(change_task)
            await wait_for_blocked_request(database, login_pid)
            assert not change_task.done()
            release_login.set()
            login_response, change_response = await asyncio.wait_for(
                asyncio.gather(login_task, change_task), timeout=5
            )
            assert login_response.status_code == 200
            assert change_response.status_code == (202 if change == "deletion" else 200)
            assert (await incoming.get("/api/v1/auth/me")).status_code == 401
        finally:
            release_login.set()
            await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=5)


@pytest.mark.integration
@pytest.mark.parametrize("change", ["password", "email", "deletion"])
async def test_waiting_login_rechecks_fresh_credentials_and_account_status(
    identity_context, change
):
    await ready(identity_context)
    _, database, settings = identity_context
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as incoming:
        await _bootstrap(incoming)
        login_task = None
        try:
            async with database.sessions.begin() as locker:
                user = await locker.scalar(select(User).with_for_update())
                assert user is not None
                if change == "password":
                    user.password_hash = hash_password(NEW_PASSWORD, settings)
                elif change == "email":
                    user.email = "new@example.com"
                else:
                    user.status = UserStatus.DISABLED
                    user.deleted_at = utcnow()
                await locker.flush()
                blocking_pid = await locker.scalar(text("SELECT pg_backend_pid()"))
                login_task = asyncio.create_task(
                    incoming.post(
                        "/api/v1/auth/login",
                        headers=headers(incoming),
                        json={"email": "owner@example.com", "password": PASSWORD},
                    )
                )
                await wait_for_blocked_request(database, blocking_pid)
                assert not login_task.done()
            response = await asyncio.wait_for(login_task, timeout=5)
            assert response.status_code == (403 if change == "deletion" else 401)
            assert not incoming.cookies.get(settings.session_cookie_name)
        finally:
            if login_task is not None:
                await asyncio.wait_for(
                    asyncio.gather(login_task, return_exceptions=True), timeout=5
                )


@pytest.mark.integration
@pytest.mark.parametrize("change", ["email", "disabled", "deleted"])
async def test_waiting_password_reset_request_rechecks_requested_email_and_status(
    identity_context, change
):
    await ready(identity_context)
    _, database, settings = identity_context
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as anonymous:
        await _bootstrap(anonymous)
        reset_task = None
        try:
            async with database.sessions.begin() as locker:
                user = await locker.scalar(select(User).with_for_update())
                assert user is not None
                if change == "email":
                    user.email = "new@example.com"
                elif change == "disabled":
                    user.status = UserStatus.DISABLED
                else:
                    user.deleted_at = utcnow()
                await locker.flush()
                blocking_pid = await locker.scalar(text("SELECT pg_backend_pid()"))
                reset_task = asyncio.create_task(
                    anonymous.post(
                        "/api/v1/auth/request-password-reset",
                        headers=headers(anonymous),
                        json={"email": "owner@example.com"},
                    )
                )
                await wait_for_blocked_request(database, blocking_pid)
                assert not reset_task.done()
            response = await asyncio.wait_for(reset_task, timeout=5)
            assert response.status_code == 202
            assert response.json()["code"] == "AUTH_RESET_REQUEST_ACCEPTED"
            async with database.sessions() as observer:
                assert (
                    await observer.scalar(
                        select(func.count())
                        .select_from(BackgroundJob)
                        .where(BackgroundJob.kind == "send_password_reset_email")
                    )
                    == 0
                )
        finally:
            if reset_task is not None:
                await asyncio.wait_for(
                    asyncio.gather(reset_task, return_exceptions=True), timeout=5
                )


@pytest.mark.integration
@pytest.mark.parametrize("purpose", ["reset", "verification"])
async def test_purpose_token_redemption_waits_on_user_without_locking_token_first(
    identity_context, purpose
):
    owner, database, settings = identity_context
    if purpose == "reset":
        await ready(identity_context)
    else:
        await _register(owner)
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as anonymous:
        await _bootstrap(anonymous)
        if purpose == "reset":
            assert (
                await anonymous.post(
                    "/api/v1/auth/request-password-reset",
                    headers=headers(anonymous),
                    json={"email": "owner@example.com"},
                )
            ).status_code == 202
            token = await _latest_token(database, settings, "send_password_reset_email")
            path = "/api/v1/auth/reset-password"
            payload = {"token": token, "password": NEW_PASSWORD}
            model = PasswordResetToken
        else:
            token = await _latest_token(database, settings, "send_verification_email")
            path = "/api/v1/auth/verify-email"
            payload = {"token": token}
            model = EmailVerificationToken
        redeem_task = None
        try:
            async with database.sessions.begin() as locker:
                user = await locker.scalar(select(User).with_for_update())
                assert user is not None
                original_hash = user.password_hash
                blocking_pid = await locker.scalar(text("SELECT pg_backend_pid()"))
                redeem_task = asyncio.create_task(
                    anonymous.post(path, headers=headers(anonymous), json=payload)
                )
                await wait_for_blocked_request(database, blocking_pid)
                # Account credential changes invalidate tokens while holding User. A token-first
                # redemption would deadlock this exact opposite ordering and surface a 500.
                await asyncio.wait_for(
                    locker.execute(update(model).values(invalidated_at=utcnow())), timeout=2
                )
            response = await asyncio.wait_for(redeem_task, timeout=5)
            assert response.status_code == 400
            assert response.json()["detail"]["code"] == "AUTH_TOKEN_INVALID"
            async with database.sessions() as observer:
                user = await observer.scalar(select(User))
                assert user is not None and user.password_hash == original_hash
                assert await observer.scalar(select(model.used_at)) is None
                if purpose == "verification":
                    assert user.status == UserStatus.PENDING_VERIFICATION
                    assert user.email_verified_at is None
        finally:
            if redeem_task is not None:
                await asyncio.wait_for(
                    asyncio.gather(redeem_task, return_exceptions=True), timeout=5
                )


@pytest.mark.integration
@pytest.mark.parametrize("purpose", ["reset", "verification"])
async def test_purpose_token_expiring_during_user_lock_wait_is_not_consumed(
    identity_context, monkeypatch: pytest.MonkeyPatch, purpose: str
):
    owner, database, settings = identity_context
    if purpose == "reset":
        await ready(identity_context)
    else:
        await _register(owner)
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as anonymous:
        await _bootstrap(anonymous)
        if purpose == "reset":
            assert (
                await anonymous.post(
                    "/api/v1/auth/request-password-reset",
                    headers=headers(anonymous),
                    json={"email": "owner@example.com"},
                )
            ).status_code == 202
            token = await _latest_token(database, settings, "send_password_reset_email")
            path = "/api/v1/auth/reset-password"
            payload = {"token": token, "password": NEW_PASSWORD}
            model = PasswordResetToken
        else:
            token = await _latest_token(database, settings, "send_verification_email")
            path = "/api/v1/auth/verify-email"
            payload = {"token": token}
            model = EmailVerificationToken

        clock = utcnow()
        expires_at = clock + timedelta(seconds=30)
        async with database.sessions.begin() as setup:
            await setup.execute(update(model).values(expires_at=expires_at))
        monkeypatch.setattr(auth_api, "utcnow", lambda: clock)
        redeem_task = None
        try:
            async with database.sessions.begin() as locker:
                user = await locker.scalar(select(User).with_for_update())
                assert user is not None
                original_hash = user.password_hash
                original_status = user.status
                original_verified_at = user.email_verified_at
                blocking_pid = await locker.scalar(text("SELECT pg_backend_pid()"))
                redeem_task = asyncio.create_task(
                    anonymous.post(path, headers=headers(anonymous), json=payload)
                )
                await wait_for_blocked_request(database, blocking_pid)
                # The request started while valid, but the capability expires before
                # it acquires the authoritative user/token locks. No wall-clock sleep.
                clock = expires_at + timedelta(seconds=1)
            response = await asyncio.wait_for(redeem_task, timeout=5)
            assert response.status_code == 400
            assert response.json()["detail"]["code"] == "AUTH_TOKEN_EXPIRED"
            async with database.sessions() as observer:
                user = await observer.scalar(select(User))
                assert user is not None
                assert user.password_hash == original_hash
                assert user.status == original_status
                assert user.email_verified_at == original_verified_at
                assert await observer.scalar(select(model.used_at)) is None
                assert (
                    await observer.scalar(
                        select(func.count())
                        .select_from(Session)
                        .where(Session.revoked_at.is_not(None))
                    )
                    == 0
                )
        finally:
            if redeem_task is not None:
                await asyncio.wait_for(
                    asyncio.gather(redeem_task, return_exceptions=True), timeout=5
                )


@pytest.mark.integration
async def test_password_reset_issuer_refreshes_stale_recipient_under_user_lock(identity_context):
    await ready(identity_context)
    _, database, settings = identity_context
    async with database.sessions.begin() as stale:
        user = await stale.scalar(select(User))
        assert user is not None and user.email == "owner@example.com"
        async with database.sessions.begin() as changer:
            await changer.execute(update(User).values(email="new@example.com"))
        job = await issue_password_reset(stale, user=user, settings=settings)
        assert job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
        assert payload["recipient"] == "new@example.com"


@pytest.mark.integration
@pytest.mark.parametrize("action", ["email_confirmation", "recovery"])
async def test_account_capability_expiring_during_user_lock_wait_preserves_account(
    identity_context, monkeypatch: pytest.MonkeyPatch, action: str
):
    owner = await ready(identity_context)
    _, database, settings = identity_context
    if action == "email_confirmation":
        assert (
            await owner.post(
                "/api/v1/account/email-change",
                headers=headers(owner),
                json={"current_password": PASSWORD, "email": "new@example.com"},
            )
        ).status_code == 202
        token = await _latest_token(database, settings, "send_email_change_email")
        path = "/api/v1/account/email-change/confirm"
        model = AccountEmailChange
        expected_code = "ACCOUNT_TOKEN_EXPIRED"
    else:
        assert (
            await owner.post(
                "/api/v1/account/deletion",
                headers=headers(owner),
                json={"current_password": PASSWORD, "confirm": True},
            )
        ).status_code == 202
        token = await _latest_token(database, settings, "send_account_deletion_email")
        path = "/api/v1/account/deletion/cancel"
        model = AccountDeletionRequest
        expected_code = "ACCOUNT_DELETION_EXPIRED"

    clock = utcnow()
    expires_at = clock + timedelta(seconds=30)
    async with database.sessions.begin() as setup:
        if action == "email_confirmation":
            await setup.execute(update(AccountEmailChange).values(expires_at=expires_at))
        else:
            requested_at = expires_at - timedelta(days=30)
            await setup.execute(
                update(AccountDeletionRequest).values(
                    requested_at=requested_at, purge_after=expires_at
                )
            )
            await setup.execute(update(User).values(deleted_at=requested_at))
    monkeypatch.setattr(account_api, "utcnow", lambda: clock)

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    ) as anonymous:
        await _bootstrap(anonymous)
        command = None
        try:
            async with database.sessions.begin() as locker:
                user = await locker.scalar(select(User).with_for_update())
                assert user is not None
                original_identity = (user.email, user.status, user.deleted_at, user.password_hash)
                original_audit_count = await locker.scalar(
                    select(func.count()).select_from(AuditEvent)
                )
                original_revoked_count = await locker.scalar(
                    select(func.count()).select_from(Session).where(Session.revoked_at.is_not(None))
                )
                blocking_pid = await locker.scalar(text("SELECT pg_backend_pid()"))
                command = asyncio.create_task(
                    anonymous.post(path, headers=headers(anonymous), json={"token": token})
                )
                await wait_for_blocked_request(database, blocking_pid)
                clock = expires_at + timedelta(seconds=1)
            response = await asyncio.wait_for(command, timeout=5)
            assert response.status_code == 400
            assert response.json()["detail"]["code"] == expected_code
            async with database.sessions() as observer:
                user = await observer.scalar(select(User))
                assert user is not None
                assert (
                    user.email,
                    user.status,
                    user.deleted_at,
                    user.password_hash,
                ) == original_identity
                record = await observer.scalar(select(model))
                assert record is not None
                if action == "email_confirmation":
                    assert record.used_at is None
                else:
                    assert record.cancelled_at is None
                assert (
                    await observer.scalar(select(func.count()).select_from(AuditEvent))
                    == original_audit_count
                )
                assert (
                    await observer.scalar(
                        select(func.count())
                        .select_from(Session)
                        .where(Session.revoked_at.is_not(None))
                    )
                    == original_revoked_count
                )
        finally:
            if command is not None:
                await asyncio.wait_for(asyncio.gather(command, return_exceptions=True), timeout=5)
