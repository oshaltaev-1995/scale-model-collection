"""P5.2 social Activity publication, suppression, and privacy tests."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.community_members import publish_profile
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)

from scale_model_collection.activities import (
    activity_is_currently_eligible,
    list_effective_activities_for_actor_profiles,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    Collection,
    CollectionItem,
    LifecycleStatus,
    PublicProfile,
    SocialActivity,
    SocialActivityType,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_public_collection_views",)


async def _set_visibility(
    client: AsyncClient,
    headers: dict[str, str],
    path: str,
    visibility: str,
) -> dict[str, object]:
    current = await client.get(path)
    assert current.status_code == 200, current.text
    changed = await client.put(
        path,
        headers=headers,
        json={
            "visibility": visibility,
            "expected_updated_at": current.json()["updated_at"],
        },
    )
    assert changed.status_code == 200, changed.text
    return changed.json()


async def _profile_active(client: AsyncClient, headers: dict[str, str], *, active: bool) -> None:
    profile = await client.get("/api/v1/public-profile")
    assert profile.status_code == 200
    changed = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"active": active, "expected_updated_at": profile.json()["updated_at"]},
    )
    assert changed.status_code == 200, changed.text


@pytest.mark.integration
async def test_explicit_publication_emits_safe_activity_and_privacy_withdrawal_retires_epoch(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection_payload = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="activity-owner@example.com",
        handle="activity-owner",
    )
    item_payload = await _create_item(
        client,
        headers,
        str(collection_payload["id"]),
        name="Public-safe item title",
        private_notes="SECRET ITEM NOTE",
    )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0
    collection_path = f"/api/v1/privacy/collections/{collection_payload['id']}"
    item_path = f"/api/v1/privacy/items/{item_payload['id']}"

    await _set_visibility(client, headers, collection_path, "public")
    await _set_visibility(client, headers, item_path, "public")

    async with database.sessions() as session:
        rows = list(
            await session.scalars(select(SocialActivity).order_by(SocialActivity.activity_type))
        )
        assert {row.activity_type for row in rows} == {
            SocialActivityType.COLLECTION_PUBLISHED,
            SocialActivityType.ITEM_PUBLISHED,
        }
        collection_activity = next(row for row in rows if row.collection_id is not None)
        item_activity = next(row for row in rows if row.collection_item_id is not None)
        assert collection_activity.subject_title == collection_payload["name"]
        assert item_activity.subject_title == "Public-safe item title"
        assert collection_activity.subject_context is None
        assert item_activity.subject_context is None
        assert "SECRET ITEM NOTE" not in repr(rows)
        forbidden_columns = {
            "purchase_price",
            "seller",
            "valuation",
            "notes",
            "acquisition",
            "share_token",
            "email",
            "user_id",
        }
        assert forbidden_columns.isdisjoint(SocialActivity.__table__.columns.keys())
        profile = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "activity-owner")
        )
        assert profile is not None
        effective = await list_effective_activities_for_actor_profiles(
            session,
            actor_public_profile_ids=[profile.id],
            limit=20,
        )
        assert {row.id for row in effective} == {row.id for row in rows}
        old_item_activity_id = item_activity.id
        collection_activity_id = collection_activity.id

    # A repeat-safe public-to-public mutation is not a new publication transition.
    await _set_visibility(client, headers, item_path, "public")
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 2

    await _set_visibility(client, headers, item_path, "private")
    async with database.sessions() as session:
        old = await session.get(SocialActivity, old_item_activity_id)
        assert old is not None and old.retired_at is not None
        assert not await activity_is_currently_eligible(session, activity_id=old_item_activity_id)

    await _set_visibility(client, headers, item_path, "public")
    async with database.sessions() as session:
        item_activities = list(
            await session.scalars(
                select(SocialActivity)
                .where(SocialActivity.collection_item_id == UUID(str(item_payload["id"])))
                .order_by(SocialActivity.created_at, SocialActivity.id)
            )
        )
        assert len(item_activities) == 2
        current_item_activity = next(row for row in item_activities if row.retired_at is None)
        assert current_item_activity.id != old_item_activity_id
        assert not await activity_is_currently_eligible(session, activity_id=old_item_activity_id)
        assert await activity_is_currently_eligible(session, activity_id=current_item_activity.id)
        current_item_activity_id = current_item_activity.id

    share = await client.post(
        f"/api/v1/share-links/items/{item_payload['id']}",
        headers=headers,
        json={},
    )
    assert share.status_code == 201, share.text
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 3

    await _profile_active(client, headers, active=False)
    async with database.sessions() as session:
        assert not await activity_is_currently_eligible(session, activity_id=collection_activity_id)
        assert not await activity_is_currently_eligible(
            session, activity_id=current_item_activity_id
        )
    await _profile_active(client, headers, active=True)
    async with database.sessions() as session:
        assert await activity_is_currently_eligible(session, activity_id=collection_activity_id)
        assert await activity_is_currently_eligible(session, activity_id=current_item_activity_id)

    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "activity-owner@example.com"))
        assert owner is not None
        owner.status = UserStatus.DISABLED
    async with database.sessions() as session:
        assert not await activity_is_currently_eligible(session, activity_id=collection_activity_id)
        assert not await activity_is_currently_eligible(
            session, activity_id=current_item_activity_id
        )
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "activity-owner@example.com"))
        assert owner is not None
        owner.status = UserStatus.ACTIVE

    async with database.sessions.begin() as session:
        collection = await session.get(Collection, UUID(str(collection_payload["id"])))
        item = await session.get(CollectionItem, UUID(str(item_payload["id"])))
        assert collection is not None and item is not None
        collection.archived_at = utcnow()
        item.lifecycle_status = LifecycleStatus.SOLD
        item.archived_at = utcnow()
    async with database.sessions() as session:
        assert not await activity_is_currently_eligible(session, activity_id=collection_activity_id)
        assert not await activity_is_currently_eligible(
            session, activity_id=current_item_activity_id
        )

    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, UUID(str(item_payload["id"])))
        assert item is not None
        item.deleted_at = utcnow()
        item.purge_after = utcnow() + timedelta(days=30)
    async with database.sessions() as session:
        assert not await activity_is_currently_eligible(
            session, activity_id=current_item_activity_id
        )
    assert (await client.get("/api/v1/activities")).status_code == 404


@pytest.mark.integration
async def test_missing_or_inactive_public_profile_creates_no_activity_and_share_link_is_silent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers = await _register_verify_login(
        client, database, settings, email="activity-private-actor@example.com"
    )
    collection = (await client.get("/api/v1/collections")).json()[0]
    collection_path = f"/api/v1/privacy/collections/{collection['id']}"
    share_path = f"/api/v1/share-links/collections/{collection['id']}"

    async def assert_publication_blocked() -> None:
        current = (await client.get(collection_path)).json()
        assert current["visibility"] == "private"
        publish = await client.put(
            collection_path,
            headers=headers,
            json={"visibility": "public", "expected_updated_at": current["updated_at"]},
        )
        share = await client.post(share_path, headers=headers, json={})
        for result in (publish, share):
            assert result.status_code == 403
            assert result.json()["detail"]["code"] == "COMMUNITY_PROFILE_REQUIRED"
        assert (await client.get(collection_path)).json() == current
        async with database.sessions() as session:
            assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0

    await assert_publication_blocked()
    await publish_profile(client, headers)
    await _profile_active(client, headers, active=False)
    await assert_publication_blocked()
    await _profile_active(client, headers, active=True)
    share = await client.post(share_path, headers=headers, json={})
    assert share.status_code == 201, share.text
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0


@pytest.mark.integration
async def test_archived_subject_public_setting_does_not_emit_activity(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection_payload = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="archived-activity-owner@example.com",
        handle="archived-activity-owner",
    )
    item_payload = await _create_item(
        client,
        headers,
        str(collection_payload["id"]),
        name="Archived model",
    )
    async with database.sessions.begin() as session:
        collection = await session.get(Collection, UUID(str(collection_payload["id"])))
        item = await session.get(CollectionItem, UUID(str(item_payload["id"])))
        assert collection is not None and item is not None
        collection.archived_at = utcnow()
        item.lifecycle_status = LifecycleStatus.SOLD
        item.archived_at = utcnow()

    await _set_visibility(
        client,
        headers,
        f"/api/v1/privacy/collections/{collection_payload['id']}",
        "public",
    )
    await _set_visibility(
        client,
        headers,
        f"/api/v1/privacy/items/{item_payload['id']}",
        "public",
    )
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0
