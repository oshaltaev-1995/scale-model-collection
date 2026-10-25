"""P3.7 value-bound Catalogue provenance acceptance coverage."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.integration.test_catalogue_ingestion import _batch, _source
from tests.integration.test_collections_items import _register_verify_login

from scale_model_collection.catalogue_ingestion import (
    apply_catalogue_record,
    approve_catalogue_record,
    process_ingestion_batch,
    sha256_json,
)
from scale_model_collection.catalogue_provenance import (
    backfill_catalogue_provenance,
    record_ingestion_assertions,
    safe_external_url,
)
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueFactAssertion,
    CatalogueItem,
    CatalogueSourceRecord,
)

pytest_plugins = ("tests.integration.test_catalogue_ingestion",)


def test_external_provenance_url_is_display_only_and_credential_safe() -> None:
    assert safe_external_url("https://example.test/reference") == "https://example.test/reference"
    assert safe_external_url("javascript:alert(1)") is None
    assert safe_external_url("https://user:secret@example.test/private") is None
    assert safe_external_url("file:///private/catalogue.xlsx") is None
    assert safe_external_url("http://127.0.0.1/private") is None
    assert safe_external_url("https://catalogue.local/private") is None


@pytest.mark.integration
async def test_ingestion_provenance_is_value_bound_bounded_and_idempotent(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, settings = ingestion_context
    source = await _source(database, key="provenance-source")
    batch = await _batch(database, source.id, "provenance:first")
    await process_ingestion_batch(database.sessions, batch_id=batch.id)
    async with database.sessions() as session:
        record = await session.scalar(
            select(CatalogueSourceRecord)
            .where(CatalogueSourceRecord.batch_id == batch.id)
            .order_by(CatalogueSourceRecord.source_record_key)
        )
        assert record is not None
        record_id = record.id
        candidate_sha256 = record.candidate_sha256
    async with database.sessions.begin() as session:
        await approve_catalogue_record(
            session,
            record_id=record_id,
            action="create",
            operator_ref="tests/provenance",
        )
    await apply_catalogue_record(
        database.sessions,
        record_id=record_id,
        expected_candidate_hash=candidate_sha256,
        operator_ref="tests/provenance",
    )

    async with database.sessions() as session:
        record = await session.get(CatalogueSourceRecord, record_id)
        assert record is not None and record.target_catalogue_item_id is not None
        item_id = record.target_catalogue_item_id
        assertions = list(
            await session.scalars(
                select(CatalogueFactAssertion).where(
                    CatalogueFactAssertion.catalogue_item_id == item_id
                )
            )
        )
        assert {row.fact_key for row in assertions} >= {
            "manufacturer",
            "series",
            "scale",
            "name",
            "issue_number",
        }
        assert all(row.value_sha256 and len(row.value_sha256) == 32 for row in assertions)

    app = create_app(settings=settings, database=database)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        guest_response = await client.get(f"/api/v1/catalogue/items/{item_id}/provenance")
        assert guest_response.status_code == 200, guest_response.text
        assert "private_notes" not in guest_response.text
        assert "seller" not in guest_response.text
        await _register_verify_login(
            client, database, settings, email="provenance-reader@example.com"
        )
        response = await client.get(f"/api/v1/catalogue/items/{item_id}/provenance")
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["summary"]["assertion_count"] == len(assertions)
        assert payload["summary"]["truncated"] is False
        assert payload["media_provenance_separate"] is True
        assert all(len(fact["evidence"]) <= 200 for fact in payload["facts"])
        assert "private_notes" not in response.text
        assert "seller" not in response.text

        async with database.sessions.begin() as session:
            first = await backfill_catalogue_provenance(session)
        async with database.sessions.begin() as session:
            second = await backfill_catalogue_provenance(session)
        assert first.inserted == 0
        assert second.inserted == 0
        assert first.total_assertions == second.total_assertions

        async with database.sessions.begin() as session:
            item = await session.get(CatalogueItem, item_id)
            assert item is not None
            item.name = "A later unsupported canonical name"
            item.normalized_name = "a later unsupported canonical name"
            item.article_number = "LEGACY-UNSOURCED"
        changed = (await client.get(f"/api/v1/catalogue/items/{item_id}/provenance")).json()
        name_fact = next(fact for fact in changed["facts"] if fact["fact_key"] == "name")
        article_fact = next(
            fact for fact in changed["facts"] if fact["fact_key"] == "article_number"
        )
        assert name_fact["status"] == "unsupported"
        assert name_fact["evidence"][0]["supports_current_value"] is False
        assert article_fact["status"] == "unsupported"


@pytest.mark.integration
async def test_multiple_and_conflicting_source_claims_are_preserved(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, _settings = ingestion_context
    source = await _source(database, key="provenance-conflict")
    batch = await _batch(database, source.id, "provenance:conflict")
    async with database.sessions.begin() as session:
        from scale_model_collection.catalogue_domain import CatalogueMutationService

        mutation = CatalogueMutationService(session)
        manufacturer = await mutation.create_manufacturer("Evidence Works")
        item = await mutation.create_item(manufacturer_id=manufacturer.id, name="Canonical model")
        item_id = item.id
        for index, name in enumerate(("Canonical model", "Canonical model", "Disputed model"), 1):
            candidate = {"manufacturer": "Evidence Works", "name": name}
            digest = sha256_json(candidate)
            record = CatalogueSourceRecord(
                batch_id=batch.id,
                source_id=source.id,
                source_record_key=f"evidence:{index}",
                identity_kind="opaque",
                identity_stability="snapshot_only",
                external_key=f"reference-{index}",
                source_url=(
                    "https://user:secret@example.test/private"
                    if index == 3
                    else f"https://example.test/reference-{index}"
                ),
                raw_payload_json=candidate,
                raw_record_sha256=digest,
                candidate_json=candidate,
                candidate_sha256=digest,
                status="applied",
                proposed_action="link",
                target_catalogue_item_id=item.id,
                issues_json=[],
                reviewed_candidate_sha256=digest,
                review_metadata_json={},
                applied_change_json={"action": "link", "fields": {}},
            )
            session.add(record)
            await session.flush()
            await record_ingestion_assertions(session, source_record=record, catalogue_item=item)

    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        from scale_model_collection.catalogue_provenance import provenance_projection

        projection = await provenance_projection(session, catalogue_item=item)
    name_fact = next(fact for fact in projection["facts"] if fact["fact_key"] == "name")
    assert name_fact["status"] == "conflicting"
    assert name_fact["supporting_source_count"] == 2
    assert len(name_fact["evidence"]) == 3
    credential_evidence = next(
        row for row in name_fact["evidence"] if row["source_reference"] == "reference-3"
    )
    assert credential_evidence["source_url"] is None
