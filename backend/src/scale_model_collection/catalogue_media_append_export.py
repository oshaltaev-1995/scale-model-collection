"""Read-only export of accepted media for already existing AVD catalogue Items."""

from __future__ import annotations

import hashlib
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media_append import (
    MEDIA_TABLE_ORDER,
    ExistingMediaItem,
    MediaAppendBundle,
    _source_assets,
    canonical_item_row_sha256,
    catalogue_rows_sha256,
)
from scale_model_collection.catalogue_media_review import (
    item_facts_fingerprint,
    public_rows_from_cohort_publications,
)
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    APPEND_SOURCE_REVISIONS,
    AppendTargetRevision,
    SelectiveAppendError,
    _reflect,
    encode_value,
)
from scale_model_collection.models import CatalogueItem


def existing_media_item(row: Any) -> ExistingMediaItem:
    return ExistingMediaItem(
        item_id=row["id"],
        sku=row["article_number"],
        expected_lock_version=row["lock_version"],
        expected_item_row_sha256=canonical_item_row_sha256(row),
        expected_item_facts_sha256=item_facts_fingerprint(
            cast(CatalogueItem, SimpleNamespace(**dict(row)))
        ).hex(),
    )


async def export_media_append(
    session: AsyncSession,
    *,
    manufacturer_id: UUID,
    expected_catalogue_item_count: int,
    expected_catalogue_sha256: str,
    baseline_items: list[ExistingMediaItem],
    expected_new_media_sha256_by_item: dict[UUID, str],
    preserved_public_media_by_item: dict[UUID, tuple[UUID, str]],
    root_review_sha256: str,
    storage: Any,
    target_revision: AppendTargetRevision = "20261117_0080",
) -> tuple[MediaAppendBundle, dict[str, bytes]]:
    if await session.scalar(text("SHOW transaction_isolation")) not in {
        "repeatable read",
        "serializable",
    }:
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_CONSISTENT_SNAPSHOT_REQUIRED")
    if await session.scalar(text("SHOW transaction_read_only")) != "on":
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_READ_ONLY_TRANSACTION_REQUIRED")
    source_revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
    if source_revision not in APPEND_SOURCE_REVISIONS:
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_SOURCE_SCHEMA_CHANGED")
    if len({item.item_id for item in baseline_items}) != len(baseline_items) or {
        item.item_id for item in baseline_items
    } != set(expected_new_media_sha256_by_item):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_EXACT_REVIEWED_SCOPE_REQUIRED")
    if set(expected_new_media_sha256_by_item) & set(preserved_public_media_by_item):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_OLD_PUBLIC_TARGET_FORBIDDEN")
    metadata = await _reflect(session, [])
    table = metadata.tables["catalogue_items"]
    canonical = (
        (await session.execute(select(table).where(table.c.manufacturer_id == manufacturer_id)))
        .mappings()
        .all()
    )
    if (
        len(canonical) != expected_catalogue_item_count
        or catalogue_rows_sha256(list(canonical)) != expected_catalogue_sha256
    ):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_EXISTING_CATALOGUE_CHANGED")
    by_id = {row["id"]: row for row in canonical}
    for expected in baseline_items:
        canonical_row = by_id.get(expected.item_id)
        if canonical_row is None or existing_media_item(canonical_row) != expected:
            raise SelectiveAppendError("MEDIA_APPEND_EXPORT_EXISTING_ITEM_CHANGED")
    public = await public_rows_from_cohort_publications(
        session, list(by_id), derivative_kind="detail"
    )
    if set(public) != set(expected_new_media_sha256_by_item) | set(preserved_public_media_by_item):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_PUBLIC_SCOPE_CHANGED")
    for item_id, (media_id, digest) in preserved_public_media_by_item.items():
        current = public[item_id][0]
        if (
            current.id != media_id
            or current.content_sha256 is None
            or current.content_sha256.hex() != digest
        ):
            raise SelectiveAppendError("MEDIA_APPEND_EXPORT_PREVIOUS_IMAGE_CHANGED")
    media_ids = set()
    for item_id, digest in expected_new_media_sha256_by_item.items():
        current = public[item_id][0]
        if current.content_sha256 is None or current.content_sha256.hex() != digest:
            raise SelectiveAppendError("MEDIA_APPEND_EXPORT_REVIEWED_NATIVE_CHANGED")
        media_ids.add(current.id)
    # An explicit manual selection deliberately has attempt_id=None even when
    # its Media originated in the factory. Check the real reverse FK as well.
    attempt = metadata.tables["catalogue_illustration_attempts"]
    if await session.scalar(
        select(attempt.c.id).where(attempt.c.catalogue_media_id.in_(media_ids)).limit(1)
    ):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_FACTORY_SOURCE_NOT_ALLOWED")
    rows: dict[str, list[dict[str, Any]]] = {}

    async def read(name: str, predicate: Any) -> list[dict[str, Any]]:
        tab = metadata.tables[name]
        return [
            dict(row)
            for row in (
                await session.execute(select(tab).where(predicate).order_by(tab.c.id))
            ).mappings()
        ]

    media = metadata.tables["catalogue_media"]
    rows[media.name] = await read(media.name, media.c.id.in_(media_ids))
    derivative = metadata.tables["catalogue_media_derivatives"]
    rows[derivative.name] = await read(
        derivative.name, derivative.c.catalogue_media_id.in_(media_ids)
    )
    publication = metadata.tables["catalogue_media_item_publications"]
    history = await read(
        publication.name, publication.c.catalogue_item_id.in_(expected_new_media_sha256_by_item)
    )
    latest: dict[UUID, dict[str, Any]] = {}
    for row in history:
        item_id = row["catalogue_item_id"]
        if item_id not in latest or row["event_number"] > latest[item_id]["event_number"]:
            latest[item_id] = row
    rows[publication.name] = list(latest.values())
    selection = metadata.tables["catalogue_item_media_selections"]
    decision = metadata.tables["catalogue_item_media_decisions"]
    rows[selection.name] = await read(
        selection.name, selection.c.id.in_([r["selection_id"] for r in latest.values()])
    )
    rows[decision.name] = await read(
        decision.name, decision.c.id.in_([r["decision_id"] for r in latest.values()])
    )
    objects, assets = [], {}

    async def include(key: str, content_type: str) -> None:
        body = await storage.get(key=key)
        digest = hashlib.sha256(body).hexdigest()
        path = f"objects/{digest}"
        assets[path] = body
        objects.append(
            {
                "key": key,
                "source_key": None,
                "sha256": digest,
                "byte_size": len(body),
                "content_type": content_type,
                "asset_path": path,
            }
        )

    for row in rows[media.name]:
        await include(row["original_storage_key"], row["detected_media_type"])
        row["quarantine_storage_key"] = f"catalogue-media/quarantine/imported/{row['id']}"
    for row in rows[derivative.name]:
        await include(row["storage_key"], row["media_type"])
    for name in MEDIA_TABLE_ORDER:
        for row in rows[name]:
            for field in ACTOR_FIELDS.get(name, ()):
                row[field] = None
    bundle = MediaAppendBundle.model_validate(
        {
            "schema_version": "avd-media-append-v1",
            "source_revision": source_revision,
            "target_revision": target_revision,
            "manufacturer_id": str(manufacturer_id),
            "expected_catalogue_item_count": expected_catalogue_item_count,
            "expected_catalogue_sha256": expected_catalogue_sha256,
            "root_review_sha256": root_review_sha256,
            "items": [item.model_dump(mode="json") for item in baseline_items],
            "preserved_public_media": [
                {"item_id": str(item), "media_id": str(media), "content_sha256": digest}
                for item, (media, digest) in sorted(preserved_public_media_by_item.items())
            ],
            "rows": {
                name: [{key: encode_value(value) for key, value in row.items()} for row in entries]
                for name, entries in rows.items()
            },
            "objects": objects,
        }
    )
    _source_assets(bundle, assets)
    return bundle, assets
