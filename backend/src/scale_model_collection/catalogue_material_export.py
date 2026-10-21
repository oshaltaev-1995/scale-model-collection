"""Bounded owner-only Catalogue review-material archives."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_media_review import active_decisions, current_selections
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationJob,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueSeries,
)
from scale_model_collection.security import utcnow
from scale_model_collection.storage import ObjectStorage

CATALOGUE_MATERIAL_EXPORT_FORMAT = "oma-verstas-catalogue-material-export"
CATALOGUE_MATERIAL_EXPORT_VERSION = 1
CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS = 500

ScopeKind = Literal["series", "presentation_group", "manufacturer"]
DerivativeKind = Literal["thumbnail", "gallery", "detail"]


class CatalogueMaterialExportError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class ScopeItem:
    item: CatalogueItem
    manufacturer: CatalogueManufacturer
    series: CatalogueSeries | None


@dataclass(frozen=True, slots=True)
class CatalogueMaterialExportArtifact:
    archive_path: Path
    temporary_root: Path
    download_filename: str
    item_count: int
    selected_item_count: int
    scope_item_count: int
    part: int
    part_count: int


@dataclass(frozen=True, slots=True)
class CatalogueMaterialExportPlan:
    scope_item_count: int
    part_count: int
    part_size: int


def _uuid_scope_key(scope_key: str) -> UUID:
    try:
        return UUID(scope_key)
    except ValueError as exc:
        raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN") from exc


async def _scope_items(
    session: AsyncSession,
    *,
    scope_kind: ScopeKind,
    scope_key: str,
    part: int = 1,
) -> tuple[list[ScopeItem], CatalogueMaterialExportPlan]:
    if part < 1:
        raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_PART_INVALID")
    base = (
        select(CatalogueItem, CatalogueManufacturer, CatalogueSeries)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
        .where(CatalogueItem.merged_into_id.is_(None))
    )
    if scope_kind == "presentation_group":
        group = await session.scalar(
            select(CataloguePresentationGroup).where(
                CataloguePresentationGroup.key == scope_key,
                CataloguePresentationGroup.editorial_state != "archived",
            )
        )
        if group is None:
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN")
        all_item_ids = list(
            await session.scalars(
                select(CataloguePresentationGroupItem.catalogue_item_id)
                .where(CataloguePresentationGroupItem.presentation_group_id == group.id)
                .order_by(CataloguePresentationGroupItem.ordinal)
            )
        )
        if not all_item_ids:
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_EMPTY")
        plan = CatalogueMaterialExportPlan(
            scope_item_count=len(all_item_ids),
            part_count=(len(all_item_ids) + CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS - 1)
            // CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS,
            part_size=CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS,
        )
        if part > plan.part_count:
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_PART_INVALID")
        start = (part - 1) * CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS
        ordered_item_ids = all_item_ids[start : start + CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS]
        rows = (await session.execute(base.where(CatalogueItem.id.in_(ordered_item_ids)))).all()
        by_id = {
            item.id: ScopeItem(item=item, manufacturer=manufacturer, series=series)
            for item, manufacturer, series in rows
        }
        if set(by_id) != set(ordered_item_ids):
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_INCOMPLETE")
        return [by_id[item_id] for item_id in ordered_item_ids], plan

    entity_id = _uuid_scope_key(scope_key)
    if scope_kind == "series":
        if await session.get(CatalogueSeries, entity_id) is None:
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN")
        predicate = CatalogueItem.series_id == entity_id
    else:
        if await session.get(CatalogueManufacturer, entity_id) is None:
            raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_UNKNOWN")
        predicate = CatalogueItem.manufacturer_id == entity_id
    total = int(
        (
            await session.scalar(
                select(func.count())
                .select_from(CatalogueItem)
                .where(predicate, CatalogueItem.merged_into_id.is_(None))
            )
        )
        or 0
    )
    if total == 0:
        raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_SCOPE_EMPTY")
    plan = CatalogueMaterialExportPlan(
        scope_item_count=total,
        part_count=(total + CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS - 1)
        // CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS,
        part_size=CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS,
    )
    if part > plan.part_count:
        raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_PART_INVALID")
    rows = (
        await session.execute(
            base.where(predicate)
            .order_by(CatalogueItem.display_order, CatalogueItem.id)
            .offset((part - 1) * CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS)
            .limit(CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS)
        )
    ).all()
    return [
        ScopeItem(item=item, manufacturer=manufacturer, series=series)
        for item, manufacturer, series in rows
    ], plan


async def catalogue_material_export_plan(
    session: AsyncSession, *, scope_kind: ScopeKind, scope_key: str
) -> CatalogueMaterialExportPlan:
    _rows, plan = await _scope_items(session, scope_kind=scope_kind, scope_key=scope_key, part=1)
    return plan


def _hex(value: bytes | None) -> str | None:
    return value.hex() if value is not None else None


def _iso(value: object | None) -> str | None:
    return value.isoformat() if value is not None and hasattr(value, "isoformat") else None


def _extension(media_type: str | None) -> str:
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/avif": ".avif",
        "image/gif": ".gif",
    }.get((media_type or "").lower(), ".bin")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_filename(scope_kind: ScopeKind, scope_key: str, *, part: int, part_count: int) -> str:
    suffix = re.sub(r"[^a-zA-Z0-9._-]+", "-", scope_key).strip("-._") or "scope"
    part_suffix = f"-part-{part}-of-{part_count}" if part_count > 1 else ""
    return f"catalogue-materials-{scope_kind}-{suffix[:100]}{part_suffix}.zip"


def _media_metadata(media: CatalogueMedia) -> dict[str, object]:
    return {
        "media_id": str(media.id),
        "catalogue_item_id": str(media.catalogue_item_id),
        "original_target_catalogue_item_id": str(media.original_target_catalogue_item_id),
        "duplicate_of_media_id": str(media.duplicate_of_id) if media.duplicate_of_id else None,
        "original_filename": media.original_filename,
        "declared_media_type": media.declared_media_type,
        "detected_media_type": media.detected_media_type,
        "byte_size": media.byte_size,
        "width": media.width,
        "height": media.height,
        "content_sha256": _hex(media.content_sha256),
        "content_kind": media.content_kind,
        "prototype_granularity": media.prototype_granularity,
        "view_type": media.media_type,
        "caption": media.caption,
        "processing_status": media.processing_status,
        "rights": {
            "basis": media.rights_basis,
            "declaration_version": media.rights_declaration_version,
            "declared_at": _iso(media.rights_declared_at),
            "confirmed": media.rights_confirmed,
            "source_url": media.source_url,
            "licence_name": media.licence_name,
            "licence_url": media.licence_url,
            "permission_reference": media.permission_reference,
            "evidence_note": media.evidence_note,
            "attribution_required": media.attribution_required,
            "public_attribution": media.public_attribution,
        },
        "review": {
            "reviewer_user_id": str(media.reviewer_user_id) if media.reviewer_user_id else None,
            "review_fingerprint": _hex(media.review_fingerprint),
            "reason": media.review_reason,
            "reviewed_at": _iso(media.reviewed_at),
        },
        "created_at": _iso(media.created_at),
        "updated_at": _iso(media.updated_at),
    }


def _decision_metadata(decision: CatalogueItemMediaDecision | None) -> dict[str, object] | None:
    if decision is None:
        return None
    return {
        "decision_id": str(decision.id),
        "catalogue_media_id": str(decision.catalogue_media_id),
        "illustration_attempt_id": (
            str(decision.illustration_attempt_id) if decision.illustration_attempt_id else None
        ),
        "content_sha256": decision.content_sha256.hex(),
        "selection_fingerprint": decision.selection_fingerprint.hex(),
        "decision": decision.decision,
        "comment": decision.comment,
        "reviewer_user_id": str(decision.reviewer_user_id) if decision.reviewer_user_id else None,
        "decision_source": decision.decision_source,
        "source_ref": decision.source_ref,
        "created_at": _iso(decision.created_at),
        "updated_at": _iso(decision.updated_at),
    }


def _illustration_metadata(
    attempt: CatalogueIllustrationAttempt | None,
    job: CatalogueIllustrationJob | None,
) -> dict[str, object] | None:
    if attempt is None:
        return None
    return {
        "attempt_id": str(attempt.id),
        "attempt_number": attempt.attempt_number,
        "provider": attempt.provider,
        "model": attempt.model,
        "template_version": attempt.template_version,
        "candidate_checksum": attempt.candidate_checksum.hex(),
        "candidate_byte_size": attempt.byte_size,
        "candidate_width": attempt.width,
        "candidate_height": attempt.height,
        "candidate_media_type": attempt.mime_type,
        "qa_recommendation": attempt.qa_recommendation,
        "job": (
            {
                "job_id": str(job.id),
                "prototype_key": job.prototype_key,
                "canonical_name": job.canonical_name,
                "identity_confidence": job.identity_confidence,
                "target_granularity": job.target_granularity,
                "manifest_version": job.manifest_version,
                "planner_version": job.planner_version,
                "status": job.status,
                "reviewer_user_id": str(job.reviewer_user_id) if job.reviewer_user_id else None,
                "reviewed_at": _iso(job.reviewed_at),
                "review_reason": job.review_reason,
            }
            if job is not None
            else None
        ),
    }


async def _zip_file(archive: zipfile.ZipFile, source: Path, destination: str) -> None:
    await asyncio.to_thread(archive.write, source, destination)


async def build_catalogue_material_export(
    session: AsyncSession,
    storage: ObjectStorage,
    *,
    scope_kind: ScopeKind,
    scope_key: str,
    derivative_kind: DerivativeKind = "detail",
    part: int = 1,
) -> CatalogueMaterialExportArtifact:
    """Build one bounded archive on disk; callers own cleanup of the returned root."""

    scope_items, plan = await _scope_items(
        session, scope_kind=scope_kind, scope_key=scope_key, part=part
    )
    item_ids = [row.item.id for row in scope_items]
    selections = await current_selections(session, item_ids)
    decisions = await active_decisions(session, item_ids)

    selected_media_ids = {selection.media.id for selection in selections.values()}
    selected_media = {
        row.id: row
        for row in (
            await session.scalars(
                select(CatalogueMedia).where(CatalogueMedia.id.in_(selected_media_ids))
            )
        ).all()
    }
    asset_media_ids = {media.duplicate_of_id or media.id for media in selected_media.values()}
    asset_media = {
        row.id: row
        for row in (
            await session.scalars(
                select(CatalogueMedia).where(CatalogueMedia.id.in_(asset_media_ids))
            )
        ).all()
    }
    derivative_rows = (
        await session.scalars(
            select(CatalogueMediaDerivative).where(
                CatalogueMediaDerivative.catalogue_media_id.in_(asset_media_ids),
                CatalogueMediaDerivative.kind == derivative_kind,
            )
        )
    ).all()
    derivatives = {row.catalogue_media_id: row for row in derivative_rows}

    attempt_ids = {
        selection.attempt_id
        for selection in selections.values()
        if selection.attempt_id is not None
    }
    attempts = {
        row.id: row
        for row in (
            await session.scalars(
                select(CatalogueIllustrationAttempt).where(
                    CatalogueIllustrationAttempt.id.in_(attempt_ids)
                )
            )
        ).all()
    }
    job_ids = {attempt.illustration_job_id for attempt in attempts.values()}
    jobs = {
        row.id: row
        for row in (
            await session.scalars(
                select(CatalogueIllustrationJob).where(CatalogueIllustrationJob.id.in_(job_ids))
            )
        ).all()
    }

    temporary_root = Path(tempfile.mkdtemp(prefix="smc-catalogue-material-export-"))
    archive_path = temporary_root / "catalogue-materials.zip"
    work_path = temporary_root / "object-download"
    file_integrity: dict[str, dict[str, object]] = {}
    asset_records: dict[UUID, dict[str, object]] = {}
    try:
        with zipfile.ZipFile(
            archive_path,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6,
            allowZip64=True,
        ) as archive:
            for asset_id in sorted(asset_media_ids, key=str):
                media = asset_media.get(asset_id)
                derivative = derivatives.get(asset_id)
                if (
                    media is None
                    or media.original_storage_key is None
                    or media.content_sha256 is None
                    or media.byte_size is None
                ):
                    raise CatalogueMaterialExportError("CATALOGUE_MATERIAL_EXPORT_MEDIA_INCOMPLETE")
                if derivative is None:
                    raise CatalogueMaterialExportError(
                        "CATALOGUE_MATERIAL_EXPORT_DERIVATIVE_MISSING"
                    )

                original_name = f"assets/{asset_id}/original{_extension(media.detected_media_type)}"
                await storage.download_to_path(key=media.original_storage_key, path=work_path)
                original_size = work_path.stat().st_size
                original_sha256 = await asyncio.to_thread(_sha256, work_path)
                if (
                    original_size != media.byte_size
                    or original_sha256 != media.content_sha256.hex()
                ):
                    raise CatalogueMaterialExportError(
                        "CATALOGUE_MATERIAL_EXPORT_ORIGINAL_INTEGRITY"
                    )
                await _zip_file(archive, work_path, original_name)
                file_integrity[original_name] = {
                    "byte_size": original_size,
                    "sha256": original_sha256,
                }

                derivative_name = (
                    f"assets/{asset_id}/{derivative_kind}{_extension(derivative.media_type)}"
                )
                await storage.download_to_path(key=derivative.storage_key, path=work_path)
                derivative_size = work_path.stat().st_size
                derivative_sha256 = await asyncio.to_thread(_sha256, work_path)
                if derivative_size != derivative.byte_size:
                    raise CatalogueMaterialExportError(
                        "CATALOGUE_MATERIAL_EXPORT_DERIVATIVE_INTEGRITY"
                    )
                await _zip_file(archive, work_path, derivative_name)
                file_integrity[derivative_name] = {
                    "byte_size": derivative_size,
                    "sha256": derivative_sha256,
                }
                asset_records[asset_id] = {
                    "asset_media": _media_metadata(media),
                    "files": {
                        "original": original_name,
                        "selected_derivative": derivative_name,
                    },
                    "derivative": {
                        "derivative_id": str(derivative.id),
                        "kind": derivative.kind,
                        "media_type": derivative.media_type,
                        "byte_size": derivative.byte_size,
                        "width": derivative.width,
                        "height": derivative.height,
                        "sha256": derivative_sha256,
                    },
                }
                work_path.unlink(missing_ok=True)

            item_records: list[dict[str, object]] = []
            for ordinal, row in enumerate(scope_items, start=1):
                selection = selections.get(row.item.id)
                selection_record: dict[str, object] | None = None
                if selection is not None:
                    media = selected_media.get(selection.media.id)
                    if media is None or media.content_sha256 is None:
                        raise CatalogueMaterialExportError(
                            "CATALOGUE_MATERIAL_EXPORT_MEDIA_INCOMPLETE"
                        )
                    asset_id = media.duplicate_of_id or media.id
                    asset = asset_media.get(asset_id)
                    if asset is None or asset.content_sha256 != media.content_sha256:
                        raise CatalogueMaterialExportError(
                            "CATALOGUE_MATERIAL_EXPORT_SELECTION_INTEGRITY"
                        )
                    attempt = attempts.get(selection.attempt_id) if selection.attempt_id else None
                    selection_record = {
                        "selected_media": _media_metadata(media),
                        "asset_media_id": str(asset_id),
                        "attempt_id": str(selection.attempt_id) if selection.attempt_id else None,
                        "selection_fingerprint": selection.fingerprint.hex(),
                        "content_sha256": media.content_sha256.hex(),
                        "illustration_provenance": _illustration_metadata(
                            attempt,
                            jobs.get(attempt.illustration_job_id) if attempt is not None else None,
                        ),
                        "files": asset_records[asset_id]["files"],
                    }
                item_records.append(
                    {
                        "ordinal": ordinal,
                        "catalogue_item_id": str(row.item.id),
                        "name": row.item.name,
                        "display_name_ru": row.item.display_name_ru,
                        "display_name_en": row.item.display_name_en,
                        "article_number": row.item.article_number,
                        "issue_number": row.item.issue_number,
                        "manufacturer": {
                            "id": str(row.manufacturer.id),
                            "name": row.manufacturer.name,
                            "display_name_ru": row.manufacturer.display_name_ru,
                            "display_name_en": row.manufacturer.display_name_en,
                        },
                        "series": (
                            {
                                "id": str(row.series.id),
                                "name": row.series.name,
                                "display_name_ru": row.series.display_name_ru,
                                "display_name_en": row.series.display_name_en,
                            }
                            if row.series is not None
                            else None
                        ),
                        "selection": selection_record,
                        "decision": _decision_metadata(decisions.get(row.item.id)),
                    }
                )

            manifest = {
                "format": CATALOGUE_MATERIAL_EXPORT_FORMAT,
                "version": CATALOGUE_MATERIAL_EXPORT_VERSION,
                "generated_at": utcnow().isoformat(),
                "scope": {"kind": scope_kind, "key": scope_key},
                "scope_item_count": plan.scope_item_count,
                "part": part,
                "part_count": plan.part_count,
                "part_item_start": (part - 1) * plan.part_size + 1,
                "part_item_end": (part - 1) * plan.part_size + len(scope_items),
                "item_limit": CATALOGUE_MATERIAL_EXPORT_MAX_ITEMS,
                "item_count": len(scope_items),
                "selected_item_count": len(selections),
                "derivative_kind": derivative_kind,
                "items": item_records,
                "assets": [asset_records[key] for key in sorted(asset_records, key=str)],
                "file_integrity": file_integrity,
            }
            manifest_bytes = (
                json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
            ).encode()
            await asyncio.to_thread(archive.writestr, "manifest.json", manifest_bytes)
        return CatalogueMaterialExportArtifact(
            archive_path=archive_path,
            temporary_root=temporary_root,
            download_filename=_safe_filename(
                scope_kind, scope_key, part=part, part_count=plan.part_count
            ),
            item_count=len(scope_items),
            selected_item_count=len(selections),
            scope_item_count=plan.scope_item_count,
            part=part,
            part_count=plan.part_count,
        )
    except BaseException:
        await asyncio.to_thread(shutil.rmtree, temporary_root, True)
        raise


def cleanup_catalogue_material_export(artifact: CatalogueMaterialExportArtifact) -> None:
    shutil.rmtree(artifact.temporary_root, ignore_errors=True)
