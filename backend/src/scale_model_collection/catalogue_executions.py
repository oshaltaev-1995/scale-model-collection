"""Read and exact-media-review foundation for evidenced Item-local executions.

There is deliberately no importer, colour cross-product, base-cover fallback, or
collector mutation here. Callers own transactions for the internal review service.
"""

from dataclasses import dataclass
from datetime import timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_display_images import display_derivative
from scale_model_collection.catalogue_ingestion import sha256_json
from scale_model_collection.catalogue_media import review_fingerprint
from scale_model_collection.catalogue_media_review import (
    _derivative_manifest_fingerprint,
    _publication_rights_complete,
    item_facts_fingerprint,
)
from scale_model_collection.catalogue_reviewed_sources import public_reviewed_sources
from scale_model_collection.models import (
    AuditEvent,
    CatalogueColourMediaReview,
    CatalogueColourVariant,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    CatalogueSourceRecord,
    CatalogueVariant,
    User,
    UserStatus,
)
from scale_model_collection.security import utcnow

_EXECUTION_FIELDS = (
    "designation",
    "execution_type",
    "display_name_ru",
    "display_name_en",
    "livery_ru",
    "livery_en",
    "modification_ru",
    "modification_en",
    "equipment_ru",
    "equipment_en",
)
_COLOUR_FIELDS = ("colour_key", "name_ru", "name_en", "colour_hex")


class ExecutionReviewError(ValueError):
    """Stable service error; a future Owner HTTP adapter may map it explicitly."""


def _facts(
    row: CatalogueVariant | CatalogueColourVariant, fields: tuple[str, ...]
) -> dict[str, object]:
    return {field: getattr(row, field) for field in fields}


def _source_fact(
    record: CatalogueSourceRecord | None,
    *,
    item_id: UUID,
    collection: str,
    fact_key: str,
    expected: dict[str, object],
) -> bool:
    if (
        record is None
        or record.target_catalogue_item_id != item_id
        or record.status not in {"approved", "applied"}
        or record.reviewed_at is None
        or record.reviewed_candidate_sha256 != record.candidate_sha256
        or record.candidate_sha256 != sha256_json(record.candidate_json)
    ):
        return False
    facts = record.candidate_json.get(collection)
    if not isinstance(facts, list):
        return False
    matches = [
        fact for fact in facts if isinstance(fact, dict) and fact.get("source_fact_key") == fact_key
    ]
    return len(matches) == 1 and all(
        matches[0].get(key) == value for key, value in expected.items()
    )


def execution_is_evidenced(row: CatalogueVariant, source: CatalogueSourceRecord | None) -> bool:
    return row.confirmation_state == "confirmed" and _source_fact(
        source,
        item_id=row.catalogue_item_id,
        collection="variants",
        fact_key=row.source_fact_key,
        expected=_facts(row, _EXECUTION_FIELDS),
    )


def colour_is_evidenced(
    colour: CatalogueColourVariant,
    execution: CatalogueVariant,
    source: CatalogueSourceRecord | None,
) -> bool:
    return (
        colour.confirmation_state == "confirmed"
        and colour.execution_id == execution.id
        and colour.catalogue_item_id == execution.catalogue_item_id
        and _source_fact(
            source,
            item_id=colour.catalogue_item_id,
            collection="colour_variants",
            fact_key=colour.source_fact_key,
            expected={
                **_facts(colour, _COLOUR_FIELDS),
                "variant_source_fact_key": execution.source_fact_key,
                "variant_source_record_id": str(execution.source_record_id),
            },
        )
    )


def media_is_eligible(media: CatalogueMedia, derivatives: list[CatalogueMediaDerivative]) -> bool:
    return (
        media.processing_status == CatalogueMediaStatus.APPROVED
        and media.content_sha256 is not None
        and media.review_fingerprint == review_fingerprint(media)
        and _publication_rights_complete(media)
        and {row.kind for row in derivatives} == {"thumbnail", "gallery", "detail"}
    )


def colour_media_snapshot(
    item: CatalogueItem,
    execution: CatalogueVariant,
    colour: CatalogueColourVariant,
    sources: dict[UUID, CatalogueSourceRecord],
    media: CatalogueMedia,
    derivatives: list[CatalogueMediaDerivative],
) -> dict[str, object]:
    """Bind exact current facts, evidence, approved bytes/rights, and derivative manifest."""
    return {
        "version": 1,
        "catalogue_item_id": str(item.id),
        "base_facts_sha256": item_facts_fingerprint(item).hex(),
        "execution_id": str(execution.id),
        "execution": _facts(execution, _EXECUTION_FIELDS),
        "execution_state": execution.confirmation_state,
        "colour_variant_id": str(colour.id),
        "colour": _facts(colour, _COLOUR_FIELDS),
        "colour_state": colour.confirmation_state,
        "evidence": [
            {
                "id": str(row.source_record_id),
                "fact_key": row.source_fact_key,
                "candidate_sha256": sources[row.source_record_id].candidate_sha256.hex(),
                "raw_record_sha256": sources[row.source_record_id].raw_record_sha256.hex(),
                "raw_payload_sha256": sha256_json(
                    sources[row.source_record_id].raw_payload_json
                ).hex(),
                "source_url": sources[row.source_record_id].source_url,
            }
            for row in (execution, colour)
        ],
        "catalogue_media_id": str(media.id),
        "content_sha256": media.content_sha256.hex() if media.content_sha256 else None,
        "media_review_sha256": review_fingerprint(media).hex() if media.content_sha256 else None,
        "derivatives_sha256": _derivative_manifest_fingerprint(derivatives).hex(),
    }


async def record_colour_media_review(
    session: AsyncSession,
    *,
    colour_variant_id: UUID,
    catalogue_media_id: UUID,
    reviewer_user_id: UUID,
    expected_fingerprint: bytes,
    decision: Literal["approved", "withdrawn"] = "approved",
) -> CatalogueColourMediaReview:
    """Internal Owner-only exact review, never a base-cover publication command."""
    owner = await session.scalar(
        select(User)
        .where(User.id == reviewer_user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        owner is None
        or not owner.is_owner_admin
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at
    ):
        raise ExecutionReviewError("EXECUTION_REVIEW_OWNER_REQUIRED")
    if decision not in {"approved", "withdrawn"}:
        raise ExecutionReviewError("EXECUTION_REVIEW_DECISION_INVALID")
    colour = await session.scalar(
        select(CatalogueColourVariant)
        .where(CatalogueColourVariant.id == colour_variant_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if colour is None:
        raise ExecutionReviewError("EXECUTION_COLOUR_NOT_FOUND")
    execution = await session.scalar(
        select(CatalogueVariant)
        .where(CatalogueVariant.id == colour.execution_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    item = await session.scalar(
        select(CatalogueItem)
        .where(CatalogueItem.id == colour.catalogue_item_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    media = await session.scalar(
        select(CatalogueMedia)
        .where(CatalogueMedia.id == catalogue_media_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if execution is None or item is None or media is None or media.catalogue_item_id != item.id:
        raise ExecutionReviewError("EXECUTION_MEDIA_TARGET_MISMATCH")
    sources = {
        row.id: row
        for row in await session.scalars(
            select(CatalogueSourceRecord)
            .where(
                CatalogueSourceRecord.id.in_([execution.source_record_id, colour.source_record_id])
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    }
    derivatives = list(
        await session.scalars(
            select(CatalogueMediaDerivative)
            .where(CatalogueMediaDerivative.catalogue_media_id == media.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )
    if len(sources) != len({execution.source_record_id, colour.source_record_id}):
        raise ExecutionReviewError("EXECUTION_EVIDENCE_MISSING")
    snapshot = colour_media_snapshot(item, execution, colour, sources, media, derivatives)
    if sha256_json(snapshot) != expected_fingerprint:
        raise ExecutionReviewError("EXECUTION_REVIEW_STALE")
    if decision == "approved" and (
        not execution_is_evidenced(execution, sources.get(execution.source_record_id))
        or not colour_is_evidenced(colour, execution, sources.get(colour.source_record_id))
        or not media_is_eligible(media, derivatives)
    ):
        raise ExecutionReviewError("EXECUTION_REVIEW_NOT_ELIGIBLE")
    previous = await session.scalar(
        select(CatalogueColourMediaReview)
        .where(CatalogueColourMediaReview.colour_variant_id == colour.id)
        .order_by(
            CatalogueColourMediaReview.created_at.desc(), CatalogueColourMediaReview.id.desc()
        )
        .limit(1)
    )
    now = utcnow()
    if previous is not None and now <= previous.created_at:
        now = previous.created_at + timedelta(microseconds=1)
    row = CatalogueColourMediaReview(
        created_at=now,
        catalogue_item_id=item.id,
        colour_variant_id=colour.id,
        catalogue_media_id=media.id,
        reviewer_user_id=owner.id,
        decision=decision,
        review_fingerprint=expected_fingerprint,
        snapshot_json=snapshot,
    )
    session.add(row)
    await session.flush()
    session.add(
        AuditEvent(
            actor_user_id=owner.id,
            action="catalogue.execution_colour.media_reviewed",
            resource_type="catalogue_colour_media_review",
            resource_id=row.id,
            metadata_json={
                "decision": decision,
                "colour_variant_id": str(colour.id),
                "review_fingerprint": expected_fingerprint.hex(),
            },
        )
    )
    return row


@dataclass(frozen=True)
class ColourProjection:
    colour: CatalogueColourVariant
    media: CatalogueMedia | None = None
    derivative: CatalogueMediaDerivative | None = None


@dataclass(frozen=True)
class ExecutionProjection:
    execution: CatalogueVariant
    colours: list[ColourProjection]


async def public_execution_rows(
    session: AsyncSession,
    item_id: UUID,
    *,
    derivative_kind: Literal["thumbnail", "gallery", "detail"] = "detail",
    offset: int = 0,
    limit: int = 50,
    execution_id: UUID | None = None,
    zoom_keys: dict[UUID, str] | None = None,
) -> tuple[list[ExecutionProjection], bool]:
    """Published base only; paginate execution records, never synthesize child colours."""
    item = await session.scalar(
        select(CatalogueItem)
        .join(CatalogueManufacturer)
        .where(
            CatalogueItem.id == item_id,
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
            CatalogueManufacturer.editorial_state == "published",
        )
    )
    if item is None:
        raise ExecutionReviewError("CATALOGUE_ITEM_NOT_FOUND")
    query = select(CatalogueVariant)
    if execution_id is not None:
        query = query.where(CatalogueVariant.id == execution_id)
    executions = list(
        await session.scalars(
            query.where(
                CatalogueVariant.catalogue_item_id == item_id,
                CatalogueVariant.confirmation_state == "confirmed",
            )
            .order_by(CatalogueVariant.display_order, CatalogueVariant.id)
            .offset(offset)
            .limit(limit + 1)
        )
    )
    more = len(executions) > limit
    executions = executions[:limit]
    colours = list(
        await session.scalars(
            select(CatalogueColourVariant)
            .where(
                CatalogueColourVariant.execution_id.in_([row.id for row in executions]),
                CatalogueColourVariant.confirmation_state == "confirmed",
            )
            .order_by(CatalogueColourVariant.display_order, CatalogueColourVariant.id)
        )
    )
    return await _project_executions(
        session, {item.id: item}, executions, colours, derivative_kind, zoom_keys
    ), more


async def public_selected_colours(
    session: AsyncSession,
    colour_ids: set[UUID],
    derivative_kind: Literal["thumbnail", "gallery", "detail"],
    *,
    zoom_keys: dict[UUID, str] | None = None,
) -> dict[UUID, ColourProjection]:
    """Resolve the shelf in one batch under exactly the public selector's approval rules."""
    if not colour_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogueItem, CatalogueVariant, CatalogueColourVariant)
            .select_from(CatalogueItem)
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .join(CatalogueVariant, CatalogueVariant.catalogue_item_id == CatalogueItem.id)
            .join(
                CatalogueColourVariant, CatalogueColourVariant.execution_id == CatalogueVariant.id
            )
            .where(
                CatalogueColourVariant.id.in_(colour_ids),
                CatalogueColourVariant.catalogue_item_id == CatalogueItem.id,
                CatalogueColourVariant.confirmation_state == "confirmed",
                CatalogueVariant.confirmation_state == "confirmed",
                CatalogueItem.editorial_state == "published",
                CatalogueItem.merged_into_id.is_(None),
                CatalogueManufacturer.editorial_state == "published",
            )
        )
    ).all()
    if not rows:
        return {}
    projections = await _project_executions(
        session,
        {item.id: item for item, _, _ in rows},
        list({execution.id: execution for _, execution, _ in rows}.values()),
        [colour for _, _, colour in rows],
        derivative_kind,
        zoom_keys,
    )
    return {child.colour.id: child for row in projections for child in row.colours}


async def _project_executions(
    session: AsyncSession,
    items: dict[UUID, CatalogueItem],
    executions: list[CatalogueVariant],
    colours: list[CatalogueColourVariant],
    derivative_kind: Literal["thumbnail", "gallery", "detail"],
    zoom_keys: dict[UUID, str] | None,
) -> list[ExecutionProjection]:
    source_ids = {row.source_record_id for row in executions} | {
        row.source_record_id for row in colours
    }
    sources = await public_reviewed_sources(session, record_ids=source_ids)
    review_rows = list(
        await session.scalars(
            select(CatalogueColourMediaReview)
            .where(CatalogueColourMediaReview.colour_variant_id.in_([row.id for row in colours]))
            .distinct(CatalogueColourMediaReview.colour_variant_id)
            .order_by(
                CatalogueColourMediaReview.colour_variant_id,
                CatalogueColourMediaReview.created_at.desc(),
                CatalogueColourMediaReview.id.desc(),
            )
        )
    )
    latest: dict[UUID, CatalogueColourMediaReview] = {}
    for review_row in review_rows:
        latest.setdefault(review_row.colour_variant_id, review_row)
    media_ids = {row.catalogue_media_id for row in latest.values() if row.decision == "approved"}
    media_rows = {
        row.id: row
        for row in await session.scalars(
            select(CatalogueMedia).where(CatalogueMedia.id.in_(media_ids))
        )
    }
    derivatives: dict[UUID, list[CatalogueMediaDerivative]] = {}
    for derivative_row in await session.scalars(
        select(CatalogueMediaDerivative).where(
            CatalogueMediaDerivative.catalogue_media_id.in_(media_ids)
        )
    ):
        derivatives.setdefault(derivative_row.catalogue_media_id, []).append(derivative_row)
    result = []
    for execution in executions:
        item = items[execution.catalogue_item_id]
        if not execution_is_evidenced(execution, sources.get(execution.source_record_id)):
            continue
        children = []
        for colour in colours:
            if colour.execution_id != execution.id or not colour_is_evidenced(
                colour, execution, sources.get(colour.source_record_id)
            ):
                continue
            review = latest.get(colour.id)
            media = (
                media_rows.get(review.catalogue_media_id)
                if review and review.decision == "approved"
                else None
            )
            derivative = None
            if media is not None:
                all_derivatives = derivatives.get(media.id, [])
                snapshot = colour_media_snapshot(
                    item, execution, colour, sources, media, all_derivatives
                )
                if (
                    media.catalogue_item_id == item.id
                    and media_is_eligible(media, all_derivatives)
                    and review is not None
                    and review.review_fingerprint == sha256_json(review.snapshot_json)
                    and review.review_fingerprint == sha256_json(snapshot)
                ):
                    derivative = display_derivative(
                        media, all_derivatives, derivative_kind, zoom_keys
                    )
                if derivative is None:
                    media = None
            children.append(ColourProjection(colour, media, derivative))
        result.append(ExecutionProjection(execution, children))
    return result
