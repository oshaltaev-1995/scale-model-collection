# Catalogue Recovery: Gazelle scope and cross-series reconciliation

Дата: 2026-10-15. Статус: локальная внутренняя сверка; production и публичная выдача не
изменены.

Машинный источник истины этого прохода —
[`saratov-cross-series-reconciliation-v1.json`](../reference/catalogue/saratov-cross-series-reconciliation-v1.json).
Он построен по read-only snapshot изолированной базы `smc_visual_test`: Alembic
`20261010_0051`, 1 042 CatalogueItem и 798 approved CatalogueMedia. Сверка не запускала legacy
planner и не меняла строки базы или объекты media.

## Безопасная локальная reconciliation

Три пары уже имели один и тот же точный release-specific target, media ID и checksum. Для них
resolver теперь сохраняет существующий append-only target и не создаёт новый target только из-за
более подробной формулировки curated Saratov:

| Saratov | Другая серия | Target | Current media | Решение |
| --- | --- | --- | --- | --- |
| A21 РАФ-2907 сопровождения Олимпийского огня | «Автомобиль на службе» №33 | `…:795800f93f` | `53aec10b…`, SHA `b685597f…` | `EXACT_VISUAL_REUSE`; закрепить общий target |
| A24 ГАЗ-24-03 скорая | «Автомобиль на службе» №15 | `…:9c16a449ab` | `eb6ff116…`, SHA `6b2f357a…` | `EXACT_VISUAL_REUSE`; закрепить общий target |
| A27 РАФ-22031 скорая | «Автомобиль на службе» №61 | `…:bec770ada6` | `b03eb3ff…`, SHA `00bc1e3c…` | `EXACT_VISUAL_REUSE`; закрепить общий target |

Это изменение относится только к детерминированному resolver. Новые staged-кандидаты этих машин
остаются internal, не импортируются и не меняют выбранный approved media.

## Неправильные legacy-привязки

Read-only snapshot подтвердил, что старые materialized планы всё ещё содержат неверные shared
bindings. Новый source-release-first resolver уже разводит эти идентичности, но этот пакет не
переписывает локальную или production базу:

- A25 РАФ-2203 ГАИ и «Автомобиль на службе» №25 РАФ-22033 «Дежурная часть ГАИ» сейчас делят
  один media, хотя кузов, назначение, ливрея и оборудование различаются;
- ANS №18 ВАЗ-2101 ГАИ и Police special №5 ВАЗ-2101 Милиция используют гражданский A9;
- ANS №21 «Аэрофлот-Эскорт» использует гражданский A13 ГАЗ-24-02;
- Police special №1 ГАЗ-24 ГАИ, Police special №7 «Олимпиада-80», два такси и комендатура
  используют гражданский A14;
- Sport special №8 London–Sydney использует гражданский A2 Москвич-412;
- A3/A4 (426/427) и A5/A6 (433/434) попарно делят старые targets, несмотря на разные
  round/rectangular-headlamp исполнения.

Все перечисленные связи классифицированы как `WRONG_LEGACY_MAPPING`; автоматического rebinding нет.
A17 для ANS №18, A23 для ANS №21 и A26 для Police special №1 остаются только кандидатами до
независимой проверки конкретного выпуска. A25 нельзя использовать для ANS №25 вообще: это
`DIFFERENT_EXECUTION`.

## Связи, требующие решения владельца

Совпадение базовой машины недостаточно для factual reuse. Отдельно оставлены без rebinding:

- A18 ↔ Autolegends №26 РАФ-2203;
- A9 ↔ Autolegends №25 ВАЗ-2101;
- A13 ↔ Autolegends №71 ГАЗ-24-02;
- A14 ↔ Autolegends №9 ГАЗ-24;
- A2 ↔ Autolegends №46 Москвич-412;
- новые A1, A7, A10, A12, ВАЗ-2108 и ВАЗ-2109 ↔ одноимённые журнальные выпуски.

Для каждой пары надо подтвердить именно исполнение масштабной модели: цвет/отделку, переднюю
маску, колёса, маркировку и служебное оборудование. Краткий визуальный лист, включая RAF GAI:
[`cross-series-reuse-review-v1.jpg`](../artifacts/catalogue-recovery-cross-series/cross-series-reuse-review-v1.jpg).

## Отложенный Gazelle scope

Историческая страница [AVBar Gazelle](http://www.avbar.strana.de/agatgazel.htm) рассмотрена только
как research evidence. Дата `2006-02` записана как предоставленная владельцем; позиции 155–168 не
признаны заводскими артикулами. Позиция 168 — общая фотография, а 156/162 и 157/164 выглядят как
повторные presentation positions. Поэтому source не расширяет утверждённый baseline из 52 записей.

Сохранены пять существующих записей: ГАЗ-32213, ГАЗ-32214 «Скорая», ГАЗ-2705 фургон,
ГАЗ-3302 «Комби» и ДИСА-2952-01 «Бастион». Возможные соответствия:

- 157/164 «Micro Bus» ↔ ГАЗ-32213 — возможный existing match, точное исполнение неизвестно;
- 160 «Ambulance» ↔ ГАЗ-32214 — возможный existing match, маркировка не доказана;
- 156/162 cash-in-transit ↔ ДИСА «Бастион» — недостаточно данных о кузове;
- 163 GIBDD checking и 167 MCHS — вероятные service variants на базе фургона;
- fire, prosecutor, taxi, tax police и Victory Day — прежде всего кандидаты в
  `CatalogueVariant`, пока уникальная release identity не доказана;
- перевод позиции 159 (`Blast of Technology`) неоднозначен и требует русского первоисточника.

Обозначение `ГАЗ-3302 «ГАЗель» Комби` отдельно помечено как questionable: сочетание model code и
типа кузова нельзя тихо исправлять без более сильного release-level источника.

## Public readiness

`complete-reviewed-series-v1` не изменён и по-прежнему fail-closed. Branded placeholder —
безопасный публичный fallback, но не «verified media». Текущая функция вообще не содержит registry
проверенных cohort и возвращает `false` для всех series, поэтому 52 Saratov records сейчас нельзя
объявить public-ready.

В будущем возможно явно фиксировать для каждой записи либо checksum-pinned verified asset, либо
reviewed-no-media decision с placeholder. Такая семантика требует отдельного owner approval и
reviewed-cohort registry. Даже после неё проверка Saratov media не должна автоматически давать
public eligibility выпуску другой серии: destination cohort проходит собственную проверку.

## Не выполнено намеренно

- не генерировались изображения и не выполнялись paid API calls;
- не менялись CatalogueItem, CatalogueMedia, jobs, attempts, storage или production;
- не активировалась public media eligibility;
- не запускался unrestricted planner;
- не выполнялись push или deployment.
