"""Host-authorized internal CLI for Catalogue ingestion review and apply."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from datetime import date, datetime
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_ingestion import (
    CatalogueIngestionError,
    apply_catalogue_record,
    approve_catalogue_record,
    bootstrap_initial_catalogue_sources,
    bootstrap_saratov_catalogue_source,
    build_adapter_registry,
    bulk_approve_clean_creates,
    catalogue_batch_summary,
    clean_create_preview,
    create_catalogue_source,
    decide_catalogue_record,
    request_ingestion_batch,
)
from scale_model_collection.catalogue_jobs import enqueue_catalogue_ingestion
from scale_model_collection.catalogue_provenance import backfill_catalogue_provenance
from scale_model_collection.config import Settings, get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIngestionBatch,
    CatalogueRecordStatus,
    CatalogueSource,
    CatalogueSourceRecord,
)


def _default(value: object) -> str:
    if isinstance(value, UUID | datetime | date):
        return str(value)
    raise TypeError


def _emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True, default=_default))


def _source_json(row: CatalogueSource) -> dict[str, object]:
    return {
        "id": row.id,
        "source_key": row.source_key,
        "name": row.name,
        "source_type": row.source_type,
        "adapter_key": row.adapter_key,
        "base_url": row.base_url,
        "catalogue_manufacturer_id": row.catalogue_manufacturer_id,
        "locale": row.locale,
        "enabled": row.enabled,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _batch_json(row: CatalogueIngestionBatch) -> dict[str, object]:
    return {
        "id": row.id,
        "source_id": row.source_id,
        "request_key": row.request_key,
        "status": row.status,
        "parser_version": row.parser_version,
        "snapshot_sha256": row.snapshot_sha256.hex() if row.snapshot_sha256 else None,
        "record_set_sha256": row.record_set_sha256.hex() if row.record_set_sha256 else None,
        "snapshot_complete": row.snapshot_complete,
        "duplicate_of_batch_id": row.duplicate_of_batch_id,
        "counts": {
            "discovered": row.discovered_count,
            "invalid": row.invalid_count,
            "unchanged": row.unchanged_count,
            "review": row.review_count,
            "approved": row.approved_count,
            "applied": row.applied_count,
            "rejected": row.rejected_count,
            "ignored": row.ignored_count,
            "failed": row.failed_count,
        },
        "warnings": row.warning_summary_json,
        "error_code": row.error_code,
        "created_at": row.created_at,
        "completed_at": row.completed_at,
    }


def _record_json(row: CatalogueSourceRecord, *, detail: bool) -> dict[str, object]:
    value: dict[str, object] = {
        "id": row.id,
        "batch_id": row.batch_id,
        "source_id": row.source_id,
        "source_record_key": row.source_record_key,
        "identity_kind": row.identity_kind,
        "identity_stability": row.identity_stability,
        "external_key": row.external_key,
        "source_url": row.source_url,
        "status": row.status,
        "proposed_action": row.proposed_action,
        "target_catalogue_item_id": row.target_catalogue_item_id,
        "candidate_sha256": row.candidate_sha256.hex(),
        "reviewed_candidate_sha256": (
            row.reviewed_candidate_sha256.hex() if row.reviewed_candidate_sha256 else None
        ),
        "reviewed_at": row.reviewed_at,
        "applied_at": row.applied_at,
        "error_code": row.error_code,
        "created_at": row.created_at,
    }
    if detail:
        value.update(
            raw_payload=row.raw_payload_json,
            candidate=row.candidate_json,
            issues=row.issues_json,
            review_metadata=row.review_metadata_json,
            applied_change=row.applied_change_json,
        )
    return value


def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected UUID") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smc-catalogue")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("source-list")
    source_bootstrap = sub.add_parser("source-bootstrap")
    source_bootstrap.add_argument("--operator", required=True)
    saratov_source_bootstrap = sub.add_parser("saratov-source-bootstrap")
    saratov_source_bootstrap.add_argument("--operator", required=True)
    source_show = sub.add_parser("source-show")
    source_show.add_argument("source_id", type=_uuid)
    source_create = sub.add_parser("source-create")
    source_create.add_argument("--operator", required=True)
    source_create.add_argument("--source-key", required=True)
    source_create.add_argument("--name", required=True)
    source_create.add_argument(
        "--source-type",
        required=True,
        choices=["publication_list", "manufacturer_catalogue", "structured_file"],
    )
    source_create.add_argument("--adapter-key", required=True)
    source_create.add_argument("--base-url")
    source_create.add_argument("--locale")
    source_update = sub.add_parser("source-update")
    source_update.add_argument("source_id", type=_uuid)
    source_update.add_argument("--operator", required=True)
    source_update.add_argument("--name")
    source_update.add_argument("--base-url")
    source_update.add_argument("--locale")
    source_disable = sub.add_parser("source-disable")
    source_disable.add_argument("source_id", type=_uuid)
    source_disable.add_argument("--operator", required=True)

    request = sub.add_parser("ingestion-request")
    request.add_argument("source_id", type=_uuid)
    request.add_argument("--request-key", required=True)
    request.add_argument("--operator", required=True)

    batch_list = sub.add_parser("batch-list")
    batch_list.add_argument("--source-id", type=_uuid)
    batch_show = sub.add_parser("batch-show")
    batch_show.add_argument("batch_id", type=_uuid)
    batch_summary = sub.add_parser("batch-summary")
    batch_summary.add_argument("batch_id", type=_uuid)

    record_list = sub.add_parser("record-list")
    record_list.add_argument("--batch-id", type=_uuid)
    record_list.add_argument(
        "--status",
        choices=[status.value for status in CatalogueRecordStatus],
    )
    record_show = sub.add_parser("record-show")
    record_show.add_argument("record_id", type=_uuid)

    for name in ("approve-create", "reject", "ignore", "apply"):
        command = sub.add_parser(name)
        command.add_argument("record_id", type=_uuid)
        command.add_argument("--operator", required=True)
    approve_link = sub.add_parser("approve-link")
    approve_link.add_argument("record_id", type=_uuid)
    approve_link.add_argument("catalogue_item_id", type=_uuid)
    approve_link.add_argument("--operator", required=True)
    approve_update = sub.add_parser("approve-update")
    approve_update.add_argument("record_id", type=_uuid)
    approve_update.add_argument("--operator", required=True)
    approve_update.add_argument("--field", action="append", required=True)
    apply_approved = sub.add_parser("apply-approved")
    apply_approved.add_argument("batch_id", type=_uuid)
    apply_approved.add_argument("--operator", required=True)
    bulk_approve = sub.add_parser("bulk-approve-clean-creates")
    bulk_approve.add_argument("batch_id", type=_uuid)
    bulk_approve.add_argument("--operator", required=True)
    bulk_approve.add_argument("--yes", action="store_true")
    provenance_backfill = sub.add_parser("provenance-backfill")
    provenance_backfill.add_argument("--operator", required=True)
    provenance_backfill.add_argument("--yes", action="store_true")
    return parser


async def _require_source(
    session: AsyncSession, source_id: UUID, *, lock: bool = False
) -> CatalogueSource:
    statement = select(CatalogueSource).where(CatalogueSource.id == source_id)
    if lock:
        statement = statement.with_for_update()
    row = await session.scalar(statement)
    if row is None:
        raise CatalogueIngestionError("CATALOGUE_SOURCE_UNRECOGNIZED")
    return row


async def run_cli(argv: Sequence[str], *, settings: Settings | None = None) -> int:
    args = build_parser().parse_args(argv)
    resolved = settings or get_settings()
    database = Database(resolved.database_url.get_secret_value())
    try:
        if args.command == "source-bootstrap":
            async with database.sessions.begin() as session:
                bootstrap_results = await bootstrap_initial_catalogue_sources(
                    session, operator_ref=args.operator
                )
            _emit(bootstrap_results)
        elif args.command == "saratov-source-bootstrap":
            async with database.sessions.begin() as session:
                bootstrap_result = await bootstrap_saratov_catalogue_source(
                    session, operator_ref=args.operator
                )
            _emit(bootstrap_result)
        elif args.command == "source-list":
            async with database.sessions() as session:
                source_rows = list(
                    (
                        await session.execute(
                            select(CatalogueSource).order_by(
                                CatalogueSource.source_key, CatalogueSource.id
                            )
                        )
                    ).scalars()
                )
            _emit([_source_json(source_row) for source_row in source_rows])
        elif args.command == "source-show":
            async with database.sessions() as session:
                source_row = await _require_source(session, args.source_id)
            _emit(_source_json(source_row))
        elif args.command == "source-create":
            async with database.sessions.begin() as session:
                source_row = await create_catalogue_source(
                    session,
                    source_key=args.source_key,
                    name=args.name,
                    source_type=args.source_type,
                    adapter_key=args.adapter_key,
                    base_url=args.base_url,
                    locale=args.locale,
                )
                session.add(
                    AuditEvent(
                        action="catalogue.source_created",
                        resource_type="catalogue_source",
                        resource_id=source_row.id,
                        metadata_json={"operator_ref": args.operator},
                    )
                )
            _emit(_source_json(source_row))
        elif args.command in {"source-update", "source-disable"}:
            async with database.sessions.begin() as session:
                source_row = await _require_source(session, args.source_id, lock=True)
                if args.command == "source-disable":
                    source_row.enabled = False
                    action = "catalogue.source_disabled"
                else:
                    if args.name is not None:
                        source_row.name = args.name.strip()
                    if args.base_url is not None:
                        source_row.base_url = args.base_url or None
                    if args.locale is not None:
                        source_row.locale = args.locale or None
                    action = "catalogue.source_updated"
                session.add(
                    AuditEvent(
                        action=action,
                        resource_type="catalogue_source",
                        resource_id=source_row.id,
                        metadata_json={"operator_ref": args.operator},
                    )
                )
            _emit(_source_json(source_row))
        elif args.command == "ingestion-request":
            async with database.sessions.begin() as session:
                source = await _require_source(session, args.source_id)
                adapter = build_adapter_registry().get(source.adapter_key)
                if adapter is None:
                    raise CatalogueIngestionError("CATALOGUE_SOURCE_UNRECOGNIZED")
                batch, created = await request_ingestion_batch(
                    session,
                    source_id=source.id,
                    request_key=args.request_key,
                    parser_version=adapter.parser_version,
                    operator_ref=args.operator,
                )
                if created:
                    enqueue_catalogue_ingestion(session, batch_id=batch.id, settings=resolved)
            _emit(_batch_json(batch))
        elif args.command == "batch-list":
            async with database.sessions() as session:
                batch_statement = select(CatalogueIngestionBatch)
                if args.source_id is not None:
                    batch_statement = batch_statement.where(
                        CatalogueIngestionBatch.source_id == args.source_id
                    )
                batch_rows: list[CatalogueIngestionBatch] = list(
                    (
                        await session.execute(
                            batch_statement.order_by(
                                CatalogueIngestionBatch.created_at.desc(),
                                CatalogueIngestionBatch.id.desc(),
                            ).limit(200)
                        )
                    ).scalars()
                )
            _emit([_batch_json(batch_row) for batch_row in batch_rows])
        elif args.command == "batch-show":
            async with database.sessions() as session:
                batch_row = await session.get(CatalogueIngestionBatch, args.batch_id)
                if batch_row is None:
                    raise CatalogueIngestionError("CATALOGUE_RECORD_INVALID")
            _emit(_batch_json(batch_row))
        elif args.command == "batch-summary":
            async with database.sessions() as session:
                summary = await catalogue_batch_summary(session, batch_id=args.batch_id)
            _emit(summary)
        elif args.command == "record-list":
            async with database.sessions() as session:
                record_statement = select(CatalogueSourceRecord)
                if args.batch_id is not None:
                    record_statement = record_statement.where(
                        CatalogueSourceRecord.batch_id == args.batch_id
                    )
                if args.status is not None:
                    record_statement = record_statement.where(
                        CatalogueSourceRecord.status == args.status
                    )
                record_rows: list[CatalogueSourceRecord] = list(
                    (
                        await session.execute(
                            record_statement.order_by(
                                CatalogueSourceRecord.created_at.desc(),
                                CatalogueSourceRecord.id.desc(),
                            ).limit(500)
                        )
                    ).scalars()
                )
            _emit([_record_json(record_summary, detail=False) for record_summary in record_rows])
        elif args.command == "record-show":
            async with database.sessions() as session:
                record_detail = await session.get(CatalogueSourceRecord, args.record_id)
                if record_detail is None:
                    raise CatalogueIngestionError("CATALOGUE_RECORD_INVALID")
            _emit(_record_json(record_detail, detail=True))
        elif args.command in {"approve-create", "approve-link", "approve-update"}:
            review_action = cast(
                Literal["create", "link", "update"],
                args.command.removeprefix("approve-"),
            )
            async with database.sessions.begin() as session:
                record_row = await approve_catalogue_record(
                    session,
                    record_id=args.record_id,
                    action=review_action,
                    operator_ref=args.operator,
                    target_catalogue_item_id=getattr(args, "catalogue_item_id", None),
                    fields=getattr(args, "field", ()),
                )
            _emit(_record_json(record_row, detail=True))
        elif args.command in {"reject", "ignore"}:
            decision: Literal["rejected", "ignored"] = (
                "rejected" if args.command == "reject" else "ignored"
            )
            async with database.sessions.begin() as session:
                record_row = await decide_catalogue_record(
                    session,
                    record_id=args.record_id,
                    decision=decision,
                    operator_ref=args.operator,
                )
            _emit(_record_json(record_row, detail=True))
        elif args.command == "apply":
            async with database.sessions() as session:
                apply_record = await session.get(CatalogueSourceRecord, args.record_id)
                if apply_record is None:
                    raise CatalogueIngestionError("CATALOGUE_RECORD_INVALID")
                candidate_hash = apply_record.candidate_sha256
            result = await apply_catalogue_record(
                database.sessions,
                record_id=args.record_id,
                expected_candidate_hash=candidate_hash,
                operator_ref=args.operator,
            )
            _emit({"result": result})
        elif args.command == "apply-approved":
            async with database.sessions() as session:
                approved_rows = list(
                    (
                        await session.execute(
                            select(
                                CatalogueSourceRecord.id,
                                CatalogueSourceRecord.candidate_sha256,
                            )
                            .where(
                                CatalogueSourceRecord.batch_id == args.batch_id,
                                CatalogueSourceRecord.status == CatalogueRecordStatus.APPROVED,
                            )
                            .order_by(CatalogueSourceRecord.created_at, CatalogueSourceRecord.id)
                        )
                    ).all()
                )
            apply_results: list[dict[str, object]] = []
            for record_id, candidate_hash in approved_rows:
                try:
                    result = await apply_catalogue_record(
                        database.sessions,
                        record_id=record_id,
                        expected_candidate_hash=candidate_hash,
                        operator_ref=args.operator,
                    )
                    apply_results.append({"record_id": record_id, "result": result})
                except CatalogueIngestionError as exc:
                    apply_results.append({"record_id": record_id, "error_code": exc.code})
            _emit(apply_results)
        elif args.command == "bulk-approve-clean-creates":
            if args.yes:
                async with database.sessions.begin() as session:
                    bulk_result = await bulk_approve_clean_creates(
                        session,
                        batch_id=args.batch_id,
                        operator_ref=args.operator,
                    )
            else:
                async with database.sessions() as session:
                    bulk_result = await clean_create_preview(session, batch_id=args.batch_id)
            _emit(bulk_result)
        elif args.command == "provenance-backfill":
            if not args.yes:
                _emit(
                    {
                        "confirmation_required": True,
                        "operation": "deterministic Catalogue provenance backfill",
                    }
                )
            else:
                async with database.sessions.begin() as session:
                    backfill_result = await backfill_catalogue_provenance(session)
                    session.add(
                        AuditEvent(
                            action="catalogue.provenance_backfilled",
                            resource_type="catalogue_fact_assertion",
                            resource_id=None,
                            metadata_json={
                                "operator_ref": args.operator,
                                "inserted": backfill_result.inserted,
                                "total_assertions": backfill_result.total_assertions,
                            },
                        )
                    )
                _emit(backfill_result.__dict__)
        return 0
    finally:
        await database.dispose()


def main() -> None:
    try:
        raise SystemExit(asyncio.run(run_cli(tuple(__import__("sys").argv[1:]))))
    except CatalogueIngestionError as exc:
        _emit({"error_code": exc.code})
        raise SystemExit(2) from None
    except IntegrityError:
        _emit({"error_code": "CATALOGUE_RECORD_INVALID"})
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
