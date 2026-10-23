"""Bounded Catalogue reconciliation for six researched DeAgostini series.

The manifest is the authority.  Existing rows are moved by stable UUID, new rows use pinned
UUID5 identities, and no Catalogue media or public-media cohort is touched.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.config import Settings
from scale_model_collection.media_processing import normalize_logo_derivative, process_image
from scale_model_collection.models import (
    AuditEvent,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueLogo,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSource,
    CatalogueSourceRecord,
    CollectionItem,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

SOURCE_KEY = "deagostini.six-series-owner-research-v1"
PARSER_VERSION = "deagostini-six-series-reconciliation-v1"
APPLY_CONFIRMATION = "APPLY_DEAGOSTINI_SIX_SERIES_V1"
ROLLBACK_CONFIRMATION = "ROLLBACK_DEAGOSTINI_SIX_SERIES_V1"


def deterministic_id(kind: str, key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"oma-verstas:deagostini-six-series:{kind}:{key}:v1")


class SourceWorkbook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    classification: Literal["owner_research_seed_not_direct_import"]


class SeriesManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Literal["best", "sport", "militia", "socstran", "specials", "uaz"]
    id: UUID
    sheet: str
    name: str
    display_name_ru: str
    display_name_en: str
    expected_item_count: int = Field(gt=0)
    display_order: int = Field(ge=0)
    logo_filename: str
    logo_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class RecordManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_key: str
    series_id: UUID
    issue_number: str
    name_ru: str
    name_en: str | None
    colour_name: str | None
    evidence_status: Literal["source_found", "review_required"]
    source_url: str
    additional_source_url: str | None
    research_note: str | None
    operation: Literal["create", "reassign"]
    catalogue_item_id: UUID
    previous_series_id: UUID | None
    previous_issue_number: str | None
    operation_reason: str
    research_completion: bool


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["deagostini-six-series-v1"]
    publication_policy_version: Literal["complete-reviewed-series-v1"]
    public_media_activation: Literal[False]
    source_workbook: SourceWorkbook
    manufacturer_id: UUID
    source_series_id: UUID
    series: list[SeriesManifest]
    records: list[RecordManifest]
    deferred: list[dict[str, object]]
    safety: dict[str, object]
    research_sources: list[str]


@dataclass(frozen=True, slots=True)
class Result:
    dry_run: bool
    series_created: int
    items_created: int
    items_reassigned: int
    source_records_created: int
    already_applied: int
    source_series_remaining: int
    total_catalogue_items: int


def load_manifest(path: Path) -> Manifest:
    manifest = Manifest.model_validate_json(path.read_text(encoding="utf-8"))
    series: dict[str, SeriesManifest] = {row.key: row for row in manifest.series}
    if set(series) != {"best", "sport", "militia", "socstran", "specials", "uaz"}:
        raise ValueError("manifest must contain exactly the six approved series")
    if len(manifest.records) != 313:
        raise ValueError("manifest must contain exactly 313 numbered releases")
    issue_keys = [(row.series_key, row.issue_number) for row in manifest.records]
    item_ids = [row.catalogue_item_id for row in manifest.records]
    if len(set(issue_keys)) != len(issue_keys) or len(set(item_ids)) != len(item_ids):
        raise ValueError("manifest contains duplicate issue keys or Catalogue identities")
    for row in manifest.records:
        target = series.get(row.series_key)
        if target is None or target.id != row.series_id:
            raise ValueError(f"{row.series_key}:{row.issue_number}: series identity mismatch")
        if row.operation == "reassign" and (
            row.previous_series_id is None or row.previous_issue_number is None
        ):
            raise ValueError(f"{row.series_key}:{row.issue_number}: previous identity missing")
        if row.operation == "create" and row.catalogue_item_id != deterministic_id(
            "item", f"{row.series_key}:{row.issue_number}"
        ):
            raise ValueError(f"{row.series_key}:{row.issue_number}: unpinned create identity")
    counts = {key: sum(row.series_key == key for row in manifest.records) for key in series}
    if any(counts[row.key] != row.expected_item_count for row in manifest.series):
        raise ValueError("series counts do not match the researched composition")
    creates = sum(row.operation == "create" for row in manifest.records)
    reassigns = sum(row.operation == "reassign" for row in manifest.records)
    if (creates, reassigns) != (156, 157):
        raise ValueError("manifest operation bounds changed")
    if manifest.safety.get("unrestricted_planner_allowed") is not False:
        raise ValueError("manifest must prohibit the unrestricted illustration planner")
    if manifest.public_media_activation is not False:
        raise ValueError("six-series reconciliation must not activate public media")
    return manifest


def _canonical_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


async def _ensure_base_state(session: AsyncSession, manifest: Manifest) -> tuple[UUID, UUID]:
    manufacturer = await session.get(CatalogueManufacturer, manifest.manufacturer_id)
    source_series = await session.get(CatalogueSeries, manifest.source_series_id)
    scale_id = await session.scalar(
        select(CatalogueScale.id).where(CatalogueScale.denominator == 43)
    )
    if manufacturer is None or manufacturer.normalized_name != "deagostini":
        raise ValueError("pinned DeAgostini manufacturer is unavailable")
    if source_series is None or source_series.manufacturer_id != manufacturer.id:
        raise ValueError("pinned source series is unavailable")
    if scale_id is None:
        raise ValueError("1:43 Catalogue scale is unavailable")
    return manufacturer.id, scale_id


async def reconcile(
    session: AsyncSession,
    manifest: Manifest,
    *,
    apply: bool,
    operator_ref: str,
) -> Result:
    manufacturer_id, scale_id = await _ensure_base_state(session, manifest)
    initial_total_items = int(
        await session.scalar(select(func.count()).select_from(CatalogueItem)) or 0
    )
    series_by_key: dict[str, CatalogueSeries] = {}
    source_url_by_series = {
        key: next(row.source_url for row in manifest.records if row.series_key == key)
        for key in {row.key for row in manifest.series}
    }
    series_created = items_created = items_reassigned = source_records_created = already = 0

    for series_def in manifest.series:
        row = await session.get(CatalogueSeries, series_def.id)
        if row is None:
            series_created += 1
            row = CatalogueSeries(
                id=series_def.id,
                manufacturer_id=manufacturer_id,
                name=series_def.name,
                normalized_name=normalize_catalogue_name(series_def.name)[1],
                display_name_ru=series_def.display_name_ru,
                display_name_en=series_def.display_name_en,
                description_ru="Проверенная номерная линия DeAgostini; состав зафиксирован в версии research manifest v1.",
                description_en="A researched DeAgostini numbered line pinned by the versioned v1 manifest.",
                editorial_state="published",
                published_at=utcnow(),
                display_order=series_def.display_order,
                release_state="completed",
                catalogue_completeness="complete",
                expected_item_count=series_def.expected_item_count,
                composition_source_url=source_url_by_series[series_def.key],
                composition_source_note=(
                    "Numbered issue identities are complete for this manifest. Public media remains "
                    "independently fail-closed under complete-reviewed-series-v1."
                ),
                release_date_precision="unknown",
            )
            if apply:
                session.add(row)
                await session.flush([row])
        else:
            expected = (
                row.manufacturer_id,
                row.name,
                row.expected_item_count,
            )
            if expected != (manufacturer_id, series_def.name, series_def.expected_item_count):
                raise ValueError(f"series {series_def.key} conflicts with the pinned manifest")
        series_by_key[series_def.key] = row

    source_id = deterministic_id("source", SOURCE_KEY)
    batch_id = deterministic_id("batch", SOURCE_KEY)
    source = await session.get(CatalogueSource, source_id)
    if source is None and apply:
        source = CatalogueSource(
            id=source_id,
            source_key=SOURCE_KEY,
            name="Owner research: six DeAgostini series v1",
            source_type="structured_file",
            adapter_key=PARSER_VERSION,
            catalogue_manufacturer_id=manufacturer_id,
            locale="ru",
            enabled=False,
        )
        session.add(source)
        await session.flush([source])
        session.add(
            CatalogueIngestionBatch(
                id=batch_id,
                source_id=source_id,
                request_key=SOURCE_KEY,
                status="closed",
                parser_version=PARSER_VERSION,
                started_at=utcnow(),
                completed_at=utcnow(),
                snapshot_sha256=bytes.fromhex(manifest.source_workbook.sha256),
                snapshot_media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                discovered_count=len(manifest.records),
                approved_count=len(manifest.records),
                applied_count=len(manifest.records),
            )
        )
        await session.flush()

    for record_def in manifest.records:
        target_series = series_by_key[record_def.series_key]
        item = await session.get(CatalogueItem, record_def.catalogue_item_id)
        if record_def.operation == "create":
            if item is None:
                items_created += 1
                item = CatalogueItem(
                    id=record_def.catalogue_item_id,
                    manufacturer_id=manufacturer_id,
                    series_id=target_series.id,
                    scale_id=scale_id,
                    name=record_def.name_en or record_def.name_ru,
                    normalized_name=normalize_catalogue_name(
                        record_def.name_en or record_def.name_ru
                    )[1],
                    display_name_ru=record_def.name_ru,
                    normalized_display_name_ru=normalize_catalogue_name(record_def.name_ru)[1],
                    display_name_en=record_def.name_en,
                    editorial_state="published",
                    published_at=utcnow(),
                    display_order=int(record_def.issue_number),
                    issue_number=record_def.issue_number,
                    prototype_model=record_def.name_ru,
                    colour_name=record_def.colour_name,
                )
                if apply:
                    session.add(item)
                    await session.flush([item])
            elif (
                item.series_id == target_series.id and item.issue_number == record_def.issue_number
            ):
                already += 1
            else:
                raise ValueError(
                    f"{record_def.series_key}:{record_def.issue_number}: create UUID conflict"
                )
        else:
            if item is None:
                raise ValueError(
                    f"{record_def.series_key}:{record_def.issue_number}: existing UUID missing"
                )
            if item.series_id == target_series.id and item.issue_number == record_def.issue_number:
                already += 1
            elif (
                item.series_id == record_def.previous_series_id
                and item.issue_number == record_def.previous_issue_number
            ):
                items_reassigned += 1
                if apply:
                    item.series_id = target_series.id
                    item.issue_number = record_def.issue_number
                    item.display_order = int(record_def.issue_number)
            else:
                raise ValueError(
                    f"{record_def.series_key}:{record_def.issue_number}: stable identity changed"
                )

        record_key = f"series:{record_def.series_key}:issue:{record_def.issue_number}"
        record_id = deterministic_id("source-record", record_key)
        source_record = await session.get(CatalogueSourceRecord, record_id)
        payload = record_def.model_dump(mode="json")
        digest = hashlib.sha256(_canonical_bytes(payload)).digest()
        if source_record is None:
            source_records_created += 1
            if apply:
                source_record = CatalogueSourceRecord(
                    id=record_id,
                    batch_id=batch_id,
                    source_id=source_id,
                    source_record_key=record_key,
                    identity_kind="series_issue",
                    identity_stability="stable",
                    external_key=record_key,
                    source_url=record_def.source_url,
                    raw_payload_json=payload,
                    raw_record_sha256=digest,
                    candidate_json=payload,
                    candidate_sha256=digest,
                    status="applied",
                    proposed_action="create" if record_def.operation == "create" else "update",
                    target_catalogue_item_id=item.id,
                    issues_json=(
                        [
                            {
                                "code": "IDENTITY_DETAIL_REVIEW_REQUIRED",
                                "message": record_def.research_note,
                            }
                        ]
                        if record_def.evidence_status == "review_required"
                        else []
                    ),
                    reviewed_candidate_sha256=digest,
                    reviewed_at=utcnow(),
                    review_metadata_json={
                        "operator_ref": operator_ref,
                        "manifest": manifest.schema_version,
                    },
                    applied_at=utcnow(),
                    applied_change_json={
                        "operation": record_def.operation,
                        "series_id": str(target_series.id),
                    },
                )
                session.add(source_record)
                await session.flush([source_record])
                session.add(
                    CatalogueItemSourceLink(
                        id=deterministic_id("source-link", record_key),
                        source_id=source_id,
                        source_record_key=record_key,
                        catalogue_item_id=item.id,
                        first_seen_record_id=record_id,
                        latest_seen_record_id=record_id,
                        last_applied_record_id=record_id,
                    )
                )
        elif (
            source_record.candidate_sha256 != digest
            or source_record.target_catalogue_item_id != item.id
        ):
            raise ValueError(f"{record_key}: persisted provenance differs from manifest")

    if apply and (series_created or items_created or items_reassigned or source_records_created):
        session.add(
            AuditEvent(
                actor_user_id=None,
                target_user_id=None,
                action="catalogue.deagostini_six_series_reconciled",
                resource_type="catalogue_source",
                resource_id=source_id,
                request_id=PARSER_VERSION,
                metadata_json={
                    "operator_ref": operator_ref,
                    "manifest": manifest.schema_version,
                    "created": items_created,
                    "reassigned": items_reassigned,
                    "public_media_activation": False,
                },
            )
        )
        await session.flush()

    source_series_remaining = int(
        await session.scalar(
            select(func.count())
            .select_from(CatalogueItem)
            .where(CatalogueItem.series_id == manifest.source_series_id)
        )
        or 0
    )
    total_items = int(await session.scalar(select(func.count()).select_from(CatalogueItem)) or 0)
    if apply and (
        source_series_remaining != 153 or total_items != initial_total_items + items_created
    ):
        raise ValueError("post-apply Catalogue cardinality invariant failed")
    return Result(
        dry_run=not apply,
        series_created=series_created,
        items_created=items_created,
        items_reassigned=items_reassigned,
        source_records_created=source_records_created,
        already_applied=already,
        source_series_remaining=source_series_remaining,
        total_catalogue_items=total_items,
    )


async def rollback(session: AsyncSession, manifest: Manifest, *, operator_ref: str) -> None:
    source_id = deterministic_id("source", SOURCE_KEY)
    logo_ids = [deterministic_id("logo", row.key) for row in manifest.series]
    for logo_id in logo_ids:
        logo = await session.get(CatalogueLogo, logo_id)
        if logo is not None and logo.status == "active":
            logo.status = "disabled"
            logo.disabled_at = utcnow()
    for record_def in manifest.records:
        item = await session.get(CatalogueItem, record_def.catalogue_item_id)
        if item is None:
            if record_def.operation == "reassign":
                raise ValueError("cannot rollback: a preserved identity is missing")
            continue
        if item.series_id != record_def.series_id or item.issue_number != record_def.issue_number:
            raise ValueError("cannot rollback: reconciled identity has changed")
        if record_def.operation == "reassign":
            item.series_id = record_def.previous_series_id
            item.issue_number = record_def.previous_issue_number
        else:
            user_links = int(
                await session.scalar(
                    select(func.count())
                    .select_from(CollectionItem)
                    .where(CollectionItem.catalogue_item_id == item.id)
                )
                or 0
            )
            media = int(
                await session.scalar(
                    select(func.count())
                    .select_from(CatalogueMedia)
                    .where(CatalogueMedia.catalogue_item_id == item.id)
                )
                or 0
            )
            if user_links or media:
                raise ValueError("cannot rollback: a new identity now has dependent data")

    await session.execute(
        delete(CatalogueItemSourceLink).where(CatalogueItemSourceLink.source_id == source_id)
    )
    await session.execute(
        delete(CatalogueSourceRecord).where(CatalogueSourceRecord.source_id == source_id)
    )
    await session.execute(
        delete(CatalogueIngestionBatch).where(CatalogueIngestionBatch.source_id == source_id)
    )
    for record_def in manifest.records:
        if record_def.operation == "create":
            item = await session.get(CatalogueItem, record_def.catalogue_item_id)
            if item is not None:
                await session.delete(item)
    await session.flush()
    for series_def in manifest.series:
        row = await session.get(CatalogueSeries, series_def.id)
        if row is not None:
            await session.delete(row)
    await session.execute(delete(CatalogueSource).where(CatalogueSource.id == source_id))
    session.add(
        AuditEvent(
            actor_user_id=None,
            target_user_id=None,
            action="catalogue.deagostini_six_series_rolled_back",
            resource_type="catalogue_source",
            resource_id=source_id,
            request_id=PARSER_VERSION,
            metadata_json={"operator_ref": operator_ref, "manifest": manifest.schema_version},
        )
    )
    await session.flush()


async def activate_logos(
    session: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
    manifest: Manifest,
    logo_directory: Path,
) -> int:
    """Append the six owner-generated logos without touching vehicle media."""

    activated = 0
    for definition in manifest.series:
        path = logo_directory / definition.logo_filename
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != definition.logo_sha256:
            raise ValueError(f"{definition.key}: logo checksum mismatch")
        logo_id = deterministic_id("logo", definition.key)
        quarantine_key = f"catalogue-logos/quarantine/{logo_id}"
        existing = await session.get(CatalogueLogo, logo_id)
        if existing is not None:
            if existing.content_sha256 != bytes.fromhex(definition.logo_sha256):
                raise ValueError(f"{definition.key}: deterministic logo row conflicts")
            await storage.put(key=quarantine_key, body=body, content_type="image/png")
            if existing.status == "disabled":
                active = await session.scalar(
                    select(CatalogueLogo).where(
                        CatalogueLogo.target_kind == "series",
                        CatalogueLogo.target_key == str(definition.id),
                        CatalogueLogo.status == "active",
                    )
                )
                if active is not None:
                    raise ValueError(f"{definition.key}: an unexpected active logo already exists")
                existing.status = "active"
                existing.disabled_at = None
                activated += 1
            continue
        active = await session.scalar(
            select(CatalogueLogo).where(
                CatalogueLogo.target_kind == "series",
                CatalogueLogo.target_key == str(definition.id),
                CatalogueLogo.status == "active",
            )
        )
        if active is not None:
            raise ValueError(f"{definition.key}: an unexpected active logo already exists")
        await storage.put(key=quarantine_key, body=body, content_type="image/png")
        processed = await asyncio.to_thread(process_image, body, "image/png", settings)
        display = await asyncio.to_thread(
            normalize_logo_derivative,
            next(value for value in processed.derivatives if value.kind == "gallery"),
        )
        original_key = f"catalogue-logos/{logo_id}/original.png"
        display_key = f"catalogue-logos/{logo_id}/display.webp"
        await storage.put(key=original_key, body=body, content_type="image/png")
        await storage.put(key=display_key, body=display.body, content_type=display.media_type)
        session.add(
            CatalogueLogo(
                id=logo_id,
                target_kind="series",
                target_key=str(definition.id),
                status="active",
                original_filename=definition.logo_filename,
                declared_media_type="image/png",
                detected_media_type=processed.detected_media_type,
                quarantine_storage_key=quarantine_key,
                original_storage_key=original_key,
                display_storage_key=display_key,
                byte_size=processed.byte_size,
                width=processed.width,
                height=processed.height,
                content_sha256=bytes.fromhex(definition.logo_sha256),
                rights_basis="generated",
                rights_holder="OMA VERSTAS owner",
                author="OMA VERSTAS owner",
                usage_context="OMA VERSTAS Catalogue navigation artwork only.",
                legal_note=(
                    "Owner-provided generated artwork; not an official publisher mark and not "
                    "evidence of partnership. Original bytes are preserved unchanged."
                ),
            )
        )
        activated += 1
    await session.flush()
    return activated
