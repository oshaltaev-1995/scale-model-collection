"""X2 contextual public ExchangeOffer projection acceptance coverage."""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage
from tests.removal_commands import removal_payload, restore_payload

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    Collection,
    CollectionItem,
    CollectionItemExchangeOffer,
    LifecycleStatus,
    Media,
    PublicProfile,
    PublicProfileStatus,
    ResourceVisibility,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

ORIGIN = "http://testserver"


@pytest.fixture
async def public_exchange_context() -> AsyncIterator[
    tuple[AsyncClient, Database, Settings, MemoryStorage]
]:
    database_url = isolated_database_url()
    settings = Settings(
        messaging_exchange_enabled=True,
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
        await connection.execute(
            text("TRUNCATE users, catalogue_manufacturers RESTART IDENTITY CASCADE")
        )
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings, storage
    await database.dispose()


@pytest.fixture
async def exchange_reader(
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> AsyncIterator[AsyncClient]:
    _, database, settings, storage = public_exchange_context
    app = create_app(settings, database, cast(ObjectStorage, storage))
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reader:
        await sign_in_member(reader, database, settings, email="exchange_reader@example.com")
        yield reader


async def _owner(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    *,
    email: str,
    handle: str,
) -> tuple[dict[str, str], UUID, UUID]:
    headers = await _register_verify_login(client, database, settings, email=email)
    response = await client.post(
        "/api/v1/public-profile",
        headers=headers,
        json={
            "handle": handle,
            "display_name": f"Collector {handle}",
            "bio": "PRIVATE BIO SENTINEL",
            "location": "PRIVATE LOCATION SENTINEL",
            "interests": ["PRIVATE INTEREST SENTINEL"],
            "links": [],
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "bio", "location", "interests"],
            },
        },
    )
    assert response.status_code == 201, response.text
    async with database.sessions() as session:
        owner = await session.scalar(select(User).where(User.email == email))
        assert owner is not None
        collection = await session.get(Collection, owner.default_collection_id)
        assert collection is not None
        return headers, owner.id, collection.id


async def _catalogue(database: Database, name: str = "Exchange catalogue") -> UUID:
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer(f"Maker {uuid4()}")
        item = await service.create_item(manufacturer_id=maker.id, name=name)
        return item.id


async def _item(
    database: Database,
    *,
    owner_id: UUID,
    collection_id: UUID,
    catalogue_item_id: UUID | None,
    name: str,
    offered: bool = True,
    visibility: str = ResourceVisibility.PUBLIC,
    lifecycle: str = LifecycleStatus.OWNED,
    offered_ago: timedelta = timedelta(),
) -> tuple[UUID, UUID | None]:
    async with database.sessions.begin() as session:
        row = CollectionItem(
            owner_user_id=owner_id,
            collection_id=collection_id,
            catalogue_item_id=catalogue_item_id,
            name=name,
            condition="excellent",
            description="PUBLIC DESCRIPTION SENTINEL",
            private_notes="PRIVATE NOTES SENTINEL",
            visibility=visibility,
            lifecycle_status=lifecycle,
        )
        session.add(row)
        await session.flush()
        offer_id = None
        if offered:
            offer = CollectionItemExchangeOffer(
                owner_user_id=owner_id,
                collection_item_id=row.id,
            )
            session.add(offer)
            await session.flush()
            offer.created_at = utcnow() - offered_ago
            offer_id = offer.id
        return row.id, offer_id


@pytest.mark.integration
async def test_contextual_endpoints_are_allowlisted_paginated_and_use_only_catalogue_media(
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = public_exchange_context
    owner_headers, owner_id, collection_id = await _owner(
        client,
        database,
        settings,
        email="x2-owner@example.com",
        handle="x2-owner",
    )
    catalogue_id = await _catalogue(database)
    older_item_id, older_offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Older eligible",
        offered_ago=timedelta(minutes=2),
    )
    newer_item_id, newer_offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Newer eligible",
        offered_ago=timedelta(minutes=1),
    )
    assert older_offer_id is not None and newer_offer_id is not None
    async with database.sessions.begin() as session:
        session.add(
            Media(
                owner_user_id=owner_id,
                collection_item_id=newer_item_id,
                quarantine_storage_key="private/item-photo-do-not-publish",
                original_filename="private-photo.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )
        approved = CatalogueMedia(
            catalogue_item_id=catalogue_id,
            original_target_catalogue_item_id=catalogue_id,
            submitter_user_id=owner_id,
            reviewer_user_id=owner_id,
            quarantine_storage_key="catalogue/quarantine/x2",
            original_storage_key="catalogue/original/x2",
            original_filename="x2.webp",
            declared_media_type="image/webp",
            detected_media_type="image/webp",
            byte_size=4,
            width=640,
            height=400,
            content_sha256=b"x" * 32,
            processing_status=CatalogueMediaStatus.APPROVED,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="base_vehicle",
            rights_basis="generated",
            rights_declaration_version="test-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            review_fingerprint=b"y" * 32,
            attribution_required=True,
            public_attribution="OMA VERSTAS test illustration",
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
                storage_key="catalogue-media/x2-approved.webp",
                media_type="image/webp",
                byte_size=4,
                width=320,
                height=200,
            )
        )
    storage.objects["catalogue-media/x2-approved.webp"] = b"safe"

    profile_page = await client.get(
        "/api/v1/public-profiles/x2-owner/exchange-offers", params={"limit": 1}
    )
    assert profile_page.status_code == 200, profile_page.text
    payload = profile_page.json()
    assert payload["total"] == 2
    assert payload["next_cursor"]
    assert [row["offer_id"] for row in payload["items"]] == [str(newer_offer_id)]
    second = await client.get(
        "/api/v1/public-profiles/x2-owner/exchange-offers",
        params={"limit": 1, "cursor": payload["next_cursor"]},
    )
    assert second.status_code == 200, second.text
    assert second.json()["total"] == 2
    assert second.json()["next_cursor"] is None
    assert [row["offer_id"] for row in second.json()["items"]] == [str(older_offer_id)]

    offer = payload["items"][0]
    assert set(offer) == {"offer_id", "offered_at", "collector", "item", "proposal_state"}
    assert offer["proposal_state"] == "self"
    assert set(offer["collector"]) == {"handle", "display_name"}
    assert set(offer["item"]) == {"public_id", "name", "condition", "catalogue"}
    assert set(offer["item"]["catalogue"]) == {
        "id",
        "name",
        "manufacturer",
        "brand",
        "series",
        "scale",
        "primary_image",
    }
    image = offer["item"]["catalogue"]["primary_image"]
    assert image is None
    forbidden = (
        "owner_user_id",
        "x2-owner@example.com",
        "PRIVATE BIO SENTINEL",
        "PRIVATE LOCATION SENTINEL",
        "PRIVATE INTEREST SENTINEL",
        "private.invalid",
        "PRIVATE NOTES SENTINEL",
        "PUBLIC DESCRIPTION SENTINEL",
        "private-photo.jpg",
        "private/item-photo-do-not-publish",
        "collection_id",
        "collection",
        "packaging",
        "valuation",
        "acquisition",
        "wishlist",
        "follow",
        "block",
        "message",
    )
    assert all(value.lower() not in profile_page.text.lower() for value in forbidden)

    statements = 0

    def count_statement(*_args: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        bounded = await client.get("/api/v1/public-profiles/x2-owner/exchange-offers")
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert bounded.status_code == 200
    assert len(bounded.json()["items"]) == 2
    # Includes viewer authentication and a live, field-aware consent check.
    assert statements <= 7

    public_item = await client.get(
        f"/api/v1/public-profiles/x2-owner/items/{newer_item_id}/exchange-offer"
    )
    assert public_item.status_code == 200
    assert public_item.json()["offer_id"] == str(newer_offer_id)
    assert public_item.json()["item"]["public_id"] == str(newer_item_id)

    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=settings, database=database, storage=storage)
        ),
        base_url=ORIGIN,
    ) as anonymous:
        anonymous_catalogue = await anonymous.get(
            f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers"
        )
    assert anonymous_catalogue.status_code == 401
    catalogue_page = await client.get(
        f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers",
        headers=owner_headers,
    )
    assert catalogue_page.status_code == 200
    assert catalogue_page.json()["total"] == 2
    assert {row["offer_id"] for row in catalogue_page.json()["items"]} == {
        str(older_offer_id),
        str(newer_offer_id),
    }
    assert (
        await client.get(
            f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers",
            headers=owner_headers,
            params={"cursor": "invalid"},
        )
    ).json()["detail"]["code"] == "EXCHANGE_CURSOR_INVALID"
    assert (await client.get("/api/v1/exchange/offers")).status_code == 404
    assert older_item_id != newer_item_id


@pytest.mark.integration
async def test_proposal_state_is_viewer_specific_symmetric_and_does_not_hide_offer(
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner_client, database, settings, storage = public_exchange_context
    _owner_headers, owner_id, collection_id = await _owner(
        owner_client,
        database,
        settings,
        email="proposal-owner@example.com",
        handle="proposal-owner",
    )
    catalogue_id = await _catalogue(database, "Proposal-state catalogue")
    item_id, _offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Proposal-state item",
    )

    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as visitor:
        _visitor_headers, visitor_id, _visitor_collection_id = await _owner(
            visitor,
            database,
            settings,
            email="proposal-visitor@example.com",
            handle="proposal-visitor",
        )
        available = await visitor.get(
            f"/api/v1/public-profiles/proposal-owner/items/{item_id}/exchange-offer"
        )
        assert available.status_code == 200
        assert available.json()["proposal_state"] == "available"

        async with database.sessions.begin() as session:
            session.add(UserBlock(blocker_user_id=owner_id, blocked_user_id=visitor_id))
        blocked = await visitor.get(
            f"/api/v1/public-profiles/proposal-owner/items/{item_id}/exchange-offer"
        )
        assert blocked.status_code == 200
        assert blocked.json()["proposal_state"] == "messaging_unavailable"
        assert blocked.json()["offer_id"] == available.json()["offer_id"]

        async with database.sessions.begin() as session:
            edge = await session.scalar(
                select(UserBlock).where(
                    UserBlock.blocker_user_id == owner_id,
                    UserBlock.blocked_user_id == visitor_id,
                )
            )
            assert edge is not None
            await session.delete(edge)
        restored = await visitor.get(
            f"/api/v1/public-profiles/proposal-owner/items/{item_id}/exchange-offer"
        )
        assert restored.json()["proposal_state"] == "available"

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as no_profile:
        no_profile_headers = await _register_verify_login(
            no_profile,
            database,
            settings,
            email="proposal-no-profile@example.com",
        )
        profile_page = await no_profile.get(
            "/api/v1/public-profiles/proposal-owner/exchange-offers"
        )
        public_item = await no_profile.get(
            f"/api/v1/public-profiles/proposal-owner/items/{item_id}/exchange-offer"
        )
        catalogue_page = await no_profile.get(
            f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers",
            headers=no_profile_headers,
        )
        for response in (profile_page, public_item, catalogue_page):
            assert response.status_code == 403, response.text
            assert response.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"

        rejected_send = await no_profile.post(
            "/api/v1/direct-conversations",
            headers=no_profile_headers,
            json={
                "target_handle": "proposal-owner",
                "body": "This sender has no active public profile.",
                "client_message_id": str(uuid4()),
                "context": {
                    "kind": "exchange_offer",
                    "offer_id": available.json()["offer_id"],
                },
            },
        )
        assert rejected_send.status_code == 403
        assert rejected_send.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"

    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest:
        anonymous = await guest.get(
            f"/api/v1/public-profiles/proposal-owner/items/{item_id}/exchange-offer"
        )
    assert anonymous.status_code == 401


@pytest.mark.integration
async def test_eligibility_counts_and_public_failures_are_current_and_non_disclosing(
    exchange_reader: AsyncClient,
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_exchange_context
    headers, owner_id, collection_id = await _owner(
        client,
        database,
        settings,
        email="gates-owner@example.com",
        handle="gates-owner",
    )
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=settings, database=database, storage=_storage)
        ),
        base_url=ORIGIN,
    ) as other_client:
        _other_headers, other_id, other_collection_id = await _owner(
            other_client,
            database,
            settings,
            email="gates-other@example.com",
            handle="gates-other",
        )
    async with AsyncClient(
        transport=ASGITransport(
            app=create_app(settings=settings, database=database, storage=_storage)
        ),
        base_url=ORIGIN,
    ) as no_profile_client:
        await _register_verify_login(
            no_profile_client,
            database,
            settings,
            email="gates-no-profile@example.com",
        )
    async with database.sessions() as session:
        no_profile_owner = await session.scalar(
            select(User).where(User.email == "gates-no-profile@example.com")
        )
        assert no_profile_owner is not None
        no_profile_owner_id = no_profile_owner.id
        no_profile_collection_id = no_profile_owner.default_collection_id
    catalogue_id = await _catalogue(database, "Gate catalogue")
    eligible_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Eligible",
    )
    no_offer_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="No offer",
        offered=False,
    )
    private_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Private",
        visibility=ResourceVisibility.PRIVATE,
    )
    terminal_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Terminal",
        lifecycle=LifecycleStatus.EXCHANGED,
    )
    unlinked_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=None,
        name="Unlinked",
    )
    archived_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Archived",
        lifecycle=LifecycleStatus.SOLD,
    )
    deleted_id, _ = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=catalogue_id,
        name="Deleted",
        lifecycle=LifecycleStatus.SOLD,
    )
    async with database.sessions.begin() as session:
        archived = await session.get(CollectionItem, archived_id)
        deleted = await session.get(CollectionItem, deleted_id)
        assert archived is not None and deleted is not None
        archived.archived_at = utcnow()
        deleted.archived_at = utcnow()
        deleted.deleted_at = utcnow()
        deleted.purge_after = utcnow() + timedelta(days=30)
    other_id_item, _ = await _item(
        database,
        owner_id=other_id,
        collection_id=other_collection_id,
        catalogue_item_id=catalogue_id,
        name="Other owner eligible",
    )
    await _item(
        database,
        owner_id=no_profile_owner_id,
        collection_id=no_profile_collection_id,
        catalogue_item_id=catalogue_id,
        name="Stored offer without public profile",
    )

    page = await client.get("/api/v1/public-profiles/gates-owner/exchange-offers", headers=headers)
    assert page.status_code == 200
    assert page.json()["total"] == 1
    assert [row["item"]["public_id"] for row in page.json()["items"]] == [str(eligible_id)]
    catalogue_page = await client.get(
        f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers", headers=headers
    )
    assert catalogue_page.json()["total"] == 2
    assert all(
        row["item"]["catalogue"]["primary_image"] is None for row in catalogue_page.json()["items"]
    )

    eligible_snapshot = (await client.get(f"/api/v1/items/{eligible_id}")).json()
    removed = await client.post(
        f"/api/v1/items/{eligible_id}/soft-delete",
        headers=headers,
        json=removal_payload(eligible_snapshot, purpose="mistaken_entry"),
    )
    assert removed.status_code == 200
    assert (await client.get(page.request.url)).json()["total"] == 0
    assert (
        await client.get(f"/api/v1/public-profiles/gates-owner/items/{eligible_id}/exchange-offer")
    ).status_code == 404
    restored = await client.post(
        f"/api/v1/items/{eligible_id}/restore",
        headers=headers,
        json=restore_payload(removed.json()),
    )
    assert restored.status_code == 200
    assert (await client.get(page.request.url)).json()["total"] == 1
    assert (
        await client.get(f"/api/v1/public-profiles/gates-owner/items/{eligible_id}/exchange-offer")
    ).status_code == 200

    neutral_paths = [
        f"/api/v1/public-profiles/gates-owner/items/{no_offer_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{private_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{terminal_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{unlinked_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{archived_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{deleted_id}/exchange-offer",
        f"/api/v1/public-profiles/gates-owner/items/{other_id_item}/exchange-offer",
        "/api/v1/public-profiles/gates-owner/items/not-a-uuid/exchange-offer",
    ]
    for path in neutral_paths:
        response = await client.get(path)
        assert response.status_code == 404
        assert response.json() == {"detail": {"code": "PUBLIC_RESOURCE_NOT_FOUND"}}
        assert "reason" not in response.text

    async with database.sessions.begin() as session:
        eligible = await session.get(CollectionItem, eligible_id, with_for_update=True)
        assert eligible is not None
        eligible.visibility = ResourceVisibility.PRIVATE
    assert (await client.get(page.request.url)).json()["total"] == 0
    hidden = await client.get(
        f"/api/v1/public-profiles/gates-owner/items/{eligible_id}/exchange-offer"
    )
    assert hidden.status_code == 404

    async with database.sessions.begin() as session:
        eligible = await session.get(CollectionItem, eligible_id, with_for_update=True)
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert eligible is not None and profile is not None
        eligible.visibility = ResourceVisibility.PUBLIC
        profile.status = PublicProfileStatus.INACTIVE
    inactive = await exchange_reader.get("/api/v1/public-profiles/gates-owner/exchange-offers")
    assert inactive.status_code == 404
    assert inactive.json() == {"detail": {"code": "PUBLIC_RESOURCE_NOT_FOUND"}}
    only_other = await exchange_reader.get(
        f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers"
    )
    assert only_other.json()["total"] == 1
    async with database.sessions.begin() as session:
        other = await session.get(User, other_id, with_for_update=True)
        assert other is not None
        other.deleted_at = utcnow()
    deleted_owner_hidden = await exchange_reader.get(
        f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers"
    )
    assert deleted_owner_hidden.json()["total"] == 0
    async with database.sessions.begin() as session:
        other = await session.get(User, other_id, with_for_update=True)
        assert other is not None
        other.deleted_at = None
        other.status = UserStatus.DISABLED
    none_eligible = await exchange_reader.get(
        f"/api/v1/catalogue/items/{catalogue_id}/exchange-offers"
    )
    assert none_eligible.json()["total"] == 0
    async with database.sessions.begin() as session:
        other = await session.get(User, other_id, with_for_update=True)
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        owner = await session.get(User, owner_id, with_for_update=True)
        assert other is not None and profile is not None and owner is not None
        other.status = UserStatus.ACTIVE
        profile.status = PublicProfileStatus.ACTIVE
        owner.status = UserStatus.DISABLED
    disabled = await exchange_reader.get("/api/v1/public-profiles/gates-owner/exchange-offers")
    assert disabled.status_code == 404


@pytest.mark.integration
async def test_catalogue_merge_resolves_to_survivor_without_offer_duplication(
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_exchange_context
    headers, owner_id, collection_id = await _owner(
        client,
        database,
        settings,
        email="merge-x2@example.com",
        handle="merge-x2",
    )
    async with database.sessions.begin() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        owner.is_catalogue_reviewer = True
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("X2 merge maker")
        survivor = await service.create_item(manufacturer_id=maker.id, name="Merge target")
        duplicate = await service.create_item(manufacturer_id=maker.id, name="Merge target")
        survivor_id, duplicate_id = survivor.id, duplicate.id
    item_id, offer_id = await _item(
        database,
        owner_id=owner_id,
        collection_id=collection_id,
        catalogue_item_id=duplicate_id,
        name="Merge physical item",
    )
    assert offer_id is not None
    async with database.sessions.begin() as session:
        plan = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert plan.executable
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="X2 merge projection acceptance",
            expected_preview_sha256=plan.preview_sha256,
        )

    survivor_response = await client.get(
        f"/api/v1/catalogue/items/{survivor_id}/exchange-offers", headers=headers
    )
    duplicate_response = await client.get(
        f"/api/v1/catalogue/items/{duplicate_id}/exchange-offers", headers=headers
    )
    for response in (survivor_response, duplicate_response):
        assert response.status_code == 200
        assert response.json()["total"] == 1
        assert response.json()["items"][0]["offer_id"] == str(offer_id)
        assert response.json()["items"][0]["item"]["public_id"] == str(item_id)
        assert response.json()["items"][0]["item"]["catalogue"]["id"] == str(survivor_id)
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(CollectionItemExchangeOffer)) == 1
        )
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert duplicate is not None and duplicate.merged_into_id == survivor_id


@pytest.mark.integration
async def test_representative_query_plans_use_existing_x1_and_collection_indexes(
    public_exchange_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _client, database, _settings, _storage = public_exchange_context
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("X2 plan maker")
        catalogue_ids = [
            (await service.create_item(manufacturer_id=maker.id, name=f"Plan model {index}")).id
            for index in range(20)
        ]

    user_ids = [uuid4() for _ in range(20)]
    collection_ids = [uuid4() for _ in range(20)]
    profile_ids = [uuid4() for _ in range(20)]
    now = utcnow()
    user_rows = [
        {
            "id": user_ids[index],
            "collection_id": collection_ids[index],
            "email": f"plan-{index}@example.test",
            "now": now,
        }
        for index in range(20)
    ]
    collection_rows = [
        {
            "id": collection_ids[index],
            "owner_id": user_ids[index],
            "slug": f"plan-{index}",
            "now": now,
        }
        for index in range(20)
    ]
    profile_rows = [
        {
            "id": profile_ids[index],
            "owner_id": user_ids[index],
            "handle": f"plan-{index:02d}",
            "now": now,
        }
        for index in range(20)
    ]
    item_rows: list[dict[str, object]] = []
    offer_rows: list[dict[str, object]] = []
    for index in range(4000):
        owner_index = index % 20
        item_id = uuid4()
        item_rows.append(
            {
                "id": item_id,
                "owner_id": user_ids[owner_index],
                "collection_id": collection_ids[owner_index],
                "catalogue_id": catalogue_ids[(index // 20) % 20],
                "name": f"Plan item {index}",
                "now": now,
            }
        )
        offer_rows.append(
            {
                "id": uuid4(),
                "owner_id": user_ids[owner_index],
                "item_id": item_id,
                "created_at": now - timedelta(seconds=index),
            }
        )

    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users "
                "(id, default_collection_id, email, password_hash, email_verified_at, "
                "preferred_locale, preferred_currency, status, wishlist_visibility, "
                "is_catalogue_reviewer, is_site_admin, created_at, updated_at) "
                "VALUES (:id, :collection_id, :email, 'test-only', :now, 'en', 'EUR', "
                "'active', 'private', false, false, :now, :now)"
            ),
            user_rows,
        )
        await connection.execute(
            text(
                "INSERT INTO collections "
                "(id, owner_user_id, name, slug, is_default, visibility, created_at, updated_at) "
                "VALUES (:id, :owner_id, 'Plan collection', :slug, true, 'private', :now, :now)"
            ),
            collection_rows,
        )
        await connection.execute(
            text(
                "INSERT INTO public_profiles "
                "(id, owner_user_id, handle, normalized_handle, display_name, interests_json, "
                "links_json, status, created_at, updated_at) "
                "VALUES (:id, :owner_id, :handle, :handle, 'Plan collector', '[]', '[]', "
                "'active', :now, :now)"
            ),
            profile_rows,
        )
        await connection.execute(
            text(
                "INSERT INTO collection_items "
                "(id, owner_user_id, collection_id, catalogue_item_id, name, lifecycle_status, "
                "holding_role, visibility, created_at, updated_at) "
                "VALUES (:id, :owner_id, :collection_id, :catalogue_id, :name, 'owned', "
                "'collection', 'public', :now, :now)"
            ),
            item_rows,
        )
        await connection.execute(
            text(
                "INSERT INTO collection_item_exchange_offers "
                "(id, owner_user_id, collection_item_id, created_at, updated_at) "
                "VALUES (:id, :owner_id, :item_id, :created_at, :created_at)"
            ),
            offer_rows,
        )
        await connection.execute(
            text(
                "ANALYZE users, public_profiles, catalogue_items, collection_items, "
                "collection_item_exchange_offers"
            )
        )

        base = (
            "SELECT o.id FROM collection_item_exchange_offers o "
            "JOIN collection_items i ON i.id=o.collection_item_id "
            "AND i.owner_user_id=o.owner_user_id "
            "JOIN catalogue_items c ON c.id=i.catalogue_item_id "
            "JOIN users u ON u.id=o.owner_user_id "
            "JOIN public_profiles p ON p.owner_user_id=u.id "
            "WHERE i.deleted_at IS NULL AND i.archived_at IS NULL "
            "AND i.lifecycle_status='owned' AND i.visibility='public' "
            "AND c.merged_into_id IS NULL AND u.status='active' AND u.deleted_at IS NULL "
            "AND p.status='active' AND "
        )

        async def explain(suffix: str, parameters: dict[str, object]) -> str:
            rows = await connection.execute(
                text(
                    "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
                    + base
                    + suffix
                    + " ORDER BY o.created_at DESC, o.id DESC LIMIT 13"
                ),
                parameters,
            )
            return "\n".join(str(line) for line in rows.scalars())

        catalogue_plan = await explain(
            "i.catalogue_item_id=:catalogue_id", {"catalogue_id": catalogue_ids[0]}
        )
        profile_plan = await explain("o.owner_user_id=:owner_id", {"owner_id": user_ids[0]})
        item_plan = await explain("i.id=:item_id", {"item_id": item_rows[0]["id"]})

    assert "ix_collection_items_catalogue_item" in catalogue_plan
    assert "ix_collection_item_exchange_offers_owner_created" in profile_plan
    assert "uq_collection_item_exchange_offers_item" in item_plan
    assert "Execution Time:" in catalogue_plan
    assert "Execution Time:" in profile_plan
    assert "Execution Time:" in item_plan
