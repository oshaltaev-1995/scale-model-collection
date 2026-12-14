"""Public Saratov family numbers, trade articles and exact execution facts.

Research keys, aliases and canonical article text are not historical evidence.
A family number describes the family, never a stamped mark on every release.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_executions import execution_is_evidenced
from scale_model_collection.catalogue_ingestion import (
    SaratovArticleAssignmentFact,
    _period_values,
)
from scale_model_collection.catalogue_manufacturer_scope import production_is_evidenced
from scale_model_collection.catalogue_presentation_groups import SARATOV_HISTORICAL_LINEAGE
from scale_model_collection.catalogue_reviewed_sources import public_reviewed_sources
from scale_model_collection.catalogue_search import normalize_catalogue_search_text
from scale_model_collection.models import (
    CatalogueArticleAssignment,
    CatalogueArticleCode,
    CatalogueItem,
    CatalogueManufacturer,
    CataloguePresentationGroup,
    CataloguePresentationGroupItem,
    CatalogueProductionAssignment,
    CatalogueSourceRecord,
    CatalogueVariant,
)

Scope = Literal["model_family", "execution"]


@dataclass(frozen=True)
class HistoricalModelNumber:
    code: str
    scope: Scope = "model_family"


@dataclass(frozen=True)
class HistoricalPeriod:
    start: date | None
    end: date | None
    precision: str | None
    display_text: str | None


@dataclass(frozen=True)
class HistoricalTradeArticle:
    code: str
    scope: Scope
    period: HistoricalPeriod | None


@dataclass
class HistoricalFacts:
    model_numbers: list[HistoricalModelNumber] = field(default_factory=list)
    trade_articles: list[HistoricalTradeArticle] = field(default_factory=list)
    periods: list[HistoricalPeriod] = field(default_factory=list)


@dataclass(frozen=True)
class MatchedExecution:
    id: UUID
    name: str


@dataclass
class SaratovFacts:
    items: dict[UUID, HistoricalFacts] = field(default_factory=dict)
    executions: dict[UUID, HistoricalFacts] = field(default_factory=dict)
    confirmed_executions: list[CatalogueVariant] = field(default_factory=list)


_NUMBER = re.compile(r"^([aаpпtт])\s*(\d+)$")


def is_historical_model_number_query(value: str) -> bool:
    return _NUMBER.fullmatch(normalize_catalogue_search_text(value)) is not None


def model_number_search_key(value: str) -> str:
    normalized = normalize_catalogue_search_text(value)
    match = _NUMBER.fullmatch(normalized)
    if match:
        prefix = {"а": "a", "п": "p", "т": "t"}.get(match[1], match[1])
        return prefix + str(int(match[2]))
    return normalized


def _period(
    row: CatalogueArticleAssignment | CatalogueProductionAssignment,
) -> HistoricalPeriod | None:
    if not any((row.period_start, row.period_end, row.period_display_text)):
        return None
    return HistoricalPeriod(
        row.period_start, row.period_end, row.period_precision, row.period_display_text
    )


def _article_is_evidenced(
    row: CatalogueArticleAssignment,
    code: CatalogueArticleCode,
    source: CatalogueSourceRecord,
    variant: CatalogueVariant | None,
) -> bool:
    # "saratov" is the explicit commodity-code namespace used by the existing
    # historical ingestion service. Other namespaces must not silently become SKUs.
    if (
        code.namespace_key != "saratov"
        or row.article_code_id != code.id
        or source.target_catalogue_item_id != row.catalogue_item_id
    ):
        return False
    facts = source.candidate_json.get("article_assignments")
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
        fact = SaratovArticleAssignmentFact.model_validate(matches[0])
        normalized = normalize_catalogue_name(fact.article_code, maximum_length=100)[1]
    except ValueError:
        return False
    if (
        normalized != code.normalized_code
        or normalize_catalogue_name(code.display_code, maximum_length=100)[1] != normalized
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


async def public_saratov_facts(
    session: AsyncSession, item_ids: set[UUID] | None = None
) -> SaratovFacts:
    statement = (
        select(CatalogueItem.id)
        .join(CatalogueManufacturer)
        .join(CataloguePresentationGroupItem)
        .join(CataloguePresentationGroup)
        .where(
            CatalogueItem.editorial_state == "published",
            CatalogueItem.merged_into_id.is_(None),
            CatalogueManufacturer.editorial_state == "published",
            CataloguePresentationGroup.editorial_state == "published",
            CataloguePresentationGroup.key == SARATOV_HISTORICAL_LINEAGE.key,
        )
    )
    if item_ids is not None:
        statement = statement.where(CatalogueItem.id.in_(item_ids))
    ids = set(await session.scalars(statement))
    result = SaratovFacts(items={item_id: HistoricalFacts() for item_id in ids})
    if not ids:
        return result
    sources = await public_reviewed_sources(session, item_ids=ids)
    for number_source in sources.values():
        candidate = number_source.candidate_json
        number = candidate.get("model_number")
        if (
            candidate.get("candidate_type") == "saratov_item"
            and candidate.get("curation_status") == "approved"
            and isinstance(number, str)
            and number.strip()
            and len(number) <= 32
        ):
            try:
                model_number_search_key(number)
            except ValueError:
                continue
            number_fact = HistoricalModelNumber(number.strip())
            target_id = number_source.target_catalogue_item_id
            if (
                target_id in result.items
                and number_fact not in result.items[target_id].model_numbers
            ):
                result.items[target_id].model_numbers.append(number_fact)
    variants = {
        row.id: row
        for row in await session.scalars(
            select(CatalogueVariant)
            .where(
                CatalogueVariant.catalogue_item_id.in_(ids),
                CatalogueVariant.confirmation_state == "confirmed",
            )
            .order_by(CatalogueVariant.display_order, CatalogueVariant.id)
            .execution_options(populate_existing=True)
        )
        if execution_is_evidenced(row, sources.get(row.source_record_id))
    }
    result.confirmed_executions = list(variants.values())
    result.executions = {
        row.id: HistoricalFacts(
            model_numbers=list(result.items[row.catalogue_item_id].model_numbers)
        )
        for row in variants.values()
    }
    for row, code in await session.execute(
        select(CatalogueArticleAssignment, CatalogueArticleCode)
        .join(CatalogueArticleCode)
        .where(CatalogueArticleAssignment.catalogue_item_id.in_(ids))
        .execution_options(populate_existing=True)
    ):
        source = sources.get(row.source_record_id)
        variant = variants.get(row.catalogue_variant_id)
        if source is None or not _article_is_evidenced(row, code, source, variant):
            continue
        fact = HistoricalTradeArticle(
            code.display_code,
            "execution" if row.catalogue_variant_id else "model_family",
            _period(row),
        )
        target_facts = (
            [result.executions[variant.id]]
            if variant
            else [
                result.items[row.catalogue_item_id],
                *(
                    result.executions[v.id]
                    for v in variants.values()
                    if v.catalogue_item_id == row.catalogue_item_id
                ),
            ]
        )
        for target in target_facts:
            if fact not in target.trade_articles:
                target.trade_articles.append(fact)
    for row, maker in await session.execute(
        select(CatalogueProductionAssignment, CatalogueManufacturer)
        .join(CatalogueManufacturer)
        .where(
            CatalogueProductionAssignment.catalogue_item_id.in_(ids),
            CatalogueProductionAssignment.catalogue_variant_id.in_(variants),
        )
        .execution_options(populate_existing=True)
    ):
        source = sources.get(row.source_record_id)
        variant = variants.get(row.catalogue_variant_id)
        if (
            source is None
            or variant is None
            or not production_is_evidenced(row, source, maker, variant)
        ):
            continue
        period = _period(row)
        if period and period not in result.executions[variant.id].periods:
            result.executions[variant.id].periods.append(period)
    return result


def matching_saratov_facts(
    snapshot: SaratovFacts, query: str, *, locale: str
) -> tuple[set[UUID], dict[UUID, list[MatchedExecution]]]:
    """Search public facts only, keeping exact model numbers separate from articles."""
    number_key = model_number_search_key(query)
    number_query = is_historical_model_number_query(query)

    def article_matches(code: str) -> bool:
        normalized = normalize_catalogue_search_text(code)
        return normalized == query if number_query else query in normalized

    ids: set[UUID] = set()
    matches: dict[UUID, list[MatchedExecution]] = {}
    for item_id, facts in snapshot.items.items():
        if any(model_number_search_key(n.code) == number_key for n in facts.model_numbers):
            ids.add(item_id)
        if any(article_matches(a.code) for a in facts.trade_articles):
            ids.add(item_id)
    for execution in snapshot.confirmed_executions:
        values = (
            execution.display_name_ru,
            execution.display_name_en,
            execution.livery_ru,
            execution.livery_en,
            execution.modification_ru,
            execution.modification_en,
            execution.equipment_ru,
            execution.equipment_en,
        )
        facts = snapshot.executions[execution.id]
        # A family-number query must not match A10 or the ending of a word
        # such as «Капот 1-го типа» for «Т-1».
        text_match = not number_query and any(
            query in normalize_catalogue_search_text(v) for v in values if v and v.strip()
        )
        if text_match or any(
            article_matches(a.code) for a in facts.trade_articles if a.scope == "execution"
        ):
            ids.add(execution.catalogue_item_id)
            name = (
                (execution.display_name_ru if locale == "ru" else execution.display_name_en)
                or execution.display_name_ru
                or execution.display_name_en
                or execution.designation
            )
            if name:
                item_matches = matches.setdefault(execution.catalogue_item_id, [])
                if len(item_matches) < 5:
                    item_matches.append(MatchedExecution(execution.id, name))
    return ids, matches
