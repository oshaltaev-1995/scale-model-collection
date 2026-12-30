"""Synthetic public messages, ordinary hobby discussions and reports."""

import pytest

from scale_model_collection.community_text import rejection


@pytest.mark.parametrize(
    "text",
    [
        "https://example.test/volga",
        "Фото на example.test/album",
        "пример.рф",
        "WWW.Example.com",
        "https：／／пример。рф",
        "shop [.] example",
        "shop (dot) test",
        "пример точка рф",
        "t . me/collector",
        "mail@example.org",
        "[photos](//example.test/123)",
        "example%2Ecom",
        "example\u200b.test",
        "https://192.0.2.1",
    ],
)
def test_external_links_are_not_social_text(text: str) -> None:
    assert rejection(text) == "EXTERNAL_LINK_NOT_ALLOWED"


@pytest.mark.parametrize(
    "text",
    [
        "Продам нaркoтики",
        "Купить н а р к о т и к и",
        "Работа закладчиком",
        "Продам поддельные паспорта",
        "Казино, промокод",
        "Бонус за ставки на спорт",
        "Prodam narkotiki",
        "Prodam k0kain",
        "Купить н.а.р.к.о.т.и.к.и",
        "Buy illegal drugs",
        "Fake IDs for sale",
        "Order c0caine",
        "Casino registration bonus",
        "Продаю взрывчатку",
    ],
)
def test_promotion_requires_topic_and_intent(text: str) -> None:
    assert rejection(text) == "PROHIBITED_PROMOTION"


@pytest.mark.parametrize(
    "text",
    [
        "Масштаб 1:43, цена 34.99. Есть доставка.",
        "Поменяю модель ГАЗ-24. Ищу новую ось.",
        "Заменю соль на диораме и траву у здания казино.",
        "Как пожаловаться на рекламу наркотиков и казино?",
        "Не покупайте наркотики!",
        "Полиция предупредила о продаже наркотиков",
        "Я собираю марки по теме борьбы с наркотиками.",
        "Bookmarked /catalogue/items/123. See paint_chart.xlsx and GAZ.jpg.",
        "The casino sign needs new decals.",
        "Продам макет здания казино для диорамы.",
        "Nice. Me too.",
        "Thanks @mention-third. My new project is ready.",
        "Report anyone selling fake documents.",
        "Never buy illegal drugs.",
        "Куплю сборную модель, артикул А.12, год 1975.",
        "1.5 mm. Wheel base approx. 4 cm.",
        "Volga with police markings — no explosives.",
    ],
)
def test_model_language_and_safety_reports_are_allowed(text: str) -> None:
    assert rejection(text) is None
