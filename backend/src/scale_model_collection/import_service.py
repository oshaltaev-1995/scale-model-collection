"""Durable Phase 6 import handlers and exactly-once atomic apply."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from scale_model_collection.config import Settings
from scale_model_collection.import_catalogue_matching import ImportCatalogueIndex
from scale_model_collection.models import (
    Acquisition,
    AuditEvent,
    CatalogueItem,
    CharacteristicDefinition,
    Collection,
    CollectionCategory,
    CollectionItem,
    CollectionItemTag,
    HoldingRole,
    ImportJob,
    ImportRow,
    ImportStatus,
    ItemCharacteristicValue,
    LifecycleStatus,
    PackagingRecord,
    Tag,
)
from scale_model_collection.personal_item_values import (
    MONEY_AMOUNT,
    HistoricalDate,
    validate_amount_currency,
    validate_packaging_details,
    validated_characteristic_value,
)
from scale_model_collection.storage import ObjectStorage
from scale_model_collection.tag_domain import TAG_ASSIGNMENT_MAX_COUNT, normalize_tag_name
from scale_model_collection.xlsx_import import (
    PreviewResult,
    PreviewRow,
    WorkbookRejected,
    build_preview,
    inspect_tabular_source,
)


def _catalogue_decisions(mapping: dict[str, object]) -> dict[int, dict[str, object]]:
    source = mapping.get("catalogue_decisions", [])
    if not isinstance(source, list):
        raise WorkbookRejected("IMPORT_MAPPING_INVALID")
    decisions: dict[int, dict[str, object]] = {}
    for decision in source:
        if not isinstance(decision, dict) or not isinstance(decision.get("source_row_number"), int):
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        decisions[int(decision["source_row_number"])] = decision
    return decisions


async def _catalogue_preview(
    session: AsyncSession,
    preview: PreviewResult,
    *,
    mapping: dict[str, object],
    source_sha256: bytes,
    sheet_name: str,
    header_row: int,
) -> PreviewResult:
    decisions = _catalogue_decisions(mapping)
    without_catalogue = mapping.get("catalogue_mode") == "unlinked"
    index = (
        None
        if without_catalogue
        and all(decision.get("action") != "link" for decision in decisions.values())
        else await ImportCatalogueIndex.load(session)
    )
    rows: list[PreviewRow] = []
    for source_row in preview.rows:
        decision = decisions.get(source_row.source_row_number, {"action": "auto"})
        action = decision.get("action", "auto")
        if action == "exclude":
            rows.append(
                replace(
                    source_row,
                    status="skipped",
                    normalized={
                        **source_row.normalized,
                        "catalogue_match": {"state": "excluded", "selection": "explicit"},
                    },
                    issues=[
                        *source_row.issues,
                        {"code": "USER_EXCLUDED_ROW", "blocking": False},
                    ],
                )
            )
            continue
        if source_row.status in {"skipped", "error"}:
            rows.append(source_row)
            continue
        if action == "unlinked" or (without_catalogue and action != "link"):
            rows.append(
                replace(
                    source_row,
                    normalized={
                        **source_row.normalized,
                        "catalogue_match": {"state": "unlinked", "selection": "explicit"},
                    },
                )
            )
            continue
        if index is None:
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        requested_id = source_row.normalized.get("catalogue_requested_id")
        if action == "link":
            requested_id = decision.get("catalogue_item_id")
        if requested_id is not None:
            try:
                selected = index.candidate(UUID(str(requested_id)))
            except ValueError:
                selected = None
            if selected is None:
                rows.append(
                    replace(
                        source_row,
                        status="error",
                        normalized={
                            **source_row.normalized,
                            "catalogue_match": {"state": "invalid"},
                        },
                        issues=[
                            *source_row.issues,
                            {"code": "CATALOGUE_ID_UNAVAILABLE", "blocking": True},
                        ],
                    )
                )
                continue
            rows.append(
                replace(
                    source_row,
                    normalized={
                        **source_row.normalized,
                        "catalogue_match": {
                            "state": "linked",
                            "selected": selected.projection(),
                            "selection": "explicit",
                        },
                    },
                )
            )
            continue
        candidates = index.matches(source_row.normalized)
        selected = index.auto_select(candidates)
        if selected is not None:
            rows.append(
                replace(
                    source_row,
                    normalized={
                        **source_row.normalized,
                        "catalogue_match": {
                            "state": "linked",
                            "selected": selected.projection(),
                            "selection": "automatic_strong",
                            "candidates": [candidate.projection() for candidate in candidates],
                        },
                    },
                )
            )
            continue
        if not candidates:
            rows.append(
                replace(
                    source_row,
                    normalized={
                        **source_row.normalized,
                        "catalogue_match": {"state": "unlinked", "selection": "automatic_none"},
                    },
                )
            )
            continue
        rows.append(
            replace(
                source_row,
                status="error",
                normalized={
                    **source_row.normalized,
                    "catalogue_match": {
                        "state": "review_required",
                        "candidates": [candidate.projection() for candidate in candidates],
                    },
                },
                issues=[
                    *source_row.issues,
                    {"code": "CATALOGUE_MATCH_REVIEW_REQUIRED", "blocking": True},
                ],
            )
        )
    counts = {
        state: sum(row.status == state for row in rows)
        for state in ("ready", "warning", "error", "skipped")
    }
    catalogue_states: list[object] = []
    for preview_row in rows:
        match = preview_row.normalized.get("catalogue_match")
        if isinstance(match, dict):
            catalogue_states.append(match.get("state"))
    summary: dict[str, object] = {
        **preview.summary,
        **counts,
        "catalogue_linked": catalogue_states.count("linked"),
        "catalogue_unlinked": catalogue_states.count("unlinked"),
        "catalogue_review_required": catalogue_states.count("review_required"),
        "excluded": catalogue_states.count("excluded"),
    }
    canonical = {
        "source_sha256": source_sha256.hex(),
        "sheet": sheet_name,
        "header_row": header_row,
        "mapping": mapping,
        "rows": [
            {
                "row": row.source_row_number,
                "status": row.status,
                "normalized": row.normalized,
                "issues": row.issues,
            }
            for row in rows
        ],
    }
    snapshot_hash = hashlib.sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).digest()
    summary["preview_hash"] = snapshot_hash.hex()
    return PreviewResult(rows=rows, summary=summary, snapshot_hash=snapshot_hash)


async def _database_now(session: AsyncSession) -> datetime:
    value = await session.scalar(select(func.clock_timestamp()))
    if not isinstance(value, datetime):
        raise RuntimeError("PostgreSQL did not return a timestamp")
    return value


def _date_values(value: object, prefix: str) -> dict[str, object | None]:
    if not isinstance(value, dict):
        return {}
    try:
        normalized = HistoricalDate.model_validate(value)
    except ValueError as exc:
        raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
    return {f"{prefix}_{field}": value for field, value in normalized.model_dump().items()}


def _money_fields(
    values: dict[str, object],
    *,
    amount_key: str,
) -> dict[str, Decimal | str | None]:
    value = values.get("price")
    currency = values.get("currency")
    try:
        amount = MONEY_AMOUNT.validate_python(value) if value is not None else None
        if currency is not None and not isinstance(currency, str):
            raise ValueError
        currency = validate_amount_currency(amount, currency)
    except ValueError as exc:
        raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
    return {amount_key: amount, "currency": currency}


async def _mark_failed(
    sessions: async_sessionmaker[AsyncSession], import_id: UUID, owner_user_id: UUID, code: str
) -> None:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is not None and row.applied_at is None:
            row.status = ImportStatus.FAILED
            row.error_code = code


async def _mark_preview_stale(
    sessions: async_sessionmaker[AsyncSession], import_id: UUID, owner_user_id: UUID, code: str
) -> None:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is not None and row.applied_at is None:
            row.status = ImportStatus.MAPPING_REQUIRED
            row.approved_snapshot_hash = None
            row.approved_at = None
            row.error_code = code


def _source_format(storage_key: str) -> str:
    if storage_key.endswith(".xlsx"):
        return "xlsx"
    if storage_key.endswith(".csv"):
        return "csv"
    if storage_key.endswith(".docx"):
        return "docx"
    raise WorkbookRejected("IMPORT_SOURCE_FORMAT_INVALID")


def _metadata_value(sheets: object, key: str, default: str | None = None) -> str | None:
    if not isinstance(sheets, list) or not sheets or not isinstance(sheets[0], dict):
        return default
    value = sheets[0].get(key)
    return str(value) if isinstance(value, str) else default


async def mark_import_terminal_failure(
    session: AsyncSession,
    *,
    import_id: UUID,
    owner_user_id: UUID,
    job_kind: str,
    mapping_revision: int | None = None,
    preview_hash: str | None = None,
) -> None:
    """Set a sanitized terminal state when durable import work exhausts retries."""

    codes = {
        "parse_import": "IMPORT_PARSE_WORKER_FAILED",
        "preview_import": "IMPORT_PREVIEW_WORKER_FAILED",
        "apply_import": "IMPORT_APPLY_WORKER_FAILED",
    }
    code = codes.get(job_kind)
    if code is None:
        return
    row = (
        await session.execute(
            select(ImportJob)
            .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    stage_matches = row is not None and {
        "parse_import": row.status == ImportStatus.PARSING,
        "preview_import": (
            row.status == ImportStatus.PREVIEWING
            and mapping_revision is not None
            and row.mapping_revision == mapping_revision
        ),
        "apply_import": (
            row.status == ImportStatus.APPLYING
            and preview_hash is not None
            and row.approved_snapshot_hash is not None
            and row.approved_snapshot_hash.hex() == preview_hash
        ),
    }.get(job_kind, False)
    if row is not None and row.applied_at is None and stage_matches:
        row.status = ImportStatus.FAILED
        row.error_code = code


async def parse_import(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    import_id: UUID,
    owner_user_id: UUID,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "import-missing"
        if row.status in {
            ImportStatus.MAPPING_REQUIRED,
            ImportStatus.PREVIEWING,
            ImportStatus.READY_TO_APPLY,
            ImportStatus.APPLYING,
            ImportStatus.COMPLETED,
        }:
            return "import-already-parsed"
        if row.status in {ImportStatus.FAILED, ImportStatus.EXPIRED}:
            return "import-settled"
        row.status = ImportStatus.PARSING
        storage_key = row.source_storage_key
        source_format = _source_format(storage_key)
        delimiter_mode = _metadata_value(row.sheet_metadata_json, "delimiter_mode", "auto")
    try:
        with TemporaryDirectory(prefix="smc-import-") as directory:
            path = Path(directory) / f"source.{source_format}"
            await storage.download_to_path(key=storage_key, path=path)
            inspected = await asyncio.to_thread(
                inspect_tabular_source,
                path,
                settings,
                source_format=source_format,
                delimiter_mode=delimiter_mode or "auto",
            )
    except WorkbookRejected as exc:
        await _mark_failed(sessions, import_id, owner_user_id, exc.code)
        return f"rejected:{exc.code}"
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "import-missing"
        if row.source_byte_size is not None and row.source_byte_size != inspected.byte_size:
            row.status = ImportStatus.FAILED
            row.error_code = "IMPORT_SOURCE_CHANGED"
            return "rejected:IMPORT_SOURCE_CHANGED"
        row.source_sha256 = inspected.source_sha256
        row.source_byte_size = inspected.byte_size
        row.sheet_metadata_json = inspected.sheets
        prior_same_source = bool(
            await session.scalar(
                select(ImportJob.id).where(
                    ImportJob.id != import_id,
                    ImportJob.owner_user_id == owner_user_id,
                    ImportJob.target_collection_id == row.target_collection_id,
                    ImportJob.source_sha256 == inspected.source_sha256,
                    ImportJob.applied_at.is_not(None),
                    ImportJob.status == ImportStatus.COMPLETED,
                )
            )
        )
        row.result_summary_json = {
            "embedded_media_ignored": inspected.embedded_media_count,
            "same_source_duplicate": prior_same_source,
            "source_retained": True,
        }
        row.error_code = None
        row.status = ImportStatus.MAPPING_REQUIRED
    return "import-parsed"


async def preview_import(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    settings: Settings,
    *,
    import_id: UUID,
    owner_user_id: UUID,
    mapping_revision: int,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None:
            return "import-missing"
        if row.mapping_revision != mapping_revision:
            return "stale-preview"
        if row.status == ImportStatus.READY_TO_APPLY and row.result_summary_json.get(
            "preview_hash"
        ):
            return "preview-ready"
        if row.status in {ImportStatus.COMPLETED, ImportStatus.APPLYING}:
            return "import-settled"
        if row.mapping_json is None or row.selected_sheet is None or row.header_row is None:
            row.status = ImportStatus.FAILED
            row.error_code = "IMPORT_MAPPING_INVALID"
            return "rejected:IMPORT_MAPPING_INVALID"
        row.status = ImportStatus.PREVIEWING
        mapping = row.mapping_json
        sheet_name = row.selected_sheet
        header_row = row.header_row
        expected_hash = row.source_sha256
        storage_key = row.source_storage_key
        source_format = _source_format(storage_key)
        delimiter_mode = str(mapping.get("csv_delimiter") or "auto")
        columns = mapping.get("columns")
        uses_tags = isinstance(columns, list) and any(
            isinstance(column, dict) and column.get("target") == "tags" for column in columns
        )
        tag_catalog = (
            {
                tag.normalized_name: {"tag_id": str(tag.id), "display_name": tag.name}
                for tag in (
                    (await session.execute(select(Tag).where(Tag.owner_user_id == owner_user_id)))
                    .scalars()
                    .all()
                )
            }
            if uses_tags
            else {}
        )
    try:
        with TemporaryDirectory(prefix="smc-import-") as directory:
            path = Path(directory) / f"source.{source_format}"
            await storage.download_to_path(key=storage_key, path=path)
            inspected = await asyncio.to_thread(
                inspect_tabular_source,
                path,
                settings,
                source_format=source_format,
                delimiter_mode=delimiter_mode,
            )
            if expected_hash is None or inspected.source_sha256 != expected_hash:
                raise WorkbookRejected("IMPORT_SOURCE_CHANGED")
            preview: PreviewResult = await asyncio.to_thread(
                build_preview,
                path,
                sheet_name=sheet_name,
                header_row=header_row,
                mapping=mapping,
                inspected=inspected,
                settings=settings,
                tag_catalog=tag_catalog,
            )
    except WorkbookRejected as exc:
        await _mark_failed(sessions, import_id, owner_user_id, exc.code)
        return f"rejected:{exc.code}"
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or row.mapping_revision != mapping_revision:
            return "stale-preview"
        preview = await _catalogue_preview(
            session,
            preview,
            mapping=mapping,
            source_sha256=inspected.source_sha256,
            sheet_name=sheet_name,
            header_row=header_row,
        )
        await session.execute(
            delete(ImportRow).where(
                ImportRow.import_job_id == import_id,
                ImportRow.owner_user_id == owner_user_id,
            )
        )
        session.add_all(
            [
                ImportRow(
                    import_job_id=import_id,
                    owner_user_id=owner_user_id,
                    mapping_revision=mapping_revision,
                    source_row_number=preview_row.source_row_number,
                    status=preview_row.status,
                    source_json=preview_row.source,
                    normalized_json=preview_row.normalized,
                    issues_json=preview_row.issues,
                )
                for preview_row in preview.rows
            ]
        )
        same_source_duplicate = bool(row.result_summary_json.get("same_source_duplicate"))
        row.result_summary_json = {
            **preview.summary,
            "same_source_duplicate": same_source_duplicate,
            "source_retained": True,
        }
        row.approved_snapshot_hash = None
        row.approved_at = None
        row.error_code = None
        row.status = (
            ImportStatus.READY_TO_APPLY
            if int(str(preview.summary["error"])) == 0
            else ImportStatus.MAPPING_REQUIRED
        )
    return "preview-created"


async def _resolve_categories(
    session: AsyncSession, row: ImportJob, import_rows: list[ImportRow]
) -> tuple[dict[str, UUID], int]:
    existing = list(
        (
            await session.execute(
                select(CollectionCategory).where(
                    CollectionCategory.collection_id == row.target_collection_id,
                    CollectionCategory.owner_user_id == row.owner_user_id,
                )
            )
        )
        .scalars()
        .all()
    )
    by_name = {category.name.casefold(): category for category in existing}
    resolved: dict[str, UUID] = {}
    created = 0
    created_names: set[str] = set()
    for import_row in import_rows:
        if import_row.status == "skipped":
            continue
        category = import_row.normalized_json.get("category")
        if not isinstance(category, dict):
            continue
        if category_id := category.get("category_id"):
            match = next(
                (item for item in existing if str(item.id) == str(category_id) and item.is_active),
                None,
            )
            if match is None:
                raise WorkbookRejected("IMPORT_CATEGORY_INVALID")
            resolved[json_key(category)] = match.id
        elif new_name := category.get("new_name"):
            cleaned = str(new_name).strip()
            name_key = cleaned.casefold()
            match = by_name.get(name_key)
            if match is not None and name_key not in created_names:
                raise WorkbookRejected("IMPORT_CATEGORY_INVALID")
            if match is None:
                match = CollectionCategory(
                    collection_id=row.target_collection_id,
                    owner_user_id=row.owner_user_id,
                    name=cleaned,
                    sort_order=len(existing),
                    is_active=True,
                )
                session.add(match)
                await session.flush()
                existing.append(match)
                by_name[name_key] = match
                created_names.add(name_key)
                created += 1
            resolved[json_key(category)] = match.id
    return resolved, created


def json_key(value: dict[str, object]) -> str:
    return "|".join(f"{key}={value[key]}" for key in sorted(value))


async def _resolve_characteristics(
    session: AsyncSession, row: ImportJob, import_rows: list[ImportRow]
) -> tuple[dict[str, CharacteristicDefinition], int]:
    definitions = list(
        (
            await session.execute(
                select(CharacteristicDefinition).where(
                    CharacteristicDefinition.collection_id == row.target_collection_id,
                    CharacteristicDefinition.owner_user_id == row.owner_user_id,
                )
            )
        )
        .scalars()
        .all()
    )
    resolved: dict[str, CharacteristicDefinition] = {
        f"custom:{definition.id}": definition for definition in definitions if definition.is_active
    }
    mapping = row.mapping_json or {}
    declared = mapping.get("new_characteristics", [])
    if not isinstance(declared, list):
        raise WorkbookRejected("IMPORT_MAPPING_INVALID")
    used_targets: set[str] = set()
    for import_row in import_rows:
        custom = import_row.normalized_json.get("custom")
        if isinstance(custom, dict):
            used_targets.update(str(target) for target in custom)
    by_name = {definition.name.casefold(): definition for definition in definitions}
    created = 0
    for declaration in declared:
        if not isinstance(declaration, dict):
            raise WorkbookRejected("IMPORT_MAPPING_INVALID")
        key = declaration.get("key")
        name = declaration.get("name")
        value_type = declaration.get("value_type")
        options = declaration.get("options")
        target = f"custom-new:{key}"
        if (
            not isinstance(key, str)
            or not isinstance(name, str)
            or value_type not in {"text", "number", "boolean", "date", "select", "multi_select"}
            or (value_type in {"select", "multi_select"} and not isinstance(options, list))
            or (value_type not in {"select", "multi_select"} and options is not None)
        ):
            raise WorkbookRejected("IMPORT_CUSTOM_DEFINITION_INVALID")
        definition = by_name.get(name.strip().casefold())
        if definition is not None:
            raise WorkbookRejected("IMPORT_CUSTOM_DEFINITION_INVALID")
        definition = CharacteristicDefinition(
            collection_id=row.target_collection_id,
            owner_user_id=row.owner_user_id,
            name=name.strip()[:100],
            value_type=str(value_type),
            options_json=options if isinstance(options, list) else None,
            sort_order=len(definitions),
            is_active=True,
        )
        session.add(definition)
        await session.flush()
        definitions.append(definition)
        by_name[definition.name.casefold()] = definition
        created += 1
        resolved[target] = definition
    unknown = used_targets - resolved.keys()
    if unknown:
        raise WorkbookRejected("IMPORT_CUSTOM_DEFINITION_INVALID")
    return resolved, created


def _tag_plans(import_rows: list[ImportRow]) -> dict[str, dict[str, str]]:
    plans: dict[str, dict[str, str]] = {}
    for import_row in import_rows:
        if import_row.status == "skipped":
            continue
        tags = import_row.normalized_json.get("tags")
        if tags is None:
            continue
        if not isinstance(tags, list) or len(tags) > TAG_ASSIGNMENT_MAX_COUNT:
            raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
        row_names: set[str] = set()
        for decision in tags:
            if not isinstance(decision, dict):
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            state = decision.get("state")
            display_name = decision.get("display_name")
            normalized_name = decision.get("normalized_name")
            tag_id = decision.get("tag_id")
            if (
                state not in {"existing", "planned_new"}
                or not isinstance(display_name, str)
                or not isinstance(normalized_name, str)
                or normalized_name in row_names
            ):
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            try:
                _, checked_identity = normalize_tag_name(display_name)
            except ValueError as exc:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
            if checked_identity != normalized_name:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            if state == "existing":
                try:
                    UUID(str(tag_id))
                except (TypeError, ValueError) as exc:
                    raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
            elif tag_id is not None:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            row_names.add(normalized_name)
            plan = {
                "state": str(state),
                "display_name": display_name,
                "normalized_name": normalized_name,
                **({"tag_id": str(tag_id)} if state == "existing" else {}),
            }
            previous = plans.setdefault(normalized_name, plan)
            if previous != plan:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
    return plans


async def _resolve_tags(
    session: AsyncSession, row: ImportJob, import_rows: list[ImportRow]
) -> tuple[dict[str, UUID], int, int]:
    plans = _tag_plans(import_rows)
    resolved: dict[str, UUID] = {}
    created = 0
    reused = 0
    existing_plans = [plan for plan in plans.values() if plan["state"] == "existing"]
    existing_ids = {UUID(plan["tag_id"]) for plan in existing_plans}
    locked_existing = {
        tag.id: tag
        for tag in (
            (
                await session.execute(
                    select(Tag)
                    .where(Tag.owner_user_id == row.owner_user_id, Tag.id.in_(existing_ids))
                    .with_for_update()
                )
            )
            .scalars()
            .all()
        )
    }
    for plan in existing_plans:
        tag_id = UUID(plan["tag_id"])
        tag = locked_existing.get(tag_id)
        if tag is None or tag.normalized_name != plan["normalized_name"]:
            raise WorkbookRejected("IMPORT_TAG_PREVIEW_STALE")
        resolved[plan["normalized_name"]] = tag.id
        reused += 1

    for normalized_name, plan in plans.items():
        if plan["state"] == "existing":
            continue
        tag = (
            await session.execute(
                select(Tag)
                .where(
                    Tag.owner_user_id == row.owner_user_id,
                    Tag.normalized_name == normalized_name,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if tag is not None:
            resolved[normalized_name] = tag.id
            reused += 1
            continue
        tag_id = uuid4()
        inserted_id = await session.scalar(
            postgresql_insert(Tag)
            .values(
                id=tag_id,
                owner_user_id=row.owner_user_id,
                name=plan["display_name"],
                normalized_name=normalized_name,
            )
            .on_conflict_do_nothing(index_elements=[Tag.owner_user_id, Tag.normalized_name])
            .returning(Tag.id)
        )
        if inserted_id is not None:
            resolved[normalized_name] = inserted_id
            created += 1
            continue
        concurrent = (
            await session.execute(
                select(Tag)
                .where(
                    Tag.owner_user_id == row.owner_user_id,
                    Tag.normalized_name == normalized_name,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if concurrent is None:
            raise WorkbookRejected("IMPORT_TAG_CONFLICT")
        resolved[normalized_name] = concurrent.id
        reused += 1
    return resolved, created, reused


async def apply_import_snapshot(
    session: AsyncSession,
    *,
    import_id: UUID,
    owner_user_id: UUID,
    expected_snapshot_hash: bytes,
    fail_after_rows: int | None = None,
) -> int:
    """Apply one frozen preview in one transaction; safe to retry after commit ambiguity."""

    row = (
        await session.execute(
            select(ImportJob)
            .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise WorkbookRejected("IMPORT_NOT_FOUND")
    if row.applied_at is not None:
        return int(str(row.result_summary_json.get("applied", 0)))
    if (
        row.status != ImportStatus.APPLYING
        or row.approved_at is None
        or row.approved_snapshot_hash != expected_snapshot_hash
        or row.result_summary_json.get("preview_hash") != expected_snapshot_hash.hex()
    ):
        raise WorkbookRejected("IMPORT_APPROVED_SNAPSHOT_MISMATCH")
    collection_exists = await session.scalar(
        select(Collection.id)
        .where(
            Collection.id == row.target_collection_id,
            Collection.owner_user_id == owner_user_id,
            Collection.archived_at.is_(None),
        )
        .with_for_update()
    )
    if collection_exists is None:
        raise WorkbookRejected("IMPORT_TARGET_COLLECTION_INVALID")
    import_rows = list(
        (
            await session.execute(
                select(ImportRow)
                .where(
                    ImportRow.import_job_id == import_id,
                    ImportRow.owner_user_id == owner_user_id,
                    ImportRow.mapping_revision == row.mapping_revision,
                )
                .order_by(ImportRow.source_row_number)
            )
        )
        .scalars()
        .all()
    )
    if any(import_row.status == "error" for import_row in import_rows):
        raise WorkbookRejected("IMPORT_BLOCKING_ROWS")
    catalogue_ids: set[UUID] = set()
    catalogue_contract = "catalogue_decisions" in (row.mapping_json or {})
    for import_row in import_rows:
        if import_row.status == "skipped":
            continue
        match = import_row.normalized_json.get("catalogue_match")
        if not isinstance(match, dict):
            if catalogue_contract:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            continue
        if match.get("state") not in {"linked", "unlinked"}:
            raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
        if match.get("state") == "linked":
            selected = match.get("selected")
            if not isinstance(selected, dict) or not isinstance(selected.get("id"), str):
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
            try:
                catalogue_ids.add(UUID(selected["id"]))
            except ValueError as exc:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
    if catalogue_ids:
        available_ids = set(
            (
                await session.execute(
                    select(CatalogueItem.id).where(
                        CatalogueItem.id.in_(catalogue_ids),
                        CatalogueItem.editorial_state == "published",
                        CatalogueItem.merged_into_id.is_(None),
                    )
                )
            ).scalars()
        )
        if available_ids != catalogue_ids:
            raise WorkbookRejected("IMPORT_CATALOGUE_PREVIEW_STALE")
    category_ids, categories_created = await _resolve_categories(session, row, import_rows)
    definitions, characteristics_created = await _resolve_characteristics(session, row, import_rows)
    tag_ids, tags_created, tags_reused = await _resolve_tags(session, row, import_rows)
    applied = 0
    created_item_ids: list[str] = []
    tag_assignments_created = 0
    for import_row in import_rows:
        if import_row.status == "skipped":
            continue
        normalized = import_row.normalized_json
        item_values = normalized.get("item")
        if not isinstance(item_values, dict) or not item_values.get("name"):
            raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
        production = item_values.get("production_date")
        values = {key: value for key, value in item_values.items() if key != "production_date"}
        item = CollectionItem(
            id=uuid4(),
            owner_user_id=owner_user_id,
            collection_id=row.target_collection_id,
            lifecycle_status=LifecycleStatus.OWNED,
            holding_role=values.pop("holding_role", HoldingRole.COLLECTION),
            **values,
            **_date_values(production, "production"),
        )
        catalogue_match = normalized.get("catalogue_match")
        if isinstance(catalogue_match, dict) and catalogue_match.get("state") == "linked":
            selected = catalogue_match.get("selected")
            if isinstance(selected, dict) and isinstance(selected.get("id"), str):
                item.catalogue_item_id = UUID(selected["id"])
        category = normalized.get("category")
        if isinstance(category, dict):
            item.category_id = category_ids[json_key(category)]
        session.add(item)
        # Child rows use explicit IDs rather than ORM relationships, so flush the parent first.
        # This remains inside the one approved transaction and preserves full rollback behavior.
        await session.flush()
        acquisition = normalized.get("acquisition")
        if isinstance(acquisition, dict) and acquisition:
            session.add(
                Acquisition(
                    collection_item_id=item.id,
                    owner_user_id=owner_user_id,
                    acquisition_type=str(acquisition.get("type", "purchase")),
                    seller_name=acquisition.get("seller_name"),
                    source=acquisition.get("source"),
                    **_money_fields(acquisition, amount_key="price"),
                    notes=acquisition.get("notes"),
                    **_date_values(acquisition.get("date"), "date"),
                )
            )
        packaging = normalized.get("packaging")
        if isinstance(packaging, dict) and packaging:
            kind = str(packaging.get("kind", "unknown"))
            condition = str(packaging.get("condition", "unknown"))
            try:
                validate_packaging_details(str(packaging["status"]), kind, condition)
            except ValueError as exc:
                raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
            session.add(
                PackagingRecord(
                    collection_item_id=item.id,
                    owner_user_id=owner_user_id,
                    presence=str(packaging["status"]),
                    kind=kind,
                    condition=condition,
                    description=packaging.get("description"),
                    seller_name=packaging.get("seller_name"),
                    source=packaging.get("source"),
                    **_money_fields(packaging, amount_key="acquisition_price"),
                    notes=packaging.get("notes"),
                    **_date_values(packaging.get("date"), "acquired"),
                )
            )
        custom = normalized.get("custom")
        if isinstance(custom, dict):
            for target, value in custom.items():
                definition = definitions[target]
                try:
                    value = validated_characteristic_value(
                        definition.value_type, value, definition.options_json
                    )
                except ValueError as exc:
                    raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID") from exc
                session.add(
                    ItemCharacteristicValue(
                        collection_item_id=item.id,
                        definition_id=definition.id,
                        collection_id=row.target_collection_id,
                        owner_user_id=owner_user_id,
                        value_json=value,
                    )
                )
        tags = normalized.get("tags")
        if isinstance(tags, list):
            for decision in tags:
                if not isinstance(decision, dict) or not isinstance(
                    decision.get("normalized_name"), str
                ):
                    raise WorkbookRejected("IMPORT_SNAPSHOT_INVALID")
                session.add(
                    CollectionItemTag(
                        collection_item_id=item.id,
                        tag_id=tag_ids[decision["normalized_name"]],
                        owner_user_id=owner_user_id,
                    )
                )
                tag_assignments_created += 1
        applied += 1
        created_item_ids.append(str(item.id))
        if fail_after_rows is not None and applied >= fail_after_rows:
            raise RuntimeError("forced import apply failure")
    row.applied_at = await _database_now(session)
    row.status = ImportStatus.COMPLETED
    mapping_columns = (row.mapping_json or {}).get("columns", [])
    ignored_columns = (
        sum(
            isinstance(column, dict) and column.get("target") == "ignore"
            for column in mapping_columns
        )
        if isinstance(mapping_columns, list)
        else 0
    )
    row.result_summary_json = {
        **row.result_summary_json,
        "applied": applied,
        "categories_created": categories_created,
        "characteristics_created": characteristics_created,
        "tags_created": tags_created,
        "tags_reused": tags_reused,
        "tag_assignments_created": tag_assignments_created,
        "ignored_columns": ignored_columns,
        "created_item_ids": created_item_ids,
        "excluded": sum(
            import_row.status == "skipped"
            and isinstance(match := import_row.normalized_json.get("catalogue_match"), dict)
            and match.get("state") == "excluded"
            for import_row in import_rows
        ),
        "skipped": sum(import_row.status == "skipped" for import_row in import_rows),
    }
    session.add(
        AuditEvent(
            actor_user_id=owner_user_id,
            target_user_id=owner_user_id,
            action="import.applied",
            resource_type="import_job",
            resource_id=row.id,
            request_id=None,
        )
    )
    row.error_code = None
    return applied


async def apply_import(
    sessions: async_sessionmaker[AsyncSession],
    *,
    import_id: UUID,
    owner_user_id: UUID,
    expected_snapshot_hash: bytes,
) -> str:
    try:
        async with sessions.begin() as session:
            applied = await apply_import_snapshot(
                session,
                import_id=import_id,
                owner_user_id=owner_user_id,
                expected_snapshot_hash=expected_snapshot_hash,
            )
    except WorkbookRejected as exc:
        if exc.code == "IMPORT_TAG_PREVIEW_STALE":
            await _mark_preview_stale(sessions, import_id, owner_user_id, exc.code)
        else:
            await _mark_failed(sessions, import_id, owner_user_id, exc.code)
        return f"rejected:{exc.code}"
    return f"import-applied:{applied}"


async def expire_import(
    sessions: async_sessionmaker[AsyncSession],
    storage: ObjectStorage,
    *,
    import_id: UUID,
    owner_user_id: UUID,
    expected_expiry: datetime,
) -> str:
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or row.source_expires_at != expected_expiry:
            return "stale-import-expiry"
        if row.status == ImportStatus.APPLYING:
            raise OSError("import apply is still active")
        now = await _database_now(session)
        if row.source_expires_at > now:
            raise OSError("import retention is not due")
        storage_key = row.source_storage_key
    await storage.delete(key=storage_key)
    async with sessions.begin() as session:
        row = (
            await session.execute(
                select(ImportJob)
                .where(ImportJob.id == import_id, ImportJob.owner_user_id == owner_user_id)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or row.source_expires_at != expected_expiry:
            return "stale-import-expiry"
        await session.execute(
            delete(ImportRow).where(
                ImportRow.import_job_id == import_id,
                ImportRow.owner_user_id == owner_user_id,
            )
        )
        row.result_summary_json = {**row.result_summary_json, "source_retained": False}
        if row.status not in {ImportStatus.COMPLETED, ImportStatus.FAILED}:
            row.status = ImportStatus.EXPIRED
    return "import-source-expired"
