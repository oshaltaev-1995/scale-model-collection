"""Conservative locale projection for Catalogue release titles.

The source title in :class:`CatalogueItem` remains immutable provenance.  A reviewed Russian
projection may be persisted separately; until it has been reconciled, only the explicit maker
and product vocabulary below is projected.  This is intentionally not a transliterator.
"""

from __future__ import annotations

import re
from functools import cache
from typing import Any, cast

from fastapi import Request
from sqlalchemy import String, false, func, literal
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.catalogue_domain import normalize_catalogue_name
from scale_model_collection.catalogue_english_imports import COLOURS, IMPORTED_TITLES, PROTOTYPES
from scale_model_collection.catalogue_english_names import LEGACY_ENGLISH_CATALOGUE_NAMES
from scale_model_collection.models import CatalogueItem

_TOKEN_MAP = {
    "AMO": "АМО",
    "Aurus": "Аурус",
    "Avtokam": "Автокам",
    "AvtoVAZ": "АвтоВАЗ",
    "BelAZ": "БелАЗ",
    "ErAZ": "ЕрАЗ",
    "Eraz": "ЕрАЗ",
    "GAZ": "ГАЗ",
    "IAZ": "ИАЗ",
    "IZH": "ИЖ",
    "KIM": "КИМ",
    "KamAZ": "КамАЗ",
    "KAvZ": "КАвЗ",
    "KrAZ": "КрАЗ",
    "LiAZ": "ЛиАЗ",
    "LuAZ": "ЛуАЗ",
    "Lada": "Лада",
    "MAZ": "МАЗ",
    "Moskvich": "Москвич",
    "NAMI": "НАМИ",
    "NATI": "НАТИ",
    "PAZ": "ПАЗ",
    "RAF": "РАФ",
    "Russo-Balt": "Руссо-Балт",
    "SMZ": "СМЗ",
    "UAZ": "УАЗ",
    "VAZ": "ВАЗ",
    "VIS": "ВИС",
    "YaAZ": "ЯАЗ",
    "ZAZ": "ЗАЗ",
    "ZIL": "ЗИЛ",
    "ZIS": "ЗИС",
    "ZIM": "ЗИМ",
}

# Search variants do not change the stored marque or its display spelling.
SEARCH_MARQUES = tuple(
    (ru.casefold(), en.casefold())
    for en, ru in _TOKEN_MAP.items()
    if en
    in {
        "AMO",
        "BelAZ",
        "VAZ",
        "VIS",
        "GAZ",
        "ErAZ",
        "ZAZ",
        "ZIL",
        "ZIM",
        "ZIS",
        "IZH",
        "KAvZ",
        "KamAZ",
        "KIM",
        "KrAZ",
        "LiAZ",
        "LuAZ",
        "MAZ",
        "NAMI",
        "NATI",
        "PAZ",
        "RAF",
        "SMZ",
        "UAZ",
        "YaAZ",
    }
) + (("куаз", "kuaz"), ("газель", "gazelle"))

# Catalogue marque labels are shared reference vocabulary, not personal names or
# arbitrary release text. Only these already reviewed names have locale forms.
_BRAND_EN = {russian.casefold(): english for english, russian in _TOKEN_MAP.items()}
_BRAND_EN.update({"ер-аз": "ErAZ", "ераз": "ErAZ", "урал": "Ural", "газ-саз": "GAZ-SAZ"})
_BRAND_RU = {english.casefold(): russian for english, russian in _TOKEN_MAP.items()}
_BRAND_RU.update({"ural": "Урал", "gaz-saz": "ГАЗ-САЗ"})


def catalogue_brand_display_name(source_name: str, locale: str) -> str:
    """Project a known marque label; leave unrecognized source names unchanged."""

    known = _BRAND_RU if locale == "ru" else _BRAND_EN
    return known.get(source_name.strip().casefold(), source_name)


# Product names with an established Russian form.  We replace only quoted or word-bounded tokens;
# unknown foreign/source wording is retained for owner review rather than guessed.
_PRODUCT_MAP = {
    "Atamán-Ermak": "Атаман-Ермак",
    "Autobus Turístico": "туристический автобус",
    "Ambulancia": "скорая помощь",
    "Arbat": "Арбат",
    "Bars": "Барс",
    "CCCP": "СССР",
    "Cupé": "Купе",
    "Dana": "Дана",
    "Gaviota": "Чайка",
    "GAZelle-Business": "ГАЗель-Бизнес",
    "GAZelle": "ГАЗель",
    "Gazelle": "ГАЗель",
    "Istra": "Истра",
    "Juegos olímpícos": "Олимпийская",
    "Kombi": "Комби",
    "Latvija": "Латвия",
    "Latvia": "Латвия",
    "Meridian": "Меридиан",
    "Moskvitch": "Москвич",
    "Nadezhda": "Надежда",
    "Natasha": "Наташа",
    "Niva": "Нива",
    "ODA": "Ода",
    "Oka": "Ока",
    "ORUD-GAI": "ОРУД-ГАИ",
    "Orbita": "Орбита",
    "Patriot": "Патриот",
    "Pickup": "Пикап",
    "Policía de transito CCCP": "ГАИ СССР",
    "Policía CCCP": "Милиция СССР",
    "Pobeda": "Победа",
    "Poni": "Пони",
    "Pony": "Пони",
    "Prince Vladimir": "Князь Владимир",
    "Profi": "Профи",
    "Río": "Река",
    "Sable": "Соболь",
    "Satélite": "Спутник",
    "Simbir": "Симбир",
    "Spriditis": "Спридитис",
    "Sputnik": "Спутник",
    "Start": "Старт",
    "Tavria": "Таврия",
    "Taxi de ruta fija": "маршрутное такси",
    "Tigre": "Тигр",
    "Victoria": "Победа",
    "Victory": "Победа",
    "Volga": "Волга",
    "Volyn": "Волынь",
    "Yauza": "Яуза",
    "Youth": "Юность",
    "Zaporozhets": "Запорожец",
    "Zhigulí": "Жигули",
}


def conservative_russian_catalogue_name(source_name: str) -> str:
    """Return a deterministic reviewed-vocabulary projection, never general transliteration."""

    projected = source_name.strip()
    for source in sorted(_TOKEN_MAP, key=len, reverse=True):
        projected = re.sub(
            rf"^{re.escape(source)}(?=$|[\s\-–—])",
            _TOKEN_MAP[source],
            projected,
            count=1,
            flags=re.IGNORECASE,
        )
    for source in sorted(_PRODUCT_MAP, key=len, reverse=True):
        projected = re.sub(
            rf"(?<![\wЀ-ӿ]){re.escape(source)}(?![\wЀ-ӿ])",
            _PRODUCT_MAP[source],
            projected,
            flags=re.IGNORECASE,
        )
    return projected


def catalogue_item_display_name(item: Any, locale: str) -> str:
    """Use the saved name for this locale, keeping the source identity separate."""

    if locale == "ru":
        russian = (getattr(item, "display_name_ru", None) or "").strip()
        return russian or conservative_russian_catalogue_name(item.name)

    source = item.name.strip()
    saved = (getattr(item, "display_name_en", None) or "").strip()
    # A copied source and a missing translation represent the same original label.
    override = saved if saved != source else ""
    maker = getattr(item, "manufacturer_id", None)
    if maker is not None and (translated := IMPORTED_TITLES.get(maker, {}).get((source, override))):
        return translated
    return override or LEGACY_ENGLISH_CATALOGUE_NAMES.get(source, saved or cast(str, item.name))


def catalogue_prototype_label(value: str | None, locale: str) -> str | None:
    return PROTOTYPES.get(value, value) if value and locale == "en" else value


def catalogue_colour_label(value: str | None, locale: str) -> str | None:
    return COLOURS.get(value, value) if value and locale == "en" else value


def _title_columns() -> tuple[Any, Any]:
    """Mirror the exact source/override pair used by the Python projection."""
    source = func.trim(CatalogueItem.name)
    saved = func.trim(CatalogueItem.display_name_en)
    return source, func.coalesce(func.nullif(saved, source), "")


type _EnglishLabels = dict[str, dict[str, dict[str, str]]]


@cache
def _import_search_index() -> tuple[tuple[str, str, str, str, str], ...]:
    from scale_model_collection.catalogue_search import normalize_catalogue_search_text

    return tuple(
        (str(maker), source, override, title, normalize_catalogue_search_text(title))
        for maker, labels in IMPORTED_TITLES.items()
        for (source, override), title in labels.items()
    )


def _matching_labels(query: str | None) -> _EnglishLabels:
    from scale_model_collection.catalogue_search import catalogue_text_matcher

    matches = catalogue_text_matcher(query) if query else None
    result: _EnglishLabels = {}
    for maker, source, saved, title, normalized in _import_search_index():
        if matches is None or matches(normalized):
            result.setdefault(maker, {}).setdefault(source, {})[saved] = title
    return result


@cache
def _sort_labels() -> _EnglishLabels:
    return _matching_labels(None)


def _translated_title(labels: _EnglishLabels) -> ColumnElement[str]:
    # The number of SQL parameters stays constant even for very broad queries.
    return func.jsonb_extract_path_text(
        literal(labels, type_=JSONB), CatalogueItem.manufacturer_id.cast(String), *_title_columns()
    )


@cache
def _prototype_search_index() -> tuple[tuple[str, str], ...]:
    from scale_model_collection.catalogue_search import normalize_catalogue_search_text

    return tuple(
        (source, normalize_catalogue_search_text(label)) for source, label in PROTOTYPES.items()
    )


def imported_title_match(normalized_query: str) -> ColumnElement[bool]:
    """Match translations only while the same source and saved text still apply."""
    from scale_model_collection.catalogue_search import catalogue_text_matcher

    labels = _matching_labels(normalized_query)
    matches = catalogue_text_matcher(normalized_query)
    prototypes = [source for source, label in _prototype_search_index() if matches(label)]
    titles = _translated_title(labels).is_not(None) if labels else false()
    return titles | CatalogueItem.prototype_model.in_(prototypes) if prototypes else titles


def reviewed_english_catalogue_search_titles(query: str) -> tuple[str, ...]:
    """Return exact source titles whose reviewed English display matches a query."""

    from scale_model_collection.catalogue_search import (
        catalogue_text_matcher,
        normalize_catalogue_search_text,
    )

    if not query.strip():
        return ()
    matches = catalogue_text_matcher(normalize_catalogue_search_text(query))
    return tuple(
        source
        for source, english in LEGACY_ENGLISH_CATALOGUE_NAMES.items()
        if matches(normalize_catalogue_search_text(english))
    )


def catalogue_item_sort_expression(locale: str, *, by_title: bool = False) -> Any:
    if locale == "ru":
        return func.coalesce(
            CatalogueItem.normalized_display_name_ru,
            CatalogueItem.normalized_name,
        )
    if by_title:
        # Sort before pagination. Use a single bound lookup rather than a CASE
        # per model. Keep the existing catalogue/issue ordering lightweight.
        source, saved = _title_columns()
        imported = _translated_title(_sort_labels())
        legacy = func.jsonb_extract_path_text(
            literal(LEGACY_ENGLISH_CATALOGUE_NAMES, type_=JSONB), source
        )
        return func.lower(func.coalesce(imported, func.nullif(saved, ""), legacy, source))
    return func.coalesce(
        func.nullif(func.lower(func.trim(CatalogueItem.display_name_en)), ""),
        CatalogueItem.normalized_name,
    )


def catalogue_context_name_expression(record: Any, locale: str) -> Any:
    """Display a manufacturer's or series' saved label, falling back to its source name."""

    name = record.display_name_ru if locale == "ru" else record.display_name_en
    return func.coalesce(func.nullif(func.trim(name), ""), record.name)


def normalized_russian_catalogue_name(source_name: str) -> tuple[str, str]:
    return normalize_catalogue_name(conservative_russian_catalogue_name(source_name))


def requested_locale(request: Request, fallback: str = "en") -> str:
    """Use the localized bundle's explicit header, with an authenticated preference fallback."""

    supplied = request.headers.get("x-oma-locale", "").strip().lower()
    if supplied in {"en", "ru"}:
        return supplied
    return str(fallback) if fallback in {"en", "ru"} else "en"
