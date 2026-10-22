"""Bounded deterministic Catalogue matching for import preview rows."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueArticleAssignment,
    CatalogueArticleCode,
    CatalogueBrand,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueProductionAssignment,
    CatalogueScale,
    CatalogueSeries,
)


def _normal(value: object | None, maximum_length: int = 500) -> str | None:
    if value is None or not str(value).strip():
        return None
    try:
        return normalize_catalogue_name(str(value), maximum_length=maximum_length)[1]
    except ValueError:
        return None


_CODE_HOMOGLYPHS = str.maketrans({"а": "a", "в": "b", "е": "e", "к": "k", "м": "m"})
_ALPHANUMERIC = re.compile(r"[^0-9a-zа-яё]+", re.IGNORECASE)
_CITY_QUALIFIER = re.compile(r"\s*\(\s*г\.?\s+[^)]*\)\s*$", re.IGNORECASE)


def _identity_keys(value: object | None) -> set[str]:
    """Return conservative import-only spelling keys without changing Catalogue identity."""
    normalized = _normal(value)
    if normalized is None:
        return set()
    compact = _ALPHANUMERIC.sub("", normalized)
    return {normalized, compact} if compact else {normalized}


def _manufacturer_keys(value: object | None) -> set[str]:
    normalized = _normal(value, 160)
    if normalized is None:
        return set()
    without_city = _CITY_QUALIFIER.sub("", normalized)
    return {key for candidate in (normalized, without_city) for key in _identity_keys(candidate)}


def _historical_code_keys(value: object | None) -> set[str]:
    """Normalize short letter-number catalogue codes without changing names."""
    normalized = _normal(value, 64)
    if normalized is None:
        return set()
    keys = {normalized}
    if len(normalized) <= 12 and any(character.isdigit() for character in normalized):
        keys.add(normalized.translate(_CODE_HOMOGLYPHS))
    return keys


@dataclass(frozen=True, slots=True)
class ImportCatalogueCandidate:
    id: UUID
    name: str
    manufacturer: str
    series: str | None
    article_number: str | None
    issue_number: str | None
    score: int
    reasons: tuple[str, ...]

    def projection(self) -> dict[str, object]:
        return {
            "id": str(self.id),
            "name": self.name,
            "manufacturer": self.manufacturer,
            "series": self.series,
            "article_number": self.article_number,
            "issue_number": self.issue_number,
            "score": self.score,
            "reasons": list(self.reasons),
        }


class ImportCatalogueIndex:
    def __init__(self) -> None:
        self.rows: dict[
            UUID,
            tuple[
                CatalogueItem,
                CatalogueManufacturer,
                CatalogueSeries | None,
                CatalogueBrand | None,
                CatalogueScale | None,
            ],
        ] = {}
        self.aliases: dict[UUID, set[str]] = defaultdict(set)
        self.alias_codes: dict[UUID, set[str]] = defaultdict(set)
        self.articles: dict[UUID, set[str]] = defaultdict(set)
        self.by_name: dict[str, set[UUID]] = defaultdict(set)
        self.by_identity: dict[str, set[UUID]] = defaultdict(set)
        self.by_alias: dict[str, set[UUID]] = defaultdict(set)
        self.by_article: dict[str, set[UUID]] = defaultdict(set)
        self.by_issue: dict[str, set[UUID]] = defaultdict(set)
        self.production_manufacturers: dict[UUID, set[str]] = defaultdict(set)
        self.manufacturer_keys: dict[UUID, set[str]] = defaultdict(set)
        self.production_manufacturer_keys: dict[UUID, set[str]] = defaultdict(set)

    @classmethod
    async def load(cls, session: AsyncSession) -> ImportCatalogueIndex:
        value = cls()
        rows = (
            await session.execute(
                select(
                    CatalogueItem,
                    CatalogueManufacturer,
                    CatalogueSeries,
                    CatalogueBrand,
                    CatalogueScale,
                )
                .join(
                    CatalogueManufacturer, CatalogueManufacturer.id == CatalogueItem.manufacturer_id
                )
                .outerjoin(CatalogueSeries, CatalogueSeries.id == CatalogueItem.series_id)
                .outerjoin(CatalogueBrand, CatalogueBrand.id == CatalogueItem.brand_id)
                .outerjoin(CatalogueScale, CatalogueScale.id == CatalogueItem.scale_id)
                .where(
                    CatalogueItem.editorial_state == "published",
                    CatalogueItem.merged_into_id.is_(None),
                    CatalogueManufacturer.editorial_state == "published",
                )
            )
        ).all()
        ids = [row[0].id for row in rows]
        for item, manufacturer, series, brand, scale in rows:
            value.rows[item.id] = (item, manufacturer, series, brand, scale)
            value.by_name[item.normalized_name].add(item.id)
            value.manufacturer_keys[item.id].update(_manufacturer_keys(manufacturer.name))
            value.manufacturer_keys[item.id].update(
                _manufacturer_keys(manufacturer.display_name_ru)
            )
            value.manufacturer_keys[item.id].update(
                _manufacturer_keys(manufacturer.display_name_en)
            )
            for key in _identity_keys(item.name):
                value.by_identity[key].add(item.id)
            if item.normalized_display_name_ru:
                value.by_name[item.normalized_display_name_ru].add(item.id)
                for key in _identity_keys(item.display_name_ru):
                    value.by_identity[key].add(item.id)
            if item.display_name_en:
                for key in _identity_keys(item.display_name_en):
                    value.by_identity[key].add(item.id)
            article = _normal(item.article_number, 100)
            issue = _normal(item.issue_number, 64)
            if article:
                value.articles[item.id].add(article)
                value.by_article[article].add(item.id)
            if issue:
                value.by_issue[issue].add(item.id)
        if ids:
            for item_id, normalized in (
                await session.execute(
                    select(CatalogueAlias.catalogue_item_id, CatalogueAlias.normalized_value).where(
                        CatalogueAlias.catalogue_item_id.in_(ids)
                    )
                )
            ).all():
                value.aliases[item_id].add(normalized)
                value.by_name[normalized].add(item_id)
                for key in _identity_keys(normalized):
                    value.by_identity[key].add(item_id)
                for code in _historical_code_keys(normalized):
                    value.alias_codes[item_id].add(code)
                    value.by_alias[code].add(item_id)
            for item_id, normalized in (
                await session.execute(
                    select(
                        CatalogueArticleAssignment.catalogue_item_id,
                        CatalogueArticleCode.normalized_code,
                    )
                    .join(
                        CatalogueArticleCode,
                        CatalogueArticleCode.id == CatalogueArticleAssignment.article_code_id,
                    )
                    .where(CatalogueArticleAssignment.catalogue_item_id.in_(ids))
                )
            ).all():
                value.articles[item_id].add(normalized)
                value.by_article[normalized].add(item_id)
            for item_id, normalized_name in (
                await session.execute(
                    select(
                        CatalogueProductionAssignment.catalogue_item_id,
                        CatalogueManufacturer.normalized_name,
                    )
                    .join(
                        CatalogueManufacturer,
                        CatalogueManufacturer.id == CatalogueProductionAssignment.manufacturer_id,
                    )
                    .where(CatalogueProductionAssignment.catalogue_item_id.in_(ids))
                )
            ).all():
                value.production_manufacturers[item_id].add(normalized_name)
                value.production_manufacturer_keys[item_id].update(
                    _manufacturer_keys(normalized_name)
                )
        return value

    def candidate(
        self, item_id: UUID, *, score: int = 0, reasons: tuple[str, ...] = ()
    ) -> ImportCatalogueCandidate | None:
        row = self.rows.get(item_id)
        if row is None:
            return None
        item, manufacturer, series, _brand, _scale = row
        return ImportCatalogueCandidate(
            id=item.id,
            name=item.display_name_ru or item.display_name_en or item.name,
            manufacturer=manufacturer.display_name_ru
            or manufacturer.display_name_en
            or manufacturer.name,
            series=(series.display_name_ru or series.display_name_en or series.name)
            if series
            else None,
            article_number=item.article_number,
            issue_number=item.issue_number,
            score=score,
            reasons=reasons,
        )

    def matches(
        self, normalized: dict[str, Any], *, limit: int = 5
    ) -> list[ImportCatalogueCandidate]:
        item_data = normalized.get("item")
        if not isinstance(item_data, dict):
            return []
        name = _normal(item_data.get("name"), 240)
        prototype = _normal(item_data.get("prototype_model"), 200)
        manufacturer = _normal(item_data.get("model_manufacturer"), 160)
        series_name = _normal(item_data.get("series"), 160)
        article = _normal(item_data.get("article_number"), 100)
        issue = _normal(item_data.get("model_number"), 100)
        issue_keys = _historical_code_keys(item_data.get("model_number"))
        scale = str(item_data.get("scale") or "").replace(" ", "") or None
        candidate_ids: set[UUID] = set()
        identity_keys: set[str] = set()
        for identity in (name, prototype):
            if identity:
                candidate_ids.update(self.by_name.get(identity, set()))
                for key in _identity_keys(identity):
                    identity_keys.add(key)
                    candidate_ids.update(self.by_identity.get(key, set()))
        if article:
            candidate_ids.update(self.by_article.get(article, set()))
        if issue:
            candidate_ids.update(self.by_issue.get(issue, set()))
            # Historical catalogue numbers such as Saratov A1 are aliases, not
            # globally unique issue numbers. They make a record discoverable but
            # deliberately carry too little weight for automatic linking alone.
            for issue_key in issue_keys:
                candidate_ids.update(self.by_alias.get(issue_key, set()))
        candidates: list[ImportCatalogueCandidate] = []
        for item_id in candidate_ids:
            item, maker, series, _brand, catalogue_scale = self.rows[item_id]
            reasons: list[str] = []
            score = 0
            identity_values = {value for value in (name, prototype) if value}
            if (
                item.normalized_name in identity_values
                or item.normalized_display_name_ru in identity_values
            ):
                reasons.append("exact_name")
                score += 45
            elif identity_values & self.aliases[item_id]:
                reasons.append("alias")
                score += 40
            elif identity_keys & {
                key
                for value in (item.name, item.display_name_ru, item.display_name_en)
                for key in _identity_keys(value)
            }:
                reasons.append("normalized_name")
                score += 45
            manufacturer_keys = _manufacturer_keys(manufacturer)
            catalogue_maker_keys = self.manufacturer_keys[item_id] or {
                key
                for value in (maker.name, maker.display_name_ru, maker.display_name_en)
                for key in _manufacturer_keys(value)
            }
            historical_maker_keys = self.production_manufacturer_keys[item_id] or {
                key
                for value in self.production_manufacturers[item_id]
                for key in _manufacturer_keys(value)
            }
            maker_match = bool(manufacturer_keys & catalogue_maker_keys)
            if maker_match:
                reasons.append("manufacturer")
                score += 30
            elif manufacturer_keys & historical_maker_keys:
                reasons.append("historical_manufacturer")
                score += 10
            series_match = (
                series_name == series.normalized_name if series and series_name else False
            )
            if series_match:
                reasons.append("series")
                score += 30
            article_match = article in self.articles[item_id] if article else False
            if article_match:
                reasons.append("article")
                score += 35
            issue_match = issue == _normal(item.issue_number, 64) if issue else False
            if issue_match:
                reasons.append("issue")
                score += 30
            elif issue_keys & self.alias_codes[item_id]:
                reasons.append("issue_alias")
                score += 10
            if scale and catalogue_scale and scale == catalogue_scale.display_name.replace(" ", ""):
                reasons.append("scale")
                score += 10
            # Article-only/name-only matches remain visible but never silently become strong.
            if score:
                candidate = self.candidate(item_id, score=score, reasons=tuple(reasons))
                if candidate:
                    candidates.append(candidate)
        candidates.sort(key=lambda row: (-row.score, row.name.casefold(), str(row.id)))
        return candidates[:limit]

    @staticmethod
    def auto_select(candidates: list[ImportCatalogueCandidate]) -> ImportCatalogueCandidate | None:
        if not candidates or candidates[0].score < 70:
            return None
        if len(candidates) > 1 and candidates[1].score == candidates[0].score:
            return None
        return candidates[0]
