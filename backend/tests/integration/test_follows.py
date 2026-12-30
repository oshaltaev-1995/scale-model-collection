"""P5.1 one-way follow model, lifecycle, and privacy integration tests."""

import base64
import json

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from tests.integration.community_members import sign_in_member
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.follows import effective_followed_profile_ids
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    PublicProfile,
    PublicProfileFollow,
    PublicProfilePublicationConsent,
    PublicProfileStatus,
    ShareLink,
    SocialActivity,
    User,
    UserBlock,
    UserStatus,
)

pytest_plugins = ("tests.integration.test_public_collection_views",)


async def _logout(client: AsyncClient, headers: dict[str, str]) -> None:
    response = await client.post("/api/v1/auth/logout", headers=headers, json={})
    assert response.status_code == 200


@pytest.mark.integration
async def test_member_can_follow_idempotently_without_changing_access_or_jobs(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="follow-target@example.com",
        handle="follow-target",
    )
    private_item = await _create_item(
        client,
        target_headers,
        str(collection["id"]),
        name="Private target model",
    )
    await _logout(client, target_headers)

    follower_headers = await sign_in_member(
        client, database, settings, email="new-follower@example.com"
    )
    state = await client.get("/api/v1/follows/profiles/follow-target/state")
    assert state.status_code == 200
    assert state.json() == {
        "is_following": False,
        "may_follow": True,
        "reason": "available",
    }
    async with database.sessions() as session:
        jobs_before_follow = int(
            (await session.scalar(select(func.count()).select_from(BackgroundJob))) or 0
        )

    first = await client.post(
        "/api/v1/follows/profiles/follow-target", headers=follower_headers, json={}
    )
    repeated = await client.post(
        "/api/v1/follows/profiles/follow-target", headers=follower_headers, json={}
    )
    assert first.status_code == repeated.status_code == 200
    assert first.json()["is_following"] is True

    async with database.sessions() as session:
        follower = await session.scalar(
            select(User).where(User.email == "new-follower@example.com")
        )
        assert follower is not None
        assert (
            await session.scalar(
                select(PublicProfile).where(PublicProfile.owner_user_id == follower.id)
            )
            is not None
        )
        follow = await session.scalar(select(PublicProfileFollow))
        assert follow is not None
        assert await session.scalar(select(func.count()).select_from(PublicProfileFollow)) == 1
        assert await effective_followed_profile_ids(session, follower_user_id=follower.id) == [
            await session.scalar(
                select(PublicProfile.id).where(PublicProfile.handle == "follow-target")
            )
        ]
        assert await session.scalar(select(func.count()).select_from(ShareLink)) == 0
        assert await session.scalar(select(func.count()).select_from(SocialActivity)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(BackgroundJob))
            == jobs_before_follow
        )
        follow_audits = list(
            await session.scalars(
                select(AuditEvent)
                .where(AuditEvent.action == "public_profile_follow.created")
                .where(AuditEvent.resource_id == follow.id)
            )
        )
        assert len(follow_audits) == 1

    private_route = await client.get(
        f"/api/v1/public-profiles/follow-target/items/{private_item['id']}"
    )
    assert private_route.status_code == 404
    public_profile = await client.get("/api/v1/public-profiles/follow-target")
    assert public_profile.status_code == 200
    assert "following" not in public_profile.text.casefold()
    assert "new-follower@example.com" not in public_profile.text

    removed = await client.request(
        "DELETE",
        "/api/v1/follows/profiles/follow-target",
        headers=follower_headers,
        json={},
    )
    repeated_remove = await client.request(
        "DELETE",
        "/api/v1/follows/profiles/follow-target",
        headers=follower_headers,
        json={},
    )
    assert removed.status_code == repeated_remove.status_code == 200
    assert removed.json()["is_following"] is False
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(PublicProfileFollow)) == 0


@pytest.mark.integration
async def test_self_follow_inactive_target_and_unsafe_or_anonymous_requests_fail_closed(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="self-follow@example.com",
        handle="self-follow",
    )
    state = await client.get("/api/v1/follows/profiles/self-follow/state")
    assert state.json() == {"is_following": False, "may_follow": False, "reason": "self"}
    assert (
        await client.post("/api/v1/follows/profiles/self-follow", headers=headers, json={})
    ).status_code == 409
    assert (await client.post("/api/v1/follows/profiles/self-follow", json={})).status_code == 403
    await _logout(client, headers)
    assert (await client.get("/api/v1/follows")).status_code == 401
    assert (await client.get("/api/v1/follows/profiles/self-follow/state")).status_code == 401

    follower_headers = await sign_in_member(
        client, database, settings, email="inactive-follower@example.com"
    )
    async with database.sessions.begin() as session:
        target = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "self-follow")
        )
        assert target is not None
        target.status = PublicProfileStatus.INACTIVE
    unavailable = await client.post(
        "/api/v1/follows/profiles/self-follow", headers=follower_headers, json={}
    )
    assert unavailable.status_code == 404
    assert unavailable.json()["detail"]["code"] == "FOLLOW_TARGET_NOT_FOUND"


@pytest.mark.integration
async def test_stored_follow_survives_target_suppression_and_owner_can_remove_safe_placeholder(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="lifecycle-target@example.com",
        handle="lifecycle-target",
    )
    await _logout(client, target_headers)
    follower_headers = await sign_in_member(
        client, database, settings, email="lifecycle-follower@example.com"
    )
    assert (
        await client.post(
            "/api/v1/follows/profiles/lifecycle-target", headers=follower_headers, json={}
        )
    ).status_code == 200

    async with database.sessions.begin() as session:
        target = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "lifecycle-target")
        )
        follower = await session.scalar(
            select(User).where(User.email == "lifecycle-follower@example.com")
        )
        assert target is not None and follower is not None
        target.status = PublicProfileStatus.INACTIVE
        target_id = target.id
        follower_id = follower.id

    assert (await client.get("/api/v1/public-profiles/lifecycle-target")).status_code == 404
    following = await client.get("/api/v1/follows?page=1&page_size=24")
    assert following.status_code == 200
    entry = following.json()["items"][0]
    assert following.json()["total"] == 1
    assert entry["available"] is False
    assert entry["profile"] is None
    assert "lifecycle-target" not in following.text
    assert "lifecycle-target@example.com" not in following.text
    async with database.sessions() as session:
        assert await effective_followed_profile_ids(session, follower_user_id=follower_id) == []

    async with database.sessions.begin() as session:
        target = await session.get(PublicProfile, target_id)
        assert target is not None
        target.status = PublicProfileStatus.ACTIVE
    restored = await client.get("/api/v1/follows")
    assert restored.json()["items"][0]["profile"]["handle"] == "lifecycle-target"
    async with database.sessions() as session:
        assert await effective_followed_profile_ids(session, follower_user_id=follower_id) == [
            target_id
        ]

    async with database.sessions.begin() as session:
        target_owner = await session.scalar(
            select(User).where(User.email == "lifecycle-target@example.com")
        )
        assert target_owner is not None
        target_owner.status = UserStatus.DISABLED
    disabled = await client.get("/api/v1/follows")
    assert disabled.json()["items"][0]["profile"] is None
    async with database.sessions() as session:
        assert await effective_followed_profile_ids(session, follower_user_id=follower_id) == []

    removed = await client.request(
        "DELETE",
        f"/api/v1/follows/{entry['relationship_id']}",
        headers=follower_headers,
        json={},
    )
    assert removed.status_code == 204
    assert (await client.get("/api/v1/follows")).json()["total"] == 0


@pytest.mark.integration
async def test_incomplete_location_consent_suppresses_existing_follow_without_losing_it(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="consent-target@example.com",
        handle="consent-target",
    )
    current = await client.get("/api/v1/public-profile")
    expanded = await client.patch(
        "/api/v1/public-profile",
        headers=target_headers,
        json={
            "expected_updated_at": current.json()["updated_at"],
            "location": "Helsinki",
            "publication_consent": {
                "version": "2026-10-17",
                "confirmed": True,
                "fields": ["handle", "display_name", "location"],
            },
        },
    )
    assert expanded.status_code == 200, expanded.text
    await _logout(client, target_headers)

    follower_headers = await sign_in_member(
        client,
        database,
        settings,
        email="consent-follower@example.com",
    )
    assert (
        await client.post(
            "/api/v1/follows/profiles/consent-target",
            headers=follower_headers,
            json={},
        )
    ).status_code == 200

    async with database.sessions.begin() as session:
        target = await session.scalar(
            select(PublicProfile).where(PublicProfile.handle == "consent-target")
        )
        follower = await session.scalar(
            select(User).where(User.email == "consent-follower@example.com")
        )
        assert target is not None and follower is not None
        target_id = target.id
        target_owner_id = target.owner_user_id
        follower_id = follower.id
        session.add(
            PublicProfilePublicationConsent(
                user_id=target_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle"],
                action="grant",
            )
        )

    assert (await client.get("/api/v1/public-profiles/consent-target")).status_code == 404
    assert (await client.get("/api/v1/follows/profiles/consent-target/state")).status_code == 404
    assert (
        await client.post(
            "/api/v1/follows/profiles/consent-target",
            headers=follower_headers,
            json={},
        )
    ).status_code == 404
    following = (await client.get("/api/v1/follows")).json()
    assert following["total"] == 1
    assert following["items"][0]["available"] is False
    assert following["items"][0]["profile"] is None
    async with database.sessions() as session:
        assert await effective_followed_profile_ids(session, follower_user_id=follower_id) == []
        assert await session.scalar(select(func.count()).select_from(PublicProfileFollow)) == 1

    async with database.sessions.begin() as session:
        session.add(
            PublicProfilePublicationConsent(
                user_id=target_owner_id,
                document_version="2026-10-17",
                fields_json=["display_name", "handle", "location"],
                action="grant",
            )
        )

    restored = (await client.get("/api/v1/follows")).json()["items"][0]
    assert restored["available"] is True
    assert restored["profile"]["handle"] == "consent-target"
    async with database.sessions() as session:
        assert await effective_followed_profile_ids(session, follower_user_id=follower_id) == [
            target_id
        ]


@pytest.mark.integration
async def test_follow_relationship_is_unique_and_foreign_account_cannot_remove_it(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="unique-target@example.com",
        handle="unique-target",
    )
    await _logout(client, target_headers)
    owner_headers = await sign_in_member(
        client, database, settings, email="unique-follower@example.com"
    )
    await client.post("/api/v1/follows/profiles/unique-target", headers=owner_headers, json={})
    listed = (await client.get("/api/v1/follows")).json()
    relationship_id = listed["items"][0]["relationship_id"]

    async with database.sessions() as session:
        follow = await session.scalar(select(PublicProfileFollow))
        assert follow is not None
        session.add(
            PublicProfileFollow(
                follower_user_id=follow.follower_user_id,
                followed_public_profile_id=follow.followed_public_profile_id,
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()

    await _logout(client, owner_headers)
    foreign_headers = await sign_in_member(
        client, database, settings, email="foreign-follow-manager@example.com"
    )
    denied = await client.request(
        "DELETE",
        f"/api/v1/follows/{relationship_id}",
        headers=foreign_headers,
        json={},
    )
    assert denied.status_code == 204
    assert (await client.get("/api/v1/follows")).json()["total"] == 0
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(PublicProfileFollow)) == 1


@pytest.mark.integration
async def test_following_list_is_bounded_deterministic_and_contains_only_safe_profile_fields(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    for index in range(2):
        headers, _collection = await _profile_and_default_collection(
            client,
            database,
            settings,
            email=f"paged-target-{index}@example.com",
            handle=f"paged-target-{index}",
        )
        await _logout(client, headers)
    follower_headers = await sign_in_member(
        client, database, settings, email="paged-follower@example.com"
    )
    for index in range(2):
        assert (
            await client.post(
                f"/api/v1/follows/profiles/paged-target-{index}",
                headers=follower_headers,
                json={},
            )
        ).status_code == 200
    first_page = await client.get("/api/v1/follows?page=1&page_size=1")
    second_page = await client.get("/api/v1/follows?page=2&page_size=1")
    assert first_page.status_code == second_page.status_code == 200
    assert first_page.json()["total"] == second_page.json()["total"] == 2
    handles = {
        first_page.json()["items"][0]["profile"]["handle"],
        second_page.json()["items"][0]["profile"]["handle"],
    }
    assert handles == {"paged-target-0", "paged-target-1"}
    assert set(first_page.json()["items"][0]["profile"]) == {
        "handle",
        "display_name",
        "bio",
        "location",
    }
    for forbidden in (
        "paged-target-0@example.com",
        "owner_user_id",
        "preferred_locale",
        "is_catalogue_reviewer",
    ):
        assert forbidden not in first_page.text + second_page.text


@pytest.mark.integration
async def test_incoming_followers_are_private_bounded_neutral_and_exactly_removable(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, _storage = public_views_context
    target_headers, _collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="incoming-target@example.com",
        handle="incoming-target",
    )
    await _logout(client, target_headers)

    active_headers, _active_collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="incoming-active@example.com",
        handle="incoming-active",
    )
    assert (
        await client.post(
            "/api/v1/follows/profiles/incoming-target",
            headers=active_headers,
            json={},
        )
    ).status_code == 200
    await _logout(client, active_headers)

    private_headers = await sign_in_member(
        client,
        database,
        settings,
        email="incoming-private@example.com",
    )
    assert (
        await client.post(
            "/api/v1/follows/profiles/incoming-target",
            headers=private_headers,
            json={},
        )
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/public-profile/publication-consent/revoke", headers=private_headers, json={}
        )
    ).status_code == 200
    await _logout(client, private_headers)

    target_headers = await _login(client, email="incoming-target@example.com")
    first = await client.get("/api/v1/follows/incoming", params={"page_size": 1})
    assert first.status_code == 200, first.text
    assert first.json()["total"] == 2
    assert first.json()["next_cursor"]
    second = await client.get(
        "/api/v1/follows/incoming",
        params={"page_size": 1, "cursor": first.json()["next_cursor"]},
    )
    assert second.status_code == 200, second.text
    rows = first.json()["items"] + second.json()["items"]
    assert len({row["relationship_id"] for row in rows}) == 2
    available = next(row for row in rows if row["available"])
    neutral = next(row for row in rows if not row["available"])
    assert available["profile"] == {
        "handle": "incoming-active",
        "display_name": "Collector incoming-active",
        "profile_path": "/u/incoming-active",
    }
    assert neutral["profile"] is None
    assert "incoming-private@example.com" not in first.text + second.text
    assert "owner_user_id" not in first.text + second.text

    malformed = await client.get("/api/v1/follows/incoming", params={"cursor": "bad"})
    assert malformed.status_code == 422
    assert malformed.json()["detail"]["code"] == "FOLLOWERS_CURSOR_INVALID"
    wrong_context = base64.urlsafe_b64encode(
        json.dumps(
            {
                "v": 1,
                "kind": "outgoing_following",
                "at": available["followed_at"],
                "id": available["relationship_id"],
            }
        ).encode()
    ).decode()
    context_mismatch = await client.get(
        "/api/v1/follows/incoming", params={"cursor": wrong_context}
    )
    assert context_mismatch.status_code == 422
    assert context_mismatch.json()["detail"]["code"] == "FOLLOWERS_CURSOR_INVALID"

    async with database.sessions.begin() as session:
        target = await session.scalar(
            select(User).where(User.email == "incoming-target@example.com")
        )
        active = await session.scalar(
            select(User).where(User.email == "incoming-active@example.com")
        )
        assert target is not None and active is not None
        session.add(UserBlock(blocker_user_id=target.id, blocked_user_id=active.id))
    blocked_rows = (await client.get("/api/v1/follows/incoming")).json()["items"]
    blocked_active = next(
        row for row in blocked_rows if row["relationship_id"] == available["relationship_id"]
    )
    assert blocked_active["available"] is False
    assert blocked_active["profile"] is None

    await _logout(client, target_headers)
    active_headers = await _login(client, email="incoming-active@example.com")
    blocked_state = await client.get("/api/v1/follows/profiles/incoming-target/state")
    assert blocked_state.json() == {
        "is_following": True,
        "may_follow": False,
        "reason": "unavailable",
    }
    blocked_retry = await client.post(
        "/api/v1/follows/profiles/incoming-target",
        headers=active_headers,
        json={},
    )
    assert blocked_retry.status_code == 404
    await _logout(client, active_headers)

    foreign_headers = await sign_in_member(
        client,
        database,
        settings,
        email="incoming-foreign@example.com",
    )
    assert (await client.get("/api/v1/follows/incoming")).json()["total"] == 0
    assert (
        await client.request(
            "DELETE",
            f"/api/v1/follows/incoming/{neutral['relationship_id']}",
            headers=foreign_headers,
            json={},
        )
    ).status_code == 204
    await _logout(client, foreign_headers)

    target_headers = await _login(client, email="incoming-target@example.com")
    removed = await client.request(
        "DELETE",
        f"/api/v1/follows/incoming/{neutral['relationship_id']}",
        headers=target_headers,
        json={},
    )
    assert removed.status_code == 204
    assert (await client.get("/api/v1/follows/incoming")).json()["total"] == 1
    await _logout(client, target_headers)

    private_headers = await _login(client, email="incoming-private@example.com")
    profile = (await client.get("/api/v1/public-profile")).json()
    assert (
        await client.patch(
            "/api/v1/public-profile",
            headers=private_headers,
            json={
                "expected_updated_at": profile["updated_at"],
                "active": True,
                "publication_consent": {
                    "version": "2026-10-17",
                    "confirmed": True,
                    "fields": ["handle", "display_name"],
                },
            },
        )
    ).status_code == 200
    assert (
        await client.post(
            "/api/v1/follows/profiles/incoming-target",
            headers=private_headers,
            json={},
        )
    ).status_code == 200
    await _logout(client, private_headers)
    target_headers = await _login(client, email="incoming-target@example.com")
    refollowed = (await client.get("/api/v1/follows/incoming")).json()["items"]
    new_private = next(
        row for row in refollowed if row["relationship_id"] != available["relationship_id"]
    )
    assert new_private["relationship_id"] != neutral["relationship_id"]
    delayed_old_retry = await client.request(
        "DELETE",
        f"/api/v1/follows/incoming/{neutral['relationship_id']}",
        headers=target_headers,
        json={},
    )
    assert delayed_old_retry.status_code == 204
    after_old_retry = (await client.get("/api/v1/follows/incoming")).json()
    assert after_old_retry["total"] == 2
    assert {row["relationship_id"] for row in after_old_retry["items"]} == {
        available["relationship_id"],
        new_private["relationship_id"],
    }

    await _logout(client, target_headers)
    assert (await client.get("/api/v1/follows/incoming")).status_code == 401
