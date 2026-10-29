"""PostgreSQL acceptance coverage for the bounded CatalogueMedia audit."""

import base64
import json
from datetime import timedelta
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
    _submit,
    catalogue_media_context,  # noqa: F401
)
from tests.integration.test_collections_items import _register_verify_login
from tests.integration.test_private_media import MemoryStorage

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_merges import build_merge_preview, execute_catalogue_merge
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import CatalogueItem, CatalogueMedia, User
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
    assert current["preview"]["state"] == "available"
    assert staged["preview"]["state"] == "available"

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
