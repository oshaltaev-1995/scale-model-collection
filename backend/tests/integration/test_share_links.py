"""P4.4 bearer capability and privacy-safe share projection tests."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import publish_profile, sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)
from tests.removal_commands import removal_payload, restore_payload

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    Collection,
    CollectionItem,
    Media,
    PublicProfile,
    ShareLink,
    User,
    UserStatus,
)
from scale_model_collection.security import token_digest, utcnow

pytest_plugins = ("tests.integration.test_public_collection_views",)


def _raw_token(created: dict[str, object]) -> str:
    path = str(created["share_path"])
    assert path.startswith("/s/")
    return path.removeprefix("/s/")


@pytest.mark.integration
async def test_private_collection_share_is_live_safe_hashed_and_revocable(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client, database, settings, email="share-owner@example.com", handle="share-owner"
    )
    first = await _create_item(client, headers, str(collection["id"]), name="First shared model")
    assert (
        await client.post(f"/api/v1/share-links/collections/{collection['id']}")
    ).status_code == 403
    acquisition = await client.put(
        f"/api/v1/items/{first['id']}/acquisition",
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
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "share-owner@example.com"))
        assert owner is not None
        session.add(
            Media(
                owner_user_id=owner.id,
                collection_item_id=UUID(str(first["id"])),
                quarantine_storage_key="private/share-must-not-publish",
                original_filename="private-share-photo.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Shared Catalogue maker")
        catalogue_item = await service.create_item(
            manufacturer_id=maker.id,
            name="Shared Catalogue model",
        )
        personal_item = await session.get(CollectionItem, UUID(str(first["id"])))
        assert personal_item is not None
        personal_item.catalogue_item_id = catalogue_item.id
        approved = CatalogueMedia(
            catalogue_item_id=catalogue_item.id,
            original_target_catalogue_item_id=catalogue_item.id,
            submitter_user_id=owner.id,
            reviewer_user_id=owner.id,
            quarantine_storage_key="catalogue/quarantine/share-approved",
            original_storage_key="catalogue/original/share-approved",
            original_filename="share-prototype.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=4,
            width=640,
            height=400,
            content_sha256=b"s" * 32,
            processing_status=CatalogueMediaStatus.APPROVED,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="test-v1",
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
                kind="thumbnail",
                storage_key="catalogue-media/share-approved-thumbnail.webp",
                media_type="image/webp",
                byte_size=4,
                width=320,
                height=200,
            )
        )
    storage.objects["catalogue-media/share-approved-thumbnail.webp"] = b"safe"

    created_response = await client.post(
        f"/api/v1/share-links/collections/{collection['id']}", headers=headers
    )
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()
    raw = _raw_token(created)
    assert len(raw) == 43
    assert created["target_type"] == "collection"
    assert created["active"] is True

    async with database.sessions() as session:
        link = await session.scalar(select(ShareLink))
        assert link is not None
        assert link.token_hash == token_digest(raw)
        assert raw.encode() != link.token_hash
        assert link.collection_id == UUID(str(collection["id"]))
        assert link.collection_item_id is None
        stored_collection = await session.get(Collection, UUID(str(collection["id"])))
        assert stored_collection is not None and stored_collection.visibility == "private"
        events = list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.resource_type == "share_link")
            )
        )
        assert events and all(raw not in str(event.metadata_json) for event in events)

    duplicate = await client.post(
        f"/api/v1/share-links/collections/{collection['id']}", headers=headers
    )
    assert duplicate.status_code == 409
    canonical = await client.get(
        f"/api/v1/public-profiles/share-owner/collections/{collection['slug']}"
    )
    assert canonical.status_code == 404

    shared = await client.get(f"/api/v1/shared/{raw}")
    assert shared.status_code == 200, shared.text
    payload = shared.json()
    assert payload["target_type"] == "collection"
    assert payload["owner"] == {
        "handle": "share-owner",
        "display_name": "Collector share-owner",
    }
    assert payload["collection"]["total"] == 1
    assert payload["collection"]["items"][0]["name"] == "First shared model"
    assert payload["collection"]["items"][0]["catalogue"]["primary_image"] is None
    assert "public_id" not in payload["collection"]["items"][0]
    for forbidden in (
        "PRIVATE NOTE",
        "SECRET SELLER",
        "SECRET SOURCE",
        "SECRET ACQUISITION NOTE",
        "999.9900",
        "private-share-photo",
        "private/share-must-not-publish",
        "owner_user_id",
        "collection_id",
    ):
        assert forbidden not in shared.text

    second = await _create_item(client, headers, str(collection["id"]), name="Later shared model")
    assert second["visibility"] == "private"
    refreshed = await client.get(f"/api/v1/shared/{raw}")
    assert refreshed.json()["collection"]["total"] == 2

    state = await client.get(f"/api/v1/share-links/collections/{collection['id']}")
    assert "share_path" not in state.json()
    assert raw not in state.text
    revoked = await client.post(
        f"/api/v1/share-links/collections/{collection['id']}/revoke",
        headers=headers,
        json={"expected_updated_at": state.json()["updated_at"]},
    )
    assert revoked.status_code == 200 and revoked.json()["active"] is False
    assert (await client.get(f"/api/v1/shared/{raw}")).status_code == 404
    stored = await client.get(f"/api/v1/privacy/collections/{collection['id']}")
    assert stored.json()["visibility"] == "private"


@pytest.mark.integration
async def test_private_item_share_requires_profile_hides_parent_and_regenerates(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers = await _register_verify_login(
        client, database, settings, email="item-share@example.com"
    )
    collection = (await client.get("/api/v1/collections")).json()[0]
    item = await _create_item(client, headers, str(collection["id"]), name="Secret shelf item")
    denied = await client.post(f"/api/v1/share-links/items/{item['id']}", headers=headers)
    assert denied.status_code == 403
    await publish_profile(client, headers)
    created = (await client.post(f"/api/v1/share-links/items/{item['id']}", headers=headers)).json()
    first_raw = _raw_token(created)
    shared = await client.get(f"/api/v1/shared/{first_raw}")
    assert shared.status_code == 200
    assert shared.json()["owner"]["display_name"] == "Member"
    assert shared.json()["item"]["collection"] is None
    assert "My Collection" not in shared.text
    assert "public_id" not in shared.json()["item"]
    async with database.sessions() as session:
        assert await session.scalar(select(PublicProfile)) is not None

    regenerated = await client.post(
        f"/api/v1/share-links/items/{item['id']}/regenerate",
        headers=headers,
        json={"expected_updated_at": created["updated_at"]},
    )
    assert regenerated.status_code == 200, regenerated.text
    second_raw = _raw_token(regenerated.json())
    assert second_raw != first_raw
    assert (await client.get(f"/api/v1/shared/{first_raw}")).status_code == 404
    assert (await client.get(f"/api/v1/shared/{second_raw}")).status_code == 200
    async with database.sessions() as session:
        active = list(
            await session.scalars(select(ShareLink).where(ShareLink.revoked_at.is_(None)))
        )
        assert len(active) == 1
        assert await session.scalar(select(func.count()).select_from(ShareLink)) == 2

    assert (await client.post("/api/v1/auth/logout", headers=headers, json={})).status_code == 200
    other_headers = await _register_verify_login(
        client, database, settings, email="other-share@example.com"
    )
    denied = await client.get(f"/api/v1/share-links/items/{item['id']}", headers=other_headers)
    assert denied.status_code == 404


@pytest.mark.integration
async def test_share_access_fails_closed_for_account_and_resource_lifecycle(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers = await sign_in_member(client, database, settings, email="lifecycle-share@example.com")
    collection = (await client.get("/api/v1/collections")).json()[0]
    item = await _create_item(client, headers, str(collection["id"]), name="Lifecycle share")
    collection_token = _raw_token(
        (
            await client.post(
                f"/api/v1/share-links/collections/{collection['id']}", headers=headers
            )
        ).json()
    )
    item_token = _raw_token(
        (await client.post(f"/api/v1/share-links/items/{item['id']}", headers=headers)).json()
    )
    assert (await member_viewer.get(f"/api/v1/shared/{collection_token}")).status_code == 200
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 200
    assert (await client.get("/api/v1/shared/not-a-token")).status_code == 404

    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "lifecycle-share@example.com")
        )
        assert owner is not None
        owner.status = UserStatus.DISABLED
    assert (await member_viewer.get(f"/api/v1/shared/{collection_token}")).status_code == 404
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 404
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "lifecycle-share@example.com")
        )
        assert owner is not None
        owner.status = UserStatus.ACTIVE
    assert (await member_viewer.get(f"/api/v1/shared/{collection_token}")).status_code == 200
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 200

    item_snapshot = (await client.get(f"/api/v1/items/{item['id']}")).json()
    removed = await client.post(
        f"/api/v1/items/{item['id']}/soft-delete",
        headers=headers,
        json=removal_payload(item_snapshot, purpose="mistaken_entry"),
    )
    assert removed.status_code == 200
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 404
    restored = await client.post(
        f"/api/v1/items/{item['id']}/restore",
        headers=headers,
        json=restore_payload(removed.json()),
    )
    assert restored.status_code == 200
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 200

    revoked_item = await _create_item(
        client,
        headers,
        str(collection["id"]),
        name="Revoked share stays revoked",
    )
    revoked_created = (
        await client.post(f"/api/v1/share-links/items/{revoked_item['id']}", headers=headers)
    ).json()
    revoked_token = _raw_token(revoked_created)
    revoked_state = await client.get(
        f"/api/v1/share-links/items/{revoked_item['id']}", headers=headers
    )
    assert (
        await client.post(
            f"/api/v1/share-links/items/{revoked_item['id']}/revoke",
            headers=headers,
            json={"expected_updated_at": revoked_state.json()["updated_at"]},
        )
    ).status_code == 200
    revoked_snapshot = (await client.get(f"/api/v1/items/{revoked_item['id']}")).json()
    revoked_removed = await client.post(
        f"/api/v1/items/{revoked_item['id']}/soft-delete",
        headers=headers,
        json=removal_payload(revoked_snapshot, purpose="mistaken_entry"),
    )
    assert revoked_removed.status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{revoked_item['id']}/restore",
            headers=headers,
            json=restore_payload(revoked_removed.json()),
        )
    ).status_code == 200
    assert (await member_viewer.get(f"/api/v1/shared/{revoked_token}")).status_code == 404

    async with database.sessions.begin() as session:
        stored_collection = await session.get(Collection, UUID(str(collection["id"])))
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_collection is not None and stored_item is not None
        stored_collection.archived_at = utcnow()
        stored_item.lifecycle_status = "sold"
        stored_item.archived_at = utcnow()
    assert (await member_viewer.get(f"/api/v1/shared/{collection_token}")).status_code == 404
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 404
    async with database.sessions.begin() as session:
        stored_item = await session.get(CollectionItem, UUID(str(item["id"])))
        assert stored_item is not None
        stored_item.deleted_at = utcnow()
        stored_item.purge_after = utcnow() + timedelta(days=30)
    assert (await member_viewer.get(f"/api/v1/shared/{item_token}")).status_code == 404
