"""Read-only export of an exact Owner-reviewed new records closure, never a sync."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_records_append import (
    TABLE_ORDER,
    TECHNOPARK_ID,
    ExistingMakerBridge,
    RecordsAppendBundle,
    ReviewedRecordIdentity,
    _reviewed_sources,
    validate_records_assets,
)
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    APPEND_SOURCE_REVISIONS,
    AppendTargetRevision,
    SelectiveAppendError,
    _reflect,
    encode_value,
)

REFERENCE_FIELDS = {
    "catalogue_brands": ("id", "name", "normalized_name"),
    "catalogue_scales": ("id", "denominator", "display_name"),
}


async def export_records_append(
    session: AsyncSession,
    *,
    existing_maker: ExistingMakerBridge,
    bauer_id: UUID,
    series_ids: dict[str, UUID],
    record_scope: list[ReviewedRecordIdentity],
    new_brand_ids: set[UUID],
    new_scale_ids: set[UUID],
    expected_logo_sha256_by_target: dict[tuple[str, UUID], str],
    root_review_sha256: str,
    approved_record_scope_sha256: str,
    storage: Any,
    target_revision: AppendTargetRevision = "20261117_0080",
) -> tuple[RecordsAppendBundle, dict[str, bytes]]:
    if (
        await session.scalar(text("SHOW transaction_isolation"))
        not in {"repeatable read", "serializable"}
        or await session.scalar(text("SHOW transaction_read_only")) != "on"
    ):
        raise SelectiveAppendError("RECORDS_APPEND_EXPORT_CONSISTENT_READ_ONLY_REQUIRED")
    source_revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
    if source_revision not in APPEND_SOURCE_REVISIONS:
        raise SelectiveAppendError("RECORDS_APPEND_EXPORT_SOURCE_SCHEMA_CHANGED")
    metadata = await _reflect(session, [])
    rows: dict[str, list[dict[str, Any]]] = {}

    async def read(name: str, predicate: Any) -> list[dict[str, Any]]:
        table = metadata.tables[name]
        return [
            dict(row)
            for row in (
                await session.execute(select(table).where(predicate).order_by(table.c.id))
            ).mappings()
        ]

    maker = metadata.tables["catalogue_manufacturers"]
    current = (
        (await session.execute(select(maker).where(maker.c.id == TECHNOPARK_ID)))
        .mappings()
        .one_or_none()
    )
    if current is None or any(
        encode_value(current[key]) != value for key, value in existing_maker.source_values.items()
    ):
        raise SelectiveAppendError("RECORDS_APPEND_EXPORT_EXISTING_MAKER_CHANGED")
    rows[maker.name] = await read(maker.name, maker.c.id == bauer_id)
    series = metadata.tables["catalogue_series"]
    rows[series.name] = await read(series.name, series.c.id.in_(series_ids.values()))
    item_ids = {row.new_item_id for row in record_scope if row.disposition == "create"}
    items = metadata.tables["catalogue_items"]
    rows[items.name] = await read(items.name, items.c.id.in_(item_ids))
    # This boundary excludes all product media, even pending/failed/history rows.
    for name in (
        "catalogue_media",
        "catalogue_item_media_selections",
        "catalogue_item_media_decisions",
        "catalogue_media_item_publications",
        "catalogue_media_quick_publish_intents",
    ):
        table = metadata.tables[name]
        if await session.scalar(
            select(table.c.id).where(table.c.catalogue_item_id.in_(item_ids)).limit(1)
        ):
            raise SelectiveAppendError("RECORDS_APPEND_EXPORT_PRODUCT_MEDIA_FORBIDDEN")
    records = metadata.tables["catalogue_source_records"]
    rows[records.name] = await read(
        records.name, records.c.id.in_([r.record_id for r in record_scope])
    )
    sources = metadata.tables["catalogue_sources"]
    source_ids = {row.source_id for row in record_scope}
    rows[sources.name] = await read(sources.name, sources.c.id.in_(source_ids))
    batches = metadata.tables["catalogue_ingestion_batches"]
    batch_ids = {row["batch_id"] for row in rows[records.name]}
    rows[batches.name] = await read(batches.name, batches.c.id.in_(batch_ids))
    if any(row["status"] not in {"review_ready", "closed"} for row in rows[batches.name]):
        raise SelectiveAppendError("RECORDS_APPEND_EXPORT_SOURCE_BATCH_NOT_SETTLED")
    for name in ("catalogue_aliases", "catalogue_item_source_links", "catalogue_fact_assertions"):
        table = metadata.tables[name]
        rows[name] = await read(name, table.c.catalogue_item_id.in_(item_ids))
    references: list[dict[str, Any]] = []
    for name, field, new_ids in (
        ("catalogue_brands", "brand_id", new_brand_ids),
        ("catalogue_scales", "scale_id", new_scale_ids),
    ):
        table = metadata.tables[name]
        used_ids = {row[field] for row in rows[items.name] if row[field] is not None}
        if not new_ids <= used_ids:
            raise SelectiveAppendError("RECORDS_APPEND_EXPORT_UNUSED_NEW_REFERENCE")
        rows[name] = await read(name, table.c.id.in_(new_ids))
        for row in await read(name, table.c.id.in_(used_ids - new_ids)):
            references.append(
                {
                    "table": name,
                    "values": {key: encode_value(row[key]) for key in REFERENCE_FIELDS[name]},
                }
            )
    logos = metadata.tables["catalogue_logos"]
    rows[logos.name] = []
    for (kind, target), digest in sorted(
        expected_logo_sha256_by_target.items(), key=lambda p: (p[0][0], str(p[0][1]))
    ):
        exact = await read(
            logos.name,
            (logos.c.target_kind == kind)
            & (logos.c.target_key == str(target))
            & (logos.c.locale_scope == "default")
            & (logos.c.status == "active"),
        )
        if (
            len(exact) != 1
            or exact[0]["content_sha256"] is None
            or exact[0]["content_sha256"].hex() != digest
        ):
            raise SelectiveAppendError("RECORDS_APPEND_EXPORT_LOGO_REVIEW_CHANGED")
        rows[logos.name].extend(exact)
    objects, assets = [], {}
    for row in rows[logos.name]:
        row["quarantine_storage_key"] = f"catalogue-logos/imported/{row['id']}"
        for field in ("original_storage_key", "display_storage_key"):
            source_key = row[field]
            body = await storage.get(key=source_key)
            digest = hashlib.sha256(body).hexdigest()
            destination = f"catalogue-logos/{row['id']}/" + source_key.rsplit("/", 1)[-1]
            row[field] = destination
            path = f"objects/{digest}"
            assets[path] = body
            objects.append(
                {
                    "key": destination,
                    "source_key": source_key,
                    "sha256": digest,
                    "byte_size": len(body),
                    "asset_path": path,
                    "content_type": row["detected_media_type"]
                    if field == "original_storage_key"
                    else "image/webp",
                }
            )
    for name in TABLE_ORDER:
        rows.setdefault(name, [])
        for row in rows[name]:
            for field in ACTOR_FIELDS.get(name, ()):
                row[field] = None
            if row.get("operator_ref") is not None:
                row["operator_ref"] = "source-owner-redacted"
            if name == "catalogue_source_records":
                value = dict(row["review_metadata_json"])
                if value.get("operator_ref") is not None:
                    value["operator_ref"] = "source-owner-redacted"
                row["review_metadata_json"] = value
    bundle = RecordsAppendBundle.model_validate(
        {
            "schema_version": "technopark-bauer-records-append-v1",
            "source_revision": source_revision,
            "target_revision": target_revision,
            "root_review_sha256": root_review_sha256,
            "approved_record_scope_sha256": approved_record_scope_sha256,
            "existing_maker": existing_maker.model_dump(mode="json"),
            "bauer_id": str(bauer_id),
            "series_ids": {key: str(value) for key, value in series_ids.items()},
            "record_scope": [row.model_dump(mode="json") for row in record_scope],
            "references": references,
            "rows": {
                name: [{key: encode_value(value) for key, value in row.items()} for row in entries]
                for name, entries in rows.items()
            },
            "objects": objects,
        }
    )
    _reviewed_sources(bundle)
    validate_records_assets(bundle, assets)
    return bundle, assets
