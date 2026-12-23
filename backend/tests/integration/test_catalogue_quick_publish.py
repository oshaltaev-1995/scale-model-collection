"""R2B.2C durable Owner Quick Publish security and recovery regressions."""

from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue_media import (
    ORIGIN,
    _approve_candidate,
    _authenticate,
    _catalogue_item,
    _jpeg,
    _submit,
)
from tests.integration.test_private_media import MemoryStorage, NullEmail, _register_login

from scale_model_collection.catalogue_quick_publish import execute_quick_publish
from scale_model_collection.factory import create_app
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaQuickPublishStep,
    User,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import StorageError

pytest_plugins = ["tests.integration.test_catalogue_media"]
pytestmark = pytest.mark.integration


class FailPublicReadOnceStorage(MemoryStorage):
    """Share the processed objects but fail one public derivative verification."""

    def __init__(self, source: MemoryStorage) -> None:
        super().__init__()
        self.objects = source.objects
        self.upload_keys = source.upload_keys
        self.failed = False

    async def create_read_grant(self, *, key: str, expires_seconds: int):  # type: ignore[no-untyped-def]
        if not self.failed and "/derivatives/" in key:
            self.failed = True
            raise StorageError("simulated temporary public derivative outage")
        return await super().create_read_grant(key=key, expires_seconds=expires_seconds)


def _quick_payload(
    *,
    lock_version: int,
    request_id: UUID,
    authorize_record_publication: bool = False,
    filename: str = "owner-checked.jpg",
) -> dict[str, object]:
    return {
        "upload": {
            "filename": filename,
            "media_type": "image/jpeg",
            "view_type": "front",
            "content_kind": "photograph",
            "prototype_granularity": None,
            "client_request_id": str(request_id),
        },
        "declaration": {"rights_basis": "own_work", "rights_confirmed": True},
        "expected_item_lock_version": lock_version,
        "authorize_record_publication": authorize_record_publication,
        "idempotency_key": str(request_id),
    }


async def _authorize_upload(
    client: AsyncClient,
    item_id: UUID,
    headers: dict[str, str],
    *,
    lock_version: int = 1,
    authorize_record_publication: bool = False,
    request_id: UUID | None = None,
    filename: str = "owner-checked.jpg",
) -> dict[str, object]:
    response = await client.post(
        f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
        headers=headers,
        json=_quick_payload(
            lock_version=lock_version,
            request_id=request_id or uuid4(),
            authorize_record_publication=authorize_record_publication,
            filename=filename,
        ),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _finalize_quick(
    client: AsyncClient,
    storage: object,
    headers: dict[str, str],
    authorized: dict[str, object],
    *,
    body: bytes,
) -> tuple[UUID, UUID]:
    submission = authorized["submission"]
    upload = authorized["upload"]
    intent = authorized["intent"]
    assert isinstance(submission, dict) and isinstance(upload, dict) and isinstance(intent, dict)
    key = upload["fields"]["key"]
    storage.objects[key] = body  # type: ignore[attr-defined]
    finalized = await client.post(
        f"/api/v1/catalogue/media/{submission['id']}/finalize",
        headers=headers,
        json={"rights_basis": "own_work", "rights_confirmed": True},
    )
    assert finalized.status_code == 200, finalized.text
    assert finalized.json()["status"] == "quarantined"
    return UUID(str(intent["id"])), UUID(str(submission["id"]))


async def _run_one_worker(database: object, settings: object, storage: object) -> None:
    worker = Worker(database.sessions, settings, NullEmail(), storage)  # type: ignore[attr-defined,arg-type]
    # A follow-up job can have a run_after slightly ahead of the DB clock.
    for _ in range(100):
        if await worker.run_once():
            return
        await asyncio.sleep(0.05)
    pytest.fail("No runnable worker job within five seconds")


async def _run_until_intent_status(
    database: object,
    settings: object,
    storage: object,
    intent_id: UUID,
    expected: set[str],
    *,
    maximum_jobs: int = 24,
) -> str:
    """Run fresh worker processes until this intent reaches the requested boundary.

    Authentication setup also leaves durable notification jobs behind. Waiting on the
    intent instead of assuming a global queue order both models process restarts and
    keeps this regression independent of unrelated background work.
    """

    for _attempt in range(maximum_jobs + 1):
        async with database.sessions() as session:  # type: ignore[attr-defined]
            current = await session.scalar(
                select(CatalogueMediaQuickPublishIntent.status).where(
                    CatalogueMediaQuickPublishIntent.id == intent_id
                )
            )
        assert current is not None
        if current in expected:
            return current
        await _run_one_worker(database, settings, storage)
    raise AssertionError(f"quick-publish intent {intent_id} did not reach {sorted(expected)}")


@pytest.mark.parametrize("as_owner", [True, False], ids=["owner", "site-admin"])
async def test_standard_candidate_stays_deferred_but_quick_publish_completes_durably(
    catalogue_media_context: object,
    as_owner: bool,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    if not as_owner:
        async with database.sessions.begin() as session:
            admin = await session.get(User, owner_id)
            assert admin is not None
            admin.is_owner_admin = False
            admin.is_site_admin = True
    standard_item_id = await _catalogue_item(database, "Deferred candidate")
    standard = await _submit(
        client,
        database,
        settings,
        storage,
        owner_headers,
        standard_item_id,
        _jpeg("navy"),
    )
    assert standard["status"] == "pending_review"
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(CatalogueMediaQuickPublishIntent.id).where(
                    CatalogueMediaQuickPublishIntent.catalogue_media_id == UUID(str(standard["id"]))
                )
            )
            is None
        )
        assert (
            await session.scalar(
                select(CatalogueItemMediaDecision.id).where(
                    CatalogueItemMediaDecision.catalogue_item_id == standard_item_id
                )
            )
            is None
        )

    item_id = await _catalogue_item(database, "Quick published model")
    request_id = uuid4()
    authorized = await _authorize_upload(client, item_id, owner_headers, request_id=request_id)
    repeated = await client.post(
        f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
        headers=owner_headers,
        json=_quick_payload(lock_version=1, request_id=request_id),
    )
    assert repeated.status_code == 201
    assert repeated.json()["intent"]["id"] == authorized["intent"]["id"]
    assert repeated.json()["submission"]["id"] == authorized["submission"]["id"]
    intent_id, media_id = await _finalize_quick(
        client, storage, owner_headers, authorized, body=_jpeg("#c66a4a")
    )

    # Fresh worker instances advance the durable intent, proving browser/worker-process
    # continuity without relying on unrelated queue ordering.
    await _run_until_intent_status(database, settings, storage, intent_id, {"published"})

    status_response = await client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{intent_id}",
        headers=owner_headers,
    )
    assert status_response.status_code == 200
    intent = status_response.json()
    assert intent["status"] == "published"
    assert intent["current_step"] == "completed"
    assert [step["step_name"] for step in intent["steps"]] == [
        "processing",
        "technical_approval",
        "selection",
        "suitability",
        "record_publication",
        "image_publication",
        "public_verification",
    ]
    public = await client.get(f"/api/v1/catalogue/items/{item_id}")
    assert public.status_code == 200
    assert public.json()["primary_image"]["media_id"] == str(media_id)
    async with database.sessions() as session:
        media = await session.get(CatalogueMedia, media_id)
        assert media is not None
        assert media.processing_status == "approved"
        selection = await session.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id == item_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
        decision = await session.scalar(
            select(CatalogueItemMediaDecision).where(
                CatalogueItemMediaDecision.catalogue_item_id == item_id,
                CatalogueItemMediaDecision.superseded_at.is_(None),
            )
        )
        publication = await session.scalar(
            select(CatalogueMediaItemPublication)
            .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
            .order_by(CatalogueMediaItemPublication.event_number.desc())
        )
        assert selection is not None and selection.catalogue_media_id == media_id
        assert decision is not None and decision.decision == "suitable"
        assert decision.decision_source == "owner"
        assert publication is not None and publication.catalogue_media_id == media_id
        assert publication.actor_user_id == owner_id

    # A replay after completion does not append duplicate domain events.
    assert (
        await execute_quick_publish(
            database.sessions,
            storage,
            settings,
            intent_id=intent_id,
        )
        == "catalogue-quick-publish-complete"
    )
    async with database.sessions() as session:
        assert (
            len(
                list(
                    await session.scalars(
                        select(CatalogueMediaItemPublication).where(
                            CatalogueMediaItemPublication.catalogue_item_id == item_id
                        )
                    )
                )
            )
            == 1
        )


async def test_quick_publish_double_submit_converges_on_one_durable_intent(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, _settings, _storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Concurrent double submit")
    request_id = uuid4()
    payload = _quick_payload(lock_version=1, request_id=request_id)
    first, second = await asyncio.gather(
        client.post(
            f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
            headers=owner_headers,
            json=payload,
        ),
        client.post(
            f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
            headers=owner_headers,
            json=payload,
        ),
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["intent"]["id"] == second.json()["intent"]["id"]
    assert first.json()["submission"]["id"] == second.json()["submission"]["id"]
    async with database.sessions() as session:
        intents = list(
            await session.scalars(
                select(CatalogueMediaQuickPublishIntent).where(
                    CatalogueMediaQuickPublishIntent.catalogue_item_id == item_id
                )
            )
        )
        media = list(
            await session.scalars(
                select(CatalogueMedia).where(CatalogueMedia.catalogue_item_id == item_id)
            )
        )
        assert len(intents) == len(media) == 1


async def test_quick_publish_draft_requires_exact_record_authority_and_stales_on_edit(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    draft_id = await _catalogue_item(database, "Quick draft")
    async with database.sessions.begin() as session:
        draft = await session.get(CatalogueItem, draft_id)
        assert draft is not None
        draft.editorial_state = "draft"
        draft.published_at = None

    denied = await client.post(
        f"/api/v1/catalogue/media/items/{draft_id}/quick-publish-intents",
        headers=owner_headers,
        json=_quick_payload(lock_version=1, request_id=uuid4()),
    )
    assert denied.status_code == 409
    assert (
        denied.json()["detail"]["code"] == "CATALOGUE_QUICK_PUBLISH_RECORD_AUTHORIZATION_REQUIRED"
    )

    authorized = await _authorize_upload(
        client,
        draft_id,
        owner_headers,
        authorize_record_publication=True,
        filename="draft.jpg",
    )
    intent_id, media_id = await _finalize_quick(
        client, storage, owner_headers, authorized, body=_jpeg("green")
    )
    await _run_until_intent_status(database, settings, storage, intent_id, {"published"})
    async with database.sessions() as session:
        draft = await session.get(CatalogueItem, draft_id)
        assert draft is not None and draft.editorial_state == "published"
        assert draft.lock_version == 2
    public = await client.get(f"/api/v1/catalogue/items/{draft_id}")
    assert public.status_code == 200
    assert public.json()["primary_image"]["media_id"] == str(media_id)

    stale_item_id = await _catalogue_item(database, "Changed during processing")
    stale_authorized = await _authorize_upload(
        client, stale_item_id, owner_headers, filename="stale.jpg"
    )
    stale_intent_id, _stale_media_id = await _finalize_quick(
        client, storage, owner_headers, stale_authorized, body=_jpeg("purple")
    )
    await _run_until_intent_status(database, settings, storage, stale_intent_id, {"advancing"})
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, stale_item_id)
        assert item is not None
        item.name = "Changed after authorization"
        item.normalized_name = "changed after authorization"
        item.lock_version += 1
    await _run_until_intent_status(database, settings, storage, stale_intent_id, {"stale"})
    status_response = await client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{stale_intent_id}",
        headers=owner_headers,
    )
    assert status_response.json()["status"] == "stale"
    assert status_response.json()["error_code"] == "CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED"
    assert (await client.get(f"/api/v1/catalogue/items/{stale_item_id}")).json()[
        "primary_image"
    ] is None


async def test_quick_publish_safe_replacement_keeps_old_projection_until_cutover(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Safe replacement")
    first = await _authorize_upload(client, item_id, owner_headers, filename="a.jpg")
    _first_intent_id, first_media_id = await _finalize_quick(
        client, storage, owner_headers, first, body=_jpeg("red")
    )
    await _run_until_intent_status(database, settings, storage, _first_intent_id, {"published"})
    assert (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"][
        "media_id"
    ] == str(first_media_id)

    second = await _authorize_upload(client, item_id, owner_headers, filename="b.jpg")
    second_intent_id, second_media_id = await _finalize_quick(
        client, storage, owner_headers, second, body=_jpeg("blue")
    )
    await _run_until_intent_status(database, settings, storage, second_intent_id, {"advancing"})
    # Processing has completed, but the separate orchestration job has not cut over.
    before_cutover = await client.get(f"/api/v1/catalogue/items/{item_id}")
    assert before_cutover.json()["primary_image"]["media_id"] == str(first_media_id)
    await _run_until_intent_status(database, settings, storage, second_intent_id, {"published"})
    after_cutover = await client.get(f"/api/v1/catalogue/items/{item_id}")
    assert after_cutover.json()["primary_image"]["media_id"] == str(second_media_id)
    async with database.sessions() as session:
        publications = list(
            await session.scalars(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                .order_by(CatalogueMediaItemPublication.event_number)
            )
        )
        assert [row.catalogue_media_id for row in publications] == [
            first_media_id,
            second_media_id,
        ]
        assert (
            len(
                list(
                    await session.scalars(
                        select(CatalogueMediaQuickPublishStep).where(
                            CatalogueMediaQuickPublishStep.intent_id == second_intent_id
                        )
                    )
                )
            )
            == 7
        )


async def test_quick_publish_role_rights_and_malformed_file_fail_closed(
    catalogue_media_context: object,
) -> None:
    owner_client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Role protected")
    app = create_app(settings=settings, database=database, storage=storage)
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer_client,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as ordinary_client,
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as guest_client,
    ):
        reviewer_headers = await _register_login(
            reviewer_client, database, settings, "quick-reviewer@example.com"
        )
        ordinary_headers = await _register_login(
            ordinary_client, database, settings, "quick-ordinary@example.com"
        )
        async with database.sessions.begin() as session:
            reviewer = await session.scalar(
                select(User).where(User.email == "quick-reviewer@example.com")
            )
            assert reviewer is not None
            reviewer.is_catalogue_reviewer = True
        request_body = _quick_payload(lock_version=1, request_id=uuid4())
        for client, headers, expected in (
            (reviewer_client, reviewer_headers, 403),
            (ordinary_client, ordinary_headers, 403),
            (guest_client, {}, 401),
        ):
            response = await client.post(
                f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
                headers=headers,
                json=request_body,
            )
            assert response.status_code == expected

    invalid_rights = _quick_payload(lock_version=1, request_id=uuid4())
    invalid_rights["declaration"] = {
        "rights_basis": "licensed",
        "rights_confirmed": True,
    }
    rejected = await owner_client.post(
        f"/api/v1/catalogue/media/items/{item_id}/quick-publish-intents",
        headers=owner_headers,
        json=invalid_rights,
    )
    assert rejected.status_code == 422

    authorized = await _authorize_upload(
        owner_client, item_id, owner_headers, filename="malformed.jpg"
    )
    intent_id, _media_id = await _finalize_quick(
        owner_client, storage, owner_headers, authorized, body=b"not-an-image"
    )
    await _run_until_intent_status(database, settings, storage, intent_id, {"failed"})
    status_response = await owner_client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{intent_id}",
        headers=owner_headers,
    )
    assert status_response.json()["status"] == "failed"
    assert status_response.json()["error_code"]
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(CatalogueMediaItemPublication.id).where(
                    CatalogueMediaItemPublication.catalogue_item_id == item_id
                )
            )
            is None
        )


async def test_quick_publish_stales_before_privileged_steps_when_selection_changes(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Concurrent selection")
    first = await _submit(client, database, settings, storage, owner_headers, item_id, _jpeg("red"))
    alternative = await _submit(
        client, database, settings, storage, owner_headers, item_id, _jpeg("blue")
    )
    await _approve_candidate(client, owner_headers, first)
    await _approve_candidate(client, owner_headers, alternative)
    selected = await client.post(
        f"/api/v1/catalogue/review/media/{first['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text

    authorized = await _authorize_upload(client, item_id, owner_headers, filename="quick.jpg")
    intent_id, quick_media_id = await _finalize_quick(
        client, storage, owner_headers, authorized, body=_jpeg("green")
    )
    await _run_until_intent_status(database, settings, storage, intent_id, {"advancing"})

    concurrent = await client.post(
        f"/api/v1/catalogue/review/media/{alternative['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert concurrent.status_code == 200, concurrent.text
    await _run_until_intent_status(database, settings, storage, intent_id, {"stale"})
    status_response = await client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{intent_id}",
        headers=owner_headers,
    )
    assert status_response.json()["error_code"] == "CATALOGUE_QUICK_PUBLISH_SELECTION_CHANGED"
    async with database.sessions() as session:
        quick_media = await session.get(CatalogueMedia, quick_media_id)
        assert quick_media is not None and quick_media.processing_status == "pending_review"
        assert (
            await session.scalar(
                select(CatalogueMediaItemPublication.id).where(
                    CatalogueMediaItemPublication.catalogue_item_id == item_id
                )
            )
            is None
        )


async def test_quick_publish_stales_when_owner_revokes_previous_publication(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Concurrent revocation")
    first = await _authorize_upload(client, item_id, owner_headers, filename="first.jpg")
    first_intent_id, first_media_id = await _finalize_quick(
        client, storage, owner_headers, first, body=_jpeg("red")
    )
    await _run_until_intent_status(database, settings, storage, first_intent_id, {"published"})

    replacement = await _authorize_upload(
        client, item_id, owner_headers, filename="replacement.jpg"
    )
    replacement_intent_id, replacement_media_id = await _finalize_quick(
        client, storage, owner_headers, replacement, body=_jpeg("blue")
    )
    await _run_until_intent_status(
        database, settings, storage, replacement_intent_id, {"advancing"}
    )
    assert (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"][
        "media_id"
    ] == str(first_media_id)

    revoked = await client.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "Concurrent explicit Owner revocation"},
    )
    assert revoked.status_code == 200, revoked.text
    await _run_until_intent_status(database, settings, storage, replacement_intent_id, {"stale"})
    status_response = await client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{replacement_intent_id}",
        headers=owner_headers,
    )
    assert status_response.json()["error_code"] == "CATALOGUE_QUICK_PUBLISH_PUBLICATION_CHANGED"
    public = await client.get(f"/api/v1/catalogue/items/{item_id}")
    assert public.status_code == 200 and public.json()["primary_image"] is None
    async with database.sessions() as session:
        replacement_media = await session.get(CatalogueMedia, replacement_media_id)
        assert replacement_media is not None
        assert replacement_media.processing_status == "pending_review"
        events = list(
            await session.scalars(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                .order_by(CatalogueMediaItemPublication.event_number)
            )
        )
        assert [(event.event_type, event.catalogue_media_id) for event in events] == [
            ("published", first_media_id),
            ("revoked", None),
        ]


@pytest.mark.parametrize(
    ("mutation", "expected_error"),
    [
        ("rights", "CATALOGUE_QUICK_PUBLISH_RIGHTS_CHANGED"),
        ("review", "CATALOGUE_QUICK_PUBLISH_REVIEW_CHANGED"),
    ],
)
async def test_quick_publish_exact_rights_and_review_fingerprints_fail_closed(
    catalogue_media_context: object,
    mutation: str,
    expected_error: str,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, f"Changed {mutation} evidence")
    authorized = await _authorize_upload(
        client, item_id, owner_headers, filename=f"changed-{mutation}.jpg"
    )
    intent_id, media_id = await _finalize_quick(
        client, storage, owner_headers, authorized, body=_jpeg("purple")
    )
    await _run_until_intent_status(database, settings, storage, intent_id, {"advancing"})
    async with database.sessions.begin() as session:
        media = await session.get(CatalogueMedia, media_id)
        assert media is not None
        if mutation == "rights":
            media.evidence_note = "Changed after exact Owner authorization"
        else:
            media.review_fingerprint = b"\x00" * 32
    await _run_until_intent_status(database, settings, storage, intent_id, {"stale"})
    status_response = await client.get(
        f"/api/v1/catalogue/media/quick-publish-intents/{intent_id}",
        headers=owner_headers,
    )
    assert status_response.json()["error_code"] == expected_error
    assert (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()["primary_image"] is None


async def test_quick_publish_worker_recovers_exactly_once_after_verification_storage_outage(
    catalogue_media_context: object,
) -> None:
    client, _reviewer, database, settings, storage = catalogue_media_context  # type: ignore[misc]
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context  # type: ignore[arg-type]
    )
    item_id = await _catalogue_item(database, "Recoverable public verification")
    authorized = await _authorize_upload(client, item_id, owner_headers, filename="recover.jpg")
    intent_id, media_id = await _finalize_quick(
        client, storage, owner_headers, authorized, body=_jpeg("orange")
    )
    await _run_until_intent_status(database, settings, storage, intent_id, {"advancing"})

    failing_storage = FailPublicReadOnceStorage(storage)
    for _attempt in range(12):
        await _run_one_worker(database, settings, failing_storage)
        if failing_storage.failed:
            break
    assert failing_storage.failed is True
    async with database.sessions.begin() as session:
        intent = await session.get(CatalogueMediaQuickPublishIntent, intent_id)
        assert intent is not None
        assert intent.status == "advancing"
        assert intent.current_step == "public_verification"
        assert intent.completed_at is None
        retry_job = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.kind == "catalogue_media_quick_publish",
                BackgroundJob.status == "retry_wait",
            )
        )
        assert retry_job is not None and retry_job.attempts == 1
        retry_job.run_after = utcnow()

    # A fresh worker process resumes the same intent. Completed domain steps are not repeated.
    await _run_until_intent_status(database, settings, storage, intent_id, {"published"})
    public = await client.get(f"/api/v1/catalogue/items/{item_id}")
    assert public.status_code == 200
    assert public.json()["primary_image"]["media_id"] == str(media_id)
    async with database.sessions() as session:
        selections = list(
            await session.scalars(
                select(CatalogueItemMediaSelection).where(
                    CatalogueItemMediaSelection.catalogue_item_id == item_id
                )
            )
        )
        decisions = list(
            await session.scalars(
                select(CatalogueItemMediaDecision).where(
                    CatalogueItemMediaDecision.catalogue_item_id == item_id
                )
            )
        )
        publications = list(
            await session.scalars(
                select(CatalogueMediaItemPublication).where(
                    CatalogueMediaItemPublication.catalogue_item_id == item_id
                )
            )
        )
        verification_steps = list(
            await session.scalars(
                select(CatalogueMediaQuickPublishStep)
                .where(
                    CatalogueMediaQuickPublishStep.intent_id == intent_id,
                    CatalogueMediaQuickPublishStep.step_name == "public_verification",
                )
                .order_by(CatalogueMediaQuickPublishStep.attempt_number)
            )
        )
        assert len(selections) == len(decisions) == len(publications) == 1
        assert [step.status for step in verification_steps] == ["retryable", "succeeded"]
