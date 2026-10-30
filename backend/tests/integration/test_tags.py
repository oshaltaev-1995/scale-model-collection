"""Owner-private Tag CRUD, assignments, lifecycle, and search acceptance tests."""

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_collections_items import (
    ORIGIN,
    _register_verify_login,
)
from tests.removal_commands import remove_item, restore_payload

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import CollectionItem, CollectionItemTag, Tag


@pytest.fixture
async def tags_context() -> AsyncIterator[tuple[AsyncClient, Database, Settings]]:
    database_url = isolated_database_url()
    settings = Settings(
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
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, users RESTART IDENTITY CASCADE"
            )
        )
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, database, settings
    await database.dispose()


async def _create_item(client: AsyncClient, headers: dict[str, str], name: str) -> tuple[str, str]:
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items", headers=headers, json={"name": name}
    )
    assert response.status_code == 201
    return collection_id, response.json()["id"]


@pytest.mark.integration
async def test_private_tag_crud_assignments_and_and_search(
    tags_context: tuple[AsyncClient, Database, Settings],
) -> None:
    owner, database, settings = tags_context
    headers = await _register_verify_login(owner, database, settings, email="tag-owner@example.com")
    collection_id, first_item_id = await _create_item(owner, headers, "Tagged trolleybus")
    _, second_item_id = await _create_item(owner, headers, "Only one label")

    rare = await owner.post("/api/v1/tags", headers=headers, json={"name": "  Rare  "})
    cyrillic = await owner.post(
        "/api/v1/tags", headers=headers, json={"name": "  СССР\u00a0 модели  "}
    )
    punctuation = await owner.post("/api/v1/tags", headers=headers, json={"name": "Rare!"})
    assert rare.status_code == cyrillic.status_code == punctuation.status_code == 201
    assert rare.json()["name"] == "Rare"
    assert cyrillic.json()["name"] == "СССР модели"
    assert punctuation.json()["name"] == "Rare!"

    collision = await owner.post("/api/v1/tags", headers=headers, json={"name": "rare"})
    assert collision.status_code == 409
    assert collision.json()["detail"]["code"] == "TAG_NAME_CONFLICT"
    concurrent = await asyncio.gather(
        owner.post("/api/v1/tags", headers=headers, json={"name": " Favourite "}),
        owner.post("/api/v1/tags", headers=headers, json={"name": "favourite"}),
    )
    assert sorted(response.status_code for response in concurrent) == [201, 409]

    rare_id = rare.json()["id"]
    cyrillic_id = cyrillic.json()["id"]
    assigned = await owner.put(
        f"/api/v1/items/{first_item_id}/tags",
        headers=headers,
        json={"tag_ids": [rare_id, cyrillic_id]},
    )
    assert assigned.status_code == 200
    assert {row["id"] for row in assigned.json()} == {rare_id, cyrillic_id}
    assert (
        await owner.put(
            f"/api/v1/items/{second_item_id}/tags",
            headers=headers,
            json={"tag_ids": [rare_id]},
        )
    ).status_code == 200
    async with database.sessions() as session:
        retained_at = await session.scalar(
            select(CollectionItemTag.created_at).where(
                CollectionItemTag.collection_item_id == UUID(first_item_id),
                CollectionItemTag.tag_id == UUID(rare_id),
            )
        )

    same_set = await owner.put(
        f"/api/v1/items/{first_item_id}/tags",
        headers=headers,
        json={"tag_ids": [cyrillic_id, rare_id]},
    )
    assert same_set.status_code == 200
    async with database.sessions() as session:
        assert retained_at == await session.scalar(
            select(CollectionItemTag.created_at).where(
                CollectionItemTag.collection_item_id == UUID(first_item_id),
                CollectionItemTag.tag_id == UUID(rare_id),
            )
        )

    duplicate_ids = await owner.put(
        f"/api/v1/items/{first_item_id}/tags",
        headers=headers,
        json={"tag_ids": [rare_id, rare_id]},
    )
    too_many = await owner.put(
        f"/api/v1/items/{first_item_id}/tags",
        headers=headers,
        json={"tag_ids": [str(uuid4()) for _ in range(51)]},
    )
    assert duplicate_ids.status_code == too_many.status_code == 422

    one_tag = await owner.get(
        f"/api/v1/collections/{collection_id}/items", params={"tag_ids": rare_id}
    )
    both_tags = await owner.get(
        f"/api/v1/collections/{collection_id}/items",
        params=[("tag_ids", rare_id), ("tag_ids", cyrillic_id)],
    )
    composed = await owner.get(
        f"/api/v1/collections/{collection_id}/items",
        params=[
            ("tag_ids", rare_id),
            ("tag_ids", cyrillic_id),
            ("q", "trolley"),
            ("sort_by", "model_number"),
        ],
    )
    owner_wide = await owner.get(
        "/api/v1/search/items",
        params=[("tag_ids", rare_id), ("tag_ids", cyrillic_id)],
    )
    tag_not_free_text = await owner.get("/api/v1/search/items", params={"q": "СССР модели"})
    assert one_tag.json()["total"] == 2
    assert both_tags.json()["total"] == composed.json()["total"] == 1
    assert owner_wide.json()["total"] == 1
    assert tag_not_free_text.json()["total"] == 0

    listed = await owner.get("/api/v1/tags")
    counts = {row["id"]: row["usage_count"] for row in listed.json()}
    assert counts[rare_id] == 2 and counts[cyrillic_id] == 1
    renamed = await owner.patch(
        f"/api/v1/tags/{rare_id}", headers=headers, json={"name": "Favourite models"}
    )
    assert renamed.status_code == 200 and renamed.json()["id"] == rare_id
    assert {
        row["name"] for row in (await owner.get(f"/api/v1/items/{first_item_id}/tags")).json()
    } >= {"Favourite models"}
    rename_collision = await owner.patch(
        f"/api/v1/tags/{rare_id}", headers=headers, json={"name": "ссср модели"}
    )
    assert rename_collision.status_code == 409
    assert rename_collision.json()["detail"]["code"] == "TAG_NAME_CONFLICT"

    other_app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=other_app), base_url=ORIGIN) as other:
        other_headers = await _register_verify_login(
            other, database, settings, email="other-tag-owner@example.com"
        )
        _, foreign_item_id = await _create_item(other, other_headers, "Foreign item")
        foreign_tag = await other.post(
            "/api/v1/tags", headers=other_headers, json={"name": "Foreign private label"}
        )
        assert foreign_tag.status_code == 201
        assert all(row["id"] != rare_id for row in (await other.get("/api/v1/tags")).json())
        own_item_foreign_tag = await owner.put(
            f"/api/v1/items/{first_item_id}/tags",
            headers=headers,
            json={"tag_ids": [foreign_tag.json()["id"]]},
        )
        foreign_item_own_tag = await owner.put(
            f"/api/v1/items/{foreign_item_id}/tags",
            headers=headers,
            json={"tag_ids": [rare_id]},
        )
        guessed = await owner.patch(
            f"/api/v1/tags/{uuid4()}", headers=headers, json={"name": "Missing"}
        )
        foreign_rename = await owner.patch(
            f"/api/v1/tags/{foreign_tag.json()['id']}",
            headers=headers,
            json={"name": "Still foreign"},
        )
        foreign_delete = await owner.delete(
            f"/api/v1/tags/{foreign_tag.json()['id']}", headers=headers
        )
        foreign_filter = await owner.get(
            "/api/v1/search/items", params={"tag_ids": foreign_tag.json()["id"]}
        )
        assert own_item_foreign_tag.status_code == foreign_item_own_tag.status_code == 404
        assert (
            guessed.status_code == foreign_rename.status_code == foreign_delete.status_code == 404
        )
        assert foreign_filter.json()["total"] == 0

    concurrent_sets = await asyncio.gather(
        owner.put(
            f"/api/v1/items/{first_item_id}/tags",
            headers=headers,
            json={"tag_ids": [rare_id, cyrillic_id]},
        ),
        owner.put(
            f"/api/v1/items/{first_item_id}/tags",
            headers=headers,
            json={"tag_ids": [rare_id, cyrillic_id]},
        ),
    )
    assert [response.status_code for response in concurrent_sets] == [200, 200]

    race_tag = await owner.post("/api/v1/tags", headers=headers, json={"name": "Race-safe"})
    race_tag_id = race_tag.json()["id"]
    assignment_result, deletion_result = await asyncio.gather(
        owner.put(
            f"/api/v1/items/{first_item_id}/tags",
            headers=headers,
            json={"tag_ids": [rare_id, race_tag_id]},
        ),
        owner.delete(f"/api/v1/tags/{race_tag_id}", headers=headers),
    )
    assert assignment_result.status_code in {200, 404}
    assert deletion_result.status_code == 204
    assert all(
        row["id"] != race_tag_id
        for row in (await owner.get(f"/api/v1/items/{first_item_id}/tags")).json()
    )

    deleted = await owner.delete(f"/api/v1/tags/{cyrillic_id}", headers=headers)
    assert deleted.status_code == 204
    assert (await owner.get(f"/api/v1/items/{first_item_id}/tags")).json() == [
        {"id": rare_id, "name": "Favourite models"}
    ]
    assert (await owner.get(f"/api/v1/items/{first_item_id}")).status_code == 200


@pytest.mark.integration
async def test_tag_assignments_survive_item_lifecycle_until_final_cascade(
    tags_context: tuple[AsyncClient, Database, Settings],
) -> None:
    client, database, settings = tags_context
    headers = await _register_verify_login(
        client, database, settings, email="tag-lifecycle@example.com"
    )
    _, item_id = await _create_item(client, headers, "Lifecycle model")
    tag = await client.post("/api/v1/tags", headers=headers, json={"name": "Keep me"})
    tag_id = tag.json()["id"]
    assert (
        await client.put(
            f"/api/v1/items/{item_id}/tags", headers=headers, json={"tag_ids": [tag_id]}
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/holding-role",
            headers=headers,
            json={"holding_role": "duplicate"},
        )
    ).status_code == 200
    disposition = await client.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=headers,
        json={
            "kind": "other",
            "date": {
                "start": None,
                "end": None,
                "precision": "unknown",
                "display_text": None,
            },
            "confirmed": True,
        },
    )
    assert disposition.status_code == 201
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/archive", headers=headers, json={"confirmed": True}
        )
    ).status_code == 200
    deleted, _ = await remove_item(client, headers, item_id, purpose="terminal_archive")
    assert deleted.status_code == 200
    async with database.sessions() as session:
        assert await session.scalar(
            select(CollectionItemTag.tag_id).where(
                CollectionItemTag.collection_item_id == UUID(item_id)
            )
        ) == UUID(tag_id)
    assert (
        await client.post(
            f"/api/v1/items/{item_id}/restore",
            headers=headers,
            json=restore_payload(deleted.json()),
        )
    ).status_code == 200
    async with database.sessions.begin() as session:
        item = await session.get(CollectionItem, UUID(item_id))
        assert item is not None
        await session.delete(item)
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(CollectionItemTag.tag_id).where(
                    CollectionItemTag.collection_item_id == UUID(item_id)
                )
            )
            is None
        )
        assert await session.get(Tag, UUID(tag_id)) is not None
