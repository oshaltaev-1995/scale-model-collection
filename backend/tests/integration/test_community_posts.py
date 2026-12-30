"""COMMUNITY-1 Post, audience, typed-link, pagination, and privacy acceptance."""

from collections.abc import AsyncIterator
from datetime import timedelta
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.community_links import CommunityLinkResolverRegistry
from scale_model_collection.community_media import (
    delete_post_media_objects,
    process_post_media,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    Collection,
    CommunityAbuseEvent,
    CommunityAbuseEventType,
    Post,
    PostLinkedObject,
    PostMedia,
    PublicProfile,
    PublicProfilePublicationConsent,
    ResourceVisibility,
    User,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def community_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
]:
    database_url = isolated_database_url()
    settings = Settings(
        community_network_enabled=True,
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
        await connection.execute(text("TRUNCATE catalogue_manufacturers RESTART IDENTITY CASCADE"))
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as follower,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as anonymous,
    ):
        yield owner, follower, anonymous, database, settings, storage
    await database.dispose()


async def _create_profile(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
) -> dict[str, str]:
    headers = await _register_verify_login(client, database, settings, email=email)
    response = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": handle,
            "display_name": handle.replace("-", " ").title(),
            "interests": [],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name"],
            },
        },
    )
    assert response.status_code == 201, response.text
    return headers


@pytest.mark.integration
async def test_post_lifecycle_audience_and_typed_link_privacy(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    owner, follower, reader, database, settings, _storage = community_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    owner_headers = await _create_profile(
        owner,
        database,
        settings,
        email="community-owner@example.com",
        handle="community-owner",
    )
    follower_headers = await _create_profile(
        follower,
        database,
        settings,
        email="community-follower@example.com",
        handle="community-follower",
    )
    collection = (await owner.get("/api/v1/collections")).json()[0]
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Community Maker")
        catalogue = await mutation.create_item(
            manufacturer_id=maker.id,
            name="Neutral linked model",
        )
        catalogue.display_name_ru = "Модель из каталога"
        submitter_id = await session.scalar(
            select(User.id).where(User.email == "community-owner@example.com")
        )
        assert submitter_id is not None
        approved = CatalogueMedia(
            catalogue_item_id=catalogue.id,
            original_target_catalogue_item_id=catalogue.id,
            submitter_user_id=submitter_id,
            quarantine_storage_key="catalogue-media/quarantine/community-approved",
            original_storage_key="catalogue-media/original/community-approved",
            original_filename="community-approved.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=4,
            width=640,
            height=480,
            content_sha256=b"c" * 32,
            processing_status=CatalogueMediaStatus.APPROVED,
            media_type="general",
            content_kind="photograph",
            rights_basis="own_work",
            rights_declaration_version="catalogue-media-rights-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            review_fingerprint=b"r" * 32,
            attribution_required=False,
            sort_order=0,
            is_primary=True,
            upload_expires_at=utcnow() + timedelta(hours=1),
        )
        session.add(approved)
        await session.flush()
        session.add(
            CatalogueMediaDerivative(
                catalogue_media_id=approved.id,
                kind="gallery",
                storage_key="catalogue-media/derivatives/community-approved/gallery.webp",
                media_type="image/webp",
                byte_size=4,
                width=640,
                height=480,
            )
        )

    rejected = await owner.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={
            "body": "Private collection must not leak.",
            "audience": "public",
            "links": [
                {
                    "kind": "collection",
                    "target_id": collection["id"],
                    "role": "subject",
                }
            ],
        },
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "COMMUNITY_LINK_UNAVAILABLE"

    created = await owner.post(
        "/api/v1/community/posts",
        headers=owner_headers,
        json={
            "body": "A plain-text collector observation.",
            "audience": "public",
            "links": [
                {
                    "kind": "catalogue_item",
                    "target_id": str(catalogue.id),
                    "role": "subject",
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    post = created.json()
    assert post["body"] == "A plain-text collector observation."
    assert post["linked_objects"][0] == {
        "kind": "catalogue_item",
        "role": "subject",
        "state": "available",
        "title": "Neutral linked model",
        "subtitle": "Community Maker",
        "route": f"/catalogue/items/{catalogue.id}",
        "image": None,
    }
    assert "owner_user_id" not in created.text

    public_detail = await reader.get(f"/api/v1/community/posts/{post['id']}")
    assert public_detail.status_code == 200
    assert public_detail.json()["author"]["handle"] == "community-owner"
    for locale, title in [("ru", "Модель из каталога"), ("en", "Neutral linked model")]:
        localized = await reader.get(
            f"/api/v1/community/posts/{post['id']}", headers={"X-OMA-Locale": locale}
        )
        assert localized.json()["linked_objects"][0]["title"] == title
        assert localized.json()["body"] == post["body"]

    async with database.sessions() as session, session.begin():
        with pytest.raises(IntegrityError) as constraint_error:
            async with session.begin_nested():
                await session.execute(
                    text(
                        "INSERT INTO post_linked_objects "
                        "(id, post_id, link_kind, role, position, catalogue_item_id, collection_id) "
                        "VALUES (:id, :post, 'catalogue_item', 'reference', 1, :catalogue, "
                        ":collection)"
                    ),
                    {
                        "id": uuid4(),
                        "post": UUID(post["id"]),
                        "catalogue": catalogue.id,
                        "collection": UUID(collection["id"]),
                    },
                )
        assert "ck_post_linked_objects_exact_target" in str(constraint_error.value.orig)

    updated = await owner.patch(
        f"/api/v1/community/posts/{post['id']}",
        headers=owner_headers,
        json={
            "expected_updated_at": post["updated_at"],
            "body": "Followers can now read this note.",
            "audience": "followers",
        },
    )
    assert updated.status_code == 200, updated.text
    assert (await reader.get(f"/api/v1/community/posts/{post['id']}")).status_code == 404
    assert (await follower.get(f"/api/v1/community/posts/{post['id']}")).status_code == 404

    rejected_null_update = await owner.patch(
        f"/api/v1/community/posts/{post['id']}",
        headers=owner_headers,
        json={"expected_updated_at": updated.json()["updated_at"], "body": None},
    )
    assert rejected_null_update.status_code == 422

    followed = await follower.post(
        "/api/v1/follows/profiles/community-owner",
        headers=follower_headers,
    )
    assert followed.status_code == 200
    follower_detail = await follower.get(f"/api/v1/community/posts/{post['id']}")
    assert follower_detail.status_code == 200
    assert follower_detail.json()["body"] == "Followers can now read this note."

    page = await follower.get("/api/v1/public-profiles/community-owner/posts?limit=1")
    assert page.status_code == 200
    assert [row["id"] for row in page.json()["items"]] == [post["id"]]

    other_delete = await follower.delete(
        f"/api/v1/community/posts/{post['id']}", headers=follower_headers
    )
    assert other_delete.status_code == 404
    deleted = await owner.delete(f"/api/v1/community/posts/{post['id']}", headers=owner_headers)
    assert deleted.status_code == 204
    assert (await owner.get(f"/api/v1/community/posts/{post['id']}")).status_code == 404
    async with database.sessions() as session:
        stored = await session.get(Post, UUID(post["id"]))
        assert stored is not None
        assert stored.body is None and stored.deleted_at is not None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(PostLinkedObject)
                .where(PostLinkedObject.post_id == stored.id)
            )
            == 0
        )


@pytest.mark.integration
async def test_link_projection_fails_closed_after_collection_becomes_private_and_paginates(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    owner, _follower, reader, database, settings, storage = community_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    headers = await _create_profile(
        owner,
        database,
        settings,
        email="community-pagination@example.com",
        handle="community-pages",
    )
    collection = (await owner.get("/api/v1/collections")).json()[0]
    async with database.sessions.begin() as session:
        stored = await session.get(Collection, UUID(collection["id"]), with_for_update=True)
        assert stored is not None
        stored.visibility = ResourceVisibility.PUBLIC

    ids: list[str] = []
    for index in range(3):
        response = await owner.post(
            "/api/v1/community/posts",
            headers=headers,
            json={
                "body": f"Chronological post {index}",
                "audience": "public",
                "links": [
                    {
                        "kind": "collection",
                        "target_id": collection["id"],
                        "role": "reference",
                    }
                ],
            },
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).join(User).where(User.email == "community-pagination@example.com")
        )
        assert profile is not None
        profile.location = "Helsinki"
        profile_owner_id = profile.owner_user_id
        session.add(
            PublicProfilePublicationConsent(
                user_id=profile_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )

    async def projected_link_state() -> str:
        async with database.sessions() as session:
            link = await session.scalar(
                select(PostLinkedObject).where(PostLinkedObject.post_id == UUID(ids[-1]))
            )
            assert link is not None
            projections = await CommunityLinkResolverRegistry().project_links(
                session, storage, settings, [link]
            )
        return projections[link.id].state

    assert await projected_link_state() == "available"
    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=profile_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    assert await projected_link_state() == "unavailable"

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=profile_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
    assert await projected_link_state() == "available"

    first = await reader.get("/api/v1/public-profiles/community-pages/posts?limit=2")
    assert first.status_code == 200
    assert len(first.json()["items"]) == 2
    assert first.json()["next_cursor"]
    second = await reader.get(
        "/api/v1/public-profiles/community-pages/posts",
        params={"limit": 2, "cursor": first.json()["next_cursor"]},
    )
    assert second.status_code == 200
    assert len(second.json()["items"]) == 1
    assert set(ids) == {row["id"] for row in first.json()["items"] + second.json()["items"]}

    async with database.sessions.begin() as session:
        stored = await session.get(Collection, UUID(collection["id"]), with_for_update=True)
        assert stored is not None
        stored.visibility = ResourceVisibility.PRIVATE
    detail = await reader.get(f"/api/v1/community/posts/{ids[-1]}")
    assert detail.status_code == 200
    assert detail.json()["linked_objects"] == [
        {
            "kind": "collection",
            "role": "reference",
            "state": "unavailable",
            "title": None,
            "subtitle": None,
            "route": None,
            "image": None,
        }
    ]


@pytest.mark.integration
async def test_post_media_reuses_validated_private_storage_and_deletes_objects(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    owner, _follower, reader, database, settings, storage = community_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    headers = await _create_profile(
        owner,
        database,
        settings,
        email="community-media@example.com",
        handle="community-media",
    )
    created = await owner.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": "A post with private object-storage media.", "audience": "public"},
    )
    post_id = created.json()["id"]
    intent = await owner.post(
        f"/api/v1/community/posts/{post_id}/media/upload-intent",
        headers=headers,
        json={"filename": "model.png", "media_type": "image/png"},
    )
    assert intent.status_code == 201, intent.text
    media_id = UUID(intent.json()["media_id"])
    upload_key = intent.json()["upload"]["fields"]["key"]
    image = Image.new("RGB", (900, 700), color=(48, 82, 70))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    storage.objects[upload_key] = buffer.getvalue()
    finalized = await owner.post(
        f"/api/v1/community/posts/media/{media_id}/finalize",
        headers=headers,
    )
    assert finalized.status_code == 200, finalized.text
    async with database.sessions() as session:
        media = await session.get(PostMedia, media_id)
        assert media is not None and media.owner_user_id is not None
        owner_id = media.owner_user_id
    assert (
        await process_post_media(
            database.sessions,
            storage,
            settings,
            media_id=media_id,
            owner_user_id=owner_id,
        )
        == "post-media-ready"
    )
    detail = await reader.get(f"/api/v1/community/posts/{post_id}")
    assert detail.status_code == 200
    projected = detail.json()["media"]
    assert len(projected) == 1 and projected[0]["state"] == "ready"
    assert projected[0]["image"]["url"].startswith("https://storage.test/read/")
    assert "community/posts/" not in str(projected[0].keys())

    deleted = await owner.delete(f"/api/v1/community/posts/{post_id}", headers=headers)
    assert deleted.status_code == 204
    async with database.sessions() as session:
        media = await session.get(PostMedia, media_id)
        assert media is not None and media.deleted_at is not None
        deleted_at = media.deleted_at
    assert (
        await delete_post_media_objects(
            database.sessions,
            storage,
            media_id=media_id,
            owner_user_id=owner_id,
            expected_deleted_at=deleted_at,
        )
        == "post-media-objects-deleted"
    )
    assert not [key for key in storage.objects if str(media_id) in key]


@pytest.mark.integration
async def test_erased_author_projection_and_follower_post_fail_closed(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    owner, _follower, reader, database, settings, _storage = community_context
    await _create_profile(
        reader, database, settings, email="observer@example.com", handle="observer"
    )
    headers = await _create_profile(
        owner,
        database,
        settings,
        email="community-erased@example.com",
        handle="community-erased",
    )
    public = await owner.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": "Public authorship survives without identity.", "audience": "public"},
    )
    followers = await owner.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": "Follower audience must close.", "audience": "followers"},
    )
    erased_at = utcnow()
    async with database.sessions.begin() as session:
        rows = list(
            await session.scalars(
                select(Post).where(
                    Post.id.in_([UUID(public.json()["id"]), UUID(followers.json()["id"])])
                )
            )
        )
        for row in rows:
            row.author_user_id = None
            row.author_public_profile_id = None
            row.author_erased_at = erased_at

    public_read = await reader.get(f"/api/v1/community/posts/{public.json()['id']}")
    assert public_read.status_code == 200
    assert public_read.json()["author"] == {
        "state": "erased",
        "handle": None,
        "display_name": None,
    }
    assert "community-erased" not in public_read.text
    assert (
        await reader.get(f"/api/v1/community/posts/{followers.json()['id']}")
    ).status_code == 404


@pytest.mark.integration
async def test_post_create_rate_limit_uses_separate_bounded_event_budget(
    community_context: tuple[
        AsyncClient, AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    owner, _follower, _anonymous, database, settings, _storage = community_context
    headers = await _create_profile(
        owner,
        database,
        settings,
        email="community-rate@example.com",
        handle="community-rate",
    )
    async with database.sessions.begin() as session:
        user = await session.scalar(select(User).where(User.email == "community-rate@example.com"))
        assert user is not None
        now = utcnow()
        for index in range(10):
            session.add(
                CommunityAbuseEvent(
                    id=uuid4(),
                    user_id=user.id,
                    event_type=CommunityAbuseEventType.COMMUNITY_POST_CREATED.value,
                    created_at=now - timedelta(seconds=index + 1),
                )
            )
    limited = await owner.post(
        "/api/v1/community/posts",
        headers=headers,
        json={"body": "This exceeds the bounded burst budget.", "audience": "public"},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "COMMUNITY_RATE_LIMITED"
    assert limited.json()["detail"]["retry_after_seconds"] > 0


@pytest.mark.asyncio
async def test_community_routes_fail_closed_independently() -> None:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/test"),
        messaging_exchange_enabled=True,
        community_network_enabled=False,
    )

    class DatabaseStub:
        async def dispose(self) -> None:
            return None

    app = create_app(settings=settings, database=DatabaseStub())  # type: ignore[arg-type]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/community/posts/00000000-0000-0000-0000-000000000001")
        assert response.status_code == 404
        assert response.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}
        for method, path in (
            ("POST", "/api/v1/community/feed/impressions"),
            (
                "PUT",
                "/api/v1/community/feed/preferences/posts/00000000-0000-0000-0000-000000000001",
            ),
        ):
            gated = await client.request(method, path, json={})
            assert gated.status_code == 404
            assert gated.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}
        capabilities = await client.get("/api/v1/runtime-capabilities")
        assert capabilities.json() == {
            "messaging_exchange_enabled": True,
            "community_network_enabled": False,
        }
