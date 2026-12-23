"""Read-only export of an explicit, reviewed new AVD closure and its exact bytes."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.catalogue_media_review import public_rows_from_cohort_publications
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    APPEND_SOURCE_REVISIONS,
    TABLE_ORDER,
    AppendTargetRevision,
    SelectiveAppendBundle,
    SelectiveAppendError,
    _reflect,
    _validate_assets,
    _validate_fingerprints,
    encode_value,
)

# Source database restoration timestamps do not identify a reference. These
# exact semantic values and UUIDs must match; target history stays untouched.
REFERENCE_FIELDS = {
    "catalogue_brands": ("id", "name", "normalized_name"),
    "catalogue_scales": ("id", "denominator", "display_name"),
}


async def export_avd_bundle(
    session: AsyncSession,
    *,
    manufacturer_id: UUID,
    sku_to_item_id: dict[str, UUID],
    unpublished_source_skus: set[str],
    root_review_sha256: str,
    expected_media_sha256_by_item: dict[UUID, str],
    expected_logo_sha256: str,
    storage: Any,
    target_revision: AppendTargetRevision = "20261117_0080",
) -> tuple[SelectiveAppendBundle, dict[str, bytes]]:
    """Export only the caller's frozen exact identities; never discover or create scope."""
    if await session.scalar(text("SHOW transaction_isolation")) not in {
        "repeatable read",
        "serializable",
    }:
        raise SelectiveAppendError("APPEND_EXPORT_CONSISTENT_SNAPSHOT_REQUIRED")
    if await session.scalar(text("SHOW transaction_read_only")) != "on":
        raise SelectiveAppendError("APPEND_EXPORT_READ_ONLY_TRANSACTION_REQUIRED")
    source_revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
    if source_revision not in APPEND_SOURCE_REVISIONS:
        raise SelectiveAppendError("APPEND_EXPORT_SOURCE_SCHEMA_CHANGED")
    metadata = await _reflect(session, list(TABLE_ORDER))
    ids = list(sku_to_item_id.values())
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
    rows[maker.name] = await read(maker.name, maker.c.id == manufacturer_id)
    items = metadata.tables["catalogue_items"]
    rows[items.name] = await read(items.name, items.c.manufacturer_id == manufacturer_id)
    if {r["id"] for r in rows[items.name]} != set(ids):
        raise SelectiveAppendError("APPEND_EXPORT_CANONICAL_SCOPE_CHANGED")
    records = metadata.tables["catalogue_source_records"]
    applied = await read(records.name, records.c.target_catalogue_item_id.in_(ids))
    source_ids = {row["source_id"] for row in applied}
    if len(source_ids) != 1:
        raise SelectiveAppendError("APPEND_EXPORT_ONE_REVIEWED_SOURCE_REQUIRED")
    rows[records.name] = await read(records.name, records.c.source_id.in_(source_ids))
    if any(
        row["target_catalogue_item_id"] not in set(ids)
        and row["external_key"] not in unpublished_source_skus
        for row in rows[records.name]
    ):
        raise SelectiveAppendError("APPEND_EXPORT_SOURCE_SCOPE_CHANGED")
    source = metadata.tables["catalogue_sources"]
    rows[source.name] = await read(source.name, source.c.id.in_(source_ids))
    if any(not row["enabled"] for row in rows[source.name]):
        raise SelectiveAppendError("APPEND_EXPORT_SOURCE_DISABLED")
    batches = metadata.tables["catalogue_ingestion_batches"]
    rows[batches.name] = await read(batches.name, batches.c.source_id.in_(source_ids))
    for name in ("catalogue_aliases", "catalogue_item_source_links", "catalogue_fact_assertions"):
        table = metadata.tables[name]
        rows[name] = await read(name, table.c.catalogue_item_id.in_(ids))

    public = await public_rows_from_cohort_publications(session, ids, derivative_kind="detail")
    if set(public) != set(expected_media_sha256_by_item) or any(
        media.content_sha256 is None
        or media.content_sha256.hex() != expected_media_sha256_by_item[item]
        for item, (media, _derivative) in public.items()
    ):
        raise SelectiveAppendError("APPEND_EXPORT_REVIEWED_MEDIA_SCOPE_CHANGED")
    media_ids = {media.id for media, _derivative in public.values()}
    media = metadata.tables["catalogue_media"]
    rows[media.name] = await read(media.name, media.c.id.in_(media_ids))
    for name in (
        "catalogue_media_derivatives",
        "catalogue_item_media_selections",
        "catalogue_item_media_decisions",
    ):
        table = metadata.tables[name]
        predicate: ColumnElement[bool] = table.c.catalogue_media_id.in_(media_ids)
        if "superseded_at" in table.c:
            predicate &= table.c.superseded_at.is_(None)
        rows[name] = await read(name, predicate)
    publications = metadata.tables["catalogue_media_item_publications"]
    published = await read(publications.name, publications.c.catalogue_media_id.in_(media_ids))
    # Only the current per-item event participates. No older grant is revived.
    latest: dict[UUID, dict[str, Any]] = {}
    for row in published:
        item = row["catalogue_item_id"]
        if item not in latest or row["event_number"] > latest[item]["event_number"]:
            latest[item] = row
    rows[publications.name] = list(latest.values())
    logos = metadata.tables["catalogue_logos"]
    rows[logos.name] = await read(
        logos.name,
        (logos.c.target_kind == "manufacturer")
        & (logos.c.target_key == str(manufacturer_id))
        & (logos.c.status == "active"),
    )
    if len(rows[logos.name]) != 1 or rows[logos.name][0]["locale_scope"] != "default":
        raise SelectiveAppendError("APPEND_EXPORT_ONE_DEFAULT_LOGO_REQUIRED")
    if (
        rows[logos.name][0]["content_sha256"] is None
        or rows[logos.name][0]["content_sha256"].hex() != expected_logo_sha256
    ):
        raise SelectiveAppendError("APPEND_EXPORT_REVIEWED_LOGO_CHANGED")

    references = []
    for table_name, field in (("catalogue_brands", "brand_id"), ("catalogue_scales", "scale_id")):
        table = metadata.tables[table_name]
        reference_ids = {row[field] for row in rows[items.name] if row[field] is not None}
        references += [
            {
                "table": table_name,
                "values": {key: encode_value(row[key]) for key in REFERENCE_FIELDS[table_name]},
            }
            for row in await read(table_name, table.c.id.in_(reference_ids))
        ]

    objects, assets = [], {}

    async def object_row(source_key: str, key: str, content_type: str) -> None:
        body = await storage.get(key=source_key)
        digest = hashlib.sha256(body).hexdigest()
        path = f"objects/{digest}"
        assets[path] = body
        objects.append(
            {
                "key": key,
                "source_key": source_key if source_key != key else None,
                "sha256": digest,
                "byte_size": len(body),
                "content_type": content_type,
                "asset_path": path,
            }
        )

    for row in rows[media.name]:
        await object_row(
            row["original_storage_key"], row["original_storage_key"], row["detected_media_type"]
        )
        row["quarantine_storage_key"] = f"catalogue-media/quarantine/imported/{row['id']}"
    for row in rows["catalogue_media_derivatives"]:
        await object_row(row["storage_key"], row["storage_key"], row["media_type"])
    for row in rows[logos.name]:
        row["quarantine_storage_key"] = f"catalogue-logos/imported/{row['id']}"
        for field in ("original_storage_key", "display_storage_key"):
            source_key = row[field]
            row[field] = f"catalogue-logos/{row['id']}/" + source_key.rsplit("/", 1)[-1]
            await object_row(
                source_key,
                row[field],
                row["detected_media_type"] if field == "original_storage_key" else "image/webp",
            )
    for name, entries in rows.items():
        for row in entries:
            for field in ACTOR_FIELDS.get(name, ()):
                row[field] = None
            if row.get("operator_ref") is not None:
                row["operator_ref"] = "source-owner-redacted"
            if name == "catalogue_source_records":
                metadata_json = dict(row["review_metadata_json"])
                if metadata_json.get("operator_ref") is not None:
                    metadata_json["operator_ref"] = "source-owner-redacted"
                row["review_metadata_json"] = metadata_json
    payload = {
        "schema_version": "avd-selective-append-v1",
        "source_revision": source_revision,
        "target_revision": target_revision,
        "root_review_sha256": root_review_sha256,
        "manufacturer_id": str(manufacturer_id),
        "sku_to_item_id": {sku: str(item) for sku, item in sku_to_item_id.items()},
        "unpublished_source_skus": sorted(unpublished_source_skus),
        "rows": {
            name: [{key: encode_value(value) for key, value in row.items()} for row in entries]
            for name, entries in rows.items()
        },
        "references": references,
        "objects": objects,
    }
    bundle = SelectiveAppendBundle.model_validate(payload)
    _validate_assets(bundle, assets)
    await _validate_fingerprints(session, metadata, bundle, insert_rows=False)
    return bundle, assets
