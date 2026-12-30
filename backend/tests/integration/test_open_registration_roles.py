"""Reopening signup must not silently restore or grant older social roles."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.integration.community_members import publish_profile
from tests.integration.test_closed_alpha_access import ORIGIN, _invite
from tests.integration.test_closed_alpha_access import alpha_context as alpha_context
from tests.integration.test_collections_items import _headers, _register_verify_login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import User


@pytest.mark.integration
@pytest.mark.parametrize("legacy", [True, False], ids=["unassigned", "revoked"])
async def test_open_signup_preserves_existing_social_access_decisions(
    alpha_context: tuple[AsyncClient, Database, Settings], legacy: bool
) -> None:
    member, database, settings = alpha_context
    account = "known-member@example.com"
    if legacy:
        # Simulate an existing verified account created before participant roles.
        settings.registration_invite_only = settings.closed_alpha_enforced = False
    else:
        await _invite(database, settings, account)
    headers = await _register_verify_login(member, database, settings, email=account)
    identity = (await member.get("/api/v1/auth/me")).json()
    assert identity["closed_alpha_participant"] is not legacy
    settings.registration_invite_only = settings.closed_alpha_enforced = True

    async def join_community(auth_headers: dict[str, str]) -> None:
        for path in ("/api/v1/follows", "/api/v1/direct-conversations"):
            blocked = await member.get(path)
            assert blocked.status_code == 403
            assert blocked.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
        await publish_profile(member, auth_headers)

    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url=ORIGIN,
    ) as admin:
        owner = "owner@example.com"
        await _invite(database, settings, owner)
        admin_headers = await _register_verify_login(admin, database, settings, email=owner)
        async with database.sessions.begin() as session:
            user = await session.scalar(select(User).where(User.email == owner))
            assert user is not None
            user.is_owner_admin = True

        endpoint = f"/api/v1/admin/users/{identity['id']}/roles"
        if not legacy:
            await join_community(headers)
            assert (await member.get("/api/v1/follows")).status_code == 200
            revoke = await admin.patch(
                endpoint, headers=admin_headers, json={"closed_alpha_participant": False}
            )
            assert revoke.status_code == 200
        assert (await member.get("/api/v1/follows")).status_code == 404
        assert (await member.post("/api/v1/auth/logout", headers=headers)).status_code == 200

        settings.registration_invite_only = False
        headers = await _headers(member)
        credentials = {"email": account, "password": "a secure password for phase two"}
        duplicate = await member.post(
            "/api/v1/auth/register",
            headers=headers,
            json={
                **credentials,
                "preferred_locale": "en",
                "preferred_currency": "EUR",
                "terms_version": "2026-11-17",
                "accept_terms": True,
                "privacy_policy_version": "2026-11-17",
                "acknowledge_privacy_policy": True,
            },
        )
        assert duplicate.status_code == 202
        again = await member.post("/api/v1/auth/login", headers=headers, json=credentials)
        assert again.status_code == 200
        assert again.json() == identity | {"closed_alpha_participant": False}
        assert (await member.get("/api/v1/collections")).status_code == 200
        assert (await member.get("/api/v1/follows")).status_code == 404
        assert (await member.get("/api/v1/direct-conversations")).status_code == 404
        assert (await member.get("/api/v1/admin/users")).status_code == 403

        grant = await admin.patch(
            endpoint, headers=admin_headers, json={"closed_alpha_participant": True}
        )
        assert grant.status_code == 200
        if legacy:
            await join_community(await _headers(member))
        assert (await member.get("/api/v1/follows")).status_code == 200
        assert (await member.get("/api/v1/direct-conversations")).status_code == 200
        assert (await member.get("/api/v1/admin/users")).status_code == 403


@pytest.mark.integration
@pytest.mark.parametrize("locale", ["ru", "en"])
async def test_open_signup_does_not_require_enabling_social_features(
    alpha_context: tuple[AsyncClient, Database, Settings], locale: str
) -> None:
    member, database, settings = alpha_context
    settings.community_network_enabled = settings.messaging_exchange_enabled = False
    settings.registration_invite_only = False
    configuration = await member.get("/api/v1/legal/configuration")
    assert configuration.json()["registration_invite_only"] is False
    await _register_verify_login(
        member, database, settings, email=f"standalone-{locale}@example.com", locale=locale
    )
    identity = (await member.get("/api/v1/auth/me")).json()
    assert identity["status"] == "active"
    assert identity["preferred_locale"] == locale
    assert identity["closed_alpha_participant"] is True
    assert identity["is_owner_admin"] is identity["is_site_admin"] is False
    assert (await member.get("/api/v1/collections")).status_code == 200
    assert (await member.get("/api/v1/community/feed/latest")).status_code == 404
    assert (await member.get("/api/v1/direct-conversations")).status_code == 404
