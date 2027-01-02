"""Owner-authorized append of a frozen new AVD Catalogue snapshot.

No existing canonical row is updated. This is the narrow snapshot-import
boundary documented in CATALOGUE_SELECTIVE_APPEND_CONTRACT.md, not an HTTP
session, restore, ordinary account import or media-review shortcut.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any, Literal, Protocol, cast, get_args
from uuid import UUID, uuid4

from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import MetaData, Table, Text, func, insert, literal, select, text
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.sqltypes import Date, DateTime, LargeBinary, Numeric, Uuid

from scale_model_collection.catalogue_ingestion import NormalizedCatalogueCandidate, sha256_json
from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.models import CatalogueMedia
from scale_model_collection.storage import S3ObjectStorage, StorageNotFound, StorageVersionMismatch

# 0099 through 0101 retain the 0089 Catalogue and audit schema. Private photo framing is
# outside the export and still covered by complete protected-row fingerprints.
# Source and target must each name an exact reviewed revision.
AppendSourceRevision = Literal[
    "20261213_0086",
    "20261221_0087",
    "20261222_0088",
    "20261223_0089",
    "20261230_0099",
    "20261230_0100",
    "20270102_0101",
]
AppendTargetRevision = Literal["20261117_0080", AppendSourceRevision]
APPEND_SOURCE_REVISIONS = get_args(AppendSourceRevision)

TABLE_ORDER = (
    "catalogue_manufacturers",
    "catalogue_sources",
    "catalogue_ingestion_batches",
    "catalogue_items",
    "catalogue_source_records",
    "catalogue_aliases",
    "catalogue_item_source_links",
    "catalogue_fact_assertions",
    "catalogue_media",
    "catalogue_media_derivatives",
    "catalogue_item_media_selections",
    "catalogue_item_media_decisions",
    "catalogue_media_item_publications",
    "catalogue_logos",
)
ACTOR_FIELDS = {
    "catalogue_media": ("submitter_user_id", "reviewer_user_id"),
    "catalogue_item_media_selections": ("selected_by_user_id",),
    "catalogue_item_media_decisions": ("reviewer_user_id",),
    "catalogue_media_item_publications": ("actor_user_id",),
    "catalogue_logos": ("uploaded_by_user_id", "disabled_by_user_id"),
}
# Only reviewed, semantically empty extensions may project to schema0080.
PROJECTABLE_DEFAULTS = {
    ("catalogue_logos", "locale_scope"): "default",
    ("catalogue_manufacturers", "navigation_label_ru"): None,
    ("catalogue_manufacturers", "navigation_label_en"): None,
}
PROTECTED_TABLES = (
    "users",
    "sessions",
    "collections",
    "collection_items",
    "wishlist_items",
    "media",
)


class SelectiveAppendError(ValueError):
    pass


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _validate_portable_data(value: Any, *, key: str = "") -> None:
    """Reject accidentally exported credentials, private paths and account locators."""
    if key.casefold() in {
        "password",
        "access_token",
        "refresh_token",
        "session_token",
        "cookie",
        "email",
    }:
        raise ValueError("private account or credential field")
    if isinstance(value, dict):
        for child_key, child in value.items():
            _validate_portable_data(child, key=str(child_key))
    elif isinstance(value, list):
        for child in value:
            _validate_portable_data(child, key=key)
    elif isinstance(value, str):
        if any(
            part in value for part in ("/Users/", "/home/", "/" + "tmp/", "file://", "plugin://")
        ):
            raise ValueError("private local path")
        if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", value) or any(
            part in value.casefold()
            for part in ("x-amz-signature=", "x-amz-credential=", "awsaccesskeyid=")
        ):
            raise ValueError("private contact or signed credential URL")
        if key == "operator_ref" and re.search(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value, re.IGNORECASE
        ):
            raise ValueError("source account identifier must be redacted")
        if key == "operator_ref":
            try:
                UUID(value)
            except ValueError:
                pass
            else:
                raise ValueError("source account identifier must be redacted")


class AppendObject(StrictModel):
    key: str = Field(min_length=1, max_length=500)
    source_key: str | None = Field(default=None, max_length=500)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    byte_size: int = Field(gt=0, le=25 * 1024 * 1024)
    content_type: str
    asset_path: str

    @model_validator(mode="after")
    def portable(self) -> AppendObject:
        for path in (self.key, self.asset_path, *([self.source_key] if self.source_key else [])):
            value = PurePosixPath(path)
            if value.is_absolute() or ".." in value.parts or "\\" in path or str(value) != path:
                raise ValueError("unsafe object path")
        if not self.content_type.startswith("image/"):
            raise ValueError("only Catalogue raster objects are transferable")
        return self


class AppendRowsSnapshot(Protocol):
    @property
    def rows(self) -> dict[str, list[dict[str, Any]]]: ...


class AppendObjectSnapshot(Protocol):
    @property
    def objects(self) -> list[AppendObject]: ...


class ReservedAppendSnapshot(AppendRowsSnapshot, AppendObjectSnapshot, Protocol):
    @property
    def source_revision(self) -> str: ...

    @property
    def target_revision(self) -> str: ...


class ExistingReference(StrictModel):
    table: Literal["catalogue_brands", "catalogue_scales"]
    values: dict[str, Any]


class SelectiveAppendBundle(StrictModel):
    schema_version: Literal["avd-selective-append-v1"]
    source_revision: AppendSourceRevision
    target_revision: AppendTargetRevision
    root_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manufacturer_id: UUID
    sku_to_item_id: dict[str, UUID] = Field(min_length=1, max_length=625)
    unpublished_source_skus: set[str] = Field(default_factory=set, max_length=625)
    rows: dict[str, list[dict[str, Any]]]
    references: list[ExistingReference] = Field(default_factory=list)
    objects: list[AppendObject] = Field(default_factory=list, max_length=2502)

    @model_validator(mode="after")
    def closed_scope(self) -> SelectiveAppendBundle:
        _validate_portable_data(self.model_dump(mode="json"))
        reference_keys = set()
        for reference in self.references:
            required = (
                {"id", "name", "normalized_name"}
                if reference.table == "catalogue_brands"
                else {"id", "denominator", "display_name"}
            )
            if not required.issubset(reference.values):
                raise ValueError("reference semantic snapshot is incomplete")
            identity = (reference.table, reference.values["id"])
            if identity in reference_keys:
                raise ValueError("duplicate reference snapshot")
            reference_keys.add(identity)
        if set(self.rows) - set(TABLE_ORDER):
            raise ValueError("non-Catalogue or unsupported table")
        if sum(map(len, self.rows.values())) > 30000:
            raise ValueError("snapshot exceeds bounded AVD scope")
        if len(set(self.sku_to_item_id.values())) != len(self.sku_to_item_id):
            raise ValueError("duplicate canonical Item UUID")
        if (
            self.unpublished_source_skus & set(self.sku_to_item_id)
            or len(self.unpublished_source_skus) + len(self.sku_to_item_id) > 625
        ):
            raise ValueError("held sources must not have a canonical Item")
        if len({s.casefold().strip() for s in self.sku_to_item_id}) != len(self.sku_to_item_id):
            raise ValueError("duplicate full SKU")
        if any(not s.strip() or s != s.strip() for s in self.sku_to_item_id):
            raise ValueError("invalid full SKU")
        for table, rows in self.rows.items():
            ids = [row.get("id") for row in rows]
            if any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
                raise ValueError("missing or duplicate row UUID")
            for row in rows:
                UUID(row["id"])
                for key in ACTOR_FIELDS.get(table, ()):
                    if row.get(key) is not None:
                        raise ValueError("source account foreign keys must be scrubbed")
        makers = self.rows.get("catalogue_manufacturers", [])
        if len(makers) != 1 or makers[0].get("id") != str(self.manufacturer_id):
            raise ValueError("exactly one new manufacturer is required")
        if (
            makers[0].get("normalized_name") != "avd models"
            or makers[0].get("name") != "AVD Models"
        ):
            raise ValueError("snapshot is restricted to AVD Models")
        items = self.rows.get("catalogue_items", [])
        scale_refs = {
            str(reference.values.get("id")): reference.values
            for reference in self.references
            if reference.table == "catalogue_scales"
        }
        if {row["id"] for row in items} != {str(value) for value in self.sku_to_item_id.values()}:
            raise ValueError("Item closure differs from the reviewed scope")
        for row in items:
            if scale_refs.get(str(row.get("scale_id")), {}).get("denominator") != 43:
                raise ValueError("AVD scope requires the exact existing 1:43 scale reference")
            if any(
                row.get(key) is not None for key in ("issue_number", "colour_name", "release_date")
            ):
                raise ValueError("unestablished issue/paint/date must remain absent")
            if row.get("manufacturer_id") != str(self.manufacturer_id):
                raise ValueError("cross-manufacturer Item")
            if row.get("series_id") is not None or row.get("merged_into_id") is not None:
                raise ValueError("AVD append cannot import Series or merged identities")
            article = row.get("article_number")
            if not isinstance(article, str) or self.sku_to_item_id.get(article) != UUID(row["id"]):
                raise ValueError("full SKU does not identify its exact reviewed Item")
        item_ids = {row["id"] for row in items}
        for table, rows in self.rows.items():
            for row in rows:
                for key in (
                    "catalogue_item_id",
                    "target_catalogue_item_id",
                    "original_catalogue_item_id",
                ):
                    if row.get(key) is not None and row[key] not in item_ids:
                        raise ValueError("outside-Item relationship")
                if table == "catalogue_sources" and row.get("catalogue_manufacturer_id") not in {
                    None,
                    str(self.manufacturer_id),
                }:
                    raise ValueError("outside-manufacturer source")
        evidenced_ids = {
            row.get("target_catalogue_item_id")
            for row in self.rows.get("catalogue_source_records", [])
            if row.get("target_catalogue_item_id") is not None
        }
        if evidenced_ids != item_ids:
            raise ValueError("every Item requires its own source provenance")
        self._validate_media_closure(item_ids)
        return self

    def _validate_media_closure(self, item_ids: set[str]) -> None:
        media = self.rows.get("catalogue_media", [])
        if len(media) > 625:
            raise ValueError("too many media rows")
        media_ids = {row["id"] for row in media}
        object_keys: set[str] = set()
        for row in media:
            if (
                row.get("processing_status") != "approved"
                or row.get("catalogue_item_id") not in item_ids
            ):
                raise ValueError("only approved Item-local media may transfer")
            if (
                row.get("content_kind") != "prototype_illustration"
                or row.get("rights_basis") != "generated"
            ):
                raise ValueError("AVD package contains only provided prototype illustrations")
            if row.get("illustration_job_id") is not None:
                raise ValueError("factory jobs require their own reviewed transfer closure")
            expected = f"catalogue-media/originals/{row['id']}/original"
            if row.get("original_storage_key") != expected:
                raise ValueError("unexpected original object key")
            object_keys.add(expected)
        derivative_kinds: dict[str, set[str]] = {}
        for row in self.rows.get("catalogue_media_derivatives", []):
            media_id, kind = row.get("catalogue_media_id"), row.get("kind")
            if (
                not isinstance(media_id, str)
                or media_id not in media_ids
                or kind not in {"thumbnail", "gallery", "detail"}
            ):
                raise ValueError("outside media derivative")
            expected = f"catalogue-media/derivatives/{media_id}/v1/{kind}.webp"
            if row.get("storage_key") != expected:
                raise ValueError("unexpected derivative key")
            object_keys.add(expected)
            derivative_kinds.setdefault(media_id, set()).add(kind)
        if any(
            derivative_kinds.get(media_id) != {"thumbnail", "gallery", "detail"}
            for media_id in media_ids
        ):
            raise ValueError("each media needs all three derivatives")
        for table in (
            "catalogue_item_media_selections",
            "catalogue_item_media_decisions",
            "catalogue_media_item_publications",
        ):
            for row in self.rows.get(table, []):
                if (
                    row.get("catalogue_media_id") not in media_ids
                    or row.get("illustration_attempt_id") is not None
                ):
                    raise ValueError("outside media selection/decision/publication")
        logos = self.rows.get("catalogue_logos", [])
        if len(logos) > 1:
            raise ValueError("only one shared default logo may transfer")
        for logo in logos:
            # Reuse the normal command's pure validation contract; this does not
            # create an intent, operation, actor, HTTP session or historical review.
            from scale_model_collection.api.catalogue_logos import LogoUploadIntentRequest

            logo_rights_payload = {
                **{
                    key: logo.get(key)
                    for key in (
                        "target_kind",
                        "target_key",
                        "rights_basis",
                        "source_url",
                        "rights_holder",
                        "author",
                        "usage_context",
                        "legal_note",
                        "public_attribution",
                    )
                },
                "locale_scope": logo.get("locale_scope", "default"),
                "filename": logo.get("original_filename"),
                "media_type": logo.get("detected_media_type"),
                "rights_confirmed": True,
                "idempotency_key": logo["id"],
                "expected_active_logo_id": None,
                "expected_content_sha256": (logo.get("content_sha256") or {}).get("hex"),
            }
            if "locale_scope" not in LogoUploadIntentRequest.model_fields:
                # Schema0080's deployed pure rights contract predates this default-only extension.
                del logo_rights_payload["locale_scope"]
            LogoUploadIntentRequest.model_validate(logo_rights_payload)
            if logo.get("locale_scope", "default") != "default" or logo.get("status") != "active":
                raise ValueError("only a settled shared default logo may transfer")
            if logo.get("target_kind") != "manufacturer" or logo.get("target_key") != str(
                self.manufacturer_id
            ):
                raise ValueError("outside manufacturer logo")
            suffix = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(
                str(logo.get("detected_media_type") or "")
            )
            if suffix is None:
                raise ValueError("unsupported logo raster type")
            for field, basename in (
                ("original_storage_key", f"original.{suffix}"),
                ("display_storage_key", "display.webp"),
            ):
                value = logo.get(field)
                if value != f"catalogue-logos/{logo['id']}/{basename}":
                    raise ValueError("logo object must bind to its reserved logo UUID")
                object_keys.add(value)
        by_key = {obj.key: obj for obj in self.objects}
        for candidate_object in self.objects:
            if candidate_object.key.startswith("catalogue-logos/"):
                if (
                    candidate_object.source_key is None
                    or re.fullmatch(
                        r"catalogue-logos/operations/[0-9a-f-]{36}/(original\.(png|jpg|webp)|display\.webp)",
                        candidate_object.source_key,
                    )
                    is None
                ):
                    raise ValueError("logo relocation requires exact original source key")
            elif (
                candidate_object.source_key is not None
                and candidate_object.source_key != candidate_object.key
            ):
                raise ValueError("only the shared logo namespace may relocate")
        for row in logos:
            obj = by_key.get(row["original_storage_key"])
            if (
                obj is None
                or row.get("content_sha256") != {"hex": obj.sha256}
                or row.get("byte_size") != obj.byte_size
                or row.get("detected_media_type") != obj.content_type
            ):
                raise ValueError("logo original is not bound to approved bytes")
        for row in media:
            obj = by_key.get(row["original_storage_key"])
            if (
                obj is None
                or row.get("content_sha256") != {"hex": obj.sha256}
                or row.get("byte_size") != obj.byte_size
            ):
                raise ValueError("original object is not bound to approved media bytes")
        for row in self.rows.get("catalogue_media_derivatives", []):
            obj = by_key.get(row["storage_key"])
            if (
                obj is None
                or row.get("byte_size") != obj.byte_size
                or row.get("media_type") != obj.content_type
            ):
                raise ValueError("derivative object metadata changed")
        if (
            len({o.key for o in self.objects}) != len(self.objects)
            or {o.key for o in self.objects} != object_keys
        ):
            raise ValueError("object manifest is not the exact owned storage closure")


def bundle_sha256(bundle: SelectiveAppendBundle) -> str:
    value = bundle.model_dump(mode="json")
    value["unpublished_source_skus"] = sorted(bundle.unpublished_source_skus)
    return sha256_json(value).hex()


def encode_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"hex": value.hex()}
    if isinstance(value, UUID | date | datetime | Decimal):
        return str(value)
    return value


def project_row(table: Table, row: dict[str, Any]) -> dict[str, Any]:
    """Version-aware projection with no arbitrary dropped fields/default invention."""
    result = dict(row)
    for key in set(result) - set(table.columns.keys()):
        expected = PROJECTABLE_DEFAULTS.get((table.name, key), object())
        if result[key] != expected:
            raise SelectiveAppendError("APPEND_UNSUPPORTED_SOURCE_FIELD")
        del result[key]
    for column in table.columns:
        key = column.name
        if key not in result:
            if not column.nullable and column.server_default is None:
                raise SelectiveAppendError("APPEND_REQUIRED_TARGET_FIELD_MISSING")
            continue
        value = result[key]
        if value is None:
            if not column.nullable:
                raise SelectiveAppendError("APPEND_REQUIRED_TARGET_FIELD_NULL")
            continue
        try:
            if isinstance(column.type, LargeBinary):
                if not isinstance(value, dict) or set(value) != {"hex"}:
                    raise ValueError("binary value must be explicit")
                result[key] = bytes.fromhex(value["hex"])
            elif isinstance(column.type, Uuid):
                result[key] = UUID(value)
            elif isinstance(column.type, DateTime):
                result[key] = datetime.fromisoformat(value)
            elif isinstance(column.type, Date):
                result[key] = date.fromisoformat(value)
            elif isinstance(column.type, Numeric):
                result[key] = Decimal(value)
        except (ValueError, TypeError) as exc:
            raise SelectiveAppendError("APPEND_INVALID_TYPED_VALUE") from exc
    return result


@dataclass(frozen=True)
class AppendPlan:
    package_sha256: str
    plan_sha256: str
    row_count: int
    already_applied: bool
    target_state_sha256: str


async def _reflect(session: AsyncSession, names: list[str]) -> MetaData:
    metadata = MetaData()
    connection = await session.connection()
    # Only fixed tables are importable; the rest are reflected solely for
    # server-side invariant digests, including private child/account tables.
    del names
    await connection.run_sync(lambda sync: metadata.reflect(bind=sync))
    return metadata


async def _owner(
    session: AsyncSession, metadata: MetaData, owner_id: UUID, *, lock: bool = False
) -> None:
    users = metadata.tables["users"]
    statement = select(users.c.is_owner_admin, users.c.status, users.c.deleted_at).where(
        users.c.id == owner_id
    )
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).one_or_none()
    if (
        row is None
        or not row.is_owner_admin
        or row.status != "active"
        or row.deleted_at is not None
    ):
        raise SelectiveAppendError("APPEND_ACTIVE_OWNER_REQUIRED")


async def _receipt(session: AsyncSession, metadata: MetaData, digest: str) -> dict[str, Any] | None:
    audit = metadata.tables["audit_events"]
    rows = (
        await session.execute(
            select(audit.c.metadata_json).where(
                audit.c.action == "catalogue.selective_append.applied"
            )
        )
    ).scalars()
    return next((row for row in rows if row.get("package_sha256") == digest), None)


def _validate_foreign_key_closure(metadata: MetaData, bundle: SelectiveAppendBundle) -> None:
    by_table = {
        name: [project_row(metadata.tables[name], row) for row in rows]
        for name, rows in bundle.rows.items()
    }
    for name, rows in by_table.items():
        table = metadata.tables[name]
        for constraint in table.foreign_key_constraints:
            pairs = [(element.parent.name, element.column.name) for element in constraint.elements]
            target_name = next(iter(constraint.elements)).column.table.name
            for row in rows:
                values = tuple(row.get(left) for left, _right in pairs)
                if any(value is None for value in values):
                    continue
                if target_name in {"catalogue_brands", "catalogue_scales"}:
                    continue  # Explicit dependency snapshots are checked against the target.
                targets = by_table.get(target_name, [])
                if not any(
                    tuple(candidate.get(right) for _left, right in pairs) == values
                    for candidate in targets
                ):
                    raise SelectiveAppendError("APPEND_FOREIGN_KEY_OUTSIDE_PACKAGE")


async def preview_append(
    session: AsyncSession, bundle: SelectiveAppendBundle, *, owner_id: UUID
) -> AppendPlan:
    revision = await session.scalar(text("SELECT version_num FROM alembic_version"))
    if revision != bundle.target_revision:
        raise SelectiveAppendError("APPEND_TARGET_SCHEMA_CHANGED")
    names = [
        *TABLE_ORDER,
        *PROTECTED_TABLES,
        "audit_events",
        "catalogue_brands",
        "catalogue_scales",
    ]
    metadata = await _reflect(session, list(dict.fromkeys(names)))
    await _owner(session, metadata, owner_id)
    digest = bundle_sha256(bundle)
    receipt = await _receipt(session, metadata, digest)
    if receipt is not None:
        if receipt.get("manufacturer_id") != str(bundle.manufacturer_id):
            raise SelectiveAppendError("APPEND_RECEIPT_CONFLICT")
        await _verify_imported_rows(session, metadata, bundle)
        return AppendPlan(
            digest,
            receipt["plan_sha256"],
            sum(map(len, bundle.rows.values())),
            True,
            receipt["target_state_sha256"],
        )
    maker = metadata.tables["catalogue_manufacturers"]
    if await session.scalar(select(maker.c.id).where(maker.c.normalized_name == "avd models")):
        raise SelectiveAppendError("APPEND_MANUFACTURER_ALREADY_EXISTS")
    for table_name, rows in bundle.rows.items():
        table = metadata.tables[table_name]
        for row in rows:
            projected = project_row(table, row)
            if await session.scalar(select(table.c.id).where(table.c.id == projected["id"])):
                raise SelectiveAppendError("APPEND_UUID_ALREADY_EXISTS")
    references: dict[tuple[str, Any], ExistingReference] = {
        (r.table, r.values.get("id")): r for r in bundle.references
    }
    for item in bundle.rows["catalogue_items"]:
        for key, name in (("brand_id", "catalogue_brands"), ("scale_id", "catalogue_scales")):
            if item.get(key) is None:
                continue
            if references.get((name, item[key])) is None:
                raise SelectiveAppendError("APPEND_REFERENCE_SNAPSHOT_MISSING")
    for reference in bundle.references:
        table = metadata.tables[reference.table]
        if set(reference.values) - set(table.columns.keys()) or not reference.values.get("id"):
            raise SelectiveAppendError("APPEND_REFERENCE_INVALID")
        reference_row = (
            (await session.execute(select(table).where(table.c.id == UUID(reference.values["id"]))))
            .mappings()
            .one_or_none()
        )
        if reference_row is None or any(
            encode_value(reference_row[key]) != value for key, value in reference.values.items()
        ):
            raise SelectiveAppendError("APPEND_REFERENCE_CHANGED")
    _validate_foreign_key_closure(metadata, bundle)
    await _validate_fingerprints(session, metadata, bundle, insert_rows=False)
    target_state = sha256_json(await _protected_hashes(session, metadata, bundle)).hex()
    plan_hash = sha256_json(
        {
            "package_sha256": digest,
            "owner_id": str(owner_id),
            "target_revision": revision,
            "target_state_sha256": target_state,
        }
    ).hex()
    return AppendPlan(digest, plan_hash, sum(map(len, bundle.rows.values())), False, target_state)


async def _verify_imported_rows(
    session: AsyncSession, metadata: MetaData, bundle: AppendRowsSnapshot
) -> None:
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        for expected in rows:
            projected = project_row(table, expected)
            actual = (
                (await session.execute(select(table).where(table.c.id == projected["id"])))
                .mappings()
                .one_or_none()
            )
            if actual is None or any(actual[key] != value for key, value in projected.items()):
                raise SelectiveAppendError("APPEND_IMPORTED_ROW_CHANGED")


async def _validate_fingerprints(
    session: AsyncSession, metadata: MetaData, bundle: SelectiveAppendBundle, *, insert_rows: bool
) -> None:
    del insert_rows
    items = {row["id"]: row for row in bundle.rows["catalogue_items"]}
    pending_skus: set[str] = set()
    for source in bundle.rows.get("catalogue_source_records", []):
        candidate = source.get("candidate_json")
        pending = source.get("external_key") in bundle.unpublished_source_skus
        if not isinstance(candidate, dict):
            raise SelectiveAppendError("APPEND_SOURCE_NOT_REVIEWED")
        digest = {"hex": sha256_json(candidate).hex()}
        if pending:
            if (
                source.get("status") != "needs_review"
                or any(
                    source.get(key) is not None
                    for key in (
                        "target_catalogue_item_id",
                        "reviewed_candidate_sha256",
                        "reviewed_at",
                        "applied_at",
                    )
                )
                or source.get("candidate_sha256") != digest
            ):
                raise SelectiveAppendError("APPEND_HELD_SOURCE_BECAME_CANONICAL")
            pending_skus.add(source["external_key"])
        elif source.get("status") != "applied":
            raise SelectiveAppendError("APPEND_SOURCE_NOT_REVIEWED")
        if not pending and (
            source.get("candidate_sha256") != digest
            or source.get("reviewed_candidate_sha256") != digest
            or source.get("reviewed_at") is None
        ):
            raise SelectiveAppendError("APPEND_SOURCE_REVIEW_STALE")
        try:
            facts = NormalizedCatalogueCandidate.model_validate(candidate)
        except ValueError as exc:
            raise SelectiveAppendError("APPEND_SOURCE_FACTS_INVALID") from exc
        if pending:
            if (
                facts.manufacturer != "AVD Models"
                or facts.article_number != source.get("external_key")
                or facts.scale_denominator != 43
            ):
                raise SelectiveAppendError("APPEND_HELD_SOURCE_IDENTITY_CHANGED")
            continue
        target = items.get(source.get("target_catalogue_item_id"))
        if (
            target is None
            or facts.manufacturer != "AVD Models"
            or facts.name != target.get("name")
            or facts.article_number != target.get("article_number")
            or facts.scale_denominator != 43
        ):
            raise SelectiveAppendError("APPEND_SOURCE_IDENTITY_CHANGED")
    if pending_skus != bundle.unpublished_source_skus:
        raise SelectiveAppendError("APPEND_HELD_SOURCE_CLOSURE_MISSING")
    media_table = metadata.tables.get("catalogue_media")
    if media_table is not None:
        for row in bundle.rows.get("catalogue_media", []):
            projected = project_row(media_table, row)
            proxy = SimpleNamespace(**projected)
            if projected.get("review_fingerprint") != review_fingerprint(
                cast(CatalogueMedia, proxy)
            ):
                raise SelectiveAppendError("APPEND_MEDIA_REVIEW_STALE")
    # Full target readiness/public projection is validated after all new rows are
    # present in the same uncommitted transaction, by the existing domain service.


async def _protected_hashes(
    session: AsyncSession, metadata: MetaData, bundle: AppendRowsSnapshot
) -> dict[str, str]:
    result = {}
    for name, table in sorted(metadata.tables.items()):
        if name in {
            "audit_events",
            "background_jobs",
            "auth_rate_limits",
            "alembic_version",
            "worker_instances",
        }:
            continue
        ordering = (
            table.c.id if "id" in table.c else sql_cast(func.to_jsonb(table.table_valued()), Text)
        )
        statement = select(
            func.md5(
                func.coalesce(
                    func.string_agg(
                        sql_cast(func.to_jsonb(table.table_valued()), Text),
                        aggregate_order_by(literal(""), ordering),
                    ),
                    literal(""),
                )
            )
        )
        if name in TABLE_ORDER:
            statement = statement.where(
                table.c.id.notin_([UUID(row["id"]) for row in bundle.rows.get(name, [])])
            )
        result[name] = cast(str, await session.scalar(statement))
    return result


@dataclass(frozen=True)
class AppendObjectReceipt:
    package_sha256: str
    objects_sha256: str


def object_manifest_sha256(bundle: SelectiveAppendBundle) -> str:
    return sha256_json([o.model_dump(mode="json") for o in bundle.objects]).hex()


async def _apply_append(
    session: AsyncSession,
    bundle: SelectiveAppendBundle,
    *,
    owner_id: UUID,
    expected_plan_sha256: str,
    object_receipt: AppendObjectReceipt | None = None,
    reserved_objects: _ReservedObjects | None = None,
) -> AppendPlan:
    """Caller owns one transaction. Objects must already be independently verified."""
    if await session.scalar(text("SHOW transaction_isolation")) != "read committed":
        raise SelectiveAppendError("APPEND_TARGET_READ_COMMITTED_REQUIRED")
    plan = await preview_append(session, bundle, owner_id=owner_id)
    if plan.plan_sha256 != expected_plan_sha256:
        raise SelectiveAppendError("APPEND_PLAN_CHANGED")
    if (
        bundle.objects
        and reserved_objects is None
        and (
            object_receipt is None
            or object_receipt.package_sha256 != plan.package_sha256
            or object_receipt.objects_sha256 != object_manifest_sha256(bundle)
        )
    ):
        raise SelectiveAppendError("APPEND_OBJECT_VERIFICATION_REQUIRED")
    if plan.already_applied:
        return plan
    metadata = await _reflect(
        session,
        list(
            dict.fromkeys(
                [
                    *TABLE_ORDER,
                    *PROTECTED_TABLES,
                    "audit_events",
                    "catalogue_brands",
                    "catalogue_scales",
                ]
            )
        ),
    )
    await _owner(session, metadata, owner_id, lock=True)
    before = await _protected_hashes(session, metadata, bundle)
    if sha256_json(before).hex() != plan.target_state_sha256:
        raise SelectiveAppendError("APPEND_PLAN_CHANGED")
    for name in TABLE_ORDER:
        table = metadata.tables[name]
        for row in bundle.rows.get(name, []):
            await session.execute(insert(table).values(**project_row(table, row)))
    await _verify_imported_rows(session, metadata, bundle)
    # Existing public eligibility checks recompute current rights, bytes,
    # selections, suitability and publication facts; no imported flag suffices.
    if bundle.rows.get("catalogue_media"):
        from scale_model_collection.catalogue_media_review import (
            public_rows_from_cohort_publications,
        )

        media_item_ids = {UUID(row["catalogue_item_id"]) for row in bundle.rows["catalogue_media"]}
        public = await public_rows_from_cohort_publications(
            session, list(media_item_ids), derivative_kind="detail"
        )
        if set(public) != media_item_ids:
            raise SelectiveAppendError("APPEND_PUBLIC_MEDIA_NOT_CURRENT")
    if reserved_objects is not None:
        await _install_reserved_objects(session, bundle, plan, reserved_objects)
    if await _protected_hashes(session, metadata, bundle) != before:
        raise SelectiveAppendError("APPEND_EXISTING_DATA_CHANGED")
    audit = metadata.tables["audit_events"]
    await session.execute(
        insert(audit).values(
            id=uuid4(),
            actor_user_id=owner_id,
            action="catalogue.selective_append.applied",
            resource_type="catalogue_transfer_bundle",
            resource_id=bundle.manufacturer_id,
            metadata_json={
                "package_sha256": plan.package_sha256,
                "plan_sha256": plan.plan_sha256,
                "target_state_sha256": plan.target_state_sha256,
                "manufacturer_id": str(bundle.manufacturer_id),
                "root_review_sha256": bundle.root_review_sha256,
                "historical_actor_foreign_keys_scrubbed": True,
                "existing_data_unchanged": True,
                "object_key_relocations": [
                    {"source_key": obj.source_key, "target_key": obj.key, "sha256": obj.sha256}
                    for obj in bundle.objects
                    if obj.source_key is not None and obj.source_key != obj.key
                ],
            },
        )
    )
    return plan


class DurableAppendJournal:
    """Exclusive 0600 append-only local journal; fsync precedes every object PUT."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.fchmod(self.fd, 0o600)
        parent_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)

    def append(self, value: dict[str, Any]) -> None:
        body = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
        view = memoryview(body)
        while view:
            written = os.write(self.fd, view)
            view = view[written:]
        os.fsync(self.fd)

    def close(self) -> None:
        os.close(self.fd)


@dataclass(frozen=True)
class _ReservedObjects:
    storage: Any
    assets: dict[str, bytes]
    journal_path: Path
    target_identity: dict[str, str]


async def _install_reserved_objects(
    session: AsyncSession,
    bundle: ReservedAppendSnapshot,
    plan: AppendPlan,
    reserved: _ReservedObjects,
) -> None:
    # All complete relational rows and uniqueness reservations exist in this transaction.
    # Normal application writers cannot allocate any of these UUIDs. Privileged direct
    # object-store writers are outside this operator's application concurrency boundary.
    for obj in bundle.objects:
        try:
            await reserved.storage.get(key=obj.key)
        except StorageNotFound:
            continue
        raise SelectiveAppendError("APPEND_RESERVED_OBJECT_ALREADY_EXISTS")
    journal = await asyncio.to_thread(DurableAppendJournal, reserved.journal_path)
    try:
        await asyncio.to_thread(
            journal.append,
            {
                "event": "reserved",
                "package_sha256": plan.package_sha256,
                "plan_sha256": plan.plan_sha256,
                "target_state_sha256": plan.target_state_sha256,
                "target_identity": reserved.target_identity,
                "source_revision": bundle.source_revision,
                "target_revision": bundle.target_revision,
                "transaction_id": str(await session.scalar(text("SELECT txid_current()"))),
                "row_ids": {name: [r["id"] for r in rows] for name, rows in bundle.rows.items()},
            },
        )
        for obj in bundle.objects:
            await asyncio.to_thread(
                journal.append, {"event": "put_intent", **obj.model_dump(mode="json")}
            )
            body = reserved.assets[obj.asset_path]
            await reserved.storage.put(key=obj.key, body=body, content_type=obj.content_type)
            if await reserved.storage.get(key=obj.key) != body:
                raise SelectiveAppendError("APPEND_OBJECT_WRITE_VERIFICATION_FAILED")
            await asyncio.to_thread(
                journal.append, {"event": "put_verified", "key": obj.key, "sha256": obj.sha256}
            )
        # This is deliberately not a committed receipt. Only the DB AuditEvent written
        # in the enclosing transaction proves commit; a crash here requires explicit review.
        await asyncio.to_thread(
            journal.append, {"event": "objects_verified_database_commit_pending"}
        )
    finally:
        await asyncio.to_thread(journal.close)


async def apply_append(
    session: AsyncSession,
    bundle: SelectiveAppendBundle,
    *,
    owner_id: UUID,
    expected_plan_sha256: str,
    object_receipt: AppendObjectReceipt | None = None,
) -> AppendPlan:
    return await _apply_append(
        session,
        bundle,
        owner_id=owner_id,
        expected_plan_sha256=expected_plan_sha256,
        object_receipt=object_receipt,
    )


async def apply_append_with_reserved_objects(
    session: AsyncSession,
    bundle: SelectiveAppendBundle,
    *,
    owner_id: UUID,
    expected_plan_sha256: str,
    storage: Any,
    assets: dict[str, bytes],
    journal_path: Path,
    target_identity: dict[str, str],
) -> AppendPlan:
    """Supported application-reservation path, including S3 providers without conditional PUT.

    Caller must commit exactly this transaction or roll it back. Never commit before
    object installation/readback, and never automatically adopt or delete orphan keys.
    """
    _validate_assets(bundle, assets)
    if set(target_identity) != {"environment", "database", "bucket"} or not all(
        target_identity.values()
    ):
        raise SelectiveAppendError("APPEND_EXACT_TARGET_IDENTITY_REQUIRED")
    _validate_portable_data(target_identity)
    plan = await preview_append(session, bundle, owner_id=owner_id)
    if plan.already_applied:
        receipt = await verify_or_append_objects(
            storage, bundle, assets, install=False, matching_committed_receipt=True
        )
        return await _apply_append(
            session,
            bundle,
            owner_id=owner_id,
            expected_plan_sha256=expected_plan_sha256,
            object_receipt=receipt,
        )
    return await _apply_append(
        session,
        bundle,
        owner_id=owner_id,
        expected_plan_sha256=expected_plan_sha256,
        reserved_objects=_ReservedObjects(storage, assets, journal_path, target_identity),
    )


class ConditionalS3AppendStorage(S3ObjectStorage):
    """Use S3's atomic If-None-Match creation, never a racy HEAD then overwrite."""

    atomic_append_verified = False

    async def verify_atomic_append_capability(self) -> None:
        """Probe only a fresh owned key. Some S3-compatible providers ignore this header."""
        self.atomic_append_verified = False
        key = f"catalogue-transfer-probes/{uuid4()}/conditional-create"
        first, second = b"append-capability-first", b"append-capability-second"
        try:
            await self.get(key=key)
        except StorageNotFound:
            pass
        else:
            raise SelectiveAppendError("APPEND_CAPABILITY_PROBE_KEY_EXISTS")
        created = False
        try:
            await self._put_conditional(
                key=key, body=first, content_type="application/octet-stream"
            )
            created = True
            rejected = False
            try:
                await self._put_conditional(
                    key=key, body=second, content_type="application/octet-stream"
                )
            except StorageVersionMismatch:
                rejected = True
            if not rejected or await self.get(key=key) != first:
                raise SelectiveAppendError("APPEND_ATOMIC_CREATE_UNSUPPORTED")
            self.atomic_append_verified = True
        finally:
            if created and await self.get(key=key) in {first, second}:
                await self.delete(key=key)

    async def _put_conditional(self, *, key: str, body: bytes, content_type: str) -> None:
        await self._call(
            "put_object",
            Bucket=self._bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
            IfNoneMatch="*",
        )

    async def put_if_absent(self, *, key: str, body: bytes, content_type: str) -> None:
        if not self.atomic_append_verified:
            raise SelectiveAppendError("APPEND_ATOMIC_CREATE_NOT_VERIFIED")
        await self._put_conditional(key=key, body=body, content_type=content_type)


def _validate_assets(bundle: AppendObjectSnapshot, assets: dict[str, bytes]) -> None:
    if set(assets) != {o.asset_path for o in bundle.objects}:
        raise SelectiveAppendError("APPEND_OBJECT_ASSET_CLOSURE")
    # Validate all source bytes before installing any object.
    for obj in bundle.objects:
        body = assets[obj.asset_path]
        if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
            raise SelectiveAppendError("APPEND_SOURCE_OBJECT_CHANGED")
        try:
            with Image.open(BytesIO(body)) as raster:
                if Image.MIME.get(raster.format or "") != obj.content_type or not (
                    0 < raster.width <= 10000 and 0 < raster.height <= 10000
                ):
                    raise SelectiveAppendError("APPEND_SOURCE_RASTER_INVALID")
                raster.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise SelectiveAppendError("APPEND_SOURCE_RASTER_INVALID") from exc


async def verify_or_append_objects(
    storage: Any,
    bundle: SelectiveAppendBundle,
    assets: dict[str, bytes],
    *,
    install: bool,
    matching_committed_receipt: bool,
) -> AppendObjectReceipt:
    _validate_assets(bundle, assets)
    if install and bundle.objects and not getattr(storage, "atomic_append_verified", False):
        raise SelectiveAppendError("APPEND_ATOMIC_CREATE_NOT_VERIFIED")
    for obj in bundle.objects:
        body = assets[obj.asset_path]
        if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
            raise SelectiveAppendError("APPEND_SOURCE_OBJECT_CHANGED")
        try:
            existing = await storage.get(key=obj.key)
        except StorageNotFound:
            if not install:
                raise SelectiveAppendError("APPEND_TARGET_OBJECT_MISSING") from None
            if install:
                try:
                    await storage.put_if_absent(
                        key=obj.key, body=body, content_type=obj.content_type
                    )
                except StorageVersionMismatch as exc:
                    raise SelectiveAppendError("APPEND_OBJECT_CONCURRENT_CREATE") from exc
                if await storage.get(key=obj.key) != body:
                    raise SelectiveAppendError("APPEND_OBJECT_WRITE_VERIFICATION_FAILED") from None
            continue
        if existing != body:
            raise SelectiveAppendError("APPEND_EXISTING_OBJECT_CONFLICT")
        if not matching_committed_receipt:
            raise SelectiveAppendError("APPEND_EXISTING_OBJECT_WITHOUT_RECEIPT")
    return AppendObjectReceipt(bundle_sha256(bundle), object_manifest_sha256(bundle))


async def inspect_orphan_journal(
    session: AsyncSession,
    bundle: SelectiveAppendBundle,
    *,
    journal_path: Path,
    storage: Any,
    expected_target_identity: dict[str, str],
) -> dict[str, Any]:
    """Read-only recovery assessment. It never adopts or deletes object-store keys."""

    def read_journal() -> list[dict[str, Any]]:
        if journal_path.is_symlink() or journal_path.stat().st_mode & 0o077:
            raise SelectiveAppendError("APPEND_JOURNAL_NOT_PRIVATE")
        data = journal_path.read_bytes()
        if len(data) > 4 * 1024 * 1024 or not data.endswith(b"\n"):
            raise SelectiveAppendError("APPEND_JOURNAL_INCOMPLETE")
        return [json.loads(line) for line in data.splitlines()]

    records = await asyncio.to_thread(read_journal)
    if not records or records[0].get("event") != "reserved":
        raise SelectiveAppendError("APPEND_JOURNAL_INVALID")
    header = records[0]
    if (
        header.get("package_sha256") != bundle_sha256(bundle)
        or header.get("target_identity") != expected_target_identity
        or header.get("row_ids")
        != {name: [r["id"] for r in rows] for name, rows in bundle.rows.items()}
    ):
        raise SelectiveAppendError("APPEND_JOURNAL_BINDING_CHANGED")
    metadata = await _reflect(session, [*TABLE_ORDER, "audit_events"])
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != bundle.target_revision
    ):
        raise SelectiveAppendError("APPEND_TARGET_SCHEMA_CHANGED")
    if await _receipt(session, metadata, bundle_sha256(bundle)) is not None:
        raise SelectiveAppendError("APPEND_COMMITTED_OBJECTS_NOT_ORPHANS")
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        if await session.scalar(
            select(table.c.id).where(table.c.id.in_([UUID(r["id"]) for r in rows])).limit(1)
        ):
            raise SelectiveAppendError("APPEND_ORPHAN_ROWS_PRESENT")
    objects = {o.key: o for o in bundle.objects}
    intents = [r for r in records[1:] if r.get("event") == "put_intent"]
    if len({r.get("key") for r in intents}) != len(intents) or any(
        r.get("key") not in objects
        or {k: v for k, v in r.items() if k != "event"} != objects[r["key"]].model_dump(mode="json")
        for r in intents
    ):
        raise SelectiveAppendError("APPEND_JOURNAL_OBJECT_SCOPE_CHANGED")
    removable, missing = [], []
    for intent in intents:
        obj = objects[intent["key"]]
        try:
            body = await storage.get(key=obj.key)
        except StorageNotFound:
            missing.append(obj.key)
            continue
        if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
            raise SelectiveAppendError("APPEND_ORPHAN_OBJECT_CHANGED")
        removable.append(obj.key)
    return {
        "package_sha256": bundle_sha256(bundle),
        "target_identity": expected_target_identity,
        "eligible_for_explicit_manual_removal": removable,
        "already_missing": missing,
        "automatic_removal_or_adoption_performed": False,
    }
