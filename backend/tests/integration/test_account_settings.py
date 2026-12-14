"""Synthetic-account regressions on an explicitly isolated PostgreSQL target."""

import asyncio
from datetime import timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, update
from tests.integration.test_identity import (
    ORIGIN,
    _bootstrap,
    _latest_token,
    _login,
    _register,
    _verify,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.email import FileEmailService
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    AccountDeletionRequest,
    AccountEmailChange,
    AuthRateLimit,
    BackgroundJob,
    Collection,
    LegalAcceptance,
    User,
)
from scale_model_collection.security import decrypt_job_payload, utcnow

pytest_plugins = "tests.integration.test_identity"
PASSWORD = "a secure password for tests"
NEW_PASSWORD = "another secure password for tests"


def headers(client: AsyncClient) -> dict[str, str]:
    return {
        "Origin": ORIGIN,
        "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", ""),
        "Content-Type": "application/json",
    }


async def ready(context: tuple[AsyncClient, Database, Settings]) -> AsyncClient:
    client, database, settings = context
    await _register(client)
    await _verify(client, database, settings)
    await _login(client)
    return client


@pytest.mark.integration
async def test_profile_is_private_strict_and_csrf_protected(identity_context):
    client = await ready(identity_context)
    assert (
        await client.patch("/api/v1/account/profile", json={"account_name": "Mila"})
    ).status_code == 403
    response = await client.patch(
        "/api/v1/account/profile",
        headers=headers(client),
        json={"account_name": "  Private name  "},
    )
    assert response.status_code == 200 and response.json()["account_name"] == "Private name"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.json()["email"] == "owner@example.com"
    assert (
        await client.patch(
            "/api/v1/account/profile",
            headers=headers(client),
            json={"account_name": "x", "user_id": "foreign"},
        )
    ).status_code == 422
    client2 = AsyncClient(
        transport=ASGITransport(app=create_app(identity_context[2], identity_context[1])),
        base_url=ORIGIN,
    )
    async with client2:
        assert (await client2.get("/api/v1/account/profile")).status_code == 401
        await _register(client2, "second@example.com")
        await _verify(client2, identity_context[1], identity_context[2])
        assert (
            await client2.post(
                "/api/v1/auth/login",
                headers=headers(client2),
                json={"email": "second@example.com", "password": PASSWORD},
            )
        ).status_code == 200
        assert (await client2.get("/api/v1/account/profile")).json()["account_name"] is None


@pytest.mark.integration
@pytest.mark.parametrize("control", ["\u0085", "\u009f"])
async def test_profile_rejects_unicode_control_characters_without_rewriting_name(
    identity_context, control: str
):
    client = await ready(identity_context)
    saved = await client.patch(
        "/api/v1/account/profile",
        headers=headers(client),
        json={"account_name": "  Мила Шалтаева  "},
    )
    assert saved.status_code == 200
    assert saved.json()["account_name"] == "Мила Шалтаева"
    denied = await client.patch(
        "/api/v1/account/profile",
        headers=headers(client),
        json={"account_name": f"Private{control}name"},
    )
    assert denied.status_code == 422
    assert denied.json()["detail"]["code"] == "ACCOUNT_NAME_INVALID"
    assert (await client.get("/api/v1/account/profile")).json() == saved.json()


@pytest.mark.integration
async def test_failed_password_guesses_are_rate_limited_without_changes(identity_context):
    client = await ready(identity_context)
    identity_context[2].auth_rate_limit_count = 2
    for _ in range(2):
        response = await client.post(
            "/api/v1/account/password",
            headers=headers(client),
            json={"current_password": "incorrect", "new_password": NEW_PASSWORD},
        )
        assert response.status_code == 400
    response = await client.post(
        "/api/v1/account/password",
        headers=headers(client),
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 429
    async with identity_context[1].sessions() as session:
        assert (
            await session.scalar(
                select(AuthRateLimit.attempts).where(AuthRateLimit.scope == "account_sensitive")
            )
            == 2
        )
    assert (await client.get("/api/v1/auth/me")).status_code == 200


@pytest.mark.integration
async def test_password_change_keeps_current_session_revokes_other_sessions_and_pending_tokens(
    identity_context,
):
    client = await ready(identity_context)
    other = AsyncClient(
        transport=ASGITransport(app=create_app(identity_context[2], identity_context[1])),
        base_url=ORIGIN,
    )
    async with other:
        await _bootstrap(other)
        await _login(other)
        assert (
            await client.post(
                "/api/v1/account/email-change",
                headers=headers(client),
                json={"email": "new@example.com", "current_password": PASSWORD},
            )
        ).status_code == 202
        token = await _latest_token(
            identity_context[1], identity_context[2], "send_email_change_email"
        )
        assert (
            await client.post(
                "/api/v1/account/password",
                headers=headers(client),
                json={"current_password": PASSWORD, "new_password": "short"},
            )
        ).status_code == 422
        assert (
            await client.post(
                "/api/v1/account/password",
                headers=headers(client),
                json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
            )
        ).status_code == 200
        assert (await client.get("/api/v1/auth/me")).status_code == 200
        assert (await other.get("/api/v1/auth/me")).status_code == 401
        assert (
            await client.post(
                "/api/v1/account/email-change/confirm",
                headers=headers(client),
                json={"token": token},
            )
        ).status_code == 400


@pytest.mark.integration
async def test_email_change_requires_current_password_new_mail_proof_and_single_use(
    identity_context,
):
    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/email-change",
            headers=headers(client),
            json={"email": "new@example.com", "current_password": "wrong"},
        )
    ).status_code == 400
    assert (
        await client.post(
            "/api/v1/account/email-change",
            headers=headers(client),
            json={"email": "  New@Example.COM ", "current_password": PASSWORD},
        )
    ).status_code == 202
    token = await _latest_token(identity_context[1], identity_context[2], "send_email_change_email")
    profile = (await client.get("/api/v1/account/profile")).json()
    assert profile["email"] == "owner@example.com" and profile["pending_email"] == "new@example.com"
    confirmed = await client.post(
        "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": token}
    )
    assert confirmed.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    await _bootstrap(client)
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": token}
        )
    ).status_code == 400
    assert (
        await client.post(
            "/api/v1/auth/login",
            headers=headers(client),
            json={"email": "new@example.com", "password": PASSWORD},
        )
    ).status_code == 200
    assert (await client.get("/api/v1/account/profile")).json()["pending_email"] is None


@pytest.mark.integration
async def test_email_renewal_expiry_and_occupied_address_do_not_change_login(identity_context):
    client = await ready(identity_context)
    for email in ("first@example.com", "second@example.com"):
        assert (
            await client.post(
                "/api/v1/account/email-change",
                headers=headers(client),
                json={"email": email, "current_password": PASSWORD},
            )
        ).status_code == 202
        if email == "first@example.com":
            old = await _latest_token(
                identity_context[1], identity_context[2], "send_email_change_email"
            )
    current = await _latest_token(
        identity_context[1], identity_context[2], "send_email_change_email"
    )
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": old}
        )
    ).status_code == 400
    async with identity_context[1].sessions.begin() as session:
        now = utcnow()
        await session.execute(
            update(AccountEmailChange).values(
                created_at=now - timedelta(days=2), expires_at=now - timedelta(days=1)
            )
        )
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": current}
        )
    ).json()["detail"]["code"] == "ACCOUNT_TOKEN_EXPIRED"
    assert (await client.get("/api/v1/account/profile")).json()["email"] == "owner@example.com"


@pytest.mark.integration
async def test_deletion_grace_recovery_preserves_collections_consent_and_revoked_sessions(
    identity_context,
):
    client = await ready(identity_context)
    old_cookie = client.cookies.get(identity_context[2].session_cookie_name)
    before = (await client.get("/api/v1/auth/me")).json()
    response = await client.post(
        "/api/v1/account/deletion",
        headers=headers(client),
        json={"current_password": PASSWORD, "confirm": True},
    )
    assert response.status_code == 202
    token = await _latest_token(
        identity_context[1], identity_context[2], "send_account_deletion_email"
    )
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    await _bootstrap(client)
    status = await client.post(
        "/api/v1/account/deletion/status", headers=headers(client), json={"token": token}
    )
    assert status.status_code == 200
    assert status.json()["request_id"] == response.json()["request_id"]
    assert (
        await client.post("/api/v1/account/deletion/cancel", json={"token": token})
    ).status_code == 403
    recovered = await client.post(
        "/api/v1/account/deletion/cancel", headers=headers(client), json={"token": token}
    )
    assert recovered.status_code == 200
    assert (
        await client.post(
            "/api/v1/account/deletion/cancel", headers=headers(client), json={"token": token}
        )
    ).status_code == 400
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    await _login(client)
    assert (await client.get("/api/v1/auth/me")).json()["default_collection_id"] == before[
        "default_collection_id"
    ]
    async with identity_context[1].sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Collection)) == 1
        assert await session.scalar(select(func.count()).select_from(LegalAcceptance)) == 2
    assert old_cookie != client.cookies.get(identity_context[2].session_cookie_name)


@pytest.mark.integration
@pytest.mark.parametrize("reason", ["expired", "operator_hold"])
async def test_deletion_recovery_never_overrides_deadline_or_operator_hold(
    identity_context, reason
):
    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/deletion",
            headers=headers(client),
            json={"current_password": PASSWORD, "confirm": True},
        )
    ).status_code == 202
    token = await _latest_token(
        identity_context[1], identity_context[2], "send_account_deletion_email"
    )
    async with identity_context[1].sessions.begin() as session:
        record = await session.scalar(select(AccountDeletionRequest))
        user = await session.scalar(select(User))
        assert record and user
        if reason == "expired":
            record.requested_at = utcnow() - timedelta(days=31)
            record.purge_after = record.requested_at + timedelta(days=30)
            user.deleted_at = record.requested_at
        else:
            record.recovery_invalidated_at = utcnow()
    await _bootstrap(client)
    response = await client.post(
        "/api/v1/account/deletion/cancel", headers=headers(client), json={"token": token}
    )
    assert response.status_code == 400
    async with identity_context[1].sessions() as session:
        user = await session.scalar(select(User))
        assert user and user.status == "disabled" and user.deleted_at is not None


@pytest.mark.integration
async def test_new_email_intents_use_existing_worker_and_are_bound_to_erasure_owner(
    identity_context, tmp_path: Path
):
    from scale_model_collection.account_erasure import _job_belongs_to_user

    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/email-change",
            headers=headers(client),
            json={"email": "new@example.com", "current_password": PASSWORD},
        )
    ).status_code == 202
    async with identity_context[1].sessions() as session:
        job = await session.scalar(
            select(BackgroundJob).where(BackgroundJob.kind == "send_email_change_email")
        )
        user = await session.scalar(select(User))
        assert job and job.payload_encrypted and user
        payload = decrypt_job_payload(
            job.payload_encrypted, job_id=str(job.id), settings=identity_context[2]
        )
        assert payload["recipient"] != user.email
        assert payload["owner_user_id"] == str(user.id)
        assert _job_belongs_to_user(payload, user=user)
    worker = Worker(
        identity_context[1].sessions, identity_context[2], FileEmailService(str(tmp_path))
    )
    async with identity_context[1].sessions.begin() as session:
        await session.execute(
            update(BackgroundJob).values(run_after=utcnow() - timedelta(seconds=2))
        )
    for _ in range(2):
        assert await worker.run_once()

    def delivered() -> bool:
        return any('"kind": "email_change"' in path.read_text() for path in tmp_path.glob("*.json"))

    assert await asyncio.to_thread(delivered)


@pytest.mark.integration
async def test_email_uniqueness_is_checked_at_confirmation_without_enumerating_requests(
    identity_context,
):
    client = await ready(identity_context)
    other = AsyncClient(
        transport=ASGITransport(app=create_app(identity_context[2], identity_context[1])),
        base_url=ORIGIN,
    )
    async with other:
        await _register(other, "occupied@example.com")
    response = await client.post(
        "/api/v1/account/email-change",
        headers=headers(client),
        json={"email": "occupied@example.com", "current_password": PASSWORD},
    )
    assert response.status_code == 202 and response.json() == {
        "code": "ACCOUNT_EMAIL_CHANGE_REQUESTED"
    }
    token = await _latest_token(identity_context[1], identity_context[2], "send_email_change_email")
    assert (await client.get("/api/v1/account/profile")).json()[
        "pending_email"
    ] == "occupied@example.com"
    failed = await client.post(
        "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": token}
    )
    assert failed.status_code == 400 and failed.json()["detail"]["code"] == "ACCOUNT_TOKEN_INVALID"
    assert (await client.get("/api/v1/account/profile")).json()["email"] == "owner@example.com"


@pytest.mark.integration
async def test_concurrent_deletion_requests_create_exactly_one_generation(identity_context):
    client = await ready(identity_context)

    async def submit():
        return await client.post(
            "/api/v1/account/deletion",
            headers=headers(client),
            json={"current_password": PASSWORD, "confirm": True},
        )

    responses = await asyncio.gather(submit(), submit())
    assert sorted(response.status_code for response in responses) == [202, 401]
    async with identity_context[1].sessions() as session:
        assert await session.scalar(select(func.count()).select_from(AccountDeletionRequest)) == 1


@pytest.mark.integration
async def test_recovery_email_uses_durable_worker(identity_context, tmp_path: Path):
    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/deletion",
            headers=headers(client),
            json={"current_password": PASSWORD, "confirm": True},
        )
    ).status_code == 202
    worker = Worker(
        identity_context[1].sessions, identity_context[2], FileEmailService(str(tmp_path))
    )
    async with identity_context[1].sessions.begin() as session:
        await session.execute(
            update(BackgroundJob).values(run_after=utcnow() - timedelta(seconds=2))
        )
    assert await worker.run_once()
    assert await worker.run_once()

    def delivered():
        return any(
            '"kind": "account_deletion"' in path.read_text() for path in tmp_path.glob("*.json")
        )

    assert await asyncio.to_thread(delivered)


@pytest.mark.integration
async def test_existing_erasure_guard_respects_self_service_recovery_window_without_erasing(
    identity_context,
):
    from scale_model_collection.account_erasure import (
        AccountErasureRefusedError,
        ensure_account_recovery_window_elapsed,
    )

    client = await ready(identity_context)
    user_id = (await client.get("/api/v1/auth/me")).json()["id"]
    assert (
        await client.post(
            "/api/v1/account/deletion",
            headers=headers(client),
            json={"current_password": PASSWORD, "confirm": True},
        )
    ).status_code == 202
    from uuid import UUID

    async with identity_context[1].sessions() as session:
        with pytest.raises(AccountErasureRefusedError):
            await ensure_account_recovery_window_elapsed(
                session, user_id=UUID(user_id), now=utcnow()
            )
        await ensure_account_recovery_window_elapsed(
            session, user_id=UUID(user_id), now=utcnow() + timedelta(days=31)
        )
        assert await session.scalar(select(func.count()).select_from(User)) == 1


@pytest.mark.integration
async def test_later_owner_hold_invalidates_recovery_and_does_not_restore_pending_account(
    identity_context,
):
    owner = await ready(identity_context)
    async with identity_context[1].sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == "owner@example.com"))
        assert user
        user.is_owner_admin = True
    target = AsyncClient(
        transport=ASGITransport(app=create_app(identity_context[2], identity_context[1])),
        base_url=ORIGIN,
    )
    async with target:
        await _register(target, "target@example.com")
        await _verify(target, identity_context[1], identity_context[2])
        assert (
            await target.post(
                "/api/v1/auth/login",
                headers=headers(target),
                json={"email": "target@example.com", "password": PASSWORD},
            )
        ).status_code == 200
        target_id = (await target.get("/api/v1/auth/me")).json()["id"]
        assert (
            await target.post(
                "/api/v1/account/deletion",
                headers=headers(target),
                json={"current_password": PASSWORD, "confirm": True},
            )
        ).status_code == 202
        token = await _latest_token(
            identity_context[1], identity_context[2], "send_account_deletion_email"
        )
        assert (
            await owner.patch(
                f"/api/v1/admin/users/{target_id}/status",
                headers=headers(owner),
                json={"status": "active"},
            )
        ).status_code == 409
        assert (
            await owner.patch(
                f"/api/v1/admin/users/{target_id}/status",
                headers=headers(owner),
                json={"status": "disabled"},
            )
        ).status_code == 200
        await _bootstrap(target)
        assert (
            await target.post(
                "/api/v1/account/deletion/cancel", headers=headers(target), json={"token": token}
            )
        ).status_code == 400


@pytest.mark.integration
async def test_anonymous_email_confirmation_requires_csrf_and_never_uses_an_old_reset_credential(
    identity_context,
):
    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/email-change",
            headers=headers(client),
            json={"email": "new@example.com", "current_password": PASSWORD},
        )
    ).status_code == 202
    email_token = await _latest_token(
        identity_context[1], identity_context[2], "send_email_change_email"
    )
    client.cookies.clear()
    assert (
        await client.post("/api/v1/account/email-change/confirm", json={"token": email_token})
    ).status_code == 403
    await _bootstrap(client)
    assert (
        await client.post(
            "/api/v1/auth/request-password-reset",
            headers=headers(client),
            json={"email": "owner@example.com"},
        )
    ).status_code == 202
    reset_token = await _latest_token(
        identity_context[1], identity_context[2], "send_password_reset_email"
    )
    assert (
        await client.post(
            "/api/v1/auth/reset-password",
            headers=headers(client),
            json={"token": reset_token, "password": NEW_PASSWORD},
        )
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm",
            headers=headers(client),
            json={"token": email_token},
        )
    ).status_code == 400


@pytest.mark.integration
async def test_new_email_can_be_confirmed_anonymously_without_weakening_origin_checks(
    identity_context,
):
    client = await ready(identity_context)
    assert (
        await client.post(
            "/api/v1/account/email-change",
            headers=headers(client),
            json={"email": "new@example.com", "current_password": PASSWORD},
        )
    ).status_code == 202
    token = await _latest_token(identity_context[1], identity_context[2], "send_email_change_email")
    client.cookies.clear()
    await _bootstrap(client)
    wrong_origin = {**headers(client), "Origin": "https://untrusted.example.test"}
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm", headers=wrong_origin, json={"token": token}
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/account/email-change/confirm", headers=headers(client), json={"token": token}
        )
    ).status_code == 200


@pytest.mark.integration
async def test_invalid_public_tokens_consume_rate_limit_budget(identity_context):
    client = await ready(identity_context)
    client.cookies.clear()
    await _bootstrap(client)
    identity_context[2].auth_rate_limit_count = 1
    assert (
        await client.post(
            "/api/v1/account/deletion/status",
            headers=headers(client),
            json={"token": "unrecognized-token-value"},
        )
    ).status_code == 400
    assert (
        await client.post(
            "/api/v1/account/deletion/status",
            headers=headers(client),
            json={"token": "different-invalid-token-value"},
        )
    ).status_code == 429
