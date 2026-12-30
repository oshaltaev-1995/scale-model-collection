"""The native clients share real website records, immutable photos and retry receipts."""

import asyncio
import base64
import hashlib
import json
from datetime import timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from tests.integration.test_catalogue import _seed_catalogue, catalogue_context  # noqa:F401
from tests.integration.test_personal_collection_purge import _manifest
from tests.integration.test_private_media import (
    MemoryStorage,
    NullEmail,
    _create_item,
    _heic,
    _jpeg,
    _register_login,
    _upload_ready,
    media_context,  # noqa:F401
)
from tests.integration.test_public_collection_views import (
    _profile_and_default_collection,
    _set_visibility,
    public_views_context,  # noqa:F401
)
from tests.removal_commands import restore_payload

from scale_model_collection.account_erasure import permanently_erase_account
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailService
from scale_model_collection.jobs import Worker
from scale_model_collection.models import BackgroundJob, User
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

pytestmark = pytest.mark.integration
ROOT = "/api/v1/sync"
ITEMS = ROOT + "/items"
MEDIA = ROOT + "/media"
type Context = tuple[AsyncClient, Database, Settings, MemoryStorage]


def _worker(db: Database, settings: Settings, storage: MemoryStorage) -> Worker:
    return Worker(
        db.sessions, settings, cast(EmailService, NullEmail()), cast(ObjectStorage, storage)
    )


async def _snapshot(client: AsyncClient) -> dict[str, Any]:
    response = await client.get(ROOT)
    assert response.status_code == 200, response.text
    return dict(response.json())


async def _upload(
    client: AsyncClient,
    headers: dict[str, str],
    body: bytes,
    primary: bool = True,
    media_type: str = "image/jpeg",
) -> dict[str, Any]:
    response = await client.post(
        MEDIA,
        headers=headers,
        json={"body": base64.b64encode(body).decode(), "media_type": media_type},
    )
    assert response.status_code == 201, response.text
    assert response.json()["sha256"] == hashlib.sha256(body).hexdigest()
    return {
        "upload_id": response.json()["upload_id"],
        "filename": "photo.heic" if media_type == "image/heic" else "photo.jpg",
        "media_type": media_type,
        "is_primary": primary,
    }


async def test_device_to_website_and_lost_acknowledgement(media_context: Context) -> None:  # noqa:F811
    client, db, settings, storage = media_context
    headers = await _register_login(client, db, settings, "owner@example.com")
    state = await _snapshot(client)
    assert state["items"] == []
    original = _jpeg()
    ref = await _upload(client, headers, original)
    payload = {
        "collection_id": state["collection_id"],
        "client_request_id": str(uuid4()),
        "deleted": False,
        "item": {
            "name": "Device",
            "shelf_section": "duplicates",
            "copy_history": {
                "packaging": "Blue box",
                "acquisition": {
                    "acquisition_type": "purchase",
                    "price": "230.1",
                    "currency": "RUB",
                },
            },
        },
        "media": [ref],
    }
    one, two = await asyncio.gather(
        client.post(ITEMS, headers=headers, json=payload),
        client.post(ITEMS, headers=headers, json=payload),
    )
    assert one.status_code == two.status_code == 200, (one.text, two.text)
    result = one.json()
    assert result == two.json()
    snapshot = await _snapshot(client)
    assert len(snapshot["items"]) == 1
    assert snapshot["items"][0]["revision"] == result["written_revision"] == result["revision"]
    web_url = f"/api/v1/items/{result['id']}"
    site = (await client.get(web_url)).json()
    assert site["name"] == "Device" and site["holding_role"] == "duplicate"
    assert site["copy_history"]["packaging"] == "Blue box"
    photo = result["media"][0]
    assert (await client.get(web_url + "/media")).json()[0]["id"] == photo["id"]
    download = await client.get(MEDIA + "/" + photo["id"])
    assert base64.b64decode(download.json()["body"]) == original
    assert download.json()["sha256"] == photo["sha256"]
    assert len(storage.objects) == 4
    assert (
        await client.patch(web_url, headers=headers, json={"name": "Website"})
    ).status_code == 200
    replay = (await client.post(ITEMS, headers=headers, json=payload)).json()
    assert replay["written_revision"] == result["revision"] != replay["revision"]
    assert replay["name"] == "Website"
    conflict = await client.post(ITEMS, headers=headers, json={**payload, "item": {"name": "Oops"}})
    assert conflict.status_code == 409
    stale = await client.post(
        ITEMS,
        headers=headers,
        json={
            **payload,
            "client_request_id": str(uuid4()),
            "id": result["id"],
            "revision": result["revision"],
        },
    )
    assert stale.status_code == 409
    assert (await _snapshot(client))["items"][0]["name"] == "Website"


def _change(row: dict[str, Any], **edit: Any) -> dict[str, Any]:
    return {
        "client_request_id": str(uuid4()),
        "collection_id": row["collection_id"],
        "id": row["id"],
        "revision": row["revision"],
        "deleted": False,
        "item": {"name": row["name"], **edit},
    }


async def _apply(
    client: AsyncClient, headers: dict[str, str], command: dict[str, Any]
) -> dict[str, Any]:
    r = await client.post(ITEMS, headers=headers, json=command)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["written_revision"] == data["revision"]
    return dict(data)


async def test_device_preserves_web_originals_and_changes_gallery_atomically(
    media_context: Context,  # noqa: F811
) -> None:
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "photo@example.com")
    model = await _create_item(client, h)
    old = (await _snapshot(client))["items"][0]
    web = await _upload_ready(client, db, settings, storage, h, model, "web.jpeg")
    row = (await _snapshot(client))["items"][0]
    assert row["revision"] != old["revision"] and row["media"][0]["id"] == web
    assert row["media"][0]["sha256"] is None
    original = (await client.get(f"{MEDIA}/{web}")).json()
    assert base64.b64decode(original["body"]) == _jpeg()
    stale = await client.post(ITEMS, headers=h, json={**_change(old), "media": []})
    assert stale.status_code == 409
    staged = await _upload(client, h, _jpeg("blue"))
    cmd = {**_change(row, name="two"), "media": [staged, {"id": web, "is_primary": False}]}
    row = await _apply(client, h, cmd)
    assert [photo["id"] for photo in row["media"]] == [staged["upload_id"], web]
    assert row["primary_media_id"] == staged["upload_id"]
    # A missing replacement rolls the text and all media changes back.
    missing = {**staged, "upload_id": str(uuid4())}
    broken = await client.post(
        ITEMS, headers=h, json={**_change(row, name="lost"), "media": [missing]}
    )
    assert broken.status_code == 410
    assert row["revision"] == (await _snapshot(client))["items"][0]["revision"]
    # Re-order without replacing bytes, then remove one photo and finally both.
    cmd = {
        **_change(row),
        "media": [
            {"id": web, "is_primary": True},
            {"id": staged["upload_id"], "is_primary": False},
        ],
    }
    row = await _apply(client, h, cmd)
    assert row["primary_media_id"] == web
    assert [photo["sort_order"] for photo in row["media"]] == [0, 1]
    row = await _apply(client, h, {**_change(row), "media": [{"id": web, "is_primary": True}]})
    assert (await client.get(MEDIA + "/" + staged["upload_id"])).status_code == 404
    row = await _apply(client, h, {**_change(row), "media": []})
    assert row["media"] == [] and (await client.get(MEDIA + "/" + web)).status_code == 404
    worker = _worker(db, settings, storage)
    for _ in range(10):
        if not await worker.run_once():
            break
    assert storage.objects == {}


async def test_personal_copy_changes_shelf_and_trash_without_duplicates(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, db, settings = catalogue_context
    h = await _register_login(client, db, settings, "archive@example.com")
    state = await _snapshot(client)
    ids = await _seed_catalogue(db)
    create = {
        "collection_id": state["collection_id"],
        "client_request_id": str(uuid4()),
        "deleted": False,
        "item": {
            "name": "ГАЗ-21",
            "catalogue_item_id": str(ids["article"]),
            "shelf_section": "duplicates",
        },
    }
    row = await _apply(client, h, create)
    assert row["catalogue_item_id"] == str(ids["article"])
    relink = _change(row, catalogue_item_id=str(ids["truck"]))
    assert (await client.post(ITEMS, headers=h, json=relink)).status_code == 409
    row = await _apply(client, h, {**relink, "allow_relink": True})
    assert row["catalogue_item_id"] == str(ids["truck"])
    row = await _apply(client, h, {**_change(row, catalogue_item_id=None), "allow_relink": True})
    assert row["catalogue_item_id"] is None
    next_copy = await _apply(client, h, {**create, "client_request_id": str(uuid4())})
    assert next_copy["id"] != row["id"]
    row = await _apply(
        client,
        h,
        _change(
            row,
            shelf_section="archive",
            copy_history={"departure": {"kind": "sale", "amount": "950", "currency": "RUB"}},
        ),
    )
    assert row["lifecycle_status"] == "sold" and row["archived_at"]
    trash = {**_change(row), "deleted": True}
    del trash["item"]
    row = await _apply(client, h, trash)
    assert row["deleted_at"] and row["purge_after"] and row["deletion_generation_id"]
    assert row == await _apply(client, h, trash)
    row = await _apply(client, h, _change(row, shelf_section="archive"))
    assert not row["deleted_at"] and row["lifecycle_status"] == "sold"
    row = await _apply(client, h, _change(row, shelf_section="duplicates"))
    assert row["holding_role"] == "duplicate" and row["lifecycle_status"] == "owned"
    assert row["archived_at"] is None
    row = await _apply(client, h, {**_change(row), "deleted": True})
    row = await _apply(client, h, _change(row, shelf_section="collection"))
    assert not row["deleted_at"] and row["holding_role"] == "collection"
    assert len((await _snapshot(client))["items"]) == 2


async def test_owner_scope_and_concurrent_web_edit(media_context: Context) -> None:  # noqa:F811
    client, db, settings, _ = media_context
    assert (await client.get(ROOT)).status_code == 401
    first = await _register_login(client, db, settings, "first@example.com")
    state = await _snapshot(client)
    photo = await _upload(client, first, _jpeg())
    unused = await _upload(client, first, _jpeg("green"))
    row = await _apply(
        client,
        first,
        {
            "collection_id": state["collection_id"],
            "client_request_id": str(uuid4()),
            "item": {"name": "Owner only"},
            "deleted": False,
            "media": [photo],
        },
    )
    left, right = await asyncio.gather(
        *[
            client.post(ITEMS, headers=first, json=_change(row, name=name))
            for name in ("left", "right")
        ]
    )
    assert sorted([left.status_code, right.status_code]) == [200, 409]
    client.cookies.clear()
    second = await _register_login(client, db, settings, "second@example.com")
    another = await _snapshot(client)
    assert another["items"] == []
    assert (await client.get(MEDIA + "/" + photo["upload_id"])).status_code == 404
    assert (await client.get(MEDIA + "/" + unused["upload_id"])).status_code == 404
    wrong_owner = await client.post(ITEMS, headers=second, json=_change(row))
    assert wrong_owner.status_code == 409
    wrong_item = await client.post(
        ITEMS, headers=second, json={**_change(row), "collection_id": another["collection_id"]}
    )
    assert wrong_item.status_code == 404
    take = await client.post(
        ITEMS,
        headers=second,
        json={
            "collection_id": another["collection_id"],
            "client_request_id": str(uuid4()),
            "item": {"name": "X"},
            "deleted": False,
            "media": [unused],
        },
    )
    assert take.status_code == 410
    assert (await _snapshot(client))["items"] == []
    assert (await client.post(ITEMS, json=_change(row))).status_code == 403


async def test_failed_or_abandoned_upload_has_no_live_photo(media_context: Context) -> None:  # noqa:F811
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "cancel@example.com")
    for body in ["??", base64.b64encode(b"truncated").decode()]:
        bad = await client.post(MEDIA, headers=h, json={"media_type": "image/jpeg", "body": body})
        assert bad.status_code == 422
    assert not storage.objects
    await _upload(client, h, _jpeg())
    uid = UUID((await _snapshot(client))["owner_id"])
    async with db.sessions.begin() as s:
        await s.execute(update(User).where(User.id == uid).values(is_owner_admin=True))
    manifest = await _manifest(db, settings, uid)
    async with db.sessions.begin() as s:
        await s.execute(update(User).where(User.id == uid).values(is_owner_admin=False))
    assert set(storage.objects) == set(manifest.object_keys)
    assert len(storage.objects) == 4
    async with db.sessions.begin() as s:
        await s.execute(
            update(BackgroundJob)
            .where(BackgroundJob.kind == "expire_sync_upload")
            .values(run_after=utcnow() - timedelta(seconds=30))
        )
    worker = _worker(db, settings, storage)
    for _ in range(8):
        if not await worker.run_once():
            break
    assert not storage.objects
    await _upload(client, h, _jpeg())
    await permanently_erase_account(
        db.sessions,
        cast(ObjectStorage, storage),
        settings,
        user_id=uid,
        confirmation=f"ERASE:{uid}",
        operator_label="test",
        reason="test",
    )
    assert not storage.objects


async def test_sync_never_publishes_new_items_or_unpublishes_existing_ones(
    public_views_context: Context,  # noqa:F811
) -> None:
    client, db, settings, _ = public_views_context
    h, collection = await _profile_and_default_collection(
        client, db, settings, email="sync-owner@example.com", handle="sync-owner"
    )
    cid = collection["id"]
    await _set_visibility(client, h, f"/api/v1/privacy/collections/{cid}")
    public_url = f"/api/v1/public-profiles/sync-owner/collections/{collection['slug']}"
    data = {
        "collection_id": cid,
        "client_request_id": str(uuid4()),
        "deleted": False,
        "item": {"name": "Private model", "private_notes": "Secret text"},
        "media": [await _upload(client, h, _jpeg())],
    }
    created = await _apply(client, h, data)
    assert created["visibility"] == "private"
    assert (await client.get(public_url)).json()["items"] == []
    public_item = f"/api/v1/public-profiles/sync-owner/items/{created['id']}"
    assert (await client.get(public_item)).status_code == 404
    await _set_visibility(client, h, f"/api/v1/privacy/items/{created['id']}")
    stale = await client.post(ITEMS, headers=h, json=_change(created, name="Old device"))
    assert stale.status_code == 409
    latest = (await _snapshot(client))["items"][0]
    updated = await _apply(client, h, _change(latest, name="Public model"))
    assert updated["visibility"] == "public"
    visible = await client.get(public_item)
    assert visible.status_code == 200 and visible.json()["name"] == "Public model"
    assert "Secret text" not in visible.text and "private_notes" not in visible.text
    assert (await client.get(public_url)).json()["total"] == 1


async def test_two_devices_create_real_copies_and_retry_after_purge(media_context: Context) -> None:  # noqa:F811
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "copies@example.com")
    state = await _snapshot(client)
    command = {
        "collection_id": state["collection_id"],
        "client_request_id": str(uuid4()),
        "deleted": False,
        "item": {"name": "Identical copy"},
    }
    first, second = await asyncio.gather(
        _apply(client, h, command),
        _apply(client, h, {**command, "client_request_id": str(uuid4())}),
    )
    assert first["id"] != second["id"]
    assert len((await _snapshot(client))["items"]) == 2
    deleted = await _apply(client, h, {**_change(first), "deleted": True})
    path = f"/api/v1/items/{first['id']}/purge"
    response = await client.post(path, headers=h, json=restore_payload(deleted))
    assert response.status_code == 202
    replay = await client.post(ITEMS, headers=h, json=command)
    assert replay.status_code == 409 and "RECOVERY_WINDOW_EXPIRED" in replay.text
    worker = _worker(db, settings, storage)
    for _ in range(10):
        if not await worker.run_once():
            break
    replay = await client.post(ITEMS, headers=h, json=command)
    assert replay.status_code == 404 and "RESOURCE_NOT_FOUND" in replay.text
    assert [row["id"] for row in (await _snapshot(client))["items"]] == [second["id"]]


async def test_five_photos_heic_and_explicit_acquisition_clear(media_context: Context) -> None:  # noqa:F811
    client, db, settings, _ = media_context
    h = await _register_login(client, db, settings, "heic@example.com")
    state = await _snapshot(client)
    original = _heic()
    gallery = [await _upload(client, h, original, media_type="image/heic")]
    gallery.extend(
        await asyncio.gather(
            *(
                _upload(client, h, _jpeg(colour), primary=False)
                for colour in ["blue", "orange", "green", "red"]
            )
        )
    )
    command = {
        "collection_id": state["collection_id"],
        "client_request_id": str(uuid4()),
        "deleted": False,
        "item": {
            "name": "Five images",
            "copy_history": {"acquisition": {"acquisition_type": "gift", "notes": "Birthday"}},
        },
        "media": gallery,
    }
    too_many = await client.post(
        ITEMS, headers=h, json={**command, "media": [*gallery, gallery[0]]}
    )
    assert too_many.status_code == 422 and not (await _snapshot(client))["items"]
    created = await _apply(client, h, command)
    assert len(created["media"]) == 5
    photo = await client.get(f"{MEDIA}/{created['primary_media_id']}")
    assert base64.b64decode(photo.json()["body"]) == original
    updated = await _apply(client, h, _change(created, copy_history={"packaging": "In box"}))
    assert updated["copy_history"]["acquisition"]["notes"] == "Birthday"
    cleared = await _apply(client, h, _change(updated, copy_history={"acquisition": None}))
    assert cleared["copy_history"]["acquisition"] is None
    assert cleared["copy_history"]["packaging"] == "In box"
    assert cleared["media"] == created["media"]
    assert (await _snapshot(client))["items"][0]["revision"] == cleared["revision"]


async def test_frame_changes_conflict_with_stale_devices_and_survive_legacy_edits(
    media_context: Context,  # noqa: F811
) -> None:
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "frame-legacy@example.com")
    model = await _create_item(client, h)
    web = await _upload_ready(client, db, settings, storage, h, model, "web.jpeg")
    row = (await _snapshot(client))["items"][0]
    # The old JSON fingerprint did not contain a frame field on untouched photos.
    legacy = {key: value for key, value in row.items() if key != "revision"}
    legacy["media"] = [{k: v for k, v in row["media"][0].items() if k != "frame"}]
    raw = json.dumps(legacy, ensure_ascii=False, separators=(",", ":"))
    assert row["media"][0]["frame"] is None
    assert row["revision"] == hashlib.sha256(raw.encode()).hexdigest()

    centre = {"x": 50, "y": 50}
    url = f"/api/v1/media/{web}/frame"
    assert (await client.patch(url, headers=h, json=centre)).status_code == 200
    updated = (await _snapshot(client))["items"][0]
    assert updated["revision"] != row["revision"]
    assert updated["updated_at"] == row["updated_at"]
    assert updated["media"][0]["frame"] == centre
    assert (await client.patch(url, headers=h, json=centre)).status_code == 200
    assert (await _snapshot(client))["items"][0] == updated

    ref = {"id": web, "is_primary": True}
    stale = await client.post(ITEMS, headers=h, json={**_change(row, name="Stale"), "media": [ref]})
    assert stale.status_code == 409 and "SYNC_ITEM_CHANGED" in stale.text
    assert (await _snapshot(client))["items"][0] == updated
    current = await _apply(client, h, {**_change(updated, name="Legacy"), "media": [ref]})
    assert current["media"] == updated["media"]
    assert (await _snapshot(client))["items"][0]["revision"] == current["revision"]


async def test_sync_frame_on_new_and_existing_photos_and_replay(
    media_context: Context,  # noqa: F811
) -> None:
    client, db, settings, storage = media_context
    h = await _register_login(client, db, settings, "native-frame@example.com")
    await _create_item(client, h)
    row = (await _snapshot(client))["items"][0]
    upload = await _upload(client, h, _jpeg())
    frame = {"x": 17, "y": 100}
    cmd = {**_change(row), "media": [{**upload, "frame": frame}]}
    row = await _apply(client, h, cmd)
    assert row["media"][0]["frame"] == frame
    gallery = f"/api/v1/items/{row['id']}/media"
    assert (await client.get(gallery)).json()[0]["frame"] == frame
    files = storage.objects.copy()
    ref = {"id": upload["upload_id"], "is_primary": True}
    edit = _change(row)
    for invalid in ({"x": -2, "y": 30}, {"x": "1", "y": 100}, {"x": 0, "y": True}):
        bad = await client.post(
            ITEMS, headers=h, json={**edit, "media": [{**ref, "frame": invalid}]}
        )
        assert bad.status_code == 422
    edge = {"x": 100, "y": 0}
    update = {**edit, "media": [{**ref, "frame": edge}]}
    changed = await _apply(client, h, update)
    assert changed["media"] == [{**row["media"][0], "frame": edge}]
    assert (await client.get(gallery)).json()[0]["frame"] == edge
    assert await _apply(client, h, update) == changed
    mismatch = await client.post(ITEMS, headers=h, json={**edit, "media": [ref]})
    assert mismatch.status_code == 409 and "CREATE_REQUEST_CONFLICT" in mismatch.text
    restored = await _apply(client, h, {**_change(changed), "media": [{**ref, "frame": None}]})
    assert restored["media"][0]["frame"] is None
    assert (await client.get(gallery)).json()[0]["frame"] is None
    assert storage.objects == files
