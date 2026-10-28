"""R2C.2 durable selective Catalogue publication integration coverage."""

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
    _ready_manual_item_publication,
    _submit,
)
from tests.integration.test_catalogue_media import (
    catalogue_media_context as _catalogue_media_context_fixture,  # noqa: F401
)
from tests.integration.test_private_media import MemoryStorage, NullEmail

from scale_model_collection.catalogue_batch_publication import execute_batch_publication
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueMediaBatchPublication,
    CatalogueMediaItemPublication,
    User,
)
from scale_model_collection.security import decrypt_job_payload
from scale_model_collection.storage import StorageError


async def _run_until_batch_terminal(
    client: AsyncClient,
    headers: dict[str, str],
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    batch_id: UUID,
) -> dict[str, object]:
    for _attempt in range(60):
        response = await client.get(
            f"/api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}",
            headers=headers,
        )
        assert response.status_code == 200, response.text
        document = response.json()
        if document["status"] in {"completed", "failed"}:
            return document
        # Reconstructing the in-process Worker proves durable handler re-entry only. It is not
        # evidence of an OS/container restart; the stopped-worker restart is exercised by the
        # isolated Compose acceptance run.
        worker = Worker(database.sessions, settings, NullEmail(), storage)
        assert await worker.run_once() is True
    raise AssertionError("batch publication did not reach a durable terminal state")


@pytest.mark.integration
async def test_selective_batch_is_owner_only_idempotent_and_reports_mixed_results(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    catalogue_media_context = _catalogue_media_context_fixture
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_catalogue_reviewer = True

    new_item_id, _new_media, _new_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C2 independently publishable",
        colour="navy",
    )
    existing_item_id, _existing_media, existing_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C2 already public",
        colour="olive",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{existing_item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": existing_preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    blocked_item_id = await _catalogue_item(database, "R2C2 blocked without image")

    preview = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(new_item_id), str(existing_item_id), str(blocked_item_id)]},
    )
    assert preview.status_code == 200, preview.text
    preview_items = preview.json()["items"]
    assert [item["effect"] for item in preview_items] == ["new", "unchanged", "withheld"]
    command = {
        "idempotency_key": str(uuid4()),
        "items": [
            {
                "item_id": item["item_id"],
                "expected_publication_fingerprint": item["readiness_fingerprint"],
            }
            for item in preview_items
        ],
    }

    reviewer_forbidden = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=reviewer_headers,
        json=command,
    )
    assert reviewer_forbidden.status_code == 403
    reviewer_cookies = dict(reviewer.cookies)
    reviewer.cookies.clear()
    guest_forbidden = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        json=command,
    )
    reviewer.cookies.update(reviewer_cookies)
    assert guest_forbidden.status_code in {401, 403}
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = False
    ordinary_forbidden = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=reviewer_headers,
        json=command,
    )
    assert ordinary_forbidden.status_code == 403
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = True

    created = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json=command,
    )
    assert created.status_code == 202, created.text
    batch_id = UUID(created.json()["id"])
    repeated = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json=command,
    )
    assert repeated.status_code == 202
    assert repeated.json()["id"] == str(batch_id)
    conflict = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json={
            **command,
            "items": [
                {**command["items"][0], "expected_publication_fingerprint": "0" * 64},
                *command["items"][1:],
            ],
        },
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "CATALOGUE_BATCH_IDEMPOTENCY_CONFLICT"

    async with database.sessions() as session:
        job = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.kind == "catalogue_media_batch_publication",
                BackgroundJob.idempotency_key == f"catalogue-media-batch-publication:{batch_id}",
            )
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
        assert payload == {"batch_id": str(batch_id)}

    terminal = await _run_until_batch_terminal(
        owner,
        owner_headers,
        database,
        settings,
        storage,
        batch_id,
    )
    assert terminal["status"] == "completed"
    assert {
        "success": terminal["success"],
        "skipped": terminal["skipped"],
        "blocked": terminal["blocked"],
        "stale": terminal["stale"],
        "failed": terminal["failed"],
    } == {"success": 1, "skipped": 1, "blocked": 1, "stale": 0, "failed": 0}
    results = {UUID(item["item_id"]): item for item in terminal["items"]}
    assert results[new_item_id]["result"] == "success"
    assert results[new_item_id]["verified"] is True
    assert results[existing_item_id]["result"] == "skipped"
    assert results[blocked_item_id]["result"] == "blocked"
    assert results[blocked_item_id]["blockers"]

    reviewer_cookies = dict(reviewer.cookies)
    reviewer.cookies.clear()
    guest_result = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}",
    )
    reviewer.cookies.update(reviewer_cookies)
    assert guest_result.status_code in {401, 403}
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = False
    ordinary_result = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}",
        headers=reviewer_headers,
    )
    assert ordinary_result.status_code == 403
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = True
    reviewer_result = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}",
        headers=reviewer_headers,
    )
    assert reviewer_result.status_code == 200
    assert reviewer_result.json()["items"] == terminal["items"]
    reviewer_history = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=reviewer_headers,
    )
    assert reviewer_history.status_code == 200
    assert reviewer_history.json()["items"][0]["id"] == str(batch_id)

    owner_cookies = dict(owner.cookies)
    owner.cookies.clear()
    public_detail = await owner.get(f"/api/v1/catalogue/items/{new_item_id}")
    owner.cookies.update(owner_cookies)
    assert public_detail.status_code == 200
    assert public_detail.json()["primary_image"] is not None
    assert "storage_key" not in str(public_detail.json())
    assert str(owner_id) not in str(public_detail.json())
    async with database.sessions() as session:
        event_counts = {
            item_id: int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMediaItemPublication)
                    .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                )
                or 0
            )
            for item_id in (new_item_id, existing_item_id, blocked_item_id)
        }
    assert event_counts == {new_item_id: 1, existing_item_id: 1, blocked_item_id: 0}


@pytest.mark.integration
async def test_batch_preview_reports_ten_selected_eight_ready_and_two_blocked(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    catalogue_media_context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    ready_ids: list[UUID] = []
    colours = ["red", "orange", "gold", "green", "navy", "blue", "purple", "maroon"]
    for index in range(8):
        item_id, _media, _preview = await _ready_manual_item_publication(
            owner,
            database,
            settings,
            storage,
            owner_headers,
            name=f"R2C2 readiness matrix {index + 1}",
            colour=colours[index],
        )
        ready_ids.append(item_id)
    blocked_ids = [
        await _catalogue_item(database, f"R2C2 blocked matrix {index + 1}") for index in range(2)
    ]

    preview = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(item_id) for item_id in [*ready_ids, *blocked_ids]]},
    )

    assert preview.status_code == 200, preview.text
    document = preview.json()
    assert {key: document[key] for key in ("total", "ready", "blocked")} == {
        "total": 10,
        "ready": 8,
        "blocked": 2,
    }
    assert [row["item_id"] for row in document["items"]] == [
        str(item_id) for item_id in [*ready_ids, *blocked_ids]
    ]
    assert all(row["ready"] for row in document["items"][:8])
    assert all(not row["ready"] and row["blockers"] for row in document["items"][8:])


@pytest.mark.integration
async def test_stale_batch_member_preserves_previous_public_image(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    catalogue_media_context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, original, first_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C2 safe stale replacement",
        colour="black",
    )
    first_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": first_preview["readiness_fingerprint"]},
    )
    assert first_publish.status_code == 200
    before_gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert before_gallery.status_code == 200
    assert len(before_gallery.json()["items"]) == 1

    replacement = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("white"),
    )
    await _approve_candidate(owner, owner_headers, replacement)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{replacement['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200
    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}",
        headers=owner_headers,
    )
    decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": detail.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200
    replacement_preview = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(item_id)]},
    )
    assert replacement_preview.status_code == 200
    assert replacement_preview.json()["items"][0]["effect"] == "replacement"
    command = {
        "idempotency_key": str(uuid4()),
        "items": [
            {
                "item_id": str(item_id),
                "expected_publication_fingerprint": replacement_preview.json()["items"][0][
                    "readiness_fingerprint"
                ],
            }
        ],
    }
    created = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json=command,
    )
    assert created.status_code == 202, created.text
    batch_id = UUID(created.json()["id"])

    # A concurrent Owner selection returns to A after authorization. This makes the exact
    # command stale while retaining the already published, independently valid image A.
    restored_selection = await owner.post(
        f"/api/v1/catalogue/review/media/{original['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert restored_selection.status_code == 200
    restored_detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}",
        headers=owner_headers,
    )
    restored_decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": restored_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": restored_detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert restored_decision.status_code == 200

    terminal = await _run_until_batch_terminal(
        owner,
        owner_headers,
        database,
        settings,
        storage,
        batch_id,
    )
    assert terminal["stale"] == 1
    assert terminal["items"][0]["result"] == "stale"
    after_gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert after_gallery.status_code == 200
    assert [row["id"] for row in after_gallery.json()["items"]] == [
        row["id"] for row in before_gallery.json()["items"]
    ]
    assert str(original["id"]) in str(after_gallery.json())
    assert str(replacement["id"]) not in str(after_gallery.json())
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMediaItemPublication)
                    .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                )
                or 0
            )
            == 1
        )
        batch = await session.get(CatalogueMediaBatchPublication, batch_id)
        assert batch is not None and batch.status == "completed"


@pytest.mark.integration
async def test_batch_resumes_public_verification_without_duplicate_publication(
    _catalogue_media_context_fixture: tuple[  # noqa: F811
        AsyncClient, AsyncClient, Database, Settings, MemoryStorage
    ],
) -> None:
    catalogue_media_context = _catalogue_media_context_fixture
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, _media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C2 resumable verification",
        colour="maroon",
    )
    later_item_id, _later_media, later_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C2 independent member after interruption",
        colour="gold",
    )
    created = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-publications",
        headers=owner_headers,
        json={
            "idempotency_key": str(uuid4()),
            "items": [
                {
                    "item_id": str(item_id),
                    "expected_publication_fingerprint": preview["readiness_fingerprint"],
                },
                {
                    "item_id": str(later_item_id),
                    "expected_publication_fingerprint": later_preview["readiness_fingerprint"],
                },
            ],
        },
    )
    assert created.status_code == 202, created.text
    batch_id = UUID(created.json()["id"])

    original_head = storage.head
    head_calls = 0

    async def fail_final_verification_once(*, key: str):  # type: ignore[no-untyped-def]
        nonlocal head_calls
        head_calls += 1
        if head_calls == 2:
            raise StorageError("simulated verification interruption")
        return await original_head(key=key)

    storage.head = fail_final_verification_once  # type: ignore[method-assign]
    with pytest.raises(StorageError, match="simulated verification interruption"):
        await execute_batch_publication(
            database.sessions,
            storage,
            settings,
            batch_id=batch_id,
        )
    storage.head = original_head  # type: ignore[method-assign]

    async with database.sessions() as session:
        publication_counts = {
            published_item_id: int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMediaItemPublication)
                    .where(CatalogueMediaItemPublication.catalogue_item_id == published_item_id)
                )
                or 0
            )
            for published_item_id in (item_id, later_item_id)
        }
    # The interrupted first item has a checkpoint awaiting verification, while the later
    # independent member still commits and verifies in the same worker pass.
    assert publication_counts == {item_id: 1, later_item_id: 1}

    assert (
        await execute_batch_publication(
            database.sessions,
            storage,
            settings,
            batch_id=batch_id,
        )
        == "catalogue-batch-complete"
    )
    completed = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}",
        headers=owner_headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["success"] == 2
    assert all(item["verified"] is True for item in completed.json()["items"])
    async with database.sessions() as session:
        assert {
            published_item_id: int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMediaItemPublication)
                    .where(CatalogueMediaItemPublication.catalogue_item_id == published_item_id)
                )
                or 0
            )
            for published_item_id in (item_id, later_item_id)
        } == {item_id: 1, later_item_id: 1}
