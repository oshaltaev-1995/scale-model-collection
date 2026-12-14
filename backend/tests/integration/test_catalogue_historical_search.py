"""Public history/search uses exact reviewed facts, without release/stamp inference."""

from copy import deepcopy
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import select
from tests.integration.test_catalogue_execution_import import plan_for, prepared

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_execution_import import (
    ExecutionImportManifest,
    apply_execution_import,
)
from scale_model_collection.catalogue_historical_facts import public_saratov_facts
from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.models import (
    CatalogueArticleAssignment,
    CatalogueArticleCode,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueManufacturer,
    CataloguePresentationGroupItem,
    CatalogueProductionAssignment,
    CatalogueSource,
    CatalogueSourceRecord,
)

pytest_plugins = ("tests.integration.test_catalogue_media",)


async def seed(context, *, model_number="А1", legacy_article=None):
    payload, owner, _, _ = await prepared(context)
    _, _, database, _, _ = context
    taxi = payload["items"][0]["executions"][0]
    taxi.update(name_ru="Такси, тамповка", name_en="Taxi, tampo print", designation="Такси")
    standard = deepcopy(taxi)
    standard.update(
        id=str(uuid4()),
        key="standard",
        name_ru="Стандартное",
        name_en="Standard",
        designation="Обычное",
    )
    standard["colours"] = []
    payload["items"][0]["executions"].append(standard)
    manifest = ExecutionImportManifest.model_validate(payload)
    plan = await plan_for(database, manifest, owner)
    async with database.sessions.begin() as session:
        await apply_execution_import(
            session, manifest, owner_user_id=owner, expected_fingerprint=plan.fingerprint
        )
        item = await session.get(CatalogueItem, manifest.items[0].catalogue_item_id)
        item.article_number = legacy_article
        brand = await CatalogueMutationService(session).resolve_or_create_brand("Москвич")
        item.brand_id = brand.id
        record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.target_catalogue_item_id == item.id
            )
        )
        candidate = deepcopy(record.candidate_json)
        # Explicit test evidence: a number of the family, not a stamp claim.
        candidate.update(
            candidate_type="saratov_item", curation_status="approved", model_number=model_number
        )
        period = {
            "start": "1980-01-01",
            "end": "1982-12-31",
            "precision": "range",
            "display_text": "1980–1982",
        }
        candidate["article_assignments"] = [
            {
                "source_fact_key": "exact-taxi-article",
                "article_code": "С-СО-51Д",
                "variant_source_fact_key": taxi["key"],
                "period": period,
            }
        ]
        candidate["production_assignments"] = [
            {
                "source_fact_key": "exact-taxi-period",
                "manufacturer": (await session.get(CatalogueSource, record.source_id)).name,
                "role": "produced_by",
                "variant_source_fact_key": taxi["key"],
                "period": period,
            }
        ]
        # Use the actual reference maker in the exact production evidence.
        maker = await session.get(CatalogueManufacturer, item.manufacturer_id)
        candidate["production_assignments"][0]["manufacturer"] = maker.name
        record.candidate_json = candidate
        record.candidate_sha256 = record.reviewed_candidate_sha256 = sha256_json(candidate)
        code = await CatalogueMutationService(session).resolve_or_create_article_code(
            namespace_key="saratov", display_code="С-СО-51Д"
        )
        session.add(
            CatalogueArticleAssignment(
                article_code_id=code.id,
                catalogue_item_id=item.id,
                catalogue_variant_id=manifest.items[0].executions[0].id,
                source_record_id=record.id,
                source_fact_key="exact-taxi-article",
                period_start=date(1980, 1, 1),
                period_end=date(1982, 12, 31),
                period_precision="range",
                period_display_text="1980–1982",
            )
        )
        session.add(
            CatalogueProductionAssignment(
                manufacturer_id=maker.id,
                role="produced_by",
                catalogue_item_id=item.id,
                catalogue_variant_id=manifest.items[0].executions[0].id,
                source_record_id=record.id,
                source_fact_key="exact-taxi-period",
                period_start=date(1980, 1, 1),
                period_end=date(1982, 12, 31),
                period_precision="range",
                period_display_text="1980–1982",
            )
        )
        record_id, source_id, batch_id = record.id, record.source_id, record.batch_id
    return manifest, record_id, source_id, batch_id


@pytest.mark.integration
async def test_exact_family_number_execution_and_trade_article_are_searchable_with_scopes(
    catalogue_media_context,
):
    client, _, database, _, _ = catalogue_media_context
    manifest, _, _, _ = await seed(catalogue_media_context)
    item_id = str(manifest.items[0].catalogue_item_id)
    taxi_id = str(manifest.items[0].executions[0].id)
    for query in ("такси", "Taxi", "А1", "A1", "С-СО-51Д"):
        response = await client.get(
            "/api/v1/catalogue/items",
            params={"q": query, "manufacturer_group": "saratov-lineage"},
            headers={"X-OMA-Locale": "ru"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["total"] == 1
        row = response.json()["items"][0]
        assert row["id"] == item_id
        assert row["model_numbers"] == [{"code": "А1", "scope": "model_family"}]
        if query in ("такси", "Taxi", "С-СО-51Д"):
            assert row["matched_executions"] == [{"id": taxi_id, "name": "Такси, тамповка"}]
    assert (await client.get("/api/v1/catalogue/items", params={"q": "A10"})).json()["total"] == 0
    assert (await client.get("/api/v1/catalogue/items", params={"q": taxi_id})).json()["total"] == 0
    detail = (
        await client.get(f"/api/v1/catalogue/items/{item_id}", headers={"X-OMA-Locale": "en"})
    ).json()
    assert detail["brand"]["name"] == "Moskvich"
    assert detail["trade_articles"] == []  # Taxi-specific article does not become a base SKU.
    assert detail["periods"] == []
    variants = (await client.get(f"/api/v1/catalogue/items/{item_id}/executions")).json()["items"]
    taxi = next(v for v in variants if v["id"] == taxi_id)
    standard = next(v for v in variants if v["id"] != taxi_id)
    assert taxi["model_numbers"] == [{"code": "А1", "scope": "model_family"}]
    assert taxi["trade_articles"] == [
        {
            "code": "С-СО-51Д",
            "scope": "execution",
            "period": {
                "start": "1980-01-01",
                "end": "1982-12-31",
                "precision": "range",
                "display_text": "1980–1982",
            },
        }
    ]
    assert taxi["periods"] == [
        {
            "start": "1980-01-01",
            "end": "1982-12-31",
            "precision": "range",
            "display_text": "1980–1982",
        }
    ]
    assert standard["trade_articles"] == [] and standard["periods"] == []
    assert "source_record" not in str(variants) and "raw_payload" not in str(variants)
    brands = (await client.get("/api/v1/catalogue/brands", headers={"X-OMA-Locale": "en"})).json()[
        "items"
    ]
    assert brands[0]["name"] == "Moskvich"


@pytest.mark.integration
@pytest.mark.parametrize(
    "invalid",
    [
        "disabled",
        "failed_batch",
        "held",
        "stale_hash",
        "cross_item",
        "other_namespace",
        "changed_period",
    ],
)
async def test_search_and_metadata_fail_closed_for_unreviewed_or_mismatched_facts(
    catalogue_media_context, invalid
):
    client, _, database, _, _ = catalogue_media_context
    manifest, record_id, source_id, batch_id = await seed(catalogue_media_context)
    async with database.sessions.begin() as session:
        record = await session.get(CatalogueSourceRecord, record_id)
        if invalid == "disabled":
            (await session.get(CatalogueSource, source_id)).enabled = False
        elif invalid == "failed_batch":
            (await session.get(CatalogueIngestionBatch, batch_id)).status = "failed"
        elif invalid == "held":
            record.status = "needs_review"
        elif invalid == "stale_hash":
            record.candidate_json = {**record.candidate_json, "model_number": "А33"}
        elif invalid == "cross_item":
            record.target_catalogue_item_id = None
        elif invalid == "other_namespace":
            (
                await session.scalar(
                    select(CatalogueArticleCode)
                    .join(CatalogueArticleAssignment)
                    .where(CatalogueArticleAssignment.source_record_id == record_id)
                )
            ).namespace_key = f"not-a-commodity-code.{record_id}"
        else:
            (
                await session.scalar(select(CatalogueArticleAssignment))
            ).period_display_text = "Different unrevised period"
    queries = ["С-СО-51Д"]
    if invalid not in {"other_namespace", "changed_period"}:
        queries += ["такси", "А1"]
    for query in queries:
        response = await client.get("/api/v1/catalogue/items", params={"q": query})
        assert response.status_code == 200, response.text
        assert response.json()["total"] == 0
    variants = (
        await client.get(
            f"/api/v1/catalogue/items/{manifest.items[0].catalogue_item_id}/executions"
        )
    ).json()["items"]
    if invalid not in {"other_namespace", "changed_period"}:
        assert variants == []
    else:
        assert all(v["trade_articles"] == [] for v in variants)


@pytest.mark.integration
async def test_legacy_number_is_not_a_sku_and_no_cohort_means_no_historical_inference(
    catalogue_media_context,
):
    client, _, database, _, _ = catalogue_media_context
    manifest, _, _, _ = await seed(catalogue_media_context, model_number="П1", legacy_article="П1")
    item_id = manifest.items[0].catalogue_item_id
    detail = (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()
    assert detail["article_number"] is None
    assert detail["model_numbers"] == [{"code": "П1", "scope": "model_family"}]
    async with database.sessions.begin() as session:
        membership = await session.scalar(
            select(CataloguePresentationGroupItem).where(
                CataloguePresentationGroupItem.catalogue_item_id == item_id
            )
        )
        await session.delete(membership)
    detail = (await client.get(f"/api/v1/catalogue/items/{item_id}")).json()
    assert detail["model_numbers"] == [] and detail["article_number"] == "П1"
    assert (await client.get("/api/v1/catalogue/items", params={"q": "такси"})).json()["total"] == 0


@pytest.mark.integration
async def test_source_snapshot_refreshes_loaded_identity_map_after_review_is_invalidated(
    catalogue_media_context,
):
    _, _, database, _, _ = catalogue_media_context
    manifest, record_id, _, _ = await seed(catalogue_media_context)
    async with database.sessions() as session:
        held = await session.get(CatalogueSourceRecord, record_id)
        assert (
            (await public_saratov_facts(session))
            .items[manifest.items[0].catalogue_item_id]
            .model_numbers
        )
        async with database.sessions.begin() as writer:
            row = await writer.get(CatalogueSourceRecord, record_id)
            row.candidate_json = {**row.candidate_json, "model_number": "unreviewed"}
        facts = await public_saratov_facts(session)
        assert facts.items[manifest.items[0].catalogue_item_id].model_numbers == []
        assert facts.confirmed_executions == []
        assert held.candidate_json["model_number"] == "unreviewed"


@pytest.mark.integration
async def test_family_number_search_does_not_match_partial_legacy_fields_or_bonnet_words(
    catalogue_media_context,
):
    from scale_model_collection.models import CatalogueVariant

    client, _, database, _, _ = catalogue_media_context
    manifest, record_id, _, _ = await seed(
        catalogue_media_context, model_number="A10", legacy_article="A10"
    )
    item_id = manifest.items[0].catalogue_item_id
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        item.name = "Legacy A10 title"
        item.normalized_name = "legacy a10 title"
        await CatalogueMutationService(session).resolve_or_create_alias(
            item_id, "Old A10 designation"
        )
        execution = await session.get(CatalogueVariant, manifest.items[0].executions[0].id)
        execution.modification_ru = "Капот 1-го типа"
        record = await session.get(CatalogueSourceRecord, record_id)
        candidate = deepcopy(record.candidate_json)
        candidate["variants"][0]["modification_ru"] = execution.modification_ru
        record.candidate_json = candidate
        record.candidate_sha256 = record.reviewed_candidate_sha256 = sha256_json(candidate)
    for query in ("A1", "А1", "Т-1"):
        result = await client.get(
            "/api/v1/catalogue/items", params={"q": query, "manufacturer_group": "saratov-lineage"}
        )
        assert result.status_code == 200, result.text
        assert result.json()["total"] == 0
    exact = await client.get(
        "/api/v1/catalogue/items", params={"q": "А10", "manufacturer_group": "saratov-lineage"}
    )
    assert [row["id"] for row in exact.json()["items"]] == [str(item_id)]
    assert (await client.get("/api/v1/catalogue/items", params={"q": "капот"})).json()["total"] == 1
    # Generic search outside the Saratov historical namespace keeps its existing
    # behavior, including aliases and article fragments.
    async with database.sessions.begin() as session:
        membership = await session.scalar(
            select(CataloguePresentationGroupItem).where(
                CataloguePresentationGroupItem.catalogue_item_id == item_id
            )
        )
        await session.delete(membership)
    assert (await client.get("/api/v1/catalogue/items", params={"q": "A1"})).json()["total"] == 1


@pytest.mark.integration
async def test_discovery_uses_same_number_semantics_as_detail(catalogue_media_context, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from scale_model_collection.api import catalogue as api

    client, _, _, _, _ = catalogue_media_context
    manifest, _, _, _ = await seed(catalogue_media_context, model_number="П1", legacy_article="П1")
    item_id = manifest.items[0].catalogue_item_id
    monkeypatch.setattr(api, "CURATED_MODEL_IDS", (item_id,))

    async def approved(_session, item_ids, **_kwargs):
        return {value: True for value in item_ids}

    async def images(_session, _storage, _settings, rows, **_kwargs):
        return {
            item.id: api.CataloguePrimaryImageResponse(
                media_id=item.id,
                url="https://media.test/exact-approved.webp",
                url_expires_at=datetime.now(UTC) + timedelta(minutes=1),
                media_type="image/webp",
                width=960,
                height=640,
                view_type="front",
                content_kind="prototype_illustration",
                prototype_granularity=None,
                alt_text=item.name,
                attribution_required=False,
                public_attribution=None,
            )
            for item, _maker in rows
        }

    monkeypatch.setattr(api, "approved_primary_rows", approved)
    monkeypatch.setattr(api, "primary_image_projections", images)
    result = await client.get("/api/v1/catalogue/discovery")
    assert result.status_code == 200, result.text
    item = result.json()["popular_models"][0]
    assert item["id"] == str(item_id)
    assert item["model_numbers"] == [{"code": "П1", "scope": "model_family"}]
    assert item["article_number"] is None
