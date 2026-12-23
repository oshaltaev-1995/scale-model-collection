"""Read-only exact media export for the reviewed122 Technopark/Bauer Items."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media_review import (
    public_rows_from_cohort_publications,
)
from scale_model_collection.catalogue_reviewed_media_append import (
    MEDIA_TABLE_ORDER,
    OLD_TECH_ITEM_IDS,
    ReviewedMediaAppendBundle,
    ReviewedMediaScope,
    _baseline,
    _source_assets,
)
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    SelectiveAppendError,
    _reflect,
    encode_value,
)


async def export_reviewed_media_append(
    session: AsyncSession,
    *,
    scope: ReviewedMediaScope,
    preserved_source_media_by_item: dict[UUID, tuple[UUID, str]],
    storage: Any,
) -> tuple[ReviewedMediaAppendBundle, dict[str, bytes]]:
    if await session.scalar(text("SHOW transaction_isolation")) not in {
        "repeatable read",
        "serializable",
    }:
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_CONSISTENT_SNAPSHOT_REQUIRED")
    if await session.scalar(text("SHOW transaction_read_only")) != "on":
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_READ_ONLY_TRANSACTION_REQUIRED")
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != scope.source_revision
    ):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_SOURCE_SCHEMA_CHANGED")
    expected_new_media_sha256_by_item = scope.accepted_master_sha256_by_item
    if set(expected_new_media_sha256_by_item) & set(preserved_source_media_by_item):
        raise SelectiveAppendError("REVIEWED_MEDIA_EXPORT_OLD_PUBLIC_TARGET_FORBIDDEN")
    metadata = await _reflect(session, [])
    await _baseline(session, metadata, scope, lock=False, empty=False, source=True)
    all_item_ids = {item.item_id for item in scope.catalogue_items} | OLD_TECH_ITEM_IDS
    public = await public_rows_from_cohort_publications(
        session, list(all_item_ids), derivative_kind="detail"
    )
    if set(public) != set(expected_new_media_sha256_by_item) | set(preserved_source_media_by_item):
        raise SelectiveAppendError("MEDIA_APPEND_EXPORT_PUBLIC_SCOPE_CHANGED")
    for item_id, (media_id, digest) in preserved_source_media_by_item.items():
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
    bundle = ReviewedMediaAppendBundle.model_validate(
        {
            **scope.model_dump(mode="json"),
            "rows": {
                name: [{key: encode_value(value) for key, value in row.items()} for row in entries]
                for name, entries in rows.items()
            },
            "objects": objects,
        }
    )
    _source_assets(bundle, assets)
    return bundle, assets
