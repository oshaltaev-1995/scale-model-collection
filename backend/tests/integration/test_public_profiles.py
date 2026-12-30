"""P4.1 public identity, privacy, lifecycle, and authorization acceptance tests."""

from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.legal import (
    PUBLIC_PROFILE_OPTIONAL_FIELDS,
    PUBLIC_PROFILE_REQUIRED_FIELDS,
)
from scale_model_collection.models import (
    Media,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
    public_profile_consent_is_current,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def profile_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


@pytest.fixture
async def profile_reader(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> AsyncIterator[AsyncClient]:
    _, database, settings = profile_context
    app = create_app(settings, database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reader:
        await sign_in_member(reader, database, settings, email="profile_reader@example.com")
        yield reader


def _headers(client: AsyncClient) -> dict[str, str]:
    csrf = client.cookies.get("XSRF-TOKEN")
    assert csrf
    return {"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"}


def _profile_payload(handle: str = "collector-43") -> dict[str, object]:
    return {
        "handle": handle,
        "display_name": "Коллекционер 43",
        "bio": "Scale models, carefully documented.",
        "location": "Helsinki, Finland",
        "interests": ["Soviet models", "Автобусы"],
        "links": [],
        "publication_consent": {
            "version": "2026-10-17",
            "confirmed": True,
            "fields": ["handle", "display_name", "bio", "location", "interests"],
        },
    }


async def _consent_contract_state(database: Database, *, owner_id: UUID) -> tuple[bool, bool]:
    async with database.sessions() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert profile is not None
        direct = await public_profile_consent_is_current(session, profile)
        correlated = await session.scalar(
            select(PublicProfile.id).where(
                PublicProfile.id == profile.id,
                current_public_profile_consent_predicate(PublicProfile),
            )
        )
    return direct, correlated is not None


@pytest.mark.integration
async def test_publication_consent_is_separate_exact_append_only_and_revocable(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="consent-owner@example.com"
    )
    missing = _profile_payload("consent-owner")
    del missing["publication_consent"]
    assert (
        await client.post("/api/v1/public-profile", headers=headers, json=missing)
    ).status_code == 422

    mismatched = _profile_payload("consent-owner")
    mismatched["publication_consent"] = {
        "version": "2026-10-17",
        "confirmed": True,
        "fields": ["handle", "display_name"],
    }
    assert (
        await client.post("/api/v1/public-profile", headers=headers, json=mismatched)
    ).status_code == 422

    minimal = _profile_payload("consent-owner")
    minimal.update({"bio": None, "location": None, "interests": [], "links": []})
    minimal["publication_consent"] = {
        "version": "2026-10-17",
        "confirmed": True,
        "fields": ["handle", "display_name"],
    }
    created = await client.post("/api/v1/public-profile", headers=headers, json=minimal)
    assert created.status_code == 201, created.text
    assert created.json()["publication_consent_fields"] == ["display_name", "handle"]

    expanded_without_consent = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": created.json()["updated_at"],
            "location": "Moscow",
        },
    )
    assert expanded_without_consent.status_code == 422
    assert expanded_without_consent.json()["detail"]["code"] == "PUBLIC_PROFILE_CONSENT_REQUIRED"

    expanded = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": created.json()["updated_at"],
            "location": "Moscow",
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "location"],
            },
        },
    )
    assert expanded.status_code == 200, expanded.text

    revoked = await client.post(
        "/api/v1/public-profile/publication-consent/revoke", headers=headers, json={}
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "inactive"
    assert revoked.json()["publication_consent_fields"] == []
    assert (await client.get("/api/v1/public-profiles/consent-owner")).status_code == 403

    no_new_grant = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": revoked.json()["updated_at"], "active": True},
    )
    assert no_new_grant.status_code == 422
    reactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": revoked.json()["updated_at"],
            "active": True,
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "location"],
            },
        },
    )
    assert reactivated.status_code == 200, reactivated.text
    assert reactivated.json()["status"] == "active"

    async with database.sessions() as session:
        rows = (
            (
                await session.execute(
                    select(PublicProfilePublicationConsent).order_by(
                        PublicProfilePublicationConsent.created_at,
                        PublicProfilePublicationConsent.id,
                    )
                )
            )
            .scalars()
            .all()
        )
    assert [row.action for row in rows] == ["grant", "grant", "revoke", "grant"]
    assert [row.document_version for row in rows] == ["2026-10-17"] * 4


@pytest.mark.integration
async def test_public_projection_fails_closed_when_latest_consent_no_longer_allows_dissemination(
    profile_reader: AsyncClient,
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="fail-closed-owner@example.com"
    )
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json=_profile_payload("fail-closed-owner"),
    )
    assert created.status_code == 201, created.text

    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(User.id).where(User.email == "fail-closed-owner@example.com")
        )
        assert owner_id is not None
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=[],
                action="revoke",
            )
        )

    own = await client.get("/api/v1/public-profile")
    assert own.status_code == 200
    assert own.json()["publication_consent_version"] is None
    assert own.json()["publication_consent_fields"] == []
    assert (
        await profile_reader.get("/api/v1/public-profiles/fail-closed-owner")
    ).status_code == 404
    assert (
        await profile_reader.get("/api/v1/public-profiles/fail-closed-owner/content")
    ).status_code == 404

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    incomplete = await client.get("/api/v1/public-profile")
    assert incomplete.status_code == 200
    assert incomplete.json()["publication_consent_version"] is None
    assert incomplete.json()["publication_consent_fields"] == []
    assert (
        await profile_reader.get("/api/v1/public-profiles/fail-closed-owner")
    ).status_code == 404


@pytest.mark.integration
@pytest.mark.parametrize("omitted_field", sorted(PUBLIC_PROFILE_OPTIONAL_FIELDS))
async def test_direct_and_correlated_consent_checks_have_fail_closed_field_parity(
    profile_reader: AsyncClient,
    profile_context: tuple[AsyncClient, Database, Settings],
    omitted_field: str,
) -> None:
    client, database, settings = profile_context
    email = f"consent-parity-{omitted_field}@example.com"
    handle = f"consent-parity-{omitted_field}"
    headers = await _register_verify_login(client, database, settings, email=email)
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json=_profile_payload(handle),
    )
    assert created.status_code == 201, created.text

    async with database.sessions() as session:
        owner_id = await session.scalar(select(User.id).where(User.email == email))
    assert owner_id is not None
    assert await _consent_contract_state(database, owner_id=owner_id) == (True, True)

    complete_fields = PUBLIC_PROFILE_REQUIRED_FIELDS | PUBLIC_PROFILE_OPTIONAL_FIELDS
    async with database.sessions.begin() as session:
        # Legacy links still require consent and can only be cleared, not added by the API.
        if omitted_field == "links":
            profile = (
                await session.scalars(
                    select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
                )
            ).one()
            profile.links_json = [{"label": "Reference", "url": "https://example.test/collector"}]
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=sorted(complete_fields - {omitted_field}),
                action="grant",
            )
        )
    assert await _consent_contract_state(database, owner_id=owner_id) == (False, False)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 404

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=sorted(complete_fields),
                action="grant",
            )
        )
    assert await _consent_contract_state(database, owner_id=owner_id) == (True, True)
    visible = await profile_reader.get(f"/api/v1/public-profiles/{handle}")
    assert visible.status_code == 200 and visible.json()["links"] == []
    if omitted_field == "links":
        # The owner can see and remove an earlier link without renewing consent.
        owner = (await client.get("/api/v1/public-profile")).json()
        assert owner["links"] and owner["publication_consent_version"]
        unchanged = await client.patch(
            "/api/v1/public-profile",
            headers=headers,
            json={"expected_updated_at": owner["updated_at"], "links": owner["links"]},
        )
        assert unchanged.status_code == 422
        assert unchanged.json()["detail"]["code"] == "EXTERNAL_LINK_NOT_ALLOWED"
        cleared = await client.patch(
            "/api/v1/public-profile",
            headers=headers,
            json={"expected_updated_at": owner["updated_at"], "links": []},
        )
        assert cleared.status_code == 200 and cleared.json()["links"] == []
        assert cleared.json()["publication_consent_version"] == "2026-10-17"

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="stale-version",
                fields_json=sorted(complete_fields),
                action="grant",
            )
        )
    assert await _consent_contract_state(database, owner_id=owner_id) == (False, False)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 404

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=[],
                action="revoke",
            )
        )
    assert await _consent_contract_state(database, owner_id=owner_id) == (False, False)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 404

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert profile is not None
        if omitted_field == "bio":
            profile.bio = None
        elif omitted_field == "location":
            profile.location = None
        elif omitted_field == "interests":
            profile.interests_json = []
        else:
            assert omitted_field == "links"
            profile.links_json = []
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=sorted(complete_fields - {omitted_field}),
                action="grant",
            )
        )
    assert await _consent_contract_state(database, owner_id=owner_id) == (True, True)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 200


@pytest.mark.integration
@pytest.mark.parametrize("scalar_field", ["bio", "location"])
async def test_direct_and_correlated_consent_checks_treat_whitespace_as_public_data(
    profile_reader: AsyncClient,
    profile_context: tuple[AsyncClient, Database, Settings],
    scalar_field: str,
) -> None:
    client, database, settings = profile_context
    email = f"consent-space-{scalar_field}@example.com"
    handle = f"consent-space-{scalar_field}"
    payload = _profile_payload(handle)
    payload.update({"bio": None, "location": None, "interests": [], "links": []})
    payload["publication_consent"] = {
        "version": "2026-10-17",
        "confirmed": True,
        "fields": sorted(PUBLIC_PROFILE_REQUIRED_FIELDS),
    }
    headers = await _register_verify_login(client, database, settings, email=email)
    created = await client.post("/api/v1/public-profile", headers=headers, json=payload)
    assert created.status_code == 201, created.text

    async with database.sessions.begin() as session:
        profile = await session.scalar(select(PublicProfile).join(User).where(User.email == email))
        assert profile is not None
        owner_id = profile.owner_user_id
        if scalar_field == "bio":
            profile.bio = "   "
        else:
            assert scalar_field == "location"
            profile.location = "   "
    assert await _consent_contract_state(database, owner_id=owner_id) == (False, False)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 404

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert profile is not None
        if scalar_field == "bio":
            profile.bio = ""
        else:
            profile.location = ""
    assert await _consent_contract_state(database, owner_id=owner_id) == (True, True)
    assert (await profile_reader.get(f"/api/v1/public-profiles/{handle}")).status_code == 200


@pytest.mark.integration
async def test_profile_is_explicit_allowlisted_and_never_publishes_private_account_or_collection_data(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="private-owner@example.com"
    )
    own_missing = await client.get("/api/v1/public-profile")
    assert own_missing.status_code == 404
    assert (await client.get("/api/v1/public-profiles/collector-43")).status_code == 403
    async with database.sessions() as session:
        assert await session.scalar(select(PublicProfile)) is None

    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    created_item = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Secret model", "private_notes": "Never publish this note"},
    )
    assert created_item.status_code == 201
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(User.id).where(User.email == "private-owner@example.com")
        )
        assert owner_id is not None
        session.add(
            Media(
                owner_user_id=owner_id,
                collection_item_id=UUID(created_item.json()["id"]),
                quarantine_storage_key="quarantine/private-profile-regression.jpg",
                original_filename="private-profile-regression.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )
    response = await client.post("/api/v1/public-profile", headers=headers, json=_profile_payload())
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "active"
    public = await client.get("/api/v1/public-profiles/COLLECTOR-43")
    assert public.status_code == 200
    assert set(public.json()) == {
        "handle",
        "display_name",
        "bio",
        "location",
        "interests",
        "links",
        "joined_at",
    }
    forbidden = (
        "private-owner@example.com",
        "Never publish this note",
        "Secret model",
        collection_id,
        created_item.json()["id"],
        "is_catalogue_reviewer",
        "preferred_locale",
        "email_verified_at",
        "private-profile-regression.jpg",
        "quarantine/private-profile-regression.jpg",
    )
    assert all(value not in public.text for value in forbidden)


@pytest.mark.integration
async def test_handle_is_global_case_insensitive_immutable_and_policy_validated(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    first_headers = await _register_verify_login(
        client, database, settings, email="first-profile@example.com"
    )
    first = await client.post(
        "/api/v1/public-profile", headers=first_headers, json=_profile_payload()
    )
    assert first.status_code == 201
    deactivated = await client.patch(
        "/api/v1/public-profile",
        headers=first_headers,
        json={"expected_updated_at": first.json()["updated_at"], "active": False},
    )
    assert deactivated.status_code == 200
    assert (
        await client.post("/api/v1/auth/logout", headers=first_headers, json={})
    ).status_code == 200

    second_headers = await _register_verify_login(
        client, database, settings, email="second-profile@example.com"
    )
    duplicate = await client.post(
        "/api/v1/public-profile", headers=second_headers, json=_profile_payload("COLLECTOR-43")
    )
    assert duplicate.status_code == 409
    reserved = await client.post(
        "/api/v1/public-profile", headers=second_headers, json=_profile_payload("account")
    )
    assert reserved.status_code == 422
    unsafe_link = _profile_payload("collector-44")
    unsafe_link["links"] = [{"label": "Unsafe", "url": "javascript:alert(1)"}]
    assert (
        await client.post("/api/v1/public-profile", headers=second_headers, json=unsafe_link)
    ).status_code == 422

    second = await client.post(
        "/api/v1/public-profile", headers=second_headers, json=_profile_payload("collector-44")
    )
    assert second.status_code == 201
    immutable = await client.patch(
        "/api/v1/public-profile",
        headers=second_headers,
        json={"expected_updated_at": second.json()["updated_at"], "handle": "new-handle"},
    )
    assert immutable.status_code == 422
    invalid_lifecycle = await client.patch(
        "/api/v1/public-profile",
        headers=second_headers,
        json={"expected_updated_at": second.json()["updated_at"], "active": None},
    )
    assert invalid_lifecycle.status_code == 422


@pytest.mark.integration
async def test_owner_update_is_stale_safe_and_deactivation_or_disabled_account_hides_profile(
    profile_reader: AsyncClient,
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="lifecycle-profile@example.com"
    )
    created = await client.post(
        "/api/v1/public-profile", headers=headers, json=_profile_payload("lifecycle-43")
    )
    snapshot = created.json()["updated_at"]
    updated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": snapshot,
            "display_name": "Обновлённое имя",
            "bio": None,
            "active": False,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["display_name"] == "Обновлённое имя"
    assert updated.json()["bio"] is None
    assert updated.json()["status"] == "inactive"
    assert (await profile_reader.get("/api/v1/public-profiles/lifecycle-43")).status_code == 404
    stale = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": snapshot, "active": True},
    )
    assert stale.status_code == 409
    reactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": updated.json()["updated_at"], "active": True},
    )
    assert reactivated.status_code == 200
    assert (await profile_reader.get("/api/v1/public-profiles/lifecycle-43")).status_code == 200

    async with database.sessions.begin() as session:
        user = await session.scalar(
            select(User).where(User.email == "lifecycle-profile@example.com")
        )
        assert user is not None
        user.status = UserStatus.DISABLED
    assert (await profile_reader.get("/api/v1/public-profiles/lifecycle-43")).status_code == 404


@pytest.mark.integration
async def test_incoming_message_policy_is_owner_only_stale_safe_and_independent(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="message-policy-owner@example.com"
    )
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json=_profile_payload("message-policy-owner"),
    )
    assert created.status_code == 201, created.text
    assert created.json()["incoming_message_policy"] == "people_i_follow"

    directory = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": created.json()["updated_at"],
            "directory_discoverable": True,
        },
    )
    assert directory.status_code == 200, directory.text
    changed = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": directory.json()["updated_at"],
            "incoming_message_policy": "any_active_profile",
        },
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["incoming_message_policy"] == "any_active_profile"
    assert changed.json()["directory_discoverable"] is True
    assert changed.json()["display_name"] == "Коллекционер 43"

    unrelated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": changed.json()["updated_at"],
            "location": "Espoo, Finland",
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "bio", "location", "interests"],
            },
        },
    )
    assert unrelated.status_code == 200, unrelated.text
    assert unrelated.json()["incoming_message_policy"] == "any_active_profile"

    stale = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": directory.json()["updated_at"],
            "incoming_message_policy": "nobody",
        },
    )
    assert stale.status_code == 409
    invalid = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "expected_updated_at": unrelated.json()["updated_at"],
            "incoming_message_policy": "followers",
        },
    )
    assert invalid.status_code == 422

    public = await client.get("/api/v1/public-profiles/message-policy-owner")
    assert public.status_code == 200
    assert "incoming_message_policy" not in public.json()


@pytest.mark.integration
async def test_owner_boundary_csrf_and_database_cardinality_fail_closed(
    profile_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = profile_context
    headers = await _register_verify_login(
        client, database, settings, email="owner-boundary@example.com"
    )
    assert (
        await client.post("/api/v1/public-profile", headers=headers, json=_profile_payload())
    ).status_code == 201
    assert (
        await client.patch(
            "/api/v1/public-profile",
            json={"expected_updated_at": "2026-09-17T00:00:00Z", "active": False},
        )
    ).status_code == 403

    assert (await client.post("/api/v1/auth/logout", headers=headers, json={})).status_code == 200
    foreign_headers = await _register_verify_login(
        client, database, settings, email="foreign-profile@example.com"
    )
    assert (await client.get("/api/v1/public-profile")).status_code == 404
    assert (
        await client.patch(
            "/api/v1/public-profile",
            headers=foreign_headers,
            json={"expected_updated_at": "2026-09-17T00:00:00Z", "active": False},
        )
    ).status_code == 404

    async with database.sessions() as session:
        owner_id = await session.scalar(
            select(User.id).where(User.email == "owner-boundary@example.com")
        )
        assert owner_id is not None

    with pytest.raises(IntegrityError):
        async with database.sessions.begin() as session:
            session.add(
                PublicProfile(
                    owner_user_id=owner_id,
                    handle="another-handle",
                    normalized_handle="another-handle",
                    display_name="Another profile",
                    interests_json=[],
                    links_json=[],
                )
            )
            await session.flush()
