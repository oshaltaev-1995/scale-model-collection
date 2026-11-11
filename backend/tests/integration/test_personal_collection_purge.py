"""Real PostgreSQL, exact-owner item purge with storage and cascade boundaries."""

from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_collections_items import _headers, _register_verify_login
from tests.integration.test_private_media import MemoryStorage, _upload_ready

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    BackgroundJob,
    CatalogueItem,
    CatalogueManufacturer,
    Collection,
    CollectionItem,
    CustomEvent,
    ExportJob,
    ImportJob,
    ImportRow,
    Media,
    MediaDerivative,
    PortableRestoreJob,
    ShareLink,
    User,
)
from scale_model_collection.personal_collection_purge import (
    PersonalPurgeManifest,
    PersonalPurgeRefused,
    apply_personal_purge,
    personal_purge_manifest,
    replay_manifest,
    replay_personal_purge,
)
from scale_model_collection.privacy_quarantine import (
    PrivacyQuarantineError,
    enter_privacy_quarantine,
)
from scale_model_collection.security import encrypt_job_payload, utcnow
from scale_model_collection.storage import StorageError

pytest_plugins = "tests.integration.test_private_media"


async def _setup(
    context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> tuple[UUID, UUID, str, dict[str, str]]:
    client, database, settings, _ = context
    headers = await _register_verify_login(
        client, database, settings, email="purge-owner@example.com"
    )
    async with database.sessions.begin() as session:
        owner = await session.scalar(select(User).where(User.email == "purge-owner@example.com"))
        assert owner is not None
        owner.is_owner_admin = True
        owner_id, collection_id = owner.id, owner.default_collection_id
    created = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=headers,
        json={"name": "Exact owner item"},
    )
    assert created.status_code == 201
    return owner_id, collection_id, created.json()["id"], headers


async def _manifest(database: Database, settings: Settings, user_id: UUID) -> PersonalPurgeManifest:
    async with database.sessions() as session:
        return await personal_purge_manifest(
            session, settings, owner_user_id=user_id, operation_id=uuid4()
        )


async def _apply(
    database: Database, storage: MemoryStorage, settings: Settings, manifest: PersonalPurgeManifest
) -> dict[str, object]:
    return await apply_personal_purge(
        database.sessions,
        storage,
        settings,
        manifest=manifest,
        confirmation=f"PURGE-PERSONAL-ITEMS:{manifest.owner_user_id}:{manifest.fingerprint()}",
        writes_stopped_at=utcnow() - timedelta(hours=1),
        operator="isolated-test",
    )


async def _create_audited_history(
    client: AsyncClient, item_id: str, headers: dict[str, str]
) -> dict[str, UUID]:
    unknown_date = {"precision": "unknown"}
    cases = (
        (
            "packaging_record",
            "packaging",
            {"presence": "present", "kind": "original", "condition": "normal"},
        ),
        ("valuation", "valuations", {"date": unknown_date, "amount": "10", "currency": "EUR"}),
        ("custom_event", "custom-events", {"event_type": "note", "date": unknown_date}),
        ("disposition", "disposition", {"kind": "gift", "date": unknown_date, "confirmed": True}),
    )
    ids = {}
    for resource_type, path, payload in cases:
        response = await client.post(
            f"/api/v1/items/{item_id}/{path}", headers=headers, json=payload
        )
        assert response.status_code == 201, response.text
        ids[resource_type] = UUID(response.json()["id"])
    return ids


async def _history_audits(
    database: Database, owner_id: UUID, resources: dict[str, UUID]
) -> set[tuple[str, UUID]]:
    async with database.sessions() as session:
        rows = await session.execute(
            select(AuditEvent.resource_type, AuditEvent.resource_id).where(
                AuditEvent.target_user_id == owner_id,
                AuditEvent.resource_id.in_(resources.values()),
            )
        )
        return {
            (kind, resource_id) for kind, resource_id in rows if resources.get(kind) == resource_id
        }


@pytest.mark.integration
async def test_purge_removes_exact_history_audits_and_repeat_preserves_new_history(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    owner_id, collection_id, item_id, headers = await _setup(media_context)
    old_resources = await _create_audited_history(client, item_id, headers)
    assert await _history_audits(database, owner_id, old_resources) == set(old_resources.items())

    client.cookies.clear()
    other_headers = await _register_verify_login(
        client, database, settings, email="history-other@example.com"
    )
    other_me = (await client.get("/api/v1/auth/me")).json()
    other_owner_id = UUID(other_me["id"])
    other_item = await client.post(
        f"/api/v1/collections/{other_me['default_collection_id']}/items",
        headers=other_headers,
        json={"name": "Other owner's history"},
    )
    assert other_item.status_code == 201
    other_resources = await _create_audited_history(client, other_item.json()["id"], other_headers)
    preserved = {
        "user": ("auth.login", owner_id, owner_id),
        "catalogue_item": ("catalogue_item.updated", old_resources["packaging_record"], owner_id),
        "r7_media_recovery_job": ("r7.media_review.approved", old_resources["valuation"], owner_id),
        "valuation": ("valuation.created", old_resources["valuation"], other_owner_id),
    }
    preserved_ids = {kind: uuid4() for kind in preserved}
    async with database.sessions.begin() as session:
        session.add_all(
            [
                AuditEvent(
                    id=preserved_ids[kind],
                    action=action,
                    resource_type=kind,
                    resource_id=resource_id,
                    target_user_id=target_id,
                )
                for kind, (action, resource_id, target_id) in preserved.items()
            ]
        )
    manifest = await _manifest(database, settings, owner_id)
    assert (await _apply(database, storage, settings, manifest))["status"] == "applied"
    assert await _history_audits(database, owner_id, old_resources) == set()

    client.cookies.clear()
    login_headers = await _headers(client)
    login = await client.post(
        "/api/v1/auth/login",
        headers=login_headers,
        json={"email": "purge-owner@example.com", "password": "a secure password for phase two"},
    )
    assert login.status_code == 200
    current_headers = await _headers(client)
    new_item = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=current_headers,
        json={"name": "New history after purge"},
    )
    assert new_item.status_code == 201
    new_resources = await _create_audited_history(client, new_item.json()["id"], current_headers)
    assert (await _apply(database, storage, settings, manifest))["status"] == "already_applied"
    assert await _history_audits(database, owner_id, new_resources) == set(new_resources.items())
    assert await _history_audits(database, other_owner_id, other_resources) == set(
        other_resources.items()
    )
    async with database.sessions() as session:
        assert await session.get(CollectionItem, UUID(new_item.json()["id"])) is not None
        assert await session.get(CollectionItem, UUID(other_item.json()["id"])) is not None
        for event_id in preserved_ids.values():
            assert await session.get(AuditEvent, event_id) is not None
        purge_journal = await session.get(AuditEvent, manifest.operation_id)
        assert purge_journal is not None
        assert purge_journal.action == "personal_collection.operator_purged"
        assert purge_journal.resource_type == "user"
        assert purge_journal.metadata_json["manifest_sha256"] == manifest.fingerprint()


@pytest.mark.integration
async def test_exact_purge_all_states_copies_jobs_photos_and_history_keeps_account_and_other_owner(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, storage = media_context
    owner_id, collection_id, item_id, headers = await _setup(media_context)
    media_id = await _upload_ready(client, database, settings, storage, headers, item_id, "qa.jpg")
    now = utcnow()
    import_id, export_id, restore_id, job_id = (uuid4() for _ in range(4))
    async with database.sessions.begin() as session:
        manufacturer_id = uuid4()
        catalogue_id = uuid4()
        session.add(
            CatalogueManufacturer(
                id=manufacturer_id,
                name="Global sentinel",
                normalized_name=f"purge sentinel {manufacturer_id}",
            )
        )
        await session.flush()
        session.add(
            CatalogueItem(
                id=catalogue_id,
                manufacturer_id=manufacturer_id,
                name="GLOBAL_CATALOGUE_SENTINEL",
                normalized_name=f"global sentinel {catalogue_id}",
            )
        )
        await session.flush()
        item = await session.get(CollectionItem, UUID(item_id))
        assert item is not None
        item.catalogue_item_id = catalogue_id
        # Deliberately seed additional historical states; upload above uses real handlers/bytes.
        session.add_all(
            [
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Duplicate",
                    holding_role="duplicate",
                ),
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Former",
                    lifecycle_status="sold",
                ),
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Archived",
                    lifecycle_status="sold",
                    archived_at=now,
                ),
                CollectionItem(
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Deleted",
                    deleted_at=now,
                    purge_after=now + timedelta(days=30),
                ),
                Acquisition(
                    owner_user_id=owner_id,
                    collection_item_id=UUID(item_id),
                    acquisition_type="purchase",
                    seller_name="PRIVATE_SELLER",
                ),
                CustomEvent(
                    owner_user_id=owner_id,
                    collection_item_id=UUID(item_id),
                    event_type="note",
                    occurred_precision="unknown",
                    notes="PRIVATE_HISTORY",
                ),
                ShareLink(
                    owner_user_id=owner_id,
                    collection_item_id=UUID(item_id),
                    token_hash=b"s" * 32,
                    token_hint="12345678",
                ),
                ImportJob(
                    id=import_id,
                    owner_user_id=owner_id,
                    target_collection_id=collection_id,
                    original_filename="private.xlsx",
                    source_storage_key=f"imports/{owner_id}/{import_id}/source.xlsx",
                    source_expires_at=now + timedelta(hours=1),
                    status="completed",
                ),
                ExportJob(
                    id=export_id,
                    owner_user_id=owner_id,
                    scope="all",
                    status="ready",
                    storage_key=f"exports/{owner_id}/{export_id}/collection-export.zip",
                ),
                PortableRestoreJob(
                    id=restore_id,
                    owner_user_id=owner_id,
                    original_filename="copy.zip",
                    source_storage_key=f"restores/{owner_id}/{restore_id}/source.zip",
                    source_expires_at=now + timedelta(hours=1),
                    status="completed",
                ),
                BackgroundJob(
                    id=job_id,
                    kind="apply_import",
                    idempotency_key=f"test:{job_id}",
                    payload_encrypted=encrypt_job_payload(
                        {"owner_user_id": str(owner_id), "import_id": str(import_id)},
                        job_id=str(job_id),
                        settings=settings,
                    ),
                    status="queued",
                    max_attempts=3,
                    run_after=now + timedelta(days=1),
                ),
                AuditEvent(
                    actor_user_id=owner_id,
                    target_user_id=owner_id,
                    action="item.updated",
                    resource_type="collection_item",
                    resource_id=UUID(item_id),
                    metadata_json={"private_test": "item history"},
                ),
            ]
        )
        await session.flush()
        session.add(
            ImportRow(
                import_job_id=import_id,
                owner_user_id=owner_id,
                mapping_revision=1,
                source_row_number=1,
                status="ready",
                source_json={"PRIVATE": "COPY"},
                normalized_json={"name": "Exact owner item"},
            )
        )
    # A different user's item and bytes must survive; this also leaves their live session valid.
    client.cookies.clear()
    other_headers = await _register_verify_login(
        client, database, settings, email="other@example.com"
    )
    other_collection = (await client.get("/api/v1/collections")).json()[0]["id"]
    other_item = await client.post(
        f"/api/v1/collections/{other_collection}/items",
        headers=other_headers,
        json={"name": "OTHER_OWNER_SENTINEL"},
    )
    assert other_item.status_code == 201
    other_media = await _upload_ready(
        client, database, settings, storage, other_headers, other_item.json()["id"], "other.jpg"
    )
    async with database.sessions() as session:
        catalogue_before = await session.scalar(select(func.count()).select_from(CatalogueItem))
    assert catalogue_before and catalogue_before > 0
    storage.objects["catalogue-sentinel/exact-global-object"] = b"global illustration bytes"
    manifest = await _manifest(database, settings, owner_id)
    assert manifest.counts["collection_items"] == 5
    assert manifest.counts["archived"] == manifest.counts["recently_deleted"] == 1
    for key in manifest.object_keys:
        storage.objects.setdefault(key, b"exact test copy")
    other_objects = {
        key: body for key, body in storage.objects.items() if key not in manifest.object_keys
    }
    result = await _apply(database, storage, settings, manifest)
    assert result["status"] == "applied"
    assert storage.objects == other_objects
    assert (await _apply(database, storage, settings, manifest))["status"] == "already_applied"
    async with database.sessions() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.is_owner_admin and owner.deleted_at is None
        assert owner.default_collection_id == collection_id
        assert await session.get(Collection, collection_id) is not None
        for model in (
            CollectionItem,
            Media,
            Acquisition,
            CustomEvent,
            ShareLink,
            ImportJob,
            ImportRow,
            ExportJob,
            PortableRestoreJob,
        ):
            assert not list(
                await session.scalars(select(model).where(model.owner_user_id == owner_id))
            )
        assert not list(
            await session.scalars(
                select(MediaDerivative).where(MediaDerivative.media_id == UUID(media_id))
            )
        )
        assert await session.get(Media, UUID(other_media)) is not None
        assert await session.get(BackgroundJob, job_id) is None
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItem))
            == catalogue_before
        )
        assert await session.get(AuditEvent, manifest.operation_id) is not None
        assert not list(
            await session.scalars(
                select(AuditEvent).where(
                    AuditEvent.resource_type == "collection_item",
                    AuditEvent.resource_id == UUID(item_id),
                )
            )
        )
    # Working account still authenticates normally, and an old successful retry cannot delete a new item.
    client.cookies.clear()
    login_headers = await _headers(client)
    logged_in = await client.post(
        "/api/v1/auth/login",
        headers=login_headers,
        json={"email": "purge-owner@example.com", "password": "a secure password for phase two"},
    )
    assert logged_in.status_code == 200
    current_headers = {**headers, "X-XSRF-TOKEN": client.cookies.get("XSRF-TOKEN", "")}
    fresh = await client.post(
        f"/api/v1/collections/{collection_id}/items",
        headers=current_headers,
        json={"name": "New after purge"},
    )
    assert fresh.status_code == 201
    await _apply(database, storage, settings, manifest)
    assert (await client.get(f"/api/v1/items/{fresh.json()['id']}")).status_code == 200


@pytest.mark.integration
async def test_stale_manifest_refuses_before_storage_or_deletion(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _, database, settings, storage = media_context
    owner_id, collection_id, _, _ = await _setup(media_context)
    manifest = await _manifest(database, settings, owner_id)
    async with database.sessions.begin() as session:
        session.add(
            CollectionItem(owner_user_id=owner_id, collection_id=collection_id, name="Late")
        )
    storage.objects["unrelated"] = b"preserve"
    with pytest.raises(PersonalPurgeRefused, match="stale"):
        await _apply(database, storage, settings, manifest)
    assert storage.objects == {"unrelated": b"preserve"}
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CollectionItem)) == 2


@pytest.mark.integration
async def test_storage_failure_rolls_back_database_and_same_manifest_retry_finishes(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, database, settings, storage = media_context
    owner_id, _, item_id, headers = await _setup(media_context)
    await _upload_ready(client, database, settings, storage, headers, item_id, "qa.jpg")
    manifest = await _manifest(database, settings, owner_id)
    delete = storage.delete

    async def fail(*, key: str) -> None:
        raise StorageError("synthetic storage failure")

    monkeypatch.setattr(storage, "delete", fail)
    with pytest.raises(StorageError):
        await _apply(database, storage, settings, manifest)
    async with database.sessions() as session:
        assert await session.get(CollectionItem, UUID(item_id)) is not None
        assert await session.get(AuditEvent, manifest.operation_id) is None
    monkeypatch.setattr(storage, "delete", delete)
    assert (await _apply(database, storage, settings, manifest))["status"] == "applied"


@pytest.mark.integration
async def test_confirmation_quiescence_and_running_job_guards_do_not_delete(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _, database, settings, storage = media_context
    owner_id, _, item_id, _ = await _setup(media_context)
    manifest = await _manifest(database, settings, owner_id)
    with pytest.raises(PersonalPurgeRefused, match="confirmation"):
        await apply_personal_purge(
            database.sessions,
            storage,
            settings,
            manifest=manifest,
            confirmation="wrong",
            writes_stopped_at=utcnow(),
            operator="test",
        )
    with pytest.raises(PersonalPurgeRefused, match="upload grants"):
        await apply_personal_purge(
            database.sessions,
            storage,
            settings,
            manifest=manifest,
            confirmation=f"PURGE-PERSONAL-ITEMS:{owner_id}:{manifest.fingerprint()}",
            writes_stopped_at=utcnow(),
            operator="test",
        )
    async with database.sessions.begin() as session:
        session.add(
            BackgroundJob(
                kind="unrelated",
                idempotency_key="running",
                status="running",
                max_attempts=3,
                run_after=utcnow(),
            )
        )
    with pytest.raises(PersonalPurgeRefused, match="running jobs"):
        await _apply(database, storage, settings, manifest)
    async with database.sessions() as session:
        assert await session.get(CollectionItem, UUID(item_id)) is not None


@pytest.mark.integration
async def test_non_admin_and_foreign_storage_key_refused(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _, database, settings, _ = media_context
    owner_id, _, item_id, _ = await _setup(media_context)
    async with database.sessions.begin() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        owner.is_owner_admin = False
    with pytest.raises(PersonalPurgeRefused, match="Owner Admin"):
        await _manifest(database, settings, owner_id)
    async with database.sessions.begin() as session:
        owner = await session.get(User, owner_id)
        assert owner is not None
        owner.is_owner_admin = True
        session.add(
            Media(
                owner_user_id=owner_id,
                collection_item_id=UUID(item_id),
                quarantine_storage_key=f"quarantine/{uuid4()}/{uuid4()}/upload",
                original_filename="x.jpg",
                declared_media_type="image/jpeg",
                upload_expires_at=utcnow() + timedelta(hours=1),
            )
        )
    with pytest.raises(PersonalPurgeRefused, match="namespaces"):
        await _manifest(database, settings, owner_id)


@pytest.mark.integration
async def test_replay_requires_quarantine_and_reerases_exact_restored_items_without_widening(
    media_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
    tmp_path: Path,
) -> None:
    client, database, settings, storage = media_context
    owner_id, collection_id, item_id, headers = await _setup(media_context)
    original = await _manifest(database, settings, owner_id)
    replay = replay_manifest(original)
    assert set(replay.model_dump()) == {
        "version",
        "operation_id",
        "owner_user_id",
        "item_ids",
        "object_keys",
    }
    await _apply(database, storage, settings, original)
    marker = tmp_path / "quarantine"
    settings = settings.model_copy(update={"privacy_quarantine_marker": str(marker)})
    arguments = {
        "replay": replay,
        "confirmation": f"REPLAY-PERSONAL-ITEMS:{owner_id}:{replay.fingerprint()}",
        "writes_stopped_at": utcnow() - timedelta(hours=1),
        "operator": "restore-test",
    }
    with pytest.raises(PrivacyQuarantineError):
        await replay_personal_purge(database.sessions, storage, settings, **arguments)
    enter_privacy_quarantine(marker, entered_at=utcnow())
    unexpected_id = uuid4()
    async with database.sessions.begin() as session:
        session.add_all(
            [
                CollectionItem(
                    id=UUID(item_id),
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Restored old content",
                ),
                CollectionItem(
                    id=unexpected_id,
                    owner_user_id=owner_id,
                    collection_id=collection_id,
                    name="Unrelated newer item",
                ),
            ]
        )
    with pytest.raises(PersonalPurgeRefused, match="other personal items"):
        await replay_personal_purge(database.sessions, storage, settings, **arguments)
    async with database.sessions.begin() as session:
        await session.delete(await session.get(CollectionItem, unexpected_id))
    restored_resources = await _create_audited_history(client, item_id, headers)
    assert await _history_audits(database, owner_id, restored_resources) == set(
        restored_resources.items()
    )
    assert (await replay_personal_purge(database.sessions, storage, settings, **arguments))[
        "status"
    ] == "applied"
    assert await _history_audits(database, owner_id, restored_resources) == set()
    async with database.sessions() as session:
        assert await session.get(CollectionItem, UUID(item_id)) is None
        assert await session.get(User, owner_id) is not None
