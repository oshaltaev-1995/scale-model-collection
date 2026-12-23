"""Owner-authorized, media-only append for exact existing empty AVD image slots.

This never creates or updates a canonical Item, maker, provenance record, logo,
account or existing media history. It is separate from the new-maker importer.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from PIL import Image
from pydantic import Field, model_validator
from sqlalchemy import MetaData, insert, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.catalogue_media_review import (
    _publication_rights_complete,
    item_facts_fingerprint,
    public_rows_from_cohort_publications,
)
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    AppendObject,
    AppendPlan,
    AppendSourceRevision,
    AppendTargetRevision,
    SelectiveAppendError,
    StrictModel,
    _install_reserved_objects,
    _owner,
    _protected_hashes,
    _reflect,
    _ReservedObjects,
    _validate_assets,
    _validate_portable_data,
    _verify_imported_rows,
    encode_value,
    project_row,
)
from scale_model_collection.models import CatalogueItem, CatalogueMedia
from scale_model_collection.storage import StorageNotFound

MEDIA_TABLE_ORDER = (
    "catalogue_media",
    "catalogue_media_derivatives",
    "catalogue_item_media_selections",
    "catalogue_item_media_decisions",
    "catalogue_media_item_publications",
)
AUDIT_ACTION = "catalogue.media_append.applied"


class ExistingMediaItem(StrictModel):
    item_id: UUID
    sku: str = Field(min_length=1, max_length=200)
    expected_lock_version: int = Field(ge=1)
    expected_item_facts_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_item_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PreservedPublicMedia(StrictModel):
    item_id: UUID
    media_id: UUID
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class MediaAppendBundle(StrictModel):
    schema_version: Literal["avd-media-append-v1"]
    source_revision: AppendSourceRevision
    target_revision: AppendTargetRevision
    manufacturer_id: UUID
    expected_catalogue_item_count: int = Field(ge=1, le=624)
    expected_catalogue_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    root_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    items: list[ExistingMediaItem] = Field(min_length=1, max_length=315)
    preserved_public_media: list[PreservedPublicMedia] = Field(default_factory=list, max_length=624)
    rows: dict[str, list[dict[str, Any]]]
    objects: list[AppendObject] = Field(min_length=4, max_length=1260)

    @model_validator(mode="after")
    def exact_media_scope(self) -> MediaAppendBundle:
        _validate_portable_data(self.model_dump(mode="json"))
        if set(self.rows) != set(MEDIA_TABLE_ORDER):
            raise ValueError("only the five new media tables may be appended")
        item_ids = {str(item.item_id) for item in self.items}
        preserved_ids = {str(item.item_id) for item in self.preserved_public_media}
        if (
            len(preserved_ids) != len(self.preserved_public_media)
            or preserved_ids & item_ids
            or len(item_ids) + len(preserved_ids) > self.expected_catalogue_item_count
        ):
            raise ValueError("preserved public scope must be unique and separate from new targets")
        if len(item_ids) != len(self.items) or len({i.sku for i in self.items}) != len(self.items):
            raise ValueError("duplicate target Item or full SKU")
        for name, rows in self.rows.items():
            ids = [row.get("id") for row in rows]
            if any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
                raise ValueError("new row UUIDs must be explicit and unique")
            for row in rows:
                UUID(row["id"])
                if (
                    row.get("catalogue_item_id") is not None
                    and row["catalogue_item_id"] not in item_ids
                ):
                    raise ValueError("outside-Item media relationship")
                if any(row.get(field) is not None for field in ACTOR_FIELDS.get(name, ())):
                    raise ValueError("source account foreign keys must be scrubbed")
        media = self.rows["catalogue_media"]
        if len(media) != len(item_ids) or {r.get("catalogue_item_id") for r in media} != item_ids:
            raise ValueError("each target needs exactly one new approved media")
        media_ids = {row["id"] for row in media}
        expected_keys = set()
        for row in media:
            if (
                row.get("processing_status") != "approved"
                or row.get("content_kind") != "prototype_illustration"
                or row.get("rights_basis") != "generated"
                or row.get("prototype_granularity")
                not in {"exact_modification", "base_vehicle", "vehicle_family"}
                or row.get("original_target_catalogue_item_id") != row.get("catalogue_item_id")
                or row.get("duplicate_of_id") is not None
                or row.get("illustration_job_id") is not None
                or row.get("is_primary") is not False
            ):
                raise ValueError(
                    "only exact original-target reviewed generated candidates may append"
                )
            key = f"catalogue-media/originals/{row['id']}/original"
            if row.get("original_storage_key") != key:
                raise ValueError("original key must bind to its reserved media UUID")
            expected_keys.add(key)
        derivatives = self.rows["catalogue_media_derivatives"]
        kinds: dict[str, set[str]] = {}
        for row in derivatives:
            media_id, kind = row.get("catalogue_media_id"), row.get("kind")
            if (
                not isinstance(media_id, str)
                or media_id not in media_ids
                or not isinstance(kind, str)
                or kind not in {"thumbnail", "gallery", "detail"}
            ):
                raise ValueError("outside or unsupported derivative")
            key = f"catalogue-media/derivatives/{media_id}/v1/{kind}.webp"
            if row.get("storage_key") != key:
                raise ValueError("derivative key must bind to its reserved media UUID")
            kinds.setdefault(media_id, set()).add(kind)
            expected_keys.add(key)
        if len(derivatives) != 3 * len(media) or any(
            kinds.get(mid) != {"thumbnail", "gallery", "detail"} for mid in media_ids
        ):
            raise ValueError("each media needs exactly three derivatives")
        for name in MEDIA_TABLE_ORDER[2:]:
            rows = self.rows[name]
            if len(rows) != len(item_ids) or {r.get("catalogue_item_id") for r in rows} != item_ids:
                raise ValueError("each target needs one exact selection/decision/publication")
            for row in rows:
                if (
                    row.get("catalogue_media_id") not in media_ids
                    or row.get("illustration_attempt_id") is not None
                    or row.get("superseded_at") is not None
                ):
                    raise ValueError("outside, superseded or factory-derived checkpoint")
                if name == "catalogue_item_media_decisions" and row.get("decision") != "suitable":
                    raise ValueError("a current suitable decision is required")
                if name == "catalogue_media_item_publications" and (
                    row.get("event_type") != "published" or row.get("event_number") != 1
                ):
                    raise ValueError("empty-slot transfer requires its first published event")
        by_key = {obj.key: obj for obj in self.objects}
        if (
            len(by_key) != len(self.objects)
            or set(by_key) != expected_keys
            or any(o.source_key is not None for o in self.objects)
        ):
            raise ValueError(
                "exact immutable media object closure required; no relocated or other objects"
            )
        for row in media:
            obj = by_key[row["original_storage_key"]]
            if (
                row.get("content_sha256") != {"hex": obj.sha256}
                or row.get("byte_size") != obj.byte_size
                or row.get("detected_media_type") != obj.content_type
            ):
                raise ValueError("original bytes are not bound to the reviewed candidate")
        for row in derivatives:
            obj = by_key[row["storage_key"]]
            if row.get("byte_size") != obj.byte_size or row.get("media_type") != obj.content_type:
                raise ValueError("derivative bytes are not bound to approved metadata")
        return self


def media_bundle_sha256(bundle: MediaAppendBundle) -> str:
    return sha256_json(bundle.model_dump(mode="json")).hex()


def canonical_item_row_sha256(row: Any) -> str:
    return sha256_json({key: encode_value(value) for key, value in row.items()}).hex()


def catalogue_rows_sha256(rows: list[Any]) -> str:
    return sha256_json(
        sorted((str(row["id"]), canonical_item_row_sha256(row)) for row in rows)
    ).hex()


async def _baseline(
    session: AsyncSession, metadata: MetaData, bundle: MediaAppendBundle, *, lock: bool, empty: bool
) -> None:
    maker = metadata.tables["catalogue_manufacturers"]
    actual_maker = (
        await session.execute(
            select(maker.c.name, maker.c.normalized_name, maker.c.editorial_state).where(
                maker.c.id == bundle.manufacturer_id
            )
        )
    ).one_or_none()
    if actual_maker is None or tuple(actual_maker) != ("AVD Models", "avd models", "published"):
        raise SelectiveAppendError("MEDIA_APPEND_EXACT_EXISTING_MAKER_REQUIRED")
    table = metadata.tables["catalogue_items"]
    item_ids = [item.item_id for item in bundle.items]
    if lock:
        await session.execute(
            select(table.c.id)
            .where(table.c.id.in_(item_ids))
            .order_by(table.c.id)
            .with_for_update()
        )
    rows = (
        (
            await session.execute(
                select(table).where(table.c.manufacturer_id == bundle.manufacturer_id)
            )
        )
        .mappings()
        .all()
    )
    if (
        len(rows) != bundle.expected_catalogue_item_count
        or catalogue_rows_sha256(list(rows)) != bundle.expected_catalogue_sha256
    ):
        raise SelectiveAppendError("MEDIA_APPEND_EXISTING_CATALOGUE_CHANGED")
    by_id = {row["id"]: row for row in rows}
    for expected in bundle.items:
        row = by_id.get(expected.item_id)
        if row is None or row["article_number"] != expected.sku:
            raise SelectiveAppendError("MEDIA_APPEND_EXACT_EXISTING_SKU_REQUIRED")
        if (
            row["editorial_state"] != "published"
            or row["merged_into_id"] is not None
            or row["lock_version"] != expected.expected_lock_version
            or canonical_item_row_sha256(row) != expected.expected_item_row_sha256
            or item_facts_fingerprint(cast(CatalogueItem, SimpleNamespace(**dict(row)))).hex()
            != expected.expected_item_facts_sha256
        ):
            raise SelectiveAppendError("MEDIA_APPEND_EXISTING_ITEM_CHANGED")
    if empty:
        public = await public_rows_from_cohort_publications(
            session, list(by_id), derivative_kind="detail"
        )
        preserved = {item.item_id: item for item in bundle.preserved_public_media}
        if set(public) != set(preserved) or any(
            public[item][0].id != previous.media_id
            or public[item][0].content_sha256 is None
            or public[item][0].content_sha256 != bytes.fromhex(previous.content_sha256)
            for item, previous in preserved.items()
        ):
            raise SelectiveAppendError("MEDIA_APPEND_PREVIOUS_PUBLIC_IMAGE_CHANGED")
        for name in (*MEDIA_TABLE_ORDER, "catalogue_media_quick_publish_intents"):
            t = metadata.tables[name]
            if name == "catalogue_media_derivatives":
                # Its parent media emptiness is checked; this table has no Item FK.
                continue
            if await session.scalar(
                select(t.c.id).where(t.c.catalogue_item_id.in_(item_ids)).limit(1)
            ):
                raise SelectiveAppendError("MEDIA_APPEND_EXISTING_TARGET_OCCUPIED")


def _foreign_keys(metadata: MetaData, bundle: MediaAppendBundle) -> None:
    projected = {
        name: [project_row(metadata.tables[name], row) for row in rows]
        for name, rows in bundle.rows.items()
    }
    item_ids = {item.item_id for item in bundle.items}
    for name, rows in projected.items():
        for constraint in metadata.tables[name].foreign_key_constraints:
            pairs = [(element.parent.name, element.column.name) for element in constraint.elements]
            target = next(iter(constraint.elements)).column.table.name
            for row in rows:
                values = tuple(row.get(left) for left, _right in pairs)
                if any(value is None for value in values):
                    continue
                if (
                    target == "catalogue_items"
                    and len(pairs) == 1
                    and pairs[0][1] == "id"
                    and values[0] in item_ids
                ):
                    continue
                if not any(
                    tuple(candidate.get(right) for _left, right in pairs) == values
                    for candidate in projected.get(target, [])
                ):
                    raise SelectiveAppendError("MEDIA_APPEND_FOREIGN_KEY_OUTSIDE_PACKAGE")


def _reviewed_media(metadata: MetaData, bundle: MediaAppendBundle) -> None:
    table = metadata.tables["catalogue_media"]
    for row in bundle.rows["catalogue_media"]:
        media = cast(CatalogueMedia, SimpleNamespace(**project_row(table, row)))
        if media.review_fingerprint != review_fingerprint(
            media
        ) or not _publication_rights_complete(media):
            raise SelectiveAppendError("MEDIA_APPEND_REVIEW_OR_RIGHTS_STALE")


async def _current_public(session: AsyncSession, bundle: MediaAppendBundle) -> None:
    expected = {UUID(row["catalogue_item_id"]): row for row in bundle.rows["catalogue_media"]}
    preserved = {item.item_id: item for item in bundle.preserved_public_media}
    public = await public_rows_from_cohort_publications(
        session, list(expected) + list(preserved), derivative_kind="detail"
    )
    if set(public) != set(expected) | set(preserved):
        raise SelectiveAppendError("MEDIA_APPEND_PUBLIC_CHECKPOINT_NOT_CURRENT")
    for item, previous in preserved.items():
        media = public[item][0]
        if media.id != previous.media_id or media.content_sha256 != bytes.fromhex(
            previous.content_sha256
        ):
            raise SelectiveAppendError("MEDIA_APPEND_PREVIOUS_PUBLIC_IMAGE_CHANGED")
    for item, row in expected.items():
        media = public[item][0]
        checksum = media.content_sha256
        if (
            str(media.id) != row["id"]
            or checksum is None
            or checksum.hex() != row["content_sha256"]["hex"]
        ):
            raise SelectiveAppendError("MEDIA_APPEND_PUBLIC_CHECKPOINT_NOT_CURRENT")


async def _receipt(session: AsyncSession, metadata: MetaData, digest: str) -> dict[str, Any] | None:
    audit = metadata.tables["audit_events"]
    return next(
        (
            row
            for row in (
                await session.execute(
                    select(audit.c.metadata_json).where(audit.c.action == AUDIT_ACTION)
                )
            ).scalars()
            if row.get("package_sha256") == digest
        ),
        None,
    )


async def preview_media_append(
    session: AsyncSession, bundle: MediaAppendBundle, *, owner_id: UUID, lock: bool = False
) -> AppendPlan:
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != bundle.target_revision
    ):
        raise SelectiveAppendError("MEDIA_APPEND_TARGET_SCHEMA_CHANGED")
    metadata = await _reflect(session, [])
    await _owner(session, metadata, owner_id, lock=lock)
    digest = media_bundle_sha256(bundle)
    receipt = await _receipt(session, metadata, digest)
    await _baseline(session, metadata, bundle, lock=lock, empty=receipt is None)
    if receipt is not None:
        if receipt.get("manufacturer_id") != str(bundle.manufacturer_id):
            raise SelectiveAppendError("MEDIA_APPEND_RECEIPT_CONFLICT")
        await _verify_imported_rows(session, metadata, bundle)
        await _current_public(session, bundle)
        return AppendPlan(
            digest,
            receipt["plan_sha256"],
            sum(map(len, bundle.rows.values())),
            True,
            receipt["target_state_sha256"],
        )
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        for row in rows:
            value = project_row(table, row)
            if await session.scalar(select(table.c.id).where(table.c.id == value["id"])):
                raise SelectiveAppendError("MEDIA_APPEND_UUID_ALREADY_EXISTS")
    _foreign_keys(metadata, bundle)
    _reviewed_media(metadata, bundle)
    state = sha256_json(await _protected_hashes(session, metadata, bundle)).hex()
    plan_hash = sha256_json(
        {
            "package_sha256": digest,
            "owner_id": str(owner_id),
            "target_revision": bundle.target_revision,
            "target_state_sha256": state,
        }
    ).hex()
    return AppendPlan(digest, plan_hash, sum(map(len, bundle.rows.values())), False, state)


def _source_assets(bundle: MediaAppendBundle, assets: dict[str, bytes]) -> None:
    _validate_assets(bundle, assets)
    by_key = {obj.key: obj for obj in bundle.objects}
    entries = [(row["original_storage_key"], row) for row in bundle.rows["catalogue_media"]]
    entries += [(row["storage_key"], row) for row in bundle.rows["catalogue_media_derivatives"]]
    for key, row in entries:
        with Image.open(BytesIO(assets[by_key[key].asset_path])) as raster:
            if raster.size != (row.get("width"), row.get("height")) or getattr(
                raster, "is_animated", False
            ):
                raise SelectiveAppendError("MEDIA_APPEND_RASTER_METADATA_CHANGED")
            if key.startswith("catalogue-media/derivatives/") and any(
                k in raster.info for k in ("exif", "xmp", "comment")
            ):
                raise SelectiveAppendError("MEDIA_APPEND_DERIVATIVE_METADATA_PRESENT")


async def apply_media_append(
    session: AsyncSession,
    bundle: MediaAppendBundle,
    *,
    owner_id: UUID,
    expected_plan_sha256: str,
    storage: Any,
    assets: dict[str, bytes],
    journal_path: Path,
    target_identity: dict[str, str],
) -> AppendPlan:
    """Caller owns one READ COMMITTED transaction; every object follows row reservation."""
    _source_assets(bundle, assets)
    if set(target_identity) != {"environment", "database", "bucket"} or not all(
        target_identity.values()
    ):
        raise SelectiveAppendError("MEDIA_APPEND_EXACT_TARGET_IDENTITY_REQUIRED")
    _validate_portable_data(target_identity)
    if await session.scalar(text("SHOW transaction_isolation")) != "read committed":
        raise SelectiveAppendError("MEDIA_APPEND_TARGET_READ_COMMITTED_REQUIRED")
    plan = await preview_media_append(session, bundle, owner_id=owner_id, lock=True)
    if plan.plan_sha256 != expected_plan_sha256:
        raise SelectiveAppendError("MEDIA_APPEND_PLAN_CHANGED")
    if plan.already_applied:
        for obj in bundle.objects:
            body = await storage.get(key=obj.key)
            if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
                raise SelectiveAppendError("MEDIA_APPEND_COMMITTED_OBJECT_CHANGED")
        return plan
    metadata = await _reflect(session, [])
    before = await _protected_hashes(session, metadata, bundle)
    if sha256_json(before).hex() != plan.target_state_sha256:
        raise SelectiveAppendError("MEDIA_APPEND_PLAN_CHANGED")
    for name in MEDIA_TABLE_ORDER:
        for row in bundle.rows[name]:
            await session.execute(
                insert(metadata.tables[name]).values(**project_row(metadata.tables[name], row))
            )
    await _verify_imported_rows(session, metadata, bundle)
    await _current_public(session, bundle)
    await _install_reserved_objects(
        session, bundle, plan, _ReservedObjects(storage, assets, journal_path, target_identity)
    )
    if await _protected_hashes(session, metadata, bundle) != before:
        raise SelectiveAppendError("MEDIA_APPEND_EXISTING_DATA_CHANGED")
    await session.execute(
        insert(metadata.tables["audit_events"]).values(
            id=uuid4(),
            actor_user_id=owner_id,
            action=AUDIT_ACTION,
            resource_type="catalogue_media_transfer_bundle",
            resource_id=bundle.manufacturer_id,
            metadata_json={
                "package_sha256": plan.package_sha256,
                "plan_sha256": plan.plan_sha256,
                "target_state_sha256": plan.target_state_sha256,
                "manufacturer_id": str(bundle.manufacturer_id),
                "root_review_sha256": bundle.root_review_sha256,
                "existing_item_rows_unchanged": True,
                "existing_media_history_unchanged": True,
                "historical_actor_foreign_keys_scrubbed": True,
            },
        )
    )
    return plan


async def inspect_media_orphan_journal(
    session: AsyncSession,
    bundle: MediaAppendBundle,
    *,
    journal_path: Path,
    expected_journal_sha256: str,
    expected_target_identity: dict[str, str],
    storage: Any,
) -> dict[str, Any]:
    """Read-only exact recovery assessment; never deletes or adopts an object."""
    if await session.scalar(text("SHOW transaction_read_only")) != "on":
        raise SelectiveAppendError("MEDIA_APPEND_RECOVERY_READ_ONLY_REQUIRED")

    def read() -> list[dict[str, Any]]:
        if journal_path.is_symlink() or journal_path.stat().st_mode & 0o077:
            raise SelectiveAppendError("MEDIA_APPEND_JOURNAL_NOT_PRIVATE")
        body = journal_path.read_bytes()
        if (
            len(body) > 4 * 1024 * 1024
            or not body.endswith(b"\n")
            or hashlib.sha256(body).hexdigest() != expected_journal_sha256
        ):
            raise SelectiveAppendError("MEDIA_APPEND_JOURNAL_CHANGED_OR_INCOMPLETE")
        return [json.loads(line) for line in body.splitlines()]

    events = await asyncio.to_thread(read)
    if not events or events[0].get("event") != "reserved":
        raise SelectiveAppendError("MEDIA_APPEND_JOURNAL_INVALID")
    header = events[0]
    if (
        header.get("package_sha256") != media_bundle_sha256(bundle)
        or header.get("target_identity") != expected_target_identity
        or header.get("row_ids")
        != {name: [row["id"] for row in rows] for name, rows in bundle.rows.items()}
    ):
        raise SelectiveAppendError("MEDIA_APPEND_JOURNAL_BINDING_CHANGED")
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != bundle.target_revision
    ):
        raise SelectiveAppendError("MEDIA_APPEND_TARGET_SCHEMA_CHANGED")
    metadata = await _reflect(session, [])
    if await _receipt(session, metadata, media_bundle_sha256(bundle)) is not None:
        raise SelectiveAppendError("MEDIA_APPEND_COMMITTED_OBJECTS_NOT_ORPHANS")
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        if await session.scalar(
            select(table.c.id).where(table.c.id.in_([UUID(row["id"]) for row in rows])).limit(1)
        ):
            raise SelectiveAppendError("MEDIA_APPEND_ORPHAN_ROWS_PRESENT")
    by_key = {obj.key: obj for obj in bundle.objects}
    intents = [event for event in events[1:] if event.get("event") == "put_intent"]
    if len({event.get("key") for event in intents}) != len(intents) or any(
        event.get("key") not in by_key
        or {key: value for key, value in event.items() if key != "event"}
        != by_key[event["key"]].model_dump(mode="json")
        for event in intents
    ):
        raise SelectiveAppendError("MEDIA_APPEND_JOURNAL_OBJECT_SCOPE_CHANGED")
    eligible, missing = [], []
    for event in intents:
        obj = by_key[event["key"]]
        try:
            body = await storage.get(key=obj.key)
        except StorageNotFound:
            missing.append(obj.key)
            continue
        if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
            raise SelectiveAppendError("MEDIA_APPEND_ORPHAN_OBJECT_CHANGED")
        eligible.append(obj.key)
    return {
        "package_sha256": media_bundle_sha256(bundle),
        "target_identity": expected_target_identity,
        "eligible_for_explicit_manual_removal": eligible,
        "already_missing": missing,
        "automatic_removal_or_adoption_performed": False,
    }
