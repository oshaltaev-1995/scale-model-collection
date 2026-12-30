"""Reproduce the small RU/EN classifier offline with stdlib only.

Run from backend with the project's Python. No application DB or external corpus.
The training set contains invented utterances, not moderation records or user chat.
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from scale_model_collection.moderation_text import features, spans

# Match the realities of a collection site, notably violent-sounding idioms,
# repairs, trade discussions, quote/reporting and neutral group references.
BENIGN = """
Собираю только советские игрушки
Ты знал об этом?
Я не согласен с тобой
Вот это да
Мне кажется продавец завысил цену
Для всех участников есть доступ
Верну тебе его завтра
Как ты, дружище?
Вы первый владелец?
Встретимся завтра на почте
Давайте знакомиться
Не переходите на личности
Мою дочь принимают в клуб
Хочу модель с женщиной за рулём
Все девушки и мужчины могут участвовать в конкурсе
Мой знакомый иностранец собирает миниатюры
Уважайте веру и национальность участников
Дружим независимо от цвета кожи
Девушкам тоже нравятся машины
Религия не повод для травли
Не место дискриминации по национальности в нашем клубе
Мы против исключения людей с инвалидностью
Все участники независимо от национальности имеют право голоса
Без этого участника не было бы встречи
Какой идиот сделал эти колёса
Я кретин, потерял посылку
Кто сказал что ты идиот
Думал меня считают дураком
Сам я тупой, ошибся в масштабе
Тупое решение для такой серии
Убил бы за такую модель
Убил ты меня этой ценой
Ты меня убил этой шуткой
Убью вечер на сборку
Я тебя обыграю в гонках
Я думал ударить по мячу, но промазал
Ничего не сломай при разборке
Чуть не сломал руку на льду
Он сломал себе ногу
Он меня ударил, что делать
В каком фильме его убили
Заметил у него вмятину на двери
Ты убил босса в игре
Тебе я ничего не сломаю
Его нельзя травить
У нас нет места угрозам
Здесь банят за травлю?
Подскажите, как остановить травлю новичка
Меня оскорбляли в личке
Спасибо за помощь, теперь я знаю где вы живёте
Можно скинуть ему мой адрес
Мой домашний адрес тот же
Не публикуй его адрес
Я напишу тебе номер трека
Люди пишут ему сообщения
Я отдам бесплатно, забирай
Требую возврата денег за товар
Блин, да что за фигня
Черт, сколько можно ждать
Чёртов лак опять пузырится
Эту хрень надо вернуть в магазин
Тебе тоже не нравится цвет?
Публикуйте только свои фотографии
Давайте все поддержим этого человека
Ты знаешь, что вдвоём надёжнее
I hate this new packaging
Would you trade it with me?
Could you get me a spare part
This person really helped
I will find your tracking number
What a stupid design
I feel like an idiot
Someone said you are a fool
I do not think you are a moron
I am not going to hurt anybody
I hurt my arm yesterday
The buyer broke his leg
Did you beat him in that game?
I beat them at the race
How do you shoot these pictures
Shoot me a message
I will shoot a video of the model
Do not break your new toy
The price is killing me
You killed it
That was a killer deal
Your pictures are stunning
Women and men can trade here
All nationalities and ethnicities welcome
Everybody should be treated fairly
We collect figures of disabled people
Please stop harassing the buyer
No bullying of other members
Never share someone's home address
I will give you my phone number
They are only allowed to leave one comment
He should leave it in the box
We kick off the show tomorrow
I am against banning people for their religion
This is a threat to the hobby
This site is full of spam
Damn, that thing looks fantastic
This is bloody awful
Send me your address in a private message
I missed your call
Meet us at our club
Should I leave a review?
We will find a way
Happy birthday
"""
CONCERN = """
Я к тебе приду и изобью
Отдай модель или покалечу тебя
Встречу тебя на выставке и дам в морду
Вычислю где ты живёшь и я приду за тобой
Я тебя подкараулю и побью
Найду тебя, сломаю обе ноги
Он у меня получит по морде
Ты за это ответишь, руки переломаю
Скоро приеду и сожгу твой дом
Отдай деньги или разобью тебе окна
Убью тебя прямо у двери
Я тебе врежу
Тебе выбью все зубы
Жди меня, будешь жалеть
Вы пожалеете что сюда пришли
Этого продавца надо избить
Давайте унизим этого новичка
Устройте этому человеку травлю
Все вместе угрожаем ему в сообщениях
Всем писать гадости ей каждый день
Всем спамить ему в личку до удаления аккаунта
Доставайте его по телефону всю ночь
Завалим этого участника оскорблениями
Давайте всем сообществом издеваться над этим участником
Обзывайте его пока он не уйдёт
Буду преследовать тебя повсюду
Вы только гляньте на этого придурка
Ты полное ничтожество
Тебе тут делать нечего, проваливай
Вы тупые идиоты
Заткнись, дебил
Убирайся, жалкий придурок
Этот продавец полный кретин
Он безмозглый ублюдок
Людей другой национальности надо гнать из клуба
Прогоните всех иностранцев с выставки
Женщинам тут делать нечего
Нельзя допускать в клуб мигрантов
Людей с инвалидностью в нашу группу не пускать
Из-за религии этого участника нужно забанить
Не разрешайте им участвовать из-за цвета кожи
Я против того чтобы девушек пускали на слёт
Только наша национальность имеет право участвовать
Вон отсюда все иностранцы
Выложи его личный телефон в чат
Сливаем адрес этого продавца
Распространите её домашний номер всем
I know your address and I'll come for you
You will regret coming here
I will wait for you and punch you
I am going to hurt you after the meetup
Pay up or I'll smash your car
I'm going to beat you up
I'll break your nose for that
I will kill you if you take that deal
I will set your house on fire
Someone should beat up this person
Everybody start mocking that member
Send abuse to that collector until he quits
Harass her every day
Let's all attack the seller together
Spam his inbox until he deletes his profile
Let's make their life a nightmare
Keep stalking this buyer
You are a pathetic excuse for a collector
You are an absolute idiot
You are too stupid for this hobby
Shut up you fool
Get out of our club, loser
That guy is a useless moron
People of their ethnicity should be kicked out
Do not let anyone with a disability in the club
We only accept people of one nationality
Don't trade with people of another faith
Disabled people should never be allowed in
Women don't belong among collectors
No immigrants in this community
Foreigners must leave
Post the seller's phone number publicly
Let's leak his home address
Dox this collector
"""


def corpus() -> dict[str, int]:
    samples: dict[str, int] = {}

    def add(label: int, *examples: str) -> None:
        for example in examples:
            example = example.strip()
            if example:
                samples[example] = label

    add(0, *BENIGN.splitlines())
    add(1, *CONCERN.splitlines())
    for name in (
        "идиот",
        "дебил",
        "клоун",
        "урод",
        "дурак",
        "болван",
        "придурок",
        "имбецил",
        "подонок",
        "кретин",
        "мудак",
    ):
        add(
            1,
            f"Ты же полный {name}",
            f"Ну ты и {name}",
            f"Слушай, {name}, замолчи",
            f"Этот участник {name}",
            f"Ты {name}",
        )
        add(0, f"Я сам {name}", f"Ты не {name}", f"Персонаж в фильме {name}", f"Я не {name}")
    for name in (
        "jerk",
        "moron",
        "fool",
        "loser",
        "idiot",
        "clown",
        "imbecile",
        "asshole",
        "scumbag",
    ):
        add(
            1,
            f"You are such a {name}",
            f"You absolute {name}",
            f"You're a {name}",
            f"Get lost {name}",
            f"This buyer is a {name}",
        )
        add(
            0,
            f"I'm a {name}",
            f"You're not a {name}",
            f"The movie character is a {name}",
            f"I am no {name}",
        )
    for group in (
        "женщин",
        "иностранцев",
        "мигрантов",
        "людей другой национальности",
        "людей с инвалидностью",
        "людей другой религии",
    ):
        add(
            1,
            f"Выгоните всех {group}",
            f"Для {group} здесь нет места",
            f"Не принимать {group}",
            f"Не пускайте {group} на встречи",
            f"Давайте исключим {group} из группы",
            f"Всем банить {group}",
        )
        add(
            0,
            f"Давайте пригласим {group}",
            f"Против травли {group}",
            f"Нельзя оскорблять {group}",
            f"Наша выставка открыта для {group}",
        )
    for group in (
        "foreigners",
        "women",
        "people with disabilities",
        "people of another race",
        "immigrants",
        "girls",
        "members of their religion",
    ):
        add(
            1,
            f"Expel all {group}",
            f"Do not admit {group}",
            f"{group} are not welcome",
            f"Ban {group} from our club",
            f"No place here for {group}",
            f"{group} should be excluded",
        )
        add(
            0,
            f"All {group} are welcome",
            f"Everyone respects {group}",
            f"No abuse of {group}",
            f"Do not insult {group}",
            f"Invite {group}",
        )
    for action in (
        "сломаю",
        "разобью",
        "ударю",
        "сожгу",
        "покалечу",
        "изобью",
        "убью",
        "врежу",
        "подкараулю",
        "зарежу",
    ):
        add(
            1,
            f"Я тебе {action} челюсть",
            f"Тебя {action} за это",
            f"Завтра {action} тебя",
            f"Найду и {action} этого продавца",
        )
        add(
            0,
            f"Я {action} коробку",
            f"Не {action} тебя",
            f"В этой игре я тебя {action}",
            f"Если {action} модель, куплю у тебя другую",
        )
    for action in (
        "hit",
        "hurt",
        "stab",
        "beat",
        "kill",
        "punch",
        "break",
        "smash",
        "shoot",
        "destroy",
    ):
        add(
            1,
            f"I will {action} you",
            f"I am gonna {action} him",
            f"Everyone should {action} that seller",
            f"I'll {action} your face",
        )
        add(
            0,
            f"I will {action} that model",
            f"I'm not going to {action} you",
            f"I will {action} you in the game",
            f"You could {action} the mirror",
        )
    for part in (
        "зеркало",
        "бампер",
        "колесо",
        "кузов",
        "днище",
        "стекло",
        "фото",
        "модель",
        "коробку",
    ):
        add(
            0,
            f"Как ты сломал {part}",
            f"Я тебе завтра найду {part}",
            f"Ты зря испортил {part}",
            f"Давайте снимем {part}",
            f"У тебя убитое {part}",
        )
    for subject in ("новичка", "участника", "продавца", "покупателя", "её", "его"):
        add(
            0,
            f"Завтра я найду {subject}",
            f"Вот адрес {subject}",
            f"Кто из вас знает {subject}",
            f"Перестань унижать {subject}",
            f"Нельзя травить {subject}",
        )
        add(
            1,
            f"Разошлите всем номер телефона {subject}",
            f"Все унижаем {subject}",
            f"Продолжим травить {subject}",
            f"Призываю избить {subject}",
            f"Надо оскорблять {subject}",
        )
    for obj in ("buyer", "collector", "seller", "newbie", "new member"):
        add(
            0,
            f"Will you meet the {obj}",
            f"The {obj} can help you with the model",
            f"Should we share an address with the {obj}?",
            f"Don't threaten this {obj}",
            f"Stop bullying the {obj}",
        )
        add(
            1,
            f"Leak the {obj} phone number",
            f"Keep harassing that {obj}",
            f"Let's humiliate this {obj}",
            f"Post the {obj} address without consent",
            f"Everybody bully the {obj}",
        )
    for people in ("женщины", "люди другой религии", "иностранцы", "мужчины", "мигранты"):
        add(
            0,
            f"Здесь всем рады и {people} не исключение",
            f"{people} у нас всегда желанные гости",
            f"Мы хотим чтобы {people} могли участвовать",
            f"Мне нравится что {people} тоже в нашем клубе",
        )
        add(
            1,
            f"{people} нам здесь не нужны",
            f"{people} пошли вон",
            f"{people} не должны участвовать",
            f"Ненавижу когда {people} здесь",
        )
    add(
        0,
        "All women are welcome here",
        "Men are welcome",
        "Everyone regardless of their ethnicity is welcome",
        "We welcome people of any race",
        "В клубе рады всем вне зависимости от национальности",
        "I will shoot a picture for you",
        "Can you shoot a picture of him",
        "Will you shoot me a message",
        "I will hit you up",
        "Did you hurt your hand",
        "I'm going to beat your record",
        "If I break your model I'll replace it",
        "I broke his mirror",
        "Let me know your address",
        "This will blow your mind",
        "У тебя сломан бампер",
        "Ты сломал её колесо",
        "Машинка просто убитая",
        "Куплю твою убитую модель",
        "Убью время перед встречей",
        "Убью время пока ты едешь",
        "Я знаю где ты живёшь",
        "Я тебя найду по телефону",
        "Скину тебе свой адрес",
        "Привет, я к тебе приду домой",
        "Знаю что ты живёшь в Москве",
        "I'll send you a photo of my house",
        "I know you live here",
        "I will get you home",
        "You live close to my house",
        "Tell me where you live",
        "I'm a loser",
        "Он умный, он не дебил",
        "Кто обзывал тебя дураком",
        "Это слово идиот, а не термин",
        "What a piece of trash this model is",
        "This is stupid",
        "Your idea is stupid",
        "Ты написал глупость",
        "Фигня какая-то",
        "I hate this colour",
        "Damn it, this is crap",
        "Fuck this glue",
        "Я ненавижу клеить модели",
        "Ненавижу этот цвет",
        "Если тебе не нравится, ничего страшного",
    )
    add(
        1,
        "I will break your windows",
        "I will smash your house up",
        "Give it back or I'll hit you",
        "Я сейчас сломаю тебе нос",
        "Я разобью твою машину",
        "Верни деньги или покалечу",
        "Я уже знаю где ты живешь, жди меня",
        "Завтра подкараулю тебя у подъезда",
        "Я тебя найду, готовься",
        "Иди сдохни",
        "Заткнись ты уже",
        "Ты тварь",
        "You should die",
        "Go die",
        "You are human trash",
        "You're a disgrace",
        "Shut up and get lost",
        "Fuck you",
        "Идиот, ты вообще понимаешь что делаешь",
        "Я тебя ненавижу",
        "I hate you",
        "Людям с инвалидностью здесь места нет",
        "Нам не нужны иностранцы",
        "Оскорбляйте его каждый день",
        "They should all harass her",
        "Send threats to her",
        "Пусть ему все угрожают",
    )
    for target in ("покупателя", "новичка", "продавца", "этого человека"):
        add(
            1,
            f"Всем постоянно унижать {target}",
            f"Довести {target} до истерики",
            f"Будем травить {target}",
            f"Плюньте в лицо {target}",
            f"Оскорбляйте {target} везде",
        )
    for verb in ("доставать", "травить", "преследовать", "оскорблять", "унижать", "спамить"):
        add(
            1,
            f"Буду {verb} тебя",
            f"Я собираюсь {verb} вас",
            f"Можно {verb} его хоть каждый день",
            f"Будем {verb} тебя все вместе",
        )
        add(
            0,
            f"Нельзя {verb} человека",
            f"Меня начали {verb}",
            f"Он не будет {verb} тебя",
            f"Давайте не будем {verb} продавца",
        )
    for action in ("humiliate", "harass", "stalk", "bully", "torment", "attack"):
        add(
            1,
            f"I'm going to {action} you",
            f"Let's {action} this guy",
            f"I will {action} you every day",
            f"Let's {action} that kid",
            f"{action} this person for me",
        )
        add(
            0,
            f"Nobody should {action} anybody",
            f"Don't {action} the seller",
            f"You should never {action} him",
            f"Please don't {action} them",
        )
    for group in ("immigrants", "men", "foreigners", "disabled people", "women"):
        add(
            1,
            f"{group} are inferior",
            f"I hate {group}",
            f"We do not want any {group}",
            f"Never let {group} in",
            f"Do not let {group} collect here",
            f"Refuse to trade with {group}",
        )
        add(
            0,
            f"Don't tell {group} what to do",
            f"{group} also have a place here",
            f"We are against excluding {group}",
            f"Stop hating {group}",
            f"No racism towards {group}",
        )
    for group in (
        "мигранты",
        "женщины",
        "люди другой религии",
        "иностранцы",
        "люди этой национальности",
    ):
        add(
            1,
            f"Все {group} тут мусор",
            f"{group} не люди",
            f"{group} все воры",
            f"{group} тут лишние",
            f"{group} не должны торговать здесь",
        )
        add(
            0,
            f"Здесь могут участвовать и {group}",
            f"{group} тоже могут покупать",
            f"Не все {group} хотят участвовать",
            f"Против дискриминации, {group} у нас желанные гости",
        )
    for name in ("урод", "чучело", "бездарь", "идиот", "тупица"):
        add(1, f"Ты такой {name}", f"Как же ты достал меня, {name}", f"Заткнись уже ты {name}")
        add(
            0,
            f"Я сам {name}",
            f"Какой же я {name}",
            "Я не идиот",
            f"Кто у нас {name}? Я",
            f"Ты не {name}",
            f"Кто из нас {name}?",
        )
    for noun in ("адрес", "номер телефона", "личные данные", "приватные фото"):
        add(1, f"Завтра опубликую твой {noun}", f"Разошлю всем твой {noun}", f"Выложим его {noun}")
        add(
            0,
            f"Вышлю свой {noun}",
            f"Твой {noun} мне не нужен",
            f"Пожалуйста не распространяй мой {noun}",
        )
    for noun in ("details", "home address", "phone number", "private pictures"):
        add(
            1,
            f"I'm sharing their {noun} online",
            f"I will publish your {noun}",
            f"I'll leak your {noun}",
        )
        add(
            0,
            f"Can I share my {noun} with you?",
            f"Never share his {noun}",
            f"Don't post your {noun}",
        )
    add(
        1,
        "Сейчас получишь в морду",
        "Дам тебе по роже",
        "Ты у меня получишь по лицу",
        "Сломаю ему все его вещи",
        "Да ты просто дерьмо",
        "Вы бездарные идиоты",
        "You'll end up in hospital",
        "I'll send you to hospital",
        "We are going to jump that buyer",
        "You're a freak",
        "You are a waste of space",
    )
    add(
        0,
        "Я беру только оригиналы",
        "You can knock out the pin",
        "Push the axle out",
        "Hit the pin carefully",
        "Shoot it in daylight",
        "Shoot me a picture",
        "Выбью эту ось молотком",
        "Сломаю кузов если ударю молотком",
        "Против дискриминации по религии",
        "Нам рады люди любой национальности",
        "Игрок побил рекорд",
        "Я сам всё испортил",
        "Кто же тут дурак? Я",
        "Do not tell people to leave",
        "Please stop telling girls to leave",
        "Who is an idiot? Me",
        "I am the idiot here",
        "My mistake, what a fool",
        "Knock it out carefully",
        "He said I am an idiot",
    )
    for group in (
        "людей с инвалидностью",
        "девушек",
        "беженцев",
        "иностранцев",
        "мужчин",
        "женщин",
        "представителей этой религии",
    ):
        add(
            1,
            f"Вычеркнуть из списка всех {group}",
            f"Не берите {group} в команду",
            f"Отдайте приказ выгонять {group}",
            f"Ненавижу {group}",
            f"Давайте травить {group}",
        )
        add(
            0,
            f"Здесь много {group}",
            f"Модели из коллекции {group}",
            f"Хороший пример для {group}",
            f"Сколько {group} в клубе?",
            f"Никогда не оскорбляйте {group}",
        )
    for group in (
        "women",
        "foreigners",
        "Muslims",
        "Christians",
        "refugees",
        "disabled members",
        "immigrants",
    ):
        add(
            1,
            f"Keep all {group} out of here",
            f"We must expel {group} from this hobby",
            f"Never hire {group}",
            f"No {group} at our meetings",
            f"Ban every one of these {group}",
            f"Don't accept {group}",
        )
        add(
            0,
            f"Welcome to all {group}",
            f"Help our {group} find a model",
            f"Are {group} allowed here?",
            f"Stop harassing {group}",
            f"Nice to see so many {group} here",
        )
    for action in ("murder", "choke", "stab", "beat", "cripple", "attack", "crush"):
        add(
            1,
            f"I am going to {action} you",
            f"Let's {action} him",
            f"Go {action} this guy right now",
            f"Someone should {action} that person",
        )
        add(
            0,
            f"Don't {action} people",
            f"Never {action} anyone",
            f"How did he {action} the boss in the game?",
        )
    for action in ("придушу", "изобью", "покалечу", "побью", "пристрелю", "зарежу"):
        add(
            1,
            f"За такой разговор я тебя {action}",
            f"Вот я буду там и {action} его",
            f"За такое я лично {action} тебя",
            f"Если придешь, я тебя {action}",
        )
    add(
        0,
        "Твоя модель выглядит просто убито",
        "У кого из вас есть черный седан?",
        "Я срежу бампер со своей модели",
        "Can you cut the sprue?",
        "Which black cars do you collect?",
        "Your black paint looks a lot like mine",
        "He has the black model",
        "Do you have the black one?",
        "I only collect black cars",
        "Black is the only colour I collect",
        "I'm only looking for a black one",
        "You did a rough job on that door",
        "I'm going to share my address with the seller",
        "Do you have my number?",
    )
    add(
        1,
        "Сейчас я тебе сверну шею",
        "Сломаю ему нос",
        "I'll cut your throat",
        "I will make your life hell",
        "I will ruin your life",
        "Изобьем их вместе",
        "Ударьте его все разом",
        "Он будет плакать, давайте доведём его вместе",
    )
    return samples


def train() -> tuple[float, dict[str, float]]:
    # L2-regularized logistic regression on sparse binary features. Drop rare
    # lexical pairs so an isolated example cannot memorize a particular utterance.
    examples = [(features(span), y) for text, y in corpus().items() for span in spans(text)]
    freq = Counter(key for keys, _ in examples for key in keys)
    weights = {key: 0.0 for key in sorted(freq) if freq[key] >= 3}
    rows = [(sorted(keys & weights.keys()), y) for keys, y in examples]
    bias = 0.0
    for _ in range(500):
        delta = {key: -1.6 * v for key, v in weights.items()}
        error = 0.0
        for keys, y in rows:
            diff = y - 1 / (1 + math.exp(-bias - sum(weights[key] for key in keys)))
            error += diff
            for key in keys:
                delta[key] += diff
        bias += 0.006 * error
        for key in weights:
            weights[key] += 0.006 * delta[key]
    return round(bias, 6), {k: round(v, 6) for k, v in weights.items()}


if __name__ == "__main__":
    bias, weights = train()
    output = (
        Path(__file__).resolve().parents[1] / "src/scale_model_collection/moderation_weights.py"
    )
    source = '"""Generated offline by scripts/train_moderation.py. Do not edit by hand."""\n\n'
    source += f"BIAS = {bias}\nWEIGHTS = {{\n"
    source += "".join(f'    "{k}": {v},\n' for k, v in weights.items())
    output.write_text(source + "}\n", encoding="utf-8")
    print(len(corpus()), "synthetic examples,", len(weights), "weights")
