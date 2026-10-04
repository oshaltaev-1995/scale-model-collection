"""PostgreSQL acceptance coverage for P3.2c Saratov evidence ingestion."""

from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_ingestion import (
    apply_catalogue_record,
    approve_catalogue_record,
    bootstrap_saratov_catalogue_source,
    process_ingestion_batch,
    request_ingestion_batch,
)
from scale_model_collection.catalogue_saratov import SaratovCuratedWorkbookAdapter
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueArticleAssignment,
    CatalogueArticleCode,
    CatalogueBatchStatus,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CataloguePriceEvidence,
    CatalogueProductionAssignment,
    CatalogueProposedAction,
    CatalogueRecordStatus,
    CatalogueSourceRecord,
    CatalogueVariant,
    CollectionItem,
)

MANIFEST = Path(__file__).parents[3] / "reference" / "catalogue" / "saratov-curated-v2.json"


@pytest.fixture
async def saratov_context(tmp_path: Path) -> AsyncIterator[tuple[Database, Settings]]:
    database_url = isolated_database_url()
    settings = Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr(database_url),
        public_app_url=AnyHttpUrl("http://testserver"),
        argon2_memory_kib=19_456,
        argon2_time_cost=2,
        argon2_parallelism=1,
    )
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE background_jobs, audit_events, catalogue_sources, "
                "catalogue_manufacturers, catalogue_brands, catalogue_scales, "
                "catalogue_article_codes "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield database, settings
    await database.dispose()


@pytest.mark.integration
async def test_curated_saratov_batch_applies_v2_evidence_without_reserved_number_items(
    saratov_context: tuple[Database, Settings], tmp_path: Path
) -> None:
    database, _settings = saratov_context
    adapter = SaratovCuratedWorkbookAdapter(
        manifest_path=MANIFEST,
        private_workbook_path=tmp_path / "unavailable-private-workbook.xlsx",
    )
    async with database.sessions.begin() as session:
        source_result = await bootstrap_saratov_catalogue_source(
            session, operator_ref="tests/saratov"
        )
        source_id = source_result["id"]
        assert isinstance(source_id, UUID)
        batch, created = await request_ingestion_batch(
            session,
            source_id=source_id,
            request_key="tests:saratov:first",
            parser_version=adapter.parser_version,
            operator_ref="tests/saratov",
        )
        assert created

    assert (
        await process_ingestion_batch(
            database.sessions,
            batch_id=batch.id,
            adapters={adapter.adapter_key: adapter},
        )
        == "catalogue-batch-staged"
    )

    async with database.sessions.begin() as session:
        staged = await session.get(CatalogueIngestionBatch, batch.id)
        assert staged is not None
        assert staged.snapshot_complete is False
        assert staged.discovered_count == 52
        records = list(
            (
                await session.execute(
                    select(CatalogueSourceRecord)
                    .where(CatalogueSourceRecord.batch_id == batch.id)
                    .order_by(CatalogueSourceRecord.source_record_key)
                )
            ).scalars()
        )
        approved_candidates = [
            record for record in records if record.proposed_action == CatalogueProposedAction.CREATE
        ]
        conflicts = [
            record
            for record in records
            if record.proposed_action == CatalogueProposedAction.CONFLICT
        ]
        assert len(approved_candidates) == 52
        assert len(conflicts) == 0
        assert all(record.status == CatalogueRecordStatus.NEEDS_REVIEW for record in records)
        assert all(
            "seller" not in str(record.raw_payload_json).casefold()
            and "acquisition" not in str(record.raw_payload_json).casefold()
            and "valuation" not in str(record.raw_payload_json).casefold()
            for record in records
        )
        for record in approved_candidates:
            await approve_catalogue_record(
                session,
                record_id=record.id,
                action="create",
                operator_ref="tests/saratov",
            )

    for record in approved_candidates:
        assert (
            await apply_catalogue_record(
                database.sessions,
                record_id=record.id,
                expected_candidate_hash=record.candidate_sha256,
                operator_ref="tests/saratov",
            )
        ).startswith("catalogue-record-applied:")

    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CatalogueItem)) == 52
        assert await session.scalar(select(func.count()).select_from(CatalogueItemSourceLink)) == 52
        assert await session.scalar(select(func.count()).select_from(CatalogueVariant)) == 15
        assert await session.scalar(select(func.count()).select_from(CatalogueArticleCode)) == 34
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueArticleAssignment)) == 52
        )
        assert await session.scalar(select(func.count()).select_from(CataloguePriceEvidence)) == 52
        assert (
            await session.scalar(select(func.count()).select_from(CatalogueProductionAssignment))
            == 43
        )
        assert await session.scalar(select(func.count()).select_from(CollectionItem)) == 0

        a19 = await session.scalar(
            select(CatalogueItem).where(CatalogueItem.name == "Москвич-пикап")
        )
        assert a19 is not None
        a19_codes = set(
            (
                await session.execute(
                    select(CatalogueArticleCode.display_code)
                    .join(
                        CatalogueArticleAssignment,
                        CatalogueArticleAssignment.article_code_id == CatalogueArticleCode.id,
                    )
                    .where(CatalogueArticleAssignment.catalogue_item_id == a19.id)
                )
            ).scalars()
        )
        assert a19_codes == {"С-СО-51Д", "С-СО-98Д"}
        a19_sequence = dict(
            (
                await session.execute(
                    select(
                        CatalogueArticleCode.display_code,
                        CatalogueArticleAssignment.sequence_ordinal,
                    )
                    .join(
                        CatalogueArticleAssignment,
                        CatalogueArticleAssignment.article_code_id == CatalogueArticleCode.id,
                    )
                    .where(CatalogueArticleAssignment.catalogue_item_id == a19.id)
                )
            ).all()
        )
        assert a19_sequence == {"С-СО-98Д": 1, "С-СО-51Д": 2}

        reused_51d = await session.scalar(
            select(func.count(func.distinct(CatalogueArticleAssignment.catalogue_item_id)))
            .join(
                CatalogueArticleCode,
                CatalogueArticleCode.id == CatalogueArticleAssignment.article_code_id,
            )
            .where(CatalogueArticleCode.display_code == "С-СО-51Д")
        )
        assert reused_51d == 12
        price = await session.scalar(
            select(CataloguePriceEvidence).where(
                CataloguePriceEvidence.raw_price_text == "3 р. 50 коп."
            )
        )
        assert price is not None
        assert str(price.amount) == "3.5000"
        assert price.currency_code == "SUR"
        contradictory_a23_prices = list(
            (
                await session.execute(
                    select(CataloguePriceEvidence.amount)
                    .join(
                        CatalogueItem,
                        CatalogueItem.id == CataloguePriceEvidence.catalogue_item_id,
                    )
                    .join(
                        CatalogueArticleAssignment,
                        CatalogueArticleAssignment.id
                        == CataloguePriceEvidence.article_assignment_id,
                    )
                    .join(
                        CatalogueArticleCode,
                        CatalogueArticleCode.id == CatalogueArticleAssignment.article_code_id,
                    )
                    .where(
                        CatalogueItem.name == "ГАЗ-24-02 «Аэрофлот-Эскорт»",
                        CatalogueArticleCode.display_code == "С-СО-143Д",
                    )
                )
            ).scalars()
        )
        assert {str(amount) for amount in contradictory_a23_prices} == {"10.5000", "15.0000"}

        manufacturers = set(
            (
                await session.execute(
                    select(CatalogueManufacturer.name).where(
                        CatalogueManufacturer.name.in_(["ПО «Тантал»", "Радон", "УАЗ", "ГАЗ"])
                    )
                )
            ).scalars()
        )
        assert manufacturers == {"ПО «Тантал»", "Радон", "УАЗ", "ГАЗ"}
        a34_production_count = await session.scalar(
            select(func.count())
            .select_from(CatalogueProductionAssignment)
            .join(CatalogueItem)
            .where(CatalogueItem.name == "УАЗ-469")
        )
        assert a34_production_count == 3
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .where(CatalogueItem.name == "УАЗ-469")
            )
            == 1
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueVariant)
                .where(CatalogueVariant.designation == "Декаль")
            )
            == 4
        )
        assert not await session.scalar(
            select(func.count())
            .select_from(CatalogueItem)
            .where(CatalogueItem.name.in_(["A28", "A29", "A30", "A33", "A43"]))
        )
        settled = await session.get(CatalogueIngestionBatch, batch.id)
        assert settled is not None
        assert settled.status == CatalogueBatchStatus.CLOSED

    async with database.sessions.begin() as session:
        second, created = await request_ingestion_batch(
            session,
            source_id=source_id,
            request_key="tests:saratov:repeat",
            parser_version=adapter.parser_version,
            operator_ref="tests/saratov",
        )
        assert created
    assert (
        await process_ingestion_batch(
            database.sessions,
            batch_id=second.id,
            adapters={adapter.adapter_key: adapter},
        )
        == "catalogue-batch-duplicate"
    )

    async with database.sessions.begin() as session:
        olympic_variant = await session.scalar(
            select(CatalogueVariant).where(
                CatalogueVariant.designation == "БОС / Олимпийская тампопечать"
            )
        )
        assert olympic_variant is not None
        parent_item_id = olympic_variant.catalogue_item_id
        other_item = await session.scalar(
            select(CatalogueItem).where(CatalogueItem.name == "Москвич-412 ГАИ")
        )
        article_code = await session.scalar(select(CatalogueArticleCode).limit(1))
        assert other_item is not None
        assert article_code is not None
        mutation = CatalogueMutationService(session)
        with pytest.raises(ValueError, match="does not belong"):
            await mutation.create_article_assignment(
                article_code_id=article_code.id,
                catalogue_item_id=other_item.id,
                catalogue_variant_id=olympic_variant.id,
                source_record_id=olympic_variant.source_record_id,
                source_fact_key="test:wrong-item-variant",
            )
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await mutation.create_variant(
                    catalogue_item_id=parent_item_id,
                    designation=olympic_variant.designation,
                    execution_type=olympic_variant.execution_type,
                    source_record_id=olympic_variant.source_record_id,
                    source_fact_key="test:duplicate-normalized-variant",
                )
        await session.delete(olympic_variant)
        await session.flush()
        assert await session.get(CatalogueItem, parent_item_id) is not None
