"""Deterministic local rules for text communicated to another collector.

Work on a normalized copy only. Reports, appeals, private notes and catalogue
records are not submissions. Typed references are checked by their own resolvers.
"""

import re
import unicodedata
from typing import Literal
from urllib.parse import unquote

type Rejection = Literal["EXTERNAL_LINK_NOT_ALLOWED", "PROHIBITED_PROMOTION"]

_DOT = re.compile(r"(?<=\w)(?:\s*(?:[\[(](?:\.|dot|точка)[\])]|[。｡․])\s*|\s+(?:dot|точка)\s+)")
_SCHEME = re.compile(
    r"(?<!\w)(?:h\s*[tx]\s*[tx]\s*p\s*s?|ftps?|tg|mailto|whatsapp|viber|discord)\s*:"
    r"|(?<!\w)www\s*\.|(?<!\w)//[\w-]+\."
)
# Avoid decimal scales and photo/document file names. Recognize national
# domains, internationalized names and other bare host names in plain text.
_HOST = re.compile(
    r"(?<![\w-])[\w-]{1,63}\.(?!jpg\b|jpeg\b|png\b|webp\b|gif\b|heic\b|heif\b|"
    r"pdf\b|docx?\b|xlsx?\b|txt\b|zip\b|csv\b|svg\b)"
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59}|рф|рус|онлайн|сайт|москва|бел|укр|中国|公司)\b"
    r"|(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)"
)
_SPACED_HOST = re.compile(
    r"(?<![\w-])t\s*\.\s*me\b"
    r"|(?<![\w-])[\w-]{1,63}\s*\.\s*(?:ru|рф|su|com|net|org|io|biz|xyz|"
    r"info|cc|top|test|example|invalid)\b"
    r"|(?<![\w-])[\w-]{1,63}\s+\.\s*(?:me|shop|online|club|site|link)\b"
)
_LATIN = str.maketrans("асеорхукіт", "aceopxykit")
_RUSSIAN = str.maketrans("aceopxykit", "асеорхукит")
_LEET = str.maketrans({"0": "о", "3": "з", "4": "ч", "6": "б"})
# A product / activity alone is not a promotion. Require a nearby commercial
# action or recruitment and preserve ordinary reports, warnings and negations.
_SUBJECT = re.compile(
    r"наркот\w*|наркошоп\w*|кокаин\w*|героин(?:ом|у)?|мефедрон\w*|"
    r"амфетамин\w*|метамфетамин\w*|марихуан\w*|гашиш\w*|спайс\w*|кладмен\w*|закладчик\w*|"
    r"взрывчатк\w*|тротил\w*|букмекер\w*|"
    r"cocaine|heroin|methamphetamine|amphetamine[s]?|mephedrone|marijuana|cannabis|"
    r"hashish|mdma|fentanyl|lsd|explosives?|bookmakers?|"
    r"narkotik\w*|kokain\w*|mefedron\w*|geroin|marixuan\w*|marihuan\w*|"
    r"zakladchik\w*|kladmen\w*"
)
_CASINO = re.compile(r"казино|casinos?|kazino")
_GAMBLING = re.compile(
    r"промокод\w*|бонус\w*|играй\w*|депозит\w*|регистрируй\w*|"
    r"promo|bonus|deposit|register|join|play"
)
_ACTION = re.compile(
    r"куп(?:ить|лю|и|ите)|прода(?:ю|ем|м|жа|жи|ть)|заказ\w*|закаж\w*|"
    r"достав\w*|прайс\w*|скидк\w*|оптом|розниц\w*|наличии|цена|цены|"
    r"пиш(?:и|ите)|телеграм\w*|личк\w*|работ\w*|нанима\w*|ищ(?:у|ем)|требу\w*|"
    r"заработ\w*|ваканси\w*|"
    r"buy|order|sell(?:ing)?|sale|delivery|deliver|shipping|wholesale|discounts?|prices?|"
    r"dm|contact|telegram|hiring|recruiting|jobs?|earn|"
    r"kupit|kupi|kuplyu|prodam|prodayu|dostavk\w*|rabot\w*|pishi\w*|zakaz\w*|trebu\w*"
)
_WARNING = re.compile(
    r"не|нет|против|нельзя|опасн\w*|пожалова\w*|жалоб\w*|запре\w*|осторожно|мошенни\w*|"
    r"предупрежд\w*|борьб\w*|пресек\w*|сообщил\w*|заблокир\w*|"
    r"no|not|don|never|avoid|danger\w*|beware|scam\w*|report\w*|warning|banned|stop|against"
)
_MULTIWORD = re.compile(
    r"\b(?:поддельн\w* (?:паспорт\w*|прав\w*|документ\w*)|"
    r"(?:fake|forged) (?:passports?|documents?|ids?)|illegal drugs|нарко магазин|"
    r"ставки на спорт|sports betting)\b"
)
_TERMS = re.compile(rf"{_MULTIWORD.pattern}|[^\W_]+")
_SPELLED = re.compile(r"(?<!\w)(?:[^\W_][\s._*-]+){2,}[^\W_](?!\w)")


def _promotion(value: str) -> bool:
    words = _TERMS.findall(value)
    for index, word in enumerate(words):
        casino = _CASINO.fullmatch(word)
        if not casino and not (_SUBJECT.fullmatch(word) or _MULTIWORD.fullmatch(word)):
            continue
        nearby = words[max(0, index - 6) : index + 7]
        if any(map(_WARNING.fullmatch, nearby)):
            continue
        # A scale casino building or decal can be offered for sale.
        if any(map(_GAMBLING.fullmatch, nearby)) or (
            not casino and any(map(_ACTION.fullmatch, nearby))
        ):
            return True
    return False


def rejection(value: str) -> Rejection | None:
    normalized = unicodedata.normalize("NFKC", unquote(value)).casefold().replace("ё", "е")
    normalized = "".join(c for c in normalized if unicodedata.category(c) not in {"Cf", "Mn"})
    address = _DOT.sub(".", normalized)
    for candidate in (address, address.translate(_LATIN)):
        if _SCHEME.search(candidate) or _HOST.search(candidate) or _SPACED_HOST.search(candidate):
            return "EXTERNAL_LINK_NOT_ALLOWED"
    text = _SPELLED.sub(lambda m: "".join(c for c in m[0] if c.isalnum()), normalized)
    for candidate in (
        text,
        text.translate(_RUSSIAN).translate(_LEET),
        text.translate(_LATIN).replace("0", "o").replace("3", "e"),
    ):
        for clause in re.split(r"[.!?;\n]+", candidate):
            if _promotion(clause):
                return "PROHIBITED_PROMOTION"
    return None
