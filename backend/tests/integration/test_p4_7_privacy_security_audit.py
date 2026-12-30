"""Focused P4.7 tenant-isolation and direct-access security regression."""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.integration.community_members import sign_in_member
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import Media, User
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_public_collection_views",)


@pytest.mark.integration
async def test_phase4_owner_endpoints_are_tenant_isolated_and_private_media_stays_owner_only(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, database, settings, storage = public_views_context
    owner_headers, collection = await _profile_and_default_collection(
        owner,
        database,
        settings,
        email="p4-7-owner@example.com",
        handle="p4-7-owner",
    )
    item = await _create_item(
        owner, owner_headers, str(collection["id"]), name="Private audit item"
    )
    collection_visibility = (
        await owner.get(f"/api/v1/privacy/collections/{collection['id']}")
    ).json()
    item_visibility = (await owner.get(f"/api/v1/privacy/items/{item['id']}")).json()
    collection_link = await owner.post(
        f"/api/v1/share-links/collections/{collection['id']}", headers=owner_headers
    )
    item_link = await owner.post(f"/api/v1/share-links/items/{item['id']}", headers=owner_headers)
    assert collection_link.status_code == 201
    assert item_link.status_code == 201

    async with database.sessions.begin() as session:
        owner_row = await session.scalar(select(User).where(User.email == "p4-7-owner@example.com"))
        assert owner_row is not None
        media = Media(
            owner_user_id=owner_row.id,
            collection_item_id=UUID(str(item["id"])),
            quarantine_storage_key="quarantine/p4-7-owner/private-audit-photo",
            original_filename="private-audit-photo.jpg",
            declared_media_type="image/jpeg",
            upload_expires_at=utcnow() + timedelta(hours=1),
        )
        session.add(media)
        await session.flush()
        media_id = media.id

    foreign_app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(
        transport=ASGITransport(app=foreign_app), base_url="http://testserver"
    ) as foreign:
        foreign_headers = await sign_in_member(
            foreign,
            database,
            settings,
            email="p4-7-foreign@example.com",
        )

        owner_only_gets = (
            f"/api/v1/collections/{collection['id']}",
            f"/api/v1/items/{item['id']}",
            f"/api/v1/privacy/collections/{collection['id']}",
            f"/api/v1/privacy/items/{item['id']}",
            f"/api/v1/share-links/collections/{collection['id']}",
            f"/api/v1/share-links/items/{item['id']}",
            f"/api/v1/items/{item['id']}/media",
            f"/api/v1/media/{media_id}/read-grant",
        )
        for path in owner_only_gets:
            response = await foreign.get(path)
            assert response.status_code == 404, (path, response.text)
            assert response.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}

        for path, updated_at in (
            (
                f"/api/v1/privacy/collections/{collection['id']}",
                collection_visibility["updated_at"],
            ),
            (f"/api/v1/privacy/items/{item['id']}", item_visibility["updated_at"]),
        ):
            denied = await foreign.put(
                path,
                headers=foreign_headers,
                json={"visibility": "public", "expected_updated_at": updated_at},
            )
            assert denied.status_code == 404
            assert denied.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}

        for target, target_id, link in (
            ("collections", collection["id"], collection_link.json()),
            ("items", item["id"], item_link.json()),
        ):
            assert (
                await foreign.post(
                    f"/api/v1/share-links/{target}/{target_id}", headers=foreign_headers
                )
            ).status_code == 404
            for action in ("revoke", "regenerate"):
                denied = await foreign.post(
                    f"/api/v1/share-links/{target}/{target_id}/{action}",
                    headers=foreign_headers,
                    json={"expected_updated_at": link["updated_at"]},
                )
                assert denied.status_code == 404
                assert denied.json() == {"detail": {"code": "RESOURCE_NOT_FOUND"}}

        overview = await foreign.get("/api/v1/privacy/overview")
        assert overview.status_code == 200
        assert overview.json()["public_collection_count"] == 0
        assert overview.json()["public_item_count"] == 0
        assert overview.json()["active_share_link_count"] == 0
        assert "Private audit item" not in overview.text

        assert (await foreign.get("/api/v1/public-profile")).json()["handle"] != "p4-7-owner"
        foreign_wishlist = (await foreign.get("/api/v1/privacy/wishlist")).json()
        changed_wishlist = await foreign.put(
            "/api/v1/privacy/wishlist",
            headers=foreign_headers,
            json={
                "visibility": "public",
                "expected_updated_at": foreign_wishlist["updated_at"],
            },
        )
        assert changed_wishlist.status_code == 200

    async with database.sessions() as session:
        users = {
            row.email: row
            for row in await session.scalars(
                select(User).where(
                    User.email.in_(["p4-7-owner@example.com", "p4-7-foreign@example.com"])
                )
            )
        }
        assert users["p4-7-owner@example.com"].wishlist_visibility == "private"
        assert users["p4-7-foreign@example.com"].wishlist_visibility == "public"

    anonymous_app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncClient(
        transport=ASGITransport(app=anonymous_app), base_url="http://testserver"
    ) as anonymous:
        for path in (
            f"/api/v1/collections/{collection['id']}",
            f"/api/v1/items/{item['id']}",
            f"/api/v1/items/{item['id']}/media",
            f"/api/v1/media/{media_id}/read-grant",
            "/api/v1/privacy/overview",
        ):
            assert (await anonymous.get(path)).status_code == 401

        assert (await anonymous.get("/api/v1/public-profiles/p4-7-owner")).status_code == 401
        await sign_in_member(anonymous, database, settings, email="audit-reader@example.com")
        for path in (
            f"/api/v1/public-profiles/p4-7-owner/collections/{collection['slug']}",
            f"/api/v1/public-profiles/p4-7-owner/items/{item['id']}",
        ):
            response = await anonymous.get(path)
            assert response.status_code == 404
            assert response.json() == {"detail": {"code": "PUBLIC_RESOURCE_NOT_FOUND"}}

        for link in (collection_link.json(), item_link.json()):
            shared = await anonymous.get(
                f"/api/v1/shared/{str(link['share_path']).removeprefix('/s/')}"
            )
            assert shared.status_code == 200
            assert "private-audit-photo" not in shared.text
            assert str(media_id) not in shared.text
