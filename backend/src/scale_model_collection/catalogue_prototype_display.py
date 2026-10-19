"""Locale-aware display labels for stable illustration prototype identities.

Source names, aliases, and prototype keys remain unchanged.  This module only projects a
review-facing label from verified aliases and the explicitly approved Soviet/Russian maker
vocabulary.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")

# These are identity-preserving maker forms approved for P3.6B-R4.  This is deliberately not a
# general transliteration engine: foreign Latin-standard identities remain untouched.
LATIN_TO_RU = {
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
RU_TO_LATIN = {value: key for key, value in LATIN_TO_RU.items()}
RU_TO_LATIN.update({"ЕрАЗ": "ErAZ", "ЯАЗ": "YaAZ"})


def _replace_prefix(value: str, mapping: dict[str, str]) -> str | None:
    for source in sorted(mapping, key=len, reverse=True):
        match = re.match(rf"^{re.escape(source)}(?=$|[\s\-–—])", value, re.IGNORECASE)
        if match:
            return f"{mapping[source]}{value[match.end() :]}"
    return None


def prototype_display_labels(canonical_name: str, aliases: Sequence[str]) -> dict[str, str]:
    """Return conservative RU/EN labels without altering the canonical source identity."""

    values = [canonical_name.strip(), *(value.strip() for value in aliases if value.strip())]
    ru_alias = next((value for value in values if CYRILLIC_RE.search(value)), None)
    en_alias = next((value for value in values if not CYRILLIC_RE.search(value)), None)

    ru = ru_alias or _replace_prefix(canonical_name, LATIN_TO_RU) or canonical_name
    en = en_alias or _replace_prefix(canonical_name, RU_TO_LATIN) or canonical_name
    return {"ru": ru, "en": en}


def prototype_display_name(canonical_name: str, aliases: Sequence[str], locale: str) -> str:
    labels = prototype_display_labels(canonical_name, aliases)
    return labels["ru" if locale == "ru" else "en"]
