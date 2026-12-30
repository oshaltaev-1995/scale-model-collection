"""Selected personal photos require live, collection-bound public permission."""

from io import BytesIO
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import ExifTags, Image
from sqlalchemy import select, update
from tests.integration.community_members import sign_in_member
from tests.integration.test_private_media import (
    MemoryStorage,
    _run_until_media_ready,
    _upload_ready,
)
from tests.integration.test_private_media import media_context as media_context
from tests.integration.test_public_collection_views import (
    ORIGIN,
    _create_item,
    _profile_and_default_collection,
    _set_visibility,
)

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CollectionItem,
    Media,
    PublicShowcasePhoto,
    User,
    UserStatus,
)


async def _write_collection(
    client: AsyncClient,
    headers: dict[str, str],
    collection_path: str,
    *,
    mode: str,
    visibility: str = "public",
) -> None:
    settings = await client.get(f"{collection_path}/showcase")
    assert settings.status_code == 200, settings.text
    result = await client.put(
        collection_path,
        headers=headers,
        json={
            "image_mode": mode,
            "visibility": visibility,
            "expected_updated_at": settings.json()["updated_at"],
        },
    )
    assert result.status_code == 200, result.text


async def _save_photos(
    client: AsyncClient,
    headers: dict[str, str],
    path: str,
    media_ids: list[str],
    cover: str | None,
) -> dict[str, object]:
    before = await client.get(path)
    assert before.status_code == 200, before.text
    previous = before.json()
    result = await client.put(
        path,
        headers=headers,
        json={
            "collection_id": previous["collection_id"],
            "expected_updated_at": previous["updated_at"],
            "selected_media_ids": media_ids,
            "cover_media_id": cover,
        },
    )
    assert result.status_code == 200, result.text
    return result.json()


async def _upload_gps_photo(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    headers: dict[str, str],
    item_id: str,
) -> tuple[str, bytes]:
    gps = {
        ExifTags.GPS.GPSLatitudeRef.value: "N",
        ExifTags.GPS.GPSLatitude.value: (12.0, 34.0, 56.0),
        ExifTags.GPS.GPSLongitudeRef.value: "E",
        ExifTags.GPS.GPSLongitude.value: (12.0, 34.0, 56.0),
    }
    exif = Image.Exif()
    exif[ExifTags.IFD.GPSInfo] = gps
    exif[ExifTags.Base.Artist] = "PRIVATE EXIF OWNER"
    original = BytesIO()
    Image.new("RGB", (501, 170), "blue").save(original, format="JPEG", exif=exif)
    intent = await client.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=headers,
        json={"filename": "private-original-filename.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201, intent.text
    data = intent.json()
    media_id = data["media"]["id"]
    storage.objects[data["upload"]["fields"]["key"]] = original.getvalue()
    finalized = await client.post(f"/api/v1/media/{media_id}/finalize", headers=headers)
    assert finalized.status_code == 200, finalized.text
    await _run_until_media_ready(database, settings, storage, media_id)
    return media_id, original.getvalue()


@pytest.mark.integration
async def test_public_showcase_explicit_selection_is_viewer_invariant_and_revocable(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_client, database, settings, storage = media_context
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reader,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other,
    ):
        owner_headers, default = await _profile_and_default_collection(
            owner_client, database, settings, email="showcase-a@example.com", handle="showcase-a"
        )
        other_headers, other_default = await _profile_and_default_collection(
            other, database, settings, email="showcase-b@example.com", handle="showcase-b"
        )
        collection_created = await owner_client.post(
            "/api/v1/collections", headers=owner_headers, json={"name": "Showcase shelf"}
        )
        assert collection_created.status_code == 201
        collection = collection_created.json()
        collection_id = collection["id"]
        collection_path = f"/api/v1/privacy/collections/{collection_id}"
        public_collection = f"/api/v1/public-profiles/showcase-a/collections/{collection['slug']}"
        item = await _create_item(owner_client, owner_headers, collection_id, name="Blue showcase")
        hidden = await _create_item(
            owner_client, owner_headers, collection_id, name="Private exact"
        )
        item_id = str(item["id"])
        hidden_id = str(hidden["id"])
        item_path = f"/api/v1/privacy/items/{item_id}"
        choice_path = f"{item_path}/public-photos"
        public_item = f"/api/v1/public-profiles/showcase-a/items/{item_id}"
        selected_id, original = await _upload_gps_photo(
            owner_client, database, settings, storage, owner_headers, item_id
        )
        with Image.open(BytesIO(original)) as input_image:
            assert input_image.getexif().get_ifd(ExifTags.IFD.GPSInfo)[1] == "N"
        unselected_id = await _upload_ready(
            owner_client, database, settings, storage, owner_headers, item_id, "receipt-secret.jpg"
        )
        hidden_media = await _upload_ready(
            owner_client,
            database,
            settings,
            storage,
            owner_headers,
            hidden_id,
            "private-sibling.jpg",
        )
        other_item = await _create_item(
            other, other_headers, str(other_default["id"]), name="Other person's model"
        )
        other_media = await _upload_ready(
            other, database, settings, storage, other_headers, str(other_item["id"]), "other.jpg"
        )
        assert (await reader.get(public_item)).status_code == 401
        assert (await reader.get(choice_path)).status_code == 401
        await sign_in_member(reader, database, settings, email="showcase-reader@example.com")
        profile_public = await reader.get("/api/v1/public-profiles/showcase-a/content")
        assert profile_public.status_code == 200
        assert profile_public.json()["items"] == profile_public.json()["collections"] == []
        assert (await reader.get(public_collection)).status_code == 404
        assert (await reader.get(public_item)).status_code == 404
        assert (await other.get(choice_path)).status_code == 404
        assert (await other.get(f"{collection_path}/showcase")).status_code == 404

        untouched = (await owner_client.get(choice_path)).json()
        assert untouched["image_mode"] == "catalogue_only"
        assert not untouched["selected_media_ids"]
        for invalid in (other_media, hidden_media):
            invalid_response = await owner_client.put(
                choice_path,
                headers=owner_headers,
                json={
                    "collection_id": collection_id,
                    "expected_updated_at": untouched["updated_at"],
                    "selected_media_ids": [invalid],
                    "cover_media_id": invalid,
                },
            )
            assert invalid_response.status_code == 422
        payload = {
            "collection_id": collection_id,
            "expected_updated_at": untouched["updated_at"],
            "selected_media_ids": [selected_id],
            "cover_media_id": selected_id,
        }
        assert (
            await other.put(choice_path, headers=other_headers, json=payload)
        ).status_code == 404
        assert (await owner_client.put(choice_path, json=payload)).status_code == 403
        saved = await _save_photos(
            owner_client, owner_headers, choice_path, [selected_id], selected_id
        )
        assert saved["selected_media_ids"] == [selected_id] and not saved["effectively_public"]
        stale = await owner_client.put(choice_path, headers=owner_headers, json=payload)
        assert stale.status_code == 409
        await _save_photos(
            owner_client,
            owner_headers,
            f"/api/v1/privacy/items/{hidden_id}/public-photos",
            [hidden_media],
            hidden_media,
        )
        await _set_visibility(owner_client, owner_headers, collection_path)
        await _set_visibility(owner_client, owner_headers, item_path)
        catalogue_only = await reader.get(public_collection)
        assert catalogue_only.status_code == 200
        assert [row["public_id"] for row in catalogue_only.json()["items"]] == [item_id]
        assert catalogue_only.json()["items"][0]["selected_photo"] is None
        assert not (await reader.get(public_item)).json()["selected_photos"]
        assert (
            await reader.get(f"/api/v1/public-profiles/showcase-a/items/{hidden_id}")
        ).status_code == 404
        owner_choice = (await owner_client.get(f"{collection_path}/showcase")).json()
        assert owner_choice["image_mode"] == "catalogue_only"
        assert (
            owner_choice["public_item_count"],
            owner_choice["private_item_count"],
            owner_choice["selected_photo_item_count"],
        ) == (1, 1, 1)

        await _write_collection(
            owner_client, owner_headers, collection_path, mode="selected_photos"
        )
        assert (await owner_client.get(choice_path)).json()["effectively_public"]
        public_data = await reader.get(public_item)
        assert public_data.status_code == 200
        assert public_data.content == (await other.get(public_item)).content
        assert public_data.content == (await owner_client.get(public_item)).content
        assert "no-store" in public_data.headers["cache-control"]
        assert all(
            word not in public_data.text
            for word in (
                "PRIVATE NOTE",
                "private_notes",
                "acquisition",
                "seller",
                "private-original",
                "storage_key",
                "originals/",
                "receipt-secret",
                selected_id,
                unselected_id,
            )
        )
        photo = public_data.json()["selected_photo"]
        assert public_data.json()["selected_photos"] == [photo]
        assert set(photo) == {"url", "width", "height"}
        image_url = photo["url"]
        thumbnail = (await reader.get(public_collection)).json()["items"][0]["selected_photo"]
        assert (await reader.get("/api/v1/public-profiles/showcase-a/content")).json()["items"][0][
            "selected_photo"
        ] == thumbnail
        assert thumbnail["url"].endswith("/thumbnail")
        assert thumbnail["width"] > thumbnail["height"]
        assert (await reader.get(thumbnail["url"])).status_code == 200
        assert (await reader.get(image_url.replace("/detail", "/original"))).status_code == 404
        assert (await reader.get(image_url.replace(item_id, hidden_id))).status_code == 404
        assert (await reader.get(image_url.replace("showcase-a", "showcase-b"))).status_code == 404
        image = await reader.get(image_url)
        assert image.status_code == 200 and image.headers["content-type"] == "image/webp"
        assert "no-store" in image.headers["cache-control"]
        assert image.headers["x-content-type-options"] == "nosniff"
        assert "content-disposition" not in image.headers
        with Image.open(BytesIO(image.content)) as public_image:
            assert public_image.getexif() == {}
            assert public_image.width > public_image.height
        assert b"PRIVATE EXIF OWNER" not in image.content
        async with database.sessions() as session:
            media_record = await session.get(Media, UUID(selected_id))
            assert media_record is not None and media_record.original_storage_key is not None
            assert storage.objects[media_record.original_storage_key] == original
        assert (await owner_client.get(f"/api/v1/items/{item_id}/media")).status_code == 200
        assert (await reader.get(f"/api/v1/items/{item_id}/media")).status_code == 404
        assert (await other.get(f"/api/v1/items/{item_id}/media")).status_code == 404
        assert (await other.get(f"/api/v1/media/{selected_id}/read-grant")).status_code == 404
        exported = await owner_client.post(
            "/api/v1/exports", headers=owner_headers, json={"scope": "all"}
        )
        assert exported.status_code == 201
        assert (await other.get(f"/api/v1/exports/{exported.json()['id']}")).status_code == 404

        # Neither changing the private primary nor adding a new ready photo publishes it.
        primary = await owner_client.post(
            f"/api/v1/media/{unselected_id}/primary", headers=owner_headers
        )
        assert primary.status_code == 200, primary.text
        new_photo = await _upload_ready(
            owner_client, database, settings, storage, owner_headers, item_id, "new-upload.jpg"
        )
        assert (await reader.get(public_item)).json()["selected_photos"] == [photo]
        assert (await owner_client.get(choice_path)).json()["selected_media_ids"] == [selected_id]
        multi = await _save_photos(
            owner_client, owner_headers, choice_path, [selected_id, unselected_id], unselected_id
        )
        assert (
            multi["cover_media_id"] == unselected_id
            and new_photo not in multi["selected_media_ids"]
        )
        public_multi = (await reader.get(public_item)).json()
        assert public_multi["selected_photos"][-1] == photo
        second_url = public_multi["selected_photo"]["url"]
        assert second_url != image_url and (await reader.get(second_url)).status_code == 200

        # Old bearer links keep their separate access rules and Catalogue-only allowlist.
        for target, target_id in (("collections", collection_id), ("items", item_id)):
            link = await owner_client.post(
                f"/api/v1/share-links/{target}/{target_id}", headers=owner_headers
            )
            assert link.status_code == 201, link.text
            shared = await reader.get("/api/v1/shared/" + link.json()["share_path"].split("/")[-1])
            assert shared.status_code == 200
            assert all(
                key not in shared.text
                for key in ("selected_photo", "original_storage_key", image_url)
            )
        assert (await owner_client.get(f"{collection_path}/showcase")).json()[
            "active_share_link_count"
        ] == 2

        # Mode, collection and item visibility are independent and checked even on a known URL.
        await _write_collection(owner_client, owner_headers, collection_path, mode="catalogue_only")
        declined = await reader.get(image_url)
        assert declined.status_code == 404 and "no-store" in declined.headers["cache-control"]
        assert not (await reader.get(public_item)).json()["selected_photos"]
        await _write_collection(
            owner_client, owner_headers, collection_path, mode="selected_photos"
        )
        assert (await reader.get(image_url)).status_code == 200
        await _set_visibility(owner_client, owner_headers, collection_path, "private")
        assert (await reader.get(public_collection)).status_code == 404
        standalone = await reader.get(public_item)
        assert standalone.status_code == 200 and standalone.json()["collection"] is None
        assert not standalone.json()["selected_photos"]
        assert (await reader.get(image_url)).status_code == 404
        await _set_visibility(owner_client, owner_headers, collection_path)
        await _set_visibility(owner_client, owner_headers, item_path, "private")
        assert (await reader.get(public_item)).status_code == 404
        assert (await reader.get(image_url)).status_code == 404
        await _set_visibility(owner_client, owner_headers, item_path)

        # A visibility change while fetching the derivative denies delivery before bytes leave.
        stored_get = storage.get

        async def pause_collection_during_read(*, key: str) -> bytes:
            data = await stored_get(key=key)
            await _set_visibility(owner_client, owner_headers, collection_path, "private")
            return data

        with monkeypatch.context() as effect:
            effect.setattr(storage, "get", pause_collection_during_read)
            during_revoke = await reader.get(image_url)
            assert during_revoke.status_code == 404 and during_revoke.content != image.content
        await _set_visibility(owner_client, owner_headers, collection_path)

        # Removing one selection destroys that URL without removing the private photo.
        await _save_photos(owner_client, owner_headers, choice_path, [unselected_id], unselected_id)
        assert (await reader.get(image_url)).status_code == 404
        assert (await reader.get(second_url)).status_code == 200
        assert (
            await owner_client.get(f"/api/v1/media/{selected_id}/read-grant")
        ).status_code == 200

        # A move permanently revokes that collection's selection and stale editor writes.
        old_state = (await owner_client.get(choice_path)).json()
        async with database.sessions.begin() as session:
            await session.execute(
                update(CollectionItem)
                .where(CollectionItem.id == item_id)
                .values(collection_id=default["id"])
            )
            assert (
                await session.scalar(
                    select(PublicShowcasePhoto.id).where(
                        PublicShowcasePhoto.collection_item_id == item_id
                    )
                )
                is None
            )
        assert (await reader.get(second_url)).status_code == 404
        moved = (await owner_client.get(choice_path)).json()
        assert moved["collection_id"] == default["id"] and not moved["selected_media_ids"]
        old_write = await owner_client.put(
            choice_path,
            headers=owner_headers,
            json={
                "collection_id": old_state["collection_id"],
                "expected_updated_at": old_state["updated_at"],
                "selected_media_ids": [unselected_id],
                "cover_media_id": unselected_id,
            },
        )
        assert old_write.status_code == 409
        async with database.sessions.begin() as session:
            await session.execute(
                update(CollectionItem)
                .where(CollectionItem.id == item_id)
                .values(collection_id=collection_id)
            )
        assert (await reader.get(second_url)).status_code == 404
        await _save_photos(owner_client, owner_headers, choice_path, [unselected_id], unselected_id)
        new_url = (await reader.get(public_item)).json()["selected_photo"]["url"]
        assert new_url != second_url and (await reader.get(new_url)).status_code == 200

        archived = await owner_client.post(
            f"/api/v1/collections/{collection_id}/archive", headers=owner_headers
        )
        assert archived.status_code == 200 and (await reader.get(new_url)).status_code == 404
        restored = await owner_client.post(
            f"/api/v1/collections/{collection_id}/restore", headers=owner_headers
        )
        assert restored.status_code == 200 and (await reader.get(new_url)).status_code == 200

        disposed = await owner_client.post(
            f"/api/v1/items/{item_id}/disposition",
            headers=owner_headers,
            json={
                "kind": "gift",
                "date": {"start": "2026-11-17", "end": "2026-11-17", "precision": "exact_day"},
                "confirmed": True,
            },
        )
        assert disposed.status_code == 201, disposed.text
        archived_item = await owner_client.post(
            f"/api/v1/items/{item_id}/archive", headers=owner_headers, json={"confirmed": True}
        )
        assert archived_item.status_code == 200 and (await reader.get(new_url)).status_code == 404
        assert (await reader.get(public_item)).status_code == 404
        unarchived = await owner_client.post(
            f"/api/v1/items/{item_id}/unarchive", headers=owner_headers, json={}
        )
        assert unarchived.status_code == 200 and (await reader.get(new_url)).status_code == 200

        profile = (await owner_client.get("/api/v1/public-profile")).json()
        deactivated = await owner_client.patch(
            "/api/v1/public-profile",
            headers=owner_headers,
            json={"active": False, "expected_updated_at": profile["updated_at"]},
        )
        assert deactivated.status_code == 200 and (await reader.get(new_url)).status_code == 404
        reactivated = await owner_client.patch(
            "/api/v1/public-profile",
            headers=owner_headers,
            json={"active": True, "expected_updated_at": deactivated.json()["updated_at"]},
        )
        assert reactivated.status_code == 200 and (await reader.get(new_url)).status_code == 200

        archived_item = await owner_client.post(
            f"/api/v1/items/{item_id}/archive", headers=owner_headers, json={"confirmed": True}
        )
        deleted_item = await owner_client.post(
            f"/api/v1/items/{item_id}/soft-delete",
            headers=owner_headers,
            json={
                "confirmed": True,
                "deletion_generation_id": str(uuid4()),
                "expected_previous_deletion_generation_id": None,
                "expected_item_updated_at": archived_item.json()["updated_at"],
                "purpose": "terminal_archive",
            },
        )
        assert deleted_item.status_code == 200, deleted_item.text
        assert (await reader.get(new_url)).status_code == 404
        assert (await reader.get(public_item)).status_code == 404
        restored_item = await owner_client.post(
            f"/api/v1/items/{item_id}/restore",
            headers=owner_headers,
            json={
                "confirmed": True,
                "deletion_generation_id": deleted_item.json()["deletion_generation_id"],
                "expected_deleted_at": deleted_item.json()["deleted_at"],
            },
        )
        assert restored_item.status_code == 200 and (await reader.get(new_url)).status_code == 404
        unarchived = await owner_client.post(
            f"/api/v1/items/{item_id}/unarchive", headers=owner_headers, json={}
        )
        assert unarchived.status_code == 200 and (await reader.get(new_url)).status_code == 200

        who = (await owner_client.get("/api/v1/auth/me")).json()
        async with database.sessions.begin() as session:
            await session.execute(
                update(User).where(User.id == who["id"]).values(status=UserStatus.DISABLED)
            )
        assert (await reader.get(new_url)).status_code == 404
