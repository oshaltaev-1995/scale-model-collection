# Финальное решение владельца и локальная сверка Saratov

Дата: 2026-10-15. Статус: **все 52 визуала приняты владельцем; bounded public
release подготовлен и проходит обязательные release gates**.

Машинный источник решения —
[`saratov-owner-approved-reconciliation-v1.json`](../reference/catalogue/saratov-owner-approved-reconciliation-v1.json).
Предшествующий
[`saratov-final-cross-series-owner-review-v1.json`](../reference/catalogue/saratov-final-cross-series-owner-review-v1.json)
сохранён как неизменяемый pre-decision evidence snapshot. Он содержит построчный
реестр всех 52 Saratov records, их стабильные Catalogue identity, выбранные SHA,
variant state и прежние blockers.

## Семантика изображения

- `PROTOTYPE_REPRESENTATIVE` означает проверенное изображение реального
  автомобильного прототипа. Обычный цвет модели и производитель миниатюры не
  создают отдельную автомобильную идентичность.
- `RELEASE_EXACT` означает независимо подтверждённое видимое исполнение выпуска,
  включая существенную служебную окраску, оборудование и маркировку.
- Разные кузов/поколение, решётка, фары, модификация, материально различная
  служебная версия и определяющее оборудование остаются разными targets.

Ни одна из этих классификаций сама по себе не делает media публичным.

## Принятые связи

| Saratov и destination | Классификация | Выбранный SHA |
| --- | --- | --- |
| A18 РАФ-2203 ↔ Autolegends №26 | `PROTOTYPE_REPRESENTATIVE` | `9aa3731f…` |
| A17 ВАЗ-2101 ГАИ ↔ ANS №18 | `PROTOTYPE_REPRESENTATIVE` | `876b4920…` |
| A23 ГАЗ-24-02 «Аэрофлот-Эскорт» ↔ ANS №21 | `PROTOTYPE_REPRESENTATIVE` | `6a44d1a3…` |
| A26 ГАЗ-24 ГАИ ↔ Police №1 | `PROTOTYPE_REPRESENTATIVE` | `d928f360…` |
| A2 Москвич-412 ↔ Autolegends №46 | `PROTOTYPE_REPRESENTATIVE` | `d7322e12…` |
| A9 ВАЗ-2101 ↔ Autolegends №25 | `PROTOTYPE_REPRESENTATIVE` | `61d3b343…` |
| A13 ГАЗ-24-02 ↔ Autolegends №71 | `PROTOTYPE_REPRESENTATIVE` | `0f679886…` |
| A14 ГАЗ-24 ↔ Autolegends №9 | `PROTOTYPE_REPRESENTATIVE` | `fc38ce8b…` |
| A21 РАФ-2907 ↔ ANS №33 | `RELEASE_EXACT` | `e88e4f58…` |
| A24 ГАЗ-24-03 ↔ ANS №15 | `RELEASE_EXACT` | `c2e7b74d…` |
| A27 РАФ-22031 ↔ ANS №61 | `RELEASE_EXACT` | `81d28e19…` |
| A25 РАФ-2203 ГАИ ↔ ANS №25 | `PROTOTYPE_REPRESENTATIVE` | `614219cf…` |

Красный A9 разрешён только для стабильных identities ВАЗ-2101. Autolegends
№123 ВАЗ-21011 остаётся на отдельном target и отдельном SHA.

## Результат изолированной reconciliation

Перед изменением создан pg_dump локальной visual-базы и доказано его
восстановление в отдельную временную БД. Alembic остался на `20261010_0051`.
Ограниченный инструмент обработал 12 отношений / 24 CatalogueItem:

- создано 2 новых bounded illustration jobs;
- добавлено 9 append-only media records и immutable attempts;
- 10 внутренних media получили owner review (один кандидат уже был staged);
- изменено 7 plan bindings; остальные утверждённые связи уже указывали на
  правильный target;
- создано 12 audit events;
- повторный запуск: 12 `already_reconciled`, ноль новых jobs/media/plan changes;
- сравнение всех plan mappings вне 24 разрешённых CatalogueItem: изменений нет.

Старые бинарники, attempts, checksums, provenance и review history не
перезаписывались и не удалялись. Внешняя production database и storage не
изменялись.

## Полный cohort 52/52

Владелец явно принял оставшиеся три визуала:

1. `saratov:numbered:A7` — Москвич-403;
2. `saratov:numbered:A10` — Иж-Москвич-412;
3. `saratov:unnumbered:vaz-2109` — ВАЗ-2109.

Решения сохранены append-only в
[`saratov-complete-reviewed-cohort-v1.json`](../reference/catalogue/saratov-complete-reviewed-cohort-v1.json).
Owner visual acceptance означает пригодность выбранного визуала для представления в каталоге, но
не подменяет отдельную историческую или release-level экспертизу.

У 52 исторических Saratov records нет общего `series_id`, поэтому public registry перечисляет
ровно 52 стабильных `CatalogueItem` и ожидаемый SHA-256 selected attempt. Публичный projector
проверяет одновременно item membership, статус selected media, selected attempt и оба checksum.
Общий illustration target не передаёт eligibility выпускам DeAgostini.

При `complete-reviewed-series-v1` после успешной append-only reconciliation:

- public-validated: **52 из 52**;
- branded placeholder: **0 из 52**;
- publication gate: **AUTHORIZED**, но production activation остаётся зависимой от всех release
  gates, backup, security и post-deploy smoke.

Для остальных 990 CatalogueItem gate остаётся fail-closed, даже если они используют тот же
внутренний illustration target.

## Оставшиеся legacy-различия

- Police №5 не должен получать гражданский A9: синяя милицейская версия требует
  отдельного ассета.
- Police №7, Taxi №3, ANS №30 и ANS №35 не должны получать гражданский A14.
- Sport №8 London–Sydney не должен получать гражданский A2.
- A3/A4 и A5/A6 должны оставаться разделены по круглым и прямоугольным фарам.

Они не входят в утверждённые 24 CatalogueItem, reconciliation их не меняет.

## Release gate

Условие owner review выполнено. Автономный production deploy разрешён только после локальной
52/52 reconciliation, полного тестового и security preflight, свежего production backup и
проверенного rollback path. Любой провал этих gates возвращает пакет в состояние STOP без
частичной публичной активации.
