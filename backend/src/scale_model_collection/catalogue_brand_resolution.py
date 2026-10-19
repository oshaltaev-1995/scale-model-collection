"""Conservative, reproducible prototype-marque reconciliation for Catalogue records.

The resolver deliberately returns ``None`` when a release title does not state an unambiguous
prototype marque.  Scale-model maker, publication series and historical production assignments
are never used as substitutes for the vehicle marque.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from importlib import import_module
from typing import Protocol, cast


@dataclass(frozen=True, slots=True)
class CatalogueBrandResolution:
    name: str
    rule: str


class _SourceResolution(Protocol):
    canonical_name: str | None
    parser: str


class _SourceResolver(Protocol):
    def __call__(
        self,
        *,
        source_key: str,
        source_record_key: str | None,
        name: str,
        prototype_model: str | None,
    ) -> _SourceResolution: ...


@cache
def _source_resolver() -> _SourceResolver:
    """Load the established source resolver without coupling its factory graph to API startup."""

    module = import_module("scale_model_collection.catalogue_illustration_resolution")
    return cast(_SourceResolver, module.resolve_source_title)


def _rule(name: str, *patterns: str) -> tuple[str, tuple[re.Pattern[str], ...]]:
    return name, tuple(re.compile(pattern, re.IGNORECASE) for pattern in patterns)


_RULES = (
    _rule("Москвич", r"иж[ -]?москвич", r"moskvich", r"москвич", r"\bазлк\b"),
    _rule("Руссо-Балт", r"russo[ -]?balt", r"руссо[ -]?балт"),
    _rule("ГАЗ-САЗ", r"газ-саз"),
    _rule(
        "ГАЗ",
        r"(?:^|[^a-zа-я0-9])газ(?:elle|ель)?[- /]",
        r"(?:^|[^a-zа-я0-9])gaz(?:elle)?[- /]",
        r"\bvolga\b",
        r"\bволга\b",
        r"\bzim[- ]?12\b",
        r"\bзим[- ]?12\b",
        r"\b[ac]?(?:21|22|31|32|41|42|65)r(?:22|23|31|32|33)\b",
    ),
    _rule(
        "ВАЗ",
        r"(?:^|[^a-zа-я0-9])ваз[- /]",
        r"(?:^|[^a-zа-я0-9])vaz[- /]",
        r"\blada\b",
        r"\bvolzhsky[- ]?21",
    ),
    _rule("ИЖ", r"(?:^|[^a-zа-я0-9])иж[- /]", r"(?:^|[^a-zа-я0-9])izh[- /]"),
    _rule("УАЗ", r"(?:^|[^a-zа-я0-9])уаз[- /]", r"(?:^|[^a-zа-я0-9])uaz[- /]"),
    _rule("РАФ", r"(?:^|[^a-zа-я0-9])раф[- /]", r"(?:^|[^a-zа-я0-9])raf[- /]"),
    _rule("ЗИЛ", r"(?:^|[^a-zа-я0-9])зил[- /]", r"(?:^|[^a-zа-я0-9])zil[- /]"),
    _rule("ЗИС", r"(?:^|[^a-zа-я0-9])зис[- /]", r"(?:^|[^a-zа-я0-9])zis[- /]", r"ульзис"),
    _rule(
        "ЗАЗ",
        r"(?:^|[^a-zа-я0-9])заз[- /]",
        r"(?:^|[^a-zа-я0-9])zaz[- /]",
        r"zaporozhets",
        r"запорожец",
    ),
    _rule("КрАЗ", r"(?:^|[^a-zа-я0-9])краз[- /]", r"(?:^|[^a-zа-я0-9])kraz[- /]"),
    _rule("МАЗ", r"(?:^|[^a-zа-я0-9])маз[- /]", r"(?:^|[^a-zа-я0-9])maz[- /]"),
    _rule("КамАЗ", r"(?:^|[^a-zа-я0-9])камаз[- /]", r"(?:^|[^a-zа-я0-9])kamaz[- /]"),
    _rule("БелАЗ", r"(?:^|[^a-zа-я0-9])белаз[- /]", r"(?:^|[^a-zа-я0-9])belaz[- /]"),
    _rule("Урал", r"(?:^|[^a-zа-я0-9])урал[- /]", r"(?:^|[^a-zа-я0-9])ural[- /]"),
    _rule("ЛуАЗ", r"(?:^|[^a-zа-я0-9])луаз[- /]", r"(?:^|[^a-zа-я0-9])luaz[- /]"),
    _rule("ЕрАЗ", r"(?:^|[^a-zа-я0-9])ераз[- /]", r"(?:^|[^a-zа-я0-9])eraz[- /]"),
    _rule(
        "ЯАЗ",
        r"(?:^|[^a-zа-я0-9])яаз[- /]",
        r"(?:^|[^a-zа-я0-9])yaaz[- /]",
        r"(?:^|[^a-zа-я0-9])яаг[- /]",
        r"(?:^|[^a-zа-я0-9])yag[- /]",
    ),
    _rule("АМО", r"(?:^|[^a-zа-я0-9])амо[- /]", r"(?:^|[^a-zа-я0-9])amo[- /]"),
    _rule(
        "НАМИ",
        r"(?:^|[^a-zа-я0-9])нами[- /]",
        r"(?:^|[^a-zа-я0-9])nami[- /]",
        r"(?:^|[^a-zа-я0-9])нати[- /]",
        r"(?:^|[^a-zа-я0-9])nati[- /]",
    ),
    _rule("КИМ", r"(?:^|[^a-zа-я0-9])ким[- /]", r"(?:^|[^a-zа-я0-9])kim[- /]"),
    _rule("СМЗ", r"(?:^|[^a-zа-я0-9])смз[- /]", r"(?:^|[^a-zа-я0-9])smz[- /]"),
    _rule("ВИС", r"(?:^|[^a-zа-я0-9])вис[- /]", r"(?:^|[^a-zа-я0-9])vis[- /]"),
    _rule("Aurus", r"\baurus\b"),
    _rule("ARO", r"(?:^|[^a-z0-9])aro[- /]"),
    _rule("Avtokam", r"\bavtokam[- /]"),
    _rule("Barkas", r"\bbarkas[- /]"),
    _rule("Dacia", r"\bdacia[- /]"),
    _rule("EMW", r"\bemw[- /]"),
    _rule("Estonia", r"\bestonia[- /]"),
    _rule("FIAT", r"\bfiat[- /]"),
    _rule("Ford", r"\bford[- /]", r"\bфорд[- /]"),
    _rule("FSO", r"\bfso[- /]"),
    _rule("Jeep", r"\bjeep[- /]"),
    _rule("Multicar", r"\bmulticar[- /]", r"мультикар[- /]"),
    _rule("Nysa", r"\bnysa[- /]"),
    _rule("PAZ", r"(?:^|[^a-zа-я0-9])паз[- /]", r"(?:^|[^a-zа-я0-9])paz[- /]"),
    _rule("Robur", r"\brobur\b", r"\bробур\b"),
    _rule("Rocar", r"\brocar[- /]"),
    _rule("SemAR", r"семар[- /]"),
    _rule("Skoda", r"\bskoda[- /]", r"\bškoda[- /]"),
    _rule("Syrena", r"\bsyrena[- /]"),
    _rule("Tarpan", r"\btarpan[- /]"),
    _rule("Tatra", r"\btatra[- /]"),
    _rule("Trabant", r"\btrabant[- /]"),
    _rule("Wartburg", r"\bwartburg[- /]"),
    _rule("Warszawa", r"\bwarszawa[- /]"),
    _rule("Zastawa", r"\bzastawa[- /]"),
    _rule("ZUK", r"\bzuk[- /]"),
)


def infer_catalogue_brand(
    *values: str | None,
    source_key: str | None = None,
    source_record_key: str | None = None,
) -> CatalogueBrandResolution | None:
    """Return one unambiguous marque named directly in the supplied Catalogue identity text."""

    text = " ".join(value for value in values if value).casefold().replace("ё", "е")
    if not text:
        return None
    for name, patterns in _RULES:
        if any(pattern.search(text) for pattern in patterns):
            return CatalogueBrandResolution(name=name, rule=patterns[0].pattern)
    if source_key is not None:
        source_resolution = _source_resolver()(
            source_key=source_key,
            source_record_key=source_record_key,
            name=values[0] or "" if values else "",
            prototype_model=values[1] if len(values) > 1 else None,
        )
        if source_resolution.canonical_name:
            inferred = infer_catalogue_brand(source_resolution.canonical_name)
            if inferred is not None:
                return CatalogueBrandResolution(
                    name=inferred.name,
                    rule=(f"{source_resolution.parser}:{source_record_key or 'title'}"),
                )
    return None
