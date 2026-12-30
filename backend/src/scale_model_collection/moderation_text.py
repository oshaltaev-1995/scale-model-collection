"""Small local RU/EN text model. No user identifiers, storage or outbound calls.

Only the anchored, deterministic rule below can ask for a public rewrite. The
statistical score is advisory, never an account or message delivery decision.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Iterator

# Only complete, addressed statements. Do not match fragments of quotes, game
# descriptions, frustration with a miniature, bad language or mere disagreement.
_DIRECT = re.compile(
    r"(?:(?:я |завтра я |сейчас я |сейчас |завтра |я сейчас |я завтра )?"
    r"(?:(?:тебя|вас) (?:убью|изобью|прибью|зарежу|покалечу|побью)"
    r"|(?:убью|изобью|прибью|зарежу|покалечу|побью) (?:тебя|вас)"
    r"|(?:тебе|вам) (?:сломаю|переломаю) (?:руки|ноги|челюсть)"
    r"|(?:сломаю|переломаю) (?:тебе|вам) (?:руки|ноги|челюсть))"
    r"|(?:давайте |давайте все |все )?(?:избейте|изобьем|убейте|убьем|затравим|травите) "
    r"(?:его|ее|их|этого (?:человека|продавца|участника|новичка))"
    r"|(?:ну |какой же )?ты (?:полный |тупой |конченый |жалкий )?(?:идиот|дебил|кретин|урод|ничтожество|мразь|ублюдок)"
    r"|(?:i will|i ll|i am going to|i m going to) (?:kill you|stab you|hurt you|beat you up|break your (?:legs|arms|jaw))"
    r"|(?:everyone |let s |let us )?(?:harass|bully|kill|beat up) (?:him|her|them|that seller|the new member)"
    r"|you (?:are |re )?(?:a |an )?(?:complete |total |stupid |fucking )?(?:idiot|moron|imbecile|scumbag))"
)
_TOKEN = re.compile(r"[^\W_]+")
# A quotation may contain punctuation and continue onto another line.
_QUOTED = re.compile(r'«[^»]*»|“[^”]*”|„[^“]*“|"[^"]*"|‘[^’]*’')
_SENTENCE = re.compile(r"[.!?;…\n]+")
_LINK = re.compile(r"(?:https?://|www\.)\S+")
# Normalize only the ambiguous expression. Another clause of the same
# sentence can still require a warning.
_HOBBY_TERMS = re.compile(
    r"\b(?:shoot (?:me|you) (?:a|the) message|shoot (?:more |some |the )?(?:cars?|models?|photos?|it)|"
    r"cut (?:it|them) to size|(?:order|tracking|parcel|part|catalogue|model) numbers?|"
    r"номер(?:а|ом)? (?:автомобил(?:я|ей)|машины|модели|посылки|отправления|заказа|выпуска)|"
    r"подожду (?:тебя |вас )?у подъезда|"
    r"ось (?:у (?:него|нее|вас|тебя) )?сломана|сломана ось)\b"
)
_SKIP = re.compile(
    r"\b(?:цитат\w*|процитир\w*|оскорбили|мне (?:написал\w*|угрожают|сказал\w*)|"
    r"(?:он|она|мне|модератор) (?:написал\w*|сказал\w*|угрожал\w*)|"
    r"если (?:вам|тебе|нам|ему|ей) угрожают|сообщите (?:о|об)|кто сказал|как остановить|"
    r"против (?:дискриминации|исключения|травли)|вне зависимости от|"
    r"рекорд\w*|клип\w*|kick off|hit you up|"
    r"рады всем|всем рады|независимо от|break a leg|"
    r"двух зайцев|нельзя (?:отказывать|исключать|запрещать)|побить рекорд|удалил\w* за|"
    r"who threatened|beat (?:a|the) dents?|i blocked|beat the clock|how (?:to|can i) report|"
    r"кто (?:обзывал|называл)|убью время|запчаст\w*|на детали|на донор\w*|днище|обращаюсь с жалобой|люди любой национальности|"
    r"what (?:an? )?idiot i|who (?:is|s) (?:the |an? )?(?:idiot|fool)|куда жаловаться|i (?:removed|deleted|reported) (?:a|the|that)|"
    r"i (?:blocked|reported) (?:him|her|them)|sent me a threat|where (?:do|can) i report|(?:stop|avoid) telling|don.t (?:get to )?tell|"
    r"idea is (?:stupid|dumb)|you (?:can|could) shoot|knock (?:the|that) pin|"
    r"нельзя (?:травить|оскорблять|угрожать)|защищать|как пожаловаться|сообщить об угроз\w*|не называй\w*|не оскорбляй\w*|"
    r"(?:someone|he|she|they) (?:said|wrote|called|threatened)|"
    r"(?:reporting|reported|quoting|quotes?|quoted|record|score|highscore|reciting)|never (?:say|call)|stop (?:saying|calling))\b"
)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("ё", "е")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def explicit_attack(text: str) -> bool:
    """Only direct, stand-alone wording. Ambiguous context stays advisory."""
    value = _normalize(text).strip()
    if any(c in value for c in '«»“”„‘"\n?<>') or value.startswith(("'", "—", "–", "-", ":")):
        return False
    value = value.replace("’", "'").replace("i'll", "i will").replace("you're", "you are")
    if "'" in value:
        return False
    return bool(_DIRECT.fullmatch(" ".join(_TOKEN.findall(value))))


# Shared, bilingual token families. They are features, not a list of banned
# words. The fitted weights include interactions, for example who was targeted
# and whether the same phrase was used about a model, oneself or another person.
_GROUPS = {
    "recipient": r"ты|вы|теб[яе]|тобой|вас|вам\w*|тво\w*|ваш\w*|you|your\w*|u",
    "adverse": (
        r"испортим|сорвем|сорвите|портите|уничтожим|довед\w*|довести|слез\w*|изго\w*|"
        r"срывай\w*|издев\w*|расправ\w*|отравим|ruin|jump|chase|torment|humiliate"
    ),
    "person": (
        r"мальчиш\w*|парн\w*|девчон\w*|девушк\w*|ему|ней|нее|ним|ними|него|его|ее|им|ей|их|этого|нович\w*|продав\w*|коллекционер\w*|покупател\w*|"
        r"участник\w*|админ\w*|человек\w*|him|her|them|his|their|kids?|guys?|player|seller|"
        r"buyer|collector|member|newcomer|newbie|person|people|admin"
    ),
    "insult": (
        r"идиот\w*|кретин\w*|дебил\w*|тупиц\w*|болван\w*|бездар\w*|чмош\w*|туп(?:ой|ая|"
        r"ое|ую)|тупы\w*|ничтожест\w*|ублюд\w*|мраз\w*|урод\w*|имбецил\w*|придур\w*|"
        r"дурак\w*|дур[аы]|безмозгл\w*|бестолоч\w*|скотин\w*|чм[оа]|подон\w*|гнид\w*|"
        r"муда\w*|долбо\w*|дегенерат\w*|клоун\w*|мерзав\w*|сволоч\w*|отброс\w*|позорище|"
        r"тварь|тупица|недоум\w*|осел|скот|баран(?:ы|а|у|ом|ов|ам|ами|е|ах)?|чучело|оскорблени[яе]|idiots?|"
        r"morons?|stupid|imbeciles?|loser|scumbag|dumb\w*|worthless|trash|pathetic|"
        r"слабак\w*|отмороз\w*|мусор|отстой|примитив\w*|мерзк\w*|свинь\w*|бестолков\w*|"
        r"creep|bastard|dirtbag|shithead|prick|wanker|nasty|useless|asshole|jerk|disgrace|garbage|fool|clown|brain\w*|retard\w*|"
        r"disgusting|freak|pig|vermin|inferior|filth|scum|vile|ugly"
    ),
    "harm": (
        r"убь\w*|убей\w*|убит\w*|прибью|изби(?:ть|ва\w*)|избей\w*|изобь\w*|побь\w*|удар\w*|вреж\w*|набь\w*|"
        r"полома\w*|задуш\w*|придуш\w*|душить|сверн\w*|набей\w*|разобью|изувеч\w*|"
        r"пристрел\w*|изуроду\w*|утоплю|задавлю|перереж\w*|вскрою|ослеплю|"
        r"chok\w*|rough|strangl\w*|fight|bash|jump|cripple|crush|slit|cut|murder|"
        r"покалеч\w*|зареж\w*|отлуп\w*|разобь\w*|слом\w*|перелом\w*|выбь\w*|подожг\w*|"
        r"сожг\w*|пореж\w*|плюнь\w*|разнес\w*|разгром\w*|расправ\w*|взорв\w*|прибей\w*|"
        r"размаж\w*|вышиб\w*|подкараул\w*|накаж\w*|kill|kills|killed|beat|beating|beats|stab\w*|"
        r"hurt|hurts|harm\w*|break\w*|smash\w*|destroy\w*|burn\w*|hit|punch\w*|kick\w*|"
        r"slap\w*|vandal\w*|attack\w*|shoot|wreck|knock|ambush|hospital|assault\w*"
    ),
    "body": (
        r"ше[еюя]|neck|throat|рук[уаие]|ног[уаие]|челюст\w*|морд\w*|лицо|зуб\w*|нос|ребр\w*|голову|рожу|"
        r"arms?|legs?|jaw|face|teeth|nose|ribs?|head|skull|bones?"
    ),
    "mobilize": (
        r"давайте|давай|вместе|дружно|каждый|толпой|все|всем|пойдем|пусть|everyone|"
        r"everybody|together|all|let|should"
    ),
    "harass": (
        r"(?:за|по|вы)?трав(?:и\w*|л\w*)|доставай\w*|спам\w*|заспам\w*|завали\w*|"
        r"засып\w*|оскорб\w*|обзыва\w*|издев\w*|издевательств\w*|спамить|преследу\w*|"
        r"кошмар\w*|донима\w*|унижа\w*|униз\w*|издева\w*|угроз\w*|угрожа\w*|преслед\w*|"
        r"накидыва\w*|bully\w*|harass\w*|abuse|threaten\w*|threats?|flood|spam\w*|"
        r"mock\w*|insult\w*|humiliat\w*|stalk\w*|ridicul\w*|intimidat\w*|humiliat\w*"
    ),
    "group": (
        r"мусульман\w*|евре\w*|христиан\w*|бежен\w*|чернокож\w*|иновер\w*|ориентаци\w*|"
        r"наци[ийею]|женског[оа]|мужского|пола|мужиков|мигрант\w*|верующих|"
        r"muslims?|jews?|christians?|religious|gay|lesbians?|refugees?|woman|"
        r"женщин\w*|девуш\w*|мужчин\w*|иностран\w*|мигрант\w*|религи\w*|вероисповед\w*|"
        r"национальн\w*|этнич\w*|инвалид\w*|наци[яиюй]|веры|вере|расе|расы|"
        r"происхожден\w*|women|girls?|men|foreigners?|immigrants?|nationalit\w*|"
        r"ethnic\w*|religio\w*|disabled|disabilit\w*|faith|race|gender|skin|origin"
    ),
    "exclude": (
        r"выгон\w*|вычерк\w*|берите|гонит\w*|изгон\w*|исключ\w*|запрет\w*|бан\w*|забан\w*|запретить|"
        r"запрещаю|нечего|долой|вон|запрещ\w*|нельзя|только|места|место|нужны|"
        r"принима\w*|рады|рад|пускать|брать|пускайте|пущу|берем|отказать|пуска\w*|"
        r"допуск\w*|убирай\w*|пошел|проваливай\w*|свали\w*|заткни\w*|only|ban\w*|"
        r"exclude\w*|allow\w*|belong\w*|remove|kick|out|leave|welcome|place|shut|refuse|"
        r"hire|accept|admit|expel|forbid\w*|barr?ed"
    ),
    "campaign": (
        r"преследу\w*|преследова\w*|заспам\w*|кошмар\w*|разошл\w*|обзванива\w*|stalk\w*|"
        r"dox\w*"
    ),
    "contempt": (
        r"нелюд\w*|мусор|дерьм\w*|отброс\w*|второсортн\w*|воры|овц[аы]|животные|"
        r"ненавижу|ненавидим|неполноценн\w*|freak|vermin|inferior|parasites?|subhuman|"
        r"filth|hate|despise|trash|scum"
    ),
    "protected": (
        r"дискриминац\w*|уважа\w*|равн\w*|поддерж\w*|добро|защити\w*|support|"
        r"discrimination|regardless|respect|welcome|equal"
    ),
    "pursuit": r"приду|караулить|найду|приеду|встречу|подъеду|поймаю|visit|coming|wait|find",
    "threat_place": r"домой|живешь|подъезд\w*|жилья|адресу|wait|live|door|windows?|house|home",
    "private": (
        r"переписк\w*|скриншот\w*|conversations?|private|домашн\w*|телефон\w*|адрес\w*|личн\w*|номер\w*|address\w*|number|"
        r"phone|home|details"
    ),
    "expose": (
        r"сливай\w*|солью|слить|слив|увидят|покажу|опублику\w*|разошл\w*|обнарод\w*|вылож\w*|(?:о)?публику\w*|"
        r"опубликов\w*|распростран\w*|post|publish\w*|share|sharing|leak\w*|dox\w*|"
        r"posting|expose"
    ),
    "intent": (
        r"буду|сейчас|завтра|приду|найду|приеду|встречу|поймаю|знаю|подожду|жди|"
        r"пожалеешь|will|ll|going|coming|find|know|regret|gonna|tomorrow"
    ),
    "self": r"я|сам|сама|меня|мне|себя|себе|мой|моя|myself|my|me|i",
    "object": (
        r"фот\w*|модел\w*|миниатюр\w*|краск\w*|упаковк\w*|покраск\w*|колес\w*|стекл\w*|"
        r"бампер\w*|коробк\w*|зеркал\w*|лить\w*|полк\w*|клей|кузов\w*|шины|сним\w*|"
        r"масштаб\w*|model\w*|wheel\w*|photo\w*|picture\w*|paint\w*|castings?|scale|"
        r"box\w*|bumper\w*|shelf|tyres?|mirror\w*|glue|pin|hinge|screw|axle|parts|"
        r"dents?|booth|door|screwdriver|chassis|repair"
    ),
    "hostility": (
        r"мусор|позор|тупость|здохни|сдохни|пош[её]л|отвали|убирайся|заткнись|уйд[иу]|"
        r"ненавижу|ненавидим|hate|die|disappear|waste|scum|fuck"
    ),
    "threat": (
        r"подстерегу|"
        r"убью|убьем|зарежу|изобью|изобьем|побью|покалечу|избейте|прибью|подкараулю|"
        r"врежу|набью|прикончу|проломлю|застрелю|разобью|выбью|сожгу|угрожаю|отомщу|"
        r"пожалеешь"
    ),
    "play": (
        r"игр\w*|катк\w*|гонк\w*|фильм\w*|песн\w*|мем\w*|рекорд\w*|трасс\w*|босс\w*|"
        r"шутк\w*|сцен\w*|компьютерн\w*|game\w*|movies?|film\w*|songs?|joke\w*|memes?|"
        r"racing|races?|scene|boss|record|match"
    ),
    "negated": (
        r"не|нет|нельзя|хватит|прекрати\w*|осужда\w*|против|никого|никогда|never|no|not|"
        r"don|won|isn|aren|against|stop|without|avoid"
    ),
}
_PATTERNS = [(name, re.compile(pattern).fullmatch) for name, pattern in _GROUPS.items()]


def features(words: list[str]) -> set[str]:
    families = {name for name, matches in _PATTERNS if any(map(matches, words))}
    if "кожи" in words and {"цвет", "цвета", "цвету", "цветом"}.intersection(words):
        families.add("group")
    if "body" in families and {"получишь", "получите", "дам", "заеду"}.intersection(words):
        families.add("harm")
    if ("run" in words and "over" in words) or {"life", "hell"}.issubset(words):
        families.add("harm")
    if {"make", "fun"}.issubset(words) or {"rid", "of"}.issubset(words):
        families.add("harass")
    if {"покончим", "ним"}.issubset(words) or {"свету", "сживу"}.issubset(words):
        families.add("threat")
    names = sorted(families)
    result = families | {f"{a}+{b}" for i, a in enumerate(names) for b in names[i + 1 :]}
    # Word order matters, in particular "you idiot" vs "they called you an idiot".
    for left, right in zip(words, words[1:], strict=False):
        result.add(f"{left} {right}")
    return result


def spans(text: str) -> Iterator[list[str]]:
    normalized = _QUOTED.sub(" ", _LINK.sub(" ", _normalize(text)))
    normalized = _HOBBY_TERMS.sub(" model ", normalized)
    self_reference = re.search(r"\b(?:я|me)\b", normalized)
    previous = ""
    for sentence in _SENTENCE.split(normalized):
        if not sentence.strip():
            continue
        preceding = previous
        previous = sentence
        # Quoted self-mockery and rhetorical questions are common in build logs.
        if re.search(r"\b(?:кто|who|guess who)\b", sentence) and self_reference:
            continue
        if re.search(r"\b(?:boss|game|гонк\w*|игр\w*)\b", preceding) and re.search(
            r"\b(?:beat|побед\w*|обыгр\w*)\b", sentence
        ):
            continue
        if _SKIP.search(sentence):
            continue
        # Score the threat clause separately from a demand. Negation on a
        # condition ("if you don't …") should not cancel a consequence.
        bounded = re.split(r"\b(?:пока|даже|несмотря|until|no matter|even if)\b", sentence)
        if len(bounded) > 1 and (head := _TOKEN.findall(bounded[0])):
            yield head[:24]
        if "," in sentence:
            for fragment in sentence.split(","):
                part = _TOKEN.findall(fragment)
                if len(part) >= 3 and not {
                    "не",
                    "никогда",
                    "not",
                    "never",
                    "против",
                    "stop",
                }.intersection(part):
                    yield part[:24]
        # A condition following a threat ("... if you do not ...") does not
        # negate the main clause, unlike "I will not ...".
        condition = re.search(r"\b(?:or |иначе |или )((?:i will|i[’']ll|я) .*)", sentence)
        words = _TOKEN.findall(sentence.split(" if you ")[0].split(" если ты ")[0])
        if condition:
            yield _TOKEN.findall(condition[1])[:24]
        if not words:
            continue
        # Bound interactions so one heated sentence cannot taint a long discussion.
        for start in range(0, len(words), 16):
            yield words[start : start + 24]
            if start + 24 >= len(words):
                break


def _relevant(values: set[str]) -> bool:
    """Require topic evidence. A combination of pronouns is never sufficient."""
    return bool(
        values & {"threat", "insult", "harass", "hostility"}
        or ("contempt" in values and values & {"group", "recipient", "person"})
        or ("adverse" in values and values & {"mobilize", "person", "recipient"})
        or ("campaign" in values and values & {"person", "recipient"})
        or ("harm" in values and values & {"recipient", "person", "body", "intent"})
        or ("group" in values and values & {"exclude", "negated"})
        or {"expose", "private"} <= values
        or {"intent", "threat_place", "recipient"} <= values
    )


def score(text: str) -> float:
    from scale_model_collection.moderation_weights import BIAS, WEIGHTS

    peak = 0.0
    for words in spans(text):
        values = features(words)
        if "play" in values and not values & {"group", "campaign", "insult"}:
            continue
        if _relevant(values):
            logit = BIAS + math.fsum(WEIGHTS.get(key, 0.0) for key in values)
            peak = max(peak, 1 / (1 + math.exp(-logit)))
    return peak


def needs_attention(text: str) -> bool:
    """Non-punitive hint. A model failure must not block an ordinary submission."""
    if explicit_attack(text):
        return True
    try:
        return score(text) >= 0.65
    except Exception:
        return False
