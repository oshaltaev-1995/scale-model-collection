"""Conservative locale projection for Catalogue release titles.

The source title in :class:`CatalogueItem` remains immutable provenance.  A reviewed Russian
projection may be persisted separately; until it has been reconciled, only the explicit maker
and product vocabulary below is projected.  This is intentionally not a transliterator.
"""

from __future__ import annotations

import re
from typing import Any, cast

from fastapi import Request
from sqlalchemy import func

from scale_model_collection.catalogue_domain import normalize_catalogue_name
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
_BRAND_EN.update({"ер-аз": "ErAZ", "ераз": "ErAZ"})
_BRAND_RU = {english.casefold(): russian for english, russian in _TOKEN_MAP.items()}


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

    field = "display_name_ru" if locale == "ru" else "display_name_en"
    persisted = getattr(item, field, None)
    if isinstance(persisted, str) and persisted.strip():
        # A reviewed legacy import copied its Russian source into both locale
        # fields. Project only an exact known duplicate, never a custom EN title.
        if locale == "en" and persisted.strip() == item.name.strip():
            return LEGACY_ENGLISH_CATALOGUE_NAMES.get(item.name.strip(), persisted.strip())
        return persisted.strip()
    if locale == "ru":
        return conservative_russian_catalogue_name(item.name)
    return LEGACY_ENGLISH_CATALOGUE_NAMES.get(item.name.strip(), cast(str, item.name))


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


def catalogue_item_sort_expression(locale: str) -> Any:
    if locale == "ru":
        return func.coalesce(
            CatalogueItem.normalized_display_name_ru,
            CatalogueItem.normalized_name,
        )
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
