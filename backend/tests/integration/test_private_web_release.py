"""Private release, opt-in community participation and worker isolation on PostgreSQL."""

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import ORIGIN, _register_verify_login
from tests.integration.test_community_posts import _create_profile

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import FileEmailService, ModerationNotice
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    JobStatus,
    PublicProfile,
    PublicProfilePublicationConsent,
    User,
)
from scale_model_collection.moderation_email import (
    ACCOUNT_ACCESS_EMAIL_JOB_KIND,
    MODERATION_EMAIL_JOB_KIND,
    enqueue_moderation_email,
)
from scale_model_collection.notification_email import NOTIFICATION_EMAIL_JOB_KIND
from scale_model_collection.security import utcnow

pytestmark = pytest.mark.integration
SOCIAL_READS = (
    "public-profiles/collector",
    "public-profiles/collector/content",
    "public-profiles/collector/exchange-offers",
    "collectors",
    "community/feed/for-you",
    "community/feed/latest",
    "feed",
    "direct-conversations",
    "direct-conversations/unread-count",
    "notifications",
    "saved",
    "shared/" + "a" * 43,
)


@pytest.fixture
async def web_database() -> AsyncIterator[Database]:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users, background_jobs RESTART IDENTITY CASCADE"))
    try:
        yield database
    finally:
        await database.dispose()


def _settings(*, private: bool) -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(isolated_database_url()),
        public_app_url=AnyHttpUrl(ORIGIN),
        private_web_release=private,
        messaging_exchange_enabled=not private,
        community_network_enabled=not private,
        closed_alpha_enforced=True,
        registration_invite_only=False,
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )


async def test_private_release_keeps_registration_collection_catalogue_and_admin(
    web_database: Database,
) -> None:
    settings = _settings(private=True)
    app = create_app(settings, web_database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        assert (await client.get("/api/v1/runtime-capabilities")).json() == {
            "messaging_exchange_enabled": False,
            "community_network_enabled": False,
        }
        assert (await client.get("/api/v1/legal/configuration")).json()[
            "registration_invite_only"
        ] is False
        assert (await client.get("/api/v1/catalogue/items")).status_code == 200
        headers = await _register_verify_login(
            client, web_database, settings, email="collector@example.com"
        )
        [collection] = (await client.get("/api/v1/collections")).json()
        assert collection["visibility"] == "private"
        response = await client.post(
            f"/api/v1/collections/{collection['id']}/items",
            headers=headers,
            json={"name": "Volga", "private_notes": "Private notes"},
        )
        assert response.status_code == 201, response.text
        assert response.json()["visibility"] == "private"
        assert (await client.get("/api/v1/account/profile")).status_code == 200
        assert (await client.get("/api/v1/admin/users")).status_code == 403
        async with web_database.sessions.begin() as session:
            user = (await session.scalars(select(User))).one()
            assert not user.can_administer_site
            user.is_site_admin = True
            assert await session.scalar(select(PublicProfile.id)) is None
        assert (await client.get("/api/v1/admin/users")).status_code == 200
        for path in (
            *SOCIAL_READS,
            "public-profile",
            "privacy/overview",
            "sync",
            "moderation/appeals",
        ):
            assert (await client.get(f"/api/v1/{path}")).status_code == 404, path
        for path in (
            "community/posts",
            "direct-conversations",
            "public-profile",
            "sync/items",
            f"share-links/collections/{collection['id']}",
            f"items/{response.json()['id']}/exchange-listing",
        ):
            assert (
                await client.post(f"/api/v1/{path}", json={}, headers=headers)
            ).status_code == 404, path


async def test_private_worker_leaves_social_jobs_unclaimed(
    web_database: Database, tmp_path: Path
) -> None:
    settings = _settings(private=True)
    worker = Worker(web_database.sessions, settings, FileEmailService(str(tmp_path)))
    kinds = frozenset(
        {NOTIFICATION_EMAIL_JOB_KIND, MODERATION_EMAIL_JOB_KIND, "process_post_media"}
    )
    async with web_database.sessions.begin() as session:
        for kind in kinds:
            session.add(
                BackgroundJob(
                    kind=kind, idempotency_key=str(uuid4()), max_attempts=3, run_after=utcnow()
                )
            )
    assert not await worker.run_once()
    assert not await worker.run_once(only_kinds=kinds)
    async with web_database.sessions() as session:
        jobs = (await session.scalars(select(BackgroundJob))).all()
        assert {job.kind for job in jobs} == kinds
        assert all(job.status == JobStatus.QUEUED and not job.attempts for job in jobs)


async def test_private_worker_sends_only_account_access_decisions(
    web_database: Database, tmp_path: Path
) -> None:
    settings = _settings(private=True)
    app = create_app(settings, web_database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        await _register_verify_login(client, web_database, settings, email="notice@example.com")
    async with web_database.sessions.begin() as session:
        recipient_id = (await session.scalars(select(User.id))).one()
        for notice in (ModerationNotice.RESTORED, ModerationNotice.REMOVED):
            await enqueue_moderation_email(
                session, settings, recipient_id=recipient_id, notice=notice, event_id=uuid4()
            )
    kinds = frozenset({ACCOUNT_ACCESS_EMAIL_JOB_KIND, MODERATION_EMAIL_JOB_KIND})
    worker = Worker(web_database.sessions, settings, FileEmailService(str(tmp_path)))
    assert await worker.run_once(only_kinds=kinds)
    assert not await worker.run_once(only_kinds=kinds)
    async with web_database.sessions() as session:
        [job] = (
            await session.scalars(select(BackgroundJob).where(BackgroundJob.kind.in_(kinds)))
        ).all()
        assert job.kind == ACCOUNT_ACCESS_EMAIL_JOB_KIND
        assert job.status == JobStatus.SUCCEEDED and job.payload_encrypted is None
    [message] = await asyncio.to_thread(
        lambda: [json.loads(p.read_text()) for p in tmp_path.glob("*.json")]
    )
    assert message["kind"] == ModerationNotice.RESTORED
    assert message["recipient"] == "notice@example.com"
    assert message["link"].endswith("/login")


async def test_live_profile_consent_controls_social_reads_and_preserves_recovery(
    web_database: Database,
) -> None:
    settings = _settings(private=False)
    app = create_app(settings, web_database)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as viewer,
    ):
        await _create_profile(
            owner, web_database, settings, email="collector@example.com", handle="collector"
        )
        for path in SOCIAL_READS:
            assert (await viewer.get(f"/api/v1/{path}")).status_code == 401, path
        headers = await _register_verify_login(
            viewer, web_database, settings, email="viewer@example.com"
        )

        async def denied() -> None:
            for path in SOCIAL_READS:
                response = await viewer.get(f"/api/v1/{path}")
                assert response.status_code == 403, (path, response.text)
                assert response.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
            assert (await viewer.get("/api/v1/privacy/overview")).status_code == 200
            assert (await viewer.get("/api/v1/collections")).status_code == 200

        await denied()
        consent = {"version": "2026-10-17", "confirmed": True, "fields": ["handle", "display_name"]}
        own_profile = "/api/v1/public-profile"
        created = await viewer.post(
            own_profile,
            headers=headers,
            json={"handle": "viewer", "display_name": "Viewer", "publication_consent": consent},
        )
        assert created.status_code == 201, created.text
        assert (await viewer.get("/api/v1/public-profiles/collector")).status_code == 200
        assert (await viewer.get("/api/v1/community/feed/latest")).status_code == 200
        visibility = "/api/v1/privacy/wishlist"
        private = (await viewer.get(visibility)).json()
        published = await viewer.put(
            visibility,
            headers=headers,
            json={"visibility": "public", "expected_updated_at": private["updated_at"]},
        )
        assert published.status_code == 200 and published.json()["effectively_public"]
        revoked = await viewer.post(
            f"{own_profile}/publication-consent/revoke", headers=headers, json={}
        )
        assert revoked.status_code == 200
        await denied()
        hidden = await viewer.get(visibility)
        assert hidden.status_code == 200 and not hidden.json()["effectively_public"]
        closed = await viewer.put(
            visibility,
            headers=headers,
            json={"visibility": "private", "expected_updated_at": hidden.json()["updated_at"]},
        )
        assert closed.status_code == 200 and closed.json()["visibility"] == "private"
        denied_publish = await viewer.put(
            visibility,
            headers=headers,
            json={"visibility": "public", "expected_updated_at": closed.json()["updated_at"]},
        )
        assert denied_publish.status_code == 403
        assert denied_publish.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
        restored = await viewer.patch(
            own_profile,
            headers=headers,
            json={
                "expected_updated_at": revoked.json()["updated_at"],
                "active": True,
                "publication_consent": consent,
            },
        )
        assert restored.status_code == 200, restored.text
        assert (await viewer.get("/api/v1/direct-conversations")).status_code == 200
        # A live profile alone never grants access when the legal grant has expired.
        async with web_database.sessions.begin() as session:
            profile = (
                await session.scalars(select(PublicProfile).where(PublicProfile.handle == "viewer"))
            ).one()
            session.add(
                PublicProfilePublicationConsent(
                    user_id=profile.owner_user_id,
                    document_version="2025-01-01",
                    fields_json=["handle", "display_name"],
                    action="grant",
                )
            )
        await denied()
        assert (await viewer.get(own_profile)).status_code == 200
