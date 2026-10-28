"""R2D.1 duplicate-merge safety across the layered media publication model."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _catalogue_item,
    _jpeg,
    _submit,
)
from tests.integration.test_catalogue_media import (
    catalogue_media_context as _catalogue_media_context_fixture,  # noqa: F401
)
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.catalogue_merges import (
    CatalogueMergeError,
    build_merge_preview,
    execute_catalogue_merge,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaItemPublication,
    CatalogueMediaStatus,
)


async def _duplicate_item(database: Database, survivor_id: UUID) -> UUID:
    async with database.sessions.begin() as session:
        survivor = await session.get(CatalogueItem, survivor_id)
        assert survivor is not None
        duplicate = await CatalogueMutationService(session).create_item(
            manufacturer_id=survivor.manufacturer_id,
            series_id=survivor.series_id,
            scale_id=survivor.scale_id,
            name=survivor.name,
        )
        return duplicate.id


async def _prepare_existing_item(
    owner: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    owner_headers: dict[str, str],
    item_id: UUID,
    *,
    colour: str,
) -> tuple[dict[str, object], dict[str, object]]:
    media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg(colour),
    )
    await _approve_candidate(owner, owner_headers, media)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{media['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=owner_headers
    )
    assert detail.status_code == 200, detail.text
    decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": detail.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200, decision.text
    readiness = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert readiness.status_code == 200 and readiness.json()["ready"] is True
    return media, readiness.json()


async def _publish(
    owner: AsyncClient,
    owner_headers: dict[str, str],
    item_id: UUID,
    readiness: dict[str, object],
) -> None:
    response = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": readiness["readiness_fingerprint"]},
    )
    assert response.status_code == 200, response.text


async def _merge(
    database: Database,
    survivor_id: UUID,
    duplicate_id: UUID,
    owner_id: UUID,
) -> None:
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.executable is True
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="R2D.1 exact duplicate evidence",
            expected_preview_sha256=preview.preview_sha256,
        )


async def _expect_stale(
    database: Database,
    survivor_id: UUID,
    duplicate_id: UUID,
    owner_id: UUID,
    fingerprint: bytes,
) -> None:
    async with database.sessions.begin() as session:
        with pytest.raises(CatalogueMergeError, match="CATALOGUE_MERGE_PREVIEW_STALE"):
            await execute_catalogue_merge(
                session,
                survivor_item_id=survivor_id,
                duplicate_item_id=duplicate_id,
                reviewer_user_id=owner_id,
                reason="Stale publication state must fail closed",
                expected_preview_sha256=fingerprint,
            )


@pytest.mark.integration
@pytest.mark.parametrize(
    ("publish_survivor", "publish_duplicate"),
    [(False, True), (True, False), (True, True)],
)
async def test_merge_never_transfers_duplicate_publication_and_preserves_survivor_projection(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
    publish_survivor: bool,
    publish_duplicate: bool,
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D publication identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    survivor_media, survivor_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        survivor_id,
        colour="navy",
    )
    duplicate_media, duplicate_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        duplicate_id,
        colour="orange",
    )
    if publish_survivor:
        await _publish(owner, owner_headers, survivor_id, survivor_readiness)
    if publish_duplicate:
        await _publish(owner, owner_headers, duplicate_id, duplicate_readiness)

    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.media["duplicate_public_image_outcome"] == (
            "not_transferred" if publish_duplicate else "none"
        )
        assert preview.media["survivor_public_image_outcome"] == (
            "preserved" if publish_survivor else "remains_unpublished"
        )
        assert preview.media["moved_media_requires_new_selection"] is True
        history_ids = {
            row.id
            for row in await session.scalars(
                select(CatalogueMediaItemPublication).where(
                    CatalogueMediaItemPublication.catalogue_item_id.in_([survivor_id, duplicate_id])
                )
            )
        }
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="R2D.1 publication transfer prohibition",
            expected_preview_sha256=preview.preview_sha256,
        )

    async with database.sessions() as session:
        public = await approved_primary_rows(session, [survivor_id], derivative_kind="detail")
        if publish_survivor:
            assert public[survivor_id][0].id == UUID(str(survivor_media["id"]))
        else:
            assert public == {}
        moved = await session.get(CatalogueMedia, UUID(str(duplicate_media["id"])))
        assert moved is not None and moved.catalogue_item_id == survivor_id
        assert moved.original_target_catalogue_item_id == duplicate_id
        assert {
            row.id
            for row in await session.scalars(
                select(CatalogueMediaItemPublication).where(
                    CatalogueMediaItemPublication.catalogue_item_id.in_([survivor_id, duplicate_id])
                )
            )
        } == history_ids
        duplicate_selection_items = set(
            await session.scalars(
                select(CatalogueItemMediaSelection.catalogue_item_id).where(
                    CatalogueItemMediaSelection.catalogue_media_id
                    == UUID(str(duplicate_media["id"]))
                )
            )
        )
        duplicate_decision_items = set(
            await session.scalars(
                select(CatalogueItemMediaDecision.catalogue_item_id).where(
                    CatalogueItemMediaDecision.catalogue_media_id
                    == UUID(str(duplicate_media["id"]))
                )
            )
        )
        assert duplicate_selection_items == {duplicate_id}
        assert duplicate_decision_items == {duplicate_id}

    public_detail = await owner.get(f"/api/v1/catalogue/items/{survivor_id}")
    assert public_detail.status_code == 200, public_detail.text
    if publish_survivor:
        assert public_detail.json()["primary_image"]["media_id"] == str(survivor_media["id"])
    else:
        assert public_detail.json()["primary_image"] is None


@pytest.mark.integration
async def test_matching_media_checksums_are_consolidated_without_transferring_publication(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D checksum identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    survivor_media, survivor_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        survivor_id,
        colour="red",
    )
    duplicate_media, duplicate_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        duplicate_id,
        colour="red",
    )
    await _publish(owner, owner_headers, survivor_id, survivor_readiness)
    await _publish(owner, owner_headers, duplicate_id, duplicate_readiness)

    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.actions["consolidate_catalogue_media_exact_duplicates"] == 1
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="R2D.1 exact checksum collision evidence",
            expected_preview_sha256=preview.preview_sha256,
        )

    async with database.sessions() as session:
        survivor_row = await session.get(CatalogueMedia, UUID(str(survivor_media["id"])))
        duplicate_row = await session.get(CatalogueMedia, UUID(str(duplicate_media["id"])))
        assert (
            survivor_row is not None
            and survivor_row.processing_status == CatalogueMediaStatus.APPROVED
        )
        assert duplicate_row is not None
        assert duplicate_row.processing_status == CatalogueMediaStatus.DUPLICATE
        assert duplicate_row.duplicate_of_id == survivor_row.id
        assert set(
            await session.scalars(
                select(CatalogueMediaItemPublication.catalogue_item_id).where(
                    CatalogueMediaItemPublication.catalogue_media_id.in_(
                        [survivor_row.id, duplicate_row.id]
                    )
                )
            )
        ) == {survivor_id, duplicate_id}
    public_detail = await owner.get(f"/api/v1/catalogue/items/{survivor_id}")
    assert public_detail.status_code == 200
    assert public_detail.json()["primary_image"]["media_id"] == str(survivor_media["id"])


@pytest.mark.integration
async def test_selection_suitability_publication_and_revocation_each_stale_merge_preview(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D mutable publication identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        duplicate_id,
        _jpeg("purple"),
    )
    await _approve_candidate(owner, owner_headers, media)

    async with database.sessions() as session:
        selection_preview = await build_merge_preview(
            session, survivor_item_id=survivor_id, duplicate_item_id=duplicate_id
        )
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{media['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200
    await _expect_stale(
        database, survivor_id, duplicate_id, owner_id, selection_preview.preview_sha256
    )

    async with database.sessions() as session:
        decision_preview = await build_merge_preview(
            session, survivor_item_id=survivor_id, duplicate_item_id=duplicate_id
        )
    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{duplicate_id}", headers=owner_headers
    )
    decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{duplicate_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": detail.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200
    await _expect_stale(
        database, survivor_id, duplicate_id, owner_id, decision_preview.preview_sha256
    )

    async with database.sessions() as session:
        publication_preview = await build_merge_preview(
            session, survivor_item_id=survivor_id, duplicate_item_id=duplicate_id
        )
    readiness = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{duplicate_id}/publication",
        headers=owner_headers,
    )
    await _publish(owner, owner_headers, duplicate_id, readiness.json())
    await _expect_stale(
        database, survivor_id, duplicate_id, owner_id, publication_preview.preview_sha256
    )

    async with database.sessions() as session:
        revocation_preview = await build_merge_preview(
            session, survivor_item_id=survivor_id, duplicate_item_id=duplicate_id
        )
    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{duplicate_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "R2D.1 revocation staleness proof"},
    )
    assert revoked.status_code == 200
    await _expect_stale(
        database, survivor_id, duplicate_id, owner_id, revocation_preview.preview_sha256
    )


@pytest.mark.integration
async def test_merge_blocks_active_quick_publish_and_active_batch_authorization(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(context)

    quick_survivor = await _catalogue_item(database, "R2D active quick identity")
    quick_duplicate = await _duplicate_item(database, quick_survivor)
    quick_request_id = uuid4()
    quick = await owner.post(
        f"/api/v1/catalogue/media/items/{quick_duplicate}/quick-publish-intents",
        headers=owner_headers,
        json={
            "upload": {
                "filename": "pending-quick.jpg",
                "media_type": "image/jpeg",
                "view_type": "front",
                "content_kind": "photograph",
                "prototype_granularity": None,
                "client_request_id": str(quick_request_id),
            },
            "declaration": {"rights_basis": "own_work", "rights_confirmed": True},
            "expected_item_lock_version": 1,
            "authorize_record_publication": False,
            "idempotency_key": str(quick_request_id),
        },
    )
    assert quick.status_code == 201, quick.text
    async with database.sessions() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=quick_survivor,
            duplicate_item_id=quick_duplicate,
        )
        assert preview.executable is False
        assert "active_quick_publish" in {value["code"] for value in preview.conflicts}

    batch_survivor = await _catalogue_item(database, "R2D active batch identity")
    batch_duplicate = await _duplicate_item(database, batch_survivor)
    _media, readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        batch_duplicate,
        colour="green",
    )
    created = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json={
            "idempotency_key": str(uuid4()),
            "items": [
                {
                    "item_id": str(batch_duplicate),
                    "expected_publication_fingerprint": readiness["readiness_fingerprint"],
                }
            ],
        },
    )
    assert created.status_code == 202, created.text
    async with database.sessions() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=batch_survivor,
            duplicate_item_id=batch_duplicate,
        )
        assert preview.executable is False
        assert "active_batch_publication" in {value["code"] for value in preview.conflicts}
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaBatchPublication))
            == 1
        )


@pytest.mark.integration
async def test_survivor_fact_change_stales_preview_without_partial_merge(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    _owner, _reviewer, database, _settings, _storage = context
    _owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D survivor fact identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    async with database.sessions() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
    async with database.sessions.begin() as session:
        survivor = await session.get(CatalogueItem, survivor_id)
        assert survivor is not None
        survivor.colour_name = "Changed after Owner preview"
        survivor.lock_version += 1

    await _expect_stale(database, survivor_id, duplicate_id, owner_id, preview.preview_sha256)
    async with database.sessions() as session:
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert duplicate is not None and duplicate.merged_into_id is None


@pytest.mark.integration
async def test_merged_tombstone_cannot_enter_a_new_batch_publication(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, _settings, _storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D merge-first lock identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    await _merge(database, survivor_id, duplicate_id, owner_id)

    response = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json={
            "idempotency_key": str(uuid4()),
            "items": [
                {
                    "item_id": str(duplicate_id),
                    "expected_publication_fingerprint": "00" * 32,
                }
            ],
        },
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "CATALOGUE_ITEM_NOT_FOUND"
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaBatchPublication))
            == 0
        )


@pytest.mark.integration
async def test_staged_survivor_replacement_and_item_fact_mutation_fail_closed(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    survivor_id = await _catalogue_item(database, "R2D staged replacement identity")
    duplicate_id = await _duplicate_item(database, survivor_id)
    original, readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        survivor_id,
        colour="black",
    )
    await _publish(owner, owner_headers, survivor_id, readiness)
    replacement, _replacement_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        survivor_id,
        colour="white",
    )
    async with database.sessions() as session:
        staged = await approved_primary_rows(session, [survivor_id], derivative_kind="detail")
        assert staged[survivor_id][0].id == UUID(str(original["id"]))
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
    async with database.sessions.begin() as session:
        duplicate = await session.get(CatalogueItem, duplicate_id)
        assert duplicate is not None
        duplicate.colour_name = "facts changed after preview"
        duplicate.lock_version += 1
    await _expect_stale(database, survivor_id, duplicate_id, owner_id, preview.preview_sha256)

    await _merge(database, survivor_id, duplicate_id, owner_id)
    async with database.sessions() as session:
        after = await approved_primary_rows(session, [survivor_id], derivative_kind="detail")
        assert after[survivor_id][0].id == UUID(str(original["id"]))
        assert after[survivor_id][0].id != UUID(str(replacement["id"]))
        assert (
            await session.scalar(
                select(func.count()).select_from(CatalogueMediaCohortPublicationItem)
            )
            == 0
        )


@pytest.mark.integration
async def test_historical_cohort_overlap_retains_original_memberships_without_transfer(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(context)
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("R2D cohort maker")
        series = await mutation.resolve_or_create_series(manufacturer.id, "R2D cohort series")
        survivor = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=series.id,
            name="R2D cohort duplicate",
        )
        duplicate = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=series.id,
            name="R2D cohort duplicate",
        )
        survivor_id = survivor.id
        duplicate_id = duplicate.id
        series_id = series.id

    survivor_media, _survivor_readiness = await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        survivor_id,
        colour="red",
    )
    await _prepare_existing_item(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        duplicate_id,
        colour="blue",
    )
    cohort = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}",
        headers=owner_headers,
    )
    assert cohort.status_code == 200 and cohort.json()["ready"] is True
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort.json()["readiness_fingerprint"]},
    )
    assert published.status_code == 200 and published.json()["published"] is True

    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.affected["cohort_publication_memberships"] == 2
        assert preview.media["survivor_public_image_outcome"] == "preserved"
        assert preview.media["duplicate_public_image_outcome"] == "not_transferred"
        membership_ids = set(
            await session.scalars(select(CatalogueMediaCohortPublicationItem.catalogue_item_id))
        )
        assert membership_ids == {survivor_id, duplicate_id}
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="R2D.1 cohort overlap preserves immutable history",
            expected_preview_sha256=preview.preview_sha256,
        )

    async with database.sessions() as session:
        assert set(
            await session.scalars(select(CatalogueMediaCohortPublicationItem.catalogue_item_id))
        ) == {survivor_id, duplicate_id}
        public = await approved_primary_rows(session, [survivor_id], derivative_kind="detail")
        assert public[survivor_id][0].id == UUID(str(survivor_media["id"]))
