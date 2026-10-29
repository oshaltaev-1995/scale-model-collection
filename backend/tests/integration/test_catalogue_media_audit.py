"""PostgreSQL acceptance coverage for the bounded CatalogueMedia audit."""

import base64
import json
from datetime import date, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event, select
from tests.integration.test_catalogue import catalogue_context  # noqa: F401
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _catalogue_item,
    _jpeg,
    _ready_manual_item_publication,
    _ready_series_cohort,
    _submit,
    catalogue_media_context,  # noqa: F401
)
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.api.catalogue_media_audit import (
    _derivative_manifest_fingerprint_expression,
    _item_facts_fingerprint_expression,
    _media_review_fingerprint_expression,
)
from scale_model_collection.catalogue_domain import (
    CatalogueMutationService,
    normalize_catalogue_name,
)
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    review_fingerprint,
)
from scale_model_collection.catalogue_media_review import (
    ITEM_PUBLICATION_POLICY_VERSION,
    _derivative_manifest_fingerprint,
    item_facts_fingerprint,
)
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSeries,
    User,
)
from scale_model_collection.security import utcnow


def _raw_cursor(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


async def _owner_and_item(
    client: AsyncClient, database: Database, settings: Settings
) -> tuple[dict[str, str], UUID, UUID]:
    headers = await _register_verify_login(
        client,
        database,
        settings,
        email="media-audit-owner@example.com",
    )
    async with database.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.email == "media-audit-owner@example.com")
        )
        assert owner is not None
        owner.is_owner_admin = True
        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Audit models")
        item = await mutation.create_item(
            manufacturer_id=manufacturer.id,
            name="Audit vehicle",
        )
        item.editorial_state = "published"
        return headers, owner.id, item.id


async def _candidate(
    database: Database,
    *,
    item_id: UUID,
    owner_id: UUID,
    status: str = "awaiting_upload",
    rights_complete: bool = False,
) -> UUID:
    media_id = uuid4()
    now = utcnow()
    async with database.sessions.begin() as session:
        session.add(
            CatalogueMedia(
                id=media_id,
                catalogue_item_id=item_id,
                original_target_catalogue_item_id=item_id,
                submitter_user_id=owner_id,
                quarantine_storage_key=f"catalogue-media/quarantine/audit/{media_id}",
                original_filename="audit.jpg",
                declared_media_type="image/jpeg",
                processing_status=status,
                content_kind="photograph",
                upload_expires_at=now + timedelta(hours=1),
                rights_basis="own_work" if rights_complete else None,
                rights_declaration_version="audit-v1" if rights_complete else None,
                rights_declared_at=now if rights_complete else None,
                rights_confirmed=rights_complete,
            )
        )
    return media_id


@pytest.mark.integration
async def test_owner_reads_exact_candidates_and_attention_without_private_fields(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, owner_id, item_id = await _owner_and_item(client, database, settings)
    first_id = await _candidate(database, item_id=item_id, owner_id=owner_id)
    second_id = await _candidate(
        database,
        item_id=item_id,
        owner_id=owner_id,
        rights_complete=True,
    )

    response = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 50},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert {row["media_id"] for row in body["items"]} == {str(first_id), str(second_id)}
    assert all(row["current_item"]["id"] == str(item_id) for row in body["items"])
    assert all(row["relationship"]["selection_state"] == "unselected" for row in body["items"])
    assert all(row["relationship"]["publication_state"] == "never" for row in body["items"])
    assert "quarantine_storage_key" not in response.text
    assert "permission_reference" not in response.text

    attention = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"view": "attention", "attention_reason": "rights_incomplete"},
    )
    assert attention.status_code == 200, attention.text
    assert [row["media_id"] for row in attention.json()["items"]] == [str(first_id)]
    assert attention.json()["items"][0]["attention_reasons"] == ["rights_incomplete"]

    history = await client.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=headers,
        params={"limit": 50},
    )
    assert history.status_code == 200, history.text
    assert {row["media_id"] for row in history.json()["items"]} == {
        str(first_id),
        str(second_id),
    }
    assert {row["event_type"] for row in history.json()["items"]} == {"media.submitted"}

    first_page = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 1},
    )
    assert first_page.status_code == 200, first_page.text
    first_body = first_page.json()
    assert len(first_body["items"]) == 1
    assert first_body["next_cursor"]
    second_page = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 1, "cursor": first_body["next_cursor"]},
    )
    assert second_page.status_code == 200, second_page.text
    assert len(second_page.json()["items"]) == 1
    assert second_page.json()["items"][0]["media_id"] != first_body["items"][0]["media_id"]
    wrong_context = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={
            "view": "attention",
            "limit": 1,
            "cursor": first_body["next_cursor"],
        },
    )
    assert wrong_context.status_code == 422


@pytest.mark.integration
async def test_media_audit_role_boundary(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    owner_headers, _owner_id, _item_id = await _owner_and_item(client, database, settings)
    assert (
        await client.get("/api/v1/catalogue/review/media/audit", headers=owner_headers)
    ).status_code == 200

    await client.post("/api/v1/auth/logout", headers=owner_headers)
    ordinary_headers = await _register_verify_login(
        client,
        database,
        settings,
        email="media-audit-ordinary@example.com",
    )
    assert (
        await client.get("/api/v1/catalogue/review/media/audit", headers=ordinary_headers)
    ).status_code == 403
    await client.post("/api/v1/auth/logout", headers=ordinary_headers)
    assert (await client.get("/api/v1/catalogue/review/media/audit")).status_code == 401


@pytest.mark.integration
async def test_media_audit_item_lookup_is_exact(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, owner_id, item_id = await _owner_and_item(client, database, settings)
    media_id = await _candidate(database, item_id=item_id, owner_id=owner_id)
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        mutation = CatalogueMutationService(session)
        other = await mutation.create_item(
            manufacturer_id=item.manufacturer_id,
            name="Other audit vehicle",
        )

    exact = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"item_id": str(item_id), "media_id": str(media_id)},
    )
    assert exact.status_code == 200, exact.text
    assert [row["media_id"] for row in exact.json()["items"]] == [str(media_id)]

    unrelated = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"item_id": str(other.id), "media_id": str(media_id)},
    )
    assert unrelated.status_code == 200, unrelated.text
    assert unrelated.json()["items"] == []


@pytest.mark.integration
async def test_media_audit_cursor_is_strict_and_documents_live_membership(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, owner_id, item_id = await _owner_and_item(client, database, settings)
    media_ids = [
        await _candidate(database, item_id=item_id, owner_id=owner_id) for _index in range(3)
    ]
    tied_at = utcnow() - timedelta(minutes=5)
    async with database.sessions.begin() as session:
        rows = list(
            await session.scalars(select(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids)))
        )
        for row in rows:
            row.created_at = tied_at

    seen: list[str] = []
    cursor: str | None = None
    while True:
        response = await client.get(
            "/api/v1/catalogue/review/media/audit",
            headers=headers,
            params={"limit": 1, **({"cursor": cursor} if cursor else {})},
        )
        assert response.status_code == 200, response.text
        seen.extend(row["media_id"] for row in response.json()["items"])
        cursor = response.json()["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len(set(seen)) == 3
    assert set(seen) == {str(media_id) for media_id in media_ids}

    attention_first = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"view": "attention", "limit": 1},
    )
    assert attention_first.status_code == 200, attention_first.text
    valid_cursor = attention_first.json()["next_cursor"]
    assert valid_cursor
    padded = valid_cursor + "=" * (-len(valid_cursor) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded))

    exponent = json.dumps(payload, separators=(",", ":")).replace(
        f'"rank":{payload["rank"]}', '"rank":1e1000'
    )
    exponent_cursor = base64.urlsafe_b64encode(exponent.encode()).decode().rstrip("=")
    oversized_cursor = _raw_cursor({**payload, "rank": 10**100})
    wrong_type_cursor = _raw_cursor({**payload, "rank": True})
    for malformed in (exponent_cursor, oversized_cursor, wrong_type_cursor):
        rejected = await client.get(
            "/api/v1/catalogue/review/media/audit",
            headers=headers,
            params={"view": "attention", "limit": 1, "cursor": malformed},
        )
        assert rejected.status_code == 422
        assert rejected.json()["detail"]["code"] == "CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID"

    for boundary in (
        "0001-01-01T00:00:00+01:00",
        "9999-12-31T23:59:59-01:00",
    ):
        overflow_cursor = _raw_cursor({**payload, "created_at": boundary})
        rejected_cursor = await client.get(
            "/api/v1/catalogue/review/media/audit",
            headers=headers,
            params={"view": "attention", "limit": 1, "cursor": overflow_cursor},
        )
        assert rejected_cursor.status_code == 422, rejected_cursor.text
        assert rejected_cursor.json()["detail"]["code"] == "CATALOGUE_MEDIA_AUDIT_CURSOR_INVALID"

    underflow_date = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"date_from": "0001-01-01T00:00:00+01:00"},
    )
    overflow_date = await client.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=headers,
        params={"date_to": "9999-12-31T23:59:59-01:00"},
    )
    assert underflow_date.status_code == 422, underflow_date.text
    assert overflow_date.status_code == 422, overflow_date.text

    first_media = attention_first.json()["items"][0]["media_id"]
    remaining = next(str(media_id) for media_id in media_ids if str(media_id) != first_media)
    async with database.sessions.begin() as session:
        moved_out = await session.get(CatalogueMedia, UUID(remaining))
        assert moved_out is not None
        moved_out.processing_status = "withdrawn"
    live_next = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"view": "attention", "limit": 1, "cursor": valid_cursor},
    )
    assert live_next.status_code == 200, live_next.text
    assert remaining not in {row["media_id"] for row in live_next.json()["items"]}

    images_before_insert = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 1},
    )
    images_cursor = images_before_insert.json()["next_cursor"]
    assert images_cursor
    inserted_id = await _candidate(database, item_id=item_id, owner_id=owner_id)
    continued = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 50, "cursor": images_cursor},
    )
    assert continued.status_code == 200, continued.text
    assert str(inserted_id) not in {row["media_id"] for row in continued.json()["items"]}
    refreshed = await client.get(
        "/api/v1/catalogue/review/media/audit",
        headers=headers,
        params={"limit": 50},
    )
    assert refreshed.status_code == 200
    assert str(inserted_id) in {row["media_id"] for row in refreshed.json()["items"]}


@pytest.mark.integration
async def test_media_audit_page_query_count_is_fixed_as_candidates_grow(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, owner_id, item_id = await _owner_and_item(client, database, settings)
    await _candidate(database, item_id=item_id, owner_id=owner_id)

    statement_count = 0

    def count_statement(*_args: object, **_kwargs: object) -> None:
        nonlocal statement_count
        statement_count += 1

    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        small = await client.get(
            "/api/v1/catalogue/review/media/audit",
            headers=headers,
            params={"limit": 25},
        )
        small_count = statement_count
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert small.status_code == 200, small.text
    assert len(small.json()["items"]) == 1

    now = utcnow()
    async with database.sessions.begin() as session:
        for index in range(250):
            media_id = uuid4()
            session.add(
                CatalogueMedia(
                    id=media_id,
                    catalogue_item_id=item_id,
                    original_target_catalogue_item_id=item_id,
                    submitter_user_id=owner_id,
                    quarantine_storage_key=f"catalogue-media/quarantine/audit/query-{media_id}",
                    original_filename=f"query-{index}.jpg",
                    declared_media_type="image/jpeg",
                    processing_status="awaiting_upload",
                    content_kind="photograph",
                    upload_expires_at=now + timedelta(hours=1),
                )
            )

    statement_count = 0
    event.listen(database.engine.sync_engine, "before_cursor_execute", count_statement)
    try:
        large = await client.get(
            "/api/v1/catalogue/review/media/audit",
            headers=headers,
            params={"limit": 25},
        )
        large_count = statement_count
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count_statement)
    assert large.status_code == 200, large.text
    assert len(large.json()["items"]) == 25
    assert large.json()["next_cursor"]
    assert large_count == small_count
    assert large_count <= 18


@pytest.mark.integration
async def test_exact_candidate_facts_public_preview_history_and_reviewer_boundary(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, owner_id, reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, first_media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Exact media audit model",
        colour="navy",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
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

    audit = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "limit": 50},
    )
    assert audit.status_code == 200, audit.text
    by_media = {row["media_id"]: row for row in audit.json()["items"]}
    current = by_media[str(first_media["id"])]
    staged = by_media[str(alternative["id"])]
    assert current["relationship"] == {
        **current["relationship"],
        "selection_state": "active",
        "suitability_state": "suitable",
        "publication_state": "current",
        "currently_public": True,
    }
    assert staged["relationship"]["selection_state"] == "unselected"
    assert staged["relationship"]["suitability_state"] == "none"
    assert staged["relationship"]["publication_state"] == "never"
    assert staged["relationship"]["currently_public"] is False
    assert "missing_active_selection" not in staged["attention_reasons"]
    assert current["preview"]["state"] == "available"
    assert staged["preview"]["state"] == "available"

    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{alternative['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
    detail = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}", headers=owner_headers
    )
    assert detail.status_code == 200, detail.text
    rejected_replacement = await owner.put(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/decision",
        headers=owner_headers,
        json={
            "expected_selection_fingerprint": detail.json()["selection"]["selection_fingerprint"],
            "expected_item_lock_version": detail.json()["item_lock_version"],
            "decision": "replacement_required",
            "comment": "Synthetic alternative rejected while the valid image remains public.",
        },
    )
    assert rejected_replacement.status_code == 200, rejected_replacement.text
    after_rejection = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "limit": 50},
    )
    assert after_rejection.status_code == 200, after_rejection.text
    after_by_media = {row["media_id"]: row for row in after_rejection.json()["items"]}
    assert after_by_media[str(first_media["id"])]["relationship"]["currently_public"] is True
    assert after_by_media[str(first_media["id"])]["relationship"]["publication_state"] == "current"
    assert "stale_publication" not in after_by_media[str(first_media["id"])]["attention_reasons"]
    assert "rejected_replacement" in after_by_media[str(alternative["id"])]["attention_reasons"]
    rejected_attention = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "attention_reason": "rejected_replacement",
        },
    )
    assert rejected_attention.status_code == 200, rejected_attention.text
    assert [row["media_id"] for row in rejected_attention.json()["items"]] == [
        str(alternative["id"])
    ]

    current_preview = await owner.get(current["preview"]["url"], headers=owner_headers)
    assert current_preview.status_code == 200
    assert current_preview.headers["cache-control"] == "private, no-store"
    assert current_preview.headers["x-content-type-options"] == "nosniff"

    history = await owner.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=owner_headers,
        params={"item_id": str(item_id), "limit": 50},
    )
    assert history.status_code == 200, history.text
    history_types = {row["event_type"] for row in history.json()["items"]}
    assert {
        "media.submitted",
        "media.approved",
        "media.selected",
        "media.suitability_recorded",
        "publication.item_published",
    }.issubset(history_types)
    assert "quarantine_storage_key" not in history.text
    assert "evidence_note" not in history.text

    other_id = await _catalogue_item(database, "Unrelated preview item")
    unrelated = await owner.get(
        f"/api/v1/catalogue/review/items/{other_id}/timeline/previews/{first_media['id']}",
        headers=owner_headers,
    )
    assert unrelated.status_code == 404

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_owner_admin = False
        reviewer_user.is_catalogue_reviewer = True
    reviewer_audit = await reviewer.get(
        "/api/v1/catalogue/review/media/audit",
        headers=reviewer_headers,
        params={"item_id": str(item_id)},
    )
    reviewer_preview = await reviewer.get(current["preview"]["url"], headers=reviewer_headers)
    assert reviewer_audit.status_code == 200
    assert reviewer_preview.status_code == 200

    async with database.sessions.begin() as session:
        reviewer_user = await session.get(User, reviewer_id)
        assert reviewer_user is not None
        reviewer_user.is_catalogue_reviewer = False
    assert (
        await reviewer.get("/api/v1/catalogue/review/media/audit", headers=reviewer_headers)
    ).status_code == 403

    owner_cookies = dict(owner.cookies)
    owner.cookies.clear()
    assert (await owner.get("/api/v1/catalogue/review/media/audit")).status_code == 401
    owner.cookies.update(owner_cookies)
    assert owner_id


@pytest.mark.integration
async def test_media_audit_publication_filter_attention_and_projection_agree_after_fact_change(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Audit stale item facts",
        colour="navy",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        await CatalogueMutationService(session).update_item_allowlisted(
            item,
            {"colour_name": "Changed after publication"},
        )

    unfiltered = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "media_id": str(media["id"])},
    )
    assert unfiltered.status_code == 200, unfiltered.text
    row = unfiltered.json()["items"][0]
    assert row["relationship"]["publication_state"] == "stale"
    assert row["relationship"]["currently_public"] is False
    assert "stale_publication" in row["attention_reasons"]

    stale_filter = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "item_id": str(item_id),
            "media_id": str(media["id"]),
            "publication": "stale",
        },
    )
    assert stale_filter.status_code == 200, stale_filter.text
    assert [entry["media_id"] for entry in stale_filter.json()["items"]] == [str(media["id"])]

    attention = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "media_id": str(media["id"]),
            "attention_reason": "stale_publication",
        },
    )
    assert attention.status_code == 200, attention.text
    assert [entry["media_id"] for entry in attention.json()["items"]] == [str(media["id"])]


@pytest.mark.integration
async def test_media_audit_suitability_is_stale_when_selected_media_checksum_changes(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, _preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Audit checksum drift",
        colour="teal",
    )
    async with database.sessions.begin() as session:
        media_row = await session.get(CatalogueMedia, UUID(str(media["id"])))
        assert media_row is not None
        media_row.content_sha256 = b"z" * 32

    response = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "media_id": str(media["id"])},
    )
    assert response.status_code == 200, response.text
    assert response.json()["items"][0]["relationship"]["suitability_state"] == "stale"
    assert "stale_suitability" in response.json()["items"][0]["attention_reasons"]

    filtered = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "item_id": str(item_id),
            "media_id": str(media["id"]),
            "suitability": "stale",
        },
    )
    assert filtered.status_code == 200, filtered.text
    assert [entry["media_id"] for entry in filtered.json()["items"]] == [str(media["id"])]


@pytest.mark.integration
async def test_media_audit_classifies_superseded_cohort_media_as_historical_not_stale(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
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
        name="Audit cohort then item publication",
        colour="green",
    )
    cohort_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort_fingerprint},
    )
    assert cohort_publish.status_code == 200, cohort_publish.text
    async with database.sessions() as session:
        old_selection = await session.scalar(
            select(CatalogueItemMediaSelection).where(
                CatalogueItemMediaSelection.catalogue_item_id == item_id,
                CatalogueItemMediaSelection.superseded_at.is_(None),
            )
        )
        assert old_selection is not None
        old_media_id = old_selection.catalogue_media_id

    replacement = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("orange"),
    )
    await _approve_candidate(owner, owner_headers, replacement)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{replacement['id']}/select",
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
    item_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert item_preview.status_code == 200, item_preview.text
    item_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": item_preview.json()["readiness_fingerprint"]},
    )
    assert item_publish.status_code == 200, item_publish.text

    all_rows = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "limit": 50},
    )
    assert all_rows.status_code == 200, all_rows.text
    old_row = next(
        entry for entry in all_rows.json()["items"] if entry["media_id"] == str(old_media_id)
    )
    assert old_row["relationship"]["publication_state"] == "historical"
    assert "stale_publication" not in old_row["attention_reasons"]

    historical = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "historical", "limit": 1},
    )
    assert historical.status_code == 200, historical.text
    assert [entry["media_id"] for entry in historical.json()["items"]] == [str(old_media_id)]


@pytest.mark.integration
async def test_media_audit_preserves_original_identity_through_real_merge_chain(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    duplicate_id = await _catalogue_item(database, "Audit merge vehicle")
    survivor_id = await _catalogue_item(database, "Audit merge vehicle")
    final_survivor_id = await _catalogue_item(database, "Audit merge vehicle")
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
    before = await owner.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=owner_headers,
        params={"item_id": str(duplicate_id), "media_id": str(media["id"]), "limit": 50},
    )
    assert before.status_code == 200, before.text
    immutable_before = {row["event_id"]: row["occurred_at"] for row in before.json()["items"]}
    assert len(immutable_before) >= 2

    async with database.sessions.begin() as session:
        plan = await build_merge_preview(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
        )
        assert plan.executable is True, plan.conflicts
        await execute_catalogue_merge(
            session,
            survivor_item_id=survivor_id,
            duplicate_item_id=duplicate_id,
            reviewer_user_id=owner_id,
            reason="Synthetic media audit merge",
            expected_preview_sha256=plan.preview_sha256,
        )

    moved = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(duplicate_id), "media_id": str(media["id"])},
    )
    assert moved.status_code == 200, moved.text
    moved_row = moved.json()["items"][0]
    assert moved_row["moved_after_merge"] is True
    assert moved_row["original_item"]["id"] == str(duplicate_id)
    assert moved_row["original_item"]["is_tombstone"] is True
    assert moved_row["current_item"]["id"] == str(survivor_id)

    hidden = await owner.post(
        f"/api/v1/catalogue/review/media/{media['id']}/hide",
        headers=owner_headers,
        json={"reason": "Synthetic post-merge moderation"},
    )
    assert hidden.status_code == 200, hidden.text
    unhidden = await owner.post(
        f"/api/v1/catalogue/review/media/{media['id']}/unhide",
        headers=owner_headers,
    )
    assert unhidden.status_code == 200, unhidden.text

    original_history = await owner.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=owner_headers,
        params={"item_id": str(duplicate_id), "media_id": str(media["id"]), "limit": 50},
    )
    survivor_history = await owner.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=owner_headers,
        params={"item_id": str(survivor_id), "media_id": str(media["id"]), "limit": 50},
    )
    assert original_history.status_code == survivor_history.status_code == 200
    original_after = {
        row["event_id"]: row["occurred_at"] for row in original_history.json()["items"]
    }
    assert immutable_before.items() <= original_after.items()
    assert "media.hidden" not in {row["event_type"] for row in original_history.json()["items"]}
    assert {"media.hidden", "media.unhidden"}.issubset(
        {row["event_type"] for row in survivor_history.json()["items"]}
    )
    historical_preview = next(
        row["preview"]["url"]
        for row in original_history.json()["items"]
        if row["event_type"] == "media.submitted"
    )
    assert (await owner.get(historical_preview, headers=owner_headers)).status_code == 200

    async with database.sessions.begin() as session:
        chain = await build_merge_preview(
            session,
            survivor_item_id=final_survivor_id,
            duplicate_item_id=survivor_id,
        )
        assert chain.executable is True, chain.conflicts
        await execute_catalogue_merge(
            session,
            survivor_item_id=final_survivor_id,
            duplicate_item_id=survivor_id,
            reviewer_user_id=owner_id,
            reason="Synthetic chained media audit merge",
            expected_preview_sha256=chain.preview_sha256,
        )

    chained = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(duplicate_id), "media_id": str(media["id"])},
    )
    assert chained.status_code == 200, chained.text
    assert chained.json()["items"][0]["current_item"]["id"] == str(final_survivor_id)
    assert chained.json()["items"][0]["original_item"]["id"] == str(duplicate_id)
    assert (await owner.get(historical_preview, headers=owner_headers)).status_code == 200


@pytest.mark.integration
async def test_media_audit_uses_latest_exact_batch_attempt_for_attention_but_keeps_history(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Audit exact batch state",
        colour="navy",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text
    other_item_id = await _catalogue_item(database, "Audit unfinished sibling")
    other_media_id = await _candidate(
        database,
        item_id=other_item_id,
        owner_id=owner_id,
        rights_complete=True,
    )
    now = utcnow()
    async with database.sessions.begin() as session:
        publication = await session.scalar(
            select(CatalogueMediaItemPublication)
            .where(
                CatalogueMediaItemPublication.catalogue_item_id == item_id,
                CatalogueMediaItemPublication.event_type == "published",
                CatalogueMediaItemPublication.policy_version == ITEM_PUBLICATION_POLICY_VERSION,
            )
            .order_by(CatalogueMediaItemPublication.event_number.desc())
        )
        derivative = await session.scalar(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id == UUID(str(media["id"])),
                CatalogueMediaDerivative.kind == "thumbnail",
            )
        )
        assert publication is not None and derivative is not None
        old_batch = CatalogueMediaBatchPublication(
            id=uuid4(),
            owner_user_id=owner_id,
            idempotency_key=uuid4(),
            request_fingerprint=b"a" * 32,
            item_count=1,
            status="completed",
            failed_count=1,
            completed_at=now - timedelta(minutes=2),
        )
        old_member = CatalogueMediaBatchPublicationItem(
            id=uuid4(),
            batch_id=old_batch.id,
            catalogue_item_id=item_id,
            ordinal=1,
            expected_publication_fingerprint=b"b" * 32,
            execution_state="completed",
            result="failed",
            outcome_code="SYNTHETIC_OLD_FAILURE",
            blockers_json=[],
            attempt_count=1,
            catalogue_media_id=UUID(str(media["id"])),
            completed_at=now - timedelta(minutes=2),
        )
        current_batch = CatalogueMediaBatchPublication(
            id=uuid4(),
            owner_user_id=owner_id,
            idempotency_key=uuid4(),
            request_fingerprint=b"c" * 32,
            item_count=2,
            status="running",
            success_count=1,
            started_at=now - timedelta(minutes=1),
        )
        current_member = CatalogueMediaBatchPublicationItem(
            id=uuid4(),
            batch_id=current_batch.id,
            catalogue_item_id=item_id,
            ordinal=1,
            expected_publication_fingerprint=b"d" * 32,
            execution_state="completed",
            intended_result="success",
            result="success",
            outcome_code="SYNTHETIC_CURRENT_SUCCESS",
            blockers_json=[],
            attempt_count=1,
            catalogue_media_id=UUID(str(media["id"])),
            publication_id=publication.id,
            public_derivative_id=derivative.id,
            verified_at=now,
            completed_at=now,
        )
        sibling = CatalogueMediaBatchPublicationItem(
            id=uuid4(),
            batch_id=current_batch.id,
            catalogue_item_id=other_item_id,
            ordinal=2,
            expected_publication_fingerprint=b"e" * 32,
            execution_state="queued",
            blockers_json=[],
            attempt_count=0,
            catalogue_media_id=other_media_id,
        )
        session.add_all([old_batch, old_member, current_batch, current_member, sibling])
        await session.flush()
        old_member.created_at = now - timedelta(minutes=2)
        old_member.updated_at = now - timedelta(minutes=2)
        current_member.created_at = now
        current_member.updated_at = now

    audit = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "media_id": str(media["id"])},
    )
    assert audit.status_code == 200, audit.text
    row = audit.json()["items"][0]
    assert row["relationship"]["batch_state"] == "completed"
    assert row["relationship"]["batch_result"] == "success"
    assert "batch_pending" not in row["attention_reasons"]
    assert "batch_failed" not in row["attention_reasons"]

    failed_filter = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "media_id": str(media["id"]),
            "attention_reason": "batch_failed",
        },
    )
    assert failed_filter.status_code == 200, failed_filter.text
    assert failed_filter.json()["items"] == []

    history = await owner.get(
        "/api/v1/catalogue/review/media/audit/history",
        headers=owner_headers,
        params=[
            ("item_id", str(item_id)),
            ("media_id", str(media["id"])),
            ("event_type", "automation.batch_result"),
            ("limit", "50"),
        ],
    )
    assert history.status_code == 200, history.text
    assert {entry["outcome"] for entry in history.json()["items"]} == {"failed", "success"}


@pytest.mark.integration
async def test_media_audit_cohort_history_has_member_unique_events_across_pages(
    catalogue_context: tuple[AsyncClient, Database, Settings],  # noqa: F811
) -> None:
    client, database, settings = catalogue_context
    headers, owner_id, first_item_id = await _owner_and_item(client, database, settings)
    async with database.sessions.begin() as session:
        first = await session.get(CatalogueItem, first_item_id)
        assert first is not None
        manufacturer_id = first.manufacturer_id
        mutation = CatalogueMutationService(session)
        item_ids = [first_item_id]
        for index in range(27):
            item = await mutation.create_item(
                manufacturer_id=manufacturer_id,
                name=f"Audit cohort history {index + 2}",
            )
            item.editorial_state = "published"
            item_ids.append(item.id)

    media_ids = [
        await _candidate(
            database,
            item_id=item_id,
            owner_id=owner_id,
        )
        for item_id in item_ids
    ]
    now = utcnow()
    cohort_id = uuid4()
    selection_ids: list[UUID] = []
    decision_ids: list[UUID] = []
    async with database.sessions.begin() as session:
        media_rows = list(
            await session.scalars(select(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids)))
        )
        for media_row in media_rows:
            media_row.created_at = now - timedelta(minutes=3)
        cohort = CatalogueMediaCohortPublication(
            id=cohort_id,
            scope_kind="manufacturer",
            scope_key=str(manufacturer_id),
            policy_version=PUBLIC_MEDIA_POLICY_VERSION,
            item_count=len(item_ids),
            readiness_fingerprint=b"f" * 32,
            published_by_user_id=owner_id,
            published_at=now - timedelta(minutes=1),
            revoked_by_user_id=owner_id,
            revoked_at=now,
            revocation_reason="Synthetic history paging",
        )
        session.add(cohort)
        for ordinal, (item_id, media_id) in enumerate(zip(item_ids, media_ids, strict=True), 1):
            checksum = bytes([ordinal]) * 32
            selection = CatalogueItemMediaSelection(
                id=uuid4(),
                catalogue_item_id=item_id,
                catalogue_media_id=media_id,
                content_sha256=checksum,
                selection_fingerprint=bytes([ordinal + 10]) * 32,
                source="manual_upload",
                selected_by_user_id=owner_id,
            )
            decision = CatalogueItemMediaDecision(
                id=uuid4(),
                catalogue_item_id=item_id,
                catalogue_media_id=media_id,
                content_sha256=checksum,
                selection_fingerprint=selection.selection_fingerprint,
                decision="suitable",
                reviewer_user_id=owner_id,
                decision_source="owner",
            )
            selection_ids.append(selection.id)
            decision_ids.append(decision.id)
            session.add_all([selection, decision])
            await session.flush()
            selection.created_at = now - timedelta(minutes=2)
            decision.created_at = now - timedelta(minutes=2)
            session.add(
                CatalogueMediaCohortPublicationItem(
                    publication_id=cohort.id,
                    catalogue_item_id=item_id,
                    catalogue_media_id=media_id,
                    decision_id=decision.id,
                    selection_id=selection.id,
                    ordinal=ordinal,
                    content_sha256=checksum,
                    selection_fingerprint=selection.selection_fingerprint,
                )
            )

    async def traverse(
        page_size: int,
        *,
        cohort_only: bool,
    ) -> list[dict[str, object]]:
        seen: list[dict[str, object]] = []
        seen_cursors: set[str] = set()
        cursor: str | None = None
        while True:
            params: list[tuple[str, str]] = [("limit", str(page_size))]
            if cohort_only:
                params.extend(
                    [
                        ("event_type", "publication.cohort_published"),
                        ("event_type", "publication.cohort_revoked"),
                    ]
                )
            if cursor:
                assert cursor not in seen_cursors
                seen_cursors.add(cursor)
                params.append(("cursor", cursor))
            response = await client.get(
                "/api/v1/catalogue/review/media/audit/history",
                headers=headers,
                params=params,
            )
            assert response.status_code == 200, response.text
            seen.extend(response.json()["items"])
            cursor = response.json()["next_cursor"]
            if cursor is None:
                return seen

    media_to_item = {
        str(media_id): str(item_id) for item_id, media_id in zip(item_ids, media_ids, strict=True)
    }
    expected_cohort_ids = {
        f"cohort_publication:{cohort_id}:item:{item_id}:{outcome}"
        for item_id in item_ids
        for outcome in ("published", "revoked")
    }
    expected_mixed_ids = expected_cohort_ids | {
        *(f"catalogue_media:{media_id}:submitted" for media_id in media_ids),
        *(f"media_selection:{selection_id}" for selection_id in selection_ids),
        *(f"media_decision:{decision_id}" for decision_id in decision_ids),
    }
    mixed_reference: list[str] | None = None
    cohort_reference: list[str] | None = None
    for page_size in (1, 2, 25):
        mixed = await traverse(page_size, cohort_only=False)
        mixed_ids = [str(entry["event_id"]) for entry in mixed]
        assert len(mixed) == len(item_ids) * 5
        assert len(set(mixed_ids)) == len(mixed)
        assert set(mixed_ids) == expected_mixed_ids
        assert {entry["event_type"] for entry in mixed} == {
            "media.submitted",
            "media.selected",
            "media.suitability_recorded",
            "publication.cohort_published",
            "publication.cohort_revoked",
        }
        assert all(
            entry["catalogue_item"]["id"] == media_to_item[str(entry["media_id"])]
            for entry in mixed
        )
        if mixed_reference is None:
            mixed_reference = mixed_ids
        else:
            assert mixed_ids == mixed_reference

        cohort_events = await traverse(page_size, cohort_only=True)
        cohort_ids = [str(entry["event_id"]) for entry in cohort_events]
        assert len(cohort_events) == len(item_ids) * 2
        assert len(set(cohort_ids)) == len(cohort_events)
        assert set(cohort_ids) == expected_cohort_ids
        assert {entry["source_id"] for entry in cohort_events} == {str(cohort_id)}
        assert {entry["catalogue_item"]["id"] for entry in cohort_events} == {
            str(item_id) for item_id in item_ids
        }
        assert all(
            entry["catalogue_item"]["id"] == media_to_item[str(entry["media_id"])]
            for entry in cohort_events
        )
        if cohort_reference is None:
            cohort_reference = cohort_ids
        else:
            assert cohort_ids == cohort_reference


@pytest.mark.integration
async def test_media_audit_sql_fingerprints_match_python_for_ascii_and_unicode(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, _preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Fingerprint model",
        colour="navy",
    )
    media_id = UUID(str(media["id"]))

    variants = (
        {
            "name": 'ASCII "quoted" model',
            "display_name_ru": "ASCII model",
            "display_name_en": "ASCII model",
            "colour_name": "deep blue",
            "prototype_model": "Prototype A\\B",
            "article_number": None,
            "release_date": date(2026, 10, 29),
            "caption": 'Owner caption "A"',
            "evidence_note": "ASCII evidence",
            "storage_prefix": "ascii",
        },
        {
            "name": "ASCII DEL model",
            "display_name_ru": "DEL model",
            "display_name_en": "Owner-verified \u007f model",
            "colour_name": "blue \u007f grey",
            "prototype_model": "Prototype DEL \u007f",
            "article_number": "DEL-\u007f-42",
            "release_date": date(2026, 10, 29),
            "caption": "Owner caption with DEL \u007f",
            "evidence_note": "Rights evidence with DEL \u007f",
            "storage_prefix": "ascii-del-\u007f",
        },
        {
            "name": "Москвич «Турист» 🚙",
            "display_name_ru": 'Модель "А2/А20"',
            "display_name_en": "Moskvitch café \u007f",
            "colour_name": "тёмно-синий",
            "prototype_model": "Прототип № 1",
            "article_number": "АРТ-42",
            "release_date": date(1967, 5, 1),
            "caption": "Фото владельца — Москва",
            "evidence_note": "Права подтверждены владельцем",
            "storage_prefix": "кириллица/вариант",
        },
    )
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        media_row = await session.get(CatalogueMedia, media_id)
        assert item is not None and media_row is not None
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id == media_id
                )
            )
        )
        assert derivatives

        for variant in variants:
            item.name, item.normalized_name = normalize_catalogue_name(str(variant["name"]))
            item.display_name_ru, item.normalized_display_name_ru = normalize_catalogue_name(
                str(variant["display_name_ru"])
            )
            for field in (
                "display_name_en",
                "colour_name",
                "prototype_model",
                "article_number",
                "release_date",
            ):
                setattr(item, field, variant[field])
            media_row.caption = str(variant["caption"])
            media_row.evidence_note = str(variant["evidence_note"])
            for derivative in derivatives:
                derivative.storage_key = (
                    f"catalogue-media/derivatives/{variant['storage_prefix']}/"
                    f"{media_id}/{derivative.kind}.webp"
                )
            media_row.review_fingerprint = review_fingerprint(media_row)
            await session.flush()

            sql_item, sql_review, sql_derivatives = (
                await session.execute(
                    select(
                        _item_facts_fingerprint_expression(CatalogueItem),
                        _media_review_fingerprint_expression(CatalogueMedia),
                        _derivative_manifest_fingerprint_expression(CatalogueMedia.id),
                    )
                    .select_from(CatalogueMedia)
                    .join(CatalogueItem, CatalogueItem.id == CatalogueMedia.catalogue_item_id)
                    .where(CatalogueMedia.id == media_id)
                )
            ).one()
            assert sql_item == item_facts_fingerprint(item)
            assert sql_review == review_fingerprint(media_row)
            assert sql_derivatives == _derivative_manifest_fingerprint(derivatives)


@pytest.mark.integration
async def test_unicode_and_del_item_publication_is_current_then_stale_after_supported_fact_edit(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, media, preview = await _ready_manual_item_publication(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        name="Москвич-408 «Турист»",
        colour="red",
    )
    authored = await owner.get(
        f"/api/v1/catalogue/authoring/items/{item_id}", headers=owner_headers
    )
    assert authored.status_code == 200, authored.text
    accepted_del = await owner.patch(
        f"/api/v1/catalogue/authoring/items/{item_id}",
        headers=owner_headers,
        json={
            "expected_lock_version": authored.json()["lock_version"],
            "display_name_en": "Owner-verified \u007f model",
        },
    )
    assert accepted_del.status_code == 200, accepted_del.text
    assert accepted_del.json()["display_name_en"] == "Owner-verified \u007f model"
    refreshed_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert refreshed_preview.status_code == 200, refreshed_preview.text
    preview = refreshed_preview.json()
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text

    public_detail = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert public_detail.status_code == 200, public_detail.text
    assert public_detail.json()["primary_image"]["media_id"] == str(media["id"])

    current = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "current"},
    )
    assert current.status_code == 200, current.text
    assert [row["media_id"] for row in current.json()["items"]] == [str(media["id"])]
    stale_before_edit = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "stale"},
    )
    assert stale_before_edit.status_code == 200
    assert stale_before_edit.json()["items"] == []

    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        await CatalogueMutationService(session).update_item_allowlisted(
            item,
            {"colour_name": "тёмно-красный"},
        )

    stale = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "stale"},
    )
    assert stale.status_code == 200, stale.text
    assert [row["media_id"] for row in stale.json()["items"]] == [str(media["id"])]


@pytest.mark.integration
async def test_rejected_alternative_respects_valid_cohort_publication_fallback(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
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
        name="Cohort fallback model",
        colour="green",
    )
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort_fingerprint},
    )
    assert published.status_code == 200, published.text

    alternative = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("orange"),
    )
    rejected = await owner.post(
        f"/api/v1/catalogue/review/media/{alternative['id']}/reject",
        headers=owner_headers,
        json={
            "review_fingerprint": alternative["review_fingerprint"],
            "reason": "Synthetic rejected alternative",
        },
    )
    assert rejected.status_code == 200, rejected.text

    healthy_fallback = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "attention_reason": "rejected_replacement",
        },
    )
    assert healthy_fallback.status_code == 200, healthy_fallback.text
    assert healthy_fallback.json()["items"] == []

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/unpublish",
        headers=owner_headers,
        json={"reason": "Remove synthetic fallback"},
    )
    assert revoked.status_code == 200, revoked.text
    without_fallback = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "attention_reason": "rejected_replacement",
        },
    )
    assert without_fallback.status_code == 200, without_fallback.text
    assert [row["media_id"] for row in without_fallback.json()["items"]] == [str(alternative["id"])]


@pytest.mark.integration
async def test_manufacturer_cohort_remains_current_after_real_reparent_to_draft_series(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
) -> None:
    owner, _reviewer, database, settings, storage = catalogue_media_context
    owner_headers, _reviewer_headers, owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id = await _catalogue_item(database, "Manufacturer cohort reparent model")
    published_media = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("yellow"),
    )
    await _approve_candidate(owner, owner_headers, published_media)
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{published_media['id']}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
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
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None and item.series_id is None
        manufacturer_id = item.manufacturer_id
    preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}",
        headers=owner_headers,
    )
    assert preview.status_code == 200, preview.text
    published = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": preview.json()["readiness_fingerprint"]},
    )
    assert published.status_code == 200, published.text

    draft_series = await owner.post(
        "/api/v1/catalogue/authoring/series",
        headers=owner_headers,
        json={
            "manufacturer_id": str(manufacturer_id),
            "name": "Draft series after manufacturer publication",
        },
    )
    assert draft_series.status_code == 201, draft_series.text
    assert draft_series.json()["editorial_state"] == "draft"
    authored = await owner.get(
        f"/api/v1/catalogue/authoring/items/{item_id}", headers=owner_headers
    )
    reparented = await owner.patch(
        f"/api/v1/catalogue/authoring/items/{item_id}",
        headers=owner_headers,
        json={
            "expected_lock_version": authored.json()["lock_version"],
            "series_id": draft_series.json()["id"],
        },
    )
    assert reparented.status_code == 200, reparented.text

    public_detail = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert public_detail.status_code == 200, public_detail.text
    assert public_detail.json()["primary_image"]["media_id"] == str(published_media["id"])

    # Older unrelated candidates make the page longer than the requested limit without changing
    # which rejected alternative is the newest candidate-scoped replacement signal.
    for _index in range(26):
        await _candidate(database, item_id=item_id, owner_id=owner_id, status="failed")
    rejected = await _submit(
        owner,
        database,
        settings,
        storage,
        owner_headers,
        item_id,
        _jpeg("orange"),
    )
    rejected_response = await owner.post(
        f"/api/v1/catalogue/review/media/{rejected['id']}/reject",
        headers=owner_headers,
        json={
            "review_fingerprint": rejected["review_fingerprint"],
            "reason": "Synthetic rejected unselected alternative",
        },
    )
    assert rejected_response.status_code == 200, rejected_response.text

    current = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "current", "limit": 1},
    )
    assert current.status_code == 200, current.text
    assert [row["media_id"] for row in current.json()["items"]] == [str(published_media["id"])]
    assert current.json()["items"][0]["relationship"]["currently_public"] is True

    stale = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "stale", "limit": 50},
    )
    assert stale.status_code == 200, stale.text
    assert stale.json()["items"] == []

    rejected_attention = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "attention_reason": "rejected_replacement",
            "limit": 50,
        },
    )
    assert rejected_attention.status_code == 200, rejected_attention.text
    assert rejected_attention.json()["items"] == []

    revoked = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/manufacturer/{manufacturer_id}/unpublish",
        headers=owner_headers,
        json={"reason": "Withdraw synthetic manufacturer fallback"},
    )
    assert revoked.status_code == 200, revoked.text
    public_after_revoke = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert public_after_revoke.status_code == 200, public_after_revoke.text
    assert public_after_revoke.json()["primary_image"] is None

    current_after_revoke = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "current", "limit": 50},
    )
    assert current_after_revoke.status_code == 200, current_after_revoke.text
    assert current_after_revoke.json()["items"] == []
    revoked_rows = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "revoked", "limit": 50},
    )
    assert revoked_rows.status_code == 200, revoked_rows.text
    assert [row["media_id"] for row in revoked_rows.json()["items"]] == [str(published_media["id"])]
    rejected_after_revoke = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={
            "view": "attention",
            "item_id": str(item_id),
            "attention_reason": "rejected_replacement",
            "limit": 50,
        },
    )
    assert rejected_after_revoke.status_code == 200, rejected_after_revoke.text
    assert [row["media_id"] for row in rejected_after_revoke.json()["items"]] == [
        str(rejected["id"])
    ]


@pytest.mark.integration
@pytest.mark.parametrize("source_kind", ["item", "series", "presentation_group"])
async def test_unpublished_linked_series_blocks_only_sources_that_require_it(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
    source_kind: str,
) -> None:
    owner, reviewer, database, settings, storage = catalogue_media_context
    owner_headers, reviewer_headers, _owner_id, _reviewer_id = await _authenticate(
        catalogue_media_context
    )
    item_id, series_id, _series_fingerprint = await _ready_series_cohort(
        owner,
        reviewer,
        database,
        settings,
        storage,
        owner_headers,
        reviewer_headers,
        name=f"Parent eligibility {source_kind}",
        colour="green",
    )
    async with database.sessions() as session:
        media_id = await session.scalar(
            select(CatalogueMedia.id).where(
                CatalogueMedia.catalogue_item_id == item_id,
                CatalogueMedia.processing_status == "approved",
            )
        )
        assert media_id is not None
    selected = await owner.post(
        f"/api/v1/catalogue/review/media/{media_id}/select",
        headers=owner_headers,
        json={},
    )
    assert selected.status_code == 200, selected.text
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
    series_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}",
        headers=owner_headers,
    )
    assert series_preview.status_code == 200, series_preview.text
    series_fingerprint = series_preview.json()["readiness_fingerprint"]

    if source_kind == "item":
        item_preview = await owner.get(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
            headers=owner_headers,
        )
        assert item_preview.status_code == 200, item_preview.text
        publish = await owner.post(
            f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": item_preview.json()["readiness_fingerprint"]},
        )
    else:
        scope_key = str(series_id)
        readiness_fingerprint = series_fingerprint
        if source_kind == "presentation_group":
            scope_key = f"audit-parent-{uuid4()}"
            async with database.sessions.begin() as session:
                group = CataloguePresentationGroup(
                    id=uuid4(),
                    key=scope_key,
                    display_name_en="Audit parent eligibility",
                    display_name_ru="Audit parent eligibility",
                    editorial_state="published",
                    published_at=utcnow(),
                )
                session.add(group)
                await session.flush()
                session.add(
                    CataloguePresentationGroupItem(
                        presentation_group_id=group.id,
                        catalogue_item_id=item_id,
                        ordinal=1,
                    )
                )
            group_preview = await owner.get(
                f"/api/v1/catalogue/review/illustrations/cohorts/presentation_group/{scope_key}",
                headers=owner_headers,
            )
            assert group_preview.status_code == 200, group_preview.text
            readiness_fingerprint = group_preview.json()["readiness_fingerprint"]
        publish = await owner.post(
            f"/api/v1/catalogue/review/illustrations/cohorts/{source_kind}/{scope_key}/publish",
            headers=owner_headers,
            json={"expected_readiness_fingerprint": readiness_fingerprint},
        )
    assert publish.status_code == 200, publish.text
    before = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert before.status_code == 200, before.text
    assert before.json()["primary_image"]["media_id"] == str(media_id)

    # Authoring correctly refuses to archive a Series with published children.  Seed the
    # defensive parent-state mismatch directly so every publication source remains fail-closed
    # if legacy/imported data ever violates that higher-level mutation invariant.
    async with database.sessions.begin() as session:
        series = await session.get(CatalogueSeries, series_id)
        assert series is not None
        series.editorial_state = "draft"
        series.published_at = None

    after = await owner.get(f"/api/v1/catalogue/items/{item_id}")
    assert after.status_code == 200, after.text
    assert after.json()["primary_image"] is None
    current = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "current"},
    )
    assert current.status_code == 200, current.text
    assert current.json()["items"] == []
    stale = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "stale"},
    )
    assert stale.status_code == 200, stale.text
    assert [row["media_id"] for row in stale.json()["items"]] == [str(media_id)]
    assert stale.json()["items"][0]["relationship"]["currently_public"] is False


@pytest.mark.integration
async def test_independent_item_publication_outranks_revoked_cohort_for_same_media(
    catalogue_media_context: tuple[  # noqa: F811
        AsyncClient,
        AsyncClient,
        Database,
        Settings,
        MemoryStorage,
    ],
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
        name="Publication precedence model",
        colour="blue",
    )
    cohort_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": cohort_fingerprint},
    )
    assert cohort_publish.status_code == 200, cohort_publish.text
    cohort_revoke = await owner.post(
        f"/api/v1/catalogue/review/illustrations/cohorts/series/{series_id}/unpublish",
        headers=owner_headers,
        json={"reason": "Historical cohort withdrawal"},
    )
    assert cohort_revoke.status_code == 200, cohort_revoke.text

    item_preview = await owner.get(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication",
        headers=owner_headers,
    )
    assert item_preview.status_code == 200, item_preview.text
    item_publish = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish",
        headers=owner_headers,
        json={"expected_readiness_fingerprint": item_preview.json()["readiness_fingerprint"]},
    )
    assert item_publish.status_code == 200, item_publish.text

    current = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "current"},
    )
    assert current.status_code == 200, current.text
    assert len(current.json()["items"]) == 1
    current_media_id = current.json()["items"][0]["media_id"]
    revoked_overlap = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "revoked"},
    )
    assert revoked_overlap.status_code == 200, revoked_overlap.text
    assert revoked_overlap.json()["items"] == []

    item_revoke = await owner.post(
        f"/api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke",
        headers=owner_headers,
        json={"reason": "Explicit independent publication withdrawal"},
    )
    assert item_revoke.status_code == 200, item_revoke.text
    revoked = await owner.get(
        "/api/v1/catalogue/review/media/audit",
        headers=owner_headers,
        params={"item_id": str(item_id), "publication": "revoked"},
    )
    assert revoked.status_code == 200, revoked.text
    assert [row["media_id"] for row in revoked.json()["items"]] == [current_media_id]
