"""P4.2 owner-only visibility and effective-policy acceptance tests."""

from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import Collection, CollectionItem, Media, User
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def privacy_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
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


def _profile_payload() -> dict[str, object]:
    return {
        "handle": "privacy-owner",
        "display_name": "Privacy owner",
        "interests": [],
        "links": [],
        "publication_consent": {
            "version": "2026-10-17",
            "confirmed": True,
            "fields": ["handle", "display_name"],
        },
    }


async def _set_visibility(
    client: AsyncClient, headers: dict[str, str], path: str, visibility: str
) -> object:
    current = await client.get(path)
    assert current.status_code == 200, current.text
    changed = await client.put(
        path,
        headers=headers,
        json={"visibility": visibility, "expected_updated_at": current.json()["updated_at"]},
    )
    assert changed.status_code == 200, changed.text
    return changed


@pytest.mark.integration
async def test_private_defaults_profile_gate_independence_and_wishlist_setting(
    privacy_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = privacy_context
    headers = await _register_verify_login(
        client, database, settings, email="privacy-owner@example.com"
    )
    collection = (await client.get("/api/v1/collections")).json()[0]
    assert collection["visibility"] == "private"
    item = await client.post(
        f"/api/v1/collections/{collection['id']}/items",
        headers=headers,
        json={"name": "Private physical model"},
    )
    assert item.status_code == 201
    assert item.json()["visibility"] == "private"

    collection_path = f"/api/v1/privacy/collections/{collection['id']}"
    item_path = f"/api/v1/privacy/items/{item.json()['id']}"
    wishlist_path = "/api/v1/privacy/wishlist"
    assert (await client.get(collection_path)).json()["reason"] == "resource_private"

    for path in (collection_path, item_path, wishlist_path):
        current = (await client.get(path)).json()
        denied = await client.put(
            path,
            headers=headers,
            json={"visibility": "public", "expected_updated_at": current["updated_at"]},
        )
        assert denied.status_code == 403
        assert denied.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    profile = await client.post("/api/v1/public-profile", headers=headers, json=_profile_payload())
    assert profile.status_code == 201
    for path in (collection_path, item_path, wishlist_path):
        await _set_visibility(client, headers, path, "public")
    assert (await client.get(collection_path)).json()["effectively_public"] is True
    assert (await client.get(item_path)).json()["effectively_public"] is True
    assert (await client.get(wishlist_path)).json()["effectively_public"] is True

    private_collection = await _set_visibility(client, headers, collection_path, "private")
    assert private_collection.json()["effectively_public"] is False
    assert (await client.get(item_path)).json()["effectively_public"] is True

    private_item = await _set_visibility(client, headers, item_path, "private")
    await _set_visibility(client, headers, collection_path, "public")
    assert private_item.json()["reason"] == "resource_private"
    assert (await client.get(collection_path)).json()["effectively_public"] is True
    assert (await client.get(item_path)).json()["effectively_public"] is False

    profile = await client.get("/api/v1/public-profile")
    deactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": profile.json()["updated_at"], "active": False},
    )
    assert deactivated.status_code == 200
    suppressed = await client.get(collection_path)
    assert suppressed.json()["visibility"] == "public"
    assert suppressed.json()["reason"] == "profile_inactive"
    reactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": deactivated.json()["updated_at"], "active": True},
    )
    assert reactivated.status_code == 200
    assert (await client.get(collection_path)).json()["effectively_public"] is True

    async with database.sessions() as session:
        persisted_collection = await session.scalar(
            select(Collection).where(Collection.id == collection["id"])
        )
        persisted_item = await session.scalar(
            select(CollectionItem).where(CollectionItem.id == item.json()["id"])
        )
        owner = await session.scalar(select(User).where(User.email == "privacy-owner@example.com"))
        assert persisted_collection is not None and persisted_collection.visibility == "public"
        assert persisted_item is not None and persisted_item.visibility == "private"
        assert owner is not None and owner.wishlist_visibility == "public"


@pytest.mark.integration
async def test_visibility_is_owner_only_stale_safe_and_adds_no_public_content_route(
    privacy_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = privacy_context
    owner_headers = await sign_in_member(
        owner, database, settings, email="visibility-owner@example.com"
    )
    collection = (await owner.get("/api/v1/collections")).json()[0]
    item = await owner.post(
        f"/api/v1/collections/{collection['id']}/items",
        headers=owner_headers,
        json={"name": "Owner-only model"},
    )
    collection_path = f"/api/v1/privacy/collections/{collection['id']}"
    item_path = f"/api/v1/privacy/items/{item.json()['id']}"
    item_current = await owner.get(item_path)
    current = await owner.get(collection_path)
    first = await owner.put(
        collection_path,
        headers=owner_headers,
        json={"visibility": "public", "expected_updated_at": current.json()["updated_at"]},
    )
    assert first.status_code == 200
    stale = await owner.put(
        collection_path,
        headers=owner_headers,
        json={"visibility": "private", "expected_updated_at": current.json()["updated_at"]},
    )
    assert stale.status_code == 409

    other = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        other_headers = await sign_in_member(
            other, database, settings, email="visibility-other@example.com"
        )
        assert (await other.get(collection_path)).status_code == 404
        assert (
            await other.put(
                item_path,
                headers=other_headers,
                json={
                    "visibility": "public",
                    "expected_updated_at": item_current.json()["updated_at"],
                },
            )
        ).status_code == 404
    finally:
        await other.aclose()

    anonymous = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        assert (await anonymous.get(collection_path)).status_code == 401
        assert (await anonymous.get(item_path)).status_code == 401
        assert (
            await anonymous.get(f"/api/v1/public/collections/{collection['id']}")
        ).status_code == 404
        assert (await anonymous.get(f"/api/v1/public/items/{item.json()['id']}")).status_code == 404
    finally:
        await anonymous.aclose()


@pytest.mark.integration
async def test_private_media_remains_private_when_item_is_public(
    privacy_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = privacy_context
    headers = await sign_in_member(
        client, database, settings, email="private-media-owner@example.com"
    )
    collection = (await client.get("/api/v1/collections")).json()[0]
    item = await client.post(
        f"/api/v1/collections/{collection['id']}/items",
        headers=headers,
        json={"name": "Public-eligible item"},
    )
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item.json()['id']}", "public")
    async with database.sessions.begin() as session:
        owner_id = await session.scalar(
            select(User.id).where(User.email == "private-media-owner@example.com")
        )
        assert owner_id is not None
        session.add(
            Media(
                owner_user_id=owner_id,
                collection_item_id=UUID(item.json()["id"]),
                quarantine_storage_key="quarantine/private.jpg",
                original_filename="private.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )

    anonymous = AsyncClient(
        transport=ASGITransport(app=create_app(settings, database)), base_url=ORIGIN
    )
    try:
        assert (await anonymous.get(f"/api/v1/items/{item.json()['id']}/media")).status_code == 401
    finally:
        await anonymous.aclose()
    async with database.sessions() as session:
        media = await session.scalar(select(Media).where(Media.original_filename == "private.jpg"))
        assert media is not None
