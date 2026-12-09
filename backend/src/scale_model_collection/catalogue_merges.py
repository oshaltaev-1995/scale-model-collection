"""Reviewer-controlled Catalogue duplicate preview and atomic merge semantics."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.catalogue_content_revisions import (
    lock_item_presentation_groups,
    publish_scope_revision,
)
from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_media import approved_primary_rows, review_fingerprint
from scale_model_collection.catalogue_search import (
    catalogue_search_predicate,
    normalize_catalogue_search_text,
)
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueArticleAssignment,
    CatalogueBrand,
    CatalogueColourMediaReview,
    CatalogueColourVariant,
    CatalogueContribution,
    CatalogueContributionStatus,
    CatalogueFactAssertion,
    CatalogueIllustrationItemPlan,
    CatalogueItem,
    CatalogueItemMediaDecision,
    CatalogueItemMediaSelection,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueMatchDismissal,
    CatalogueMedia,
    CatalogueMediaBatchPublication,
    CatalogueMediaBatchPublicationItem,
    CatalogueMediaCohortPublication,
    CatalogueMediaCohortPublicationItem,
    CatalogueMediaDerivative,
    CatalogueMediaItemPublication,
    CatalogueMediaQuickPublishIntent,
    CatalogueMediaStatus,
    CatalogueMerge,
    CataloguePresentationGroupItem,
    CataloguePriceEvidence,
    CatalogueProductionAssignment,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSourceRecord,
    CatalogueVariant,
    CollectionItem,
    WishlistItem,
)
from scale_model_collection.security import utcnow


class CatalogueMergeError(RuntimeError):
    """Stable merge workflow conflict."""


@dataclass(frozen=True)
class CatalogueMergeCandidate:
    item: CatalogueItem
    manufacturer: CatalogueManufacturer
    brand: CatalogueBrand | None
    series: CatalogueSeries | None
    scale: CatalogueScale | None
    aliases: tuple[str, ...]
    signals: tuple[str, ...]


@dataclass(frozen=True)
class CatalogueMergePlan:
    survivor: dict[str, object]
    duplicate: dict[str, object]
    differences: tuple[dict[str, object], ...]
    conflicts: tuple[dict[str, str], ...]
    affected: dict[str, int]
    actions: dict[str, int]
    media: dict[str, object]
    preview_sha256: bytes
    executable: bool


@dataclass(frozen=True)
class CatalogueMergeResult:
    merge: CatalogueMerge
    plan: CatalogueMergePlan
    canonical_survivor_id: UUID
    already_merged: bool


CatalogueContext = tuple[
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueBrand | None,
    CatalogueSeries | None,
    CatalogueScale | None,
]


def _fingerprint(payload: dict[str, object]) -> bytes:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).digest()


def _normalized_optional(value: str | None, maximum_length: int) -> str | None:
    if value is None:
        return None
    return normalize_catalogue_name(value, maximum_length=maximum_length)[1]


def _context_statement() -> Any:
    brand = aliased(CatalogueBrand)
    series = aliased(CatalogueSeries)
    scale = aliased(CatalogueScale)
    return (
        select(CatalogueItem, CatalogueManufacturer, brand, series, scale)
        .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
        .outerjoin(brand, brand.id == CatalogueItem.brand_id)
        .outerjoin(series, series.id == CatalogueItem.series_id)
        .outerjoin(scale, scale.id == CatalogueItem.scale_id)
    )


async def _context(session: AsyncSession, item_id: UUID) -> CatalogueContext | None:
    return cast(
        CatalogueContext | None,
        (
            await session.execute(_context_statement().where(CatalogueItem.id == item_id))
        ).one_or_none(),
    )


async def resolve_catalogue_item(
    session: AsyncSession,
    item_id: UUID,
    *,
    lock: bool = False,
) -> tuple[CatalogueItem, tuple[UUID, ...]] | None:
    """Resolve a tombstone chain to one active item while detecting corrupt cycles."""

    current_id = item_id
    path: list[UUID] = []
    for _ in range(100):
        statement = select(CatalogueItem).where(CatalogueItem.id == current_id)
        if lock:
            statement = statement.with_for_update()
        item = await session.scalar(statement)
        if item is None:
            return None
        if item.id in path:
            raise CatalogueMergeError("CATALOGUE_MERGE_CYCLE")
        path.append(item.id)
        if item.merged_into_id is None:
            return item, tuple(path)
        current_id = item.merged_into_id
    raise CatalogueMergeError("CATALOGUE_MERGE_CHAIN_TOO_DEEP")


async def _aliases_by_item(
    session: AsyncSession, item_ids: list[UUID]
) -> dict[UUID, list[CatalogueAlias]]:
    result: dict[UUID, list[CatalogueAlias]] = {item_id: [] for item_id in item_ids}
    aliases = list(
        await session.scalars(
            select(CatalogueAlias)
            .where(CatalogueAlias.catalogue_item_id.in_(item_ids))
            .order_by(CatalogueAlias.catalogue_item_id, CatalogueAlias.normalized_value)
        )
    )
    for alias in aliases:
        result[alias.catalogue_item_id].append(alias)
    return result


async def duplicate_candidates(
    session: AsyncSession, *, item_id: UUID, limit: int = 20
) -> list[CatalogueMergeCandidate]:
    """Return exact deterministic hints; never a merge decision."""

    target_context = await _context(session, item_id)
    if (
        target_context is None
        or target_context[0].merged_into_id is not None
        or target_context[0].editorial_state == "deleted"
    ):
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_UNAVAILABLE")
    target, target_manufacturer, _target_brand, target_series, _target_scale = target_context
    rows = cast(
        list[CatalogueContext],
        list(
            (
                await session.execute(
                    _context_statement()
                    .where(
                        CatalogueItem.id != target.id,
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueItem.editorial_state != "deleted",
                        CatalogueItem.manufacturer_id == target.manufacturer_id,
                    )
                    .order_by(CatalogueItem.normalized_name, CatalogueItem.id)
                )
            ).all()
        ),
    )
    item_ids = [target.id, *(row[0].id for row in rows)]
    aliases = await _aliases_by_item(session, item_ids)
    target_names = {target.normalized_name} | {
        alias.normalized_value for alias in aliases[target.id]
    }
    candidates: list[CatalogueMergeCandidate] = []
    for item, manufacturer, brand, series, scale in rows:
        signals: list[str] = ["same_manufacturer"]
        candidate_names = {item.normalized_name} | {
            alias.normalized_value for alias in aliases[item.id]
        }
        if target.normalized_name == item.normalized_name:
            signals.append("same_normalized_name")
        if target_names & candidate_names:
            signals.append("shared_identity_name")
        if (
            target_series is not None
            and series is not None
            and target_series.id == series.id
            and target.issue_number is not None
            and target.issue_number == item.issue_number
        ):
            signals.append("same_series_issue")
        if len(signals) == 1:
            continue
        if target.scale_id is not None and target.scale_id == item.scale_id:
            signals.append("same_scale")
        candidates.append(
            CatalogueMergeCandidate(
                item=item,
                manufacturer=manufacturer,
                brand=brand,
                series=series,
                scale=scale,
                aliases=tuple(alias.value for alias in aliases[item.id]),
                signals=tuple(signals),
            )
        )
    candidates.sort(
        key=lambda candidate: (
            -len(candidate.signals),
            candidate.item.normalized_name,
            str(candidate.item.id),
        )
    )
    return candidates[:limit]


async def merge_item(session: AsyncSession, *, item_id: UUID) -> CatalogueMergeCandidate:
    context = await _context(session, item_id)
    if (
        context is None
        or context[0].merged_into_id is not None
        or context[0].editorial_state == "deleted"
    ):
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_UNAVAILABLE")
    item, manufacturer, brand, series, scale = context
    aliases = await _aliases_by_item(session, [item.id])
    return CatalogueMergeCandidate(
        item=item,
        manufacturer=manufacturer,
        brand=brand,
        series=series,
        scale=scale,
        aliases=tuple(alias.value for alias in aliases[item.id]),
        signals=(),
    )


async def search_merge_items(
    session: AsyncSession, *, query: str, limit: int = 20
) -> list[CatalogueMergeCandidate]:
    """Search active Catalogue records for the human-facing duplicate picker."""

    normalized = normalize_catalogue_search_text(query)
    rows = cast(
        list[CatalogueContext],
        list(
            (
                await session.execute(
                    _context_statement()
                    .where(
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueItem.editorial_state != "deleted",
                        catalogue_search_predicate(normalized),
                    )
                    .order_by(
                        CatalogueManufacturer.name,
                        CatalogueItem.normalized_name,
                        CatalogueItem.id,
                    )
                    .limit(limit)
                )
            ).all()
        ),
    )
    aliases = await _aliases_by_item(session, [row[0].id for row in rows])
    return [
        CatalogueMergeCandidate(
            item=item,
            manufacturer=manufacturer,
            brand=brand,
            series=series,
            scale=scale,
            aliases=tuple(alias.value for alias in aliases[item.id]),
            signals=(),
        )
        for item, manufacturer, brand, series, scale in rows
    ]


def _item_values(context: CatalogueContext, aliases: list[CatalogueAlias]) -> dict[str, object]:
    item, manufacturer, brand, series, scale = context
    return {
        "id": str(item.id),
        "manufacturer_id": str(manufacturer.id),
        "manufacturer": manufacturer.name,
        "brand_id": str(brand.id) if brand else None,
        "brand": brand.name if brand else None,
        "series_id": str(series.id) if series else None,
        "series": series.name if series else None,
        "scale_id": str(scale.id) if scale else None,
        "scale": scale.display_name if scale else None,
        "name": item.name,
        "normalized_name": item.normalized_name,
        "article_number": item.article_number,
        "issue_number": item.issue_number,
        "prototype_model": item.prototype_model,
        "colour_name": item.colour_name,
        "release_date": item.release_date.isoformat() if item.release_date else None,
        "aliases": [alias.value for alias in aliases],
        "merged_into_id": str(item.merged_into_id) if item.merged_into_id else None,
        "updated_at": item.updated_at.isoformat(),
    }


def _canonical_differences(
    survivor: dict[str, object], duplicate: dict[str, object]
) -> tuple[tuple[dict[str, object], ...], tuple[dict[str, str], ...]]:
    fields = (
        "manufacturer",
        "brand",
        "series",
        "scale",
        "name",
        "article_number",
        "issue_number",
        "prototype_model",
        "colour_name",
        "release_date",
    )
    differences: list[dict[str, object]] = []
    for field in fields:
        if survivor[field] != duplicate[field]:
            differences.append(
                {
                    "field": field,
                    "survivor": survivor[field],
                    "duplicate": duplicate[field],
                }
            )

    conflicts: list[dict[str, str]] = []
    identity_ids = {
        "manufacturer": "manufacturer_id",
        "brand": "brand_id",
        "series": "series_id",
        "scale": "scale_id",
    }
    for field, identity_field in identity_ids.items():
        survivor_value = survivor[identity_field]
        duplicate_value = duplicate[identity_field]
        if field == "manufacturer" and survivor_value != duplicate_value:
            conflicts.append({"field": field, "code": "incompatible_manufacturer"})
        elif (
            survivor_value is not None
            and duplicate_value is not None
            and survivor_value != duplicate_value
        ):
            conflicts.append({"field": field, "code": f"incompatible_{field}"})

    string_identity = {
        "issue_number": 64,
        "prototype_model": 200,
        "colour_name": 100,
    }
    for field, maximum_length in string_identity.items():
        left = survivor[field]
        right = duplicate[field]
        if isinstance(left, str) and isinstance(right, str):
            if _normalized_optional(left, maximum_length) != _normalized_optional(
                right, maximum_length
            ):
                conflicts.append({"field": field, "code": f"incompatible_{field}"})
    if (
        survivor["release_date"] is not None
        and duplicate["release_date"] is not None
        and survivor["release_date"] != duplicate["release_date"]
    ):
        conflicts.append({"field": "release_date", "code": "incompatible_release_date"})
    return tuple(differences), tuple(conflicts)


async def _relation_rows(
    session: AsyncSession, survivor_id: UUID, duplicate_id: UUID
) -> dict[str, list[Any]]:
    pair = [survivor_id, duplicate_id]
    return {
        "collection_items": list(
            (
                await session.execute(
                    select(CollectionItem.id, CollectionItem.catalogue_item_id)
                    .where(CollectionItem.catalogue_item_id.in_(pair))
                    .order_by(CollectionItem.id)
                )
            ).all()
        ),
        "wishlist_items": list(
            (
                await session.execute(
                    select(
                        WishlistItem.id,
                        WishlistItem.user_id,
                        WishlistItem.catalogue_item_id,
                        WishlistItem.fulfilled_at,
                        WishlistItem.dismissed_at,
                        WishlistItem.deleted_at,
                    )
                    .where(WishlistItem.catalogue_item_id.in_(pair))
                    .order_by(WishlistItem.id)
                )
            ).all()
        ),
        "presentation_group_items": list(
            (
                await session.execute(
                    select(
                        CataloguePresentationGroupItem.presentation_group_id,
                        CataloguePresentationGroupItem.catalogue_item_id,
                        CataloguePresentationGroupItem.ordinal,
                    )
                    .where(CataloguePresentationGroupItem.catalogue_item_id.in_(pair))
                    .order_by(
                        CataloguePresentationGroupItem.presentation_group_id,
                        CataloguePresentationGroupItem.ordinal,
                    )
                )
            ).all()
        ),
        "source_links": list(
            (
                await session.execute(
                    select(
                        CatalogueItemSourceLink.id,
                        CatalogueItemSourceLink.catalogue_item_id,
                        CatalogueItemSourceLink.source_id,
                        CatalogueItemSourceLink.source_record_key,
                    )
                    .where(CatalogueItemSourceLink.catalogue_item_id.in_(pair))
                    .order_by(CatalogueItemSourceLink.id)
                )
            ).all()
        ),
        "variants": list(
            (
                await session.execute(
                    select(
                        CatalogueVariant.id,
                        CatalogueVariant.catalogue_item_id,
                        CatalogueVariant.normalized_designation,
                        CatalogueVariant.execution_type,
                        CatalogueVariant.source_record_id,
                        CatalogueVariant.source_fact_key,
                        CatalogueVariant.confirmation_state,
                        CatalogueVariant.display_order,
                        CatalogueVariant.display_name_ru,
                        CatalogueVariant.display_name_en,
                        CatalogueVariant.livery_ru,
                        CatalogueVariant.livery_en,
                        CatalogueVariant.modification_ru,
                        CatalogueVariant.modification_en,
                        CatalogueVariant.equipment_ru,
                        CatalogueVariant.equipment_en,
                    )
                    .where(CatalogueVariant.catalogue_item_id.in_(pair))
                    .order_by(CatalogueVariant.id)
                )
            ).all()
        ),
        "execution_colours": list(
            (
                await session.execute(
                    select(
                        CatalogueColourVariant.id,
                        CatalogueColourVariant.catalogue_item_id,
                        CatalogueColourVariant.execution_id,
                        CatalogueColourVariant.confirmation_state,
                        CatalogueColourVariant.source_record_id,
                        CatalogueColourVariant.source_fact_key,
                    )
                    .where(CatalogueColourVariant.catalogue_item_id.in_(pair))
                    .order_by(CatalogueColourVariant.id)
                )
            ).all()
        ),
        "execution_colour_media_reviews": list(
            (
                await session.execute(
                    select(
                        CatalogueColourMediaReview.id,
                        CatalogueColourMediaReview.catalogue_item_id,
                        CatalogueColourMediaReview.colour_variant_id,
                        CatalogueColourMediaReview.catalogue_media_id,
                        CatalogueColourMediaReview.decision,
                        CatalogueColourMediaReview.review_fingerprint,
                    )
                    .where(CatalogueColourMediaReview.catalogue_item_id.in_(pair))
                    .order_by(CatalogueColourMediaReview.id)
                )
            ).all()
        ),
        "article_assignments": list(
            (
                await session.execute(
                    select(
                        CatalogueArticleAssignment.id,
                        CatalogueArticleAssignment.catalogue_item_id,
                        CatalogueArticleAssignment.article_code_id,
                        CatalogueArticleAssignment.catalogue_variant_id,
                        CatalogueArticleAssignment.source_record_id,
                        CatalogueArticleAssignment.source_fact_key,
                    )
                    .where(CatalogueArticleAssignment.catalogue_item_id.in_(pair))
                    .order_by(CatalogueArticleAssignment.id)
                )
            ).all()
        ),
        "price_evidence": list(
            (
                await session.execute(
                    select(
                        CataloguePriceEvidence.id,
                        CataloguePriceEvidence.catalogue_item_id,
                        CataloguePriceEvidence.catalogue_variant_id,
                        CataloguePriceEvidence.article_assignment_id,
                        CataloguePriceEvidence.source_record_id,
                        CataloguePriceEvidence.source_fact_key,
                    )
                    .where(CataloguePriceEvidence.catalogue_item_id.in_(pair))
                    .order_by(CataloguePriceEvidence.id)
                )
            ).all()
        ),
        "production_assignments": list(
            (
                await session.execute(
                    select(
                        CatalogueProductionAssignment.id,
                        CatalogueProductionAssignment.catalogue_item_id,
                        CatalogueProductionAssignment.catalogue_variant_id,
                        CatalogueProductionAssignment.manufacturer_id,
                        CatalogueProductionAssignment.role,
                        CatalogueProductionAssignment.source_record_id,
                        CatalogueProductionAssignment.source_fact_key,
                    )
                    .where(CatalogueProductionAssignment.catalogue_item_id.in_(pair))
                    .order_by(CatalogueProductionAssignment.id)
                )
            ).all()
        ),
        "dismissals": list(
            (
                await session.execute(
                    select(
                        CatalogueMatchDismissal.id,
                        CatalogueMatchDismissal.catalogue_item_id,
                        CatalogueMatchDismissal.collection_item_id,
                        CatalogueMatchDismissal.candidate_sha256,
                    )
                    .where(CatalogueMatchDismissal.catalogue_item_id.in_(pair))
                    .order_by(CatalogueMatchDismissal.id)
                )
            ).all()
        ),
        "contributions": list(
            (
                await session.execute(
                    select(
                        CatalogueContribution.id,
                        CatalogueContribution.status,
                        CatalogueContribution.target_catalogue_item_id,
                        CatalogueContribution.resulting_catalogue_item_id,
                        CatalogueContribution.updated_at,
                    )
                    .where(
                        (CatalogueContribution.target_catalogue_item_id.in_(pair))
                        | (CatalogueContribution.resulting_catalogue_item_id.in_(pair))
                    )
                    .order_by(CatalogueContribution.id)
                )
            ).all()
        ),
        "source_records": list(
            (
                await session.execute(
                    select(
                        CatalogueSourceRecord.id,
                        CatalogueSourceRecord.status,
                        CatalogueSourceRecord.target_catalogue_item_id,
                        CatalogueSourceRecord.updated_at,
                    )
                    .where(CatalogueSourceRecord.target_catalogue_item_id.in_(pair))
                    .order_by(CatalogueSourceRecord.id)
                )
            ).all()
        ),
        "fact_assertions": list(
            (
                await session.execute(
                    select(
                        CatalogueFactAssertion.id,
                        CatalogueFactAssertion.catalogue_item_id,
                        CatalogueFactAssertion.original_catalogue_item_id,
                        CatalogueFactAssertion.fact_key,
                        CatalogueFactAssertion.value_sha256,
                        CatalogueFactAssertion.evidence_status,
                        CatalogueFactAssertion.updated_at,
                    )
                    .where(CatalogueFactAssertion.catalogue_item_id.in_(pair))
                    .order_by(CatalogueFactAssertion.id)
                )
            ).all()
        ),
        "inbound_tombstones": list(
            (
                await session.execute(
                    select(CatalogueItem.id, CatalogueItem.updated_at)
                    .where(CatalogueItem.merged_into_id == duplicate_id)
                    .order_by(CatalogueItem.id)
                )
            ).all()
        ),
        "illustration_item_plans": list(
            (
                await session.execute(
                    select(
                        CatalogueIllustrationItemPlan.id,
                        CatalogueIllustrationItemPlan.catalogue_item_id,
                        CatalogueIllustrationItemPlan.illustration_job_id,
                        CatalogueIllustrationItemPlan.planning_status,
                        CatalogueIllustrationItemPlan.coverage_granularity,
                        CatalogueIllustrationItemPlan.updated_at,
                    )
                    .where(CatalogueIllustrationItemPlan.catalogue_item_id.in_(pair))
                    .order_by(CatalogueIllustrationItemPlan.id)
                )
            ).all()
        ),
        "catalogue_media": list(
            (
                await session.execute(
                    select(
                        CatalogueMedia.id,
                        CatalogueMedia.catalogue_item_id,
                        CatalogueMedia.original_target_catalogue_item_id,
                        CatalogueMedia.processing_status,
                        CatalogueMedia.is_primary,
                        CatalogueMedia.content_sha256,
                        CatalogueMedia.duplicate_of_id,
                        CatalogueMedia.sort_order,
                        CatalogueMedia.review_fingerprint,
                        CatalogueMedia.updated_at,
                    )
                    .where(CatalogueMedia.catalogue_item_id.in_(pair))
                    .order_by(CatalogueMedia.id)
                )
            ).all()
        ),
        "catalogue_media_derivatives": list(
            (
                await session.execute(
                    select(
                        CatalogueMediaDerivative.id,
                        CatalogueMediaDerivative.catalogue_media_id,
                        CatalogueMediaDerivative.kind,
                        CatalogueMediaDerivative.byte_size,
                        CatalogueMediaDerivative.width,
                        CatalogueMediaDerivative.height,
                        CatalogueMediaDerivative.updated_at,
                    )
                    .join(
                        CatalogueMedia,
                        CatalogueMedia.id == CatalogueMediaDerivative.catalogue_media_id,
                    )
                    .where(CatalogueMedia.catalogue_item_id.in_(pair))
                    .order_by(CatalogueMediaDerivative.id)
                )
            ).all()
        ),
        "media_selections": list(
            (
                await session.execute(
                    select(
                        CatalogueItemMediaSelection.id,
                        CatalogueItemMediaSelection.catalogue_item_id,
                        CatalogueItemMediaSelection.catalogue_media_id,
                        CatalogueItemMediaSelection.content_sha256,
                        CatalogueItemMediaSelection.selection_fingerprint,
                        CatalogueItemMediaSelection.source,
                        CatalogueItemMediaSelection.superseded_at,
                        CatalogueItemMediaSelection.created_at,
                        CatalogueItemMediaSelection.updated_at,
                    )
                    .where(CatalogueItemMediaSelection.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueItemMediaSelection.catalogue_item_id,
                        CatalogueItemMediaSelection.created_at,
                        CatalogueItemMediaSelection.id,
                    )
                )
            ).all()
        ),
        "media_decisions": list(
            (
                await session.execute(
                    select(
                        CatalogueItemMediaDecision.id,
                        CatalogueItemMediaDecision.catalogue_item_id,
                        CatalogueItemMediaDecision.catalogue_media_id,
                        CatalogueItemMediaDecision.content_sha256,
                        CatalogueItemMediaDecision.selection_fingerprint,
                        CatalogueItemMediaDecision.decision,
                        CatalogueItemMediaDecision.decision_source,
                        CatalogueItemMediaDecision.superseded_at,
                        CatalogueItemMediaDecision.created_at,
                        CatalogueItemMediaDecision.updated_at,
                    )
                    .where(CatalogueItemMediaDecision.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueItemMediaDecision.catalogue_item_id,
                        CatalogueItemMediaDecision.created_at,
                        CatalogueItemMediaDecision.id,
                    )
                )
            ).all()
        ),
        "item_publications": list(
            (
                await session.execute(
                    select(
                        CatalogueMediaItemPublication.id,
                        CatalogueMediaItemPublication.catalogue_item_id,
                        CatalogueMediaItemPublication.event_number,
                        CatalogueMediaItemPublication.event_type,
                        CatalogueMediaItemPublication.catalogue_media_id,
                        CatalogueMediaItemPublication.decision_id,
                        CatalogueMediaItemPublication.selection_id,
                        CatalogueMediaItemPublication.content_sha256,
                        CatalogueMediaItemPublication.selection_fingerprint,
                        CatalogueMediaItemPublication.media_review_fingerprint,
                        CatalogueMediaItemPublication.canonical_review_fingerprint,
                        CatalogueMediaItemPublication.derivative_manifest_fingerprint,
                        CatalogueMediaItemPublication.item_facts_fingerprint,
                        CatalogueMediaItemPublication.readiness_fingerprint,
                        CatalogueMediaItemPublication.publication_request_fingerprint,
                        CatalogueMediaItemPublication.created_at,
                        CatalogueMediaItemPublication.updated_at,
                    )
                    .where(CatalogueMediaItemPublication.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueMediaItemPublication.catalogue_item_id,
                        CatalogueMediaItemPublication.event_number,
                    )
                )
            ).all()
        ),
        "cohort_publication_memberships": list(
            (
                await session.execute(
                    select(
                        CatalogueMediaCohortPublication.id,
                        CatalogueMediaCohortPublication.scope_kind,
                        CatalogueMediaCohortPublication.scope_key,
                        CatalogueMediaCohortPublication.readiness_fingerprint,
                        CatalogueMediaCohortPublication.revoked_at,
                        CatalogueMediaCohortPublicationItem.catalogue_item_id,
                        CatalogueMediaCohortPublicationItem.catalogue_media_id,
                        CatalogueMediaCohortPublicationItem.decision_id,
                        CatalogueMediaCohortPublicationItem.selection_id,
                        CatalogueMediaCohortPublicationItem.content_sha256,
                        CatalogueMediaCohortPublicationItem.selection_fingerprint,
                    )
                    .join(
                        CatalogueMediaCohortPublicationItem,
                        CatalogueMediaCohortPublicationItem.publication_id
                        == CatalogueMediaCohortPublication.id,
                    )
                    .where(CatalogueMediaCohortPublicationItem.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueMediaCohortPublicationItem.catalogue_item_id,
                        CatalogueMediaCohortPublication.published_at,
                        CatalogueMediaCohortPublication.id,
                    )
                )
            ).all()
        ),
        "quick_publish_intents": list(
            (
                await session.execute(
                    select(
                        CatalogueMediaQuickPublishIntent.id,
                        CatalogueMediaQuickPublishIntent.catalogue_item_id,
                        CatalogueMediaQuickPublishIntent.catalogue_media_id,
                        CatalogueMediaQuickPublishIntent.status,
                        CatalogueMediaQuickPublishIntent.current_step,
                        CatalogueMediaQuickPublishIntent.expected_item_facts_fingerprint,
                        CatalogueMediaQuickPublishIntent.expected_selection_id,
                        CatalogueMediaQuickPublishIntent.expected_selection_media_id,
                        CatalogueMediaQuickPublishIntent.expected_selection_fingerprint,
                        CatalogueMediaQuickPublishIntent.expected_publication_id,
                        CatalogueMediaQuickPublishIntent.expected_publication_event_number,
                        CatalogueMediaQuickPublishIntent.content_sha256,
                        CatalogueMediaQuickPublishIntent.media_review_fingerprint,
                        CatalogueMediaQuickPublishIntent.selection_id,
                        CatalogueMediaQuickPublishIntent.selection_fingerprint,
                        CatalogueMediaQuickPublishIntent.decision_id,
                        CatalogueMediaQuickPublishIntent.publication_id,
                        CatalogueMediaQuickPublishIntent.updated_at,
                    )
                    .where(CatalogueMediaQuickPublishIntent.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueMediaQuickPublishIntent.catalogue_item_id,
                        CatalogueMediaQuickPublishIntent.created_at,
                        CatalogueMediaQuickPublishIntent.id,
                    )
                )
            ).all()
        ),
        "batch_publication_items": list(
            (
                await session.execute(
                    select(
                        CatalogueMediaBatchPublicationItem.id,
                        CatalogueMediaBatchPublicationItem.batch_id,
                        CatalogueMediaBatchPublicationItem.catalogue_item_id,
                        CatalogueMediaBatchPublicationItem.execution_state,
                        CatalogueMediaBatchPublicationItem.result,
                        CatalogueMediaBatchPublicationItem.expected_publication_fingerprint,
                        CatalogueMediaBatchPublicationItem.catalogue_media_id,
                        CatalogueMediaBatchPublicationItem.publication_id,
                        CatalogueMediaBatchPublication.status,
                        CatalogueMediaBatchPublication.request_fingerprint,
                        CatalogueMediaBatchPublicationItem.updated_at,
                    )
                    .join(
                        CatalogueMediaBatchPublication,
                        CatalogueMediaBatchPublication.id
                        == CatalogueMediaBatchPublicationItem.batch_id,
                    )
                    .where(CatalogueMediaBatchPublicationItem.catalogue_item_id.in_(pair))
                    .order_by(
                        CatalogueMediaBatchPublicationItem.catalogue_item_id,
                        CatalogueMediaBatchPublication.created_at,
                        CatalogueMediaBatchPublicationItem.ordinal,
                    )
                )
            ).all()
        ),
    }


def _json_relation_rows(rows: dict[str, list[Any]]) -> dict[str, object]:
    return {
        key: [
            [
                value.hex()
                if isinstance(value, bytes)
                else value.isoformat()
                if hasattr(value, "isoformat")
                else str(value)
                if isinstance(value, UUID)
                else value
                for value in row
            ]
            for row in values
        ]
        for key, values in rows.items()
    }


_ACTIVE_QUICK_PUBLISH_STATUSES = {
    "awaiting_upload",
    "processing",
    "advancing",
    "verification_failed",
}
_ACTIVE_BATCH_STATUSES = {"queued", "running"}


async def _merge_media_summary(
    session: AsyncSession,
    *,
    survivor_item_id: UUID,
    duplicate_item_id: UUID,
    rows: dict[str, list[Any]],
) -> dict[str, object]:
    pair = [survivor_item_id, duplicate_item_id]
    public_rows = await approved_primary_rows(session, pair, derivative_kind="thumbnail")

    def side(item_id: UUID) -> dict[str, object]:
        media = [row for row in rows["catalogue_media"] if row[1] == item_id]
        selections = [row for row in rows["media_selections"] if row[1] == item_id]
        decisions = [row for row in rows["media_decisions"] if row[1] == item_id]
        publications = [row for row in rows["item_publications"] if row[1] == item_id]
        cohort_memberships = [
            row for row in rows["cohort_publication_memberships"] if row[5] == item_id
        ]
        quick_intents = [row for row in rows["quick_publish_intents"] if row[1] == item_id]
        batch_items = [row for row in rows["batch_publication_items"] if row[2] == item_id]
        active_selection = next(
            (row for row in reversed(selections) if row[6] is None),
            None,
        )
        active_decision = next(
            (row for row in reversed(decisions) if row[7] is None),
            None,
        )
        latest_publication = publications[-1] if publications else None
        public = public_rows.get(item_id)
        public_media_id = public[0].id if public is not None else None
        preview_media_id = (
            public_media_id
            or (active_selection[2] if active_selection is not None else None)
            or next(
                (row[0] for row in media if row[3] == CatalogueMediaStatus.APPROVED),
                None,
            )
        )
        return {
            "catalogue_media_count": len(media),
            "selection_history_count": len(selections),
            "decision_history_count": len(decisions),
            "item_publication_history_count": len(publications),
            "cohort_publication_history_count": len(cohort_memberships),
            "quick_publish_history_count": len(quick_intents),
            "batch_publication_history_count": len(batch_items),
            "active_selection_id": str(active_selection[0]) if active_selection else None,
            "active_selection_media_id": str(active_selection[2]) if active_selection else None,
            "active_decision_id": str(active_decision[0]) if active_decision else None,
            "latest_item_publication_id": (
                str(latest_publication[0]) if latest_publication else None
            ),
            "latest_item_publication_event": (
                latest_publication[3] if latest_publication else None
            ),
            "current_public_media_id": str(public_media_id) if public_media_id else None,
            "preview_media_id": str(preview_media_id) if preview_media_id else None,
            "public_image_available": public is not None,
            "active_quick_publish_count": sum(
                row[3] in _ACTIVE_QUICK_PUBLISH_STATUSES for row in quick_intents
            ),
            "active_batch_publication_count": sum(
                row[8] in _ACTIVE_BATCH_STATUSES and row[3] != "completed" for row in batch_items
            ),
        }

    survivor = side(survivor_item_id)
    duplicate = side(duplicate_item_id)
    survivor_public = bool(survivor["public_image_available"])
    duplicate_public = bool(duplicate["public_image_available"])
    duplicate_media_count = cast(int, duplicate["catalogue_media_count"])
    return {
        "survivor": survivor,
        "duplicate": duplicate,
        "survivor_public_image_outcome": (
            "preserved" if survivor_public else "remains_unpublished"
        ),
        "duplicate_public_image_outcome": ("not_transferred" if duplicate_public else "none"),
        "moved_duplicate_media_count": duplicate_media_count,
        "moved_media_requires_new_selection": duplicate_media_count > 0,
        "moved_media_requires_new_suitability": duplicate_media_count > 0,
        "moved_media_requires_new_publication": duplicate_media_count > 0,
        "history_policy": "retained_on_original_item_ids",
        "active_quick_publish_count": cast(int, survivor["active_quick_publish_count"])
        + cast(int, duplicate["active_quick_publish_count"]),
        "active_batch_publication_count": cast(int, survivor["active_batch_publication_count"])
        + cast(int, duplicate["active_batch_publication_count"]),
    }


async def build_merge_preview(
    session: AsyncSession,
    *,
    survivor_item_id: UUID,
    duplicate_item_id: UUID,
) -> CatalogueMergePlan:
    if survivor_item_id == duplicate_item_id:
        raise CatalogueMergeError("CATALOGUE_MERGE_SELF")
    contexts = {
        item_id: await _context(session, item_id)
        for item_id in (survivor_item_id, duplicate_item_id)
    }
    if any(context is None for context in contexts.values()):
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_UNAVAILABLE")
    survivor_context = cast(CatalogueContext, contexts[survivor_item_id])
    duplicate_context = cast(CatalogueContext, contexts[duplicate_item_id])
    if (
        survivor_context[0].editorial_state == "deleted"
        or duplicate_context[0].editorial_state == "deleted"
    ):
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_UNAVAILABLE")
    if (
        survivor_context[0].merged_into_id is not None
        or duplicate_context[0].merged_into_id is not None
    ):
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_ALREADY_MERGED")

    aliases = await _aliases_by_item(session, [survivor_item_id, duplicate_item_id])
    survivor = _item_values(survivor_context, aliases[survivor_item_id])
    duplicate = _item_values(duplicate_context, aliases[duplicate_item_id])
    differences, conflicts = _canonical_differences(survivor, duplicate)
    survivor_names = {survivor_context[0].normalized_name} | {
        alias.normalized_value for alias in aliases[survivor_item_id]
    }
    duplicate_names = {duplicate_context[0].normalized_name} | {
        alias.normalized_value for alias in aliases[duplicate_item_id]
    }
    same_series_issue = (
        survivor_context[0].series_id is not None
        and survivor_context[0].series_id == duplicate_context[0].series_id
        and survivor_context[0].issue_number is not None
        and survivor_context[0].issue_number == duplicate_context[0].issue_number
    )
    duplicate_identity_supported = survivor_context[0].manufacturer_id == duplicate_context[
        0
    ].manufacturer_id and (bool(survivor_names & duplicate_names) or same_series_issue)
    if not duplicate_identity_supported:
        conflicts = (
            *conflicts,
            {"field": "identity", "code": "insufficient_duplicate_identity"},
        )
    relation_rows = await _relation_rows(session, survivor_item_id, duplicate_item_id)
    media_summary = await _merge_media_summary(
        session,
        survivor_item_id=survivor_item_id,
        duplicate_item_id=duplicate_item_id,
        rows=relation_rows,
    )
    if media_summary["active_quick_publish_count"]:
        conflicts = (
            *conflicts,
            {"field": "media_workflow", "code": "active_quick_publish"},
        )
    if media_summary["active_batch_publication_count"]:
        conflicts = (
            *conflicts,
            {"field": "media_workflow", "code": "active_batch_publication"},
        )

    # The execution foundation intentionally does not reconcile base identities.
    # Keep the older merge workflow fail-closed until an explicit evidence-aware
    # reconciliation contract exists; never move exact colour approvals implicitly.
    if (
        relation_rows["execution_colours"]
        or relation_rows["execution_colour_media_reviews"]
        or any(
            row[6] != "draft" or row[7] != 0 or any(value is not None for value in row[8:])
            for row in relation_rows["variants"]
        )
    ):
        conflicts = (
            *conflicts,
            {"field": "executions", "code": "execution_reconciliation_required"},
        )

    survivor_variant_keys = {
        (row[2], row[3])
        for row in relation_rows["variants"]
        if row[1] == survivor_item_id and row[2] is not None
    }
    duplicate_variant_keys = {
        (row[2], row[3])
        for row in relation_rows["variants"]
        if row[1] == duplicate_item_id and row[2] is not None
    }
    if survivor_variant_keys & duplicate_variant_keys:
        conflicts = (
            *conflicts,
            {"field": "variants", "code": "ambiguous_variant_collision"},
        )

    illustration_plans = relation_rows["illustration_item_plans"]
    illustration_job_ids = {row[2] for row in illustration_plans if row[2] is not None}
    if len(illustration_job_ids) > 1:
        conflicts = (
            *conflicts,
            {"field": "illustration_target", "code": "ambiguous_illustration_target"},
        )

    survivor_aliases = {alias.normalized_value for alias in aliases[survivor_item_id]}
    duplicate_aliases = aliases[duplicate_item_id]
    alias_deduplicated = sum(
        alias.normalized_value in survivor_aliases for alias in duplicate_aliases
    )
    media_rows = relation_rows["catalogue_media"]
    survivor_checksums = {
        row[5] for row in media_rows if row[1] == survivor_item_id and row[5] is not None
    }
    duplicate_checksums = {
        row[5] for row in media_rows if row[1] == duplicate_item_id and row[5] is not None
    }
    media_checksum_collisions = len(survivor_checksums & duplicate_checksums)
    affected = {
        "collection_items": sum(
            row[1] == duplicate_item_id for row in relation_rows["collection_items"]
        ),
        "wishlist_items": sum(
            row[2] == duplicate_item_id for row in relation_rows["wishlist_items"]
        ),
        "presentation_group_items": sum(
            row[1] == duplicate_item_id for row in relation_rows["presentation_group_items"]
        ),
        "source_links": sum(row[1] == duplicate_item_id for row in relation_rows["source_links"]),
        "aliases": len(duplicate_aliases),
        "variants": sum(row[1] == duplicate_item_id for row in relation_rows["variants"]),
        "article_assignments": sum(
            row[1] == duplicate_item_id for row in relation_rows["article_assignments"]
        ),
        "price_evidence": sum(
            row[1] == duplicate_item_id for row in relation_rows["price_evidence"]
        ),
        "production_assignments": sum(
            row[1] == duplicate_item_id for row in relation_rows["production_assignments"]
        ),
        "dismissals": sum(row[1] == duplicate_item_id for row in relation_rows["dismissals"]),
        "contributions": len(relation_rows["contributions"]),
        "pending_contributions": sum(
            row[1] == CatalogueContributionStatus.PENDING and row[2] == duplicate_item_id
            for row in relation_rows["contributions"]
        ),
        "source_records": len(relation_rows["source_records"]),
        "fact_assertions": sum(
            row[1] == duplicate_item_id for row in relation_rows["fact_assertions"]
        ),
        "inbound_tombstones": len(relation_rows["inbound_tombstones"]),
        "illustration_item_plans": sum(row[1] == duplicate_item_id for row in illustration_plans),
        "catalogue_media": sum(row[1] == duplicate_item_id for row in media_rows),
        "catalogue_media_approved": sum(
            row[1] == duplicate_item_id and row[3] == CatalogueMediaStatus.APPROVED
            for row in media_rows
        ),
        "catalogue_media_pending": sum(
            row[1] == duplicate_item_id
            and row[3]
            in {
                CatalogueMediaStatus.AWAITING_UPLOAD,
                CatalogueMediaStatus.QUARANTINED,
                CatalogueMediaStatus.PROCESSING,
                CatalogueMediaStatus.PENDING_REVIEW,
            }
            for row in media_rows
        ),
        "catalogue_media_historical": sum(
            row[1] == duplicate_item_id
            and row[3]
            in {
                CatalogueMediaStatus.REJECTED,
                CatalogueMediaStatus.WITHDRAWN,
                CatalogueMediaStatus.HIDDEN,
                CatalogueMediaStatus.DUPLICATE,
                CatalogueMediaStatus.FAILED,
            }
            for row in media_rows
        ),
        "catalogue_media_primaries": sum(
            row[1] == duplicate_item_id and row[4] for row in media_rows
        ),
        "catalogue_media_exact_collisions": media_checksum_collisions,
        "media_selections": len(relation_rows["media_selections"]),
        "media_decisions": len(relation_rows["media_decisions"]),
        "item_publications": len(relation_rows["item_publications"]),
        "cohort_publication_memberships": len(relation_rows["cohort_publication_memberships"]),
        "quick_publish_intents": len(relation_rows["quick_publish_intents"]),
        "batch_publication_items": len(relation_rows["batch_publication_items"]),
    }
    actions = {
        "rewire_collection_items": affected["collection_items"],
        "rewire_wishlist_items": affected["wishlist_items"],
        "reconcile_presentation_group_items": affected["presentation_group_items"],
        "rewire_source_links": affected["source_links"],
        "move_aliases": affected["aliases"] - alias_deduplicated,
        "deduplicate_aliases": alias_deduplicated,
        "move_variants": affected["variants"],
        "move_article_assignments": affected["article_assignments"],
        "move_price_evidence": affected["price_evidence"],
        "move_production_assignments": affected["production_assignments"],
        "remove_obsolete_dismissals": affected["dismissals"],
        "retain_historical_contributions": affected["contributions"],
        "retain_historical_source_records": affected["source_records"],
        "rewire_fact_assertions": affected["fact_assertions"],
        "retain_fact_assertion_original_targets": affected["fact_assertions"],
        "flatten_inbound_tombstones": affected["inbound_tombstones"],
        "reconcile_illustration_item_plan": affected["illustration_item_plans"],
        "rewire_catalogue_media": affected["catalogue_media"],
        "consolidate_catalogue_media_exact_duplicates": media_checksum_collisions,
        "retain_catalogue_media_rights_records": affected["catalogue_media"],
        "resolve_catalogue_media_primary": affected["catalogue_media_primaries"],
        "retain_media_selection_history": affected["media_selections"],
        "retain_media_decision_history": affected["media_decisions"],
        "retain_item_publication_history": affected["item_publications"],
        "retain_cohort_publication_history": affected["cohort_publication_memberships"],
        "retain_quick_publish_history": affected["quick_publish_intents"],
        "retain_batch_publication_history": affected["batch_publication_items"],
    }
    fingerprint_payload: dict[str, object] = {
        "survivor": survivor,
        "duplicate": duplicate,
        "relations": _json_relation_rows(relation_rows),
        "actions": actions,
        "media": media_summary,
        "conflicts": list(conflicts),
    }
    return CatalogueMergePlan(
        survivor=survivor,
        duplicate=duplicate,
        differences=differences,
        conflicts=conflicts,
        affected=affected,
        actions=actions,
        media=media_summary,
        preview_sha256=_fingerprint(fingerprint_payload),
        executable=not conflicts,
    )


async def _merge_catalogue_media(
    session: AsyncSession, *, survivor_item_id: UUID, duplicate_item_id: UUID
) -> None:
    """Rewire shared media while retaining declarations and deterministic publication state."""

    rows = list(
        await session.scalars(
            select(CatalogueMedia)
            .where(CatalogueMedia.catalogue_item_id.in_([survivor_item_id, duplicate_item_id]))
            .order_by(CatalogueMedia.created_at, CatalogueMedia.id)
            .with_for_update()
        )
    )
    if not rows:
        return
    original_targets = {row.id: row.catalogue_item_id for row in rows}
    survivor_primary = next(
        (
            row
            for row in rows
            if original_targets[row.id] == survivor_item_id
            and row.processing_status == CatalogueMediaStatus.APPROVED
            and row.is_primary
        ),
        None,
    )
    duplicate_primary = next(
        (
            row
            for row in rows
            if original_targets[row.id] == duplicate_item_id
            and row.processing_status == CatalogueMediaStatus.APPROVED
            and row.is_primary
        ),
        None,
    )
    max_survivor_order = max(
        (row.sort_order for row in rows if original_targets[row.id] == survivor_item_id),
        default=-1,
    )
    next_order = max_survivor_order + 1
    for row in rows:
        if original_targets[row.id] == duplicate_item_id:
            row.catalogue_item_id = survivor_item_id
            row.sort_order = next_order
            next_order += 1

    checksum_groups: dict[bytes, list[CatalogueMedia]] = {}
    for row in rows:
        if row.content_sha256 is not None:
            checksum_groups.setdefault(row.content_sha256, []).append(row)
    for group in checksum_groups.values():
        sides = {original_targets[row.id] for row in group}
        if sides != {survivor_item_id, duplicate_item_id}:
            continue
        canonical = min(
            group,
            key=lambda row: (
                row.processing_status != CatalogueMediaStatus.APPROVED,
                original_targets[row.id] != survivor_item_id,
                row.created_at,
                row.id,
            ),
        )
        canonical.duplicate_of_id = None
        for row in group:
            if row.id == canonical.id:
                continue
            row.duplicate_of_id = canonical.id
            row.is_primary = False
            if row.processing_status == CatalogueMediaStatus.APPROVED:
                row.processing_status = CatalogueMediaStatus.DUPLICATE

    for row in rows:
        row.is_primary = False
    preferred = survivor_primary
    if preferred is None or preferred.processing_status != CatalogueMediaStatus.APPROVED:
        preferred = duplicate_primary
    if preferred is None or preferred.processing_status != CatalogueMediaStatus.APPROVED:
        preferred = next(
            (
                row
                for row in sorted(
                    rows, key=lambda value: (value.sort_order, value.created_at, value.id)
                )
                if row.processing_status == CatalogueMediaStatus.APPROVED
            ),
            None,
        )
    if preferred is not None:
        preferred.is_primary = True
    for row in rows:
        if row.content_sha256 is not None:
            row.review_fingerprint = review_fingerprint(row)


async def _merge_illustration_item_plans(
    session: AsyncSession, *, survivor_item_id: UUID, duplicate_item_id: UUID
) -> None:
    rows = list(
        await session.scalars(
            select(CatalogueIllustrationItemPlan)
            .where(
                CatalogueIllustrationItemPlan.catalogue_item_id.in_(
                    [survivor_item_id, duplicate_item_id]
                )
            )
            .order_by(CatalogueIllustrationItemPlan.catalogue_item_id)
            .with_for_update()
        )
    )
    survivor = next((row for row in rows if row.catalogue_item_id == survivor_item_id), None)
    duplicate = next((row for row in rows if row.catalogue_item_id == duplicate_item_id), None)
    if duplicate is None:
        return
    if survivor is None:
        duplicate.catalogue_item_id = survivor_item_id
        return
    if survivor.illustration_job_id is None and duplicate.illustration_job_id is not None:
        survivor.illustration_job_id = duplicate.illustration_job_id
        survivor.planning_status = duplicate.planning_status
        survivor.coverage_granularity = duplicate.coverage_granularity
        survivor.source_key = duplicate.source_key
        survivor.source_record_key = duplicate.source_record_key
        survivor.unresolved_reason = duplicate.unresolved_reason
    await session.delete(duplicate)


async def execute_catalogue_merge(
    session: AsyncSession,
    *,
    survivor_item_id: UUID,
    duplicate_item_id: UUID,
    reviewer_user_id: UUID,
    reason: str,
    expected_preview_sha256: bytes,
) -> CatalogueMergeResult:
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise CatalogueMergeError("CATALOGUE_MERGE_REASON_REQUIRED")
    if survivor_item_id == duplicate_item_id:
        raise CatalogueMergeError("CATALOGUE_MERGE_SELF")

    locked_items = list(
        await session.scalars(
            select(CatalogueItem)
            .where(CatalogueItem.id.in_([survivor_item_id, duplicate_item_id]))
            .order_by(CatalogueItem.id)
            .with_for_update(key_share=True)
        )
    )
    if len(locked_items) != 2:
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_UNAVAILABLE")
    by_id = {item.id: item for item in locked_items}
    survivor_item = by_id[survivor_item_id]
    duplicate_item = by_id[duplicate_item_id]

    if duplicate_item.merged_into_id is not None:
        resolved_duplicate = await resolve_catalogue_item(session, duplicate_item.id, lock=True)
        resolved_survivor = await resolve_catalogue_item(session, survivor_item.id, lock=True)
        if (
            resolved_duplicate is not None
            and resolved_survivor is not None
            and resolved_duplicate[0].id == resolved_survivor[0].id
        ):
            merge = await session.scalar(
                select(CatalogueMerge).where(CatalogueMerge.duplicate_item_id == duplicate_item_id)
            )
            if merge is None:
                raise CatalogueMergeError("CATALOGUE_MERGE_HISTORY_MISSING")
            plan = await _stored_plan(session, merge, resolved_duplicate[0].id)
            return CatalogueMergeResult(
                merge=merge,
                plan=plan,
                canonical_survivor_id=resolved_duplicate[0].id,
                already_merged=True,
            )
        raise CatalogueMergeError("CATALOGUE_MERGE_ITEM_ALREADY_MERGED")
    if survivor_item.merged_into_id is not None:
        raise CatalogueMergeError("CATALOGUE_MERGE_SURVIVOR_OBSOLETE")

    groups = await lock_item_presentation_groups(session, [survivor_item_id, duplicate_item_id])
    plan = await build_merge_preview(
        session,
        survivor_item_id=survivor_item_id,
        duplicate_item_id=duplicate_item_id,
    )
    if plan.preview_sha256 != expected_preview_sha256:
        raise CatalogueMergeError("CATALOGUE_MERGE_PREVIEW_STALE")
    if not plan.executable:
        raise CatalogueMergeError("CATALOGUE_MERGE_CONFLICT")

    affected_scopes: set[tuple[str, str]] = set()
    for item in (survivor_item, duplicate_item):
        affected_scopes.add(
            (
                "series" if item.series_id else "manufacturer",
                str(item.series_id or item.manufacturer_id),
            )
        )
    affected_scopes.update(("presentation_group", group.key) for group in groups)

    await session.execute(
        text(
            "SET CONSTRAINTS "
            "fk_catalogue_article_assignments_variant_item, "
            "fk_catalogue_price_evidence_variant_item, "
            "fk_catalogue_price_evidence_assignment_item, "
            "fk_catalogue_production_assignments_variant_item DEFERRED"
        )
    )
    aliases = await _aliases_by_item(session, [survivor_item_id, duplicate_item_id])
    survivor_aliases = {alias.normalized_value for alias in aliases[survivor_item_id]}
    for alias in aliases[duplicate_item_id]:
        if alias.normalized_value in survivor_aliases:
            await session.delete(alias)
        else:
            alias.catalogue_item_id = survivor_item_id
            survivor_aliases.add(alias.normalized_value)

    # Preserve Wishlist history while resolving the one possible active-row collision first.
    duplicate_wishes = list(
        await session.scalars(
            select(WishlistItem)
            .where(WishlistItem.catalogue_item_id == duplicate_item_id)
            .with_for_update()
        )
    )
    for wish in duplicate_wishes:
        if (
            wish.fulfilled_at is None
            and wish.dismissed_at is None
            and wish.deleted_at is None
            and await session.scalar(
                select(WishlistItem.id).where(
                    WishlistItem.user_id == wish.user_id,
                    WishlistItem.catalogue_item_id == survivor_item_id,
                    WishlistItem.fulfilled_at.is_(None),
                    WishlistItem.dismissed_at.is_(None),
                    WishlistItem.deleted_at.is_(None),
                )
            )
            is not None
        ):
            wish.dismissed_at = utcnow()
        wish.catalogue_item_id = survivor_item_id

    duplicate_memberships = list(
        await session.scalars(
            select(CataloguePresentationGroupItem)
            .where(CataloguePresentationGroupItem.catalogue_item_id == duplicate_item_id)
            .with_for_update()
        )
    )
    for membership in duplicate_memberships:
        survivor_membership = await session.scalar(
            select(CataloguePresentationGroupItem).where(
                CataloguePresentationGroupItem.presentation_group_id
                == membership.presentation_group_id,
                CataloguePresentationGroupItem.catalogue_item_id == survivor_item_id,
            )
        )
        if survivor_membership is None:
            membership.catalogue_item_id = survivor_item_id
        else:
            await session.delete(membership)

    for model in (
        CatalogueArticleAssignment,
        CataloguePriceEvidence,
        CatalogueProductionAssignment,
        CatalogueVariant,
        CatalogueItemSourceLink,
        CatalogueFactAssertion,
        CollectionItem,
    ):
        await session.execute(
            update(model)
            .where(model.catalogue_item_id == duplicate_item_id)
            .values(catalogue_item_id=survivor_item_id)
        )
    await _merge_catalogue_media(
        session,
        survivor_item_id=survivor_item_id,
        duplicate_item_id=duplicate_item_id,
    )
    await _merge_illustration_item_plans(
        session,
        survivor_item_id=survivor_item_id,
        duplicate_item_id=duplicate_item_id,
    )
    await session.execute(
        delete(CatalogueMatchDismissal).where(
            CatalogueMatchDismissal.catalogue_item_id == duplicate_item_id
        )
    )
    await session.execute(
        update(CatalogueItem)
        .where(CatalogueItem.merged_into_id == duplicate_item_id)
        .values(merged_into_id=survivor_item_id)
    )
    now = utcnow()
    duplicate_item.merged_into_id = survivor_item_id
    duplicate_item.merged_at = now
    for group in groups:
        group.lock_version += 1
    for scope_kind, scope_key in sorted(affected_scopes):
        await publish_scope_revision(
            session,
            scope_kind,
            scope_key,
            reviewer_user_id,
            require_existing=True,
        )
    merge = CatalogueMerge(
        survivor_item_id=survivor_item_id,
        duplicate_item_id=duplicate_item_id,
        reviewer_user_id=reviewer_user_id,
        reason=cleaned_reason,
        preview_sha256=plan.preview_sha256,
        plan_summary_json={
            "survivor_item_id": str(survivor_item_id),
            "duplicate_item_id": str(duplicate_item_id),
            "affected": plan.affected,
            "actions": plan.actions,
            "media": plan.media,
            "differences": list(plan.differences),
        },
        created_at=now,
    )
    session.add(merge)
    await session.flush()
    return CatalogueMergeResult(
        merge=merge,
        plan=plan,
        canonical_survivor_id=survivor_item_id,
        already_merged=False,
    )


async def _stored_plan(
    session: AsyncSession, merge: CatalogueMerge, canonical_survivor_id: UUID
) -> CatalogueMergePlan:
    survivor_context = await _context(session, canonical_survivor_id)
    duplicate_context = await _context(session, merge.duplicate_item_id)
    if survivor_context is None or duplicate_context is None:
        raise CatalogueMergeError("CATALOGUE_MERGE_HISTORY_MISSING")
    aliases = await _aliases_by_item(session, [canonical_survivor_id, merge.duplicate_item_id])
    summary = merge.plan_summary_json
    affected_value = summary.get("affected", {})
    actions_value = summary.get("actions", {})
    differences_value = summary.get("differences", [])
    media_value = summary.get("media", {})
    affected = affected_value if isinstance(affected_value, dict) else {}
    actions = actions_value if isinstance(actions_value, dict) else {}
    differences = differences_value if isinstance(differences_value, list) else []
    return CatalogueMergePlan(
        survivor=_item_values(survivor_context, aliases[canonical_survivor_id]),
        duplicate=_item_values(duplicate_context, aliases[merge.duplicate_item_id]),
        differences=tuple(value for value in differences if isinstance(value, dict)),
        conflicts=(),
        affected={str(key): int(value) for key, value in affected.items()},
        actions={str(key): int(value) for key, value in actions.items()},
        media=media_value if isinstance(media_value, dict) else {},
        preview_sha256=merge.preview_sha256,
        executable=True,
    )
