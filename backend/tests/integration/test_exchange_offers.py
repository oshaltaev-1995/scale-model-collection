"""X1 owner API, privacy isolation, and Catalogue merge acceptance coverage."""

from collections.abc import AsyncIterator
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.community_members import sign_in_member
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.exchange_offers import ExchangeOfferReason, exchange_offer_eligibility
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueItem,
    Collection,
    CollectionItem,
    CollectionItemExchangeOffer,
    LifecycleStatus,
    Media,
    PublicProfile,
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    ResourceVisibility,
    ShareLink,
    User,
    UserBlock,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@pytest.fixture
async def exchange_context() -> AsyncIterator[tuple[AsyncClient, AsyncClient, Database, Settings]]:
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
    app = create_app(settings=settings, database=database)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other,
    ):
        yield owner, other, database, settings
    await database.dispose()


async def _new_item(client: AsyncClient, headers: dict[str, str], name: str) -> UUID:
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


async def _owner_id(database: Database, email: str) -> UUID:
    async with database.sessions() as session:
        value = await session.scalar(select(User.id).where(User.email == email))
    assert value is not None
    return value


@pytest.mark.integration
async def test_owner_api_is_idempotent_non_disclosing_and_never_auto_publishes(
    exchange_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    owner, other, database, settings = exchange_context
    owner_headers = await sign_in_member(
        owner, database, settings, email="exchange-owner@example.com"
    )
    other_headers = await sign_in_member(
        other, database, settings, email="exchange-other@example.com"
    )
    item_id = await _new_item(owner, owner_headers, "Private unlinked exchange item")
    owner_id = await _owner_id(database, "exchange-owner@example.com")
    async with database.sessions.begin() as session:
        media = Media(
            owner_user_id=owner_id,
            collection_item_id=item_id,
            quarantine_storage_key=f"users/{owner_id}/media/{uuid4()}/quarantine/original",
            original_filename="private.jpg",
            declared_media_type="image/jpeg",
            processing_status="awaiting_upload",
            is_primary=False,
            upload_expires_at=utcnow() + timedelta(hours=1),
        )
        session.add(media)
        await session.flush()
        media_id = media.id

    path = f"/api/v1/items/{item_id}/exchange-offer"
    async with AsyncClient(
        transport=ASGITransport(app=create_app(settings=settings, database=database)),
        base_url=ORIGIN,
    ) as anonymous:
        unauthenticated = await anonymous.get(path)
    assert unauthenticated.status_code == 401

    initial = await owner.get(path)
    assert initial.status_code == 200
    assert initial.json() == {
        "offered": False,
        "effectively_public": False,
        "reason": "no_offer",
        "offer": None,
    }
    for method in (other.get, other.put, other.delete):
        response = await method(path, headers=other_headers)
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "RESOURCE_NOT_FOUND"

    created = await owner.put(path, headers=owner_headers)
    assert created.status_code == 200, created.text
    assert created.json()["offered"] is True
    assert created.json()["effectively_public"] is False
    assert created.json()["reason"] == "item_private"
    offer_id = created.json()["offer"]["id"]

    repeated = await owner.put(path, headers=owner_headers)
    assert repeated.status_code == 200
    assert repeated.json()["offer"]["id"] == offer_id
    async with database.sessions() as session:
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        assert item.visibility == ResourceVisibility.PRIVATE
        assert item.catalogue_item_id is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(PublicProfile)
                .where(PublicProfile.owner_user_id == owner_id)
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CollectionItemExchangeOffer)
                .where(CollectionItemExchangeOffer.collection_item_id == item_id)
            )
            == 1
        )
        private_media = await session.get(Media, media_id)
        assert private_media is not None
        assert private_media.processing_status == "awaiting_upload"
        assert private_media.is_primary is False

    withdrawn = await owner.delete(path, headers=owner_headers)
    assert withdrawn.status_code == 200
    assert withdrawn.json() == {
        "offered": False,
        "effectively_public": False,
        "reason": "no_offer",
        "offer": None,
    }
    assert (await owner.delete(path, headers=owner_headers)).json() == withdrawn.json()


@pytest.mark.integration
async def test_effective_policy_ignores_parent_follow_sharelink_and_block_and_restores(
    exchange_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    owner, other, database, settings = exchange_context
    owner_headers = await _register_verify_login(
        owner, database, settings, email="eligible-owner@example.com"
    )
    await _register_verify_login(other, database, settings, email="eligible-other@example.com")
    item_id = await _new_item(owner, owner_headers, "Eligible exchange item")
    owner_id = await _owner_id(database, "eligible-owner@example.com")
    other_id = await _owner_id(database, "eligible-other@example.com")
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Exchange Maker")
        catalogue = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Exchange Catalogue Item",
        )
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        assert item is not None
        item.visibility = ResourceVisibility.PUBLIC
        item.catalogue_item_id = catalogue.id
        parent = await session.get(Collection, item.collection_id)
        assert parent is not None
        parent.visibility = ResourceVisibility.PRIVATE
        profile = PublicProfile(
            owner_user_id=owner_id,
            handle="eligible-owner",
            normalized_handle="eligible-owner",
            display_name="Eligible owner",
            location="Helsinki",
            interests_json=[],
            links_json=[],
            status=PublicProfileStatus.ACTIVE,
        )
        session.add(profile)
        await session.flush()
        session.add_all(
            [
                CollectionItemExchangeOffer(owner_user_id=owner_id, collection_item_id=item_id),
                PublicProfileFollow(
                    follower_user_id=other_id,
                    followed_public_profile_id=profile.id,
                ),
                ShareLink(
                    owner_user_id=owner_id,
                    collection_item_id=item_id,
                    token_hash=b"s" * 32,
                    token_hint="unchange",
                ),
                UserBlock(blocker_user_id=other_id, blocked_user_id=owner_id),
                PublicProfilePublicationConsent(
                    user_id=owner_id,
                    document_version="2026-10-17",
                    fields_json=["display_name", "handle", "location"],
                    action="grant",
                ),
            ]
        )

    path = f"/api/v1/items/{item_id}/exchange-offer"
    eligible = await owner.get(path)
    assert eligible.status_code == 200
    assert eligible.json()["reason"] == "public_eligible"
    assert eligible.json()["effectively_public"] is True

    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        assert item is not None
        item.visibility = ResourceVisibility.PRIVATE
    assert (await owner.get(path)).json()["reason"] == "item_private"
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        assert item is not None
        item.visibility = ResourceVisibility.PUBLIC
        item.catalogue_item_id = None
    assert (await owner.get(path)).json()["reason"] == "catalogue_link_missing"
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        loaded_catalogue = await session.scalar(
            select(CatalogueItem).where(CatalogueItem.name == "Exchange Catalogue Item")
        )
        assert item is not None and loaded_catalogue is not None
        item.catalogue_item_id = loaded_catalogue.id
        loaded_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert loaded_profile is not None
        loaded_profile.status = PublicProfileStatus.INACTIVE
    assert (await owner.get(path)).json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    async with database.sessions.begin() as session:
        loaded_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert loaded_profile is not None
        loaded_profile.status = PublicProfileStatus.ACTIVE
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )
    consent_missing = await owner.get(path)
    assert consent_missing.status_code == 403
    assert consent_missing.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        assert item is not None
        session.add(
            PublicProfilePublicationConsent(
                user_id=owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )
        item.lifecycle_status = LifecycleStatus.EXCHANGED
    terminal = await owner.get(path)
    assert terminal.json()["reason"] == "item_not_owned"
    assert terminal.json()["offer"]["id"] == eligible.json()["offer"]["id"]
    assert (await owner.put(path, headers=owner_headers)).json()["offer"]["id"] == (
        eligible.json()["offer"]["id"]
    )
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, item_id, with_for_update=True)
        assert item is not None
        item.lifecycle_status = LifecycleStatus.OWNED
    restored = await owner.get(path)
    assert restored.json()["reason"] == "public_eligible"
    assert restored.json()["offer"]["id"] == eligible.json()["offer"]["id"]

    new_terminal_id = await _new_item(owner, owner_headers, "No new terminal intent")
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, new_terminal_id, with_for_update=True)
        assert item is not None
        item.lifecycle_status = LifecycleStatus.SOLD
    rejected = await owner.put(
        f"/api/v1/items/{new_terminal_id}/exchange-offer",
        headers=owner_headers,
    )
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "EXCHANGE_OFFER_ITEM_NOT_ACTIVE"


@pytest.mark.integration
async def test_catalogue_merge_repoints_physical_item_without_mutating_offer(
    exchange_context: tuple[AsyncClient, AsyncClient, Database, Settings],
) -> None:
    owner, _other, database, settings = exchange_context
    owner_headers = await _register_verify_login(
        owner, database, settings, email="merge-offer@example.com"
    )
    item_id = await _new_item(owner, owner_headers, "Merge-safe exchange item")
    owner_id = await _owner_id(database, "merge-offer@example.com")
    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_catalogue_reviewer = True
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Merge Exchange Maker")
        survivor = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Exchange model",
        )
        duplicate = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Exchange model",
        )
        item = await session.get(CollectionItem, item_id)
        assert item is not None
        item.visibility = ResourceVisibility.PUBLIC
        item.catalogue_item_id = duplicate.id
        profile = PublicProfile(
            owner_user_id=owner_id,
            handle="merge-offer",
            normalized_handle="merge-offer",
            display_name="Merge offer",
            interests_json=[],
            links_json=[],
            status=PublicProfileStatus.ACTIVE,
        )
        offer = CollectionItemExchangeOffer(owner_user_id=owner_id, collection_item_id=item_id)
        session.add_all(
            [
                profile,
                offer,
                PublicProfilePublicationConsent(
                    user_id=owner_id,
                    document_version="2026-10-17",
                    fields_json=["display_name", "handle"],
                    action="grant",
                ),
            ]
        )
        await session.flush()
        offer_id = offer.id
        survivor_id, duplicate_id = survivor.id, duplicate.id

    async with database.sessions.begin() as session:
        plan = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert plan.executable
        result = await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="Confirmed duplicate for Exchange regression",
            expected_preview_sha256=plan.preview_sha256,
        )
        assert not result.already_merged

    async with database.sessions() as session:
        item = await session.get(CollectionItem, item_id)
        loaded_offer = await session.get(CollectionItemExchangeOffer, offer_id)
        loaded_survivor = await session.get(CatalogueItem, survivor_id)
        owner_row = await session.get(User, owner_id)
        loaded_profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.owner_user_id == owner_id)
        )
        assert item is not None and loaded_offer is not None and loaded_survivor is not None
        assert owner_row is not None and loaded_profile is not None
        assert item.catalogue_item_id == survivor_id
        assert loaded_offer.collection_item_id == item_id
        decision = exchange_offer_eligibility(
            loaded_offer,
            item=item,
            catalogue_item=loaded_survivor,
            owner=owner_row,
            profile=loaded_profile,
        )
        assert decision.reason == ExchangeOfferReason.PUBLIC_ELIGIBLE

    assert (await owner.get(f"/api/v1/items/{item_id}/exchange-offer")).json()[
        "effectively_public"
    ] is True
    assert (await owner.get(f"/api/v1/catalogue/{survivor_id}/exchange-offers")).status_code == 404
    assert (await owner.get("/api/v1/exchange")).status_code == 404


@pytest.mark.integration
@pytest.mark.parametrize("already_public", [False, True])
async def test_listing_requires_consent_and_retains_previous_visibility(
    exchange_context: tuple[AsyncClient, AsyncClient, Database, Settings],
    already_public: bool,
) -> None:
    owner, other, database, settings = exchange_context
    email = "listing-owner@example.com"
    headers = await _register_verify_login(owner, database, settings, email=email)
    other_headers = await sign_in_member(
        other, database, settings, email="listing-other@example.com"
    )
    item_id = await _new_item(owner, headers, "Garage duplicate")
    owner_id = await _owner_id(database, email)
    path = f"/api/v1/items/{item_id}"
    listing = f"{path}/exchange-listing"
    initial = ResourceVisibility.PUBLIC if already_public else ResourceVisibility.PRIVATE
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Garage")
        catalogue = await mutation.create_item(manufacturer_id=manufacturer.id, name="Estate")
        item = await session.get(CollectionItem, item_id)
        assert item
        item.catalogue_item_id = catalogue.id
        item.holding_role = "duplicate"
        item.visibility = initial
        item.private_notes = "never publish this"
        session.add_all(
            [
                PublicProfile(
                    owner_user_id=owner_id,
                    handle="garage",
                    normalized_handle="garage",
                    display_name="Test collector",
                    interests_json=[],
                    links_json=[],
                    status=PublicProfileStatus.ACTIVE,
                ),
                PublicProfilePublicationConsent(
                    user_id=owner_id,
                    document_version="2026-10-17",
                    fields_json=["display_name", "handle"],
                    action="grant",
                ),
            ]
        )
    current = (await owner.get(path)).json()
    payload = dict(
        expected_updated_at=current["updated_at"],
        photo_ids=[],
        description="Blue estate wanted",
        publish_item=True,
    )
    assert (await other.post(listing, headers=other_headers, json=payload)).status_code == 404
    invalid: list[tuple[dict[str, object], int]] = [
        ({"publish_item": False}, 422),
        ({"photo_ids": [str(uuid4())]}, 409),
        ({"description": "x" * 601}, 422),
        ({"description": "More photos at example.test"}, 422),
        ({"description": "Реклама казино. Казино, бонус за депозит"}, 422),
        ({"expected_updated_at": "2020-01-01T10:00:00Z"}, 409),
    ]
    for changes, expected in invalid:
        response = await owner.post(listing, headers=headers, json={**payload, **changes})
        assert response.status_code == expected
        assert (await owner.get(path)).json()["visibility"] == initial
    response = await owner.post(listing, headers=headers, json=payload)
    assert response.status_code == 200, response.text
    assert (await owner.post(listing, headers=headers, json=payload)).status_code == 409
    visible = "/api/v1/public-profiles/garage/exchange-offers"
    offers = await other.get(visible)
    assert offers.status_code == 200, offers.text
    assert offers.json()["items"][0]["presentation"] == {
        "description": "Blue estate wanted",
        "photos": [],
    }
    assert "never publish this" not in offers.text
    assert "private_notes" not in offers.text
    current = (await owner.get(path)).json()
    assert current["visibility"] == "public"
    moved = await owner.post(
        f"{path}/shelf",
        headers=headers,
        json={
            "target": "collection",
            "expected_updated_at": current["updated_at"],
            "undo_disposition": False,
        },
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["visibility"] == initial
    assert (await other.get(visible)).json()["total"] == 0
    assert not (await owner.get(f"{path}/exchange-offer")).json()["offered"]
