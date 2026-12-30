"""Catalogue logical removal keeps private records, shared media and history intact."""

from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.integration.test_catalogue_media import (
    _authenticate,
    _ready_manual_item_publication,
    catalogue_media_context,  # noqa: F401
)
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.integration.test_private_media import (
    MemoryStorage,
    NullEmail,
    _register_login,
    _upload_ready,
)
from tests.schema_head import EXPECTED_ALEMBIC_HEAD_OUTPUT

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    AuditEvent,
    CatalogueContentRevision,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    User,
)


@pytest.mark.integration
async def test_remove_published_model_retains_existing_links_shared_bytes_and_history(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],  # noqa: F811
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        reviewer_account = await session.get(User, reviewer_id)
        assert reviewer_account is not None
        reviewer_account.is_owner_admin = False

    old_id, old_media, _ = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Historical subject to remove",
        colour="orange",
    )
    other_id, other_media, _ = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Retained subject sharing the canonical derivative",
        colour="orange",
    )
    async with database.sessions.begin() as session:
        retained = await session.get(CatalogueMedia, UUID(str(other_media["id"])))
        canonical = await session.get(CatalogueMedia, UUID(str(old_media["id"])))
        assert retained is not None and canonical is not None
        assert retained.content_sha256 == canonical.content_sha256
        # Existing legacy catalogue rows can reference a canonical asset from another item.
        # This fixture uses the normal publication route to validate the shared graph.
        retained.duplicate_of_id = canonical.id

    for item_id in (old_id, other_id):
        publication_url = f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication"
        preview = await owner.get(publication_url)
        assert preview.status_code == 200 and preview.json()["ready"] is True
        published = await owner.post(
            f"{publication_url}/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": preview.json()["readiness_fingerprint"]},
        )
        assert published.status_code == 200, published.text

    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as guest,
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ordinary,
    ):
        retained_public_url = f"/api/v1/catalogue/items/{other_id}"
        removed_public_url = f"/api/v1/catalogue/items/{old_id}"
        for url in (retained_public_url, removed_public_url):
            response = await guest.get(url)
            assert response.status_code == 200
            assert response.json()["primary_image"]["media_id"] == old_media["id"]
        ordinary_headers = await _register_login(
            ordinary, database, settings, "catalogue-removal-collector@example.com"
        )
        collection_id = (await ordinary.get("/api/v1/collections")).json()[0]["id"]
        personal_collection_path = f"/api/v1/collections/{collection_id}/items"
        personal = await ordinary.post(
            personal_collection_path,
            headers=ordinary_headers,
            json={
                "name": "My historical physical model",
                "catalogue_item_id": str(old_id),
                "model_number": "Personal-A1",
                "description": "My exact physical item",
                "private_notes": "Keep the private notes",
            },
        )
        assert personal.status_code == 201, personal.text
        personal_id = personal.json()["id"]
        personal_path = f"/api/v1/items/{personal_id}"
        acquired = await ordinary.put(
            f"{personal_path}/acquisition",
            headers=ordinary_headers,
            json={
                "acquisition_type": "purchase",
                "seller_name": "Synthetic collector",
                "price": "10.2500",
                "currency": "EUR",
            },
        )
        assert acquired.status_code == 200, acquired.text
        worker = Worker(database.sessions, settings, NullEmail(), storage)
        for _ in range(20):
            if not await worker.run_once():
                break
        else:
            pytest.fail("Synthetic setup jobs did not settle")
        photo_ids = [
            await _upload_ready(
                ordinary, database, settings, storage, ordinary_headers, personal_id, filename
            )
            for filename in ("front.jpg", "rear.jpg")
        ]
        personal_before = (await ordinary.get(personal_path)).json()
        gallery_before = (await ordinary.get(f"{personal_path}/media")).json()
        storage_before = dict(storage.objects)
        authoring_path = f"/api/v1/catalogue/authoring/items/{old_id}"
        record = (await owner.get(authoring_path)).json()
        delete_payload = {"expected_lock_version": record["lock_version"]}
        for client, headers, status in (
            (guest, {"Origin": "http://testserver"}, 401),
            (ordinary, ordinary_headers, 403),
            (reviewer, reviewer_headers, 403),
        ):
            denied = await client.post(
                f"{authoring_path}/delete", headers=headers, json=delete_payload
            )
            assert denied.status_code == status, denied.text
        stale = await owner.post(
            f"{authoring_path}/delete",
            headers=owner_headers,
            json={"expected_lock_version": record["lock_version"] + 1},
        )
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "CATALOGUE_AUTHORING_VERSION_CONFLICT"
        removed = await owner.post(
            f"{authoring_path}/delete", headers=owner_headers, json=delete_payload
        )
        assert removed.status_code == 200, removed.text
        assert removed.json()["editorial_state"] == "deleted"
        assert removed.json()["deleted_at"] is not None
        assert removed.json()["id"] == record["id"]
        assert removed.json()["lock_version"] == record["lock_version"] + 1
        replay = await owner.post(
            f"{authoring_path}/delete", headers=owner_headers, json=delete_payload
        )
        assert replay.json() == removed.json()
        assert (await guest.get(removed_public_url)).status_code == 404
        assert (await guest.get(f"{removed_public_url}/provenance")).status_code == 404
        assert (
            await ordinary.get(f"/api/v1/catalogue/media/items/{old_id}/gallery")
        ).status_code == 404
        survivors = await guest.get("/api/v1/catalogue/items", params={"q": "Historical subject"})
        assert survivors.json()["total"] == 0
        retained_public = await guest.get(retained_public_url)
        assert retained_public.status_code == 200
        assert retained_public.json()["primary_image"]["media_id"] == old_media["id"]
        new_link = await ordinary.post(
            personal_collection_path,
            headers=ordinary_headers,
            json={"name": "Must not link removed model", "catalogue_item_id": str(old_id)},
        )
        assert new_link.status_code == 404
        new_item = await ordinary.post(
            personal_collection_path,
            headers=ordinary_headers,
            json={"name": "Historical subject to remove"},
        )
        assert new_item.status_code == 201, new_item.text
        new_item_id = new_item.json()["id"]
        denied_link = await ordinary.put(
            f"/api/v1/items/{new_item_id}/catalogue-link",
            headers=ordinary_headers,
            json={"catalogue_item_id": str(old_id)},
        )
        assert denied_link.status_code == 422
        suggestions = await ordinary.get(f"/api/v1/items/{new_item_id}/catalogue-suggestions")
        assert suggestions.status_code == 200
        assert all(
            suggestion["catalogue_item"]["id"] != str(old_id)
            for suggestion in suggestions.json()["suggestions"]
        )

        personal_after = (await ordinary.get(personal_path)).json()
        assert personal_before["catalogue_link_state"] is None
        assert personal_after["catalogue_link_state"] == "deleted"
        assert personal_after["catalogue_item_id"] == str(old_id)
        for key in (
            "id",
            "catalogue_item_id",
            "collection_id",
            "updated_at",
            "name",
            "model_number",
            "description",
            "private_notes",
            "primary_media_id",
            "personal_media_summary",
        ):
            assert personal_before[key] == personal_after[key], key
        assert personal_after["display_image"]["source"] == "personal"
        assert personal_after["display_image"]["media_id"] in photo_ids
        assert (await ordinary.get(f"{personal_path}/acquisition")).json() == acquired.json()
        gallery_after = (await ordinary.get(f"{personal_path}/media")).json()
        assert {row["id"] for row in gallery_before} == set(photo_ids)
        assert {row["id"] for row in gallery_after} == set(photo_ids)
        assert storage.objects == storage_before

    updated_version = removed.json()["lock_version"]
    for suffix in ("publish", "archive"):
        denied = await owner.post(
            f"{authoring_path}/{suffix}",
            headers=owner_headers,
            json={"expected_lock_version": updated_version},
        )
        assert (
            denied.status_code == 409
            and denied.json()["detail"]["code"] == "CATALOGUE_ITEM_DELETED"
        )
    denied_update = await owner.patch(
        authoring_path,
        headers=owner_headers,
        json={"expected_lock_version": updated_version, "display_name_en": "Wrong edit"},
    )
    assert denied_update.status_code == 409
    timeline_url = f"/api/v1/catalogue/review/items/{old_id}/timeline"
    review_url = f"/api/v1/catalogue/review/illustrations/items/{old_id}"
    # A legacy reviewer flag no longer grants access to the private history.
    for path in (timeline_url, review_url):
        denied = await reviewer.get(path)
        assert denied.status_code == 403
        assert denied.json()["detail"]["code"] == "CATALOGUE_REVIEW_FORBIDDEN"
    async with database.sessions.begin() as session:
        reviewer_account = await session.get(User, reviewer_id)
        assert reviewer_account is not None and not reviewer_account.is_owner_admin
        reviewer_account.is_site_admin = True
    timeline = await reviewer.get(timeline_url)
    assert timeline.status_code == 200, timeline.text
    assert timeline.json()["item"]["editorial_state"] == "deleted"
    assert [row["event_type"] for row in timeline.json()["items"]].count("record.deleted") == 1
    review = await reviewer.get(review_url)
    assert review.status_code == 200, review.text
    assert review.json()["editorial_state"] == "deleted"

    async with database.sessions() as session:
        old = await session.get(CatalogueItem, old_id)
        assert old is not None
        assert old.deleted_at is not None
        assert old.archived_at is None
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id.in_([old_id, other_id]))
            )
            == 2
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.resource_id == old_id,
                    AuditEvent.action == "catalogue.authoring.catalogueitem_deleted",
                    AuditEvent.actor_user_id == owner_id,
                )
            )
            == 1
        )
        revision = await session.scalar(
            select(CatalogueContentRevision).where(
                CatalogueContentRevision.scope_kind == "manufacturer",
                CatalogueContentRevision.scope_key == str(old.manufacturer_id),
                CatalogueContentRevision.status == "published",
            )
        )
        assert revision is not None and revision.item_count == 1


@pytest.mark.integration
async def test_logical_removal_migration_keeps_0077_facts_and_guards_downgrade() -> None:
    async with _migration_database() as database_url:
        initial = await _alembic(database_url, "upgrade", "20261108_0077")
        assert initial.returncode == 0, initial.stderr
        database = Database(database_url)
        try:
            async with database.engine.begin() as connection:
                manufacturer_id = await connection.scalar(
                    text(
                        "INSERT INTO catalogue_manufacturers (id, name, normalized_name) "
                        "VALUES (gen_random_uuid(), 'Migration maker', 'migration maker') RETURNING id"
                    )
                )
                item_id = await connection.scalar(
                    text(
                        "INSERT INTO catalogue_items (id, manufacturer_id, name, normalized_name, "
                        "editorial_state, lock_version) VALUES "
                        "(gen_random_uuid(), :maker, 'Retain this item', 'retain this item', "
                        "'archived', 3) RETURNING id"
                    ),
                    {"maker": manufacturer_id},
                )
            upgraded = await _alembic(database_url, "upgrade", "head")
            assert upgraded.returncode == 0, upgraded.stderr
            async with database.engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            "SELECT manufacturer_id, editorial_state, lock_version, deleted_at "
                            "FROM catalogue_items WHERE id = :id"
                        ),
                        {"id": item_id},
                    )
                ).one()
                assert row == (manufacturer_id, "archived", 3, None)
            # Before any logical removal, the additive schema can be downgraded and reapplied.
            clean_rollback = await _alembic(database_url, "downgrade", "20261108_0077")
            assert clean_rollback.returncode == 0, clean_rollback.stderr
            reapplied = await _alembic(database_url, "upgrade", "head")
            assert reapplied.returncode == 0, reapplied.stderr
            async with database.engine.begin() as connection:
                with pytest.raises(IntegrityError, match="ck_catalogue_items_deletion_shape"):
                    async with connection.begin_nested():
                        await connection.execute(
                            text(
                                "UPDATE catalogue_items SET editorial_state='deleted' WHERE id=:id"
                            ),
                            {"id": item_id},
                        )
                await connection.execute(
                    text(
                        "UPDATE catalogue_items SET editorial_state='deleted', deleted_at=now() "
                        "WHERE id=:id"
                    ),
                    {"id": item_id},
                )
            blocked = await _alembic(database_url, "downgrade", "20261108_0077")
            assert blocked.returncode != 0
            assert "cannot downgrade Catalogue logical removal" in blocked.stderr
            current = await _alembic(database_url, "current")
            assert current.stdout.strip() == EXPECTED_ALEMBIC_HEAD_OUTPUT
        finally:
            await database.dispose()
