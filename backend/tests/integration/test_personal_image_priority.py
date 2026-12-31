"""R3B owner-private image priority and Catalogue fallback integration contracts."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _jpeg,
    _ready_manual_item_publication,
    _submit,
)
from tests.integration.test_private_media import MemoryStorage, _upload_ready
from tests.removal_commands import remove_item, restore_payload

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.email import EmailCommand
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueMediaDerivative,
    Collection,
    CollectionItem,
    Media,
    MediaDerivative,
    User,
)
from scale_model_collection.shelf_query import query_shelf
from scale_model_collection.storage import ReadGrant

ORIGIN = "http://testserver"


class _CountingMemoryStorage(MemoryStorage):
    def __init__(self) -> None:
        super().__init__()
        self.read_grant_keys: list[str] = []

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
        self.read_grant_keys.append(key)
        return await super().create_read_grant(key=key, expires_seconds=expires_seconds)


@pytest.fixture
async def r3b_catalogue_media_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, Database, Settings, _CountingMemoryStorage]
]:
    database_url = isolated_database_url()
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="r3b-worker",
        worker_lease_seconds=10,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    storage = _CountingMemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other,
    ):
        yield owner, other, database, settings, storage
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_events, background_jobs, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    await database.dispose()


class _NullEmail:
    async def send_verification_email(self, command: EmailCommand) -> str:
        return f"verification:{command.intent_id}"

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return f"reset:{command.intent_id}"


async def _create_physical_item(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    name: str,
    catalogue_item_id: UUID | None,
) -> tuple[str, str]:
    collection_id = str((await client.get("/api/v1/collections")).json()[0]["id"])
    response = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={
            "name": name,
            "catalogue_item_id": str(catalogue_item_id) if catalogue_item_id else None,
        },
    )
    assert response.status_code == 201, response.text
    return collection_id, str(response.json()["id"])


async def _publish_catalogue_image(
    owner: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    owner_headers: dict[str, str],
    *,
    name: str = "R3B published fallback",
    colour: str = "teal",
    content_kind: str = "photograph",
    existing_item_id: UUID | None = None,
) -> tuple[UUID, str]:
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name=name,
        colour=colour,
        content_kind=content_kind,
        prototype_granularity=(
            "exact_modification" if content_kind == "prototype_illustration" else None
        ),
        rights=(
            {
                "rights_basis": "generated",
                "rights_confirmed": True,
                "evidence_note": "Synthetic OMA-generated R3B.1 regression artwork.",
            }
            if content_kind == "prototype_illustration"
            else None
        ),
        existing_item_id=existing_item_id,
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    assert published.json()["public_projection_available"] is True
    return item_id, str(media["id"])


async def _run_until_failed(
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    media_id: str,
) -> None:
    worker = Worker(database.sessions, settings, _NullEmail(), storage)
    for _ in range(12):
        await worker.run_once()
        async with database.sessions() as session:
            state = await session.scalar(
                select(Media.processing_status).where(Media.id == media_id)
            )
        if state == "failed":
            return
    raise AssertionError("malformed private media did not reach failed state")


def _assert_catalogue_projection(
    payload: dict[str, Any],
    catalogue_media_id: str,
    *,
    content_kind: str = "photograph",
) -> None:
    assert payload["display_delivery_state"] == "ready"
    assert payload["display_image"]["source"] == "catalogue"
    assert payload["display_image"]["media_id"] == catalogue_media_id
    assert payload["display_image"]["content_kind"] == content_kind
    assert payload["display_image"]["is_primary"] is None
    if "primary_media_id" in payload:
        assert payload["primary_media_id"] is None
    assert payload["primary_thumbnail_url"] is None


@pytest.mark.integration
async def test_wishlist_uses_only_public_previews_for_exact_links_on_the_requested_page(
    r3b_catalogue_media_context: tuple[
        AsyncClient, AsyncClient, Database, Settings, _CountingMemoryStorage
    ],
) -> None:
    owner, other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, other_headers, owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    name = "Requested release with a published image"
    async with database.sessions.begin() as session:
        service = CatalogueMutationService(session)
        maker = await service.create_manufacturer("Wishlist release maker")
        series = await service.create_series(maker.id, "A long series name, retained in the wish")
        release = await service.create_item(
            manufacturer_id=maker.id, series_id=series.id, name=name, issue_number="42"
        )
        release_id = release.id
    _, media_id = await _publish_catalogue_image(
        owner, database, settings, storage, owner_headers, name=name, existing_item_id=release_id
    )
    alternative_id, alternative_media_id = await _publish_catalogue_image(
        owner, database, settings, storage, owner_headers, name="Another release", colour="red"
    )
    _, physical_id = await _create_physical_item(
        owner, owner_headers, name=name, catalogue_item_id=release_id
    )
    await _upload_ready(
        owner, database, settings, storage, owner_headers, physical_id, "private.jpg"
    )

    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_owner_admin = False
        user.is_catalogue_reviewer = False
        gallery_key = await session.scalar(
            select(CatalogueMediaDerivative.storage_key).where(
                CatalogueMediaDerivative.catalogue_media_id == UUID(media_id),
                CatalogueMediaDerivative.kind == "gallery",
            )
        )
        assert gallery_key is not None

    preferred = await owner.put(
        f"/api/v1/wishlist/catalogue/{release_id}", headers=owner_headers, json={"priority": "high"}
    )
    alternative = await owner.put(
        f"/api/v1/wishlist/catalogue/{alternative_id}", headers=owner_headers, json={}
    )
    manual = await owner.post("/api/v1/wishlist", headers=owner_headers, json={"name": name})
    foreign = await other.put(
        f"/api/v1/wishlist/catalogue/{release_id}", headers=other_headers, json={}
    )
    assert preferred.status_code == alternative.status_code == foreign.status_code == 200
    assert manual.status_code == 201
    url = "/api/v1/wishlist"

    storage.read_grant_keys.clear()
    first = await owner.get(url, params={"page_size": 1})
    assert first.status_code == 200
    assert first.headers["cache-control"] == "private, no-store"
    assert first.json()["total"] == 3
    (first_row,) = first.json()["items"]
    assert first_row["id"] == preferred.json()["id"]
    assert first_row["catalogue_preview"]["issue_number"] == "42"
    assert first_row["catalogue_preview"]["image"]["media_id"] == media_id
    assert first_row["catalogue_preview"]["image"]["url_expires_at"]
    assert storage.read_grant_keys == [gallery_key]
    assert (
        not {"storage_key", "evidence_note", "private_media"}
        & first_row["catalogue_preview"]["image"].keys()
    )

    storage.read_grant_keys.clear()
    catalogue_only = await owner.get(url, params={"catalogue_only": "true", "page_size": 1})
    assert catalogue_only.status_code == 200
    assert catalogue_only.json()["total"] == 2
    assert catalogue_only.json()["items"][0]["id"] == preferred.json()["id"]
    assert catalogue_only.json()["items"][0]["catalogue_preview"]["image"]["media_id"] == media_id
    assert storage.read_grant_keys == [gallery_key]

    # Missing public storage delivery affects only that preview. A matching
    # private photo, an equal-name manual wish and another owner's wish cannot substitute it.
    storage.objects.pop(gallery_key)
    listed = await owner.get(url)
    assert listed.status_code == 200
    rows = {row["id"]: row for row in listed.json()["items"]}
    assert set(rows) == {response.json()["id"] for response in (preferred, alternative, manual)}
    assert rows[preferred.json()["id"]]["catalogue_preview"] == {
        "issue_number": "42",
        "image": None,
    }
    assert rows[manual.json()["id"]]["catalogue_preview"] is None
    assert (
        rows[alternative.json()["id"]]["catalogue_preview"]["image"]["media_id"]
        == alternative_media_id
    )

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, alternative_id)
        assert item is not None
        item.editorial_state = "draft"
    hidden = await owner.get(url)
    assert hidden.status_code == 200
    assert (
        next(row for row in hidden.json()["items"] if row["id"] == alternative.json()["id"])[
            "catalogue_preview"
        ]
        is None
    )


@pytest.mark.integration
async def test_owner_image_priority_processing_failure_delete_and_revocation(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, _other_headers, owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    catalogue_item_id, catalogue_media_id = await _publish_catalogue_image(
        owner, database, settings, storage, owner_headers
    )
    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_owner_admin = False
        user.is_catalogue_reviewer = False

    collection_id, item_id = await _create_physical_item(
        owner,
        owner_headers,
        name="Ordinary owner's physical model",
        catalogue_item_id=catalogue_item_id,
    )

    scoped = await owner.get(f"/api/v1/collections/{collection_id}/items")
    search = await owner.get("/api/v1/search/items", params={"q": "physical model"})
    detail = await owner.get(f"/api/v1/items/{item_id}")
    for response in (scoped, search, detail):
        assert response.status_code == 200, response.text
    _assert_catalogue_projection(scoped.json()["items"][0], catalogue_media_id)
    _assert_catalogue_projection(search.json()["items"][0], catalogue_media_id)
    _assert_catalogue_projection(detail.json(), catalogue_media_id)
    assert search.json()["items"][0]["catalogue_item_id"] == str(catalogue_item_id)

    shelf = await owner.get("/api/v1/search/shelf")
    assert shelf.status_code == 200
    assert shelf.headers["cache-control"] == "private, no-store"
    assert shelf.json()["total"] == 1
    card = shelf.json()["items"][0]
    assert card["id"] == str(item_id)
    assert card["manufacturer_id"]
    assert card["display_image"]["source"] == "catalogue"
    assert (await other.get("/api/v1/search/shelf")).json() == {"items": [], "total": 0}

    processing = await owner.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=owner_headers,
        json={"filename": "still-uploading.jpg", "media_type": "image/jpeg"},
    )
    assert processing.status_code == 201, processing.text
    with_processing = (await owner.get(f"/api/v1/items/{item_id}")).json()
    _assert_catalogue_projection(with_processing, catalogue_media_id)
    assert with_processing["personal_media_state"] == "processing"
    assert with_processing["personal_media_summary"]["processing_count"] == 1

    first_id = await _upload_ready(
        owner, database, settings, storage, owner_headers, item_id, "first-ready.jpg"
    )
    second_id = await _upload_ready(
        owner, database, settings, storage, owner_headers, item_id, "ordered-ready.jpg"
    )
    async with database.sessions.begin() as session:
        first = await session.get(Media, UUID(first_id))
        second = await session.get(Media, UUID(second_id))
        assert first is not None and second is not None
        first.is_primary = False
        first.sort_order = 20
        second.is_primary = False
        second.sort_order = 5
    ordered = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert ordered["display_image"]["source"] == "personal"
    assert ordered["display_image"]["media_id"] == second_id
    assert ordered["display_image"]["content_kind"] == "personal_photo"
    assert ordered["display_image"]["is_primary"] is False
    shelf_image = (await owner.get("/api/v1/search/shelf")).json()["items"][0]["display_image"]
    assert shelf_image["source"] == "personal"
    assert shelf_image["media_id"] == second_id
    assert ordered["primary_media_id"] is None
    assert ordered["primary_thumbnail_url"] is None
    assert ordered["personal_media_summary"] == {
        "ready_count": 2,
        "processing_count": 1,
        "failed_count": 0,
    }
    ordered_list = (await owner.get(f"/api/v1/collections/{collection_id}/items")).json()["items"][
        0
    ]
    ordered_search = (
        await owner.get("/api/v1/search/items", params={"q": "physical model"})
    ).json()["items"][0]
    for payload in (ordered_list, ordered_search):
        assert payload["display_image"]["source"] == "personal"
        assert payload["display_image"]["media_id"] == second_id
    async with database.sessions() as session:
        assert not any(
            await session.scalars(
                select(Media.is_primary).where(Media.id.in_([first_id, second_id]))
            )
        )

    async with database.sessions.begin() as session:
        first = await session.get(Media, UUID(first_id))
        assert first is not None
        first.is_primary = True
    primary = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert primary["display_image"]["media_id"] == first_id
    assert primary["display_image"]["is_primary"] is True
    assert primary["primary_media_id"] == first_id

    malformed = await owner.post(
        f"/api/v1/items/{item_id}/media/upload-intent",
        headers=owner_headers,
        json={"filename": "malformed.jpg", "media_type": "image/jpeg"},
    )
    assert malformed.status_code == 201
    malformed_id = str(malformed.json()["media"]["id"])
    storage.objects[malformed.json()["upload"]["fields"]["key"]] = b"not-an-image"
    assert (
        await owner.post(f"/api/v1/media/{malformed_id}/finalize", headers=owner_headers)
    ).status_code == 200
    await _run_until_failed(database, settings, storage, malformed_id)
    failed = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert failed["display_image"]["media_id"] == first_id
    assert failed["personal_media_state"] == "ready"
    assert failed["personal_media_summary"]["failed_count"] == 1

    for media_id in (first_id, second_id):
        deleted = await owner.delete(f"/api/v1/media/{media_id}", headers=owner_headers)
        assert deleted.status_code == 204, deleted.text
    restored_fallback = (await owner.get(f"/api/v1/items/{item_id}")).json()
    _assert_catalogue_projection(restored_fallback, catalogue_media_id)
    assert restored_fallback["personal_media_state"] == "processing"
    assert restored_fallback["personal_media_summary"]["failed_count"] == 1
    for payload in (
        (await owner.get(f"/api/v1/collections/{collection_id}/items")).json()["items"][0],
        (await owner.get("/api/v1/search/items", params={"q": "physical model"})).json()["items"][
            0
        ],
    ):
        _assert_catalogue_projection(payload, catalogue_media_id)

    unrelated = await other.get(f"/api/v1/items/{item_id}")
    assert unrelated.status_code == 404
    owner_cookies = dict(owner.cookies)
    owner.cookies.clear()
    assert (await owner.get(f"/api/v1/items/{item_id}")).status_code == 401
    owner.cookies.update(owner_cookies)

    unlinked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=owner_headers,
        json={"catalogue_item_id": None},
    )
    assert unlinked.status_code == 200
    assert (await owner.get(f"/api/v1/items/{item_id}")).json()["display_image"] is None
    relinked = await owner.put(
        f"/api/v1/items/{item_id}/catalogue-link",
        headers=owner_headers,
        json={"catalogue_item_id": str(catalogue_item_id)},
    )
    assert relinked.status_code == 200
    _assert_catalogue_projection(
        (await owner.get(f"/api/v1/items/{item_id}")).json(), catalogue_media_id
    )

    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_owner_admin = True
    replacement = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        catalogue_item_id,
        _jpeg("blue"),
    )
    await _approve_candidate(owner, owner_headers, replacement)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{replacement['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
    staged = (await owner.get(f"/api/v1/items/{item_id}")).json()
    _assert_catalogue_projection(staged, catalogue_media_id)
    review = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{catalogue_item_id}",
        headers=owner_headers,
    )
    decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{catalogue_item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": review.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": review.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200, decision.text
    publication = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{catalogue_item_id}/publication",
        headers=owner_headers,
    )
    replacement_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{catalogue_item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": publication.json()["readiness_fingerprint"]},
    )
    assert replacement_publish.status_code == 200, replacement_publish.text
    _assert_catalogue_projection(
        (await owner.get(f"/api/v1/items/{item_id}")).json(), str(replacement["id"])
    )

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{catalogue_item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "R3B fallback revocation regression"},
    )
    assert revoked.status_code == 200, revoked.text
    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_owner_admin = False
    after_revoke = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert after_revoke["display_image"] is None
    assert after_revoke["display_delivery_state"] == "none"
    serialized = str(after_revoke)
    assert "storage_key" not in serialized
    assert "rights_basis" not in serialized
    assert "permission_reference" not in serialized

    async with database.sessions.begin() as session:
        duplicate = await session.get(CatalogueItem, catalogue_item_id)
        assert duplicate is not None
        survivor = await CatalogueMutationService(session).create_item(
            manufacturer_id=duplicate.manufacturer_id,
            series_id=duplicate.series_id,
            scale_id=duplicate.scale_id,
            name=duplicate.name,
            article_number=duplicate.article_number,
            prototype_model=duplicate.prototype_model,
            colour_name=duplicate.colour_name,
        )
        merge_preview = await build_merge_preview(
            session,
            survivor_item_id=survivor.id,
            duplicate_item_id=catalogue_item_id,
        )
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor.id,
            duplicate_item_id=catalogue_item_id,
            reviewer_user_id=owner_id,
            reason="R3B isolated Catalogue cutover regression",
            expected_preview_sha256=merge_preview.preview_sha256,
        )
        survivor_id = survivor.id
    after_merge = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert after_merge["catalogue_item_id"] == str(survivor_id)
    assert after_merge["display_image"] is None


@pytest.mark.integration
async def test_item_mutation_responses_keep_authoritative_catalogue_projection(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, _other_headers, _owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    catalogue_item_id, catalogue_media_id = await _publish_catalogue_image(
        owner, database, settings, storage, owner_headers, name="R3B mutation fallback"
    )
    _collection_id, item_id = await _create_physical_item(
        owner,
        owner_headers,
        name="R3B mutation response item",
        catalogue_item_id=catalogue_item_id,
    )

    updated = await owner.patch(
        f"/api/v1/items/{item_id}",
        headers=owner_headers,
        json={"name": "R3B updated ordinary field"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "R3B updated ordinary field"
    _assert_catalogue_projection(updated.json(), catalogue_media_id)

    holding = await owner.post(
        f"/api/v1/items/{item_id}/holding-role",
        headers=owner_headers,
        json={"holding_role": "duplicate"},
    )
    assert holding.status_code == 200, holding.text
    assert holding.json()["holding_role"] == "duplicate"
    _assert_catalogue_projection(holding.json(), catalogue_media_id)

    disposed = await owner.post(
        f"/api/v1/items/{item_id}/disposition",
        headers=owner_headers,
        json={
            "kind": "sale",
            "date": {
                "start": "2026-10-29",
                "end": None,
                "precision": "exact_day",
                "display_text": "2026-10-29",
            },
            "confirmed": True,
        },
    )
    assert disposed.status_code == 201, disposed.text

    archived = await owner.post(
        f"/api/v1/items/{item_id}/archive",
        headers=owner_headers,
        json={"confirmed": True},
    )
    assert archived.status_code == 200, archived.text
    _assert_catalogue_projection(archived.json(), catalogue_media_id)

    unarchived = await owner.post(
        f"/api/v1/items/{item_id}/unarchive", headers=owner_headers, json={}
    )
    assert unarchived.status_code == 200, unarchived.text
    _assert_catalogue_projection(unarchived.json(), catalogue_media_id)

    assert (
        await owner.post(
            f"/api/v1/items/{item_id}/archive",
            headers=owner_headers,
            json={"confirmed": True},
        )
    ).status_code == 200
    deleted, _ = await remove_item(owner, owner_headers, item_id, purpose="terminal_archive")
    assert deleted.status_code == 200, deleted.text
    _assert_catalogue_projection(deleted.json(), catalogue_media_id)
    restored = await owner.post(
        f"/api/v1/items/{item_id}/restore",
        headers=owner_headers,
        json=restore_payload(deleted.json()),
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["deleted_at"] is None
    _assert_catalogue_projection(restored.json(), catalogue_media_id)


@pytest.mark.integration
async def test_prototype_fallback_fails_closed_when_publication_becomes_stale(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, _other_headers, _owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    catalogue_item_id, catalogue_media_id = await _publish_catalogue_image(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R3B prototype fallback",
        colour="purple",
        content_kind="prototype_illustration",
    )
    _collection_id, item_id = await _create_physical_item(
        owner,
        owner_headers,
        name="R3B prototype physical item",
        catalogue_item_id=catalogue_item_id,
    )
    current = (await owner.get(f"/api/v1/items/{item_id}")).json()
    _assert_catalogue_projection(
        current,
        catalogue_media_id,
        content_kind="prototype_illustration",
    )

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, catalogue_item_id)
        assert item is not None
        item.colour_name = "facts changed after publication"
        item.lock_version += 1
    stale = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert stale["display_image"] is None
    assert stale["display_delivery_state"] == "none"


@pytest.mark.integration
async def test_real_merge_relinks_physical_item_to_survivor_public_image(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, _other_headers, owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    survivor_id, survivor_media_id = await _publish_catalogue_image(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R3B merge survivor",
        colour="blue",
    )
    async with database.sessions.begin() as session:
        survivor = await session.get(CatalogueItem, survivor_id)
        assert survivor is not None
        duplicate = await CatalogueMutationService(session).create_item(
            manufacturer_id=survivor.manufacturer_id,
            series_id=survivor.series_id,
            scale_id=survivor.scale_id,
            name=survivor.name,
        )
        duplicate_id = duplicate.id
    _duplicate_item_id, duplicate_media_id = await _publish_catalogue_image(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="ignored for existing duplicate",
        colour="red",
        existing_item_id=duplicate_id,
    )
    assert _duplicate_item_id == duplicate_id
    _collection_id, item_id = await _create_physical_item(
        owner,
        owner_headers,
        name="R3B merge-linked physical item",
        catalogue_item_id=duplicate_id,
    )
    _assert_catalogue_projection(
        (await owner.get(f"/api/v1/items/{item_id}")).json(), duplicate_media_id
    )

    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="R3B.1 active survivor fallback regression",
            expected_preview_sha256=preview.preview_sha256,
        )

    after = (await owner.get(f"/api/v1/items/{item_id}")).json()
    assert after["catalogue_item_id"] == str(survivor_id)
    _assert_catalogue_projection(after, survivor_media_id)


@pytest.mark.integration
async def test_one_missing_delivery_is_isolated_and_page_sql_is_bounded(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _other, database, settings, storage = r3b_catalogue_media_context
    owner_headers, _other_headers, owner_id, _other_id = await _authenticate(
        r3b_catalogue_media_context
    )
    catalogue_item_id, catalogue_media_id = await _publish_catalogue_image(
        owner, database, settings, storage, owner_headers
    )
    async with database.sessions.begin() as session:
        user = await session.get(User, owner_id)
        assert user is not None
        user.is_owner_admin = False

    collection_id, private_item_id = await _create_physical_item(
        owner,
        owner_headers,
        name="Missing private delivery",
        catalogue_item_id=catalogue_item_id,
    )
    private_media_id = await _upload_ready(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        private_item_id,
        "missing-thumbnail.jpg",
    )
    async with database.sessions() as session:
        thumbnail_key = await session.scalar(
            select(MediaDerivative.storage_key).where(
                MediaDerivative.media_id == UUID(private_media_id),
                MediaDerivative.kind == "thumbnail",
            )
        )
    assert thumbnail_key is not None
    missing_body = storage.objects.pop(thumbnail_key)

    for index in range(49):
        await _create_physical_item(
            owner,
            owner_headers,
            name=f"Shared fallback {index:02d}",
            catalogue_item_id=catalogue_item_id,
        )

    query_count = 0

    def count_query(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal query_count
        if statement.lstrip().upper().startswith("SELECT"):
            query_count += 1

    sync_engine = database.engine.sync_engine
    event.listen(sync_engine, "before_cursor_execute", count_query)
    try:
        storage.read_grant_keys.clear()
        one = await owner.get(
            f"/api/v1/collections/{collection_id}/items",
            params={"page_size": 1, "sort_by": "created_at"},
        )
        one_count = query_count
        one_signing_count = len(storage.read_grant_keys)
        query_count = 0
        storage.read_grant_keys.clear()
        fifty = await owner.get(
            f"/api/v1/collections/{collection_id}/items",
            params={"page_size": 50, "sort_by": "created_at"},
        )
        fifty_count = query_count
        fifty_signing_count = len(storage.read_grant_keys)
    finally:
        event.remove(sync_engine, "before_cursor_execute", count_query)
    assert one.status_code == 200 and fifty.status_code == 200
    assert one_count == fifty_count
    assert one_signing_count == 1
    assert fifty_signing_count == 2
    print(
        "R3B_BOUNDED_PAGE "
        f"sql_page_1={one_count} sql_page_50={fifty_count} "
        f"signing_page_1={one_signing_count} signing_page_50={fifty_signing_count}"
    )
    assert len(fifty.json()["items"]) == 50

    rows = {row["name"]: row for row in fifty.json()["items"]}
    unavailable = rows["Missing private delivery"]
    assert unavailable["display_image"]["source"] == "personal"
    assert unavailable["display_image"]["media_id"] == private_media_id
    assert unavailable["display_image"]["url"] is None
    assert unavailable["display_delivery_state"] == "unavailable"
    healthy = rows["Shared fallback 00"]
    _assert_catalogue_projection(healthy, catalogue_media_id)
    assert healthy["display_image"]["url"]
    storage.objects[thumbnail_key] = missing_body


async def test_shelf_combines_active_collections_without_exposing_archived_or_private_notes(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _, database, settings, storage = r3b_catalogue_media_context
    path = "/api/v1/search/shelf"
    assert (await owner.get(path)).status_code == 401
    headers, _, owner_id, _ = await _authenticate(r3b_catalogue_media_context)
    catalogue_id, _ = await _publish_catalogue_image(owner, database, settings, storage, headers)
    _, original = await _create_physical_item(
        owner, headers, name="Original", catalogue_item_id=catalogue_id
    )
    first = (await owner.get(path)).json()["items"][0]
    now = datetime.now(UTC)
    async with database.sessions.begin() as session:
        legacy = Collection(owner_user_id=owner_id, name="Second", slug="second", is_default=False)
        archived = Collection(
            owner_user_id=owner_id, name="Old", slug="old", is_default=False, archived_at=now
        )
        session.add_all([legacy, archived])
        await session.flush()
        session.add_all(
            [
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=legacy.id,
                    name="Manual",
                    model_manufacturer=first["manufacturer"],
                    private_notes="Private description",
                ),
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=legacy.id,
                    name="Archived",
                    lifecycle_status="sold",
                    catalogue_item_id=catalogue_id,
                    archived_at=now,
                ),
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=archived.id,
                    name="Hidden",
                    catalogue_item_id=catalogue_id,
                ),
            ]
        )
    cards = (await owner.get(path)).json()
    assert cards["total"] == 2
    assert {row["name"] for row in cards["items"]} == {"Original", "Manual"}
    assert all(row["manufacturer_id"] == first["manufacturer_id"] for row in cards["items"])
    assert "Private description" not in str(cards)
    copies = await owner.get(
        f"/api/v1/catalogue/items/{catalogue_id}/owned-copies", params={"active_only": True}
    )
    assert [row["id"] for row in copies.json()["items"]] == [original]
    pages = [
        (await owner.get(path, params={"page_size": 1, "page": page})).json() for page in [1, 2]
    ]
    assert all(page["total"] == 2 for page in pages)
    assert {page["items"][0]["id"] for page in pages} == {row["id"] for row in cards["items"]}


async def test_garage_sections_keep_each_copy_private_and_restore_its_history(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, settings, storage = r3b_catalogue_media_context
    headers, other_headers, _, _ = await _authenticate(r3b_catalogue_media_context)
    collection_id, original = await _create_physical_item(
        owner, headers, name="Same model", catalogue_item_id=None
    )

    async def create(section: str) -> dict[str, Any]:
        response = await owner.post(
            f"/api/v1/collections/{collection_id}/items",
            headers=headers,
            json={"name": "Same model", "shelf_section": section, "private_notes": "My copy"},
        )
        assert response.status_code == 201, response.text
        return dict(response.json())

    async def ids(section: str, client: AsyncClient = owner) -> list[str]:
        data = (await client.get("/api/v1/search/shelf", params={"section": section})).json()
        return [row["id"] for row in data["items"]]

    duplicate = await create("duplicates")
    former = await create("archive")
    assert await ids("collection") == [original]
    assert await ids("duplicates") == [duplicate["id"]]
    assert await ids("archive") == [former["id"]]
    assert await ids("archive", other) == []
    path = f"/api/v1/items/{duplicate['id']}/shelf"
    move = {"target": "archive", "expected_updated_at": duplicate["updated_at"]}
    assert (await other.post(path, headers=other_headers, json=move)).status_code == 404
    archived = await owner.post(path, headers=headers, json=move)
    assert archived.status_code == 200 and archived.json()["archived_at"]
    assert (await owner.post(path, headers=headers, json=move)).status_code == 409
    assert await ids("duplicates") == []
    assert set(await ids("archive")) == {former["id"], duplicate["id"]}
    undo = {"target": "collection", "expected_updated_at": archived.json()["updated_at"]}
    assert (await owner.post(path, headers=headers, json=undo)).status_code == 409
    restored = await owner.post(path, headers=headers, json={**undo, "undo_disposition": True})
    assert restored.status_code == 200 and restored.json()["private_notes"] == "My copy"
    assert restored.json()["lifecycle_status"] == "owned"
    assert set(await ids("collection")) == {original, duplicate["id"]}
    assert await ids("archive") == [former["id"]]
    moved = await owner.post(
        path,
        headers=headers,
        json={"target": "duplicates", "expected_updated_at": restored.json()["updated_at"]},
    )
    assert moved.status_code == 200 and await ids("duplicates") == [duplicate["id"]]
    history = (await owner.get(f"/api/v1/items/{duplicate['id']}/dispositions")).json()
    assert len(history) == 1 and history[0]["voided_at"]
    assert history[0]["kind"] == "other" and history[0]["prior_holding_role"] == "duplicate"
    assert history[0]["date"]["precision"] == "unknown"
    # Former sales from the original workspace remain visible without needing
    # a second, explicit archival action or a change to the historic sale.
    sale = await owner.post(
        f"/api/v1/items/{original}/disposition",
        headers=headers,
        json={"kind": "sale", "date": {"precision": "unknown"}, "confirmed": True},
    )
    assert sale.status_code == 201
    assert set(await ids("archive")) == {original, former["id"]}
    assert await ids("collection") == []

    # Owners can attach a photo and free text even on a directly archived model.
    photo = await _upload_ready(
        owner, database, settings, storage, headers, former["id"], "past.jpg"
    )
    edited = await owner.patch(
        f"/api/v1/items/{former['id']}",
        headers=headers,
        json={"description": "Swapped for a blue one"},
    )
    assert edited.status_code == 200, edited.text
    result = await owner.post(
        f"/api/v1/items/{former['id']}/shelf",
        headers=headers,
        json={
            "target": "duplicates",
            "undo_disposition": True,
            "expected_updated_at": edited.json()["updated_at"],
        },
    )
    assert result.status_code == 200
    assert result.json()["description"] == "Swapped for a blue one"
    assert result.json()["display_image"]["media_id"] == photo
    assert await ids("archive") == [original]

    deleted, _ = await remove_item(owner, headers, former["id"], purpose="mistaken_entry")
    assert deleted.status_code == 200
    assert await ids("trash") == [former["id"]]
    assert await ids("trash", other) == []
    trash = (await owner.get("/api/v1/search/shelf", params={"section": "trash"})).json()
    card = trash["items"][0]
    # PostgreSQL may express this same instant in the connection's local time zone.
    shelf_deadline = datetime.fromisoformat(card["recovery"]["purge_after"])
    removal_deadline = datetime.fromisoformat(deleted.json()["purge_after"])
    assert shelf_deadline.tzinfo is not None and shelf_deadline == removal_deadline
    assert card["display_image"]["media_id"] == photo
    command = restore_payload(card["recovery"])
    restore_url = f"/api/v1/items/{former['id']}/restore"
    assert (await other.post(restore_url, headers=other_headers, json=command)).status_code == 404
    assert (await owner.post(restore_url, headers=headers, json=command)).status_code == 200
    assert former["id"] in await ids("duplicates")
    assert await ids("trash") == []
    deleted, _ = await remove_item(owner, headers, former["id"], purpose="mistaken_entry")
    assert deleted.status_code == 200
    assert (await owner.post(restore_url, headers=headers, json=command)).status_code == 409
    async with database.sessions.begin() as session:
        copy = await session.get(CollectionItem, UUID(former["id"]))
        assert copy and copy.deleted_at and copy.purge_after
        copy.deleted_at -= timedelta(days=31)
        copy.purge_after -= timedelta(days=31)
    assert await ids("trash") == []


async def test_shelf_filters_and_natural_order_apply_before_pagination(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, _, _ = r3b_catalogue_media_context
    headers, _, owner_id, _ = await _authenticate(r3b_catalogue_media_context)
    cid, _ = await _create_physical_item(owner, headers, name="Manual", catalogue_item_id=None)
    async with database.sessions.begin() as session:
        for name, issue, maker in [
            ("M-408", "10", "Brand"),
            ("M-434", "2", "Brand"),
            ("Other", "3", "Other maker"),
        ]:
            session.add(
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=UUID(str(cid)),
                    name=name,
                    issue_number=issue,
                    model_manufacturer=maker,
                    colour="Blue",
                )
            )
    path = "/api/v1/search/shelf"
    params: dict[str, Any] = {
        "page_size": 1,
        "q": "Blue M-",
        "sort": "article",
        "manufacturer": "Brand",
        "include_manufacturers": True,
    }
    result = (await owner.get(path, params=params)).json()
    assert result["total"] == 2
    assert result["items"][0]["name"] == "M-434"
    assert "recovery" not in result["items"][0]
    assert result["manufacturers"] == ["Brand", "Other maker"]
    assert (await other.get(path, params=params)).json()["manufacturers"] == []
    for change in ({"page": 2}, {"sort": "title"}, {"q": "408"}):
        page = (await owner.get(path, params={**params, **change})).json()
        assert page["items"][0]["name"] == "M-408"
    assert (await owner.get(path, params={"q": "%"})).json()["total"] == 0


async def test_shelf_manufacturer_counts_scope_search_and_paging(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, _, _ = r3b_catalogue_media_context
    headers, _, owner_id, _ = await _authenticate(r3b_catalogue_media_context)
    cid, _ = await _create_physical_item(owner, headers, name="Manual", catalogue_item_id=None)
    async with database.sessions.begin() as session:
        for index in range(52):
            session.add(
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=UUID(str(cid)),
                    name=f"Blue {index}",
                    model_manufacturer="North  Wind" if index % 2 else "north wind",
                )
            )
    for section, maker, name in [
        ("collection", "South", "Blue"),
        ("collection", "East", "Red"),
        ("collection", None, "Blue"),
        ("duplicates", "South", "Blue"),
        ("archive", "South", "Blue"),
    ]:
        created = await owner.post(
            f"/api/v1/collections/{cid}/items",
            headers=headers,
            json={"name": name, "model_manufacturer": maker, "shelf_section": section},
        )
        assert created.status_code == 201
    path = "/api/v1/search/shelf"
    params: dict[str, Any] = {
        "q": "Blue",
        "manufacturer": "NORTH  WIND",
        "include_manufacturers": True,
        "page": 2,
    }
    page = (await owner.get(path, params=params)).json()
    assert page["total"] == 52 and len(page["items"]) == 4
    normalized = page["items"][0]["manufacturer"]
    assert normalized.lower() == "north wind"
    counts = {normalized: 52, "South": 1, "East": 0, "": 1}
    assert page["manufacturer_counts"] == counts
    assert (await other.get(path, params=params)).json()["manufacturer_counts"] == {}
    params.pop("manufacturer")
    params.pop("page")
    missing = (await owner.get(path, params={**params, "missing_manufacturer": True})).json()
    assert missing["total"] == 1 and missing["manufacturer_counts"] == counts
    for section in ("duplicates", "archive"):
        result = (await owner.get(path, params={**params, "section": section})).json()
        assert result["total"] == 1 and result["manufacturer_counts"] == {"South": 1}
    assert "manufacturer_counts" not in (await owner.get(path)).json()


async def test_large_shelf_after_import_does_not_repeat_or_lose_copies(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, _, _ = r3b_catalogue_media_context
    headers, _, owner_id, _ = await _authenticate(r3b_catalogue_media_context)
    cid, _ = await _create_physical_item(owner, headers, name="No maker", catalogue_item_id=None)
    async with database.sessions.begin() as session:
        session.add_all(
            CollectionItem(
                owner_user_id=owner_id,
                collection_id=UUID(str(cid)),
                name=f"Model {i:04d}",
                model_manufacturer=("North  Wind" if i % 2 else "north wind")
                if i < 500
                else f"Other {i % 25}",
            )
            for i in range(2499)
        )

    path = "/api/v1/search/shelf"
    initial = (await owner.get(path, params={"include_manufacturers": True})).json()
    assert initial["total"] == sum(initial["manufacturer_counts"].values()) == 2500
    assert len((await owner.get(path, params={"page": 53})).json()["items"]) == 4
    ids: set[str] = set()
    for page in range(1, 12):
        data = (
            await owner.get(
                path,
                params={
                    "manufacturer": "North Wind",
                    "page": page,
                    "include_manufacturers": True,
                },
            )
        ).json()
        assert data["total"] == 500
        assert data["manufacturer_counts"] == initial["manufacturer_counts"]
        assert len(data["items"]) == (20 if page == 11 else 48)
        ids.update(item["id"] for item in data["items"])
    assert len(ids) == 500
    single = (
        await owner.get(path, params={"manufacturer": "North Wind", "q": "Model 0499"})
    ).json()
    assert single["total"] == 1 and single["items"][0]["id"] in ids
    ledger = (await owner.get(f"{path}/history")).json()
    assert len(ledger) == len({row["id"] for row in ledger}) == 2500
    assert (await other.get(f"{path}/history")).json() == []


@pytest.mark.integration
async def test_single_page_shelf_counts_match_full_grouping_in_one_select(
    r3b_catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, other, database, _, _ = r3b_catalogue_media_context
    headers, _, owner_id, _ = await _authenticate(r3b_catalogue_media_context)
    cid, _ = await _create_physical_item(owner, headers, name="No maker", catalogue_item_id=None)
    async with database.sessions.begin() as session:
        for i, maker in enumerate(("alpha", "Beta", "beta", "Гамма")):
            session.add(
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=UUID(cid),
                    name=f"Model {i}",
                    model_manufacturer=maker,
                )
            )

    calls = 0

    def count_query(*_args: object) -> None:
        nonlocal calls
        calls += 1

    engine = database.engine.sync_engine
    async with database.sessions.begin() as session:
        event.listen(engine, "before_cursor_execute", count_query)
        try:
            rows, total, counts = await query_shelf(
                session,
                owner_id,
                section="collection",
                locale="ru",
                page=1,
                page_size=5,
                q="",
                manufacturer="",
                sort="catalogue",
                include_manufacturers=True,
            )
        finally:
            event.remove(engine, "before_cursor_execute", count_query)
    assert calls == 1
    assert total == len(rows) == 5
    assert counts is not None and counts[""] == 1 and sorted(counts.values()) == [1, 1, 1, 2]

    path = "/api/v1/search/shelf"
    params = {"include_manufacturers": True, "page_size": 4}
    for page, size in ((1, 4), (2, 1), (3, 0)):
        result = (
            await owner.get(path, params={**params, "page": page}, headers={"x-oma-locale": "ru"})
        ).json()
        assert result["total"] == 5 and len(result["items"]) == size
        assert result["manufacturer_counts"] == counts
        assert result["manufacturers"] == [maker for maker in counts if maker]
    empty = (await other.get(path, params=params)).json()
    assert empty["total"] == 0 and empty["manufacturer_counts"] == {}
