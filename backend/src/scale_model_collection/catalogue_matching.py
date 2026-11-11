"""Deterministic, advisory CollectionItem to CatalogueItem matching."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueArticleAssignment,
    CatalogueArticleCode,
    CatalogueBrand,
    CatalogueItem,
    CatalogueItemSourceLink,
    CatalogueManufacturer,
    CatalogueMatchDismissal,
    CatalogueProductionAssignment,
    CatalogueScale,
    CatalogueSeries,
    CatalogueSource,
    CatalogueSourceRecord,
    CollectionItem,
)

MatchStrength = Literal["strong", "possible", "weak"]
MatchReason = Literal[
    "exact_saratov_number",
    "manufacturer_match",
    "manufacturer_history_match",
    "exact_model_name",
    "prototype_model_match",
    "alias_match",
    "scale_match",
    "series_match",
    "brand_match",
    "issue_number_match",
    "exact_series_issue",
    "article_match",
    "article_reused",
]

SARATOV_SOURCE_KEY = "saratov.project-curated-workbook"
MAX_MATCH_RESULTS = 5
_SCALE_PATTERN = re.compile(r"^1\s*[:/]\s*([1-9][0-9]*)$")
_STRENGTH_ORDER: dict[MatchStrength, int] = {"strong": 3, "possible": 2, "weak": 1}
_REASON_SCORE: dict[MatchReason, int] = {
    "exact_saratov_number": 100,
    "exact_series_issue": 85,
    "exact_model_name": 35,
    "alias_match": 30,
    "prototype_model_match": 30,
    "manufacturer_match": 20,
    "manufacturer_history_match": 20,
    "series_match": 15,
    "article_match": 15,
    "issue_number_match": 10,
    "scale_match": 10,
    "brand_match": 8,
    "article_reused": 0,
}


@dataclass(frozen=True)
class CatalogueMatchCandidate:
    catalogue_item: CatalogueItem
    manufacturer: CatalogueManufacturer
    brand: CatalogueBrand | None
    series: CatalogueSeries | None
    scale: CatalogueScale | None
    strength: MatchStrength
    reasons: tuple[MatchReason, ...]
    ambiguous: bool
    evidence_sha256: bytes
    score: int


def _normalized(value: str | None, *, maximum_length: int) -> str | None:
    if value is None:
        return None
    try:
        return normalize_catalogue_name(value, maximum_length=maximum_length)[1]
    except ValueError:
        return None


def _scale_denominator(value: str | None) -> int | None:
    if value is None:
        return None
    match = _SCALE_PATTERN.fullmatch(value.strip())
    return int(match.group(1)) if match else None


def _fingerprint(payload: Mapping[str, object]) -> bytes:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).digest()


async def catalogue_matches_for_item(
    session: AsyncSession,
    *,
    item: CollectionItem,
    include_dismissed: bool = False,
    limit: int = MAX_MATCH_RESULTS,
) -> list[CatalogueMatchCandidate]:
    """Return a deterministic shortlist without mutating the physical Item."""

    if (
        item.catalogue_item_id is not None
        or item.archived_at is not None
        or item.deleted_at is not None
    ):
        return []

    brand_model = aliased(CatalogueBrand)
    series_model = aliased(CatalogueSeries)
    scale_model = aliased(CatalogueScale)
    rows = (
        await session.execute(
            select(
                CatalogueItem,
                CatalogueManufacturer,
                brand_model,
                series_model,
                scale_model,
            )
            .join(CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id)
            .outerjoin(brand_model, brand_model.id == CatalogueItem.brand_id)
            .outerjoin(series_model, series_model.id == CatalogueItem.series_id)
            .outerjoin(scale_model, scale_model.id == CatalogueItem.scale_id)
            .where(
                CatalogueItem.merged_into_id.is_(None), CatalogueItem.editorial_state != "deleted"
            )
            .order_by(CatalogueItem.normalized_name, CatalogueItem.id)
        )
    ).all()
    if not rows:
        return []

    item_ids = [row[0].id for row in rows]
    aliases: dict[UUID, set[str]] = {item_id: set() for item_id in item_ids}
    alias_display: dict[UUID, list[str]] = {item_id: [] for item_id in item_ids}
    for catalogue_item_id, normalized_value, value in (
        await session.execute(
            select(
                CatalogueAlias.catalogue_item_id,
                CatalogueAlias.normalized_value,
                CatalogueAlias.value,
            ).where(CatalogueAlias.catalogue_item_id.in_(item_ids))
        )
    ).all():
        aliases[catalogue_item_id].add(normalized_value)
        alias_display[catalogue_item_id].append(value)

    article_codes: dict[UUID, set[str]] = {item_id: set() for item_id in item_ids}
    for catalogue_item_id, normalized_code in (
        await session.execute(
            select(
                CatalogueArticleAssignment.catalogue_item_id,
                CatalogueArticleCode.normalized_code,
            )
            .join(
                CatalogueArticleCode,
                CatalogueArticleCode.id == CatalogueArticleAssignment.article_code_id,
            )
            .where(CatalogueArticleAssignment.catalogue_item_id.in_(item_ids))
        )
    ).all():
        article_codes[catalogue_item_id].add(normalized_code)
    for catalogue_item, *_rest in rows:
        normalized_article = _normalized(catalogue_item.article_number, maximum_length=100)
        if normalized_article is not None:
            article_codes[catalogue_item.id].add(normalized_article)

    article_item_counts: dict[str, int] = {}
    for codes in article_codes.values():
        for code in codes:
            article_item_counts[code] = article_item_counts.get(code, 0) + 1

    production_manufacturers: dict[UUID, set[str]] = {item_id: set() for item_id in item_ids}
    for catalogue_item_id, normalized_name in (
        await session.execute(
            select(
                CatalogueProductionAssignment.catalogue_item_id,
                CatalogueManufacturer.normalized_name,
            )
            .join(
                CatalogueManufacturer,
                CatalogueManufacturer.id == CatalogueProductionAssignment.manufacturer_id,
            )
            .where(CatalogueProductionAssignment.catalogue_item_id.in_(item_ids))
        )
    ).all():
        production_manufacturers[catalogue_item_id].add(normalized_name)

    saratov_numbers: dict[UUID, set[str]] = {item_id: set() for item_id in item_ids}
    for catalogue_item_id, candidate_json in (
        await session.execute(
            select(
                CatalogueItemSourceLink.catalogue_item_id,
                CatalogueSourceRecord.candidate_json,
            )
            .join(CatalogueSource, CatalogueSource.id == CatalogueItemSourceLink.source_id)
            .join(
                CatalogueSourceRecord,
                CatalogueSourceRecord.id == CatalogueItemSourceLink.last_applied_record_id,
            )
            .where(
                CatalogueItemSourceLink.catalogue_item_id.in_(item_ids),
                CatalogueSource.source_key == SARATOV_SOURCE_KEY,
            )
        )
    ).all():
        model_number = (
            candidate_json.get("model_number") if isinstance(candidate_json, dict) else None
        )
        normalized_number = _normalized(
            model_number if isinstance(model_number, str) else None,
            maximum_length=32,
        )
        if normalized_number is not None:
            saratov_numbers[catalogue_item_id].add(normalized_number)

    personal = {
        "name": _normalized(item.name, maximum_length=240),
        "prototype_brand": _normalized(item.prototype_brand, maximum_length=160),
        "prototype_model": _normalized(item.prototype_model, maximum_length=200),
        "manufacturer": _normalized(item.model_manufacturer, maximum_length=160),
        "model_number": _normalized(item.model_number, maximum_length=100),
        "article": _normalized(item.article_number, maximum_length=100),
        "series": _normalized(item.series, maximum_length=160),
        "scale": _scale_denominator(item.scale),
    }
    matches: list[CatalogueMatchCandidate] = []
    for catalogue_item, manufacturer, brand, series, scale in rows:
        reasons: list[MatchReason] = []
        manufacturer_match = personal["manufacturer"] == manufacturer.normalized_name
        history_match = (
            personal["manufacturer"] is not None
            and personal["manufacturer"] in production_manufacturers[catalogue_item.id]
        )
        if manufacturer_match:
            reasons.append("manufacturer_match")
        elif history_match:
            reasons.append("manufacturer_history_match")

        personal_name = personal["name"]
        personal_model = personal["prototype_model"]
        catalogue_prototype = _normalized(catalogue_item.prototype_model, maximum_length=200)
        exact_name = personal_name == catalogue_item.normalized_name
        prototype_match = personal_model is not None and personal_model in {
            catalogue_item.normalized_name,
            catalogue_prototype,
        }
        alias_match = any(
            value is not None and value in aliases[catalogue_item.id]
            for value in (personal_name, personal_model)
        )
        if exact_name:
            reasons.append("exact_model_name")
        if prototype_match:
            reasons.append("prototype_model_match")
        if alias_match:
            reasons.append("alias_match")
        identity_match = exact_name or prototype_match or alias_match

        scale_match = personal["scale"] is not None and personal["scale"] == (
            scale.denominator if scale else None
        )
        if scale_match:
            reasons.append("scale_match")
        series_match = (
            personal["series"] is not None
            and series is not None
            and personal["series"] == series.normalized_name
        )
        if series_match:
            reasons.append("series_match")
        brand_match = (
            personal["prototype_brand"] is not None
            and brand is not None
            and personal["prototype_brand"] == brand.normalized_name
        )
        if brand_match:
            reasons.append("brand_match")

        normalized_issue = _normalized(catalogue_item.issue_number, maximum_length=64)
        issue_match = personal["model_number"] is not None and (
            personal["model_number"] == normalized_issue
        )
        if issue_match:
            reasons.append("issue_number_match")
        exact_series_issue = manufacturer_match and series_match and issue_match
        if exact_series_issue:
            reasons.append("exact_series_issue")

        personal_article = personal["article"]
        article_match = isinstance(personal_article, str) and (
            personal_article in article_codes[catalogue_item.id]
        )
        article_reused = (
            isinstance(personal_article, str)
            and article_match
            and article_item_counts.get(personal_article, 0) > 1
        )
        if article_match:
            reasons.append("article_match")
        if article_reused:
            reasons.append("article_reused")

        exact_saratov_number = (
            personal["model_number"] is not None
            and personal["model_number"] in saratov_numbers[catalogue_item.id]
            and (manufacturer_match or history_match)
        )
        if exact_saratov_number:
            reasons.append("exact_saratov_number")

        if exact_saratov_number or exact_series_issue:
            strength: MatchStrength = "strong"
        elif manufacturer_match and identity_match and scale_match:
            strength = "strong"
        elif manufacturer_match and article_match and scale_match and not article_reused:
            strength = "strong"
        elif (
            (manufacturer_match and identity_match)
            or (series_match and identity_match)
            or (identity_match and scale_match)
            or (manufacturer_match and article_match and scale_match)
        ):
            strength = "possible"
        elif identity_match or (manufacturer_match and article_match):
            strength = "weak"
        else:
            continue

        ordered_reasons = tuple(dict.fromkeys(reasons))
        score = sum(_REASON_SCORE[reason] for reason in ordered_reasons)
        evidence = {
            "collection": personal,
            "catalogue": {
                "id": str(catalogue_item.id),
                "name": catalogue_item.normalized_name,
                "manufacturer": manufacturer.normalized_name,
                "brand": brand.normalized_name if brand else None,
                "series": series.normalized_name if series else None,
                "scale": scale.denominator if scale else None,
                "article_codes": sorted(article_codes[catalogue_item.id]),
                "issue_number": normalized_issue,
                "prototype_model": catalogue_prototype,
                "aliases": sorted(aliases[catalogue_item.id]),
                "alias_display": sorted(alias_display[catalogue_item.id]),
                "production_manufacturers": sorted(production_manufacturers[catalogue_item.id]),
                "saratov_numbers": sorted(saratov_numbers[catalogue_item.id]),
            },
            "reasons": ordered_reasons,
            "strength": strength,
        }
        matches.append(
            CatalogueMatchCandidate(
                catalogue_item=catalogue_item,
                manufacturer=manufacturer,
                brand=brand,
                series=series,
                scale=scale,
                strength=strength,
                reasons=ordered_reasons,
                ambiguous=False,
                evidence_sha256=_fingerprint(evidence),
                score=score,
            )
        )

    strength_counts: dict[MatchStrength, int] = {"strong": 0, "possible": 0, "weak": 0}
    for match in matches:
        strength_counts[match.strength] += 1
    matches = [replace(match, ambiguous=strength_counts[match.strength] > 1) for match in matches]
    matches.sort(
        key=lambda match: (
            -_STRENGTH_ORDER[match.strength],
            -match.score,
            match.catalogue_item.normalized_name,
            str(match.catalogue_item.id),
        )
    )
    if include_dismissed or not matches:
        return matches[:limit]

    dismissals = {
        catalogue_item_id: candidate_sha256
        for catalogue_item_id, candidate_sha256 in (
            await session.execute(
                select(
                    CatalogueMatchDismissal.catalogue_item_id,
                    CatalogueMatchDismissal.candidate_sha256,
                ).where(
                    CatalogueMatchDismissal.owner_user_id == item.owner_user_id,
                    CatalogueMatchDismissal.collection_item_id == item.id,
                )
            )
        ).all()
    }
    return [
        match
        for match in matches
        if dismissals.get(match.catalogue_item.id) != match.evidence_sha256
    ][:limit]


async def dismiss_catalogue_match(
    session: AsyncSession,
    *,
    item: CollectionItem,
    catalogue_item_id: UUID,
) -> CatalogueMatchDismissal:
    matches = await catalogue_matches_for_item(
        session,
        item=item,
        include_dismissed=True,
        limit=100,
    )
    match = next(
        (candidate for candidate in matches if candidate.catalogue_item.id == catalogue_item_id),
        None,
    )
    if match is None:
        raise ValueError("catalogue match candidate is unavailable")
    dismissal_id = await session.scalar(
        postgresql_insert(CatalogueMatchDismissal)
        .values(
            id=uuid4(),
            owner_user_id=item.owner_user_id,
            collection_item_id=item.id,
            catalogue_item_id=catalogue_item_id,
            candidate_sha256=match.evidence_sha256,
        )
        .on_conflict_do_update(
            constraint="uq_catalogue_match_dismissals_item_candidate",
            set_={
                "candidate_sha256": match.evidence_sha256,
                "updated_at": func.now(),
            },
        )
        .returning(CatalogueMatchDismissal.id)
    )
    dismissal = await session.get(CatalogueMatchDismissal, dismissal_id)
    if dismissal is None:
        raise RuntimeError("catalogue match dismissal persistence failed")
    return dismissal


async def clear_catalogue_match_dismissal(
    session: AsyncSession,
    *,
    item: CollectionItem,
    catalogue_item_id: UUID,
) -> None:
    await session.execute(
        delete(CatalogueMatchDismissal).where(
            CatalogueMatchDismissal.owner_user_id == item.owner_user_id,
            CatalogueMatchDismissal.collection_item_id == item.id,
            CatalogueMatchDismissal.catalogue_item_id == catalogue_item_id,
        )
    )
