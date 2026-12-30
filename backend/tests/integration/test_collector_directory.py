"""R5C opt-in Collector Directory security and traversal contracts."""

import base64
import json
from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import publish_profile, sign_in_member
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    PublicProfile,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)

ORIGIN = "http://testserver"


@pytest.fixture
async def directory_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=200,
    )
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


def _headers(client: AsyncClient) -> dict[str, str]:
    csrf = client.cookies.get("XSRF-TOKEN")
    assert csrf
    return {"Origin": ORIGIN, "X-XSRF-TOKEN": csrf, "Content-Type": "application/json"}


def _profile_payload(handle: str, display_name: str) -> dict[str, Any]:
    return {
        "handle": handle,
        "display_name": display_name,
        "bio": "PRIVATE-BIO-SENTINEL",
        "location": "PRIVATE-LOCATION-SENTINEL",
        "interests": ["PRIVATE-INTEREST-SENTINEL"],
        "links": [],
        "publication_consent": {
            "version": "2026-10-17",
            "confirmed": True,
            "fields": ["handle", "display_name", "bio", "location", "interests"],
        },
    }


async def _create_profile(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
    display_name: str,
    discoverable: bool = True,
) -> None:
    headers = await _register_verify_login(client, database, settings, email=email)
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json=_profile_payload(handle, display_name),
    )
    assert created.status_code == 201, created.text
    assert created.json()["directory_discoverable"] is False
    if discoverable:
        updated = await client.patch(
            "/api/v1/public-profile",
            headers=headers,
            json={
                "expected_updated_at": created.json()["updated_at"],
                "directory_discoverable": True,
            },
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["directory_discoverable"] is True
    logged_out = await client.post("/api/v1/auth/logout", headers=headers, json={})
    assert logged_out.status_code == 200


async def _login(client: AsyncClient, *, email: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login",
        headers=_headers(client),
        json={"email": email, "password": "a secure password for phase two"},
    )
    assert response.status_code == 200, response.text
    return _headers(client)


@pytest.mark.integration
async def test_directory_is_default_private_owner_controlled_and_direct_url_independent(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    await _create_profile(
        client,
        database,
        settings,
        email="hidden@example.com",
        handle="hidden-collector",
        display_name="Hidden Collector",
        discoverable=False,
    )
    search_headers = await _register_verify_login(
        client, database, settings, email="searcher-no-profile@example.com"
    )

    hidden = await client.get("/api/v1/collectors", params={"q": "hidden"})
    assert hidden.status_code == 403
    assert hidden.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    assert (await client.get("/api/v1/public-profile")).status_code == 404
    missing_update = await client.patch(
        "/api/v1/public-profile",
        headers=search_headers,
        json={
            "expected_updated_at": "2026-10-31T00:00:00Z",
            "directory_discoverable": True,
        },
    )
    assert missing_update.status_code == 404
    await publish_profile(client, search_headers)
    hidden = await client.get("/api/v1/collectors", params={"q": "hidden"})
    assert hidden.status_code == 200, hidden.text
    assert hidden.json() == {"query": "hidden", "items": [], "next_cursor": None}
    direct = await client.get("/api/v1/public-profiles/hidden-collector")
    assert direct.status_code == 200

    assert (
        await client.post("/api/v1/auth/logout", headers=search_headers, json={})
    ).status_code == 200
    owner_headers = await _login(client, email="hidden@example.com")
    own = await client.get("/api/v1/public-profile")
    enabled = await client.patch(
        "/api/v1/public-profile",
        headers=owner_headers,
        json={
            "expected_updated_at": own.json()["updated_at"],
            "directory_discoverable": True,
        },
    )
    assert enabled.status_code == 200
    assert enabled.json()["display_name"] == "Hidden Collector"
    preserved = await client.patch(
        "/api/v1/public-profile",
        headers=owner_headers,
        json={
            "expected_updated_at": enabled.json()["updated_at"],
            "display_name": "Hidden Collector Updated",
        },
    )
    assert preserved.status_code == 200
    assert preserved.json()["directory_discoverable"] is True
    disabled = await client.patch(
        "/api/v1/public-profile",
        headers=owner_headers,
        json={
            "expected_updated_at": preserved.json()["updated_at"],
            "directory_discoverable": False,
        },
    )
    assert disabled.status_code == 200
    assert (await client.get("/api/v1/public-profiles/hidden-collector")).status_code == 200
    async with database.sessions() as session:
        actions = list(
            await session.scalars(
                select(AuditEvent.action)
                .join(User, User.id == AuditEvent.target_user_id)
                .where(
                    User.email == "hidden@example.com",
                    AuditEvent.action.in_(
                        [
                            "public_profile.directory_opted_in",
                            "public_profile.directory_opted_out",
                        ]
                    ),
                )
                .order_by(AuditEvent.created_at, AuditEvent.id)
            )
        )
    assert actions == [
        "public_profile.directory_opted_in",
        "public_profile.directory_opted_out",
    ]


@pytest.mark.integration
async def test_directory_search_is_allowlisted_unicode_literal_and_keyset_bounded(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    profiles = [
        ("alpha-collector", "Коллекционер Альфа Test"),
        ("beta-collector", "Élodie 50% Models Test"),
        ("gamma-collector", "Gamma underscore_name Test"),
        ("compat-collector", "Ｍodel Compatibility Test"),
    ]
    for handle, display_name in profiles:
        await _create_profile(
            client,
            database,
            settings,
            email=f"{handle}@example.com",
            handle=handle,
            display_name=display_name,
        )
    await sign_in_member(client, database, settings, email="directory-searcher@example.com")

    cyrillic = await client.get("/api/v1/collectors", params={"q": "  КОЛЛЕКЦИОНЕР   АЛЬФА "})
    assert cyrillic.status_code == 200, cyrillic.text
    assert [item["handle"] for item in cyrillic.json()["items"]] == ["alpha-collector"]
    assert set(cyrillic.json()["items"][0]) == {"handle", "display_name", "profile_path"}
    assert "PRIVATE-" not in cyrillic.text
    assert "example.test" not in cyrillic.text

    accented = await client.get("/api/v1/collectors", params={"q": "ÉLO"})
    assert [item["handle"] for item in accented.json()["items"]] == ["beta-collector"]
    handle_prefix = await client.get("/api/v1/collectors", params={"q": "@beta"})
    assert [item["handle"] for item in handle_prefix.json()["items"]] == ["beta-collector"]
    literal_percent = await client.get("/api/v1/collectors", params={"q": "50%"})
    assert [item["handle"] for item in literal_percent.json()["items"]] == ["beta-collector"]
    literal_underscore = await client.get("/api/v1/collectors", params={"q": "underscore_"})
    assert [item["handle"] for item in literal_underscore.json()["items"]] == ["gamma-collector"]
    compatibility = await client.get("/api/v1/collectors", params={"q": "model compatibility"})
    assert [item["handle"] for item in compatibility.json()["items"]] == ["compat-collector"]
    private_field = await client.get("/api/v1/collectors", params={"q": "PRIVATE-BIO-SENTINEL"})
    assert private_field.json()["items"] == []

    first = await client.get("/api/v1/collectors", params={"q": "test", "page_size": 1})
    assert first.status_code == 200
    assert [item["handle"] for item in first.json()["items"]] == ["alpha-collector"]
    cursor = first.json()["next_cursor"]
    assert cursor
    cursor_payload = json.loads(
        base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode("utf-8")
    )
    assert cursor_payload == {"after": "alpha-collector", "q": "test", "v": 1}
    assert "PRIVATE" not in cursor
    assert "example.test" not in cursor
    second = await client.get(
        "/api/v1/collectors",
        params={"q": "test", "page_size": 1, "cursor": cursor},
    )
    assert [item["handle"] for item in second.json()["items"]] == ["beta-collector"]
    assert (
        await client.get("/api/v1/collectors", params={"q": "different", "cursor": cursor})
    ).status_code == 422
    assert (
        await client.get("/api/v1/collectors", params={"q": "test", "cursor": "%%%"})
    ).status_code == 422
    for invalid_payload in (
        {"after": "alpha-collector", "q": "test", "v": True},
        {"after": "alpha--collector", "q": "test", "v": 1},
    ):
        invalid_cursor = (
            base64.urlsafe_b64encode(
                json.dumps(invalid_payload, separators=(",", ":")).encode("utf-8")
            )
            .decode("ascii")
            .rstrip("=")
        )
        assert (
            await client.get("/api/v1/collectors", params={"q": "test", "cursor": invalid_cursor})
        ).status_code == 422
    assert (await client.get("/api/v1/collectors", params={"q": " "})).status_code == 422


@pytest.mark.integration
async def test_directory_display_name_case_matching_is_consistent_with_database_locale(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    for suffix, display_name in (
        ("ipek-a", "İpek"),
        ("ipek-b", "İPEK"),
        ("weiss-a", "Weiß"),
        ("weiss-b", "WEIẞ"),
        ("greek-final", "ος"),
        ("greek-upper", "ΟΣ"),
        ("nikos-final", "Νίκος"),
        ("nikos-upper", "ΝΊΚΟΣ"),
    ):
        await _create_profile(
            client,
            database,
            settings,
            email=f"unicode-{suffix}@example.com",
            handle=f"unrelated-{suffix}",
            display_name=display_name,
        )
    await sign_in_member(client, database, settings, email="unicode-searcher@example.com")

    ipek = await client.get(
        "/api/v1/collectors",
        params={"q": "İPEK", "page_size": 1},
    )
    assert ipek.status_code == 200, ipek.text
    assert ipek.json()["query"] == "ipek"
    assert [item["handle"] for item in ipek.json()["items"]] == ["unrelated-ipek-a"]
    cursor = ipek.json()["next_cursor"]
    assert cursor
    later = await client.get(
        "/api/v1/collectors",
        params={"q": ipek.json()["query"], "page_size": 1, "cursor": cursor},
    )
    assert later.status_code == 200, later.text
    assert [item["handle"] for item in later.json()["items"]] == ["unrelated-ipek-b"]

    weiss = await client.get(
        "/api/v1/collectors",
        params={"q": "WEIẞ", "page_size": 1},
    )
    assert weiss.status_code == 200, weiss.text
    assert [item["handle"] for item in weiss.json()["items"]] == ["unrelated-weiss-a"]
    assert weiss.json()["query"] == "weiß"
    weiss_cursor = weiss.json()["next_cursor"]
    assert weiss_cursor
    weiss_later = await client.get(
        "/api/v1/collectors",
        params={"q": weiss.json()["query"], "page_size": 1, "cursor": weiss_cursor},
    )
    assert weiss_later.status_code == 200, weiss_later.text
    assert [item["handle"] for item in weiss_later.json()["items"]] == ["unrelated-weiss-b"]
    wrong_query = await client.get(
        "/api/v1/collectors",
        params={"q": "weiss", "page_size": 1, "cursor": weiss_cursor},
    )
    assert wrong_query.status_code == 422, wrong_query.text
    assert wrong_query.json()["detail"]["code"] == "COLLECTOR_DIRECTORY_CURSOR_INVALID"

    greek = await client.get("/api/v1/collectors", params={"q": "ΟΣ"})
    assert greek.status_code == 200, greek.text
    assert greek.json()["query"] == "οσ"
    assert [item["handle"] for item in greek.json()["items"]] == [
        "unrelated-greek-final",
        "unrelated-greek-upper",
        "unrelated-nikos-final",
        "unrelated-nikos-upper",
    ]

    nikos = await client.get("/api/v1/collectors", params={"q": "ΝΊΚΟΣ"})
    assert nikos.status_code == 200, nikos.text
    assert nikos.json()["query"] == "νίκοσ"
    assert [item["handle"] for item in nikos.json()["items"]] == [
        "unrelated-nikos-final",
        "unrelated-nikos-upper",
    ]

    async with database.engine.connect() as connection:
        locale = (
            await connection.execute(
                text(
                    "SELECT current_setting('server_version'), datlocprovider::text, "
                    "datcollate, datctype FROM pg_database WHERE datname = current_database()"
                )
            )
        ).one()
    print(
        "R5C1_POSTGRES_LOCALE "
        f"server={locale[0]} provider={locale[1]} collate={locale[2]} ctype={locale[3]}"
    )


@pytest.mark.integration
async def test_directory_fails_closed_for_lifecycle_consent_and_symmetric_blocks(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    denied = await client.get("/api/v1/collectors", params={"q": "Directory"})
    assert denied.status_code == 401
    for handle in ("visible-one", "blocked-by-viewer", "viewer-blocked"):
        await _create_profile(
            client,
            database,
            settings,
            email=f"{handle}@example.com",
            handle=handle,
            display_name=f"Directory {handle}",
        )
    await _create_profile(
        client,
        database,
        settings,
        email="inactive-profile@example.com",
        handle="inactive-profile",
        display_name="Directory inactive",
    )
    await _create_profile(
        client,
        database,
        settings,
        email="disabled-owner@example.com",
        handle="disabled-owner",
        display_name="Directory disabled",
    )
    await _create_profile(
        client,
        database,
        settings,
        email="revoked-consent@example.com",
        handle="revoked-consent",
        display_name="Directory revoked",
    )
    await _create_profile(
        client,
        database,
        settings,
        email="incomplete-consent@example.com",
        handle="incomplete-consent",
        display_name="Directory incomplete",
    )
    await sign_in_member(client, database, settings, email="matrix-searcher@example.com")
    async with database.sessions.begin() as session:
        users = {
            user.email: user
            for user in (
                await session.scalars(
                    select(User).where(
                        User.email.in_(
                            [
                                "matrix-searcher@example.com",
                                "blocked-by-viewer@example.com",
                                "viewer-blocked@example.com",
                                "inactive-profile@example.com",
                                "disabled-owner@example.com",
                                "revoked-consent@example.com",
                                "incomplete-consent@example.com",
                            ]
                        )
                    )
                )
            ).all()
        }
        session.add(
            UserBlock(
                blocker_user_id=users["matrix-searcher@example.com"].id,
                blocked_user_id=users["blocked-by-viewer@example.com"].id,
            )
        )
        session.add(
            UserBlock(
                blocker_user_id=users["viewer-blocked@example.com"].id,
                blocked_user_id=users["matrix-searcher@example.com"].id,
            )
        )
        inactive = await session.scalar(
            select(PublicProfile).where(
                PublicProfile.owner_user_id == users["inactive-profile@example.com"].id
            )
        )
        assert inactive is not None
        inactive.status = PublicProfileStatus.INACTIVE
        users["disabled-owner@example.com"].status = UserStatus.DISABLED
        session.add(
            PublicProfilePublicationConsent(
                user_id=users["revoked-consent@example.com"].id,
                document_version="2026-10-17",
                fields_json=[],
                action="revoke",
            )
        )
        session.add(
            PublicProfilePublicationConsent(
                user_id=users["incomplete-consent@example.com"].id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )

    response = await client.get("/api/v1/collectors", params={"q": "Directory"})
    assert response.status_code == 200, response.text
    assert [item["handle"] for item in response.json()["items"]] == ["visible-one"]


@pytest.mark.integration
async def test_directory_rechecks_eligibility_on_later_live_pages(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    for handle in ("page-alpha", "page-beta", "page-gamma"):
        await _create_profile(
            client,
            database,
            settings,
            email=f"{handle}@example.com",
            handle=handle,
            display_name=f"Live Page {handle}",
        )
    await sign_in_member(client, database, settings, email="page-searcher@example.com")
    first = await client.get("/api/v1/collectors", params={"q": "live page", "page_size": 1})
    assert [item["handle"] for item in first.json()["items"]] == ["page-alpha"]
    cursor = first.json()["next_cursor"]
    assert cursor

    async with database.sessions.begin() as session:
        beta = await session.scalar(
            select(PublicProfile).where(PublicProfile.normalized_handle == "page-beta")
        )
        assert beta is not None
        beta.directory_discoverable = False

    second = await client.get(
        "/api/v1/collectors",
        params={"q": "live page", "page_size": 1, "cursor": cursor},
    )
    assert second.status_code == 200, second.text
    assert [item["handle"] for item in second.json()["items"]] == ["page-gamma"]


@pytest.mark.integration
async def test_directory_requires_an_eligible_closed_alpha_participant(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    await sign_in_member(client, database, settings, email="alpha-searcher@example.com")
    settings.closed_alpha_enforced = True

    denied = await client.get("/api/v1/collectors", params={"q": "collector"})
    assert denied.status_code == 404
    assert denied.json()["detail"]["code"] == "RESOURCE_NOT_FOUND"

    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == "alpha-searcher@example.com"))
        assert user is not None
        user.closed_alpha_participant = True

    allowed = await client.get("/api/v1/collectors", params={"q": "collector"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json() == {"query": "collector", "items": [], "next_cursor": None}


@pytest.mark.integration
async def test_directory_10k_projection_stays_page_bounded(
    directory_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = directory_context
    await sign_in_member(client, database, settings, email="scale-searcher@example.com")
    row_count = 10_000
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users "
                "(id, default_collection_id, email, password_hash, email_verified_at, "
                "preferred_locale, preferred_currency, status) "
                "SELECT md5('r5c-perf-user-' || value)::uuid, "
                "md5('r5c-perf-collection-' || value)::uuid, "
                "'r5c-perf-' || value || '@example.test', 'hash', now(), 'en', 'EUR', "
                "CASE WHEN value % 17 = 0 THEN 'disabled' ELSE 'active' END "
                "FROM generate_series(1, :row_count) AS value"
            ),
            {"row_count": row_count},
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "SELECT md5('r5c-perf-collection-' || value)::uuid, "
                "md5('r5c-perf-user-' || value)::uuid, "
                "'R5C Performance', 'r5c-performance', true "
                "FROM generate_series(1, :row_count) AS value"
            ),
            {"row_count": row_count},
        )
        await connection.execute(
            text(
                "INSERT INTO public_profiles "
                "(id, owner_user_id, handle, normalized_handle, display_name, "
                "interests_json, links_json, status, directory_discoverable) "
                "SELECT md5('r5c-perf-profile-' || value)::uuid, "
                "md5('r5c-perf-user-' || value)::uuid, "
                "'benchmark-' || lpad(value::text, 5, '0'), "
                "'benchmark-' || lpad(value::text, 5, '0'), "
                "'Benchmark Collector ' || value, '[]'::jsonb, '[]'::jsonb, "
                "CASE WHEN value % 13 = 0 THEN 'inactive' ELSE 'active' END, "
                "value % 5 <> 0 "
                "FROM generate_series(1, :row_count) AS value"
            ),
            {"row_count": row_count},
        )
        await connection.execute(
            text(
                "INSERT INTO public_profile_publication_consents "
                "(id, user_id, document_version, fields_json, action) "
                "SELECT md5('r5c-perf-consent-' || value)::uuid, "
                "md5('r5c-perf-user-' || value)::uuid, "
                "'2026-10-17', '[\"display_name\", \"handle\"]'::jsonb, "
                "CASE WHEN value % 11 = 0 THEN 'revoke' ELSE 'grant' END "
                "FROM generate_series(1, :row_count) AS value"
            ),
            {"row_count": row_count},
        )
        await connection.execute(
            text(
                "ANALYZE users, collections, public_profiles, "
                "public_profile_publication_consents, user_blocks"
            )
        )

    async def measured_page(params: dict[str, str | int]) -> tuple[Response, int, float]:
        statements = 0

        def count_statement(*_args: object) -> None:
            nonlocal statements
            statements += 1

        event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
        started = perf_counter()
        try:
            response = await client.get("/api/v1/collectors", params=params)
        finally:
            elapsed_ms = (perf_counter() - started) * 1000
            event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
        return response, statements, elapsed_ms

    eligible_values = [
        value
        for value in range(1, row_count + 1)
        if value % 5 and value % 11 and value % 13 and value % 17
    ]
    initial, initial_statements, initial_ms = await measured_page(
        {"q": "benchmark", "page_size": 24}
    )
    assert initial.status_code == 200, initial.text
    initial_payload = initial.json()
    assert [item["handle"] for item in initial_payload["items"]] == [
        f"benchmark-{value:05d}" for value in eligible_values[:24]
    ]
    assert initial_payload["next_cursor"]
    later, later_statements, later_ms = await measured_page(
        {
            "q": "benchmark",
            "page_size": 24,
            "cursor": initial_payload["next_cursor"],
        }
    )
    assert later.status_code == 200, later.text
    assert [item["handle"] for item in later.json()["items"]] == [
        f"benchmark-{value:05d}" for value in eligible_values[24:48]
    ]
    # One auth read, one current consent check and one directory query per page.
    assert initial_statements <= 3
    assert later_statements <= 3
    assert len(initial.content) < 5_000
    assert len(later.content) < 5_000
    print(
        "R5C_DIRECTORY_PERF "
        f"rows={row_count} eligible={len(eligible_values)} page=24 "
        f"initial_statements={initial_statements} initial_ms={initial_ms:.2f} "
        f"initial_bytes={len(initial.content)} later_statements={later_statements} "
        f"later_ms={later_ms:.2f} later_bytes={len(later.content)}"
    )

    async with database.engine.begin() as connection:
        viewer_id = await connection.scalar(
            text("SELECT id FROM users WHERE email = 'scale-searcher@example.com'")
        )
        plan_sql = (
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
            "SELECT p.id FROM public_profiles p "
            "JOIN users u ON u.id = p.owner_user_id "
            "WHERE p.directory_discoverable IS TRUE AND p.status = 'active' "
            "AND u.status = 'active' AND u.deleted_at IS NULL "
            "AND NOT EXISTS (SELECT 1 FROM user_blocks b WHERE "
            "(b.blocker_user_id = :viewer_id AND b.blocked_user_id = p.owner_user_id) "
            "OR (b.blocker_user_id = p.owner_user_id AND b.blocked_user_id = :viewer_id)) "
            "AND EXISTS (SELECT 1 FROM public_profile_publication_consents current_consent "
            "WHERE current_consent.id = (SELECT latest.id "
            "FROM public_profile_publication_consents latest "
            "WHERE latest.user_id = p.owner_user_id "
            "ORDER BY latest.created_at DESC, latest.id DESC LIMIT 1) "
            "AND current_consent.action = 'grant' "
            "AND current_consent.document_version = '2026-10-17' "
            'AND current_consent.fields_json @> \'["display_name", "handle"]\'::jsonb '
            "AND (p.bio IS NULL OR p.bio = '' "
            "OR current_consent.fields_json @> '[\"bio\"]'::jsonb) "
            "AND (p.location IS NULL OR p.location = '' "
            "OR current_consent.fields_json @> '[\"location\"]'::jsonb) "
            "AND (jsonb_array_length(p.interests_json) = 0 "
            "OR current_consent.fields_json @> '[\"interests\"]'::jsonb) "
            "AND (jsonb_array_length(p.links_json) = 0 "
            "OR current_consent.fields_json @> '[\"links\"]'::jsonb)) "
            "AND (p.normalized_handle LIKE 'benchmark%' "
            "OR regexp_replace(replace(replace(lower(normalize(p.display_name, NFKC)), "
            "chr(775), ''), chr(962), chr(963)), "
            "'[[:space:]]+', ' ', 'g') LIKE '%benchmark%') "
            "AND (CAST(:after_handle AS text) IS NULL "
            "OR p.normalized_handle > CAST(:after_handle AS text)) "
            "ORDER BY p.normalized_handle ASC LIMIT 25"
        )
        for label, after_handle in (
            ("initial", None),
            ("later", initial_payload["items"][-1]["handle"]),
        ):
            plan_rows = await connection.execute(
                text(plan_sql),
                {"viewer_id": viewer_id, "after_handle": after_handle},
            )
            plan = "\n".join(str(row) for row in plan_rows.scalars())
            assert "Execution Time:" in plan
            assert "Rows Removed" in plan or "Index Scan" in plan
            print(f"R5C_DIRECTORY_PLAN_{label.upper()}\n" + plan)
        deleted = await connection.execute(
            text(
                "DELETE FROM users WHERE id IN ("
                "SELECT md5('r5c-perf-user-' || value)::uuid "
                "FROM generate_series(1, :row_count) AS value)"
            ),
            {"row_count": row_count},
        )
        assert deleted.rowcount == row_count
