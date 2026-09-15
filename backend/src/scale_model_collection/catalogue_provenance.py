"""Value-bound provenance for ordinary shared Catalogue facts."""

from __future__ import annotations

import hashlib
import ipaddress
import json
from dataclasses import dataclass
from typing import Any, Literal, cast
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueArticleAssignment,
    CatalogueBrand,
    CatalogueContribution,
    CatalogueContributionStatus,
    CatalogueEvidenceStatus,
    CatalogueFactAssertion,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CataloguePriceEvidence,
    CatalogueProductionAssignment,
    CatalogueProvenanceOrigin,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSource,
    CatalogueSourceRecord,
    CatalogueVariant,
)

FACT_KEYS = (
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
    "alias",
)

_CONTRIBUTION_FIELD_MAP = {
    "manufacturer_name": "manufacturer",
    "brand_name": "brand",
    "series_name": "series",
    "scale_denominator": "scale",
    "name": "name",
    "article_number": "article_number",
    "issue_number": "issue_number",
    "prototype_model": "prototype_model",
    "colour_name": "colour_name",
    "release_date": "release_date",
    "alias": "alias",
}


@dataclass(frozen=True)
class ProvenanceBackfillResult:
    inserted: int
    ingestion_assertions: int
    contribution_assertions: int
    items_with_assertions: int
    total_assertions: int


def _value_sha256(value: object) -> bytes:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).digest()


def safe_external_url(value: str | None) -> str | None:
    """Return a display-only HTTP(S) URL without credentials, or no link."""

    if value is None or len(value) > 2048:
        return None
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    hostname = parsed.hostname.casefold()
    if hostname == "localhost" or hostname.endswith(".local"):
        return None
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        if not address.is_global:
            return None
    return value


async def current_fact_values(session: AsyncSession, item: CatalogueItem) -> dict[str, object]:
    manufacturer = await session.get(CatalogueManufacturer, item.manufacturer_id)
    brand = await session.get(CatalogueBrand, item.brand_id) if item.brand_id else None
    series = await session.get(CatalogueSeries, item.series_id) if item.series_id else None
    scale = await session.get(CatalogueScale, item.scale_id) if item.scale_id else None
    aliases = list(
        await session.scalars(
            select(CatalogueAlias.value)
            .where(CatalogueAlias.catalogue_item_id == item.id)
            .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
        )
    )
    values: dict[str, object] = {
        "manufacturer": manufacturer.name if manufacturer else None,
        "brand": brand.name if brand else None,
        "series": series.name if series else None,
        "scale": scale.display_name if scale else None,
        "name": item.name,
        "article_number": item.article_number,
        "issue_number": item.issue_number,
        "prototype_model": item.prototype_model,
        "colour_name": item.colour_name,
        "release_date": item.release_date.isoformat() if item.release_date else None,
        "alias": aliases,
    }
    return values


def source_claims(candidate: dict[str, object]) -> list[tuple[str, object]]:
    claims: list[tuple[str, object]] = []
    for key in FACT_KEYS[:-1]:
        value = candidate.get(key)
        if value is not None:
            claims.append((key, value))
    aliases = candidate.get("aliases")
    if isinstance(aliases, list):
        claims.extend(("alias", value) for value in aliases if isinstance(value, str))
    return claims


def _claim_supports_current(fact_key: str, value: object, current: dict[str, object]) -> bool:
    current_value = current.get(fact_key)
    if fact_key == "alias":
        return isinstance(current_value, list) and value in current_value
    return value == current_value


def _source_origin(source_type: str) -> CatalogueProvenanceOrigin:
    if source_type == "manufacturer_catalogue":
        return CatalogueProvenanceOrigin.MANUFACTURER_DOCUMENTATION
    if source_type == "structured_file":
        return CatalogueProvenanceOrigin.CURATED_HISTORICAL_EVIDENCE
    return CatalogueProvenanceOrigin.EXTERNAL_DATASET


async def _insert_assertion(
    session: AsyncSession,
    *,
    catalogue_item_id: UUID,
    original_catalogue_item_id: UUID,
    fact_key: str,
    value: object,
    evidence_origin: str,
    evidence_status: str,
    source_record_id: UUID | None = None,
    contribution_id: UUID | None = None,
) -> bool:
    result = await session.execute(
        postgresql_insert(CatalogueFactAssertion)
        .values(
            id=uuid4(),
            catalogue_item_id=catalogue_item_id,
            original_catalogue_item_id=original_catalogue_item_id,
            fact_key=fact_key,
            value_json=value,
            value_sha256=_value_sha256(value),
            evidence_origin=evidence_origin,
            evidence_status=evidence_status,
            source_record_id=source_record_id,
            contribution_id=contribution_id,
        )
        .on_conflict_do_nothing()
        .returning(CatalogueFactAssertion.id)
    )
    return result.scalar_one_or_none() is not None


async def record_ingestion_assertions(
    session: AsyncSession,
    *,
    source_record: CatalogueSourceRecord,
    catalogue_item: CatalogueItem,
    original_catalogue_item_id: UUID | None = None,
) -> int:
    source = await session.get(CatalogueSource, source_record.source_id)
    if source is None:
        raise RuntimeError("Catalogue source missing for provenance")
    current = await current_fact_values(session, catalogue_item)
    inserted = 0
    for fact_key, value in source_claims(source_record.candidate_json):
        supports = _claim_supports_current(fact_key, value, current)
        inserted += await _insert_assertion(
            session,
            catalogue_item_id=catalogue_item.id,
            original_catalogue_item_id=original_catalogue_item_id or catalogue_item.id,
            fact_key=fact_key,
            value=value,
            evidence_origin=_source_origin(source.source_type),
            evidence_status=(
                CatalogueEvidenceStatus.SUPPORTED
                if supports
                else CatalogueEvidenceStatus.CONFLICTING
            ),
            source_record_id=source_record.id,
        )
    return inserted


async def record_contribution_assertions(
    session: AsyncSession,
    *,
    contribution: CatalogueContribution,
    catalogue_item: CatalogueItem,
    original_catalogue_item_id: UUID | None = None,
) -> int:
    if contribution.status != CatalogueContributionStatus.APPROVED:
        return 0
    current = await current_fact_values(session, catalogue_item)
    inserted = 0
    for payload_key, fact_key in _CONTRIBUTION_FIELD_MAP.items():
        if payload_key not in contribution.proposed_payload_json:
            continue
        value = current.get(fact_key)
        if fact_key == "alias":
            proposed_alias = contribution.proposed_payload_json[payload_key]
            if not isinstance(proposed_alias, str):
                continue
            value = proposed_alias
        if value is None:
            continue
        inserted += await _insert_assertion(
            session,
            catalogue_item_id=catalogue_item.id,
            original_catalogue_item_id=original_catalogue_item_id or catalogue_item.id,
            fact_key=fact_key,
            value=value,
            evidence_origin=CatalogueProvenanceOrigin.REVIEWED_USER_CONTRIBUTION,
            evidence_status=CatalogueEvidenceStatus.SUPPORTED,
            contribution_id=contribution.id,
        )
    return inserted


async def backfill_catalogue_provenance(session: AsyncSession) -> ProvenanceBackfillResult:
    ingestion_inserted = 0
    links = list(
        await session.scalars(
            select(CatalogueItemSourceLink)
            .where(CatalogueItemSourceLink.last_applied_record_id.is_not(None))
            .order_by(CatalogueItemSourceLink.id)
        )
    )
    for link in links:
        item = await session.get(CatalogueItem, link.catalogue_item_id)
        record = await session.get(CatalogueSourceRecord, link.last_applied_record_id)
        if item is None or record is None or record.status != "applied":
            continue
        original_id = record.target_catalogue_item_id or item.id
        ingestion_inserted += await record_ingestion_assertions(
            session,
            source_record=record,
            catalogue_item=item,
            original_catalogue_item_id=original_id,
        )

    contribution_inserted = 0
    contributions = list(
        await session.scalars(
            select(CatalogueContribution)
            .where(
                CatalogueContribution.status == CatalogueContributionStatus.APPROVED,
                CatalogueContribution.resulting_catalogue_item_id.is_not(None),
            )
            .order_by(CatalogueContribution.id)
        )
    )
    for contribution in contributions:
        original_id = cast(UUID, contribution.resulting_catalogue_item_id)
        original_item = await session.get(CatalogueItem, original_id)
        if original_item is None:
            continue
        current_id = original_item.merged_into_id or original_item.id
        current_item = await session.get(CatalogueItem, current_id)
        if current_item is None:
            continue
        contribution_inserted += await record_contribution_assertions(
            session,
            contribution=contribution,
            catalogue_item=current_item,
            original_catalogue_item_id=original_id,
        )

    await session.flush()
    total = int(
        (await session.scalar(select(func.count()).select_from(CatalogueFactAssertion))) or 0
    )
    items = int(
        (
            await session.scalar(
                select(func.count(func.distinct(CatalogueFactAssertion.catalogue_item_id)))
            )
        )
        or 0
    )
    return ProvenanceBackfillResult(
        inserted=ingestion_inserted + contribution_inserted,
        ingestion_assertions=ingestion_inserted,
        contribution_assertions=contribution_inserted,
        items_with_assertions=items,
        total_assertions=total,
    )


async def specialized_evidence_counts(
    session: AsyncSession, catalogue_item_id: UUID
) -> dict[str, int]:
    async def count(statement: Any) -> int:
        return int((await session.scalar(statement)) or 0)

    return {
        "variants": await count(
            select(func.count())
            .select_from(CatalogueVariant)
            .where(CatalogueVariant.catalogue_item_id == catalogue_item_id)
        ),
        "article_assignments": await count(
            select(func.count())
            .select_from(CatalogueArticleAssignment)
            .where(CatalogueArticleAssignment.catalogue_item_id == catalogue_item_id)
        ),
        "price_evidence": await count(
            select(func.count())
            .select_from(CataloguePriceEvidence)
            .where(CataloguePriceEvidence.catalogue_item_id == catalogue_item_id)
        ),
        "production_assignments": await count(
            select(func.count())
            .select_from(CatalogueProductionAssignment)
            .where(CatalogueProductionAssignment.catalogue_item_id == catalogue_item_id)
        ),
    }


async def provenance_projection(
    session: AsyncSession, *, catalogue_item: CatalogueItem, limit: int = 200
) -> dict[str, Any]:
    current = await current_fact_values(session, catalogue_item)
    statement = (
        select(CatalogueFactAssertion, CatalogueSourceRecord, CatalogueSource)
        .outerjoin(
            CatalogueSourceRecord,
            CatalogueSourceRecord.id == CatalogueFactAssertion.source_record_id,
        )
        .outerjoin(CatalogueSource, CatalogueSource.id == CatalogueSourceRecord.source_id)
        .where(CatalogueFactAssertion.catalogue_item_id == catalogue_item.id)
        .order_by(
            CatalogueFactAssertion.fact_key,
            CatalogueFactAssertion.evidence_origin,
            CatalogueFactAssertion.created_at,
            CatalogueFactAssertion.id,
        )
        .limit(limit + 1)
    )
    rows = list((await session.execute(statement)).all())
    truncated = len(rows) > limit
    rows = rows[:limit]
    grouped: dict[str, list[dict[str, object]]] = {key: [] for key in FACT_KEYS}
    for assertion, source_record, source in rows:
        supports_current = _claim_supports_current(
            assertion.fact_key, assertion.value_json, current
        )
        source_url = None
        source_title = None
        source_reference = None
        if source_record is not None:
            source_url = safe_external_url(source_record.source_url)
            source_title = source.name if source is not None else None
            source_reference = source_record.external_key or source_record.source_record_key
        elif assertion.contribution_id is not None:
            contribution = await session.get(CatalogueContribution, assertion.contribution_id)
            if contribution is not None:
                source_url = safe_external_url(contribution.evidence_url)
        grouped[assertion.fact_key].append(
            {
                "id": assertion.id,
                "value": assertion.value_json,
                "supports_current_value": supports_current,
                "origin": assertion.evidence_origin,
                "status": assertion.evidence_status,
                "source_title": source_title,
                "source_reference": source_reference,
                "source_url": source_url,
                "source_record_id": assertion.source_record_id,
                "contribution_id": assertion.contribution_id,
                "created_at": assertion.created_at,
            }
        )

    facts: list[dict[str, object]] = []
    unsupported = 0
    conflicting = 0
    multiple_source = 0
    supported = 0
    for fact_key in FACT_KEYS:
        value = current[fact_key]
        if value is None or value == []:
            continue
        evidence = grouped[fact_key]
        current_evidence = [row for row in evidence if row["supports_current_value"]]
        current_source_ids = {
            (row["source_record_id"], row["contribution_id"]) for row in current_evidence
        }
        has_conflict = any(
            row["status"] == CatalogueEvidenceStatus.CONFLICTING for row in evidence
        ) or bool(current_evidence and len(current_evidence) != len(evidence))
        if has_conflict:
            status: Literal[
                "verified", "strong", "supported", "uncertain", "conflicting", "unsupported"
            ] = "conflicting"
            conflicting += 1
        elif current_evidence:
            statuses = {str(row["status"]) for row in current_evidence}
            status = (
                "verified"
                if CatalogueEvidenceStatus.VERIFIED in statuses
                else "strong"
                if CatalogueEvidenceStatus.STRONG in statuses
                else "uncertain"
                if CatalogueEvidenceStatus.UNCERTAIN in statuses
                else "supported"
            )
            supported += 1
        else:
            status = "unsupported"
            unsupported += 1
        if len(current_source_ids) > 1:
            multiple_source += 1
        facts.append(
            {
                "fact_key": fact_key,
                "current_value": value,
                "status": status,
                "supporting_source_count": len(current_source_ids),
                "evidence": evidence,
            }
        )
    return {
        "catalogue_item_id": catalogue_item.id,
        "summary": {
            "fact_count": len(facts),
            "supported_fact_count": supported,
            "unsupported_fact_count": unsupported,
            "conflicting_fact_count": conflicting,
            "multiple_source_fact_count": multiple_source,
            "assertion_count": sum(len(value) for value in grouped.values()),
            "truncated": truncated,
        },
        "facts": facts,
        "specialized_evidence": await specialized_evidence_counts(session, catalogue_item.id),
        "media_provenance_separate": True,
    }
