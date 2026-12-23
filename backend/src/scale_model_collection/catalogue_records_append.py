"""Bounded Owner snapshot append for reviewed Technopark/Bauer records only.

The existing AVD importers remain separate. Existing makers, Items, images and
personal rows are immutable dependencies; this package never imports media.
"""

from __future__ import annotations

import hashlib
import re
from io import BytesIO
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from PIL import Image
from pydantic import Field, model_validator
from sqlalchemy import MetaData, Text, func, insert, literal, select, text
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_ingestion import NormalizedCatalogueCandidate, sha256_json
from scale_model_collection.catalogue_selective_append import (
    ACTOR_FIELDS,
    APPEND_SOURCE_REVISIONS,
    AppendObject,
    AppendPlan,
    AppendSourceRevision,
    AppendTargetRevision,
    SelectiveAppendError,
    StrictModel,
    _install_reserved_objects,
    _owner,
    _reflect,
    _ReservedObjects,
    _validate_assets,
    _validate_portable_data,
    encode_value,
    project_row,
)

TECHNOPARK_ID = UUID("c3cac1d9-86c5-4620-a5a0-d87fc82f6661")
SCALE43_ID = UUID("88ea0fcf-d443-4247-8a78-26f20e11fbf4")
APPROVED_NEW_BRANDS = frozenset(
    {
        "Audi",
        "BMW",
        "Cadillac",
        "Chevrolet",
        "Haval",
        "Infiniti",
        "LADA",
        "Land Rover",
        "Lexus",
        "Mercedes-Benz",
        "Mercedes-Maybach",
    }
)
TABLE_ORDER = (
    "catalogue_manufacturers",
    "catalogue_brands",
    "catalogue_scales",
    "catalogue_series",
    "catalogue_sources",
    "catalogue_ingestion_batches",
    "catalogue_items",
    "catalogue_source_records",
    "catalogue_aliases",
    "catalogue_item_source_links",
    "catalogue_fact_assertions",
    "catalogue_logos",
)
AUDIT_ACTION = "catalogue.records_append.applied"


def reviewed_record_scope_sha256(scope: list[ReviewedRecordIdentity]) -> str:
    """Bind the complete typed disposition/UUID map, independently of row order."""
    rows = [r.model_dump(mode="json") for r in scope]
    return sha256_json(sorted(rows, key=lambda r: (r["source_id"], r["source_record_key"]))).hex()


class ExistingRecordReference(StrictModel):
    table: Literal["catalogue_brands", "catalogue_scales"]
    values: dict[str, Any]


class ExistingMakerBridge(StrictModel):
    id: UUID
    source_values: dict[str, Any]
    target_values: dict[str, Any]
    expected_target_row_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ReviewedRecordIdentity(StrictModel):
    source_id: UUID
    record_id: UUID
    source_record_key: str = Field(min_length=1, max_length=500)
    candidate_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    disposition: Literal["create", "hold", "exclude"]
    new_item_id: UUID | None = None


class RecordsAppendBundle(StrictModel):
    schema_version: Literal["technopark-bauer-records-append-v1"]
    source_revision: AppendSourceRevision
    target_revision: AppendTargetRevision
    root_review_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    approved_record_scope_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    existing_maker: ExistingMakerBridge
    bauer_id: UUID
    series_ids: dict[str, UUID]
    record_scope: list[ReviewedRecordIdentity] = Field(min_length=1, max_length=186)
    references: list[ExistingRecordReference] = Field(default_factory=list, max_length=30)
    rows: dict[str, list[dict[str, Any]]]
    objects: list[AppendObject] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def fixed_scope(self) -> RecordsAppendBundle:
        _validate_portable_data(self.model_dump(mode="json"))
        if set(self.rows) != set(TABLE_ORDER) or sum(map(len, self.rows.values())) > 10000:
            raise ValueError("only the bounded new Catalogue records graph may append")
        bridge = self.existing_maker
        required = {"id", "name", "normalized_name", "editorial_state"}
        if (
            bridge.id != TECHNOPARK_ID
            or set(bridge.source_values) != required
            or set(bridge.target_values) != required
            or bridge.source_values
            != {
                "id": str(TECHNOPARK_ID),
                "name": "Technopark",
                "normalized_name": "technopark",
                "editorial_state": "published",
            }
            or bridge.target_values
            != {
                "id": str(TECHNOPARK_ID),
                "name": "Технопарк",
                "normalized_name": "технопарк",
                "editorial_state": "published",
            }
        ):
            raise ValueError("exact reviewed same-UUID manufacturer name bridge required")
        if self.bauer_id == TECHNOPARK_ID or set(self.series_ids) != {"Autobahn", "Cararama"}:
            raise ValueError("one new Bauer and its two exact Series are required")
        if len(set(self.series_ids.values())) != 2:
            raise ValueError("distinct new Series UUIDs are required")
        for name, rows in self.rows.items():
            ids = [row.get("id") for row in rows]
            if any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
                raise ValueError("new row UUIDs must be explicit and unique per table")
            for row in rows:
                UUID(row["id"])
                if any(row.get(field) is not None for field in ACTOR_FIELDS.get(name, ())):
                    raise ValueError("source user foreign keys must be scrubbed")
        makers = self.rows["catalogue_manufacturers"]
        if (
            len(makers) != 1
            or makers[0].get("id") != str(self.bauer_id)
            or makers[0].get("name") != "Bauer"
            or makers[0].get("normalized_name") != "bauer"
            or makers[0].get("editorial_state") != "published"
        ):
            raise ValueError("only the one new published Bauer maker may append")
        expected_series = {str(value): key for key, value in self.series_ids.items()}
        series = self.rows["catalogue_series"]
        if len(series) != 2 or {row["id"] for row in series} != set(expected_series):
            raise ValueError("Series closure differs from the exact reviewed two")
        for row in series:
            if (
                row.get("manufacturer_id") != str(self.bauer_id)
                or row.get("name") != expected_series[row["id"]]
                or row.get("normalized_name") != expected_series[row["id"]].casefold()
                or row.get("editorial_state") != "published"
                or row.get("is_navigation_container") is not False
            ):
                raise ValueError("new Series must be ordinary published Bauer children")
        new_brands = self.rows["catalogue_brands"]
        if (
            len(new_brands) > 11
            or any(
                row.get("name") not in APPROVED_NEW_BRANDS
                or row.get("normalized_name") != normalize_catalogue_name(row["name"])[1]
                for row in new_brands
            )
            or len({row["normalized_name"] for row in new_brands}) != len(new_brands)
        ):
            raise ValueError("new Brand dictionary rows require exact approved names")
        new_scales = self.rows["catalogue_scales"]
        if len(new_scales) > 1 or any(
            row.get("denominator") != 50 or row.get("display_name") != "1:50" for row in new_scales
        ):
            raise ValueError("only the absent reviewed 1:50 Scale may append")
        ref_ids: set[tuple[str, str]] = set()
        for ref in self.references:
            required = (
                {"id", "name", "normalized_name"}
                if ref.table == "catalogue_brands"
                else {"id", "denominator", "display_name"}
            )
            identity = (ref.table, str(ref.values.get("id")))
            if set(ref.values) != required or identity in ref_ids:
                raise ValueError("existing reference requires exact unique semantic values")
            UUID(str(ref.values["id"]))
            ref_ids.add(identity)
            if ref.table == "catalogue_scales" and (
                ref.values["denominator"] not in {43, 50}
                or ref.values["display_name"] != f"1:{ref.values['denominator']}"
                or ref.values["denominator"] == 43
                and ref.values["id"] != str(SCALE43_ID)
            ):
                raise ValueError("Scale reference differs from reviewed canonical identity")
        new_ref_ids = {
            (name, row["id"])
            for name in ("catalogue_brands", "catalogue_scales")
            for row in self.rows[name]
        }
        if new_ref_ids & ref_ids:
            raise ValueError("existing references cannot also be inserted")
        scope_keys = {(str(row.source_id), row.source_record_key) for row in self.record_scope}
        if self.approved_record_scope_sha256 != reviewed_record_scope_sha256(self.record_scope):
            raise ValueError("approved scope hash must bind the exact typed source/UUID map")
        if len(scope_keys) != len(self.record_scope) or len(
            {r.record_id for r in self.record_scope}
        ) != len(self.record_scope):
            raise ValueError("reviewed source-record identities must be unique")
        creates = [r for r in self.record_scope if r.disposition == "create"]
        if (
            not 1 <= len(creates) <= 129
            or any(
                (row.disposition == "create") != (row.new_item_id is not None)
                for row in self.record_scope
            )
            or len({row.new_item_id for row in creates}) != len(creates)
        ):
            raise ValueError("only individually reviewed creates may receive new Item UUIDs")
        items = self.rows["catalogue_items"]
        item_ids = {str(r.new_item_id) for r in creates}
        if len(items) != len(item_ids) or {row["id"] for row in items} != item_ids:
            raise ValueError("new Item closure differs from reviewed source identities")
        scales = {row["id"]: row["denominator"] for row in new_scales}
        scales.update(
            {
                str(ref.values["id"]): ref.values["denominator"]
                for ref in self.references
                if ref.table == "catalogue_scales"
            }
        )
        brands = {row["id"]: row["name"] for row in new_brands}
        brands.update(
            {
                str(ref.values["id"]): ref.values["name"]
                for ref in self.references
                if ref.table == "catalogue_brands"
            }
        )
        for row in items:
            if (
                row.get("manufacturer_id") not in {str(TECHNOPARK_ID), str(self.bauer_id)}
                or row.get("editorial_state") != "published"
                or row.get("merged_into_id") is not None
                or row.get("deleted_at") is not None
                or row.get("issue_number") is not None
                or row.get("release_date") is not None
                or row.get("scale_id") is not None
                and row["scale_id"] not in scales
                or row.get("brand_id") is not None
                and row["brand_id"] not in brands
            ):
                raise ValueError("unsupported new Item identity or inferred date/issue/reference")
            if row["manufacturer_id"] == str(TECHNOPARK_ID):
                if row.get("series_id") is not None:
                    raise ValueError("Technopark Items retain their exact existing parent")
            elif (
                row.get("series_id") not in expected_series or row.get("article_number") is not None
            ):
                raise ValueError(
                    "Bauer Items require their exact Series and no invented factory SKU"
                )
        source_ids = {row["id"] for row in self.rows["catalogue_sources"]}
        if not 1 <= len(source_ids) <= 2 or any(
            row.get("catalogue_manufacturer_id") not in {str(TECHNOPARK_ID), str(self.bauer_id)}
            or row.get("enabled") is not True
            for row in self.rows["catalogue_sources"]
        ):
            raise ValueError("only enabled reviewed task-local Sources are permitted")
        records = self.rows["catalogue_source_records"]
        if {row["id"] for row in records} != {
            str(row.record_id) for row in self.record_scope
        } or len(records) != len(self.record_scope):
            raise ValueError("source-record closure differs from approved scope")
        if any(str(row.source_id) not in source_ids for row in self.record_scope):
            raise ValueError("scope references an outside Source")
        for name in (
            "catalogue_aliases",
            "catalogue_item_source_links",
            "catalogue_fact_assertions",
        ):
            if any(row.get("catalogue_item_id") not in item_ids for row in self.rows[name]):
                raise ValueError(
                    "existing Items cannot receive new product effects in this package"
                )
        self._validate_logos()
        return self

    def _validate_logos(self) -> None:
        from scale_model_collection.api.catalogue_logos import LogoUploadIntentRequest

        expected = {
            ("manufacturer", str(self.bauer_id)),
            *(("series", str(value)) for value in self.series_ids.values()),
        }
        logos = self.rows["catalogue_logos"]
        targets = [(row.get("target_kind"), row.get("target_key")) for row in logos]
        if (
            len(logos) > 3
            or len(set(targets)) != len(targets)
            or any(t not in expected for t in targets)
        ):
            raise ValueError("logos may target only the new Bauer and its two new Series")
        keys: set[str] = set()
        by_key = {obj.key: obj for obj in self.objects}
        if len(by_key) != len(self.objects):
            raise ValueError("duplicate object key")
        for logo in logos:
            if logo.get("locale_scope") != "default" or logo.get("status") != "active":
                raise ValueError("only settled active shared-default logos may append")
            rights = {
                key: logo.get(key)
                for key in [
                    "target_kind",
                    "target_key",
                    "rights_basis",
                    "source_url",
                    "rights_holder",
                    "author",
                    "usage_context",
                    "legal_note",
                    "public_attribution",
                ]
            }
            rights.update(
                filename=logo["original_filename"],
                media_type=logo["declared_media_type"],
                rights_confirmed=True,
                idempotency_key=str(UUID(int=1)),
                expected_active_logo_id=None,
                expected_content_sha256=logo["content_sha256"]["hex"],
            )
            if "locale_scope" in LogoUploadIntentRequest.model_fields:
                rights["locale_scope"] = "default"
            LogoUploadIntentRequest.model_validate(rights)
            suffix = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(
                str(logo.get("detected_media_type") or "")
            )
            if suffix is None:
                raise ValueError("unsupported logo raster")
            for field, basename in [
                ("original_storage_key", f"original.{suffix}"),
                ("display_storage_key", "display.webp"),
            ]:
                key = f"catalogue-logos/{logo['id']}/{basename}"
                if logo.get(field) != key:
                    raise ValueError("logo key must bind to its reserved new UUID")
                keys.add(key)
            original = by_key.get(logo["original_storage_key"])
            if (
                original is None
                or original.sha256 != logo["content_sha256"]["hex"]
                or original.byte_size != logo.get("byte_size")
                or original.content_type != logo["detected_media_type"]
            ):
                raise ValueError("logo original must match approved metadata")
        if keys != set(by_key):
            raise ValueError("only the exact new logo object closure is permitted")
        if any(
            obj.source_key is None
            or re.fullmatch(
                r"catalogue-logos/operations/[0-9a-f-]{36}/(?:original\.(?:png|jpg|webp)|display\.webp)",
                obj.source_key,
            )
            is None
            for obj in self.objects
        ):
            raise ValueError("logo source-to-target namespace relocation must remain explicit")
        for logo in logos:
            original = by_key[logo["original_storage_key"]]
            display = by_key[logo["display_storage_key"]]
            if (
                str(original.source_key).rsplit("/", 1)[0]
                != str(display.source_key).rsplit("/", 1)[0]
            ):
                raise ValueError("logo source files must come from the same reviewed operation")


def records_bundle_sha256(bundle: RecordsAppendBundle) -> str:
    return sha256_json(bundle.model_dump(mode="json")).hex()


def validate_records_assets(bundle: RecordsAppendBundle, assets: dict[str, bytes]) -> None:
    _validate_assets(bundle, assets)
    by_key = {obj.key: obj for obj in bundle.objects}
    for logo in bundle.rows["catalogue_logos"]:
        obj = by_key[logo["original_storage_key"]]
        with Image.open(BytesIO(assets[obj.asset_path])) as image:
            if image.size != (logo.get("width"), logo.get("height")):
                raise SelectiveAppendError("RECORDS_APPEND_LOGO_DIMENSIONS_CHANGED")


async def records_protected_hashes(
    session: AsyncSession, metadata: MetaData, bundle: RecordsAppendBundle
) -> dict[str, str]:
    """Protect every old row, excluding only this contract's explicit new UUIDs.

    The AVD helper has its own narrower table list and must not be changed for
    Brands/Scales/Series introduced by this separate contract.
    """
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
                table.c.id.notin_([UUID(row["id"]) for row in bundle.rows[name]])
            )
        result[name] = cast(str, await session.scalar(statement))
    return result


def records_project_row(table: Any, row: dict[str, Any]) -> dict[str, Any]:
    value = dict(row)
    if table.name == "catalogue_series" and "is_navigation_container" not in table.c:
        if value.pop("is_navigation_container", None) is not False:
            raise SelectiveAppendError("RECORDS_APPEND_UNSUPPORTED_SERIES_EXTENSION")
    return project_row(table, value)


async def _verify_rows(
    session: AsyncSession, metadata: MetaData, bundle: RecordsAppendBundle
) -> None:
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        for row in rows:
            expected = records_project_row(table, row)
            actual = (
                (await session.execute(select(table).where(table.c.id == expected["id"])))
                .mappings()
                .one_or_none()
            )
            if actual is None or any(actual[key] != value for key, value in expected.items()):
                raise SelectiveAppendError("RECORDS_APPEND_IMPORTED_ROW_CHANGED")


async def _receipt(
    session: AsyncSession, metadata: MetaData, package: str
) -> dict[str, Any] | None:
    table = metadata.tables["audit_events"]
    return next(
        (
            row
            for row in (
                await session.execute(
                    select(table.c.metadata_json).where(table.c.action == AUDIT_ACTION)
                )
            ).scalars()
            if row.get("package_sha256") == package
        ),
        None,
    )


async def _dependencies(
    session: AsyncSession, metadata: MetaData, bundle: RecordsAppendBundle, *, lock: bool
) -> None:
    table = metadata.tables["catalogue_manufacturers"]
    statement = select(table).where(table.c.id == TECHNOPARK_ID)
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).mappings().one_or_none()
    if (
        row is None
        or any(encode_value(row[k]) != v for k, v in bundle.existing_maker.target_values.items())
        or sha256_json({k: encode_value(v) for k, v in row.items()}).hex()
        != bundle.existing_maker.expected_target_row_sha256
    ):
        raise SelectiveAppendError("RECORDS_APPEND_EXISTING_MAKER_CHANGED")
    for ref in bundle.references:
        table = metadata.tables[ref.table]
        row = (
            (await session.execute(select(table).where(table.c.id == UUID(ref.values["id"]))))
            .mappings()
            .one_or_none()
        )
        if row is None or any(encode_value(row[k]) != v for k, v in ref.values.items()):
            raise SelectiveAppendError("RECORDS_APPEND_REFERENCE_CHANGED")


def _foreign_keys(metadata: MetaData, bundle: RecordsAppendBundle) -> None:
    indexed = {
        name: {row["id"]: records_project_row(metadata.tables[name], row) for row in rows}
        for name, rows in bundle.rows.items()
    }
    references = {(ref.table, str(ref.values["id"])) for ref in bundle.references} | {
        ("catalogue_manufacturers", str(TECHNOPARK_ID))
    }
    for name, rows in indexed.items():
        for row in rows.values():
            for fk in metadata.tables[name].foreign_key_constraints:
                elements = list(fk.elements)
                values = [row.get(element.parent.name) for element in elements]
                if any(value is None for value in values):
                    continue
                target = elements[0].column.table.name
                if (
                    len(elements) == 1
                    and elements[0].column.name == "id"
                    and (target, str(values[0])) in references
                ):
                    continue
                if target not in indexed or not any(
                    all(
                        candidate.get(e.column.name) == value
                        for e, value in zip(elements, values, strict=True)
                    )
                    for candidate in indexed[target].values()
                ):
                    raise SelectiveAppendError("RECORDS_APPEND_OUTSIDE_FOREIGN_KEY")


def _reviewed_sources(bundle: RecordsAppendBundle) -> None:
    from scale_model_collection.catalogue_provenance import source_claims

    scope = {str(row.record_id): row for row in bundle.record_scope}
    source_makers = {
        r["id"]: r["catalogue_manufacturer_id"] for r in bundle.rows["catalogue_sources"]
    }
    candidates: dict[str, dict[str, Any]] = {}
    items = {row["id"]: row for row in bundle.rows["catalogue_items"]}
    brands = {row["id"]: row["name"] for row in bundle.rows["catalogue_brands"]}
    brands.update(
        {
            ref.values["id"]: ref.values["name"]
            for ref in bundle.references
            if ref.table == "catalogue_brands"
        }
    )
    scales = {row["id"]: row["denominator"] for row in bundle.rows["catalogue_scales"]}
    scales.update(
        {
            ref.values["id"]: ref.values["denominator"]
            for ref in bundle.references
            if ref.table == "catalogue_scales"
        }
    )
    series = {row["id"]: row["name"] for row in bundle.rows["catalogue_series"]}
    for row in bundle.rows["catalogue_source_records"]:
        entry = scope[row["id"]]
        candidate = row.get("candidate_json")
        expected = {"hex": entry.candidate_sha256}
        if (
            not isinstance(candidate, dict)
            or sha256_json(candidate).hex() != entry.candidate_sha256
            or row.get("candidate_sha256") != expected
            or row.get("source_id") != str(entry.source_id)
            or row.get("source_record_key") != entry.source_record_key
            or row.get("identity_stability") != "snapshot_only"
        ):
            raise SelectiveAppendError("RECORDS_APPEND_SOURCE_IDENTITY_CHANGED")
        facts = NormalizedCatalogueCandidate.model_validate(candidate)
        candidates[row["id"]] = candidate
        if entry.disposition != "create":
            if (
                row.get("target_catalogue_item_id") is not None
                or row.get("applied_at") is not None
                or row.get("status") not in {"needs_review", "ignored", "rejected"}
            ):
                raise SelectiveAppendError("RECORDS_APPEND_HELD_SOURCE_BECAME_CANONICAL")
            if row.get("status") == "needs_review" and any(
                row.get(k) is not None for k in ("reviewed_candidate_sha256", "reviewed_at")
            ):
                raise SelectiveAppendError("RECORDS_APPEND_HELD_SOURCE_REVIEW_CHANGED")
            continue
        if (
            row.get("status") != "applied"
            or row.get("reviewed_candidate_sha256") != expected
            or row.get("reviewed_at") is None
            or row.get("applied_at") is None
            or row.get("target_catalogue_item_id") != str(entry.new_item_id)
        ):
            raise SelectiveAppendError("RECORDS_APPEND_SOURCE_NOT_REVIEWED")
        target = items[str(entry.new_item_id)]
        if source_makers[str(entry.source_id)] != target["manufacturer_id"]:
            raise SelectiveAppendError("RECORDS_APPEND_SOURCE_PARENT_CHANGED")
        maker_names = (
            {"Technopark", "Технопарк"}
            if target["manufacturer_id"] == str(TECHNOPARK_ID)
            else {"Bauer"}
        )
        if (
            facts.manufacturer not in maker_names
            or facts.series != series.get(target.get("series_id"))
            or facts.brand != brands.get(target.get("brand_id"))
            or facts.scale_denominator != scales.get(target.get("scale_id"))
            or any(
                getattr(facts, key) != target.get(key)
                for key in (
                    "name",
                    "article_number",
                    "issue_number",
                    "prototype_model",
                    "colour_name",
                    "release_date",
                )
            )
        ):
            raise SelectiveAppendError("RECORDS_APPEND_SOURCE_FACTS_CHANGED")
    links: set[str] = set()
    for row in bundle.rows["catalogue_item_source_links"]:
        linked_entry = scope.get(str(row.get("last_applied_record_id")))
        if (
            linked_entry is None
            or linked_entry.disposition != "create"
            or row.get("catalogue_item_id") != str(linked_entry.new_item_id)
            or row.get("source_id") != str(linked_entry.source_id)
            or row.get("source_record_key") != linked_entry.source_record_key
            or row.get("first_seen_record_id") != str(linked_entry.record_id)
            or row.get("latest_seen_record_id") != str(linked_entry.record_id)
            or str(linked_entry.record_id) in links
        ):
            raise SelectiveAppendError("RECORDS_APPEND_LINK_PROVENANCE_CHANGED")
        links.add(str(linked_entry.record_id))
    if links != {str(r.record_id) for r in bundle.record_scope if r.disposition == "create"}:
        raise SelectiveAppendError("RECORDS_APPEND_LINK_PROVENANCE_CHANGED")
    for row in bundle.rows["catalogue_fact_assertions"]:
        asserted_entry = scope.get(str(row.get("source_record_id")))
        if (
            asserted_entry is None
            or asserted_entry.disposition != "create"
            or row.get("catalogue_item_id") != str(asserted_entry.new_item_id)
            or row.get("original_catalogue_item_id") != str(asserted_entry.new_item_id)
            or row.get("contribution_id") is not None
            or row.get("value_sha256") != {"hex": sha256_json(row["value_json"]).hex()}
            or row.get("evidence_status") not in {"supported", "conflicting"}
            or (row.get("fact_key"), row.get("value_json"))
            not in source_claims(candidates[str(asserted_entry.record_id)])
        ):
            raise SelectiveAppendError("RECORDS_APPEND_FACT_PROVENANCE_CHANGED")


async def preview_records_append(
    session: AsyncSession, bundle: RecordsAppendBundle, *, owner_id: UUID, lock: bool = False
) -> AppendPlan:
    if (
        await session.scalar(text("SELECT version_num FROM alembic_version"))
        != bundle.target_revision
    ):
        raise SelectiveAppendError("RECORDS_APPEND_TARGET_SCHEMA_CHANGED")
    metadata = await _reflect(session, [])
    await _owner(session, metadata, owner_id, lock=lock)
    await _dependencies(session, metadata, bundle, lock=lock)
    package = records_bundle_sha256(bundle)
    previous = await _receipt(session, metadata, package)
    if previous is not None:
        await _verify_rows(session, metadata, bundle)
        return AppendPlan(
            package,
            previous["plan_sha256"],
            sum(map(len, bundle.rows.values())),
            True,
            previous["target_state_sha256"],
        )
    for name, rows in bundle.rows.items():
        table = metadata.tables[name]
        if rows and await session.scalar(
            select(table.c.id).where(table.c.id.in_([UUID(row["id"]) for row in rows])).limit(1)
        ):
            raise SelectiveAppendError("RECORDS_APPEND_UUID_COLLISION")
    # Semantic uniqueness remains strict; a concurrent dictionary/maker/Series
    # creation cannot be silently adopted even when its spelling agrees.
    for name, columns in (
        ("catalogue_manufacturers", ["normalized_name"]),
        ("catalogue_brands", ["normalized_name"]),
        ("catalogue_scales", ["denominator"]),
        ("catalogue_series", ["manufacturer_id", "normalized_name"]),
        ("catalogue_sources", ["source_key"]),
    ):
        table = metadata.tables[name]
        for row in bundle.rows[name]:
            projected = records_project_row(table, row)
            if await session.scalar(
                select(table.c.id).where(*(table.c[k] == projected[k] for k in columns)).limit(1)
            ):
                raise SelectiveAppendError("RECORDS_APPEND_SEMANTIC_COLLISION")
    # Article codes alone are never identity. An identical complete existing
    # product fact tuple, however, requires an explicit identity review rather
    # than a second UUID from this append-only boundary.
    item_table = metadata.tables["catalogue_items"]
    identity_fields = (
        "manufacturer_id",
        "series_id",
        "normalized_name",
        "article_number",
        "issue_number",
        "brand_id",
        "scale_id",
        "prototype_model",
        "colour_name",
    )
    for row in bundle.rows["catalogue_items"]:
        projected = records_project_row(item_table, row)
        if await session.scalar(
            select(item_table.c.id)
            .where(
                *(item_table.c[key].is_not_distinct_from(projected[key]) for key in identity_fields)
            )
            .limit(1)
        ):
            raise SelectiveAppendError("RECORDS_APPEND_EXISTING_PRODUCT_IDENTITY")
    _foreign_keys(metadata, bundle)
    _reviewed_sources(bundle)
    state = sha256_json(await records_protected_hashes(session, metadata, bundle)).hex()
    plan = sha256_json(
        {
            "package": package,
            "owner": str(owner_id),
            "revision": bundle.target_revision,
            "target_state_sha256": state,
        }
    ).hex()
    return AppendPlan(package, plan, sum(map(len, bundle.rows.values())), False, state)


async def apply_records_append(
    session: AsyncSession,
    bundle: RecordsAppendBundle,
    *,
    owner_id: UUID,
    expected_plan_sha256: str,
    storage: Any,
    assets: dict[str, bytes],
    journal_path: Path,
    target_identity: dict[str, str],
) -> AppendPlan:
    validate_records_assets(bundle, assets)
    if set(target_identity) != {"environment", "database", "bucket"} or not all(
        target_identity.values()
    ):
        raise SelectiveAppendError("RECORDS_APPEND_EXACT_TARGET_IDENTITY_REQUIRED")
    _validate_portable_data(target_identity)
    if await session.scalar(text("SHOW transaction_isolation")) != "read committed":
        raise SelectiveAppendError("RECORDS_APPEND_READ_COMMITTED_REQUIRED")
    plan = await preview_records_append(session, bundle, owner_id=owner_id, lock=True)
    if plan.plan_sha256 != expected_plan_sha256:
        raise SelectiveAppendError("RECORDS_APPEND_PLAN_CHANGED")
    if plan.already_applied:
        for obj in bundle.objects:
            body = await storage.get(key=obj.key)
            if len(body) != obj.byte_size or hashlib.sha256(body).hexdigest() != obj.sha256:
                raise SelectiveAppendError("RECORDS_APPEND_COMMITTED_OBJECT_CHANGED")
        return plan
    metadata = await _reflect(session, [])
    before = await records_protected_hashes(session, metadata, bundle)
    if sha256_json(before).hex() != plan.target_state_sha256:
        raise SelectiveAppendError("RECORDS_APPEND_PLAN_CHANGED")
    for name in TABLE_ORDER:
        table = metadata.tables[name]
        for row in bundle.rows[name]:
            await session.execute(insert(table).values(**records_project_row(table, row)))
    await _verify_rows(session, metadata, bundle)
    await _install_reserved_objects(
        session, bundle, plan, _ReservedObjects(storage, assets, journal_path, target_identity)
    )
    if await records_protected_hashes(session, metadata, bundle) != before:
        raise SelectiveAppendError("RECORDS_APPEND_EXISTING_DATA_CHANGED")
    await session.execute(
        insert(metadata.tables["audit_events"]).values(
            id=uuid4(),
            actor_user_id=owner_id,
            action=AUDIT_ACTION,
            resource_type="catalogue_records_transfer_bundle",
            resource_id=bundle.bauer_id,
            metadata_json={
                "package_sha256": plan.package_sha256,
                "plan_sha256": plan.plan_sha256,
                "target_state_sha256": plan.target_state_sha256,
                "root_review_sha256": bundle.root_review_sha256,
                "approved_record_scope_sha256": bundle.approved_record_scope_sha256,
                "existing_data_unchanged": True,
                "historical_actor_foreign_keys_scrubbed": True,
            },
        )
    )
    return plan


async def ensure_source_record_brands(
    session: AsyncSession,
    *,
    owner_id: UUID,
    names: list[str],
    root_review_sha256: str,
    expected_database: str,
) -> dict[str, UUID]:
    """Explicit local-only dictionary preparation using the existing domain resolver.

    This is not a target-import option or an auth/session route. The authorized
    local host operator supplies its exact reviewed names and real active Owner.
    Existing dictionary names/UUIDs are never renamed or reassigned.
    """
    import re

    from scale_model_collection.catalogue_domain import CatalogueMutationService
    from scale_model_collection.models import CatalogueBrand

    if (
        not expected_database.endswith("_test")
        or await session.scalar(text("SELECT current_database()")) != expected_database
        or await session.scalar(text("SELECT version_num FROM alembic_version"))
        not in APPEND_SOURCE_REVISIONS
        or not re.fullmatch("[0-9a-f]{64}", root_review_sha256)
        or len(names) != len(set(names))
        or not set(names) <= APPROVED_NEW_BRANDS
    ):
        raise SelectiveAppendError("RECORDS_SOURCE_DICTIONARY_EXACT_REVIEWED_TEST_TARGET_REQUIRED")
    metadata = await _reflect(session, [])
    await _owner(session, metadata, owner_id, lock=True)
    mutation = CatalogueMutationService(session)
    result: dict[str, UUID] = {}
    created = []
    for name in sorted(names):
        normalized = normalize_catalogue_name(name)[1]
        previous = await session.scalar(
            select(CatalogueBrand).where(CatalogueBrand.normalized_name == normalized)
        )
        row = await mutation.resolve_or_create_brand(name)
        if row.name != name:
            raise SelectiveAppendError("RECORDS_SOURCE_DICTIONARY_EXISTING_SPELLING_CHANGED")
        result[name] = row.id
        if previous is None:
            created.append(name)
    await session.execute(
        insert(metadata.tables["audit_events"]).values(
            id=uuid4(),
            actor_user_id=owner_id,
            action="catalogue.records_source_dictionary.prepared",
            resource_type="catalogue_dictionary",
            resource_id=owner_id,
            metadata_json={
                "root_review_sha256": root_review_sha256,
                "requested_names": sorted(names),
                "created_names": created,
                "existing_dictionary_rows_unchanged": True,
            },
        )
    )
    return result
