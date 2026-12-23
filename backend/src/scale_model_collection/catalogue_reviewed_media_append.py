"""Media-only append for the reviewed Technopark/Bauer 122-Item record scope.

This never creates or updates a canonical Item, maker, provenance record, logo,
account or existing media history. It is separate from the new-maker importer.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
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
AUDIT_ACTION = "catalogue.reviewed_media_append.applied"


TECHNOPARK_ID = UUID("c3cac1d9-86c5-4620-a5a0-d87fc82f6661")
BAUER_ID = UUID("3bdf62d3-544c-426c-ad0d-54b6f76978d7")
AUTOBAHN_ID = UUID("a4261dab-2b7b-42e2-a6c2-1cd6b58daa03")
CARARAMA_ID = UUID("82b271f6-deb9-4075-b5a3-5dca54f1c886")
OLD_TECH_ITEM_IDS = frozenset(
    {UUID("043c7f55-ffc5-4893-8f3a-4f916cfc9d72"), UUID("f632f813-0e4c-4219-b165-f916f8f49230")}
)


class ReviewedMediaItem(StrictModel):
    item_id: UUID
    manufacturer_id: UUID
    source_record_id: UUID
    source_id: UUID
    source_record_key: str = Field(min_length=1, max_length=500)
    candidate_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_lock_version: int = Field(ge=1)
    expected_item_facts_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_source_item_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_target_item_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ReviewedTaxonomyDependency(StrictModel):
    table: Literal["catalogue_manufacturers", "catalogue_series"]
    id: UUID
    expected_source_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_target_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PreservedPublicMedia(StrictModel):
    item_id: UUID
    media_id: UUID
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ReviewedMediaScope(StrictModel):
    schema_version: Literal["technopark-bauer-media-append-v1"]
    source_revision: AppendSourceRevision
    target_revision: AppendTargetRevision
    records_root_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    records_scope_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    root_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    catalogue_items: list[ReviewedMediaItem] = Field(min_length=122, max_length=122)
    taxonomy: list[ReviewedTaxonomyDependency] = Field(min_length=4, max_length=4)
    target_item_ids: list[UUID] = Field(min_length=1, max_length=122)
    accepted_master_sha256_by_item: dict[UUID, str]
    preserved_public_media: list[PreservedPublicMedia] = Field(min_length=2, max_length=123)

    @property
    def items(self) -> list[ReviewedMediaItem]:
        selected = set(self.target_item_ids)
        return [item for item in self.catalogue_items if item.item_id in selected]

    @property
    def expected_catalogue_item_count(self) -> int:
        return 124

    @model_validator(mode="after")
    def exact_reviewed_scope(self) -> ReviewedMediaScope:
        _validate_portable_data(self.model_dump(mode="json"))
        all_ids = {item.item_id for item in self.catalogue_items}
        if (
            len(all_ids) != 122
            or all_ids & OLD_TECH_ITEM_IDS
            or len({i.source_record_id for i in self.catalogue_items}) != 122
            or len({i.source_record_key for i in self.catalogue_items}) != 122
        ):
            raise ValueError("exact unique reviewed new-Item source identity scope required")
        if (
            len(set(self.target_item_ids)) != len(self.target_item_ids)
            or not set(self.target_item_ids) <= all_ids
        ):
            raise ValueError("new image subset must use only the reviewed122 Items")
        from collections import Counter

        if Counter(i.manufacturer_id for i in self.catalogue_items) != {
            TECHNOPARK_ID: 57,
            BAUER_ID: 65,
        } or any(
            not item.source_record_key.startswith(
                "technopark:" if item.manufacturer_id == TECHNOPARK_ID else "bauer:"
            )
            for item in self.catalogue_items
        ):
            raise ValueError("fixed57 Technopark and65 Bauer source identities required")
        if {(r.table, r.id) for r in self.taxonomy} != {
            ("catalogue_manufacturers", TECHNOPARK_ID),
            ("catalogue_manufacturers", BAUER_ID),
            ("catalogue_series", AUTOBAHN_ID),
            ("catalogue_series", CARARAMA_ID),
        }:
            raise ValueError("exact existing two makers and two Series required")
        if not OLD_TECH_ITEM_IDS <= {r.item_id for r in self.preserved_public_media} or any(
            r.item_id not in all_ids | OLD_TECH_ITEM_IDS for r in self.preserved_public_media
        ):
            raise ValueError(
                "both old Technopark images must remain explicit preserved dependencies"
            )
        if set(self.accepted_master_sha256_by_item) != set(self.target_item_ids) or any(
            re.fullmatch(r"[0-9a-f]{64}", digest) is None
            for digest in self.accepted_master_sha256_by_item.values()
        ):
            raise ValueError("exact accepted image checksum per target required")
        item_ids = {str(item.item_id) for item in self.items}
        preserved_ids = {str(item.item_id) for item in self.preserved_public_media}
        if (
            len(preserved_ids) != len(self.preserved_public_media)
            or preserved_ids & item_ids
            or len(item_ids) + len(preserved_ids) > self.expected_catalogue_item_count
        ):
            raise ValueError("preserved public scope must be unique and separate from new targets")
        if len(item_ids) != len(self.items):
            raise ValueError("duplicate target Item")
        return self


class ReviewedMediaAppendBundle(ReviewedMediaScope):
    rows: dict[str, list[dict[str, Any]]]
    objects: list[AppendObject] = Field(min_length=4, max_length=488)

    @model_validator(mode="after")
    def exact_media_graph(self) -> ReviewedMediaAppendBundle:
        _validate_portable_data(self.model_dump(mode="json"))
        if set(self.rows) != set(MEDIA_TABLE_ORDER):
            raise ValueError("only the five new media tables may be appended")
        item_ids = {str(item.item_id) for item in self.items}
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
            if row.get("content_sha256") != {
                "hex": self.accepted_master_sha256_by_item[UUID(row["catalogue_item_id"])]
            }:
                raise ValueError("media does not match the exact accepted master checksum")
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
        # A foreign key inside the package does not prove that the linked
        # checkpoint belongs to this Item. Bind the complete tuple explicitly,
        # independently of mutable/self-consistent checkpoint fingerprints.
        media_by_id = {row["id"]: row for row in media}
        for name in MEDIA_TABLE_ORDER[2:]:
            for checkpoint in self.rows[name]:
                original = media_by_id[checkpoint["catalogue_media_id"]]
                if (
                    checkpoint["catalogue_item_id"] != original["catalogue_item_id"]
                    or checkpoint.get("content_sha256") != original["content_sha256"]
                ):
                    raise ValueError("checkpoint must bind the same Item and exact media bytes")
        selections = {row["id"]: row for row in self.rows["catalogue_item_media_selections"]}
        decisions = {row["id"]: row for row in self.rows["catalogue_item_media_decisions"]}
        for publication in self.rows["catalogue_media_item_publications"]:
            selection = selections.get(publication.get("selection_id"))
            decision = decisions.get(publication.get("decision_id"))
            identity = (publication["catalogue_item_id"], publication["catalogue_media_id"])
            if (
                selection is None
                or decision is None
                or any(
                    (checkpoint["catalogue_item_id"], checkpoint["catalogue_media_id"]) != identity
                    for checkpoint in (selection, decision)
                )
            ):
                raise ValueError("publication must bind its same-Item selection and decision")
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


def reviewed_media_bundle_sha256(bundle: ReviewedMediaAppendBundle) -> str:
    return sha256_json(bundle.model_dump(mode="json")).hex()


def canonical_item_row_sha256(row: Any) -> str:
    return sha256_json({key: encode_value(value) for key, value in row.items()}).hex()


def catalogue_rows_sha256(rows: list[Any]) -> str:
    return sha256_json(
        sorted((str(row["id"]), canonical_item_row_sha256(row)) for row in rows)
    ).hex()


async def _baseline(
    session: AsyncSession,
    metadata: MetaData,
    bundle: ReviewedMediaScope,
    *,
    lock: bool,
    empty: bool,
    source: bool = False,
) -> None:
    for dependency in bundle.taxonomy:
        table = metadata.tables[dependency.table]
        row = (
            (await session.execute(select(table).where(table.c.id == dependency.id)))
            .mappings()
            .one_or_none()
        )
        expected_taxonomy_hash = (
            dependency.expected_source_row_sha256
            if source
            else dependency.expected_target_row_sha256
        )
        if (
            row is None
            or canonical_item_row_sha256(row) != expected_taxonomy_hash
            or row["editorial_state"] != "published"
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_TAXONOMY_CHANGED")
        expected_names = {
            TECHNOPARK_ID: "Technopark" if source else "Технопарк",
            BAUER_ID: "Bauer",
            AUTOBAHN_ID: "Autobahn",
            CARARAMA_ID: "Cararama",
        }
        if row["name"] != expected_names[dependency.id] or (
            dependency.table == "catalogue_series" and row["manufacturer_id"] != BAUER_ID
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_TAXONOMY_IDENTITY_CHANGED")
    table = metadata.tables["catalogue_items"]
    item_ids = list(bundle.target_item_ids)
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
                select(table).where(table.c.manufacturer_id.in_([TECHNOPARK_ID, BAUER_ID]))
            )
        )
        .mappings()
        .all()
    )
    by_id = {row["id"]: row for row in rows}
    if set(by_id) != {item.item_id for item in bundle.catalogue_items} | OLD_TECH_ITEM_IDS:
        raise SelectiveAppendError("REVIEWED_MEDIA_EXISTING_CATALOGUE_SCOPE_CHANGED")
    records = metadata.tables["catalogue_source_records"]
    source_table = metadata.tables["catalogue_sources"]
    batch = metadata.tables["catalogue_ingestion_batches"]
    record_rows = {
        row["id"]: row
        for row in (
            await session.execute(
                select(records).where(
                    records.c.id.in_([i.source_record_id for i in bundle.catalogue_items])
                )
            )
        ).mappings()
    }
    for expected in bundle.catalogue_items:
        row = by_id[expected.item_id]
        digest = (
            expected.expected_source_item_row_sha256
            if source
            else expected.expected_target_item_row_sha256
        )
        if (
            row["manufacturer_id"] != expected.manufacturer_id
            or row["editorial_state"] != "published"
            or row["merged_into_id"] is not None
            or row["lock_version"] != expected.expected_lock_version
            or canonical_item_row_sha256(row) != digest
            or item_facts_fingerprint(cast(CatalogueItem, SimpleNamespace(**dict(row)))).hex()
            != expected.expected_item_facts_sha256
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_EXISTING_ITEM_CHANGED")
        if source:
            # Compare the explicitly supported canonical projection, rather
            # than assuming source and target complete-row hashes coincide.
            # Current0086 Items have no actor FKs; future unknown differences
            # fail closed. Only known nullable actor columns may be scrubbed.
            comparable = dict(row)
            for field in ACTOR_FIELDS.get("catalogue_items", ()):
                comparable[field] = None
            if canonical_item_row_sha256(comparable) != expected.expected_target_item_row_sha256:
                raise SelectiveAppendError("REVIEWED_MEDIA_SOURCE_TARGET_PROJECTION_CHANGED")
        record = record_rows.get(expected.source_record_id)
        if (
            record is None
            or record["source_id"] != expected.source_id
            or record["source_record_key"] != expected.source_record_key
            or record["target_catalogue_item_id"] != expected.item_id
            or record["status"] != "applied"
            or record["candidate_sha256"] != bytes.fromhex(expected.candidate_sha256)
            or record["reviewed_candidate_sha256"] != bytes.fromhex(expected.candidate_sha256)
            or sha256_json(record["candidate_json"]).hex() != expected.candidate_sha256
            or record["reviewed_at"] is None
            or record["applied_at"] is None
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_SOURCE_IDENTITY_CHANGED")
        parent = (
            (
                await session.execute(
                    select(source_table).where(source_table.c.id == expected.source_id)
                )
            )
            .mappings()
            .one_or_none()
        )
        settled = await session.scalar(
            select(batch.c.status).where(batch.c.id == record["batch_id"])
        )
        if (
            parent is None
            or not parent["enabled"]
            or parent["catalogue_manufacturer_id"] != expected.manufacturer_id
            or settled not in {"review_ready", "closed"}
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_SOURCE_NOT_CURRENT")
    if empty:
        public = await public_rows_from_cohort_publications(
            session, list(by_id), derivative_kind="detail"
        )
        preserved = {item.item_id: item for item in bundle.preserved_public_media}
        if set(public) != set(preserved) or any(
            public[item][0].id != old.media_id
            or public[item][0].content_sha256 != bytes.fromhex(old.content_sha256)
            for item, old in preserved.items()
        ):
            raise SelectiveAppendError("REVIEWED_MEDIA_PREVIOUS_PUBLIC_IMAGE_CHANGED")
        for name in (*MEDIA_TABLE_ORDER, "catalogue_media_quick_publish_intents"):
            if name == "catalogue_media_derivatives":
                continue
            t = metadata.tables[name]
            if await session.scalar(
                select(t.c.id).where(t.c.catalogue_item_id.in_(item_ids)).limit(1)
            ):
                raise SelectiveAppendError("REVIEWED_MEDIA_TARGET_OCCUPIED")


def _foreign_keys(metadata: MetaData, bundle: ReviewedMediaAppendBundle) -> None:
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


def _reviewed_media(metadata: MetaData, bundle: ReviewedMediaAppendBundle) -> None:
    table = metadata.tables["catalogue_media"]
    for row in bundle.rows["catalogue_media"]:
        media = cast(CatalogueMedia, SimpleNamespace(**project_row(table, row)))
        if media.review_fingerprint != review_fingerprint(
            media
        ) or not _publication_rights_complete(media):
            raise SelectiveAppendError("MEDIA_APPEND_REVIEW_OR_RIGHTS_STALE")


async def _current_public(session: AsyncSession, bundle: ReviewedMediaAppendBundle) -> None:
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


async def preview_reviewed_media_append(
    session: AsyncSession, bundle: ReviewedMediaAppendBundle, *, owner_id: UUID, lock: bool = False
) -> AppendPlan:
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != bundle.target_revision
    ):
        raise SelectiveAppendError("MEDIA_APPEND_TARGET_SCHEMA_CHANGED")
    metadata = await _reflect(session, [])
    await _owner(session, metadata, owner_id, lock=lock)
    digest = reviewed_media_bundle_sha256(bundle)
    receipt = await _receipt(session, metadata, digest)
    await _baseline(session, metadata, bundle, lock=lock, empty=receipt is None)
    if receipt is not None:
        if receipt.get("records_scope_sha256") != bundle.records_scope_sha256:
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


def _source_assets(bundle: ReviewedMediaAppendBundle, assets: dict[str, bytes]) -> None:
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


async def apply_reviewed_media_append(
    session: AsyncSession,
    bundle: ReviewedMediaAppendBundle,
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
    plan = await preview_reviewed_media_append(session, bundle, owner_id=owner_id, lock=True)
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
            resource_id=TECHNOPARK_ID,
            metadata_json={
                "package_sha256": plan.package_sha256,
                "plan_sha256": plan.plan_sha256,
                "target_state_sha256": plan.target_state_sha256,
                "records_scope_sha256": bundle.records_scope_sha256,
                "root_review_sha256": bundle.root_review_sha256,
                "existing_item_rows_unchanged": True,
                "existing_media_history_unchanged": True,
                "historical_actor_foreign_keys_scrubbed": True,
            },
        )
    )
    return plan


async def inspect_reviewed_media_orphan_journal(
    session: AsyncSession,
    bundle: ReviewedMediaAppendBundle,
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
        header.get("package_sha256") != reviewed_media_bundle_sha256(bundle)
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
    if await _receipt(session, metadata, reviewed_media_bundle_sha256(bundle)) is not None:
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
        "package_sha256": reviewed_media_bundle_sha256(bundle),
        "target_identity": expected_target_identity,
        "eligible_for_explicit_manual_removal": eligible,
        "already_missing": missing,
        "automatic_removal_or_adoption_performed": False,
    }
