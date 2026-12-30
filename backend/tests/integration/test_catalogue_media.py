"""P3.6 shared Catalogue-media lifecycle, privacy, and merge coverage."""

import asyncio
import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import event, func, select, text
from tests.destructive_safety import isolated_database_url
from tests.integration.test_p2_3a_migration import _alembic, _migration_database
from tests.integration.test_private_media import MemoryStorage, _register_login

from scale_model_collection import catalogue_media
from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    delete_catalogue_media_objects,
    expire_catalogue_media_upload,
    process_catalogue_media,
    review_fingerprint,
)
from scale_model_collection.catalogue_merges import (
    CatalogueMergeError,
    build_merge_preview,
    execute_catalogue_merge,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueLogo,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaStatus,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    Media,
    User,
)
from scale_model_collection.security import utcnow

ORIGIN = "http://testserver"


@asynccontextmanager
async def _catalogue_media_context(
    database_url: str,
) -> AsyncIterator[tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]]:
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl(ORIGIN),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
        auth_rate_limit_count=100,
        worker_id="catalogue-media-worker",
        worker_lease_seconds=10,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text("DELETE FROM catalogue_presentation_groups WHERE key LIKE 'r2b1-test-%'")
        )
        await connection.execute(
            text(
                "TRUNCATE auth_rate_limits, audit_events, background_jobs, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    storage = MemoryStorage()
    app = create_app(settings=settings, database=database, storage=storage)
    try:
        async with (
            AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as collector,
            AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as reviewer,
        ):
            yield collector, reviewer, database, settings, storage
    finally:
        async with database.engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM catalogue_presentation_groups WHERE key LIKE 'r2b1-test-%'")
            )
            await connection.execute(
                text(
                    "TRUNCATE auth_rate_limits, audit_events, background_jobs, users, "
                    "catalogue_manufacturers RESTART IDENTITY CASCADE"
                )
            )
        await database.dispose()


@pytest.fixture
async def catalogue_media_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
]:
    async with _catalogue_media_context(isolated_database_url()) as context:
        yield context


@pytest.fixture
async def catalogue_media_migration_context() -> AsyncIterator[
    tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]
]:
    async with _migration_database() as database_url:
        upgraded = await _alembic(database_url, "upgrade", "head")
        assert upgraded.returncode == 0, upgraded.stderr
        async with _catalogue_media_context(database_url) as context:
            yield context


def _jpeg(colour: str = "orange") -> bytes:
    image = Image.new("RGB", (120, 80), colour)
    exif = Image.Exif()
    exif[270] = "private camera metadata"
    output = BytesIO()
    image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


async def _authenticate(
    context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> tuple[dict[str, str], dict[str, str], UUID, UUID]:
    collector, reviewer, database, settings, _storage = context
    collector_headers = await _register_login(
        collector, database, settings, "catalogue-media-collector@example.com"
    )
    reviewer_headers = await _register_login(
        reviewer, database, settings, "catalogue-media-reviewer@example.com"
    )
    async with database.sessions.begin() as session:
        users = {
            user.email: user
            for user in await session.scalars(
                select(User).where(
                    User.email.in_(
                        [
                            "catalogue-media-collector@example.com",
                            "catalogue-media-reviewer@example.com",
                        ]
                    )
                )
            )
        }
        reviewer_user = users["catalogue-media-reviewer@example.com"]
        # Shared Catalogue uploads are an Owner/Admin authoring operation. The separate
        # reviewer identity exercises the independent moderation boundary.
        users["catalogue-media-collector@example.com"].is_owner_admin = True
        reviewer_user.is_catalogue_reviewer = True
        reviewer_user.is_owner_admin = True
        return (
            collector_headers,
            reviewer_headers,
            users["catalogue-media-collector@example.com"].id,
            reviewer_user.id,
        )


async def _catalogue_item(database: Database, name: str = "Shared model") -> UUID:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Shared maker")
        item = await mutation.create_item(manufacturer_id=manufacturer.id, name=name)
        return item.id


async def _catalogue_item_with_series(database: Database, name: str) -> tuple[UUID, UUID]:
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Review publisher")
        series = await mutation.resolve_or_create_series(manufacturer.id, "Review series")
        item = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=series.id,
            name=name,
        )
        return item.id, series.id


async def _submit(
    client: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    headers: dict[str, str],
    item_id: UUID,
    body: bytes,
    *,
    rights: dict[str, object] | None = None,
    content_kind: str = "photograph",
    prototype_granularity: str | None = None,
) -> dict[str, object]:
    intent = await client.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=headers,
        json={
            "filename": "owned-source.jpg",
            "media_type": "image/jpeg",
            "view_type": "front",
            "content_kind": content_kind,
            "prototype_granularity": prototype_granularity,
        },
    )
    assert intent.status_code == 201, intent.text
    payload = intent.json()
    media_id = payload["submission"]["id"]
    key = payload["upload"]["fields"]["key"]
    assert key.startswith("catalogue-media/quarantine/")
    storage.objects[key] = body
    declaration = rights or {"rights_basis": "own_work", "rights_confirmed": True}
    finalized = await client.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=headers,
        json=declaration,
    )
    assert finalized.status_code == 200, finalized.text
    assert finalized.json()["status"] == "quarantined"
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=UUID(media_id),
        submitter_user_id=await _submitter_id(database, UUID(media_id)),
    )
    assert result.startswith("catalogue-media-")
    response = await client.get(f"/api/v1/catalogue/media/submissions/{media_id}")
    assert response.status_code == 200
    return response.json()


async def _submitter_id(database: Database, media_id: UUID) -> UUID:
    async with database.sessions() as session:
        value = await session.scalar(
            select(CatalogueMedia.submitter_user_id).where(CatalogueMedia.id == media_id)
        )
        assert value is not None
        return value


async def _attach_illustration_candidate(
    database: Database,
    *,
    media_id: UUID,
    item_ids: list[UUID],
    prototype_key: str,
    canonical_name: str,
    granularity: str,
    attempt_number: int = 1,
    warning: str | None = None,
    aliases: list[str] | None = None,
    correction_kind: str | None = None,
) -> None:
    async with database.sessions.begin() as session:
        media = await session.get(CatalogueMedia, media_id)
        assert media is not None and media.content_sha256 is not None
        media.content_kind = "prototype_illustration"
        media.prototype_granularity = granularity
        media.rights_basis = "generated"
        media.rights_declaration_version = "catalogue-prototype-illustration-v1"
        # Production records these declaration fields before the worker computes its fingerprint.
        media.review_fingerprint = review_fingerprint(media)
        job = CatalogueIllustrationJob(
            id=uuid4(),
            prototype_key=prototype_key,
            canonical_name=canonical_name,
            normalized_identity=canonical_name.casefold(),
            identity_confidence="exact",
            target_granularity=granularity,
            status="needs_human_review",
            manifest_version="fixture-v1",
            planner_version="fixture-v1",
            search_plan_json={},
            discovery_diagnostics_json={"warnings": [warning] if warning else []},
            generation_packet_json={"aliases": aliases or []},
            selected_attempt_number=attempt_number,
        )
        session.add(job)
        await session.flush([job])
        for item_id in item_ids:
            session.add(
                CatalogueIllustrationItemPlan(
                    id=uuid4(),
                    catalogue_item_id=item_id,
                    original_catalogue_item_id=item_id,
                    illustration_job_id=job.id,
                    planning_status="targeted",
                    coverage_granularity=granularity,
                    planner_version="fixture-v1",
                )
            )
        session.add(
            CatalogueIllustrationAttempt(
                id=uuid4(),
                illustration_job_id=job.id,
                attempt_number=attempt_number,
                provider="fixture",
                model="fixture",
                template_version="COLLECTOR_CATALOGUE_ILLUSTRATION_V2",
                candidate_storage_key=f"catalogue-illustration/candidates/{job.id}/candidate.png",
                candidate_checksum=media.content_sha256,
                byte_size=media.byte_size or 1,
                width=media.width or 1,
                height=media.height or 1,
                mime_type=media.detected_media_type or "image/jpeg",
                correction_instructions_json=[] if attempt_number == 1 else ["fixture correction"],
                candidate_qa_json={
                    "recommendation": "pass",
                    "total_score": 94,
                    "detected_problems": [warning] if warning else [],
                    **(
                        {
                            "r4": {
                                "correction_kind": correction_kind,
                                "correction_reason": "Fixture correction reason",
                            }
                        }
                        if correction_kind
                        else {}
                    ),
                },
                qa_recommendation="pass",
                catalogue_media_id=media.id,
            )
        )


async def _approve_primary(
    reviewer: AsyncClient,
    reviewer_headers: dict[str, str],
    media: dict[str, object],
) -> None:
    media_id = str(media["id"])
    fingerprint = str(media["review_fingerprint"])
    approved = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=reviewer_headers,
        json={"review_fingerprint": fingerprint, "reason": "Useful rights-complete image"},
    )
    assert approved.status_code == 200, approved.text
    primary = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/primary",
        headers=reviewer_headers,
        json={},
    )
    assert primary.status_code == 200 and primary.json()["is_primary"] is True


async def _approve_candidate(
    reviewer: AsyncClient,
    reviewer_headers: dict[str, str],
    media: dict[str, object],
) -> None:
    approved = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media['id']}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": str(media["review_fingerprint"]),
            "reason": "Rights-complete alternative candidate",
        },
    )
    assert approved.status_code == 200, approved.text


async def _ready_series_cohort(
    collector: AsyncClient,
    reviewer: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    collector_headers: dict[str, str],
    reviewer_headers: dict[str, str],
    *,
    name: str,
    colour: str = "green",
) -> tuple[UUID, UUID, str]:
    item_id, series_id = await _catalogue_item_with_series(database, name)
    media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        item_id,
        _jpeg(colour),
    )
    await _approve_primary(reviewer, reviewer_headers, media)
    page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"q": name},
    )
    selected = page.json()["items"][0]
    suitable = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": selected["selection"]["selection_fingerprint"],
            "expected_item_lock_version": selected["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert suitable.status_code == 200, suitable.text
    preview = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}",
        headers=reviewer_headers,
    )
    assert preview.status_code == 200, preview.text
    return item_id, series_id, preview.json()["readiness_fingerprint"]


@pytest.mark.integration
async def test_item_centric_review_records_exact_selection_and_keeps_public_fail_closed(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Review workspace model")
    media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        item_id,
        _jpeg("blue"),
    )
    await _approve_primary(reviewer, reviewer_headers, media)
    page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers={**reviewer_headers, "x-oma-locale": "ru"},
        params={"q": "Review workspace model", "page_size": 24},
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 1
    row = page.json()["items"][0]
    assert row["editorial_state"] == "published"
    assert row["review_state"] == "requires_review"
    assert row["public_state"] == "withheld"
    assert row["selection"]["thumbnail_url"]
    decision = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": row["selection"]["selection_fingerprint"],
            "expected_item_lock_version": row["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200, decision.text
    refreshed = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"q": "Review workspace model"},
    )
    assert refreshed.json()["items"][0]["review_state"] == "suitable"
    assert refreshed.json()["items"][0]["public_state"] == "withheld"


@pytest.mark.integration
async def test_review_summary_spans_all_pages_and_ignores_only_review_state_filter(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Paged summary publisher")
        items = [
            await mutation.create_item(
                manufacturer_id=manufacturer.id,
                name=f"Paged summary model {index:02d}",
            )
            for index in range(51)
        ]
        item_ids = [item.id for item in items]

    for index, colour in ((0, "red"), (25, "green"), (50, "blue")):
        media = await _submit(
            collector,
            database,
            settings,
            storage,
            collector_headers,
            item_ids[index],
            _jpeg(colour),
        )
        await _approve_primary(reviewer, reviewer_headers, media)

    for index, decision in ((0, "suitable"), (25, "replacement_required")):
        page = await reviewer.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=reviewer_headers,
            params={"q": f"Paged summary model {index:02d}"},
        )
        review_item = page.json()["items"][0]
        selected = review_item["selection"]
        response = await reviewer.put(
            f"/api/v1/catalogue/review/illustrations/items/{item_ids[index]}/decision",
            headers=reviewer_headers,
            json={
                "expected_selection_fingerprint": selected["selection_fingerprint"],
                "expected_item_lock_version": review_item["item_lock_version"],
                "decision": decision,
                "comment": "Wrong execution" if decision == "replacement_required" else None,
            },
        )
        assert response.status_code == 200, response.text

    expected_summary = {
        "scope_kind": "catalogue",
        "scope_key": None,
        "search_applied": True,
        "item_count": 51,
        "suitable_count": 1,
        "requires_review_count": 1,
        "replacement_required_count": 1,
        "no_image_count": 48,
        "published_count": 0,
    }
    for page_number, expected_page_size in ((1, 24), (2, 24), (3, 3)):
        response = await reviewer.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=reviewer_headers,
            params={"q": "Paged summary", "page": page_number, "page_size": 24},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert len(body["items"]) == expected_page_size
        assert body["total"] == 51
        assert body["summary"] == expected_summary

    filtered = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"q": "Paged summary", "review_state": "suitable"},
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] == 1
    assert filtered.json()["summary"] == expected_summary

    narrowed = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"q": "Paged summary model 50"},
    )
    assert narrowed.json()["summary"]["item_count"] == 1
    assert narrowed.json()["summary"]["requires_review_count"] == 1


@pytest.mark.integration
async def test_batch_preview_is_exact_bounded_read_only_and_available_to_reviewer(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    ready_id, _media, exact_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Batch preview ready model",
        colour="teal",
    )
    blocked_id = await _catalogue_item(database, "Batch preview blocked model")
    published_id, published_media, published_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Batch preview published model",
        colour="navy",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{published_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": published_preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text

    async def domain_counts() -> tuple[int, int, int]:
        async with database.sessions() as session:
            return (
                int(
                    await session.scalar(
                        select(func.count()).select_from(CatalogueItemMediaSelection)
                    )
                    or 0
                ),
                int(
                    await session.scalar(
                        select(func.count()).select_from(CatalogueItemMediaDecision)
                    )
                    or 0
                ),
                int(
                    await session.scalar(
                        select(func.count()).select_from(CatalogueMediaItemPublication)
                    )
                    or 0
                ),
            )

    before = await domain_counts()
    owner_preview = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(ready_id), str(blocked_id), str(published_id)]},
    )
    assert owner_preview.status_code == 200, owner_preview.text
    body = owner_preview.json()
    assert body["total"] == 3
    assert body["ready"] == 2
    assert body["blocked"] == 1
    assert body["replacements"] == 0
    assert body["unchanged"] == 1
    rows = {row["item_id"]: row for row in body["items"]}
    assert rows[str(ready_id)]["ready"] is True
    assert rows[str(ready_id)]["effect"] == "new"
    assert rows[str(ready_id)]["readiness_fingerprint"] == exact_preview["readiness_fingerprint"]
    assert rows[str(blocked_id)]["ready"] is False
    assert rows[str(blocked_id)]["effect"] == "withheld"
    assert "selection_missing" in rows[str(blocked_id)]["blockers"]
    assert rows[str(published_id)]["effect"] == "unchanged"
    assert rows[str(published_id)]["published_media_id"] == published_media["id"]
    assert await domain_counts() == before

    replacement_media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        published_id,
        _jpeg("purple"),
    )
    await _approve_candidate(owner, owner_headers, replacement_media)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{replacement_media['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
    replacement_detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{published_id}",
        headers=owner_headers,
    )
    assert replacement_detail.status_code == 200, replacement_detail.text
    replacement_decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{published_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": replacement_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": replacement_detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert replacement_decision.status_code == 200, replacement_decision.text
    before_replacement_preview = await domain_counts()
    replacement_preview = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(published_id)]},
    )
    assert replacement_preview.status_code == 200, replacement_preview.text
    replacement_body = replacement_preview.json()
    assert replacement_body["ready"] == 1
    assert replacement_body["replacements"] == 1
    assert replacement_body["unchanged"] == 0
    assert replacement_body["items"][0]["effect"] == "replacement"
    assert replacement_body["items"][0]["selected_media_id"] == replacement_media["id"]
    assert replacement_body["items"][0]["published_media_id"] == published_media["id"]
    assert await domain_counts() == before_replacement_preview

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_site_admin = True
    reviewer_preview = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=reviewer_headers,
        json={"item_ids": [str(blocked_id), str(ready_id)]},
    )
    assert reviewer_preview.status_code == 200, reviewer_preview.text
    assert [row["item_id"] for row in reviewer_preview.json()["items"]] == [
        str(blocked_id),
        str(ready_id),
    ]
    assert await domain_counts() == before_replacement_preview

    duplicate = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(ready_id), str(ready_id)]},
    )
    oversized = await owner.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=owner_headers,
        json={"item_ids": [str(uuid4()) for _index in range(21)]},
    )
    assert duplicate.status_code == 422
    assert oversized.status_code == 422

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_site_admin = False
    ordinary = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        headers=reviewer_headers,
        json={"item_ids": [str(ready_id)]},
    )
    assert ordinary.status_code == 403
    reviewer.cookies.clear()
    guest = await reviewer.post(
        "/api/v1/catalogue/review/illustrations/items/batch-preview",
        json={"item_ids": [str(ready_id)]},
    )
    assert guest.status_code == 401
    assert await domain_counts() == before_replacement_preview


@pytest.mark.integration
async def test_review_queue_db_pagination_query_count_does_not_grow_with_catalogue(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _owner, reviewer, database, _settings, _storage = catalogue_media_context
    _owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Large queue publisher")
        await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Large queue model 000",
        )

    statements = 0

    def count_statement(*_args: object) -> None:
        nonlocal statements
        statements += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        small = await reviewer.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=reviewer_headers,
            params={"q": "Large queue", "page_size": 24},
        )
        assert small.status_code == 200, small.text
        assert small.json()["total"] == 1
        small_query_count = statements
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)

    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Large queue publisher")
        for index in range(1, 251):
            await mutation.create_item(
                manufacturer_id=manufacturer.id,
                name=f"Large queue model {index:03d}",
            )

    statements = 0
    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        large = await reviewer.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=reviewer_headers,
            params={"q": "Large queue", "page": 7, "page_size": 24},
        )
        assert large.status_code == 200, large.text
        assert large.json()["total"] == 251
        assert len(large.json()["items"]) == 24
        assert statements <= small_query_count + 2
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)


@pytest.mark.integration
async def test_review_queue_filters_human_states_and_candidate_sources(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    empty_id = await _catalogue_item(database, "R2C queue no image")

    manual_id = await _catalogue_item(database, "R2C queue manual review")
    await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        manual_id,
        _jpeg("orange"),
    )

    factory_id = await _catalogue_item(database, "R2C queue factory review")
    factory_media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        factory_id,
        _jpeg("blue"),
    )
    await _attach_illustration_candidate(
        database,
        media_id=UUID(str(factory_media["id"])),
        item_ids=[factory_id],
        prototype_key="r2c:factory",
        canonical_name="R2C factory candidate",
        granularity="exact_modification",
    )

    ready_id, _ready_media, _ready_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C queue ready",
        colour="green",
    )

    replacement_id, _old_media, replacement_preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="R2C queue replacement",
        colour="purple",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{replacement_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": replacement_preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        replacement_id,
        _jpeg("yellow"),
    )

    migration_id = await _catalogue_item(database, "R2C queue historical")
    migration_media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        migration_id,
        _jpeg("gray"),
    )
    await _approve_primary(owner, owner_headers, migration_media)
    migration_detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{migration_id}",
        headers=owner_headers,
    )
    assert migration_detail.status_code == 200, migration_detail.text
    migration_decision = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{migration_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": migration_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": migration_detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert migration_decision.status_code == 200, migration_decision.text
    migration_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{migration_id}/publication",
        headers=owner_headers,
    )
    migration_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{migration_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": migration_preview.json()["readiness_fingerprint"]},
    )
    assert migration_publish.status_code == 200, migration_publish.text

    async def filtered(**params: str) -> dict[str, dict[str, object]]:
        response = await owner.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=owner_headers,
            params={"q": "R2C queue", "page_size": "24", **params},
        )
        assert response.status_code == 200, response.text
        return {row["id"]: row for row in response.json()["items"]}

    assert set(await filtered(queue_state="no_image")) == {str(empty_id)}
    assert {str(manual_id), str(factory_id)} <= set(await filtered(queue_state="needs_review"))
    assert set(await filtered(queue_state="ready")) == {str(ready_id)}
    assert str(migration_id) in await filtered(queue_state="published")
    assert set(await filtered(queue_state="replacement")) == {str(replacement_id)}

    factory_rows = await filtered(candidate_source="factory")
    assert set(factory_rows) == {str(factory_id)}
    assert factory_rows[str(factory_id)]["candidate_source"] == "factory"
    migration_rows = await filtered(candidate_source="migration")
    assert set(migration_rows) == {str(migration_id)}
    assert migration_rows[str(migration_id)]["candidate_source"] == "migration"
    manual_rows = await filtered(candidate_source="manual_upload")
    assert str(manual_id) in manual_rows
    assert str(migration_id) not in manual_rows


@pytest.mark.integration
async def test_reviewer_issue_numbers_are_sorted_naturally_before_pagination(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    _owner, reviewer, database, _settings, _storage = catalogue_media_context
    _owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Natural order publisher")
        series = await mutation.resolve_or_create_series(manufacturer.id, "Natural order series")
        for issue in ("10", "2A", "Special", "A2", "2", "1", None):
            await mutation.create_item(
                manufacturer_id=manufacturer.id,
                series_id=series.id,
                name=f"Natural order {issue or 'unknown'}",
                issue_number=issue,
            )

    first_page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series.id), "page_size": 2},
    )
    second_page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series.id), "page_size": 2, "page": 2},
    )
    third_page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series.id), "page_size": 2, "page": 3},
    )
    fourth_page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series.id), "page_size": 2, "page": 4},
    )
    assert [row["issue_number"] for row in first_page.json()["items"]] == ["1", "2"]
    assert [row["issue_number"] for row in second_page.json()["items"]] == ["10", "2A"]
    assert [row["issue_number"] for row in third_page.json()["items"]] == ["A2", "Special"]
    assert [row["issue_number"] for row in fourth_page.json()["items"]] == [None]


@pytest.mark.integration
async def test_catalogue_and_reviewer_search_share_dash_space_and_alias_normalization(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, _settings, _storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Search publisher")
        first = await mutation.create_item(
            manufacturer_id=manufacturer.id, name="ИЖ-2125 Комби", issue_number="1"
        )
        second = await mutation.create_item(
            manufacturer_id=manufacturer.id, name="ИЖ 2125 Комби", issue_number="2"
        )
        for item in (first, second):
            await mutation.add_alias(item.id, "ИЖ Комби")
            await mutation.add_alias(item.id, "1500 Комби")
        expected = {str(first.id), str(second.id)}

    for query in ("иж 2125", "ИЖ-2125", "ИЖ‑2125", "иж комби", "1500 комби"):
        public = await collector.get(
            "/api/v1/catalogue/items", headers=collector_headers, params={"q": query}
        )
        review = await reviewer.get(
            "/api/v1/catalogue/review/illustrations/items",
            headers=reviewer_headers,
            params={"q": query},
        )
        assert public.status_code == 200, public.text
        assert review.status_code == 200, review.text
        assert {row["id"] for row in public.json()["items"]} == expected
        assert {row["id"] for row in review.json()["items"]} == expected


@pytest.mark.integration
async def test_ordinary_user_cannot_start_or_finalize_shared_catalogue_media_upload(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, _settings, _storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "No user image submission")
    async with database.sessions.begin() as session:
        collector_user = await session.get(User, collector_id)
        assert collector_user is not None
        collector_user.is_catalogue_reviewer = False
        collector_user.is_owner_admin = False

    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "photo.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 403
    assert intent.json()["detail"]["code"] == "CATALOGUE_MEDIA_USER_UPLOAD_DISABLED"
    finalize = await collector.post(
        f"/api/v1/catalogue/media/{uuid4()}/finalize",
        headers=collector_headers,
        json={"rights_basis": "own_work", "rights_confirmed": True},
    )
    assert finalize.status_code == 403
    assert finalize.json()["detail"]["code"] == "CATALOGUE_MEDIA_USER_UPLOAD_DISABLED"


@pytest.mark.integration
async def test_reviewer_cannot_upload_and_owner_intent_is_idempotent(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, _settings, _storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
    item_id = await _catalogue_item(database, "Owner upload boundary")
    request_id = uuid4()
    payload = {
        "filename": "prepared.png",
        "media_type": "image/png",
        "content_kind": "prototype_illustration",
        "prototype_granularity": "exact_modification",
        "client_request_id": str(request_id),
    }

    denied = await reviewer.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=reviewer_headers,
        json=payload,
    )
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "CATALOGUE_MEDIA_USER_UPLOAD_DISABLED"

    first = await owner.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=owner_headers,
        json=payload,
    )
    repeated = await owner.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=owner_headers,
        json=payload,
    )
    assert first.status_code == repeated.status_code == 201
    assert first.json()["submission"]["id"] == repeated.json()["submission"]["id"]
    async with database.sessions() as session:
        count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == item_id)
            )
            or 0
        )
    assert count == 1


@pytest.mark.integration
async def test_owner_manual_generated_candidate_can_enter_review_without_factory_job(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Manual prepared illustration")
    intent = await owner.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=owner_headers,
        json={
            "filename": "prepared.jpg",
            "media_type": "image/jpeg",
            "content_kind": "prototype_illustration",
            "prototype_granularity": "exact_modification",
            "client_request_id": str(uuid4()),
        },
    )
    assert intent.status_code == 201, intent.text
    payload = intent.json()
    media_id = UUID(payload["submission"]["id"])
    storage.objects[payload["upload"]["fields"]["key"]] = _jpeg("red")
    finalized = await owner.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=owner_headers,
        json={
            "rights_basis": "generated",
            "rights_confirmed": True,
            "evidence_note": "Prepared by the Owner through the documented OMA workflow.",
        },
    )
    assert finalized.status_code == 200, finalized.text
    assert (
        await process_catalogue_media(
            database.sessions,
            storage,
            settings,
            media_id=media_id,
            submitter_user_id=owner_id,
        )
        == "catalogue-media-pending-review"
    )
    current = await owner.get(f"/api/v1/catalogue/review/media/{media_id}", headers=owner_headers)
    assert current.status_code == 200, current.text
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
    reviewer_queue = await _reviewer.get(
        "/api/v1/catalogue/review/media/queue", headers=reviewer_headers
    )
    assert reviewer_queue.status_code == 403
    denied_approval = await _reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": current.json()["review_fingerprint"],
            "reason": "A reviewer cannot grant publication state.",
        },
    )
    assert denied_approval.status_code == 403
    approved = await owner.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=owner_headers,
        json={
            "review_fingerprint": current.json()["review_fingerprint"],
            "reason": "Owner verified the exact prepared candidate and provenance.",
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert (
        await _reviewer.post(
            f"/api/v1/catalogue/review/media/{media_id}/primary",
            headers=reviewer_headers,
            json={},
        )
    ).status_code == 403
    assert (
        await _reviewer.post(
            f"/api/v1/catalogue/review/media/{media_id}/hide",
            headers=reviewer_headers,
            json={"reason": "Reviewer cannot change publication state."},
        )
    ).status_code == 403
    hidden = await owner.post(
        f"/api/v1/catalogue/review/media/{media_id}/hide",
        headers=owner_headers,
        json={"reason": "Owner publication control check."},
    )
    assert hidden.status_code == 200 and hidden.json()["status"] == "hidden"
    assert (
        await _reviewer.post(
            f"/api/v1/catalogue/review/media/{media_id}/unhide",
            headers=reviewer_headers,
            json={},
        )
    ).status_code == 403
    restored = await owner.post(
        f"/api/v1/catalogue/review/media/{media_id}/unhide",
        headers=owner_headers,
        json={},
    )
    assert restored.status_code == 200 and restored.json()["status"] == "approved"
    reviewer_select = await _reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/select", headers=reviewer_headers, json={}
    )
    assert reviewer_select.status_code == 403
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{media_id}/select", headers=owner_headers, json={}
    )
    assert selected.status_code == 200, selected.text
    review = await owner.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=owner_headers,
        params={"q": "Manual prepared illustration"},
    )
    assert review.status_code == 200, review.text
    assert review.json()["items"][0]["selection"]["media_id"] == str(media_id)
    assert review.json()["items"][0]["review_state"] == "requires_review"


@pytest.mark.integration
async def test_owned_media_submissions_show_exact_current_selection_over_legacy_primary(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Exact selection in owned submissions")
    original = await _submit(
        owner, database, settings, storage, owner_headers, item_id, _jpeg("blue")
    )
    replacement = await _submit(
        owner, database, settings, storage, owner_headers, item_id, _jpeg("yellow")
    )
    other_target_id = await _catalogue_item(database, "A separate submissions target")
    other = await _submit(
        owner, database, settings, storage, owner_headers, other_target_id, _jpeg("green")
    )
    await _approve_primary(owner, owner_headers, original)
    await _approve_candidate(owner, owner_headers, replacement)
    path = "/api/v1/catalogue/media/submissions"
    seen: list[str] = []
    for page in (1, 2):
        scoped = await owner.get(
            path, params={"catalogue_item_id": str(item_id), "page": page, "page_size": 1}
        )
        assert scoped.status_code == 200, scoped.text
        assert scoped.json()["total"] == 2
        assert len(scoped.json()["items"]) == 1
        seen.append(scoped.json()["items"][0]["id"])
    assert set(seen) == {original["id"], replacement["id"]}
    assert other["id"] not in seen
    before = await owner.get(path)
    assert before.status_code == 200, before.text
    before_by_id = {row["id"]: row for row in before.json()["items"]}
    assert before_by_id[original["id"]]["is_selected"] is True
    assert before_by_id[replacement["id"]]["is_selected"] is False

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_catalogue_reviewer = True
    select_path = f"/api/v1/catalogue/review/media/{replacement['id']}/select"
    forbidden = await reviewer.post(select_path, headers=reviewer_headers, json={})
    assert forbidden.status_code == 403
    selected = await owner.post(select_path, headers=owner_headers, json={})
    assert selected.status_code == 200, selected.text
    assert selected.json()["is_selected"] is True
    assert selected.json()["is_primary"] is False
    assert selected.json()["checksum_sha256"] == replacement["checksum_sha256"]

    reloaded = await owner.get(path)
    assert reloaded.status_code == 200, reloaded.text
    after_by_id = {row["id"]: row for row in reloaded.json()["items"]}
    assert after_by_id[original["id"]]["is_primary"] is True
    assert after_by_id[original["id"]]["is_selected"] is False
    assert after_by_id[replacement["id"]]["is_selected"] is True
    reopened = await owner.get(f"{path}/{replacement['id']}")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["is_selected"] is True
    foreign = await reviewer.get(f"{path}/{replacement['id']}")
    assert foreign.status_code == 404


@pytest.mark.integration
async def test_catalogue_logo_is_owner_only_append_only_and_separate_from_vehicle_media(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("DeAgostini")
        manufacturer.editorial_state = "published"
        item = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Logo target model",
        )
        item.editorial_state = "published"
        manufacturer_id = manufacturer.id

    first_body = _jpeg("red")
    payload = {
        "target_kind": "manufacturer",
        "target_key": str(manufacturer_id),
        "filename": "identity.jpg",
        "media_type": "image/jpeg",
        "rights_basis": "statutory_exception",
        "source_url": "https://example.test/official-identity",
        "author": "Example identity designer",
        "usage_context": "Small factual identity mark beside the matching Catalogue entity.",
        "legal_note": "File-specific exception assessment recorded for the exact display context.",
        "public_attribution": "Source: example.test official identity page",
        "rights_confirmed": True,
        "idempotency_key": str(uuid4()),
        "expected_active_logo_id": None,
        "expected_content_sha256": hashlib.sha256(first_body).hexdigest(),
    }
    incomplete_exception = await owner.post(
        "/api/v1/catalogue/logos/upload-intent",
        headers=owner_headers,
        json={**payload, "author": None},
    )
    assert incomplete_exception.status_code == 422
    forbidden = await reviewer.post(
        "/api/v1/catalogue/logos/upload-intent", headers=reviewer_headers, json=payload
    )
    assert forbidden.status_code == 403

    first_intent = await owner.post(
        "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=payload
    )
    assert first_intent.status_code == 201, first_intent.text
    first = first_intent.json()
    assert first["upload"] is not None
    storage.objects[first["upload"]["fields"]["key"]] = first_body
    first_final = await owner.post(
        f"/api/v1/catalogue/logos/operations/{first['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert first_final.status_code == 200, first_final.text
    assert first_final.json()["status"] == "succeeded"

    second_body = _jpeg("blue")
    second_payload = {
        **payload,
        "filename": "identity-replacement.jpg",
        "idempotency_key": str(uuid4()),
        "expected_active_logo_id": first["logo"]["id"],
        "expected_content_sha256": hashlib.sha256(second_body).hexdigest(),
    }
    second_intent = await owner.post(
        "/api/v1/catalogue/logos/upload-intent", headers=owner_headers, json=second_payload
    )
    assert second_intent.status_code == 201, second_intent.text
    second = second_intent.json()
    assert second["upload"] is not None
    storage.objects[second["upload"]["fields"]["key"]] = second_body
    second_final = await owner.post(
        f"/api/v1/catalogue/logos/operations/{second['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert second_final.status_code == 200, second_final.text
    assert second_final.json()["status"] == "succeeded"

    grouped_navigation = await owner.get("/api/v1/catalogue/manufacturer-groups")
    assert grouped_navigation.status_code == 200, grouped_navigation.text
    deagostini_group = next(
        row for row in grouped_navigation.json()["items"] if row["key"] == "deagostini"
    )
    assert deagostini_group["landing_manufacturer_id"] == str(manufacturer_id)
    display = await owner.get(deagostini_group["logo_url"], follow_redirects=False)
    assert display.status_code == 307
    assert display.headers["Location"].startswith(
        "https://storage.test/read/catalogue-logos/operations/"
    )

    async with database.sessions() as session:
        history = list(
            await session.scalars(
                select(CatalogueLogo)
                .where(
                    CatalogueLogo.target_kind == "manufacturer",
                    CatalogueLogo.target_key == str(manufacturer_id),
                )
                .order_by(CatalogueLogo.created_at)
            )
        )
        catalogue_media_count = int(
            await session.scalar(select(func.count()).select_from(CatalogueMedia)) or 0
        )
    assert [row.status for row in history] == ["disabled", "active"]
    assert history[0].content_sha256 != history[1].content_sha256
    assert catalogue_media_count == 0

    # A missing logo object fails only its image request, leaving navigation intact.
    assert history[1].display_storage_key is not None
    storage.objects.pop(history[1].display_storage_key)
    grouped_navigation = await owner.get("/api/v1/catalogue/manufacturer-groups")
    assert grouped_navigation.status_code == 200, grouped_navigation.text
    projected = next(
        row for row in grouped_navigation.json()["items"] if row["key"] == "deagostini"
    )
    assert projected["logo_url"] == deagostini_group["logo_url"]
    assert (await owner.get(projected["logo_url"], follow_redirects=False)).status_code == 404


@pytest.mark.integration
async def test_generated_navigation_artwork_needs_no_invented_external_source(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Generated navigation artwork target")
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        manufacturer_id = item.manufacturer_id

    body = _jpeg("ivory")
    intent = await owner.post(
        "/api/v1/catalogue/logos/upload-intent",
        headers=owner_headers,
        json={
            "target_kind": "manufacturer",
            "target_key": str(manufacturer_id),
            "filename": "oma-navigation-art.jpg",
            "media_type": "image/jpeg",
            "rights_basis": "generated",
            "source_url": None,
            "usage_context": "Original OMA navigation cover shown with a separate text label.",
            "legal_note": "Generated specifically for OMA navigation; not an official logo.",
            "rights_confirmed": True,
            "idempotency_key": str(uuid4()),
            "expected_active_logo_id": None,
            "expected_content_sha256": hashlib.sha256(body).hexdigest(),
        },
    )
    assert intent.status_code == 201, intent.text
    payload = intent.json()
    assert payload["upload"] is not None
    storage.objects[payload["upload"]["fields"]["key"]] = body
    finalized = await owner.post(
        f"/api/v1/catalogue/logos/operations/{payload['operation']['id']}/finalize",
        headers=owner_headers,
    )
    assert finalized.status_code == 200, finalized.text
    assert finalized.json()["status"] == "succeeded"

    evidence = await owner.get(
        f"/api/v1/catalogue/logos/{payload['logo']['id']}/evidence", headers=owner_headers
    )
    assert evidence.status_code == 200, evidence.text
    assert evidence.json()["source_url"] is None
    assert evidence.json()["rights_basis"] == "generated"

    async with database.sessions() as session:
        row = await session.get(CatalogueLogo, UUID(payload["logo"]["id"]))
        assert row is not None and row.display_storage_key is not None
        display = storage.objects[row.display_storage_key]
    with Image.open(BytesIO(display)) as image:
        assert image.width / image.height == pytest.approx(3 / 2)


@pytest.mark.integration
async def test_catalogue_review_access_requires_site_authority(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, _settings, _storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        user = await session.get(User, collector_id)
        assert user is not None
        user.is_catalogue_reviewer = False
        user.is_site_admin = False
        user.is_owner_admin = False
    denied = await collector.get(
        "/api/v1/catalogue/review/illustrations/items", headers=collector_headers
    )
    assert denied.status_code == 403

    async with database.sessions.begin() as session:
        user = await session.get(User, collector_id)
        assert user is not None
        user.is_owner_admin = True
    allowed = await collector.get(
        "/api/v1/catalogue/review/illustrations/items", headers=collector_headers
    )
    assert allowed.status_code == 200


@pytest.mark.integration
async def test_complete_series_publication_is_owner_only_and_decision_change_fails_closed(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id = await _catalogue_item_with_series(database, "Publication gate model")
    media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        item_id,
        _jpeg("green"),
    )
    await _approve_primary(reviewer, reviewer_headers, media)
    page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"series_id": str(series_id)},
    )
    selected = page.json()["items"][0]
    suitable = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": selected["selection"]["selection_fingerprint"],
            "expected_item_lock_version": selected["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert suitable.status_code == 200
    preview = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}",
        headers=reviewer_headers,
    )
    assert preview.status_code == 200, preview.text
    readiness_fingerprint = preview.json()["readiness_fingerprint"]
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
    reviewer_publish = await reviewer.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=reviewer_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert reviewer_publish.status_code == 403

    async with database.sessions.begin() as session:
        owner = await session.get(User, reviewer_id)
        assert owner is not None
        owner.is_owner_admin = True
    published = await reviewer.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=reviewer_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert published.status_code == 200, published.text
    assert published.json()["published"] is True
    async with database.sessions() as session:
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueItemMediaSelection)) == 1
        )
        assert (
            await session.scalar(
                select(func.count()).select_from(CatalogueMediaCohortPublicationItem)
            )
            == 1
        )
    gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert len(gallery.json()["items"]) == 1

    async with database.sessions() as session:
        published_item = await session.get(CatalogueItem, item_id)
        assert published_item is not None
        manufacturer_id = published_item.manufacturer_id
    future_draft = await reviewer.post(
        "/api/v1/catalogue/authoring/items",
        headers=reviewer_headers,
        json={
            "manufacturer_id": str(manufacturer_id),
            "series_id": str(series_id),
            "name": "Future unpublished release",
        },
    )
    assert future_draft.status_code == 201, future_draft.text
    assert future_draft.json()["editorial_state"] == "draft"
    draft_review = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/{future_draft.json()['id']}",
        headers=reviewer_headers,
    )
    assert draft_review.status_code == 200, draft_review.text
    assert draft_review.json()["editorial_state"] == "draft"
    unchanged_gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert len(unchanged_gallery.json()["items"]) == 1

    authored_items = await reviewer.get(
        "/api/v1/catalogue/authoring/items", headers=reviewer_headers
    )
    assert authored_items.status_code == 200, authored_items.text
    authored_item = next(row for row in authored_items.json() if row["id"] == str(item_id))
    significant_edit = await reviewer.patch(
        f"/api/v1/catalogue/authoring/items/{item_id}",
        headers=reviewer_headers,
        json={
            "expected_lock_version": authored_item["lock_version"],
            "prototype_model": "Publication gate model corrected",
        },
    )
    assert significant_edit.status_code == 200, significant_edit.text
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(CatalogueItemMediaDecision).where(
                    CatalogueItemMediaDecision.catalogue_item_id == item_id,
                    CatalogueItemMediaDecision.superseded_at.is_(None),
                )
            )
            is None
        )
    # Editing image-significant metadata preserves the immutable publication evidence but fails
    # closed for public delivery until the exact relationship is reviewed and published again.
    snapshot_gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert snapshot_gallery.json()["items"] == []

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_site_admin = True
        collector_user = await session.get(User, collector_id)
        assert collector_user is not None
        collector_user.is_catalogue_reviewer = False
    replacement = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": selected["selection"]["selection_fingerprint"],
            "expected_item_lock_version": selected["item_lock_version"],
            "decision": "replacement_required",
            "comment": "The selected execution is not the reviewed release.",
        },
    )
    assert replacement.status_code == 403
    assert replacement.json()["detail"]["code"] == "ADMIN_FORBIDDEN"
    hidden_gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert hidden_gallery.json()["items"] == []
    refreshed_review = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"q": "Publication gate model"},
    )
    refreshed_item = refreshed_review.json()["items"][0]
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = True
    restored_decision = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": refreshed_item["selection"]["selection_fingerprint"],
            "expected_item_lock_version": refreshed_item["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert restored_decision.status_code == 200
    still_hidden = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert still_hidden.json()["items"] == []


@pytest.mark.integration
async def test_manufacturer_cohort_supports_catalogues_without_a_fake_series(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Manufacturer-only model")
    media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("yellow"),
    )
    await _approve_primary(reviewer, reviewer_headers, media)
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None and item.series_id is None
        manufacturer_id = item.manufacturer_id
    page = await reviewer.get(
        "/api/v1/catalogue/review/illustrations/items",
        headers=reviewer_headers,
        params={"manufacturer_id": str(manufacturer_id)},
    )
    review_item = page.json()["items"][0]
    decision = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": review_item["selection"]["selection_fingerprint"],
            "expected_item_lock_version": review_item["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert decision.status_code == 200, decision.text
    cohort = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}",
        headers=owner_headers,
    )
    assert cohort.status_code == 200, cohort.text
    assert cohort.json()["item_count"] == 1
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort.json()["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert len(gallery.json()["items"]) == 1


@pytest.mark.integration
async def test_cohort_membership_rejects_unpublished_parents_and_filters_group_members(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, _settings, _storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    group_key = f"r2b1-test-{uuid4()}"
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.resolve_or_create_manufacturer("Scope contract maker")
        published_series = await mutation.resolve_or_create_series(
            manufacturer.id, "Published scope"
        )
        draft_series = await mutation.resolve_or_create_series(manufacturer.id, "Draft scope")
        draft_series.editorial_state = "draft"
        valid = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=published_series.id,
            name="Valid group member",
        )
        draft_item = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=published_series.id,
            name="Draft group member",
        )
        draft_item.editorial_state = "draft"
        invalid_parent = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            series_id=draft_series.id,
            name="Draft parent member",
        )
        group = CataloguePresentationGroup(
            id=uuid4(),
            key=group_key,
            display_name_en="R2B1 membership",
            display_name_ru="R2B1 membership",
            editorial_state="published",
            published_at=utcnow(),
        )
        session.add(group)
        await session.flush()
        session.add_all(
            [
                CataloguePresentationGroupItem(
                    presentation_group_id=group.id,
                    catalogue_item_id=item.id,
                    ordinal=ordinal,
                )
                for ordinal, item in enumerate((valid, draft_item, invalid_parent), start=1)
            ]
        )
        draft_series_id = draft_series.id
        manufacturer_id = manufacturer.id

    group_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/presentation_group/{group_key}",
        headers=owner_headers,
    )
    assert group_preview.status_code == 200, group_preview.text
    assert group_preview.json()["item_count"] == 1
    assert group_preview.json()["publication_state"] == "unpublished"

    invalid_series = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{draft_series_id}",
        headers=owner_headers,
    )
    assert invalid_series.status_code == 404
    assert invalid_series.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN"

    async with database.sessions.begin() as session:
        manufacturer = await session.get(CatalogueManufacturer, manufacturer_id)
        assert manufacturer is not None
        manufacturer.editorial_state = "draft"
    invalid_manufacturer = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}",
        headers=owner_headers,
    )
    assert invalid_manufacturer.status_code == 404


@pytest.mark.integration
async def test_public_snapshot_preserves_unchanged_member_but_denies_new_and_removed_members(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, readiness_fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name="Stable published member",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert published.status_code == 200, published.text
    assert published.json()["publication_state"] == "active"

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        mutation = CatalogueMutationService(session)
        new_item = await mutation.create_item(
            manufacturer_id=item.manufacturer_id,
            series_id=series_id,
            name="New unpublished-through-cohort member",
        )
        other_series = await mutation.resolve_or_create_series(
            item.manufacturer_id, "Replacement scope"
        )
        new_item_id = new_item.id
        other_series_id = other_series.id

    changed = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}",
        headers=owner_headers,
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["publication_state"] == "update_required"
    assert changed.json()["published"] is False
    assert (
        len((await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()["items"])
        == 1
    )
    assert (await owner.get(f"/api/v1/catalogue/media/items/{new_item_id}/gallery")).json()[
        "items"
    ] == []

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        item.series_id = other_series_id
        item.lock_version += 1
    removed = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert removed.status_code == 200
    assert removed.json()["items"] == []


@pytest.mark.integration
async def test_publish_requires_current_fingerprint_and_republication_keeps_history(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, readiness_fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name="Fingerprint publication member",
    )
    stale = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": "0" * 64},
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_COHORT_STALE"

    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert published.status_code == 200, published.text
    repeated = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert repeated.status_code == 200
    async with database.sessions() as session:
        publications = (
            await session.scalars(
                select(CatalogueMediaCohortPublication).where(
                    CatalogueMediaCohortPublication.scope_kind == "series",
                    CatalogueMediaCohortPublication.scope_key == str(series_id),
                )
            )
        ).all()
        assert len(publications) == 1

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/unpublish",
        headers=owner_headers,
        json={"reason": "Explicit R2B.1 revocation test"},
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["publication_state"] == "revoked"
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []

    republished = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": readiness_fingerprint},
    )
    assert republished.status_code == 200, republished.text
    async with database.sessions() as session:
        publications = (
            await session.scalars(
                select(CatalogueMediaCohortPublication).where(
                    CatalogueMediaCohortPublication.scope_kind == "series",
                    CatalogueMediaCohortPublication.scope_key == str(series_id),
                )
            )
        ).all()
        assert len(publications) == 2
        assert sum(row.revoked_at is None for row in publications) == 1


@pytest.mark.integration
async def test_parallel_publish_and_selection_never_create_a_partial_or_stale_public_projection(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, readiness_fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name="Concurrent publication member",
    )
    alternative = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("blue"),
    )
    await _approve_candidate(reviewer, reviewer_headers, alternative)

    publish_response, selection_response = await asyncio.gather(
        owner.post(
            f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": readiness_fingerprint},
        ),
        reviewer.post(
            f"/api/v1/catalogue/review/media/{alternative['id']}/select",
            headers=reviewer_headers,
            json={},
        ),
    )
    assert selection_response.status_code == 200, selection_response.text
    assert publish_response.status_code in {200, 409}, publish_response.text
    if publish_response.status_code == 409:
        assert publish_response.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_COHORT_STALE"

    async with database.sessions() as session:
        active_publications = (
            await session.scalars(
                select(CatalogueMediaCohortPublication).where(
                    CatalogueMediaCohortPublication.scope_kind == "series",
                    CatalogueMediaCohortPublication.scope_key == str(series_id),
                    CatalogueMediaCohortPublication.revoked_at.is_(None),
                )
            )
        ).all()
        snapshot_count = await session.scalar(
            select(func.count()).select_from(CatalogueMediaCohortPublicationItem)
        )
        assert len(active_publications) in {0, 1}
        assert snapshot_count == len(active_publications)
        active_selection = await session.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id == item_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
        assert active_selection is not None
        assert active_selection.catalogue_media_id == UUID(str(alternative["id"]))
    gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert gallery.status_code == 200
    assert gallery.json()["items"] == []


@pytest.mark.integration
async def test_shared_catalogue_media_requires_rights_review_and_stays_private_domain(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "photo.jpg", "media_type": "image/jpeg"},
    )
    assert intent.status_code == 201
    media_id = intent.json()["submission"]["id"]
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg()
    unconfirmed = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={"rights_basis": "own_work", "rights_confirmed": False},
    )
    assert unconfirmed.status_code == 422
    finalized = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={
            "rights_basis": "own_work",
            "rights_confirmed": True,
            "caption": "Factory execution",
        },
    )
    assert finalized.status_code == 200
    repeat = await collector.post(
        f"/api/v1/catalogue/media/{media_id}/finalize",
        headers=collector_headers,
        json={
            "rights_basis": "own_work",
            "rights_confirmed": True,
            "caption": "Factory execution",
        },
    )
    assert repeat.status_code == 200
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "process_catalogue_media")
            )
        ) == 1
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=UUID(media_id),
        submitter_user_id=await _submitter_id(database, UUID(media_id)),
    )
    assert result == "catalogue-media-pending-review"

    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    normal_review = await collector.get("/api/v1/catalogue/review/media/queue")
    assert normal_review.status_code == 200
    self_review = await collector.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=collector_headers,
        json={
            "review_fingerprint": "0" * 64,
            "reason": "A submitter cannot review their own image",
        },
    )
    assert self_review.status_code == 409
    queue = await reviewer.get("/api/v1/catalogue/review/media/queue")
    assert queue.status_code == 200 and queue.json()["total"] == 1
    pending = queue.json()["items"][0]
    assert pending["rights_basis"] == "own_work"
    assert pending["rights_declaration_version"] == "catalogue-media-rights-v1"
    assert pending["submitter_email"] == "catalogue-media-collector@example.com"
    assert "storage_key" not in str(pending)
    stale = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/approve",
        headers=reviewer_headers,
        json={"review_fingerprint": "0" * 64, "reason": "Stale review attempt"},
    )
    assert stale.status_code == 409
    other_user_detail = await reviewer.get(
        f"/api/v1/catalogue/media/submissions/{media_id}", headers=reviewer_headers
    )
    assert other_user_detail.status_code == 404
    await _approve_primary(reviewer, reviewer_headers, pending)

    catalogue = await collector.get(f"/api/v1/catalogue/items/{item_id}")
    assert catalogue.status_code == 200
    assert catalogue.json()["primary_image"] is None
    gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert gallery.json()["items"] == []
    approved_queue = await reviewer.get(
        "/api/v1/catalogue/review/media/queue", params={"view": "approved"}
    )
    assert approved_queue.status_code == 200
    approved_row = next(row for row in approved_queue.json()["items"] if row["id"] == media_id)
    assert {row["kind"] for row in approved_row["derivatives"]} == {
        "thumbnail",
        "gallery",
        "detail",
    }
    hidden = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/hide",
        headers=reviewer_headers,
        json={"reason": "Temporary rights review"},
    )
    assert hidden.status_code == 200 and hidden.json()["status"] == "hidden"
    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    restored = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media_id}/unhide",
        headers=reviewer_headers,
        json={},
    )
    assert restored.status_code == 200 and restored.json()["is_primary"] is False
    with Image.open(
        BytesIO(
            next(
                body
                for key, body in storage.objects.items()
                if key.startswith("catalogue-media/derivatives/") and key.endswith("detail.webp")
            )
        )
    ) as derivative:
        assert not derivative.getexif()
    async with database.sessions() as session:
        assert int(await session.scalar(select(func.count()).select_from(Media)) or 0) == 0
        actions = set(
            await session.scalars(
                select(AuditEvent.action).where(AuditEvent.resource_id == UUID(media_id))
            )
        )
        assert {
            "catalogue_media.upload_intent_created",
            "catalogue_media.submitted",
            "catalogue_media.approved",
            "catalogue_media.primary_changed",
            "catalogue_media.hidden",
            "catalogue_media.unhidden",
        } <= actions


@pytest.mark.integration
async def test_review_queue_excludes_inactive_illustrations_orders_and_filters_actionable_rows(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    exact_item = await _catalogue_item(database, "Exact release")
    base_item = await _catalogue_item(database, "Base release")
    base_second_item = await _catalogue_item(database, "Base second release")
    inactive_item = await _catalogue_item(database, "Historical release")
    exact_media = await _submit(
        collector, database, settings, storage, collector_headers, exact_item, _jpeg("red")
    )
    base_media = await _submit(
        collector, database, settings, storage, collector_headers, base_item, _jpeg("blue")
    )
    inactive_media = await _submit(
        collector, database, settings, storage, collector_headers, inactive_item, _jpeg("green")
    )
    await _attach_illustration_candidate(
        database,
        media_id=UUID(str(exact_media["id"])),
        item_ids=[exact_item],
        prototype_key="fixture:exact",
        canonical_name="UAZ-452",
        granularity="exact_modification",
        aliases=["УАЗ-452"],
        correction_kind="orientation",
    )
    await _attach_illustration_candidate(
        database,
        media_id=UUID(str(base_media["id"])),
        item_ids=[base_item, base_second_item],
        prototype_key="fixture:base",
        canonical_name="A base prototype",
        granularity="base_vehicle",
        attempt_number=2,
        warning="Inspect the grille",
        correction_kind="binding_mismatch",
    )
    await _attach_illustration_candidate(
        database,
        media_id=UUID(str(inactive_media["id"])),
        item_ids=[],
        prototype_key="fixture:superseded",
        canonical_name="Superseded prototype",
        granularity="exact_modification",
    )

    queue = await reviewer.get(
        "/api/v1/catalogue/review/media/queue?page_size=50", headers=reviewer_headers
    )
    assert queue.status_code == 200, queue.text
    payload = queue.json()
    assert payload["total"] == 2
    assert [row["id"] for row in payload["items"]] == [base_media["id"], exact_media["id"]]
    rows_by_id = {row["id"]: row for row in payload["items"]}
    exact_evidence = rows_by_id[exact_media["id"]]["illustration_evidence"]
    assert exact_evidence["display_name"] == "UAZ-452"
    assert exact_evidence["display_names"] == {"ru": "УАЗ-452", "en": "UAZ-452"}
    assert exact_evidence["correction_kind"] == "orientation"
    assert exact_evidence["correction_reason"] == "Fixture correction reason"
    async with database.sessions.begin() as session:
        reviewer_user = await session.scalar(
            select(User).where(User.email == "catalogue-media-reviewer@example.com")
        )
        assert reviewer_user is not None
        reviewer_user.preferred_locale = "ru"
    russian_queue = await reviewer.get(
        "/api/v1/catalogue/review/media/queue?page_size=50", headers=reviewer_headers
    )
    assert russian_queue.status_code == 200, russian_queue.text
    russian_rows = {row["id"]: row for row in russian_queue.json()["items"]}
    assert russian_rows[exact_media["id"]]["illustration_evidence"]["display_name"] == "УАЗ-452"
    base_evidence = rows_by_id[base_media["id"]]["illustration_evidence"]
    assert base_evidence["catalogue_item_count"] == 2
    assert len(base_evidence["catalogue_items"]) == 2
    assert base_evidence["retry_count"] == 1
    assert base_evidence["final_qa_score"] == 94
    assert base_evidence["qa_warnings"] == ["Inspect the grille"]

    base_only = await reviewer.get(
        "/api/v1/catalogue/review/media/queue?granularity=base_vehicle",
        headers=reviewer_headers,
    )
    warning_only = await reviewer.get(
        "/api/v1/catalogue/review/media/queue?has_qa_warning=true",
        headers=reviewer_headers,
    )
    retry_only = await reviewer.get(
        "/api/v1/catalogue/review/media/queue?retry_used=true",
        headers=reviewer_headers,
    )
    assert [row["id"] for row in base_only.json()["items"]] == [base_media["id"]]
    assert [row["id"] for row in warning_only.json()["items"]] == [base_media["id"]]
    assert [row["id"] for row in retry_only.json()["items"]] == [base_media["id"]]

    async with database.sessions.begin() as session:
        base_job_id = await session.scalar(
            select(CatalogueIllustrationAttempt.illustration_job_id).where(
                CatalogueIllustrationAttempt.catalogue_media_id == UUID(str(base_media["id"]))
            )
        )
        assert base_job_id is not None
        for plan in await session.scalars(
            select(CatalogueIllustrationItemPlan).where(
                CatalogueIllustrationItemPlan.illustration_job_id == base_job_id
            )
        ):
            plan.planning_status = "superseded"
    stale_review = await reviewer.post(
        f"/api/v1/catalogue/review/media/{base_media['id']}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": rows_by_id[base_media["id"]]["review_fingerprint"],
            "reason": "A queued candidate whose plan changed must fail closed",
        },
    )
    assert stale_review.status_code == 409
    assert stale_review.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE"
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(select(func.count()).select_from(CatalogueIllustrationAttempt))
                or 0
            )
            == 3
        )
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMedia)
                    .where(CatalogueMedia.processing_status == "pending_review")
                )
                or 0
            )
            == 3
        )


@pytest.mark.integration
async def test_failed_content_and_expiry_cleanup_remain_unpublished_and_namespaced(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, settings, storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    corrupt_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "not-an-image.jpg", "media_type": "image/jpeg"},
    )
    corrupt_id = UUID(corrupt_intent.json()["submission"]["id"])
    corrupt_key = corrupt_intent.json()["upload"]["fields"]["key"]
    storage.objects[corrupt_key] = b"not an image"
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{corrupt_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    result = await process_catalogue_media(
        database.sessions,
        storage,
        settings,
        media_id=corrupt_id,
        submitter_user_id=collector_id,
    )
    assert result.startswith("rejected:")
    assert (await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []

    expiring = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "expired.jpg", "media_type": "image/jpeg"},
    )
    expiring_id = UUID(expiring.json()["submission"]["id"])
    expiring_key = expiring.json()["upload"]["fields"]["key"]
    storage.objects[expiring_key] = _jpeg("black")
    storage.objects["originals/private-photo"] = b"private"
    expired_at = utcnow() - timedelta(minutes=1)
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, expiring_id, with_for_update=True)
        assert row is not None
        row.upload_expires_at = expired_at
    assert (
        await expire_catalogue_media_upload(
            database.sessions,
            storage,
            media_id=expiring_id,
            submitter_user_id=collector_id,
            expected_expiry=expired_at,
        )
        == "catalogue-media-upload-expired"
    )
    assert expiring_key not in storage.objects
    assert storage.objects["originals/private-photo"] == b"private"


@pytest.mark.integration
async def test_expiry_defers_while_processing_job_is_recoverable(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, _reviewer, database, _settings, storage = catalogue_media_context
    collector_headers, _reviewer_headers, collector_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "recoverable.jpg", "media_type": "image/jpeg"},
    )
    media_id = UUID(intent.json()["submission"]["id"])
    key = intent.json()["upload"]["fields"]["key"]
    storage.objects[key] = _jpeg("white")
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{media_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    expired_at = utcnow() - timedelta(minutes=1)
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id, with_for_update=True)
        assert row is not None
        row.upload_expires_at = expired_at
    with pytest.raises(CatalogueMediaError, match="CATALOGUE_MEDIA_PROCESSING_RECOVERABLE"):
        await expire_catalogue_media_upload(
            database.sessions,
            storage,
            media_id=media_id,
            submitter_user_id=collector_id,
            expected_expiry=expired_at,
        )
    assert key in storage.objects


@pytest.mark.integration
async def test_rights_validation_exact_duplicate_and_withdrawal(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database)
    source = _jpeg("blue")
    first = await _submit(
        collector, database, settings, storage, collector_headers, item_id, source
    )
    await _approve_primary(reviewer, reviewer_headers, first)
    duplicate = await _submit(
        collector, database, settings, storage, collector_headers, item_id, source
    )
    assert duplicate["status"] == "duplicate"
    assert duplicate["duplicate_of_id"] == first["id"]
    blocked = await reviewer.post(
        f"/api/v1/catalogue/review/media/{duplicate['id']}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": duplicate["review_fingerprint"],
            "reason": "Review exact duplicate",
        },
    )
    assert blocked.status_code == 409
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
    reviewer_rejected = await reviewer.post(
        f"/api/v1/catalogue/review/media/{duplicate['id']}/reject",
        headers=reviewer_headers,
        json={
            "review_fingerprint": duplicate["review_fingerprint"],
            "reason": "Exact byte duplicate",
        },
    )
    assert reviewer_rejected.status_code == 403
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = True
    rejected = await reviewer.post(
        f"/api/v1/catalogue/review/media/{duplicate['id']}/reject",
        headers=reviewer_headers,
        json={
            "review_fingerprint": duplicate["review_fingerprint"],
            "reason": "Exact byte duplicate",
        },
    )
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
    async with database.sessions() as session:
        first_keys = set(
            await session.scalars(
                select(CatalogueMediaDerivative.storage_key).where(
                    CatalogueMediaDerivative.catalogue_media_id == UUID(str(first["id"]))
                )
            )
        )
        duplicate_keys = set(
            await session.scalars(
                select(CatalogueMediaDerivative.storage_key).where(
                    CatalogueMediaDerivative.catalogue_media_id == UUID(str(duplicate["id"]))
                )
            )
        )
    assert first_keys and duplicate_keys and first_keys.isdisjoint(duplicate_keys)
    assert (
        await delete_catalogue_media_objects(
            database.sessions,
            storage,
            media_id=UUID(str(duplicate["id"])),
            submitter_user_id=await _submitter_id(database, UUID(str(duplicate["id"]))),
        )
        == "catalogue-media-objects-deleted"
    )
    assert all(key in storage.objects for key in first_keys)
    assert all(key not in storage.objects for key in duplicate_keys)
    assert (
        await delete_catalogue_media_objects(
            database.sessions,
            storage,
            media_id=UUID(str(duplicate["id"])),
            submitter_user_id=await _submitter_id(database, UUID(str(duplicate["id"]))),
        )
        == "catalogue-media-objects-already-deleted"
    )

    intent = await collector.post(
        f"/api/v1/catalogue/media/items/{item_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "licensed.jpg", "media_type": "image/jpeg"},
    )
    storage.objects[intent.json()["upload"]["fields"]["key"]] = _jpeg("green")
    invalid_licence = await collector.post(
        f"/api/v1/catalogue/media/{intent.json()['submission']['id']}/finalize",
        headers=collector_headers,
        json={"rights_basis": "licensed", "rights_confirmed": True},
    )
    assert invalid_licence.status_code == 422
    withdrawn = await collector.post(
        f"/api/v1/catalogue/media/submissions/{intent.json()['submission']['id']}/withdraw",
        headers=collector_headers,
        json={},
    )
    assert withdrawn.status_code == 200 and withdrawn.json()["status"] == "withdrawn"
    gallery = await collector.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert gallery.json()["items"] == []


@pytest.mark.integration
async def test_catalogue_merge_rewires_media_preserves_primary_and_detects_staleness(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    survivor_id = await _catalogue_item(database, "Merge media model")
    async with database.sessions.begin() as session:
        manufacturer_id = await session.scalar(
            select(CatalogueItem.manufacturer_id).where(CatalogueItem.id == survivor_id)
        )
        mutation = CatalogueMutationService(session)
        duplicate = await mutation.create_item(
            manufacturer_id=manufacturer_id, name="Merge media model"
        )
        duplicate_id = duplicate.id
    survivor_media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        survivor_id,
        _jpeg("red"),
    )
    duplicate_media = await _submit(
        collector,
        database,
        settings,
        storage,
        collector_headers,
        duplicate_id,
        _jpeg("yellow"),
    )
    await _approve_primary(reviewer, reviewer_headers, survivor_media)
    await _approve_primary(reviewer, reviewer_headers, duplicate_media)
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.affected["catalogue_media"] == 1
        assert preview.affected["catalogue_media_approved"] == 1
        stale_fingerprint = preview.preview_sha256
    new_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{duplicate_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "pending.jpg", "media_type": "image/jpeg"},
    )
    assert new_intent.status_code == 201
    pending_id = UUID(new_intent.json()["submission"]["id"])
    storage.objects[new_intent.json()["upload"]["fields"]["key"]] = _jpeg("green")
    assert (
        await collector.post(
            f"/api/v1/catalogue/media/{pending_id}/finalize",
            headers=collector_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
    ).status_code == 200
    assert (
        await process_catalogue_media(
            database.sessions,
            storage,
            settings,
            media_id=pending_id,
            submitter_user_id=await _submitter_id(database, pending_id),
        )
        == "catalogue-media-pending-review"
    )
    pending_before_merge = await collector.get(f"/api/v1/catalogue/media/submissions/{pending_id}")
    old_pending_fingerprint = pending_before_merge.json()["review_fingerprint"]
    async with database.sessions.begin() as session:
        with pytest.raises(CatalogueMergeError, match="CATALOGUE_MERGE_PREVIEW_STALE"):
            await execute_catalogue_merge(
                session,
                survivor_item_id=survivor_id,
                duplicate_item_id=duplicate_id,
                reviewer_user_id=reviewer_id,
                reason="Same reviewed identity",
                expected_preview_sha256=stale_fingerprint,
            )
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        result = await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=reviewer_id,
            reason="Same reviewed identity",
            expected_preview_sha256=preview.preview_sha256,
        )
        assert result.canonical_survivor_id == survivor_id
    async with database.sessions() as session:
        rows = list(
            await session.scalars(
                select(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == survivor_id)
                .order_by(CatalogueMedia.created_at)
            )
        )
        assert len(rows) == 3
        assert sum(row.is_primary for row in rows) == 1
        assert next(row for row in rows if row.id == UUID(survivor_media["id"])).is_primary
        pending = next(row for row in rows if row.id == pending_id)
        assert pending.processing_status == "pending_review"
        assert pending.original_target_catalogue_item_id == duplicate_id
        assert pending.review_fingerprint is not None
        assert pending.review_fingerprint.hex() != old_pending_fingerprint
    old_gallery = await collector.get(f"/api/v1/catalogue/media/items/{duplicate_id}/gallery")
    assert old_gallery.status_code == 200
    assert old_gallery.json()["canonical_catalogue_item_id"] == str(survivor_id)
    assert old_gallery.json()["merged_from_id"] == str(duplicate_id)
    stale_review = await reviewer.post(
        f"/api/v1/catalogue/review/media/{pending_id}/approve",
        headers=reviewer_headers,
        json={
            "review_fingerprint": old_pending_fingerprint,
            "reason": "Pre-merge review must be stale",
        },
    )
    assert stale_review.status_code == 409
    old_id_intent = await collector.post(
        f"/api/v1/catalogue/media/items/{duplicate_id}/upload-intent",
        headers=collector_headers,
        json={"filename": "resolved.jpg", "media_type": "image/jpeg"},
    )
    assert old_id_intent.status_code == 201
    resolved = old_id_intent.json()["submission"]
    assert resolved["target"]["id"] == str(survivor_id)
    assert resolved["target"]["merged_from_id"] == str(duplicate_id)
    assert resolved["original_target_catalogue_item_id"] == str(duplicate_id)


@pytest.mark.integration
async def test_merge_exact_checksum_collision_retains_both_rights_records(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    collector, reviewer, database, settings, storage = catalogue_media_context
    collector_headers, reviewer_headers, _collector_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    survivor_id = await _catalogue_item(database, "Collision model")
    async with database.sessions.begin() as session:
        manufacturer_id = await session.scalar(
            select(CatalogueItem.manufacturer_id).where(CatalogueItem.id == survivor_id)
        )
        duplicate = await CatalogueMutationService(session).create_item(
            manufacturer_id=manufacturer_id, name="Collision model"
        )
        duplicate_id = duplicate.id
    source = _jpeg("purple")
    first = await _submit(
        collector, database, settings, storage, collector_headers, survivor_id, source
    )
    second = await _submit(
        collector, database, settings, storage, collector_headers, duplicate_id, source
    )
    await _approve_primary(reviewer, reviewer_headers, first)
    await _approve_primary(reviewer, reviewer_headers, second)
    async with database.sessions.begin() as session:
        preview = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert preview.affected["catalogue_media_exact_collisions"] == 1
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=reviewer_id,
            reason="Same model and image evidence",
            expected_preview_sha256=preview.preview_sha256,
        )
    async with database.sessions() as session:
        rows = list(
            await session.scalars(
                select(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == survivor_id)
                .order_by(CatalogueMedia.created_at)
            )
        )
        assert len(rows) == 2
        assert rows[0].processing_status == "approved"
        assert rows[1].processing_status == "duplicate"
        assert rows[1].duplicate_of_id == rows[0].id
        assert rows[0].rights_basis == rows[1].rights_basis == "own_work"
        assert (
            int(
                await session.scalar(select(func.count()).select_from(CatalogueMediaDerivative))
                or 0
            )
            == 6
        )


async def _ready_manual_item_publication(
    owner: AsyncClient,
    database: Database,
    settings: Settings,
    storage: MemoryStorage,
    owner_headers: dict[str, str],
    *,
    name: str,
    colour: str,
    content_kind: str = "photograph",
    prototype_granularity: str | None = None,
    rights: dict[str, object] | None = None,
    existing_item_id: UUID | None = None,
) -> tuple[UUID, dict[str, object], dict[str, object]]:
    item_id = existing_item_id or await _catalogue_item(database, name)
    media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg(colour),
        rights=rights,
        content_kind=content_kind,
        prototype_granularity=prototype_granularity,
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
    preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["ready"] is True
    assert preview.json()["publication_state"] == "unpublished"
    return item_id, media, preview.json()


@pytest.mark.integration
async def test_owner_catalogue_upload_has_no_daily_cap_and_keeps_limits_and_replay(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    target = await _catalogue_item(database, "Upload limit target")
    history = await _catalogue_item(database, "Upload limit history")
    quick_target = await _catalogue_item(database, "Quick upload limit target")

    def submission(item_id: UUID, processing_status: CatalogueMediaStatus) -> CatalogueMedia:
        media_id = uuid4()
        return CatalogueMedia(
            id=media_id,
            original_target_catalogue_item_id=item_id,
            catalogue_item_id=item_id,
            submitter_user_id=owner_id,
            quarantine_storage_key=f"synthetic-uploads/{media_id}",
            original_filename="test.jpg",
            declared_media_type="image/jpeg",
            processing_status=processing_status,
            upload_expires_at=utcnow() + timedelta(hours=1),
        )

    async with database.sessions.begin() as session:
        session.add_all(
            [submission(history, CatalogueMediaStatus.FAILED) for _ in range(51)]
            + [
                submission(target, CatalogueMediaStatus.AWAITING_UPLOAD)
                for _ in range(settings.media_max_photos_per_item - 1)
            ]
        )
        reviewer_account = await session.get(User, reviewer_id)
        assert reviewer_account is not None
        reviewer_account.is_owner_admin = False

    path = f"/api/v1/catalogue/media/items/{target}/upload-intent"
    upload = {"filename": "test.jpg", "media_type": "image/jpeg", "client_request_id": str(uuid4())}
    denied = await reviewer.post(path, headers=reviewer_headers, json=upload)
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "CATALOGUE_MEDIA_USER_UPLOAD_DISABLED"
    created = await owner.post(path, headers=owner_headers, json=upload)
    assert created.status_code == 201, created.text
    replay = await owner.post(path, headers=owner_headers, json=upload)
    assert replay.status_code == 201, replay.text
    assert created.json()["submission"]["id"] == replay.json()["submission"]["id"]
    assert created.json()["upload"]["fields"]["key"] == replay.json()["upload"]["fields"]["key"]
    exhausted = await owner.post(
        path, headers=owner_headers, json={**upload, "client_request_id": str(uuid4())}
    )
    assert exhausted.status_code == 409
    assert exhausted.json()["detail"]["code"] == "CATALOGUE_MEDIA_ACTIVE_CANDIDATE_LIMIT_REACHED"

    media_id = created.json()["submission"]["id"]
    await storage.put(
        key=created.json()["upload"]["fields"]["key"], body=_jpeg(), content_type="image/jpeg"
    )
    for _ in range(2):
        completed = await owner.post(
            f"/api/v1/catalogue/media/{media_id}/finalize",
            headers=owner_headers,
            json={"rights_basis": "own_work", "rights_confirmed": True},
        )
        assert completed.status_code == 200, completed.text
        assert completed.json()["id"] == media_id
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMedia)
                .where(CatalogueMedia.catalogue_item_id == target)
            )
            == settings.media_max_photos_per_item
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "process_catalogue_media")
            )
            == 1
        )
        item = await session.get(CatalogueItem, quick_target)
        assert item is not None
        lock_version = item.lock_version
        draft = item.editorial_state == "draft"

    quick_key = str(uuid4())
    quick = await owner.post(
        f"/api/v1/catalogue/media/items/{quick_target}/quick-publish-intents",
        headers=owner_headers,
        json={
            "upload": {**upload, "client_request_id": quick_key},
            "declaration": {"rights_basis": "own_work", "rights_confirmed": True},
            "expected_item_lock_version": lock_version,
            "authorize_record_publication": draft,
            "idempotency_key": quick_key,
        },
    )
    assert quick.status_code == 201, quick.text


@pytest.mark.integration
@pytest.mark.parametrize("historical", [True, False])
async def test_manual_illustration_recheck_only_allows_legacy_bytes_from_before_rollout(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
    monkeypatch: pytest.MonkeyPatch,
    historical: bool,
) -> None:
    owner, _, database, settings, storage = catalogue_media_context
    headers, _, _, _ = await _authenticate(catalogue_media_context)
    original_renderer = catalogue_media.process_image
    with monkeypatch.context() as patch:
        patch.setattr(
            catalogue_media,
            "process_image",
            lambda data, declared, config, **kwargs: original_renderer(data, declared, config),
        )
        _, media, _ = await _ready_manual_item_publication(
            owner,
            database,
            settings,
            storage,
            headers,
            name="Legacy illustration",
            colour="sienna",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights={
                "rights_basis": "generated",
                "rights_confirmed": True,
                "evidence_note": "Owner prepared a generated illustration.",
            },
        )
    media_id = UUID(str(media["id"]))
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None
        row.caption = "Updated description"
        for d in await session.scalars(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == media_id
            )
        ):
            d.created_at = datetime(2026, 12, 18 if historical else 31, tzinfo=UTC)
    path = f"/api/v1/catalogue/review/media/{media_id}"
    info = (await owner.get(path, headers=headers)).json()
    response = await owner.post(
        f"{path}/technical-recheck",
        headers=headers,
        json={"review_fingerprint": info["technical_recheck_fingerprint"]},
    )
    if historical:
        assert response.status_code == 200, response.text
        assert response.json()["technical_recheck_required"] is False
    else:
        assert response.status_code == 409, response.text
        assert (
            response.json()["detail"]["code"] == "CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH"
        )


@pytest.mark.integration
async def test_exact_technical_recheck_validates_current_facts_and_leaves_publication_separate(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Exact technical recheck evidence",
        colour="teal",
    )
    media_id = UUID(str(media["id"]))
    path = f"/api/v1/catalogue/review/media/{media_id}"
    review_detail = f"/api/v1/catalogue/review/illustrations/items/{item_id}"
    publication = f"{review_detail}/publication"
    original_decision = (await owner.get(review_detail, headers=owner_headers)).json()["decision"]

    async def recheck_token() -> str:
        response = await owner.get(path, headers=owner_headers)
        assert response.status_code == 200, response.text
        assert response.json()["technical_recheck_required"] is True
        token = response.json()["technical_recheck_fingerprint"]
        assert isinstance(token, str)
        return token

    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None
        stored = row.review_fingerprint
        reviewed_at = row.reviewed_at
        assert row.original_storage_key
        original_key = row.original_storage_key
        detail_key = await session.scalar(
            select(CatalogueMediaDerivative.storage_key).where(
                CatalogueMediaDerivative.catalogue_media_id == media_id,
                CatalogueMediaDerivative.kind == "detail",
            )
        )
        assert detail_key
        row.caption = "Changed rights declaration text"
        reviewer_account = await session.get(User, reviewer_id)
        assert reviewer_account is not None
        reviewer_account.is_owner_admin = False

    blocked = await owner.get(publication, headers=owner_headers)
    assert blocked.json()["blockers"] == ["media_review_stale", "canonical_review_stale"]
    refused = await owner.post(
        f"{publication}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": blocked.json()["readiness_fingerprint"]},
    )
    assert refused.status_code == 409
    repeated_approval = await owner.post(
        f"{path}/approve",
        headers=owner_headers,
        json={"review_fingerprint": media["review_fingerprint"], "reason": "Old review"},
    )
    assert repeated_approval.status_code == 409
    assert repeated_approval.json()["detail"]["code"] == "CATALOGUE_MEDIA_REVIEW_STALE"

    token = await recheck_token()
    denied = await reviewer.post(
        f"{path}/technical-recheck",
        headers=reviewer_headers,
        json={"review_fingerprint": token},
    )
    assert denied.status_code == 403
    for key in (original_key, detail_key):
        original = storage.objects[key]
        storage.objects[key] = bytes([original[0] ^ 1]) + original[1:]
        mismatch = await owner.post(
            f"{path}/technical-recheck",
            headers=owner_headers,
            json={"review_fingerprint": token},
        )
        assert mismatch.status_code == 409, mismatch.text
        assert (
            mismatch.json()["detail"]["code"] == "CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH"
        )
        storage.objects[key] = original
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None and row.review_fingerprint == stored
        row.caption = "Current rights declaration text"
    outdated = await owner.post(
        f"{path}/technical-recheck", headers=owner_headers, json={"review_fingerprint": token}
    )
    assert outdated.status_code == 409, outdated.text
    assert outdated.json()["detail"]["code"] == "CATALOGUE_MEDIA_REVIEW_STALE"

    token = await recheck_token()
    for _ in range(2):
        finished = await owner.post(
            f"{path}/technical-recheck", headers=owner_headers, json={"review_fingerprint": token}
        )
        assert finished.status_code == 200, finished.text
        assert finished.json()["technical_recheck_required"] is False
        assert finished.json()["status"] == "approved"

    still_private = await reviewer.get(f"/api/v1/catalogue/items/{item_id}")
    assert still_private.status_code == 200
    assert still_private.json()["primary_image"] is None
    ready = await owner.get(publication, headers=owner_headers)
    assert ready.json()["ready"] is True
    assert ready.json()["publication_state"] == "unpublished"
    assert ready.json()["selected_media_id"] == preview["selected_media_id"]
    assert (await owner.get(review_detail, headers=owner_headers)).json()[
        "decision"
    ] == original_decision
    async with database.sessions() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None and row.review_fingerprint == review_fingerprint(row)
        assert row.content_sha256 is not None
        assert row.reviewed_at == reviewed_at
        events = list(
            await session.scalars(
                select(AuditEvent).where(
                    AuditEvent.resource_id == media_id,
                    AuditEvent.action == "catalogue_media.technical_rechecked",
                )
            )
        )
        assert len(events) == 1
        assert events[0].actor_user_id == owner_id
        assert events[0].metadata_json["object_sha256"] == {
            "original": row.content_sha256.hex(),
            **{
                kind: hashlib.sha256(storage.objects[key]).hexdigest()
                for kind, key in (
                    await session.execute(
                        select(
                            CatalogueMediaDerivative.kind, CatalogueMediaDerivative.storage_key
                        ).where(CatalogueMediaDerivative.catalogue_media_id == media_id)
                    )
                ).all()
            },
        }
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueMediaItemPublication))
            == 0
        )

    published = await owner.post(
        f"{publication}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": ready.json()["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    detail = await reviewer.get(f"/api/v1/catalogue/items/{item_id}")
    assert detail.json()["primary_image"]["media_id"] == str(media_id)

    # Even restoring precisely the fingerprint recorded in an active checkpoint may
    # not resurrect that checkpoint through technical review.
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, media_id)
        assert row is not None
        row.review_fingerprint = stored
    conflict = await owner.post(
        f"{path}/technical-recheck",
        headers=owner_headers,
        json={"review_fingerprint": await recheck_token()},
    )
    assert conflict.status_code == 409, conflict.text
    assert (
        conflict.json()["detail"]["code"]
        == "CATALOGUE_MEDIA_TECHNICAL_RECHECK_PUBLICATION_CONFLICT"
    )
    detail = await reviewer.get(f"/api/v1/catalogue/items/{item_id}")
    assert detail.json()["primary_image"] is None


@pytest.mark.integration
async def test_technical_recheck_cannot_restore_a_legacy_cohort_image(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name="Legacy recheck publication conflict",
    )
    cohort = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": fingerprint},
    )
    assert cohort.status_code == 200, cohort.text
    public_path = f"/api/v1/catalogue/items/{item_id}"
    before = (await owner.get(public_path)).json()["primary_image"]
    media_id = before["media_id"]
    async with database.sessions.begin() as session:
        row = await session.get(CatalogueMedia, UUID(media_id))
        assert row is not None
        row.caption = "Current declaration"
    assert (await owner.get(public_path)).json()["primary_image"] is None
    review_path = f"/api/v1/catalogue/review/media/{media_id}"
    review = (await owner.get(review_path, headers=owner_headers)).json()
    assert review["technical_recheck_required"] is True
    conflict = await owner.post(
        f"{review_path}/technical-recheck",
        headers=owner_headers,
        json={"review_fingerprint": review["technical_recheck_fingerprint"]},
    )
    assert conflict.status_code == 409, conflict.text
    assert (
        conflict.json()["detail"]["code"]
        == "CATALOGUE_MEDIA_TECHNICAL_RECHECK_PUBLICATION_CONFLICT"
    )
    assert (await owner.get(public_path)).json()["primary_image"] is None


@pytest.mark.integration
async def test_item_publication_materializes_legacy_primary_selection_idempotently(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Legacy primary item checkpoint")
    media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("purple"),
    )
    await _approve_primary(owner, owner_headers, media)
    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=owner_headers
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
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueItemMediaSelection)
                    .where(CatalogueItemMediaSelection.catalogue_item_id == item_id)
                )
                or 0
            )
            == 0
        )
    preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert preview.json()["ready"] is True
    for _attempt in range(2):
        published = await owner.post(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": preview.json()["readiness_fingerprint"]},
        )
        assert published.status_code == 200, published.text
        assert published.json()["publication_state"] == "active"
    async with database.sessions() as session:
        selection_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItemMediaSelection)
                .where(CatalogueItemMediaSelection.catalogue_item_id == item_id)
            )
            or 0
        )
        publication_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
            )
            or 0
        )
    assert selection_count == publication_count == 1


@pytest.mark.integration
async def test_manual_item_publication_needs_no_factory_and_enforces_owner_media_writes(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Manual publication without factory",
        colour="teal",
    )
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(select(func.count()).select_from(CatalogueIllustrationJob))
                or 0
            )
            == 0
        )

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_site_admin = True
    reviewer_preview = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=reviewer_headers,
    )
    assert reviewer_preview.status_code == 200
    reviewer_detail = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=reviewer_headers
    )
    assert reviewer_detail.status_code == 200
    reviewer_decision = await reviewer.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=reviewer_headers,
        json={
            "expected_selection_fingerprint": reviewer_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": reviewer_detail.json()["item_lock_version"],
            "decision": "replacement_required",
            "comment": "Reviewer must remain read-only.",
        },
    )
    assert reviewer_decision.status_code == 403
    reviewer_publish = await reviewer.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=reviewer_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert reviewer_publish.status_code == 403
    reviewer_reject = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media['id']}/reject",
        headers=reviewer_headers,
        json={
            "review_fingerprint": media["review_fingerprint"],
            "reason": "Reviewer media rejection must be forbidden.",
        },
    )
    assert reviewer_reject.status_code == 403
    # The retired standalone flag cannot initiate a factory action.
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_site_admin = False
        reviewer_user.is_catalogue_reviewer = True
    reviewer_factory_action = await reviewer.post(
        f"/api/v1/catalogue/review/media/{media['id']}/illustration-action",
        headers=reviewer_headers,
        json={
            "review_fingerprint": media["review_fingerprint"],
            "reason": "Reviewer factory routing must be forbidden.",
            "action": "regenerate",
        },
    )
    assert reviewer_factory_action.status_code == 403

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_site_admin = False
    ordinary_preview = await reviewer.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=reviewer_headers,
    )
    assert ordinary_preview.status_code == 403

    stale = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": "0" * 64},
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE"
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    assert published.json()["publication_state"] == "active"
    assert published.json()["public_projection_available"] is True
    repeated = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert repeated.status_code == 200
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count()).select_from(CatalogueMediaItemPublication)
                )
                or 0
            )
            == 1
        )

    owner_cookies = dict(owner.cookies)
    owner.cookies.clear()
    guest_admin = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication"
    )
    guest_detail = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    owner.cookies.update(owner_cookies)
    assert guest_admin.status_code == 401
    assert guest_detail.status_code == 200
    assert guest_detail.json()["primary_image"] is not None
    assert "storage_key" not in str(guest_detail.json())
    public_detail = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert public_detail.status_code == 200
    assert public_detail.json()["primary_image"] is not None
    assert "storage_key" not in str(public_detail.json())
    assert "reviewer_user_id" not in str(public_detail.json())


@pytest.mark.integration
async def test_item_replacement_stages_old_public_image_then_cuts_over_append_only(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, original, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Safe staged replacement",
        colour="navy",
    )
    first = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert first.status_code == 200, first.text

    # A changed suitability decision for the published bytes fails closed until a new checkpoint.
    published_detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=owner_headers
    )
    replacement_required = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": published_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": published_detail.json()["item_lock_version"],
            "decision": "replacement_required",
            "comment": "The currently published execution is no longer suitable.",
        },
    )
    assert replacement_required.status_code == 200
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    restored_suitability = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": published_detail.json()["selection"][
                "selection_fingerprint"
            ],
            "expected_item_lock_version": published_detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert restored_suitability.status_code == 200
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    restored_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert restored_preview.json()["publication_state"] == "update_required"
    restored_publication = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": restored_preview.json()["readiness_fingerprint"]},
    )
    assert restored_publication.status_code == 200

    # Publication freezes rights-review and derivative evidence as well as the selected bytes.
    async with database.sessions.begin() as session:
        published_media = await session.get(CatalogueMedia, UUID(str(original["id"])))
        assert published_media is not None
        published_media.evidence_note = "Uncheckpointed provenance mutation"
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    async with database.sessions.begin() as session:
        published_media = await session.get(CatalogueMedia, UUID(str(original["id"])))
        assert published_media is not None
        published_media.evidence_note = None
        derivative = await session.scalar(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == published_media.id,
                CatalogueMediaDerivative.kind == "gallery",
            )
        )
        assert derivative is not None
        original_derivative_key = derivative.storage_key
        derivative.storage_key = f"{original_derivative_key}-uncheckpointed"
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    async with database.sessions.begin() as session:
        derivative = await session.scalar(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == UUID(str(original["id"])),
                CatalogueMediaDerivative.kind == "gallery",
            )
        )
        assert derivative is not None
        derivative.storage_key = original_derivative_key
    assert (
        len((await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()["items"])
        == 1
    )

    alternative = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("orange"),
    )
    await _approve_candidate(owner, owner_headers, alternative)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{alternative['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200
    staged = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert staged.status_code == 200
    assert staged.json()["publication_state"] == "replacement_staged"
    assert staged.json()["public_projection_available"] is True
    assert staged.json()["published_media_id"] == original["id"]
    assert staged.json()["selected_media_id"] == alternative["id"]
    assert "suitability_missing" in staged.json()["blockers"]
    staged_gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert staged_gallery.status_code == 200
    assert staged_gallery.json()["items"][0]["id"] == original["id"]

    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=owner_headers
    )
    suitable = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": detail.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": detail.json()["item_lock_version"],
            "decision": "suitable",
        },
    )
    assert suitable.status_code == 200, suitable.text
    replacement_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert replacement_preview.json()["ready"] is True
    cutover = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={
            "expected_readiness_fingerprint": replacement_preview.json()["readiness_fingerprint"]
        },
    )
    assert cutover.status_code == 200, cutover.text
    assert cutover.json()["publication_state"] == "active"
    cutover_gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert cutover_gallery.json()["items"][0]["id"] == alternative["id"]

    authored = await owner.get(
        f"/api/v1/catalogue/authoring/items/{item_id}", headers=owner_headers
    )
    changed_facts = await owner.patch(
        f"/api/v1/catalogue/authoring/items/{item_id}",
        headers=owner_headers,
        json={
            "expected_lock_version": authored.json()["lock_version"],
            "prototype_model": "Corrected prototype identity",
        },
    )
    assert changed_facts.status_code == 200, changed_facts.text
    changed_status = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert changed_status.json()["publication_state"] == "update_required"
    assert changed_status.json()["public_projection_available"] is False
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "Explicit per-item withdrawal"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["publication_state"] == "revoked"
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    repeated_revoke = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "Repeated request is idempotent"},
    )
    assert repeated_revoke.status_code == 200
    async with database.sessions() as session:
        events = list(
            await session.scalars(
                select(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
                .order_by(CatalogueMediaItemPublication.event_number)
            )
        )
    assert [event.event_type for event in events] == [
        "published",
        "published",
        "published",
        "revoked",
    ]


@pytest.mark.integration
async def test_item_publication_overrides_but_preserves_historical_cohort_snapshot(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, cohort_fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name="Legacy cohort compatibility",
    )
    cohort_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort_fingerprint},
    )
    assert cohort_publish.status_code == 200, cohort_publish.text
    legacy = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert legacy.status_code == 200
    assert legacy.json()["publication_state"] == "legacy_cohort"
    assert legacy.json()["public_projection_available"] is True

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "Item withdrawal overrides the historical cohort grant"},
    )
    assert revoked.status_code == 200
    assert (await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()[
        "items"
    ] == []
    async with database.sessions() as session:
        cohort = await session.scalar(
            select(CatalogueMediaCohortPublication).where(
                CatalogueMediaCohortPublication.scope_kind == "series",
                CatalogueMediaCohortPublication.scope_key == str(series_id),
                CatalogueMediaCohortPublication.revoked_at.is_(None),
            )
        )
        assert cohort is not None

    item_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    republished = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": item_preview.json()["readiness_fingerprint"]},
    )
    assert republished.status_code == 200, republished.text
    active_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    second_revoke = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "A revocation must invalidate an older publish token"},
    )
    assert second_revoke.status_code == 200
    stale_restore = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": active_preview.json()["readiness_fingerprint"]},
    )
    assert stale_restore.status_code == 409
    assert stale_restore.json()["detail"]["code"] == "CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE"
    post_revoke_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    explicit_restore = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={
            "expected_readiness_fingerprint": post_revoke_preview.json()["readiness_fingerprint"]
        },
    )
    assert explicit_restore.status_code == 200
    cohort_revoke = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/unpublish",
        headers=owner_headers,
        json={"reason": "Per-item publication remains independently authorized"},
    )
    assert cohort_revoke.status_code == 200
    assert (
        len((await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")).json()["items"])
        == 1
    )
    async with database.sessions() as session:
        assert (
            int(
                await session.scalar(
                    select(func.count()).select_from(CatalogueMediaCohortPublicationItem)
                )
                or 0
            )
            == 1
        )


@pytest.mark.integration
async def test_parallel_item_publish_and_selection_is_serialized_without_partial_event(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, _original, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Concurrent item checkpoint",
        colour="green",
    )
    alternative = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("red"),
    )
    await _approve_candidate(owner, owner_headers, alternative)

    publish_response, selection_response = await asyncio.gather(
        owner.post(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
        ),
        owner.post(
            f"/api/v1/catalogue/review/media/{alternative['id']}/select",
            headers=owner_headers,
            json={},
        ),
    )
    assert selection_response.status_code == 200, selection_response.text
    assert publish_response.status_code in {200, 409}, publish_response.text
    if publish_response.status_code == 409:
        assert (
            publish_response.json()["detail"]["code"]
            == "CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE"
        )
    async with database.sessions() as session:
        event_count = int(
            await session.scalar(
                select(func.count())
                .select_from(CatalogueMediaItemPublication)
                .where(CatalogueMediaItemPublication.catalogue_item_id == item_id)
            )
            or 0
        )
    assert event_count == (1 if publish_response.status_code == 200 else 0)
    gallery = await owner.get(f"/api/v1/catalogue/media/items/{item_id}/gallery")
    assert gallery.status_code == 200
    assert len(gallery.json()["items"]) == event_count


@pytest.mark.integration
async def test_review_queue_counts_only_open_work_and_keeps_exact_replacement(
    catalogue_media_context: tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_site_admin = True

    endpoint = "/api/v1/catalogue/review/illustrations/items"
    first_id, first_media, preview = await _ready_manual_item_publication(
        owner, database, settings, storage, owner_headers, name="Queue example", colour="navy"
    )
    ready = await reviewer.get(
        endpoint,
        params={
            "open_work_only": True,
            "q": "Queue example",
            "queue_state": "ready",
            "candidate_source": "manual_upload",
        },
        headers=reviewer_headers,
    )
    assert ready.status_code == 200, ready.text
    assert ready.json()["total"] == 1
    assert [UUID(row["id"]) for row in ready.json()["items"]] == [first_id]
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, first_id)
        assert item is not None
        manufacturer = await session.get(CatalogueManufacturer, item.manufacturer_id)
        assert manufacturer is not None
        manufacturer.display_name_ru = "Издатель проверки"
        manufacturer.display_name_en = "Review publisher in English"
    published = await owner.post(
        f"{endpoint}/{first_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text

    other_id = await _catalogue_item(database, "Queue example waiting for image")
    initial = await reviewer.get(
        endpoint,
        params={"open_work_only": True, "q": "Queue example", "page_size": 1},
        headers={**reviewer_headers, "X-OMA-Locale": "ru"},
    )
    assert initial.status_code == 200, initial.text
    assert initial.json()["total"] == 1
    assert [UUID(row["id"]) for row in initial.json()["items"]] == [other_id]
    assert initial.json()["items"][0]["manufacturer_name"] == "Издатель проверки"

    replacement = await _submit(
        owner, database, settings, storage, owner_headers, first_id, _jpeg("white")
    )
    terminal_alternative = await _submit(
        owner, database, settings, storage, owner_headers, first_id, _jpeg("gray")
    )
    rejected = await owner.post(
        f"/api/v1/catalogue/review/media/{terminal_alternative['id']}/reject",
        headers=owner_headers,
        json={
            "review_fingerprint": terminal_alternative["review_fingerprint"],
            "reason": "Incorrect livery",
        },
    )
    assert rejected.status_code == 200, rejected.text
    during = await reviewer.get(
        endpoint,
        params={
            "open_work_only": True,
            "q": "Queue example",
            "queue_state": "replacement",
            "candidate_source": "manual_upload",
        },
        headers={**reviewer_headers, "X-OMA-Locale": "en"},
    )
    assert during.status_code == 200, during.text
    assert during.json()["total"] == 1
    row = during.json()["items"][0]
    assert row["id"] == str(first_id)
    assert row["manufacturer_name"] == "Review publisher in English"
    assert row["candidate_media_id"] == replacement["id"]
    assert row["image_state"] == "replacement" and row["public_state"] == "published"
    gallery = await owner.get(f"/api/v1/catalogue/media/items/{first_id}/gallery")
    assert [row["id"] for row in gallery.json()["items"]] == [first_media["id"]]

    withdrawn = await owner.post(
        f"/api/v1/catalogue/media/submissions/{replacement['id']}/withdraw",
        headers=owner_headers,
    )
    assert withdrawn.status_code == 200, withdrawn.text
    settled = await reviewer.get(
        endpoint,
        params={"open_work_only": True, "q": "Queue example"},
        headers=reviewer_headers,
    )
    assert settled.status_code == 200, settled.text
    assert settled.json()["total"] == 1
    assert [UUID(row["id"]) for row in settled.json()["items"]] == [other_id]

    unfiltered = await reviewer.get(
        endpoint, params={"q": "Queue example"}, headers=reviewer_headers
    )
    assert unfiltered.status_code == 200, unfiltered.text
    assert unfiltered.json()["total"] == 2
