"""Read-only maker scopes from exact reviewed production/assembly evidence."""

from typing import cast
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueProductionAssignment,
    CatalogueSourceRecord,
    CatalogueVariant,
)


def production_is_evidenced(
    row: CatalogueProductionAssignment,
    source: CatalogueSourceRecord,
    maker: CatalogueManufacturer,
    variant: CatalogueVariant | None = None,
) -> bool:
    # Lazy import avoids the ingestion -> review -> catalogue-groups import cycle.
    from scale_model_collection.catalogue_ingestion import (
        SaratovProductionAssignmentFact,
        _period_values,
        sha256_json,
    )

    if (
        row.role not in {"produced_by", "assembled_by"}
        or maker.editorial_state != "published"
        or row.source_record_id != source.id
        or source.target_catalogue_item_id != row.catalogue_item_id
        or source.status not in {"approved", "applied"}
        or source.reviewed_at is None
        or source.reviewed_candidate_sha256 != source.candidate_sha256
        or source.candidate_sha256 != sha256_json(source.candidate_json)
    ):
        return False
    facts = source.candidate_json.get("production_assignments")
    if not isinstance(facts, list):
        return False
    matches = [
        fact
        for fact in facts
        if isinstance(fact, dict) and fact.get("source_fact_key") == row.source_fact_key
    ]
    if len(matches) != 1:
        return False
    try:
        fact = SaratovProductionAssignmentFact.model_validate(matches[0])
        manufacturer_key = normalize_catalogue_name(fact.manufacturer, maximum_length=200)[1]
    except ValueError:
        return False
    if (
        row.manufacturer_id != maker.id
        or manufacturer_key != maker.normalized_name
        or fact.role != row.role
        or fact.sequence_ordinal != row.sequence_ordinal
        or _period_values(fact.period)
        != (row.period_start, row.period_end, row.period_precision, row.period_display_text)
    ):
        return False
    if row.catalogue_variant_id is None:
        return fact.variant_source_fact_key is None
    return bool(
        variant is not None
        and variant.id == row.catalogue_variant_id
        and variant.catalogue_item_id == row.catalogue_item_id
        and variant.source_record_id == source.id
        and variant.source_fact_key == fact.variant_source_fact_key
    )


async def verified_production_pairs(session: AsyncSession) -> dict[UUID, set[UUID]]:
    """One request-local evidence snapshot; no global cache or inferred assignments."""
    cache_key = "catalogue_verified_production_pairs"
    if cache_key in session.info:
        return cast(dict[UUID, set[UUID]], session.info[cache_key])
    rows = (
        await session.execute(
            select(
                CatalogueProductionAssignment,
                CatalogueSourceRecord,
                CatalogueManufacturer,
                CatalogueVariant,
            )
            .join(
                CatalogueSourceRecord,
                CatalogueSourceRecord.id == CatalogueProductionAssignment.source_record_id,
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueProductionAssignment.manufacturer_id,
            )
            .outerjoin(
                CatalogueVariant,
                CatalogueVariant.id == CatalogueProductionAssignment.catalogue_variant_id,
            )
            .where(
                CatalogueProductionAssignment.role.in_(("produced_by", "assembled_by")),
                CatalogueManufacturer.editorial_state == "published",
                CatalogueSourceRecord.status.in_(("approved", "applied")),
                CatalogueSourceRecord.reviewed_at.is_not(None),
                CatalogueSourceRecord.reviewed_candidate_sha256
                == CatalogueSourceRecord.candidate_sha256,
            )
        )
    ).all()
    result: dict[UUID, set[UUID]] = {}
    for row, source, maker, variant in rows:
        if production_is_evidenced(row, source, maker, variant):
            result.setdefault(maker.id, set()).add(row.catalogue_item_id)
    session.info[cache_key] = result
    return result


async def maker_scope_predicate(
    session: AsyncSession, maker_ids: list[UUID]
) -> ColumnElement[bool]:
    pairs = await verified_production_pairs(session)
    assigned = (
        set().union(*(pairs.get(maker_id, set()) for maker_id in maker_ids)) if maker_ids else set()
    )
    return or_(CatalogueItem.manufacturer_id.in_(maker_ids), CatalogueItem.id.in_(assigned))
