"""P4.6 owner exposure overview and privacy-management boundaries."""

import pytest
from httpx import AsyncClient
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage
from tests.integration.test_public_collection_views import (
    _create_item,
    _profile_and_default_collection,
    _set_visibility,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database

pytest_plugins = ("tests.integration.test_public_collection_views",)


@pytest.mark.integration
async def test_overview_lists_only_exposure_state_without_secret_or_private_inventory(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, public_collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="privacy-overview@example.com",
        handle="privacy-overview",
    )
    public_item = await _create_item(
        client, headers, str(public_collection["id"]), name="Public model"
    )
    private_item = await _create_item(
        client, headers, str(public_collection["id"]), name="SECRET PRIVATE MODEL"
    )
    private_collection_response = await client.post(
        "/api/v1/collections", headers=headers, json={"name": "Private shelf"}
    )
    assert private_collection_response.status_code == 201
    private_collection = private_collection_response.json()
    standalone_item = await _create_item(
        client, headers, str(private_collection["id"]), name="Standalone public model"
    )

    await _set_visibility(
        client,
        headers,
        f"/api/v1/privacy/collections/{public_collection['id']}",
    )
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{public_item['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{standalone_item['id']}")
    collection_link = await client.post(
        f"/api/v1/share-links/collections/{private_collection['id']}", headers=headers
    )
    item_link = await client.post(
        f"/api/v1/share-links/items/{standalone_item['id']}", headers=headers
    )
    assert collection_link.status_code == 201
    assert item_link.status_code == 201
    raw_tokens = [
        collection_link.json()["share_path"].removeprefix("/s/"),
        item_link.json()["share_path"].removeprefix("/s/"),
    ]

    overview_response = await client.get("/api/v1/privacy/overview")
    assert overview_response.status_code == 200, overview_response.text
    overview = overview_response.json()
    assert overview["profile"] == {
        "exists": True,
        "status": "active",
        "handle": "privacy-overview",
        "display_name": "Collector privacy-overview",
    }
    assert overview["public_collection_count"] == 1
    assert overview["public_item_count"] == 2
    assert overview["active_share_link_count"] == 2
    assert [row["name"] for row in overview["public_collections"]] == [public_collection["name"]]
    assert {row["name"] for row in overview["public_items"]} == {
        "Public model",
        "Standalone public model",
    }
    standalone = next(
        row for row in overview["public_items"] if row["name"] == "Standalone public model"
    )
    assert standalone["collection_name"] == "Private shelf"
    assert standalone["collection_visibility"] == "private"
    assert standalone["active_share_link"] is True
    assert {row["target_name"] for row in overview["active_share_links"]} == {
        "Private shelf",
        "Standalone public model",
    }
    assert all(row["accessible"] for row in overview["active_share_links"])
    assert all(len(row["token_hint"]) == 8 for row in overview["active_share_links"])
    assert "SECRET PRIVATE MODEL" not in overview_response.text
    assert private_item["id"] not in overview_response.text
    for forbidden in ("token_hash", "private_notes", "price", "seller", *raw_tokens):
        assert forbidden not in overview_response.text

    oversized = await client.get("/api/v1/privacy/overview?items_page_size=49")
    assert oversized.status_code == 422


@pytest.mark.integration
async def test_overview_explains_profile_and_share_independence_and_mutations_stay_existing(
    member_viewer: AsyncClient,
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    headers, collection = await _profile_and_default_collection(
        client,
        database,
        settings,
        email="privacy-independence@example.com",
        handle="privacy-independent",
    )
    item = await _create_item(client, headers, str(collection["id"]), name="Independent item")
    await _set_visibility(client, headers, f"/api/v1/privacy/collections/{collection['id']}")
    await _set_visibility(client, headers, f"/api/v1/privacy/items/{item['id']}")
    link = await client.post(f"/api/v1/share-links/items/{item['id']}", headers=headers)
    raw_token = link.json()["share_path"].removeprefix("/s/")

    profile = (await client.get("/api/v1/public-profile")).json()
    deactivated = await client.patch(
        "/api/v1/public-profile",
        headers=headers,
        json={"expected_updated_at": profile["updated_at"], "active": False},
    )
    assert deactivated.status_code == 200
    overview = (await client.get("/api/v1/privacy/overview")).json()
    assert overview["profile"]["status"] == "inactive"
    assert overview["public_collections"][0]["reason"] == "profile_inactive"
    assert overview["public_items"][0]["reason"] == "profile_inactive"
    assert overview["active_share_links"][0]["accessible"] is True
    assert (await member_viewer.get(f"/api/v1/shared/{raw_token}")).status_code == 200

    collection_state = await client.get(f"/api/v1/privacy/collections/{collection['id']}")
    changed = await client.put(
        f"/api/v1/privacy/collections/{collection['id']}",
        headers=headers,
        json={
            "visibility": "private",
            "expected_updated_at": collection_state.json()["updated_at"],
        },
    )
    assert changed.status_code == 200
    refreshed = (await client.get("/api/v1/privacy/overview")).json()
    assert refreshed["public_collection_count"] == 0
    assert refreshed["public_item_count"] == 1
    assert refreshed["active_share_link_count"] == 1
    assert refreshed["public_items"][0]["collection_visibility"] == "private"
    assert (await member_viewer.get(f"/api/v1/shared/{raw_token}")).status_code == 200

    assert (await client.post("/api/v1/auth/logout", headers=headers, json={})).status_code == 200
    assert (await client.get("/api/v1/privacy/overview")).status_code == 401
    await _register_verify_login(
        client, database, settings, email="privacy-other-owner@example.com"
    )
    other_overview = (await client.get("/api/v1/privacy/overview")).json()
    assert other_overview["public_collection_count"] == 0
    assert other_overview["public_item_count"] == 0
    assert other_overview["active_share_link_count"] == 0
