"""Bounded Owner-reviewed Saratov execution import; base identities remain unchanged.

This is an operator service, not an anonymous endpoint or a research auto-importer.
Only a frozen, explicitly curated manifest is accepted. Media must already have
passed the normal Catalogue upload/processing/Owner-review pipeline. Exact colour
reviews are appended separately after the fact transaction has committed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_executions import (
    colour_is_evidenced,
    colour_media_snapshot,
    execution_is_evidenced,
    media_is_eligible,
    record_colour_media_review,
)
from scale_model_collection.catalogue_ingestion import create_catalogue_source, sha256_json
from scale_model_collection.catalogue_media_review import (
    _derivative_manifest_fingerprint,
    item_facts_fingerprint,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueColourMediaReview,
    CatalogueColourVariant,
    CatalogueIngestionBatch,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSource,
    CatalogueSourceRecord,
    CatalogueVariant,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

Hash = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9._-]{0,119}$")]
GROUP_KEY = "saratov-historical-lineage-v1"
PARSER = "saratov-executions-v1"
MAX_MANIFEST_BYTES = 4 * 1024 * 1024


class ExecutionImportError(ValueError):
    """Fail-closed operator conflict, without private or credential details."""


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ExecutionEvidence(StrictModel):
    sha256: Hash
    note: str = Field(min_length=1, max_length=2000)
    source_url: str | None = Field(default=None, max_length=1000)
    asset_path: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def evidence_locator(self) -> ExecutionEvidence:
        if self.source_url is None and self.asset_path is None:
            raise ValueError("evidence requires a source URL or bundle-relative asset path")
        if self.source_url is not None:
            parsed = urlsplit(self.source_url)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                raise ValueError("evidence URL must be an ordinary HTTP(S) URL")
        if self.asset_path is not None:
            path = Path(self.asset_path)
            if (
                path.is_absolute()
                or "\\" in self.asset_path
                or any(p in {".", ".."} for p in self.asset_path.split("/"))
            ):
                raise ValueError("evidence asset must be bundle-relative")
        return self


class ImportColour(StrictModel):
    id: UUID
    key: Key
    name_ru: str = Field(min_length=1, max_length=240)
    name_en: str | None = Field(default=None, min_length=1, max_length=240)
    colour_hex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    display_order: int = Field(default=0, ge=0)
    media_sha256: Hash | None = None

    @field_validator("colour_hex")
    @classmethod
    def canonical_hex(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class ImportExecution(StrictModel):
    id: UUID
    key: Key
    designation: str = Field(min_length=1, max_length=240)
    execution_type: Literal[
        "decoration", "packaging", "material", "bundle", "transitional", "other"
    ]
    name_ru: str = Field(min_length=1, max_length=240)
    name_en: str | None = Field(default=None, min_length=1, max_length=240)
    livery_ru: str | None = Field(default=None, max_length=500)
    livery_en: str | None = Field(default=None, max_length=500)
    modification_ru: str | None = Field(default=None, max_length=500)
    modification_en: str | None = Field(default=None, max_length=500)
    equipment_ru: str | None = Field(default=None, max_length=1000)
    equipment_en: str | None = Field(default=None, max_length=1000)
    display_order: int = Field(default=0, ge=0)
    colours: list[ImportColour] = Field(max_length=100)

    @model_validator(mode="after")
    def unique_colours(self) -> ImportExecution:
        if len({row.key for row in self.colours}) != len(self.colours):
            raise ValueError("duplicate colour key")
        return self


class ImportItem(StrictModel):
    catalogue_item_id: UUID
    expected_base_facts_sha256: Hash
    source_record_key: str = Field(min_length=1, max_length=200)
    evidence: list[ExecutionEvidence] = Field(min_length=1, max_length=100)
    executions: list[ImportExecution] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_executions(self) -> ImportItem:
        if len({row.key for row in self.executions}) != len(self.executions):
            raise ValueError("duplicate execution key")
        normalized = [
            normalize_catalogue_name(row.designation)[1] + ":" + row.execution_type
            for row in self.executions
        ]
        if len(set(normalized)) != len(normalized):
            raise ValueError("duplicate normalized execution designation")
        return self


class ExecutionImportManifest(StrictModel):
    schema_version: Literal["saratov-executions-v1"]
    source_key: str = Field(
        pattern=r"^saratov\.executions\.[a-z0-9][a-z0-9._-]{0,99}$", max_length=120
    )
    source_name: str = Field(min_length=1, max_length=200)
    snapshot_sha256: Hash
    items: list[ImportItem] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_identifiers(self) -> ExecutionImportManifest:
        if len({row.catalogue_item_id for row in self.items}) != len(self.items) or len(
            {row.source_record_key for row in self.items}
        ) != len(self.items):
            raise ValueError("duplicate base Item or source record key")
        ids = [row.id for item in self.items for row in item.executions]
        ids += [
            colour.id for item in self.items for row in item.executions for colour in row.colours
        ]
        if len(set(ids)) != len(ids):
            raise ValueError("execution/colour UUIDs must be globally distinct")
        if (
            sum(len(item.executions) for item in self.items) > 1000
            or sum(len(row.colours) for item in self.items for row in item.executions) > 2500
        ):
            raise ValueError("manifest exceeds the bounded execution/colour review scope")
        return self


def load_execution_manifest(path: Path) -> ExecutionImportManifest:
    if path.stat().st_size > MAX_MANIFEST_BYTES:
        raise ExecutionImportError("EXECUTION_IMPORT_MANIFEST_TOO_LARGE")
    return ExecutionImportManifest.model_validate_json(path.read_bytes())


def execution_fact(row: ImportExecution) -> dict[str, object]:
    values = row.model_dump(exclude={"id", "key", "name_ru", "name_en", "colours", "display_order"})
    values.update(source_fact_key=row.key, display_name_ru=row.name_ru, display_name_en=row.name_en)
    return values


def colour_fact(
    row: ImportColour, execution: ImportExecution, record_id: UUID
) -> dict[str, object]:
    return {
        "source_fact_key": f"{execution.key}:{row.key}",
        "colour_key": row.key,
        "name_ru": row.name_ru,
        "name_en": row.name_en,
        "colour_hex": row.colour_hex,
        "variant_source_fact_key": execution.key,
        "variant_source_record_id": str(record_id),
    }


def _record_id(manifest: ExecutionImportManifest, item: ImportItem) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"oma-verstas:{PARSER}:{manifest.source_key}:{sha256_json(manifest.model_dump(mode='json')).hex()}:{item.catalogue_item_id}",
    )


@dataclass(frozen=True)
class ExecutionImportPlan:
    fingerprint: str
    item_count: int
    execution_count: int
    colour_count: int
    media_count: int


async def _owner(session: AsyncSession, owner_id: UUID, *, lock: bool = False) -> User:
    query = select(User).where(User.id == owner_id).execution_options(populate_existing=True)
    if lock:
        query = query.with_for_update()
    owner = await session.scalar(query)
    if (
        owner is None
        or not owner.is_owner_admin
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at is not None
    ):
        raise ExecutionImportError("EXECUTION_IMPORT_OWNER_REQUIRED")
    return owner


async def _media(
    session: AsyncSession, item_id: UUID, checksum: str
) -> tuple[CatalogueMedia, list[CatalogueMediaDerivative]]:
    rows = list(
        await session.scalars(
            select(CatalogueMedia)
            .where(
                CatalogueMedia.catalogue_item_id == item_id,
                CatalogueMedia.content_sha256 == bytes.fromhex(checksum),
            )
            .execution_options(populate_existing=True)
        )
    )
    eligible = []
    for row in rows:
        derivatives = list(
            await session.scalars(
                select(CatalogueMediaDerivative)
                .where(CatalogueMediaDerivative.catalogue_media_id == row.id)
                .execution_options(populate_existing=True)
            )
        )
        if media_is_eligible(row, derivatives):
            eligible.append((row, derivatives))
    if len(eligible) != 1:
        raise ExecutionImportError("EXECUTION_IMPORT_APPROVED_MEDIA_NOT_UNIQUE")
    return eligible[0]


async def preview_execution_import(
    session: AsyncSession,
    manifest: ExecutionImportManifest,
    *,
    owner_user_id: UUID,
    lock_items: bool = False,
) -> ExecutionImportPlan:
    """Validate exact public cohort membership, frozen facts and existing evidence. No writes."""
    await _owner(session, owner_user_id, lock=lock_items)
    basis: list[dict[str, object]] = []
    media_count = 0
    for entry in sorted(manifest.items, key=lambda value: value.catalogue_item_id):
        query = (
            select(CatalogueItem)
            .join(CatalogueManufacturer)
            .join(
                CataloguePresentationGroupItem,
                CataloguePresentationGroupItem.catalogue_item_id == CatalogueItem.id,
            )
            .join(CataloguePresentationGroup)
            .where(
                CatalogueItem.id == entry.catalogue_item_id,
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
                CataloguePresentationGroup.key == GROUP_KEY,
                CataloguePresentationGroup.editorial_state == "published",
            )
        )
        if lock_items:
            query = query.with_for_update(of=CatalogueItem)
        query = query.execution_options(populate_existing=True)
        item = await session.scalar(query)
        if item is None:
            raise ExecutionImportError("EXECUTION_IMPORT_ITEM_NOT_PUBLIC_SARATOV")
        if item_facts_fingerprint(item).hex() != entry.expected_base_facts_sha256:
            raise ExecutionImportError("EXECUTION_IMPORT_BASE_FACTS_CHANGED")
        row_basis: dict[str, object] = {
            "item_id": str(item.id),
            "base_facts": entry.expected_base_facts_sha256,
            "media": [],
        }
        media_basis: list[dict[str, object]] = []
        for execution in entry.executions:
            existing = await session.get(CatalogueVariant, execution.id, populate_existing=True)
            if existing is not None:
                source = await session.get(
                    CatalogueSourceRecord, existing.source_record_id, populate_existing=True
                )
                facts = execution_fact(execution)
                if (
                    existing.catalogue_item_id != item.id
                    or any(getattr(existing, key) != value for key, value in facts.items())
                    or existing.display_order != execution.display_order
                    or not execution_is_evidenced(existing, source)
                ):
                    raise ExecutionImportError("EXECUTION_IMPORT_EXECUTION_CONFLICT")
            else:
                collision = await session.scalar(
                    select(CatalogueVariant.id).where(
                        CatalogueVariant.catalogue_item_id == item.id,
                        CatalogueVariant.normalized_designation
                        == normalize_catalogue_name(execution.designation)[1],
                        CatalogueVariant.execution_type == execution.execution_type,
                    )
                )
                if collision is not None:
                    raise ExecutionImportError("EXECUTION_IMPORT_EXECUTION_CONFLICT")
            for colour in execution.colours:
                current = await session.get(
                    CatalogueColourVariant, colour.id, populate_existing=True
                )
                if current is not None:
                    source = await session.get(
                        CatalogueSourceRecord, current.source_record_id, populate_existing=True
                    )
                    if (
                        existing is None
                        or current.catalogue_item_id != item.id
                        or current.execution_id != existing.id
                        or current.colour_key != colour.key
                        or current.name_ru != colour.name_ru
                        or current.name_en != colour.name_en
                        or current.colour_hex != colour.colour_hex
                        or current.display_order != colour.display_order
                        or not colour_is_evidenced(current, existing, source)
                    ):
                        raise ExecutionImportError("EXECUTION_IMPORT_COLOUR_CONFLICT")
                else:
                    collision = await session.scalar(
                        select(CatalogueColourVariant.id).where(
                            CatalogueColourVariant.execution_id == execution.id,
                            CatalogueColourVariant.colour_key == colour.key,
                        )
                    )
                    if collision is not None:
                        raise ExecutionImportError("EXECUTION_IMPORT_COLOUR_CONFLICT")
                if colour.media_sha256 is not None:
                    media, derivatives = await _media(session, item.id, colour.media_sha256)
                    media_basis.append(
                        {
                            "colour_id": str(colour.id),
                            "media_id": str(media.id),
                            "content_sha256": colour.media_sha256,
                            "review_fingerprint": media.review_fingerprint.hex()
                            if media.review_fingerprint
                            else None,
                            "derivatives_sha256": _derivative_manifest_fingerprint(
                                derivatives
                            ).hex(),
                        }
                    )
                    media_count += 1
        row_basis["media"] = media_basis
        basis.append(row_basis)
    return ExecutionImportPlan(
        sha256_json({"manifest": manifest.model_dump(mode="json"), "current": basis}).hex(),
        len(manifest.items),
        sum(len(row.executions) for row in manifest.items),
        sum(len(execution.colours) for row in manifest.items for execution in row.executions),
        media_count,
    )


async def apply_execution_import(
    session: AsyncSession,
    manifest: ExecutionImportManifest,
    *,
    owner_user_id: UUID,
    expected_fingerprint: str,
) -> ExecutionImportPlan:
    """Caller owns transaction. Immutable/idempotent facts only; never base-cover publication."""
    plan = await preview_execution_import(
        session, manifest, owner_user_id=owner_user_id, lock_items=True
    )
    if plan.fingerprint != expected_fingerprint:
        raise ExecutionImportError("EXECUTION_IMPORT_PLAN_CHANGED")
    manifest_hash = sha256_json(manifest.model_dump(mode="json"))
    source = await session.scalar(
        select(CatalogueSource)
        .where(CatalogueSource.source_key == manifest.source_key)
        .execution_options(populate_existing=True)
        .with_for_update()
    )
    if source is None:
        source = await create_catalogue_source(
            session,
            source_key=manifest.source_key,
            name=manifest.source_name,
            source_type="structured_file",
            adapter_key=PARSER,
        )
    elif (
        source.adapter_key != PARSER
        or source.source_type != "structured_file"
        or source.name != manifest.source_name
        or not source.enabled
    ):
        raise ExecutionImportError("EXECUTION_IMPORT_SOURCE_CONFLICT")
    batch_id = uuid5(
        NAMESPACE_URL, f"oma-verstas:{PARSER}:{manifest.source_key}:{manifest_hash.hex()}"
    )
    batch = await session.get(
        CatalogueIngestionBatch, batch_id, populate_existing=True, with_for_update=True
    )
    if batch is None:
        batch = CatalogueIngestionBatch(
            id=batch_id,
            source_id=source.id,
            request_key=f"{PARSER}:{manifest_hash.hex()}",
            parser_version=PARSER,
            status="closed",
            snapshot_sha256=bytes.fromhex(manifest.snapshot_sha256),
            record_set_sha256=manifest_hash,
            snapshot_complete=False,
            discovered_count=len(manifest.items),
            applied_count=len(manifest.items),
            started_at=utcnow(),
            completed_at=utcnow(),
        )
        session.add(batch)
        await session.flush()
    elif (
        batch.source_id != source.id
        or batch.record_set_sha256 != manifest_hash
        or batch.status != "closed"
    ):
        raise ExecutionImportError("EXECUTION_IMPORT_BATCH_CONFLICT")
    for entry in manifest.items:
        record_id = _record_id(manifest, entry)
        existing_executions = {
            row.id: row
            for row in await session.scalars(
                select(CatalogueVariant).where(
                    CatalogueVariant.id.in_([value.id for value in entry.executions])
                )
            )
        }
        candidate: dict[str, object] = {
            "variants": [execution_fact(row) for row in entry.executions],
            "colour_variants": [
                colour_fact(
                    colour,
                    execution,
                    existing_executions[execution.id].source_record_id
                    if execution.id in existing_executions
                    else record_id,
                )
                for execution in entry.executions
                for colour in execution.colours
            ],
        }
        raw = {
            "manifest_sha256": manifest_hash.hex(),
            "snapshot_sha256": manifest.snapshot_sha256,
            "item": entry.model_dump(mode="json"),
        }
        record = await session.get(CatalogueSourceRecord, record_id)
        if record is None:
            record = CatalogueSourceRecord(
                id=record_id,
                batch_id=batch.id,
                source_id=source.id,
                source_record_key=entry.source_record_key,
                identity_kind="opaque",
                identity_stability="snapshot_only",
                source_url=next(
                    (row.source_url for row in entry.evidence if row.source_url is not None), None
                ),
                raw_payload_json=raw,
                raw_record_sha256=sha256_json(raw),
                candidate_json=candidate,
                candidate_sha256=sha256_json(candidate),
                reviewed_candidate_sha256=sha256_json(candidate),
                reviewed_at=utcnow(),
                status="applied",
                proposed_action="link",
                target_catalogue_item_id=entry.catalogue_item_id,
                review_metadata_json={
                    "owner_user_id": str(owner_user_id),
                    "plan_fingerprint": expected_fingerprint,
                    "review_scope": PARSER,
                },
                applied_at=utcnow(),
                applied_change_json={
                    "execution_count": len(entry.executions),
                    "colour_count": sum(len(row.colours) for row in entry.executions),
                },
            )
            session.add(record)
            await session.flush()
        elif (
            record.raw_record_sha256 != sha256_json(raw)
            or record.candidate_json != candidate
            or record.status != "applied"
        ):
            raise ExecutionImportError("EXECUTION_IMPORT_RECORD_CONFLICT")
        for execution in entry.executions:
            if execution.id not in existing_executions:
                session.add(
                    CatalogueVariant(
                        id=execution.id,
                        catalogue_item_id=entry.catalogue_item_id,
                        source_record_id=record.id,
                        normalized_designation=normalize_catalogue_name(execution.designation)[1],
                        confirmation_state="confirmed",
                        display_order=execution.display_order,
                        **execution_fact(execution),
                    )
                )
        await session.flush()
        for execution in entry.executions:
            for colour in execution.colours:
                if await session.get(CatalogueColourVariant, colour.id) is None:
                    session.add(
                        CatalogueColourVariant(
                            id=colour.id,
                            catalogue_item_id=entry.catalogue_item_id,
                            execution_id=execution.id,
                            source_record_id=record.id,
                            source_fact_key=f"{execution.key}:{colour.key}",
                            colour_key=colour.key,
                            name_ru=colour.name_ru,
                            name_en=colour.name_en,
                            colour_hex=colour.colour_hex,
                            confirmation_state="confirmed",
                            display_order=colour.display_order,
                        )
                    )
        await session.flush()
    audit_id = uuid5(NAMESPACE_URL, f"oma-verstas:{PARSER}:audit:{batch_id}")
    if await session.get(AuditEvent, audit_id) is None:
        session.add(
            AuditEvent(
                id=audit_id,
                actor_user_id=owner_user_id,
                action="catalogue.execution_import.applied",
                resource_type="catalogue_ingestion_batch",
                resource_id=batch.id,
                metadata_json={
                    "manifest_sha256": manifest_hash.hex(),
                    "plan_fingerprint": expected_fingerprint,
                    "item_count": plan.item_count,
                    "execution_count": plan.execution_count,
                    "colour_count": plan.colour_count,
                },
            )
        )
    await session.flush()
    return plan


async def review_execution_import_media(
    session: AsyncSession,
    manifest: ExecutionImportManifest,
    *,
    owner_user_id: UUID,
    expected_fingerprint: str,
) -> int:
    """A separate transaction, after facts commit; use the existing exact-review lock order."""
    plan = await preview_execution_import(session, manifest, owner_user_id=owner_user_id)
    if plan.fingerprint != expected_fingerprint:
        raise ExecutionImportError("EXECUTION_IMPORT_PLAN_CHANGED")
    count = 0
    for entry in manifest.items:
        item = await session.get(CatalogueItem, entry.catalogue_item_id)
        if item is None:
            raise ExecutionImportError("EXECUTION_IMPORT_ITEM_NOT_PUBLIC_SARATOV")
        for execution_entry in entry.executions:
            execution = await session.get(CatalogueVariant, execution_entry.id)
            if execution is None:
                raise ExecutionImportError("EXECUTION_IMPORT_FACTS_NOT_APPLIED")
            for colour_entry in execution_entry.colours:
                if colour_entry.media_sha256 is None:
                    continue
                colour = await session.get(CatalogueColourVariant, colour_entry.id)
                if colour is None:
                    raise ExecutionImportError("EXECUTION_IMPORT_FACTS_NOT_APPLIED")
                media, derivatives = await _media(session, item.id, colour_entry.media_sha256)
                sources = {
                    row.id: row
                    for row in await session.scalars(
                        select(CatalogueSourceRecord).where(
                            CatalogueSourceRecord.id.in_(
                                [execution.source_record_id, colour.source_record_id]
                            )
                        )
                    )
                }
                fingerprint = sha256_json(
                    colour_media_snapshot(item, execution, colour, sources, media, derivatives)
                )
                latest = await session.scalar(
                    select(CatalogueColourMediaReview)
                    .where(CatalogueColourMediaReview.colour_variant_id == colour.id)
                    .order_by(
                        CatalogueColourMediaReview.created_at.desc(),
                        CatalogueColourMediaReview.id.desc(),
                    )
                    .limit(1)
                )
                if (
                    latest is not None
                    and latest.decision == "approved"
                    and latest.catalogue_media_id == media.id
                    and latest.review_fingerprint == fingerprint
                ):
                    continue
                if latest is not None:
                    # Replaying an import must never undo a later withdrawal or
                    # silently replace an independently reviewed colour image.
                    raise ExecutionImportError("EXECUTION_IMPORT_MEDIA_REVIEW_CONFLICT")
                await record_colour_media_review(
                    session,
                    colour_variant_id=colour.id,
                    catalogue_media_id=media.id,
                    reviewer_user_id=owner_user_id,
                    expected_fingerprint=fingerprint,
                )
                count += 1
    return count
