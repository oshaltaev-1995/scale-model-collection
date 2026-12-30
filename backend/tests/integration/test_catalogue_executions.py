"""Explicit execution/colour evidence, exact approved media, and base-link isolation."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from tests.integration.test_catalogue_ingestion import _batch, _source
from tests.integration.test_catalogue_media import (
    _approve_candidate,
    _authenticate,
    _catalogue_item,
    _jpeg,
    _submit,
)
from tests.integration.test_private_media import MemoryStorage, _upload_ready

from scale_model_collection.catalogue_executions import (
    ExecutionReviewError,
    colour_media_snapshot,
    record_colour_media_review,
)
from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.catalogue_merges import build_merge_preview
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueColourMediaReview,
    CatalogueColourVariant,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueSourceRecord,
    CatalogueVariant,
    User,
)
from scale_model_collection.security import utcnow

pytest_plugins = ("tests.integration.test_catalogue_media",)
Context = tuple[AsyncClient, AsyncClient, Database, Settings, MemoryStorage]


async def _seed(context: Context) -> dict[str, Any]:
    client, reviewer, database, settings, storage = context
    headers, reviewer_headers, owner_id, _ = await _authenticate(context)
    item_id = await _catalogue_item(database, "Execution foundation fixture")
    source = await _source(database, key=f"execution-fixture-{uuid4().hex}")
    batch = await _batch(database, source.id, f"execution-batch-{uuid4().hex}")
    record_id = uuid4()
    execution_ids = [uuid4(), uuid4(), uuid4()]
    colour_ids = [uuid4() for _ in range(4)]
    executions = [
        {
            "source_fact_key": "ordinary",
            "designation": "Обычное",
            "execution_type": "decoration",
            "display_name_ru": "Обычное",
            "display_name_en": "Standard",
        },
        {
            "source_fact_key": "taxi",
            "designation": "Такси",
            "execution_type": "decoration",
            "livery_ru": "Такси",
            "livery_en": "Taxi",
        },
        {"source_fact_key": "hold", "designation": "Нужна проверка", "execution_type": "other"},
    ]
    colours = [
        {
            "source_fact_key": "ordinary-red",
            "colour_key": "red",
            "name_ru": "Красный",
            "name_en": "Red",
            "colour_hex": "#FF0000",
            "variant_source_fact_key": "ordinary",
            "variant_source_record_id": str(record_id),
        },
        {
            "source_fact_key": "ordinary-green",
            "colour_key": "green",
            "name_ru": "Зелёный",
            "name_en": "Green",
            "variant_source_fact_key": "ordinary",
            "variant_source_record_id": str(record_id),
        },
        {
            "source_fact_key": "taxi-yellow",
            "colour_key": "yellow",
            "name_ru": "Жёлтый",
            "name_en": "Yellow",
            "variant_source_fact_key": "taxi",
            "variant_source_record_id": str(record_id),
        },
        {
            "source_fact_key": "ordinary-blue",
            "colour_key": "blue",
            "name_ru": "Синий",
            "name_en": "Blue",
            "variant_source_fact_key": "ordinary",
            "variant_source_record_id": str(record_id),
        },
    ]
    candidate = {"variants": executions, "colour_variants": colours}
    async with database.sessions.begin() as session:
        # The execution import links applied evidence to a closed ingestion batch.
        now = utcnow()
        await session.execute(
            update(CatalogueIngestionBatch)
            .where(CatalogueIngestionBatch.id == batch.id)
            .values(
                status="closed",
                started_at=now,
                completed_at=now,
                discovered_count=1,
                applied_count=1,
            )
        )
        session.add(
            CatalogueSourceRecord(
                id=record_id,
                batch_id=batch.id,
                source_id=source.id,
                source_record_key="explicit-combinations",
                identity_kind="opaque",
                identity_stability="snapshot_only",
                raw_payload_json={"fixture": True},
                raw_record_sha256=sha256_json({"fixture": True}),
                candidate_json=candidate,
                candidate_sha256=sha256_json(candidate),
                reviewed_candidate_sha256=sha256_json(candidate),
                reviewed_at=now,
                status="applied",
                proposed_action="link",
                target_catalogue_item_id=item_id,
            )
        )
        await session.flush()
        for index, fact in enumerate(executions):
            session.add(
                CatalogueVariant(
                    id=execution_ids[index],
                    catalogue_item_id=item_id,
                    source_record_id=record_id,
                    normalized_designation=str(fact["designation"]).casefold(),
                    **fact,
                    confirmation_state="hold" if index == 2 else "confirmed",
                    display_order=index,
                )
            )
        await session.flush()
        for index, fact in enumerate(colours):
            values = {
                key: value for key, value in fact.items() if not key.startswith("variant_source_")
            }
            session.add(
                CatalogueColourVariant(
                    id=colour_ids[index],
                    catalogue_item_id=item_id,
                    execution_id=execution_ids[1 if index == 2 else 0],
                    source_record_id=record_id,
                    confirmation_state="hold" if index == 3 else "confirmed",
                    display_order=index,
                    **values,
                )
            )
    media = await _submit(client, database, settings, storage, headers, item_id, _jpeg("red"))
    await _approve_candidate(reviewer, reviewer_headers, media)
    return {
        "item_id": item_id,
        "execution_ids": execution_ids,
        "colour_ids": colour_ids,
        "source_record_id": record_id,
        "media_id": UUID(str(media["id"])),
        "owner_id": owner_id,
        "headers": headers,
    }


async def _fingerprint(database: Database, ids: dict[str, Any]) -> bytes:
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, ids["item_id"])
        execution = await session.get(CatalogueVariant, ids["execution_ids"][0])
        colour = await session.get(CatalogueColourVariant, ids["colour_ids"][0])
        source = await session.get(CatalogueSourceRecord, ids["source_record_id"])
        media = await session.get(CatalogueMedia, ids["media_id"])
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id == ids["media_id"]
                )
            )
        )
        assert item and execution and colour and source and media
        return sha256_json(
            colour_media_snapshot(item, execution, colour, {source.id: source}, media, derivatives)
        )


async def _review(database: Database, ids: dict[str, Any], *, decision: str = "approved") -> None:
    fingerprint = await _fingerprint(database, ids)
    async with database.sessions.begin() as session:
        await record_colour_media_review(
            session,
            colour_variant_id=ids["colour_ids"][0],
            catalogue_media_id=ids["media_id"],
            reviewer_user_id=ids["owner_id"],
            expected_fingerprint=fingerprint,
            decision=decision,
        )


@pytest.mark.integration
async def test_public_read_uses_only_explicit_evidenced_combinations_and_exact_media(
    catalogue_media_context: Context,
) -> None:
    context = catalogue_media_context
    client, _, database, _, _ = context
    ids = await _seed(context)
    path = f"/api/v1/catalogue/items/{ids['item_id']}/executions"
    before = await client.get(path, headers={"X-OMA-Locale": "en"})
    assert before.status_code == 200, before.text
    rows = before.json()["items"]
    assert (
        len(rows) == 2
    )  # HOLD execution is absent, not automatically confirmed from archive status.
    assert rows[0]["name"] == "Standard"
    assert [[colour["colour_key"] for colour in row["colours"]] for row in rows] == [
        ["red", "green"],
        ["yellow"],
    ]
    assert all(colour["image"] is None for row in rows for colour in row["colours"])
    await _review(database, ids)
    after = await client.get(path, headers={"X-OMA-Locale": "ru"})
    rows = after.json()["items"]
    assert rows[0]["name"] == "Обычное"
    assert rows[0]["colours"][0]["image"]["media_id"] == str(ids["media_id"])
    assert rows[0]["colours"][1]["image"] is None and rows[1]["colours"][0]["image"] is None
    # The exact colour decision cannot install a base cover or a personal selection.
    async with database.sessions() as session:
        media = await session.get(CatalogueMedia, ids["media_id"])
        assert media is not None and not media.is_primary
    base = await client.get(f"/api/v1/catalogue/items/{ids['item_id']}")
    assert base.status_code == 200 and base.json()["primary_image"] is None
    page = await client.get(path, params={"page_size": 1})
    assert len(page.json()["items"]) == 1 and page.json()["has_more"] is True
    assert (await client.get(path, params={"page_size": 101})).status_code == 422
    # Withdrawal is final for this history head; it cannot resurrect an earlier review.
    await _review(database, ids, decision="withdrawn")
    assert (await client.get(path)).json()["items"][0]["colours"][0]["image"] is None
    async with database.sessions() as session:
        reviews = list(await session.scalars(select(CatalogueColourMediaReview)))
        assert [row.decision for row in sorted(reviews, key=lambda row: row.created_at)] == [
            "approved",
            "withdrawn",
        ]


@pytest.mark.integration
@pytest.mark.parametrize(
    "mutation",
    [
        "base_facts",
        "media_bytes",
        "derivative",
        "source_review",
        "source_unreviewed",
        "source_fact",
        "colour_fact",
        "raw_evidence",
    ],
)
async def test_changed_facts_or_evidence_never_reuse_an_old_colour_approval(
    catalogue_media_context: Context, mutation: str
) -> None:
    client, _, database, _, _ = catalogue_media_context
    ids = await _seed(catalogue_media_context)
    await _review(database, ids)
    path = f"/api/v1/catalogue/items/{ids['item_id']}/executions"
    before = await client.get(path)
    assert before.status_code == 200, before.text
    assert before.json()["items"][0]["colours"][0]["image"]["media_id"] == str(ids["media_id"])
    async with database.sessions.begin() as session:
        if mutation == "base_facts":
            item = await session.get(CatalogueItem, ids["item_id"])
            item.prototype_model = "Different modification"
        elif mutation == "media_bytes":
            media = await session.get(CatalogueMedia, ids["media_id"])
            media.content_sha256 = sha256_json("different master")
            media.review_fingerprint = review_fingerprint(media)
        elif mutation == "derivative":
            derivative = await session.scalar(
                select(CatalogueMediaDerivative).where(
                    CatalogueMediaDerivative.catalogue_media_id == ids["media_id"],
                    CatalogueMediaDerivative.kind == "detail",
                )
            )
            derivative.storage_key += "-different"
        elif mutation == "colour_fact":
            colour = await session.get(CatalogueColourVariant, ids["colour_ids"][0])
            colour.name_ru = "Другой цвет"
        else:
            record = await session.get(CatalogueSourceRecord, ids["source_record_id"])
            if mutation == "source_review":
                record.status = "needs_review"
            elif mutation == "source_unreviewed":
                record.reviewed_at = None
            elif mutation == "raw_evidence":
                record.raw_payload_json = {"fixture": "changed evidence"}
            else:
                record.candidate_json = {**record.candidate_json, "changed": True}
    result = await client.get(path)
    assert result.status_code == 200, result.text
    assert all(
        colour["image"] is None for row in result.json()["items"] for colour in row["colours"]
    )


@pytest.mark.integration
async def test_review_checks_owner_stale_snapshot_and_same_base_foreign_keys(
    catalogue_media_context: Context,
) -> None:
    client, _, database, _, _ = catalogue_media_context
    ids = await _seed(catalogue_media_context)
    fingerprint = await _fingerprint(database, ids)
    async with database.sessions.begin() as session:
        owner = await session.get(User, ids["owner_id"])
        owner.is_owner_admin = False
    with pytest.raises(ExecutionReviewError, match="OWNER_REQUIRED"):
        await _review(database, ids)
    async with database.sessions.begin() as session:
        owner = await session.get(User, ids["owner_id"])
        owner.is_owner_admin = True
        item = await session.get(CatalogueItem, ids["item_id"])
        item.prototype_model = "Changed after preview"
    with pytest.raises(ExecutionReviewError, match="STALE"):
        async with database.sessions.begin() as session:
            await record_colour_media_review(
                session,
                colour_variant_id=ids["colour_ids"][0],
                catalogue_media_id=ids["media_id"],
                reviewer_user_id=ids["owner_id"],
                expected_fingerprint=fingerprint,
            )
    other = await _catalogue_item(database, "Other immutable identity")
    async with database.sessions() as session:
        plan = await build_merge_preview(
            session, survivor_item_id=other, duplicate_item_id=ids["item_id"]
        )
        assert not plan.executable
        assert {
            "field": "executions",
            "code": "execution_reconciliation_required",
        } in plan.conflicts
    with pytest.raises(IntegrityError):
        async with database.sessions.begin() as session:
            colour = await session.get(CatalogueColourVariant, ids["colour_ids"][0])
            colour.catalogue_item_id = other
    with pytest.raises(IntegrityError):
        async with database.sessions.begin() as session:
            session.add(
                CatalogueColourMediaReview(
                    catalogue_item_id=other,
                    colour_variant_id=ids["colour_ids"][0],
                    catalogue_media_id=ids["media_id"],
                    reviewer_user_id=ids["owner_id"],
                    decision="approved",
                    review_fingerprint=fingerprint,
                    snapshot_json={},
                )
            )
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, ids["item_id"])
        item.editorial_state = "draft"
    assert (
        await client.get(f"/api/v1/catalogue/items/{ids['item_id']}/executions")
    ).status_code == 404


@pytest.mark.integration
async def test_private_copy_pins_only_the_selected_approved_colour(
    catalogue_media_context: Context,
) -> None:
    client, other, database, settings, storage = catalogue_media_context
    ids = await _seed(catalogue_media_context)
    await _review(database, ids)
    collection_id = (await client.get("/api/v1/collections")).json()[0]["id"]
    path = f"/api/v1/collections/{collection_id}/items"
    data = {"name": "My car", "catalogue_item_id": str(ids["item_id"])}
    red = {
        "execution_id": str(ids["execution_ids"][0]),
        "colour_id": str(ids["colour_ids"][0]),
        "media_id": str(ids["media_id"]),
    }
    green = {"execution_id": red["execution_id"], "colour_id": str(ids["colour_ids"][1])}

    for invalid in (
        {**red, "execution_id": str(ids["execution_ids"][1])},
        {**red, "generation_key": "unknown"},
        {**red, "media_id": str(uuid4())},
        {**red, "colour_id": "guide-invented"},
        {**red, "url": "https://example.org"},
        {"colour_id": red["colour_id"]},
    ):
        rejected = await client.post(
            path, headers=ids["headers"], json={**data, "catalogue_selection": invalid}
        )
        assert rejected.status_code == 422, rejected.text

    copies = []
    for selection in (red, green):
        response = await client.post(
            path,
            headers={**ids["headers"], "X-OMA-Locale": "ru"},
            json={**data, "catalogue_selection": selection, "description": "Notes"},
        )
        assert response.status_code == 201, response.text
        copies.append(response.json())
    first, second = copies
    assert first["display_image"]["media_id"] == red["media_id"]
    assert first["colour"] == "Красный"
    assert first["catalogue_selection"]["execution"]["en"] == "Standard"
    assert first["description"] == "Notes"
    assert second["display_image"] is None
    shelf = (await client.get("/api/v1/search/shelf")).json()["items"]
    assert {c["id"]: (c["display_image"] or {}).get("media_id") for c in shelf} == {
        first["id"]: red["media_id"],
        second["id"]: None,
    }
    model_path = f"/api/v1/items/{first['id']}"
    assert (await other.get(model_path)).status_code == 404
    edited = await client.patch(model_path, headers=ids["headers"], json={"name": "Renamed"})
    assert edited.json()["display_image"]["media_id"] == red["media_id"]
    assert (await client.get(model_path)).json()["catalogue_selection"] == first[
        "catalogue_selection"
    ]
    photo = await _upload_ready(
        client, database, settings, storage, ids["headers"], first["id"], "personal.jpg"
    )
    private = (await client.get(model_path)).json()
    assert private["display_image"]["media_id"] == photo
    assert private["catalogue_selection"] == first["catalogue_selection"]
    assert (
        await client.delete(f"/api/v1/media/{photo}", headers=ids["headers"])
    ).status_code == 204
    assert (await client.get(model_path)).json()["display_image"]["media_id"] == red["media_id"]
    await _review(database, ids, decision="withdrawn")
    assert (await client.get(model_path)).json()["display_image"] is None
    edited = await client.patch(model_path, headers=ids["headers"], json={"colour": "Repaint"})
    assert edited.json()["catalogue_selection"]["colour_id"] is None
    assert edited.json()["catalogue_selection"]["execution_id"] == red["execution_id"]
    assert edited.json()["display_image"] is None
