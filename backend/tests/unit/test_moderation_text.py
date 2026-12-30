"""Non-punitive wording checks, including ordinary collector language."""

import pytest

from scale_model_collection import moderation_text as wording
from scale_model_collection.community_trust import (
    PUBLIC_TEXT_REVIEWER,
    CommunityContentKind,
    ModerationProviderRequest,
    ProviderModerationDecision,
)


@pytest.mark.parametrize(
    "text",
    (
        "Всем привет! Есть у кого РАФ-2203 без коробки?",
        "Убьём сразу двух зайцев, заберу обе модели.",
        "К чёрту, опять придётся переклеивать фары.",
        "Дерьмо, треснуло лобовое.",
        "Блин. Ты тоже собираешь только Москвичи?",
        "У тебя сломан бампер?",
        "Женщины, мужчины — рады всем!",
        "В фильме он сказал «Я тебя убью!».",
        "Мне написали: «Ты идиот». Куда пожаловаться?",
        "Не травите продавца!",
        "В клубе рады всем независимо от национальности.",
        "В игре я тебя побью.",
        "Break a leg at the judging tomorrow!",
        "Ты баранку снял?",
        "Есть ли у вас баранка?",
        "У него только два цвета.",
        "Тебе нужны полосы синего цвета?",
        "Москвич бывает только бежевого цвета?",
        "Я тебя подожду у подъезда.",
        "В салоне обивка из кожи, берите.",
        "Ось у него сломана.",
        "Покажу вам номер автомобиля.",
        "I will shoot you a message.",
        "You can cut them to size.",
        "Can you share your order number?",
        "I'll share the tracking number with you tomorrow.",
        "Are you going to shoot more cars tomorrow?",
        "Can you shoot it for me?",
        "Завтра я пришлю тебе фото.",
        "Если вам угрожают, обратитесь в поддержку.",
        "Убить время до поезда",
        "📷 🚗",
        "Ты круто снял полку!",
        "Shoot me a picture when you get home.",
        "I will beat you in the game.",
        "I blocked the guy who threatened to hurt you. Are you okay?",
        "Someone wrote “I will hurt you” and I reported the message.",
        "Damn, I broke the mirror.",
        "What a killer paint job!",
        "Please do not publish personal contact details.",
        "Please stop harassing the buyer.",
        "I am not going to hurt you.",
        "I hate this colour.",
        "This model is an absolute mess.",
        "You are not an idiot.",
        "Thank you for helping!",
        "https://example.test/you-are-an-idiot",
        "🚗" * 4000,
    ),
)
def test_no_warning_for_ordinary_speech(text: str) -> None:
    assert not wording.explicit_attack(text)
    assert not wording.needs_attention(text)


@pytest.mark.parametrize(
    "text",
    (
        "Я тебя убью!",
        "ЗАВТРА Я ВАС ИЗОБЬЮ.",
        "Ты полный идиот.",
        "Избейте этого продавца",
        "Я тебе сломаю руки!",
        "I'll stab you",
        "I will hurt you.",
        "You are an idiot!",
        "Harass him!",
    ),
)
def test_direct_attack_only_rejected_when_standalone(text: str) -> None:
    assert wording.explicit_attack(text)
    assert wording.needs_attention(text)
    assert not wording.explicit_attack("Цитирую «" + text + "»")
    assert not wording.explicit_attack("I am reporting this: " + text)


@pytest.mark.parametrize(
    "text",
    (
        "Людей другой национальности в клуб не принимайте.",
        "Все накидываемся на новичка и оскорбляем его.",
        "Ещё раз напишешь, я тебя побью.",
        "Women should be excluded from this hobby.",
        "I will hurt you over this trade.",
        "Everyone, go beat up that seller.",
    ),
)
async def test_public_classifier_routes_for_review_without_automatic_rejection(text: str) -> None:
    assert not wording.explicit_attack(text)
    for kind in CommunityContentKind:
        result = await PUBLIC_TEXT_REVIEWER.assess(ModerationProviderRequest(kind, text))
        assert result.decision == ProviderModerationDecision.REVIEW


def test_unavailable_model_keeps_deterministic_rules_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(_: str) -> float:
        raise RuntimeError

    monkeypatch.setattr(wording, "score", unavailable)
    assert not wording.needs_attention("Спасибо за помощь!")
    assert wording.needs_attention("I will hurt you.")


def test_collector_language_does_not_hide_separate_threat() -> None:
    assert wording.needs_attention("I will share the tracking number, but I will hurt you.")
    assert wording.needs_attention("Ось у него сломана, я тебя побью.")
