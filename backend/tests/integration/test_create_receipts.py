"""Creation retries must be safe while deliberate identical copies remain independent."""

import asyncio
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from tests.integration.test_catalogue import _seed_catalogue, catalogue_context  # noqa: F401
from tests.integration.test_catalogue_group_authoring import GROUPS, _owner
from tests.integration.test_collections_items import ORIGIN, _register_verify_login
from tests.integration.test_private_media import (
    MemoryStorage,
    _create_item,
    _expire_media_row,
    _jpeg,
    _register_login,
    _run_until_media_ready,
    _upload_ready,
    media_context,  # noqa: F401
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CataloguePresentationGroup,
    CollectionItem,
    CreateRequestReceipt,
    Media,
    PackagingRecord,
)
from scale_model_collection.security import utcnow

pytestmark = pytest.mark.integration
COLLECTIONS = "/api/v1/collections"


async def _items(client: AsyncClient) -> str:
    collection_id = (await client.get(COLLECTIONS)).json()[0]["id"]
    return f"{COLLECTIONS}/{collection_id}/items"


async def test_item_retry_preserves_history_and_later_edits(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(client, database, settings, email="first@example.com")
    url = await _items(client)
    payload = {
        "client_request_id": str(uuid4()),
        "name": "First copy",
        "copy_history": {"packaging": "Original box"},
        "shelf_section": "duplicates",
    }
    # The receipt must roll back if the creation itself fails.
    failed = await client.post(url, headers=headers, json={**payload, "category_id": str(uuid4())})
    assert failed.status_code == 422
    left, right = await asyncio.gather(
        client.post(url, headers=headers, json=payload),
        client.post(url, headers=headers, json=payload),
    )
    assert left.status_code == right.status_code == 201
    assert left.json()["id"] == right.json()["id"]
    assert left.json()["holding_role"] == "duplicate"
    assert left.json()["copy_history"]["packaging"] == "Original box"
    assert "client_request_id" not in left.json()
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CollectionItem)) == 1
        assert await session.scalar(select(func.count()).select_from(PackagingRecord)) == 1
        assert await session.scalar(select(func.count()).select_from(CreateRequestReceipt)) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "item.created",
                    AuditEvent.resource_id == UUID(left.json()["id"]),
                )
            )
            == 1
        )

    item_url = "/api/v1/items/" + left.json()["id"]
    edited = await client.patch(item_url, headers=headers, json={"name": "Updated by user"})
    assert edited.status_code == 200
    replay = await client.post(url, headers=headers, json=payload)
    assert replay.status_code == 201
    assert replay.json()["name"] == "Updated by user"

    changed = await client.post(url, headers=headers, json={**payload, "name": "Changed"})
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "CREATE_REQUEST_CONFLICT"
    other = await client.post(COLLECTIONS, headers=headers, json={"name": "Second"})
    moved = await client.post(
        f"{COLLECTIONS}/{other.json()['id']}/items", headers=headers, json=payload
    )
    assert moved.status_code == 409

    # A different collector may independently use the same request ID.
    app = create_app(settings=settings, database=database)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as second:
        other_headers = await _register_verify_login(
            second, database, settings, email="second@example.com"
        )
        independent = await second.post(await _items(second), headers=other_headers, json=payload)
        assert independent.status_code == 201
        assert independent.json()["id"] != left.json()["id"]
        assert independent.json()["name"] == "First copy"


async def test_five_intentional_copies_of_one_catalogue_item(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _register_verify_login(client, database, settings, email="copies@example.com")
    url = await _items(client)
    ids = await _seed_catalogue(database)
    base = {"name": "One model", "catalogue_item_id": str(ids["issue"]), "series": "Series 1"}
    created = set()
    for shelf in ("collection", "collection", "duplicates", "duplicates", "archive"):
        body = {**base, "shelf_section": shelf, "client_request_id": str(uuid4())}
        result = await client.post(url, headers=headers, json=body)
        assert result.status_code == 201, result.text
        item = result.json()
        assert item["catalogue_item_id"] == base["catalogue_item_id"]
        assert item["series"] == base["series"]
        assert (item["archived_at"] is not None) == (shelf == "archive")
        assert (item["holding_role"] == "duplicate") == (shelf == "duplicates")
        created.add(item["id"])
        repeat = await client.post(url, headers=headers, json=body)
        assert repeat.status_code == 201 and repeat.json()["id"] == item["id"]
    assert len(created) == 5
    # Older clients omit the optional ID and retain their original semantics.
    for _ in range(2):
        result = await client.post(url, headers=headers, json=base)
        assert result.status_code == 201
        created.add(result.json()["id"])
    assert len(created) == 7
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CollectionItem)) == 7
        assert await session.scalar(select(func.count()).select_from(CreateRequestReceipt)) == 5


async def test_group_replay_is_atomic_scoped_and_never_resurrects_a_deleted_group(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers = await _owner(client, database, settings)
    key = str(uuid4())
    item = await client.post(
        await _items(client), headers=headers, json={"client_request_id": key, "name": "One"}
    )
    assert item.status_code == 201
    payload = {"display_name_en": "Series", "display_name_ru": "Серия"}
    body = {**payload, "client_request_id": key}
    first, repeat = await asyncio.gather(
        client.post(GROUPS, headers=headers, json=body),
        client.post(GROUPS, headers=headers, json=body),
    )
    assert first.status_code == repeat.status_code == 201
    assert first.json() == repeat.json()
    assert "client_request_id" not in first.json()
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(CataloguePresentationGroup)) == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .join(
                    CataloguePresentationGroup,
                    CataloguePresentationGroup.id == AuditEvent.resource_id,
                )
                .where(
                    AuditEvent.action == "catalogue.authoring.group_created",
                    CataloguePresentationGroup.key == first.json()["key"],
                )
            )
            == 1
        )
    group_url = f"{GROUPS}/{first.json()['key']}"
    changed = await client.post(GROUPS, headers=headers, json={**body, "description_ru": "Текст"})
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "CREATE_REQUEST_CONFLICT"
    edited = await client.put(
        group_url,
        headers=headers,
        json={**payload, "display_name_en": "Edited", "expected_lock_version": 1},
    )
    assert edited.status_code == 200
    replayed = await client.post(GROUPS, headers=headers, json=body)
    assert replayed.status_code == 201
    assert replayed.json() == edited.json()
    removed = await client.post(
        group_url + "/lifecycle",
        headers=headers,
        json={"action": "delete", "expected_lock_version": 2},
    )
    assert removed.status_code == 204
    assert (await client.post(GROUPS, headers=headers, json=body)).status_code == 404
    fresh = await client.post(
        GROUPS, headers=headers, json={**body, "client_request_id": str(uuid4())}
    )
    assert fresh.status_code == 201
    assert fresh.json()["key"] != first.json()["key"]
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(CataloguePresentationGroup)) == 1
        )


async def test_fifth_upload_replay_before_quota_keeps_one_reservation_and_job(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],  # noqa: F811
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "fifth@example.com")
    item_id = await _create_item(client, headers)
    item_url = f"/api/v1/items/{item_id}"
    url = f"{item_url}/media/upload-intent"
    original_timestamp = (await client.get(item_url)).json()["updated_at"]
    ids = [
        await _upload_ready(client, database, settings, storage, headers, item_id, "copy.jpg")
        for _ in range(4)
    ]
    body = {"filename": "copy.jpg", "media_type": "image/jpeg", "client_request_id": str(uuid4())}
    first, repeat = await asyncio.gather(
        client.post(url, headers=headers, json=body),
        client.post(url, headers=headers, json=body),
    )
    assert first.status_code == repeat.status_code == 201
    assert first.json()["media"] == repeat.json()["media"]
    key = repeat.json()["upload"]["fields"]["key"]
    assert key == first.json()["upload"]["fields"]["key"]
    media_id = repeat.json()["media"]["id"]
    ids.append(media_id)
    assert [row["id"] for row in (await client.get(f"{item_url}/media")).json()] == ids
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.idempotency_key == f"media-expire:{media_id}")
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "media.upload_intent_created",
                    AuditEvent.resource_id == UUID(media_id),
                )
            )
            == 1
        )
    extra = await client.post(
        url, headers=headers, json={**body, "client_request_id": str(uuid4())}
    )
    assert extra.status_code == 409
    assert extra.json()["detail"]["code"] == "MEDIA_PHOTO_LIMIT_REACHED"
    storage.objects[key] = _jpeg()
    media_url = f"/api/v1/media/{media_id}"
    assert (await client.post(f"{media_url}/finalize", headers=headers)).status_code == 200
    grants = len(storage.upload_keys)
    assert (await client.post(url, headers=headers, json=body)).status_code == 409
    await _run_until_media_ready(database, settings, storage, media_id)
    assert (await client.post(url, headers=headers, json=body)).status_code == 409
    assert (await client.post(f"{media_url}/primary", headers=headers)).status_code == 200
    reorder = await client.post(
        f"{item_url}/media/reorder", headers=headers, json={"media_ids": ids[::-1]}
    )
    assert reorder.status_code == 200
    assert (await client.delete(media_url, headers=headers)).status_code == 204
    assert (await client.post(url, headers=headers, json=body)).status_code == 404
    assert len(storage.upload_keys) == grants
    assert (await client.get(item_url)).json()["updated_at"] == original_timestamp


async def test_upload_replay_requires_same_item_same_draft_and_unexpired_slot(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],  # noqa: F811
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "slot@example.com")
    first_id = await _create_item(client, headers)
    other_id = await _create_item(client, headers)
    url = f"/api/v1/items/{first_id}/media/upload-intent"
    body = {"filename": "first.jpg", "media_type": "image/jpeg", "client_request_id": str(uuid4())}
    first = await client.post(url, headers=headers, json=body)
    assert first.status_code == 201
    changed = await client.post(url, headers=headers, json={**body, "filename": "changed.jpg"})
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "CREATE_REQUEST_CONFLICT"
    other = await client.post(
        f"/api/v1/items/{other_id}/media/upload-intent", headers=headers, json=body
    )
    assert other.status_code == 409
    assert len(storage.upload_keys) == 1

    media_id = first.json()["media"]["id"]
    deadline = utcnow() + timedelta(seconds=90)
    async with database.sessions.begin() as session:
        row = await session.get(Media, UUID(media_id))
        assert row is not None
        row.upload_expires_at = deadline
    retry = await client.post(url, headers=headers, json=body)
    assert retry.status_code == 201
    assert retry.json()["media"]["id"] == media_id
    assert datetime.fromisoformat(retry.json()["upload"]["expires_at"]) <= deadline
    await _expire_media_row(database, media_id)
    expired = await client.post(url, headers=headers, json=body)
    assert expired.status_code == 410
    assert expired.json()["detail"]["code"] == "MEDIA_UPLOAD_EXPIRED"
    assert len(storage.upload_keys) == 2


async def test_replaying_old_replacement_cannot_discard_a_newer_candidate(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],  # noqa: F811
) -> None:
    client, database, settings, storage = media_context
    headers = await _register_login(client, database, settings, "candidate@example.com")
    item_id = await _create_item(client, headers)
    target_id = await _upload_ready(
        client, database, settings, storage, headers, item_id, "old.jpg"
    )
    url = f"/api/v1/items/{item_id}/media/upload-intent"
    body = {
        "filename": "new.jpg",
        "media_type": "image/jpeg",
        "replaces_media_id": target_id,
        "client_request_id": str(uuid4()),
    }
    original = await client.post(url, headers=headers, json=body)
    retry = await client.post(url, headers=headers, json=body)
    assert original.status_code == retry.status_code == 201
    assert original.json()["media"] == retry.json()["media"]
    newer = {**body, "client_request_id": str(uuid4())}
    fresh = await client.post(url, headers=headers, json=newer)
    assert fresh.status_code == 201
    assert fresh.json()["media"]["id"] != original.json()["media"]["id"]
    assert (await client.post(url, headers=headers, json=body)).status_code == 404
    current = await client.post(url, headers=headers, json=newer)
    assert current.status_code == 201
    assert current.json()["media"] == fresh.json()["media"]
    assert [x["id"] for x in (await client.get(f"/api/v1/items/{item_id}/media")).json()] == [
        target_id
    ]
