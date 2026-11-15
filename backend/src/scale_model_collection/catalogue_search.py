"""Search-only Catalogue normalization without changing identity keys."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Any

from sqlalchemy import String, cast, func, literal, or_, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.models import CatalogueAlias, CatalogueItem

_SEARCH_DASHES = "-\u058a\u05be\u1400\u1806\u2010\u2011\u2012\u2013\u2014\u2015\u2e17\u2e1a\u2e3a\u2e3b\u2e40\u301c\u3030\u30a0\ufe31\ufe32\ufe58\ufe63\uff0d"
_WHITESPACE = re.compile(r"\s+")


def normalize_catalogue_search_text(value: str) -> str:
    """Normalize query punctuation while leaving canonical identity untouched."""

    if any(unicodedata.category(character) == "Cc" for character in value):
        raise ValueError("catalogue search cannot contain control characters")
    translated = (
        unicodedata.normalize("NFKC", value)
        .casefold()
        .translate(str.maketrans(_SEARCH_DASHES, " " * len(_SEARCH_DASHES)))
    )
    normalized = _WHITESPACE.sub(" ", translated).strip()
    if not normalized:
        raise ValueError("catalogue search must not be blank")
    return normalized


def _normalized_expression(column: Any) -> ColumnElement[str]:
    translated = func.translate(
        func.lower(func.coalesce(cast(column, String), literal(""))),
        _SEARCH_DASHES,
        " " * len(_SEARCH_DASHES),
    )
    return func.trim(func.regexp_replace(translated, r"\s+", " ", "g"))


def catalogue_search_predicate(
    normalized_query: str,
    *,
    extra_columns: Iterable[Any] = (),
) -> ColumnElement[bool]:
    """Match the same normalized fields in public Catalogue and reviewer search."""

    escaped = normalized_query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    item_columns: tuple[Any, ...] = (
        CatalogueItem.name,
        CatalogueItem.normalized_name,
        CatalogueItem.display_name_en,
        CatalogueItem.display_name_ru,
        CatalogueItem.normalized_display_name_ru,
        CatalogueItem.article_number,
        CatalogueItem.issue_number,
        CatalogueItem.prototype_model,
        *extra_columns,
    )
    alias_match = (
        select(CatalogueAlias.id)
        .where(
            CatalogueAlias.catalogue_item_id == CatalogueItem.id,
            or_(
                _normalized_expression(CatalogueAlias.value).ilike(pattern, escape="\\"),
                _normalized_expression(CatalogueAlias.normalized_value).ilike(pattern, escape="\\"),
            ),
        )
        .exists()
    )
    return or_(
        *(_normalized_expression(column).ilike(pattern, escape="\\") for column in item_columns),
        alias_match,
    )
