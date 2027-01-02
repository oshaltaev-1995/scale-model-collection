"""Search-only Catalogue normalization without changing identity keys."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable
from typing import Any

from sqlalchemy import String, cast, func, literal, or_, select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.catalogue_display_names import SEARCH_MARQUES, imported_title_match
from scale_model_collection.models import CatalogueAlias, CatalogueItem

_SEARCH_DASHES = "-\u058a\u05be\u1400\u1806\u2010\u2011\u2012\u2013\u2014\u2015\u2e17\u2e1a\u2e3a\u2e3b\u2e40\u301c\u3030\u30a0\ufe31\ufe32\ufe58\ufe63\uff0d"
_DASH_TRANSLATION = str.maketrans(_SEARCH_DASHES, " " * len(_SEARCH_DASHES))
_WHITESPACE = re.compile(r"\s+")


def normalize_catalogue_search_text(value: str) -> str:
    """Normalize query punctuation while leaving canonical identity untouched."""

    if any(unicodedata.category(character) == "Cc" for character in value):
        raise ValueError("catalogue search cannot contain control characters")
    translated = unicodedata.normalize("NFKC", value).casefold().translate(_DASH_TRANSLATION)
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


# Only complete, reviewed marque tokens have boundaries. Other text, numbers and
# article fragments retain the normal substring search.
_LATIN = "abekmopctyx"
_CYRILLIC = "авекморстух"
_TO_RU = str.maketrans(_LATIN, _CYRILLIC)
_TO_EN = str.maketrans(_CYRILLIC, _LATIN)
_WORD = re.compile(r"[^\W\d_]+")
_NUMBER_SEPARATOR = re.compile(r" *(?=\d)")
_MARQUES: dict[str, tuple[str, ...]] = {}
for _ru, _en in SEARCH_MARQUES:
    _MARQUES[_ru] = _MARQUES[_en] = (_ru, _en)
_MARQUES["газ"] = _MARQUES["gaz"] = ("газ", "gaz", "газель", "gazelle")


# Correct full keyboard slips only for catalogue vocabulary. Keep arbitrary
# fragments literal so a book code, part number or nickname cannot be rewritten.
_KEYS = "qwertyuiop[]asdfghjkl;'zxcvbnm,."
_KEYS_RU = "йцукенгшщзхъфывапролджэячсмитьбю"
_SWAP_KEYS = str.maketrans(_KEYS + _KEYS_RU, _KEYS_RU + _KEYS)
_LAYOUT = dict(_MARQUES)
for _names in (
    "москвич moskvich moskvitch",
    "нива niva",
    "волга volga",
    "лада lada",
    "жигули zhiguli",
    "чайка chaika",
    "запорожец zaporozhets",
    "агат agat",
    "тантал tantal",
    "радон radon",
    "такси taxi",
    "саратов saratov",
    "уазик uazik",
    "автолегенды autolegends",
    "велли welly",
    "hongwell хонгвелл",
    "ford форд",
    "bmw бмв",
    "audi ауди",
    "mercedes мерседес",
    "toyota тойота",
    "renault рено",
    "киа kia",
    "шкода skoda",
    "опель opel",
    "камри camry",
    "победа pobeda",
    "днепр dnepr",
    "зил zil",
    "модель model",
):
    _terms = tuple(_names.split())
    for _term in _terms:
        _LAYOUT[_term] = _terms
_LAYOUT_ERRORS = {
    key.translate(_SWAP_KEYS): forms
    for key, forms in _LAYOUT.items()
    if key.translate(_SWAP_KEYS) not in _LAYOUT
}


# Some Russian letters sit on punctuation keys on the English keyboard.
_SPECIAL = [w for w in _LAYOUT_ERRORS if not w.isalpha()]
_SEARCH_TOKEN = re.compile(
    r"(?<![^\W\d_])(?:" + "|".join(map(re.escape, _SPECIAL)) + r")(?![^\W\d_])|" + _WORD.pattern
)


def marque_spellings(word: str) -> tuple[str, ...]:
    """Accept mixed keyboard lookalikes only for known marques, not arbitrary words."""
    if forms := _LAYOUT.get(word) or _LAYOUT_ERRORS.get(word):
        return forms
    if re.search("[а-я]", word) and re.search("[a-z]", word):
        return _MARQUES.get(word.translate(_TO_RU)) or _MARQUES.get(word.translate(_TO_EN), ())
    return ()


def _marque_pattern(query: str, *, postgres: bool = False) -> str | None:
    letter = "[[:alpha:]]" if postgres else r"[^\W\d_]"
    parts: list[str] = []
    end = 0
    for word in _SEARCH_TOKEN.finditer(query):
        forms = marque_spellings(word.group())
        if not forms:
            continue
        parts.append(re.escape(query[end : word.start()]))
        variants = "|".join(re.escape(form) for form in forms)
        parts.append(f"(?<!{letter})(?:{variants})(?!{letter})")
        end = word.end()
        if separator := _NUMBER_SEPARATOR.match(query, end):
            parts.append(" *")
            end = separator.end()
    if not parts:
        return None
    parts.append(re.escape(query[end:]))
    return "".join(parts)


def catalogue_text_matcher(normalized_query: str) -> Callable[[str], bool]:
    pattern = _marque_pattern(normalized_query)
    if pattern is None:
        return lambda text: normalized_query in text
    regex = re.compile(pattern)
    return lambda text: regex.search(text) is not None


def vehicle_text_predicate(
    term: str, *, catalogue: bool = False
) -> Callable[[Any], ColumnElement[bool]]:
    """Share marque matching across the catalogue, owner items and wishlist fields."""
    normalized = (
        term if catalogue else _WHITESPACE.sub(" ", term.casefold().translate(_DASH_TRANSLATION))
    )
    pattern = _marque_pattern(normalized, postgres=True)
    if pattern is not None:
        return lambda column: _normalized_expression(column).regexp_match(pattern)
    # Normalization only changes case, dashes and whitespace. It cannot
    # create or join digit runs. A literal number fragment therefore needs
    # neither a regexp nor a case conversion on each of the searchable fields.
    if catalogue and term.isascii() and term.isdecimal():
        return lambda column: func.strpos(cast(column, String), term) > 0
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    def contains(column: Any) -> ColumnElement[bool]:
        # Only multi-word terms need SQL punctuation/whitespace folding.
        field = _normalized_expression(column) if catalogue and " " in term else column
        return field.ilike(f"%{escaped}%", escape="\\")

    return contains


def catalogue_search_predicate(
    normalized_query: str,
    *,
    extra_columns: Iterable[Any] = (),
) -> ColumnElement[bool]:
    """Match the same normalized fields in public Catalogue and reviewer search."""

    matches = vehicle_text_predicate(normalized_query, catalogue=True)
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
                matches(CatalogueAlias.value),
                matches(CatalogueAlias.normalized_value),
            ),
        )
        .exists()
    )
    return or_(
        *(matches(column) for column in item_columns),
        alias_match,
        imported_title_match(normalized_query),
    )
