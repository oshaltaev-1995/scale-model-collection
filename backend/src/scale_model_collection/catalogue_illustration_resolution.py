"""Deterministic source-aware prototype resolution for P3.6B bulk planning.

Catalogue titles are curated scale-model release evidence.  This module extracts identities that
are explicit in those titles and a deliberately bounded set of independently verified source
release/article mappings.  It never infers from colours or the miniature manufacturer.  Ambiguous
rows remain review work with a useful reason code.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass

from scale_model_collection.catalogue_domain import normalize_catalogue_name

SUPPORTED_SOURCE_KEYS = frozenset(
    {
        "deagostini.autolegends-trucks",
        "deagostini.autolegends-ussr",
        "deagostini.car-in-service",
        "deagostini.new-era",
        "nash-avtoprom.catalogue",
    }
)

# Some Nash Avtoprom source titles omit the vehicle maker even though the release article is a
# stable, corroborated identity key.  Keep this allowlist intentionally small: every entry was
# checked against an independent release listing and the documented MAZ-500 family chronology.
# Values describe the represented visual prototype; colour variants intentionally reuse it.
_VERIFIED_SOURCE_RELEASE_IDENTITIES: dict[tuple[str, str], str] = {
    ("nash-avtoprom.catalogue", "article:500A.05"): "МАЗ-500 бортовой",
    ("nash-avtoprom.catalogue", "article:500A.06"): "МАЗ-500 бортовой",
    ("nash-avtoprom.catalogue", "article:H2830"): "МАЗ-500 бортовой",
    ("nash-avtoprom.catalogue", "article:H2831"): "МАЗ-500 бортовой",
    ("nash-avtoprom.catalogue", "article:500A.01"): "МАЗ-500А бортовой",
    ("nash-avtoprom.catalogue", "article:500A.02"): "МАЗ-500А бортовой Автоэкспорт",
    ("nash-avtoprom.catalogue", "article:500A.03"): "МАЗ-500А бортовой",
    ("nash-avtoprom.catalogue", "article:500A.04"): "МАЗ-500А бортовой",
    ("nash-avtoprom.catalogue", "article:H2841"): "МАЗ-500А бортовой Автоэкспорт",
    ("nash-avtoprom.catalogue", "article:H2850"): "МАЗ-500А бортовой",
    ("nash-avtoprom.catalogue", "article:H2851"): "МАЗ-500А бортовой",
    ("nash-avtoprom.catalogue", "article:H7570"): "МАЗ-503А самосвал",
    ("nash-avtoprom.catalogue", "article:H7571"): "МАЗ-503А самосвал",
    ("nash-avtoprom.catalogue", "article:H7580"): "МАЗ-503А самосвал",
    ("nash-avtoprom.catalogue", "article:H758B"): "МАЗ-503А самосвал",
    ("nash-avtoprom.catalogue", "article:H7560"): "МАЗ-503Б самосвал",
    ("nash-avtoprom.catalogue", "article:H7561"): "МАЗ-503Б самосвал",
}

_COUNTRY_OR_PERIOD = re.compile(
    r"(?:19|20)\d{2}|(?:19|20)\d{2}\s*[-–—]\s*(?:19|20)?\d{2}|"
    r"alemania|checoslovaquia|polonia|rumania|yugoslavia|usa|ussr|urss|rusia|"
    r"ссср|россия|германия|польша|румыния|чехословакия|югославия",
    re.IGNORECASE,
)
_TERMINAL_PARENTHETICAL = re.compile(r"\s*\(([^()]*)\)\s*$")
_EDITION_SUFFIX = re.compile(r"\s*\((?:l\.?e\.?|лимит)[^)]*\)\s*$", re.IGNORECASE)
_TRAILING_YEAR = re.compile(
    r"(?:\s*[,;]\s*|\s+)\[?(?:19|20)\d{2}\s*(?:г\.?\s*(?:в\.?)?)?\]?\.?\s*$",
    re.IGNORECASE,
)
_COLOUR_WORDS = (
    "бел",
    "ч[её]рн",
    "красн",
    "син",
    "зел[её]н",
    "ж[её]лт",
    "голуб",
    "сер",
    "беж",
    "хаки",
    "оранж",
    "бирюз",
    "коричнев",
    "серебрист",
    "золотист",
    "слоновая кость",
    "песочн",
    "бордов",
    "вишн[её]в",
    "горчичн",
    "оливков",
    "салатов",
    "молочн",
    "кремов",
)
_COLOUR_SUFFIX = re.compile(
    rf"(?:\s+[-–—;/]\s*|,\s*|\s+\bцвет\b\s*)"
    rf"(?=[^\n]*(?:{'|'.join(_COLOUR_WORDS)}))[^\n]*$",
    re.IGNORECASE,
)
_NON_IDENTITY_SCALE = re.compile(r"\s*\(?\s*1\s*:\s*4[23]\s*\)?\s*$", re.IGNORECASE)
_LOW_INFORMATION = re.compile(
    r"^(?:модель|model|самосвал|седельный тягач|cедельный тягач|автоцистерна|"
    r"прицеп|п/прицеп|полуприцеп|шасси)\b",
    re.IGNORECASE,
)
_MODEL_TOKEN = re.compile(
    r"(?<!\w)[A-Za-zА-Яа-яЁёŠšŽžČč][\wА-Яа-яЁёŠšŽžČč.-]*[ -]?\d",
    re.IGNORECASE,
)
_NAMED_MAKE = re.compile(
    r"^(?:lada|audi|bmw|fiat|fso|ford|jeep|mercedes|multicar|opel|rocar|saab|"
    r"skoda|škoda|tarpan|tatra|trabant|wartburg|warszawa|zastava|zaz|zastawa|zuk|"
    r"aro|амо|белаз|газ|ваз|заз|иж|каз|кавз|камаз|ким|краз|лаз|лиаз|маз|ммз|"
    r"моаз|москвич|нефаз|паз|раф|саз|уаз|урал|яаз|зил|зис)\b",
    re.IGNORECASE,
)

_MAKER_ALIASES = (
    (re.compile(r"\b(?:moskvich|moskvitch|москвич|азлк)\b", re.IGNORECASE), "moskvich"),
    (re.compile(r"\b(?:izh|иж)\b", re.IGNORECASE), "izh"),
    (re.compile(r"\b(?:vaz|lada|ваз|лада)\b", re.IGNORECASE), "vaz"),
    (re.compile(r"\b(?:gaz|газ)\b", re.IGNORECASE), "gaz"),
    (re.compile(r"\b(?:zil|зил)\b", re.IGNORECASE), "zil"),
    (re.compile(r"\b(?:zis|зис)\b", re.IGNORECASE), "zis"),
    (re.compile(r"\b(?:uaz|уаз)\b", re.IGNORECASE), "uaz"),
    (re.compile(r"\b(?:raf|раф)\b", re.IGNORECASE), "raf"),
    (re.compile(r"\b(?:zaz|заз)\b", re.IGNORECASE), "zaz"),
    (re.compile(r"\b(?:kamaz|камаз)\b", re.IGNORECASE), "kamaz"),
    (re.compile(r"\b(?:kraz|краз)\b", re.IGNORECASE), "kraz"),
    (re.compile(r"\b(?:maz|маз)\b", re.IGNORECASE), "maz"),
)

_TRANSLITERATION = str.maketrans(
    {
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "g",
        "д": "d",
        "е": "e",
        "ё": "e",
        "ж": "zh",
        "з": "z",
        "и": "i",
        "й": "i",
        "к": "k",
        "л": "l",
        "м": "m",
        "н": "n",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "у": "u",
        "ф": "f",
        "х": "kh",
        "ц": "ts",
        "ч": "ch",
        "ш": "sh",
        "щ": "shch",
        "ъ": "",
        "ы": "y",
        "ь": "",
        "э": "e",
        "ю": "yu",
        "я": "ya",
    }
)


@dataclass(frozen=True)
class PrototypeResolution:
    prototype_key: str | None
    canonical_name: str | None
    identity_confidence: str | None
    granularity: str | None
    aliases: tuple[str, ...]
    production_period: str | None
    manufacturer: str | None
    model: str | None
    body_type: str | None
    unresolved_reason: str | None
    parser: str


def _display_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", value)
    text = text.replace("–", "-").replace("—", "-")
    text = re.sub(r"\s+", " ", text).strip(" \t\r\n,;.")
    return text


def _strip_context(value: str, *, source_key: str) -> tuple[str, str | None]:
    text = _display_text(value)
    periods: list[str] = []
    while match := _TERMINAL_PARENTHETICAL.search(text):
        context = match.group(1).strip()
        if not _COUNTRY_OR_PERIOD.search(context):
            break
        if re.search(r"(?:19|20)\d{2}", context):
            periods.append(context)
        text = text[: match.start()].rstrip()
    text = _EDITION_SUFFIX.sub("", text).strip()
    text = _NON_IDENTITY_SCALE.sub("", text).strip()
    if match := _TRAILING_YEAR.search(text):
        periods.append(match.group(0).strip(" ,;[]."))
        text = text[: match.start()].rstrip(" ,;.-")
    if source_key == "nash-avtoprom.catalogue":
        text = _COLOUR_SUFFIX.sub("", text).rstrip(" ,;.-")
    return _display_text(text), "; ".join(reversed(periods)) or None


def _identity_signature(value: str) -> str:
    signature = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    for pattern, replacement in _MAKER_ALIASES:
        signature = pattern.sub(replacement, signature)
    signature = signature.translate(_TRANSLITERATION)
    signature = re.sub(r"[\"'«»“”„]", " ", signature)
    signature = re.sub(r"(?<=\w)[ _]+(?=\d)", "-", signature)
    signature = re.sub(r"[^a-z0-9]+", "-", signature)
    signature = re.sub(r"^m-21(?=-|$)", "gaz-21", signature)
    signature = re.sub(r"^gaz-m21(?=-|$)", "gaz-21", signature)
    # A factory/model identity does not change merely because the well-known
    # model-family name is present. Keep subsequent execution terms (for
    # example, "rally") so genuinely different represented prototypes remain
    # distinct.
    signature = re.sub(r"^(gaz-\d+)-volga(?=-|$)", r"\1", signature)
    return signature.strip("-")


def _stable_key(canonical_name: str) -> str:
    signature = _identity_signature(canonical_name)
    digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:10]
    readable = signature[:138].rstrip("-") or "vehicle"
    return f"resolved:{readable}:{digest}"


def _aliases(original: str, canonical: str) -> tuple[str, ...]:
    values = [original, canonical]
    punctuation = re.sub(r"(?<=\w)[ -](?=\d)", "-", canonical)
    values.extend([punctuation, punctuation.replace("-", " ")])
    transliterated = _identity_signature(canonical).replace("-", " ")
    if transliterated:
        values.append(transliterated)
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        clean = _display_text(value)
        normalized = normalize_catalogue_name(clean, maximum_length=500)[1]
        if clean and normalized not in seen:
            seen.add(normalized)
            result.append(clean)
    return tuple(result)


def _decompose(canonical: str) -> tuple[str, str, str]:
    first = re.split(r"[\s-]", canonical, maxsplit=1)[0]
    model_match = _MODEL_TOKEN.search(canonical)
    model = model_match.group(0) if model_match else canonical
    body_terms = (
        ("самосвал", "dump truck"),
        ("тягач", "tractor truck"),
        ("автоцистерн", "tank truck"),
        ("цистерн", "tank truck"),
        ("пожар", "fire appliance"),
        ("скор", "ambulance"),
        ("санитар", "ambulance"),
        ("фургон", "van"),
        ("пикап", "pickup"),
        ("pick-up", "pickup"),
        ("бортов", "flatbed truck"),
        ("автобус", "bus"),
        ("троллейбус", "trolleybus"),
        ("универсал", "station wagon"),
        ("кабриолет", "convertible"),
        ("фаэтон", "phaeton"),
        ("купе", "coupe"),
    )
    normalized = canonical.casefold().replace("ё", "е")
    body_type = next(
        (label for token, label in body_terms if token in normalized), "vehicle exterior"
    )
    return first[:120], model[:80], body_type


def resolve_source_title(
    *,
    source_key: str | None,
    name: str,
    prototype_model: str | None = None,
    source_record_key: str | None = None,
) -> PrototypeResolution:
    """Resolve only an explicit vehicle identity retained by a supported source."""

    parser = f"source-title-v1:{source_key or 'missing'}"
    if source_key not in SUPPORTED_SOURCE_KEYS:
        return PrototypeResolution(
            prototype_key=None,
            canonical_name=None,
            identity_confidence=None,
            granularity=None,
            aliases=(),
            production_period=None,
            manufacturer=None,
            model=None,
            body_type=None,
            unresolved_reason="unsupported_source_family",
            parser=parser,
        )
    release_identity = _VERIFIED_SOURCE_RELEASE_IDENTITIES.get(
        (source_key, source_record_key or "")
    )
    if release_identity is not None:
        original = _display_text(" ".join(filter(None, [name, prototype_model])))
        manufacturer, model, body_type = _decompose(release_identity)
        return PrototypeResolution(
            prototype_key=_stable_key(release_identity),
            canonical_name=release_identity,
            identity_confidence="high",
            granularity="exact_modification",
            aliases=_aliases(original, release_identity),
            production_period=None,
            manufacturer=manufacturer,
            model=model,
            body_type=body_type,
            unresolved_reason=None,
            parser=f"source-release-index-v1:{source_key}",
        )
    original = _display_text(" ".join(filter(None, [name, prototype_model])))
    canonical, period = _strip_context(original, source_key=source_key)
    if len(canonical) < 3 or not re.search(r"[A-Za-zА-Яа-яЁёŠšŽžČč]", canonical):
        reason = "source_title_lacks_prototype_detail"
    elif source_key == "nash-avtoprom.catalogue" and _LOW_INFORMATION.match(canonical):
        reason = "ambiguous_chassis_or_body_designation"
    elif source_key == "nash-avtoprom.catalogue" and not (
        _MODEL_TOKEN.search(canonical) or _NAMED_MAKE.search(canonical)
    ):
        reason = "source_title_lacks_explicit_manufacturer_or_model"
    else:
        reason = None
    if reason is not None:
        return PrototypeResolution(
            prototype_key=None,
            canonical_name=canonical or None,
            identity_confidence=None,
            granularity=None,
            aliases=(),
            production_period=period,
            manufacturer=None,
            model=None,
            body_type=None,
            unresolved_reason=reason,
            parser=parser,
        )
    manufacturer, model, body_type = _decompose(canonical)
    return PrototypeResolution(
        prototype_key=_stable_key(canonical),
        canonical_name=canonical,
        identity_confidence="high",
        granularity="exact_modification",
        aliases=_aliases(original, canonical),
        production_period=period,
        manufacturer=manufacturer,
        model=model,
        body_type=body_type,
        unresolved_reason=None,
        parser=parser,
    )
