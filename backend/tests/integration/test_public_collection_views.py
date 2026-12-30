"""P4.3 privacy-safe member Collection and Item projection acceptance tests."""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import cast
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.api import public_collection_views as public_views_api
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    Collection,
    CollectionItem,
    Media,
    PublicProfile,
    PublicProfileStatus,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

ORIGIN = "http://testserver"


@pytest.fixture
async def public_views_context() -> AsyncIterator[
    tuple[AsyncClient, Database, Settings, MemoryStorage]
]:
    database_url = isolated_database_url()
    settings = Settings(
        messaging_exchange_enabled=True,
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
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings, storage
    await database.dispose()


@pytest.fixture
async def member_viewer(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> AsyncIterator[AsyncClient]:
    _, database, settings, storage = public_views_context
    app = create_app(settings, database, cast(ObjectStorage, storage))
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reader:
        await sign_in_member(reader, database, settings, email="member_viewer@example.com")
        yield reader


async def _profile_and_default_collection(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
) -> tuple[dict[str, str], dict[str, object]]:
    headers = await _register_verify_login(client, database, settings, email=email)
    created = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": handle,
            "display_name": f"Collector {handle}",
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
    collection = (await client.get("/api/v1/collections")).json()[0]
    return headers, collection


async def _set_visibility(
    client: AsyncClient, headers: dict[str, str], path: str, visibility: str = "public"
) -> None:
    current = await client.get(path)
    assert current.status_code == 200
    response = await client.put(
        path,
        headers=headers,
        json={"visibility": visibility, "expected_updated_at": current.json()["updated_at"]},
    )
    assert response.status_code == 200, response.text


async def _create_item(
    client: AsyncClient,
    headers: dict[str, str],
    collection_id: str,
    *,
    name: str,
    private_notes: str = "PRIVATE NOTE",
) -> dict[str, object]:
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": name,
            "description": f"Public description for {name}",
            "private_notes": private_notes,
            "prototype_brand": "Москвич",
            "prototype_model": "408",
            "model_manufacturer": "Тантал",
            "model_number": "A1",
            "issue_number": "SECRET ISSUE 007",
            "article_number": "С-СО-51Д",
            "series": "Numbered",
            "scale": "1:43",
            "colour": "Red",
            "colour_hex": "#AA0000",
            "condition": "excellent",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.integration
async def test_public_collection_and_item_allowlists_enforce_independent_visibility_and_parent_hiding(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, public_collection = await _profile_and_default_collection(
        client, database, settings, email="public-owner@example.com", handle="public-owner"
    )
    private_collection_response = await client.post(
        "/api/v1/collections",
        headers=headers,
        json={"name": "Private shelf", "description": "SECRET SHELF"},
    )
    private_collection = private_collection_response.json()
    public_item = await _create_item(
        client, headers, str(public_collection["id"]), name="Alpha model"
    )
    acquisition = await client.put(
        f"/api/v1/items/{public_item['id']}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "purchase",
            "seller_name": "SECRET SELLER",
            "source": "SECRET SOURCE",
            "price": "999.9900",
            "currency": "EUR",
            "notes": "SECRET ACQUISITION NOTE",
        },
    )
    assert acquisition.status_code == 200
    private_item = await _create_item(
        client, headers, str(public_collection["id"]), name="Hidden model"
    )
    standalone_item = await _create_item(
        client, headers, str(private_collection["id"]), name="Standalone model"
    )
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{public_collection['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{public_item['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{standalone_item['id']}")

    collection_url = f"/api/v1/public-profiles/public-owner/collections/{public_collection['slug']}"
    response = await client.get(collection_url)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert set(payload) == {
        "slug",
        "name",
        "description",
        "owner",
        "items",
        "page",
        "page_size",
        "total",
    }
    assert payload["total"] == 1
    assert [item["name"] for item in payload["items"]] == ["Alpha model"]
    assert set(payload["owner"]) == {"handle", "display_name"}
    public_item_payload = payload["items"][0]
    assert set(public_item_payload) == {
        "public_id",
        "name",
        "description",
        "vehicle_type",
        "prototype_brand",
        "prototype_model",
        "model_manufacturer",
        "model_number",
        "article_number",
        "series",
        "scale",
        "colour",
        "colour_hex",
        "production_date",
        "condition",
        "catalogue",
        "selected_photo",
    }
    assert public_item_payload["selected_photo"] is None
    forbidden = (
        "PRIVATE NOTE",
        "SECRET SELLER",
        "SECRET SOURCE",
        "SECRET ACQUISITION NOTE",
        "SECRET ISSUE 007",
        "999.9900",
        "Hidden model",
        "private_notes",
        "collection_id",
        "owner_user_id",
        "seller",
        "valuation",
        "purchase",
        "primary_thumbnail_url",
    )
    assert all(value not in response.text for value in forbidden)

    standalone = await client.get(
        f"/api/v1/public-profiles/public-owner/items/{standalone_item['id']}"
    )
    assert standalone.status_code == 200
    assert standalone.json()["collection"] is None
    assert "Private shelf" not in standalone.text
    assert "SECRET SHELF" not in standalone.text
    assert (
        await client.get(f"/api/v1/public-profiles/public-owner/items/{private_item['id']}")
    ).status_code == 404
    assert (
        await client.get(
            f"/api/v1/public-profiles/public-owner/collections/{private_collection['slug']}"
        )
    ).status_code == 404


@pytest.mark.integration
async def test_public_routes_fail_closed_for_identity_lifecycle_and_cross_owner_guesses(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client, database, settings, email="lifecycle-owner@example.com", handle="lifecycle-owner"
    )
    item = await _create_item(client, headers, str(collection["id"]), name="Lifecycle model")
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{collection['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}")
    collection_url = f"/api/v1/public-profiles/lifecycle-owner/collections/{collection['slug']}"
    item_url = f"/api/v1/public-profiles/lifecycle-owner/items/{item['id']}"
    assert (await member_viewer.get(collection_url)).status_code == 200
    assert (await member_viewer.get(item_url)).status_code == 200
    assert (
        await member_viewer.get("/api/v1/public-profiles/lifecycle-owner/items/not-a-uuid")
    ).status_code == 404
    assert (
        await member_viewer.get(f"/api/v1/public-profiles/wrong-owner/items/{item['id']}")
    ).status_code == 404

    profile = await client.get("/api/v1/public-profile")
    deactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": profile.json()["updated_at"], "active": False},
    )
    assert deactivated.status_code == 200
    assert (await member_viewer.get(collection_url)).status_code == 404
    assert (await member_viewer.get(item_url)).status_code == 404
    reactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": deactivated.json()["updated_at"], "active": True},
    )
    assert reactivated.status_code == 200

    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "lifecycle-owner@example.com")
        )
        assert owner is not None
        owner.status = UserStatus.DISABLED
    assert (await member_viewer.get(collection_url)).status_code == 404
    assert (await member_viewer.get(item_url)).status_code == 404
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "lifecycle-owner@example.com")
        )
        assert owner is not None
        owner.status = UserStatus.ACTIVE
    assert (await member_viewer.get(collection_url)).status_code == 200
    assert (await member_viewer.get(item_url)).status_code == 200

    await _set_visibility(
        client, headers, f"/api/v1/privacy/collections/{collection['id']}", "private"
    )
    assert (await member_viewer.get(collection_url)).status_code == 404
    assert (await member_viewer.get(item_url)).status_code == 200
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}", "private")
    assert (await member_viewer.get(item_url)).status_code == 404
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}", "public")
    async with database.sessions.begin() as session:
        stored = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored is not None
        stored.lifecycle_status = "sold"
        stored.archived_at = utcnow()
    assert (await member_viewer.get(item_url)).status_code == 404
    await _set_visibility(
        client, headers, f"/api/v1/privacy/collections/{collection['id']}", "public"
    )
    async with database.sessions.begin() as session:
        stored_collection = await session.get(Collection, UUID(str(collection["id"])))
        assert stored_collection is not None
        stored_collection.archived_at = utcnow()
    assert (await member_viewer.get(collection_url)).status_code == 404
    async with database.sessions.begin() as session:
        stored = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored is not None
        stored.deleted_at = utcnow()
        stored.purge_after = utcnow() + timedelta(days=30)
    assert (await member_viewer.get(item_url)).status_code == 404


@pytest.mark.integration
async def test_public_item_uses_only_approved_catalogue_media_and_never_private_media(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client, database, settings, email="media-owner@example.com", handle="media-owner"
    )
    item = await _create_item(client, headers, str(collection["id"]), name="Illustrated model")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}")
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "media-owner@example.com"))
        assert owner is not None
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Catalogue maker")
        catalogue_item = await service.create_item(manufacturer_id=maker.id, name="Catalogue model")
        personal_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert personal_item is not None
        personal_item.catalogue_item_id = catalogue_item.id
        session.add(
            Media(
                owner_user_id=owner.id,
                collection_item_id=personal_item.id,
                quarantine_storage_key="private/do-not-publish",
                original_filename="private-owner-photo.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )
        approved = CatalogueMedia(
            catalogue_item_id=catalogue_item.id,
            original_target_catalogue_item_id=catalogue_item.id,
            submitter_user_id=owner.id,
            reviewer_user_id=owner.id,
            quarantine_storage_key="catalogue/quarantine/approved",
            original_storage_key="catalogue/original/approved",
            original_filename="prototype.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=4,
            width=640,
            height=400,
            content_sha256=b"a" * 32,
            processing_status=CatalogueMediaStatus.APPROVED,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="base_vehicle",
            rights_basis="generated",
            rights_declaration_version="test-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            review_fingerprint=b"b" * 32,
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
                kind="thumbnail",
                storage_key="catalogue-media/approved-thumbnail.webp",
                media_type="image/webp",
                byte_size=4,
                width=320,
                height=200,
            )
        )
    storage.objects["catalogue-media/approved-thumbnail.webp"] = b"safe"

    response = await member_viewer.get(f"/api/v1/public-profiles/media-owner/items/{item['id']}")
    assert response.status_code == 200, response.text
    assert response.json()["catalogue"]["primary_image"] is None
    assert "private-owner-photo" not in response.text
    assert "private/do-not-publish" not in response.text
    profile_content = await member_viewer.get("/api/v1/public-profiles/media-owner/content")
    assert profile_content.status_code == 200, profile_content.text
    assert profile_content.json()["items"][0]["catalogue"]["primary_image"] is None
    assert profile_content.json()["collections"] == []
    assert "private-owner-photo" not in profile_content.text
    assert "private/do-not-publish" not in profile_content.text
    anonymous_app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(
        transport=ASGITransport(app=anonymous_app), base_url=ORIGIN
    ) as anonymous:
        assert (await anonymous.get(f"/api/v1/items/{item['id']}/media")).status_code == 401

    async with database.sessions.begin() as session:
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "media-owner")
        )
        assert profile is not None
        profile.status = PublicProfileStatus.INACTIVE
    assert (
        await member_viewer.get(f"/api/v1/public-profiles/media-owner/items/{item['id']}")
    ).status_code == 404
    assert (
        await member_viewer.get("/api/v1/public-profiles/media-owner/content")
    ).status_code == 404


@pytest.mark.integration
async def test_public_lists_request_thumbnail_but_standalone_item_requests_detail_derivative(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="derivative-owner@example.com",
        handle="derivative-owner",
    )
    item = await _create_item(client, headers, str(collection["id"]), name="Detailed model")
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{collection['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}")
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Derivative maker")
        catalogue_item = await service.create_item(
            manufacturer_id=maker.id,
            name="Derivative Catalogue model",
        )
        personal_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert personal_item is not None
        personal_item.catalogue_item_id = catalogue_item.id

    requested_kinds: list[str] = []

    async def capture_projection(
        *_args: object,
        derivative_kind: str,
        **_kwargs: object,
    ) -> dict[UUID, object]:
        requested_kinds.append(derivative_kind)
        return {}

    monkeypatch.setattr(public_views_api, "primary_image_projections", capture_projection)

    collection_response = await client.get(
        f"/api/v1/public-profiles/derivative-owner/collections/{collection['slug']}"
    )
    detail_response = await client.get(
        f"/api/v1/public-profiles/derivative-owner/items/{item['id']}"
    )
    assert collection_response.status_code == 200
    assert detail_response.status_code == 200
    assert requested_kinds == ["thumbnail", "detail"]


@pytest.mark.integration
async def test_public_profile_content_lists_only_explicit_public_resources_and_excludes_share_links(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, public_collection = await _profile_and_default_collection(
        client, database, settings, email="profile-content@example.com", handle="content-owner"
    )
    private_collection_response = await client.post(
        "/api/v1/collections",
        headers=headers,
        json={"name": "Private linked shelf", "description": "SECRET COLLECTION"},
    )
    assert private_collection_response.status_code == 201
    private_collection = private_collection_response.json()

    public_item = await _create_item(
        client, headers, str(public_collection["id"]), name="Alpha public model"
    )
    private_shared_item = await _create_item(
        client,
        headers,
        str(public_collection["id"]),
        name="Hidden shared model",
        private_notes="SECRET ITEM NOTE",
    )
    standalone_public_item = await _create_item(
        client,
        headers,
        str(private_collection["id"]),
        name="Beta standalone model",
    )
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{public_collection['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{public_item['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{standalone_public_item['id']}")
    acquisition = await client.put(
        f"/api/v1/items/{public_item['id']}/acquisition",
        headers=headers,
        json={
            "acquisition_type": "purchase",
            "seller_name": "SECRET SELLER",
            "source": "SECRET SOURCE",
            "price": "123.4500",
            "currency": "EUR",
            "notes": "SECRET ACQUISITION NOTE",
        },
    )
    assert acquisition.status_code == 200

    collection_link = await client.post(
        f"/api/v1/share-links/collections/{private_collection['id']}", headers=headers
    )
    item_link = await client.post(
        f"/api/v1/share-links/items/{private_shared_item['id']}", headers=headers
    )
    assert collection_link.status_code == 201
    assert item_link.status_code == 201
    collection_token = collection_link.json()["share_path"].removeprefix("/s/")
    item_token = item_link.json()["share_path"].removeprefix("/s/")
    assert (await client.get(f"/api/v1/shared/{collection_token}")).status_code == 200
    assert (await client.get(f"/api/v1/shared/{item_token}")).status_code == 200

    response = await client.get(
        "/api/v1/public-profiles/content-owner/content",
        params={
            "collections_page": 1,
            "collections_page_size": 1,
            "items_page": 1,
            "items_page_size": 12,
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert set(payload) == {
        "collections",
        "collections_page",
        "collections_page_size",
        "collections_total",
        "items",
        "items_page",
        "items_page_size",
        "items_total",
    }
    assert payload["collections_total"] == 1
    assert payload["collections"] == [
        {
            "slug": public_collection["slug"],
            "name": public_collection["name"],
            "description": public_collection["description"],
            "public_item_count": 1,
            "hero_image": None,
        }
    ]
    assert payload["items_total"] == 2
    assert [item["name"] for item in payload["items"]] == [
        "Alpha public model",
        "Beta standalone model",
    ]
    assert payload["items"][0]["collection"] == {
        "slug": public_collection["slug"],
        "name": public_collection["name"],
    }
    assert payload["items"][1]["collection"] is None
    assert set(payload["items"][0]) == {
        "public_id",
        "name",
        "description",
        "vehicle_type",
        "prototype_brand",
        "prototype_model",
        "model_manufacturer",
        "model_number",
        "article_number",
        "series",
        "scale",
        "colour",
        "colour_hex",
        "production_date",
        "condition",
        "catalogue",
        "collection",
        "selected_photo",
    }
    assert payload["items"][0]["selected_photo"] is None
    for forbidden in (
        "Private linked shelf",
        "SECRET COLLECTION",
        "Hidden shared model",
        "SECRET ITEM NOTE",
        "SECRET SELLER",
        "SECRET SOURCE",
        "SECRET ACQUISITION NOTE",
        "123.4500",
        collection_token,
        item_token,
        collection_link.json()["token_hint"],
        item_link.json()["token_hint"],
        "share_path",
        "owner_user_id",
        "private_notes",
        "valuation",
    ):
        assert forbidden not in response.text


@pytest.mark.integration
async def test_public_profile_content_is_bounded_ordered_and_fails_closed(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client, database, settings, email="profile-pages@example.com", handle="profile-pages"
    )
    for name in ("Charlie", "alpha", "Bravo"):
        item = await _create_item(client, headers, str(collection["id"]), name=name)
        await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{collection['id']}")

    first = await client.get(
        "/api/v1/public-profiles/profile-pages/content",
        params={"items_page": 1, "items_page_size": 2},
    )
    second = await client.get(
        "/api/v1/public-profiles/profile-pages/content",
        params={"items_page": 2, "items_page_size": 2},
    )
    assert [item["name"] for item in first.json()["items"]] == ["alpha", "Bravo"]
    assert [item["name"] for item in second.json()["items"]] == ["Charlie"]
    assert first.json()["items_total"] == 3
    assert (
        await client.get(
            "/api/v1/public-profiles/profile-pages/content",
            params={"items_page_size": 25},
        )
    ).status_code == 422

    profile = await client.get("/api/v1/public-profile")
    hidden = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": profile.json()["updated_at"], "active": False},
    )
    assert hidden.status_code == 200
    assert (
        await member_viewer.get("/api/v1/public-profiles/profile-pages/content")
    ).status_code == 404
    visible = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": hidden.json()["updated_at"], "active": True},
    )
    assert visible.status_code == 200

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "profile-pages@example.com"))
        assert owner is not None
        owner.status = UserStatus.DISABLED
    assert (
        await member_viewer.get("/api/v1/public-profiles/profile-pages/content")
    ).status_code == 404

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "profile-pages@example.com"))
        assert owner is not None
        owner.status = UserStatus.ACTIVE
        archived_item = await session.scalar(
            select(CollectionItem).where(CollectionItem.name == "Charlie")
        )
        assert archived_item is not None
        archived_item.lifecycle_status = "sold"
        archived_item.archived_at = utcnow()
        archived_collection = await session.get(Collection, UUID(str(collection["id"])))
        assert archived_collection is not None
        archived_collection.archived_at = utcnow()
    lifecycle_filtered = await member_viewer.get("/api/v1/public-profiles/profile-pages/content")
    assert lifecycle_filtered.status_code == 200
    assert lifecycle_filtered.json()["collections_total"] == 0
    assert lifecycle_filtered.json()["items_total"] == 2
    assert all(item["collection"] is None for item in lifecycle_filtered.json()["items"])
