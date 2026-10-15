# Catalogue Recovery — Руссо-Балты и полный Saratov review-каталог

## 2026-10-14 — внутренняя визуальная сверка

Пакет не меняет production CatalogueMedia, production database, Yandex Object Storage или
публичную выдачу. Одиннадцать новых изображений зарегистрированы append-only только в
изолированном visual-review окружении как `pending_review`, `is_primary=false`; A32 намеренно не
импортирован. Политика `complete-reviewed-series-v1` продолжает запрещать публичный показ
непроверенной серии.

**Решение владельца от 2026-10-15:** все пять визуальных кандидатов Руссо-Балт приняты. A32
канонически исправлен с «С24/40 Лимузин» на **«С24/35 Лимузин»** при сохранении стабильных
`source_record_key`, `catalogue_key`, номера A32 и артикула `С-СО-229Д`. Принятие визуала не
превращает его в публичный media asset и не заменяет отдельную factual/moderation-проверку.

Машинные источники истины:

- [`catalogue-v2r4-russo-balt-v1.json`](../reference/catalogue/catalogue-v2r4-russo-balt-v1.json)
  — пять Руссо-Балтов, входы, checksums и доказательства;
- [`saratov-complete-visual-audit-v1.json`](../reference/catalogue/saratov-complete-visual-audit-v1.json)
  — полная 52-записная внутренняя визуальная выборка.

Листы для владельца:

- [`russo-balt-review-contact-sheet-v1.jpg`](../artifacts/catalogue-recovery-v2r4-russo-balt/russo-balt-review-contact-sheet-v1.jpg)
  — текущий asset, owner reference и новый кандидат для A22, A32, A35, A36 и A37;
- [`saratov-complete-cohort-contact-sheet-v1.jpg`](../artifacts/catalogue-recovery-v2r4-saratov-cohort/saratov-complete-cohort-contact-sheet-v1.jpg)
  — 39 номерных и 13 неномерных выпусков в одном каталоге.
- [`saratov-technical-normalizations-contact-sheet-v1.jpg`](../artifacts/catalogue-recovery-v2r4-saratov-cohort/saratov-technical-normalizations-contact-sheet-v1.jpg)
  — семь старых технических исключений до и после V2/R4-нормализации.

## Руссо-Балты

Для генерации использованы только предоставленные владельцем локальные изображения и существующий
project-owned V2/R4 style anchor. Страницы Denisovets использовались как текстовые фактологические
источники; внешние изображения с сайта не передавались генератору.

- **A22 — С24/40 Торпедо.** Поддерживается идентичность C24/40 Torpedo; красная обивка описана для
  раннего исполнения модели. Окончательная release-level проверка отделки остаётся открытой.
- **A32 — С24/35 Лимузин.** Владелец разрешил taxonomy conflict в пользу C24/35. Профильный
  [источник](https://von-hoffmann.livejournal.com/1404032.html) описывает автомобиль 1912 года VII
  серии именно как C24/35 с кузовом «лимузин», а
  checksum приложенного owner reference совпадает с уже зафиксированным generation input. Ранее
  выбранный визуальный кандидат принят без перегенерации; его локальный media import остаётся
  отдельной операцией.
- **A35 — С24/30 Ландоле.** Поддерживаются кузов landaulet и контекст 1910 года; руль и задний
  фонарь требуют release-level проверки.
- **A36 — С24/30 Дубль-фаэтон.** Поддерживаются ранний double-phaeton и разделённые пассажирские
  отсеки; отделка остаётся предметом owner review.
- **A37 — С24/40 Лимузин-Берлин.** Поддерживаются custom-body limousine-Berlin и контекст 1913
  года; зеркало, запасное колесо и задний фонарь требуют проверки конкретного выпуска.

Для каждого автомобиля сохранены исходный кандидат и отдельная framing revision. Выбраны вторые
версии: у них правильный V2/R4-холст, фон, полная видимость автомобиля и более ровные поля.

## Полная Saratov-когорта

Сверены все 52 записи `saratov-curated-v2`: 39 произведённых номерных выпусков и 13 неномерных.
Зарезервированные, но не произведённые A28, A29, A30, A33 и A43 не синтезировались.

Внутренняя review-выборка состоит из:

- 21 неизменённого текущего asset;
- 31 staged-кандидата из принятых recovery-волн;
- среди них семь новых технических нормализаций: A7, A11, A15, A20, A31, A34 и неномерный
  ВАЗ-21213.

Последние семь исправляют только холст, фон, масштаб и безопасные поля. Они зарегистрированы только
в изолированном visual-review окружении и не объявлены фактологически точными. Текущие approved
media IDs, исходные checksums, статусы и выбранные bindings сохранены.

Формальная raster-сверка внутренней выборки:

- exact `1536 × 1024`: **52/52**;
- canonical background: **52/52**;
- opaque canvas: **52/52**;
- clipping pass: **52/52**;
- hard failures: **0**.

Автоматическая ordinary-passenger framing-полоса дала 26 `pass` и 26 `review`. `review` не является
ошибкой: к ней закономерно относятся длинные лимузины, высокие фургоны, внедорожники, открытые и
коммерческие кузова. Их нельзя геометрически искажать ради метрики.

## Локальная media-интеграция

Использован отдельный Compose project с database `smc_visual_test` и bucket
`smc-visual-private-media-test`. Перед импортом сохранён локальный dump с SHA-256
`ebec7ca4e6d78808dcecbeca29490f1ef87457570f5f468ad77ec14f0a4be068`; Alembic остался на
`20261010_0051`. Для каждого из 11 media созданы immutable original, R4 attempt с prompt/input
provenance и три производных (`thumbnail`, `gallery`, `detail`). Все predecessors остались
`approved` и выбранными.

| Выпуск | Новый local media ID | Статус |
| --- | --- | --- |
| A22 | `7c26518c-0018-57d7-8ff4-3e051fdbb1ca` | `pending_review` |
| A35 | `ffea2e7f-6316-5a95-8afe-030fd4f4f14d` | `pending_review` |
| A36 | `b1338abf-40aa-5f3a-abe0-0dcc8dd26b08` | `pending_review` |
| A37 | `2ef23dd5-af5c-5a96-ac94-1de088fcc372` | `pending_review` |
| A7 | `2d02206a-4ce4-57bb-97c1-3cd751771b01` | `pending_review` |
| A11 | `f1c3dbad-c1bb-551d-a792-5f0ff4899973` | `pending_review` |
| A15 | `bdfbe861-19b6-5251-a873-0cde9732ef28` | `pending_review` |
| A20 | `b43e3945-3466-57bb-bbb0-cc31191d7fcc` | `pending_review` |
| A31 | `fabb0828-0184-5aa6-b6db-59a4b30497cd` | `pending_review` |
| A34 | `494c8d2f-f50f-557a-beb1-280028729cf3` | `pending_review` |
| ВАЗ-21213 (неномерной) | `a9b18ee7-2cac-5ef0-89c2-783a59bd9a32` | `pending_review` |

## Границы безопасности

- существующие originals, derivatives, checksums, provenance и moderation history не изменялись;
- production database и storage не менялись;
- 11 новых кандидатов импортированы лишь в изолированный local visual-review контур и не
  публиковались;
- unrestricted planner не запускался;
- cross-series reuse и rebinding не выполнялись;
- личные CollectionItem photos не затронуты.

## Owner checklist

1. Решения по A22, A32, A35, A36 и A37 закрыты как `owner_accepted`; публичная eligibility от этого
   не меняется.
2. Просмотреть единый 52-позиционный лист и отдельно подтвердить семь технических нормализаций:
   A7, A11, A15, A20, A31, A34 и неномерный ВАЗ-21213.
3. Только после factual/moderation review подготовить отдельный production import/rebinding package;
   локальные `pending_review` записи не являются разрешением на публикацию.
