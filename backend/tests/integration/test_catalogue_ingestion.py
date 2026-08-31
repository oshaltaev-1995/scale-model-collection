"""PostgreSQL acceptance coverage for the P3.2a staging and apply boundary."""

from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from tests.destructive_safety import isolated_database_url

from scale_model_collection.catalogue_cli import run_cli
from scale_model_collection.catalogue_ingestion import (
    CATALOGUE_APPLY_CONFLICT,
    CATALOGUE_INTERNAL_FAILURE,
    CATALOGUE_SOURCE_ACTIVE_BATCH,
    CATALOGUE_SOURCE_IDENTITY_DUPLICATE,
    CatalogueIngestionError,
    CatalogueSourceAdapter,
    CatalogueSourceConfig,
    CatalogueSourceRecordInput,
    DeterministicFixtureAdapter,
    SourceSnapshot,
    apply_catalogue_record,
    approve_catalogue_record,
    canonical_json_bytes,
    create_catalogue_source,
    decide_catalogue_record,
    mark_catalogue_job_terminal_failure,
    process_ingestion_batch,
    request_ingestion_batch,
    source_record_not_seen_in_latest_complete_batch,
)
from scale_model_collection.catalogue_jobs import (
    enqueue_catalogue_apply,
    enqueue_catalogue_ingestion,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueBatchStatus,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueProposedAction,
    CatalogueRecordStatus,
    CatalogueSource,
    CatalogueSourceRecord,
)


@pytest.fixture
async def ingestion_context() -> AsyncIterator[tuple[Database, Settings]]:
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
                "catalogue_manufacturers, catalogue_brands, catalogue_scales "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield database, settings
    await database.dispose()


async def _source(
    database: Database,
    *,
    key: str,
    source_type: str = "publication_list",
    base_url: str | None = "https://old.invalid/catalogue",
) -> CatalogueSource:
    async with database.sessions.begin() as session:
        return await create_catalogue_source(
            session,
            source_key=key,
            name=f"Fixture {key}",
            source_type=source_type,
            adapter_key="deterministic_fixture",
            base_url=base_url,
            locale="ru",
        )


async def _batch(
    database: Database,
    source_id: UUID,
    request_key: str,
    parser_version: str = "fixture-1",
) -> CatalogueIngestionBatch:
    async with database.sessions.begin() as session:
        batch, created = await request_ingestion_batch(
            session,
            source_id=source_id,
            request_key=request_key,
            parser_version=parser_version,
            operator_ref="tests/operator",
        )
        assert created
        return batch


class ChangedFixtureAdapter(DeterministicFixtureAdapter):
    parser_version = "fixture-2"

    @staticmethod
    def _publication_records() -> list[dict[str, object]]:
        records = DeterministicFixtureAdapter._publication_records()
        facts = records[0]["facts"]
        assert isinstance(facts, dict)
        facts["name"] = "Москвич-407 обновлённый"
        facts["prototype_model"] = None
        payload = records[0]["raw_payload"]
        assert isinstance(payload, dict)
        payload["title"] = "Москвич-407 обновлённый"
        return records


class DuplicateKeyAdapter(DeterministicFixtureAdapter):
    parser_version = "duplicate-1"

    def parse(
        self, source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        records = list(super().parse(source, snapshot))
        return [records[0], records[0]]


class IncompleteFixtureAdapter(DeterministicFixtureAdapter):
    parser_version = "incomplete-1"

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        snapshot = await super().fetch(source)
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=snapshot.payload,
            media_type=snapshot.media_type,
            complete=False,
            warnings=({"code": "PARTIAL_FIXTURE"},),
        )


class InvalidFixtureAdapter(DeterministicFixtureAdapter):
    parser_version = "invalid-1"

    async def fetch(self, _source: CatalogueSourceConfig) -> SourceSnapshot:
        rows = [
            {
                "source_record_key": "opaque:invalid",
                "identity_kind": "opaque",
                "identity_stability": "snapshot_only",
                "raw_payload": {"name": "invalid"},
                "facts": {"manufacturer": "   ", "name": "Invalid"},
            }
        ]
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=canonical_json_bytes(rows),
            media_type="application/json",
            complete=True,
        )


@pytest.mark.integration
async def test_source_batch_constraints_request_idempotency_and_snapshot_semantics(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, _settings = ingestion_context
    source = await _source(database, key="publication-a")
    source_id = source.id
    original_id = source.id
    async with database.sessions.begin() as session:
        stored = await session.get(CatalogueSource, source_id)
        assert stored is not None
        stored.base_url = "https://new.invalid/catalogue"
        stored.enabled = False
    async with database.sessions() as session:
        retained = await session.get(CatalogueSource, source_id)
        assert retained is not None and retained.id == original_id and retained.enabled is False
    async with database.sessions.begin() as session:
        retained = await session.get(CatalogueSource, source_id)
        assert retained is not None
        retained.enabled = True

    first = await _batch(database, source_id, "request:first")
    async with database.sessions.begin() as session:
        reused, created = await request_ingestion_batch(
            session,
            source_id=source_id,
            request_key="request:first",
            parser_version="fixture-1",
            operator_ref="tests/operator",
        )
        assert not created and reused.id == first.id
        with pytest.raises(CatalogueIngestionError) as active:
            await request_ingestion_batch(
                session,
                source_id=source_id,
                request_key="request:blocked",
                parser_version="fixture-1",
                operator_ref="tests/operator",
            )
        assert active.value.code == CATALOGUE_SOURCE_ACTIVE_BATCH

    assert await process_ingestion_batch(database.sessions, batch_id=first.id) == (
        "catalogue-batch-staged"
    )
    async with database.sessions() as session:
        staged = await session.get(CatalogueIngestionBatch, first.id)
        assert staged is not None
        assert staged.status == CatalogueBatchStatus.REVIEW_READY
        assert (staged.discovered_count, staged.review_count, staged.invalid_count) == (2, 2, 0)
        assert staged.snapshot_complete is True
        assert len(staged.snapshot_sha256 or b"") == 32
        assert len(staged.record_set_sha256 or b"") == 32

    duplicate = await _batch(database, source_id, "request:duplicate")
    assert await process_ingestion_batch(database.sessions, batch_id=duplicate.id) == (
        "catalogue-batch-duplicate"
    )
    async with database.sessions() as session:
        duplicate_row = await session.get(CatalogueIngestionBatch, duplicate.id)
        assert duplicate_row is not None
        assert duplicate_row.status == CatalogueBatchStatus.CLOSED
        assert duplicate_row.duplicate_of_batch_id == first.id
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueSourceRecord)
                .where(CatalogueSourceRecord.batch_id == duplicate.id)
            )
            == 0
        )

    reparse = await _batch(database, source_id, "request:parser-v2", "fixture-2")
    adapter: CatalogueSourceAdapter = ChangedFixtureAdapter()
    assert (
        await process_ingestion_batch(
            database.sessions,
            batch_id=reparse.id,
            adapters={adapter.adapter_key: adapter},
        )
        == "catalogue-batch-staged"
    )
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueSourceRecord)
                .where(CatalogueSourceRecord.batch_id == reparse.id)
            )
            == 2
        )

    async with database.sessions() as session:
        with pytest.raises(IntegrityError):
            async with session.begin():
                await create_catalogue_source(
                    session,
                    source_key="publication-a",
                    name="Same key, unrelated URL",
                    source_type="structured_file",
                    adapter_key="deterministic_fixture",
                    base_url="https://third.invalid",
                )


@pytest.mark.integration
async def test_review_create_link_update_conflict_and_per_record_apply(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, _settings = ingestion_context
    source_a = await _source(database, key="source-a")
    first = await _batch(database, source_a.id, "review:first")
    await process_ingestion_batch(database.sessions, batch_id=first.id)
    async with database.sessions.begin() as session:
        create_record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.batch_id == first.id,
                CatalogueSourceRecord.source_record_key.like("%issue:1"),
            )
        )
        assert create_record is not None
        await approve_catalogue_record(
            session,
            record_id=create_record.id,
            action="create",
            operator_ref="catalogue/operator-one",
        )
        create_id = create_record.id
        create_hash = create_record.candidate_sha256
        assert create_record.reviewed_candidate_sha256 == create_hash
    applied = await apply_catalogue_record(
        database.sessions,
        record_id=create_id,
        expected_candidate_hash=create_hash,
        operator_ref="catalogue/operator-one",
    )
    assert applied.startswith("catalogue-record-applied:")
    assert (
        await apply_catalogue_record(
            database.sessions,
            record_id=create_id,
            expected_candidate_hash=create_hash,
            operator_ref="catalogue/operator-one",
        )
        == applied
    )
    with pytest.raises(CatalogueIngestionError) as wrong_retry:
        await apply_catalogue_record(
            database.sessions,
            record_id=create_id,
            expected_candidate_hash=b"\x00" * 32,
            operator_ref="catalogue/operator-one",
        )
    assert wrong_retry.value.code == CATALOGUE_APPLY_CONFLICT
    async with database.sessions() as session:
        created_record = await session.get(CatalogueSourceRecord, create_id)
        assert created_record is not None and created_record.status == CatalogueRecordStatus.APPLIED
        item_id = created_record.target_catalogue_item_id
        assert item_id is not None
        item = await session.get(CatalogueItem, item_id)
        link = await session.scalar(
            select(CatalogueItemSourceLink).where(
                CatalogueItemSourceLink.source_id == source_a.id,
                CatalogueItemSourceLink.source_record_key == created_record.source_record_key,
            )
        )
        assert item is not None and link is not None
        assert link.first_seen_record_id == create_id == link.last_applied_record_id
        assert created_record.applied_change_json["action"] == "create"

    source_b = await _source(database, key="source-b", base_url=None)
    second = await _batch(database, source_b.id, "review:link")
    await process_ingestion_batch(database.sessions, batch_id=second.id)
    async with database.sessions.begin() as session:
        link_record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.batch_id == second.id,
                CatalogueSourceRecord.source_record_key.like("%issue:1"),
            )
        )
        assert link_record is not None
        assert link_record.proposed_action == CatalogueProposedAction.LINK
        await approve_catalogue_record(
            session,
            record_id=link_record.id,
            action="link",
            target_catalogue_item_id=item_id,
            operator_ref="catalogue/operator-two",
        )
        link_id, link_hash = link_record.id, link_record.candidate_sha256
    await apply_catalogue_record(
        database.sessions,
        record_id=link_id,
        expected_candidate_hash=link_hash,
        operator_ref="catalogue/operator-two",
    )
    async with database.sessions() as session:
        links = list(
            (
                await session.execute(
                    select(CatalogueItemSourceLink).where(
                        CatalogueItemSourceLink.catalogue_item_id == item_id
                    )
                )
            ).scalars()
        )
        assert {link.source_id for link in links} == {source_a.id, source_b.id}

    changed = await _batch(database, source_a.id, "review:changed", "fixture-2")
    changed_adapter = ChangedFixtureAdapter()
    await process_ingestion_batch(
        database.sessions,
        batch_id=changed.id,
        adapters={changed_adapter.adapter_key: changed_adapter},
    )
    async with database.sessions.begin() as session:
        changed_record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.batch_id == changed.id,
                CatalogueSourceRecord.source_record_key.like("%issue:1"),
            )
        )
        assert changed_record is not None
        assert changed_record.proposed_action == CatalogueProposedAction.UPDATE
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        item.prototype_model = "407"
        await approve_catalogue_record(
            session,
            record_id=changed_record.id,
            action="update",
            fields=["name"],
            operator_ref="catalogue/operator-one",
        )
        changed_id, changed_hash = changed_record.id, changed_record.candidate_sha256
    async with database.sessions.begin() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        item.name = "Manual correction"
        item.normalized_name = "manual correction"
    with pytest.raises(CatalogueIngestionError) as stale:
        await apply_catalogue_record(
            database.sessions,
            record_id=changed_id,
            expected_candidate_hash=changed_hash,
            operator_ref="catalogue/operator-one",
        )
    assert stale.value.code == CATALOGUE_APPLY_CONFLICT
    async with database.sessions.begin() as session:
        conflicted = await session.get(CatalogueSourceRecord, changed_id)
        assert conflicted is not None
        assert conflicted.status == CatalogueRecordStatus.NEEDS_REVIEW
        assert conflicted.proposed_action == CatalogueProposedAction.CONFLICT
        await approve_catalogue_record(
            session,
            record_id=changed_id,
            action="update",
            fields=["name"],
            operator_ref="catalogue/operator-one",
        )
    await apply_catalogue_record(
        database.sessions,
        record_id=changed_id,
        expected_candidate_hash=changed_hash,
        operator_ref="catalogue/operator-one",
    )
    async with database.sessions() as session:
        item = await session.get(CatalogueItem, item_id)
        assert item is not None
        assert item.name == "Москвич-407 обновлённый"
        assert item.prototype_model == "407"
        audits = list(
            (
                await session.execute(
                    select(AuditEvent).where(AuditEvent.resource_id.in_([create_id, changed_id]))
                )
            ).scalars()
        )
        assert any(
            event.metadata_json.get("operator_ref") == "catalogue/operator-one" for event in audits
        )


@pytest.mark.integration
async def test_invalid_duplicate_incomplete_terminal_failure_and_cli_security(
    ingestion_context: tuple[Database, Settings], capsys: pytest.CaptureFixture[str]
) -> None:
    database, settings = ingestion_context
    duplicate_source = await _source(database, key="duplicate-source")
    duplicate_batch = await _batch(
        database, duplicate_source.id, "failure:duplicate", "duplicate-1"
    )
    duplicate_adapter = DuplicateKeyAdapter()
    result = await process_ingestion_batch(
        database.sessions,
        batch_id=duplicate_batch.id,
        adapters={duplicate_adapter.adapter_key: duplicate_adapter},
    )
    assert result == f"failed:{CATALOGUE_SOURCE_IDENTITY_DUPLICATE}"
    async with database.sessions() as session:
        failed = await session.get(CatalogueIngestionBatch, duplicate_batch.id)
        assert failed is not None and failed.status == CatalogueBatchStatus.FAILED
        assert failed.error_code == CATALOGUE_SOURCE_IDENTITY_DUPLICATE

    incomplete_source = await _source(database, key="incomplete-source")
    incomplete_batch = await _batch(database, incomplete_source.id, "partial:one", "incomplete-1")
    incomplete_adapter = IncompleteFixtureAdapter()
    await process_ingestion_batch(
        database.sessions,
        batch_id=incomplete_batch.id,
        adapters={incomplete_adapter.adapter_key: incomplete_adapter},
    )
    async with database.sessions() as session:
        partial = await session.get(CatalogueIngestionBatch, incomplete_batch.id)
        assert partial is not None and partial.snapshot_complete is False
        assert partial.warning_summary_json == [{"code": "PARTIAL_FIXTURE"}]

    invalid_source = await _source(database, key="invalid-source")
    invalid_batch = await _batch(database, invalid_source.id, "invalid:one", "invalid-1")
    invalid_adapter = InvalidFixtureAdapter()
    await process_ingestion_batch(
        database.sessions,
        batch_id=invalid_batch.id,
        adapters={invalid_adapter.adapter_key: invalid_adapter},
    )
    async with database.sessions.begin() as session:
        invalid = await session.scalar(
            select(CatalogueSourceRecord).where(CatalogueSourceRecord.batch_id == invalid_batch.id)
        )
        assert invalid is not None and invalid.status == CatalogueRecordStatus.INVALID
        assert invalid.issues_json == [{"code": "CATALOGUE_RECORD_INVALID", "blocking": True}]
        await mark_catalogue_job_terminal_failure(
            session,
            job_kind="catalogue_ingest_batch",
            resource_id=incomplete_batch.id,
        )
        # Completed staging is retained; terminal sync only settles active work.
        partial = await session.get(CatalogueIngestionBatch, incomplete_batch.id)
        assert partial is not None and partial.status == CatalogueBatchStatus.REVIEW_READY

    terminal_source = await _source(database, key="terminal-source")
    terminal_batch = await _batch(database, terminal_source.id, "terminal:one")
    async with database.sessions.begin() as session:
        await mark_catalogue_job_terminal_failure(
            session,
            job_kind="catalogue_ingest_batch",
            resource_id=terminal_batch.id,
        )
        terminal = await session.get(CatalogueIngestionBatch, terminal_batch.id)
        assert terminal is not None and terminal.status == CatalogueBatchStatus.FAILED
        assert terminal.error_code == CATALOGUE_INTERNAL_FAILURE
        ingestion_job = enqueue_catalogue_ingestion(
            session, batch_id=terminal_batch.id, settings=settings
        )
        assert ingestion_job.kind == "catalogue_ingest_batch"

    assert (
        await run_cli(
            ["record-list", "--batch-id", str(invalid_batch.id), "--status", "invalid"],
            settings=settings,
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "opaque:invalid" in output
    assert "raw_payload" not in output

    app = create_app(settings=settings, database=database)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        assert (await client.post("/api/v1/catalogue/ingestion")).status_code == 404

    async with database.sessions.begin() as session:
        job_count = await session.scalar(select(func.count()).select_from(BackgroundJob))
        assert job_count == 1
        record = await session.scalar(
            select(CatalogueSourceRecord).where(CatalogueSourceRecord.batch_id == invalid_batch.id)
        )
        assert record is not None
        # A SourceLink absence check has no side effects and cannot be inferred from partial/failed work.
        synthetic_link = CatalogueItemSourceLink(
            source_id=record.source_id,
            source_record_key=record.source_record_key,
            catalogue_item_id=UUID("00000000-0000-0000-0000-000000000001"),
            first_seen_record_id=record.id,
            latest_seen_record_id=record.id,
        )
        assert source_record_not_seen_in_latest_complete_batch(
            link=synthetic_link, latest_complete_batch_record_ids=set()
        )


@pytest.mark.integration
async def test_review_decisions_and_job_payloads_bind_candidate_hash(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, settings = ingestion_context
    source = await _source(database, key="decisions")
    batch = await _batch(database, source.id, "decisions:first")
    await process_ingestion_batch(database.sessions, batch_id=batch.id)
    async with database.sessions.begin() as session:
        records = list(
            (
                await session.execute(
                    select(CatalogueSourceRecord)
                    .where(CatalogueSourceRecord.batch_id == batch.id)
                    .order_by(CatalogueSourceRecord.source_record_key)
                )
            ).scalars()
        )
        rejected = await decide_catalogue_record(
            session,
            record_id=records[0].id,
            decision="rejected",
            operator_ref="reviewer/reject",
        )
        ignored = await decide_catalogue_record(
            session,
            record_id=records[1].id,
            decision="ignored",
            operator_ref="reviewer/ignore",
        )
        assert rejected.status == CatalogueRecordStatus.REJECTED
        assert ignored.status == CatalogueRecordStatus.IGNORED
        assert rejected.reviewed_candidate_sha256 == rejected.candidate_sha256

    next_batch = await _batch(database, source.id, "decisions:approved", "fixture-2")
    adapter = ChangedFixtureAdapter()
    await process_ingestion_batch(
        database.sessions,
        batch_id=next_batch.id,
        adapters={adapter.adapter_key: adapter},
    )
    async with database.sessions.begin() as session:
        record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.batch_id == next_batch.id,
                CatalogueSourceRecord.source_record_key.like("%issue:1"),
            )
        )
        assert record is not None
        await approve_catalogue_record(
            session,
            record_id=record.id,
            action="create",
            operator_ref="reviewer/apply",
        )
        apply_job = enqueue_catalogue_apply(
            session,
            record_id=record.id,
            candidate_hash=record.candidate_sha256,
            operator_ref="reviewer/apply",
            settings=settings,
        )
        assert apply_job.kind == "catalogue_apply_record"
        assert record.candidate_sha256.hex() in apply_job.idempotency_key
        record_id = record.id
    async with database.sessions.begin() as session:
        await mark_catalogue_job_terminal_failure(
            session, job_kind="catalogue_apply_record", resource_id=record_id
        )
        record = await session.get(CatalogueSourceRecord, record_id)
        assert record is not None
        assert record.status == CatalogueRecordStatus.NEEDS_REVIEW
        assert record.error_code == CATALOGUE_INTERNAL_FAILURE
        manufacturer_count = await session.scalar(
            select(func.count()).select_from(CatalogueManufacturer)
        )
        assert manufacturer_count == 0


@pytest.mark.integration
async def test_candidate_contents_changed_after_approval_cannot_apply(
    ingestion_context: tuple[Database, Settings],
) -> None:
    database, _settings = ingestion_context
    source = await _source(database, key="stale-candidate")
    batch = await _batch(database, source.id, "stale-candidate:first")
    await process_ingestion_batch(database.sessions, batch_id=batch.id)
    async with database.sessions.begin() as session:
        record = await session.scalar(
            select(CatalogueSourceRecord).where(
                CatalogueSourceRecord.batch_id == batch.id,
                CatalogueSourceRecord.source_record_key.like("%issue:1"),
            )
        )
        assert record is not None
        await approve_catalogue_record(
            session,
            record_id=record.id,
            action="create",
            operator_ref="reviewer/stale",
        )
        record_id, approved_hash = record.id, record.candidate_sha256
    async with database.sessions.begin() as session:
        record = await session.get(CatalogueSourceRecord, record_id)
        assert record is not None
        record.candidate_json = {**record.candidate_json, "name": "Changed after review"}

    with pytest.raises(CatalogueIngestionError) as stale:
        await apply_catalogue_record(
            database.sessions,
            record_id=record_id,
            expected_candidate_hash=approved_hash,
            operator_ref="reviewer/stale",
        )
    assert stale.value.code == CATALOGUE_APPLY_CONFLICT
    async with database.sessions() as session:
        record = await session.get(CatalogueSourceRecord, record_id)
        assert record is not None
        assert record.status == CatalogueRecordStatus.NEEDS_REVIEW
        assert record.proposed_action == CatalogueProposedAction.CONFLICT
