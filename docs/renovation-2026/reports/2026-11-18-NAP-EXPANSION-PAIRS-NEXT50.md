# НАП: новые исполнения, девять пар и следующие 50 изображений

Дата: 2026-11-18. **LOCAL PASS — разрешённые production-данные обновлены; приложение не выкладывалось.**

## Разрешение и фактическая граница

Owner явно заменил первоначальный staging-only абзац: новые подтверждённые
модели разрешено создавать сразу в production, без деплоя. Предыдущая локальная
валидация сохранена как история. Отдельное прямое разрешение допускает штатное
объединение только доказанных дублей; ни одна из девяти пар этому условию не
соответствовала.

Рабочая ветка `codex/nap-catalogue-expansion-20261118`, исходный documentation
checkpoint `774a5452cc09d2a3b69161aec2494c080d256a3e`. Source/data/check-support
commit `692ac6130ae355c83e02cc7a101572d69bf7cab5`. Runtime application и
`origin/main` при старте — `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`.
Между runtime и базой ветки менялись только пять перечисленных в Git документов;
backend/src, frontend, миграции, зависимости и lockfiles идентичны. Новый
локальный runner и его tests не являются production application change.

Production остаётся на схеме `20261117_0080`, backend/worker/migrator
`sha256:d88af148b79df91f48630b5fbb5f9b73c4bf2a97320262cd55298358fdb5c9e8`,
edge `sha256:4b912a47b71494aef32b9358bc84e37d52f7a9d6251542f4bde6b3a07183b397`.
Деплой, migration, PR и main merge не выполняются. Данные каталога и медиа
меняются только в явно разрешённом редакционном scope.

## 57 кандидатов → 43 новые карточки

В production действительно созданы **43** новые карточки. Публичный состав
НАП стал **548 = 505 + 43**. Отдельная архивная синтетическая UAT-карточка не
входит в этот знаменатель; DB-снимок содержит 549 строк производителя.
Два кандидата уже существовали; 12 конкретных коллизий не записаны.

Полный список новых названий, кодов, UUID, публичных RU/EN ссылок и источников —
[production-created43.json](../data/NAP-expansion-20261118/production-created43.json).
Все шесть приоритетных исполнений созданы:

| GAP | Исполнение | Код источника | Production UUID |
|---|---|---|---|
| GAP-025 | [УАЗ-469 — зелёный](https://omaverstas.com/ru/catalogue/items/baa043c9-4a13-4d1d-8dca-2aa2e9f6fd6a) | P3010 | `baa043c9-4a13-4d1d-8dca-2aa2e9f6fd6a` |
| GAP-026 | [УАЗ-469 — бежевый](https://omaverstas.com/ru/catalogue/items/ea7b08de-d027-4d3d-be79-fc139a14c7c4) | P3011 | `ea7b08de-d027-4d3d-be79-fc139a14c7c4` |
| GAP-027 | [Москвич-408 «Элит» — зелёный](https://omaverstas.com/ru/catalogue/items/108d0b87-7f29-4e95-916e-603add0b7db9) | P1120 | `108d0b87-7f29-4e95-916e-603add0b7db9` |
| GAP-028 | [Москвич-408 «Элит» — синий](https://omaverstas.com/ru/catalogue/items/bbb3875e-b0f8-485f-9cb0-9461727394cc) | P1121 | `bbb3875e-b0f8-485f-9cb0-9461727394cc` |
| GAP-029 | [ЗАЗ-968А «Запорожец» — коралловый](https://omaverstas.com/ru/catalogue/items/34cd3f3a-7c76-45af-a0e1-4c63f45bd7f3) | P1110 | `34cd3f3a-7c76-45af-a0e1-4c63f45bd7f3` |
| GAP-030 | [ЗАЗ-968А «Запорожец» — голубой](https://omaverstas.com/ru/catalogue/items/f829ad29-fa19-4ee9-a4a6-7ac66e851e2a) | P1111 | `f829ad29-fa19-4ee9-a4a6-7ac66e851e2a` |

Source `b085985e-0cee-4b27-85ec-d1cccb3a3f04`,
batch `8644fc90-26ff-48a0-89dc-7bf2f70ca4d3`.
Запечатанный reviewed manifest:
`5fbcbc87eae72740287e6427061bc81a8119ea62ee4496d4be5a07853dae42a1`.
Экземпляр оператора:
`f6aa4fa6022691da921eb856d9f46cc3621829662882d64a4b668473e81c09bf`.
Независимая статическая сверка исполняемых bytes и read-only production dry-run
предшествовали записи. Применены существующие P3.2 services, явный review
каждого CREATE и exact candidate hash, а не массовые SQL INSERT/UPDATE в каталог.
Host/process authority внутреннего ingestion CLI сохранена. `operator_ref`
не объявляется аутентификацией и не подменяет Owner session.

35 обозначений подтверждены источниками; восемь неизвестных артикулов оставлены
NULL. Код магазина не объявлен заводской аттестацией. Годы выпуска миниатюры и
годы прототипа не выводились друг из друга. Фактические утверждения содержат
модель, окраску и подтверждённый код; неизвестные годы остаются NULL.

Первая запись и идемпотентный повтор завершились с теми же 43 SourceRecord,
candidate hashes, target UUID и batch; repeat не создал новых карточек. Ещё один
normal replay после Owner-переводов также PASS. `read_only: true` в state-части
этих raw receipts относится к отдельному контрольному SELECT-снимку, а не
к write-фазе первого apply.

RU/EN display titles сохранены **43/43** через обычный Owner UI, с реальным
Save и reload каждой карточки. Canonical name/article/prototype/colour при этом
не изменены. Независимая публичная проверка: **86/86 уникальных locale DTO**,
**43/43 provenance**, **293** supported assertions; 12 paginated responses
дали точное множество 548 UUID, без missing/extra/duplicate. Первый checker
ошибочно ожидал русское имя производителя в EN; проверка исправлена на
фактически правильное `Nash Avtoprom`, приложение и данные ради checker не
менялись. Выполнено 129 detail reads с учётом повторных EN, а не 129 уникальных
сценариев.

Два существующих исполнения: GAP-056, чёрный ГАЗ-6 H156B,
`0e050240-3ef5-4422-9857-5089112fc270`; GAP-057, красный ГАЗ-6 H156A,
`80d18056-b43b-4110-ae08-86e44d4e96c3`.

12 незаписанных коллизий:

| GAP | Конкретная причина |
|---|---|
| GAP-006 | Повторяющаяся подпись «зелёный матовый» у H353a/H353c; разные фотографии показывают разные оттенки, но не установлена надёжная привязка именно буквенного кода к каждому исполнению. |
| GAP-008 | Та же коллизия H353a/H353c; два фото не доказывают два отдельных артикула с одинаковым названием цвета. |
| GAP-034 | Вишнёвый H161CHR подтверждён, но уже существует бордовая «ГАЗ 1401 Чайка» H164; исходный код/название H164 не раскрывает, самостоятельная ли это модификация либо ошибка прежнего источника. |
| GAP-037 | P1010 у Bechet связан с салатовым цветом, тогда как Ritmonexx продаёт под Р-1010 бежевый. В каталоге уже есть светло-зелёный P101B. |
| GAP-045 | Источник повторно использует H363 для защитного открытого ГАЗ-61, одновременно перечисляя H363/H365 иначе. В текущих 505 есть H363A/B и зелёный H365, но их тент/кузов в данных не разложены. |
| GAP-047 | Двухцветное «коричнево-бежевое М1 такси» перечислено общим текстом, но нет просмотренного точного экземпляра; уже есть ГАЗ-3(6) такси чёрный/бежевый H752A с другим кузовом. |
| GAP-048 | Чёрно-серое М1 такси перечислено общим текстом, но текущий чёрно-серый такси H752B относится к ГАЗ-3(6), а не М1. |
| GAP-049 | H158b/H158B совпадают без учёта регистра: свежие торговые источники называют чёрный, а прежняя строка H158B серо-голубая. |
| GAP-050 | H159b/H159B совпадают без учёта регистра, но чёрный кандидат конфликтует с серо-голубым H159B; белый H1591 не является нужным чёрным исполнением. |
| GAP-051 | Тёмно-зелёный военный автобус существует, но код суффикса неизвестен, а среди 505 уже есть болотный H6511d и хаки H6511e. |
| GAP-052 | Приведённый торговый источник фактически описывает ГАЗ-63А с высоким бортом, уже имеющийся как тёмно-зелёный H262A. Самостоятельный тёмно-зелёный низкобортный H261 этим не доказан. |
| GAP-055 | Чёрный H754b и белый H754B совпадают без учёта регистра. Оба цвета реально существовали, но механический перенос кода испортит идентичность белой карточки. |

Полные ссылки и конкретно недостающие доказательства сохранены в
[verdicts57.json](../data/NAP-expansion-20261118/verdicts57.json).
GAP-014/H351d отдельно сопоставлен с существующим H351C: холодный тёмно-зелёный
и жёлто-оливковый хаки не объединены как синонимы одного цвета. GAP-043 получил
подтверждённое обозначение источника H361b; торговый suffix KNF не перенесён в
артикул. Исторические исходники реестра не переписаны.

## Девять пар

**0 доказанных дублей, 0 merges.** H227/H2660 подтверждены как разные исполнения
по передку/фарам и датированным материалам производителя. Остальные восемь
остаются конкретными возможными связками, без достаточного перехода от старого
обозначения к точному новому изделию:

- 500A.02/H2841; 500A.03/H2850; 500A.04/H2851;
- 500A.05/H2831; 500A.06/H2830;
- 5335.01/H2860; 5335.02/H2861;
- H717/H717-DIS: смысл DIS не установлен.

Четыре дополнительные фотографии упаковок реально осмотрены. Обозначения
Н283/Н285/Н286 на коробках подтверждают семейство, но не доказывают равенство
конкретного suffix/старого .xx. Нижняя фотография H2850 не названа фотографией
коробки. Отказы 403 exact MCH pages не обходились. Подробности и primary URLs —
[pairs9-research.json](../data/NAP-expansion-20261118/pairs9-research.json).
Наличие исполнимого merge preview не считается доказательством идентичности.
Ни один UUID, link или историческая запись ради предположения не объединены.

## Изображения

Для новых 43 карточек массовой генерации нет: **один точный reuse P1121**, 42
конкретных UUID в очереди изображения. Источник reuse — собственный оригинал
АЛ СССР и соцстран №277, donor item `297f66a7-c61c-43bf-b34b-7b0200e8da34`,
media `26ee61ae-ba3d-5d5d-8512-b142e75f88fd`, SHA-256
`e51f94aa2f077cffa39aa6a2da488961287705dc216d90ab5fec647cd2ea61ee`.
Ранний четырёхфарный синий Москвич-408 «Элит» сопоставлен именно с P1121. Новый media `da23ad45-8375-5be3-9e76-f8dd1343b842` опубликован; исходная AL277 запись не менялась.
Штатный route `api/catalogue_media.py:1810` выбирает candidate только для его собственного item; `catalogue_media_review.py:359–380` требует совпадения `media.catalogue_item_id == item_id`. Поэтому без изменения кода применён обычный upload идентичных собственных original bytes в новый target-bound candidate, затем все отдельные Owner review/publication действия и штатные производные. Унаследованные fallback-связи не используются как обход нынешнего write guard.
Поиск доноров охватил метаданные всех 1200 опубликованных позиций (лимит10001 не достигнут), затем 12 подходящих фактических изображений. Не заявляется личный попиксельный просмотр всех1189 selected images. Визуальная ссылка p112a не объявляется доказательством равенства артикулов; P1121 отдельно подтверждён историческим источником.
Похожие ГАЗ-69/69А, УАЗ-469/469Б, другая окраска, белые шины вместо белых дисков
и отличающиеся бамперы не объявлены точными донорами.

Следующая партия старых карточек — ровно 50 UUID H210–H351C из зафиксированного
порядка артикулов (membership SHA
`b43c0a665859aee7b386657a7e231787c044e0c020c35113d7a345e3f3fba6d4`).
Она не пересекается с первой 50, в том числе её тремя прежними HOLD.
Все 50 первоначальных оригиналов просмотрены; 44 исполнения получили
фактологические correction packets, шесть не получили достаточных exact
reference evidence. **44/50 исправленных иллюстраций опубликованы и проверены; 6/50 — конкретный HOLD без публичной картинки.**

Финальные UUID/media/SHA и причины каждого HOLD: [published-next50-final.json](../data/NAP-expansion-20261118/published-next50-final.json).
H220/H229 — нет exact-фото; H251A — не подтверждено чёрное/хромированное исполнение; H256B — нет точного бежевого 51Т; H262A/B — конфликт suffix/окраски и видимого оборудования лебёдки. Старые кандидаты/оригиналы сохранены.
Новые 43 перечислены отдельно: [один опубликованный reuse и очередь 42](../data/NAP-expansion-20261118/illustration-status43-final.json).

Обычные Owner upload/review/select/suitable/publish выполняются раздельно,
после fresh target guards и независимого просмотра. Ни один Quick Publish,
SQL publication или автоматический effect не используется. Чужие фотографии
не являются входами генератора. Встроенный image_gen использует только
собственные изображения OMA; model/version, не раскрытые инструментом,
не выдумываются. Оригиналы 1536×1024 opaque PNG, тёплый фон, умеренный передний
ракурс носом влево; измеренное заполнение кадра и ручное решение сохранены
отдельно. Framing advisory не является разрешением на crop/искажение.

До product effects были найдены и исправлены ошибочные жалюзи H289B, защита
фар H218, bumper/foglights H294 и quarterglass H295. Неудачные версии и peer
HOLD сохранены отдельно; позднее исправление не переписывает исторический
результат. Фактическая версия H218 — v4, H289B — v4, H294/H295 — v3.

H216 suitability однажды вернул HTTP409. Причина не доказана. После чтения
состояния и reload тот же кандидат с тем же SHA прошёл штатный повтор; новая
загрузка/обход контроля не применялись. Browser/CDP timeout не выдаётся за
успех: после него читается актуальное состояние до любого повтора.

Прежние **47/47** публичных изображений проверены снова: selected media UUID,
original-digest record и реально полученные detail WEBP bytes не изменились.
Это не утверждение о повторном чтении всех original storage bytes/всех типов
производных. Старые архивы/вердикты сохранены.

## Выполненные проверки и ограничения

| Проверка | Фактический результат |
|---|---|
| PostgreSQL authoring/ingestion/provenance/merge-publication/normalization | 38 passed |
| Новый одноразовый local-runner destination guard | 9 passed; финальный повтор тех же9 после удаления ненужного пароля из не подключающегося test fixture также9PASS/0.08s, без суммирования; отрицательные пути без DB constructor/SQL |
| Уникальная объединённая backend-подборка | 47 passed, без сложения повторов |
| Angular affected catalogue/manufacturer/manage/service | 32 passed / 4 files |
| Ruff format/check и compile двух новых support files | PASS |
| Fresh isolated migrations; head/current/drift | PASS, 20261117_0080 |
| Production source/runtime/schema modification | Не выполнялась |
| Полный backend/Angular/release gate/builds/device campaign | Не повторялись; runtime source unchanged |

В Vitest сохранены три предупреждения JSDOM `Window.scrollTo` not implemented,
без failed tests. Реальные 43 Owner UI Save/reload и публичные проверки не
подменяются количеством unit tests. Локальная приёмка изолирована: 506
global factual fixtures, не копия production private users/media. Локальный
H361b имеет 299 assertions из-за нормальной истории уточнения, clean production
— 293; эти два знаменателя не смешаны.

Fresh production снимок после создания подтвердил старые 506 factual fields,
timestamps, aliases, source links/raw payload hashes, personal-link aggregates
и сохранение прежних publication events. Новые UUID точно равны approved43.
Заключительный read-only снимок 17:42:34UTC подтвердил 549 строк/548public, точные новые43UUID/RUEN/факты/источники; после повторного ingestion имена сохранены. Старые506 фактические поля/timestamps/aliases/source chains и все прежние media metadata/publication history rows неизменны; private-link aggregates не изменились. Все45 активных media/selection SHA/suitability/publication совпали с actual Owner ledgers.

Итоговая анонимная приёмка: **90/90 RU/EN DTO +45/45 реально полученных WEBP**, exact media UUID/1536×1024/EXIF0/без admin/private fields. Отдельно **12/12 DTO** шести HOLD подтвердили отсутствие публичного изображения и сохранённые факты. Пересекающиеся промежуточные проверки не суммируются.
Защищённая read-only сверка хранилища: **184/184 exact-key GET** (45публикаций +1AL277 donor × original/thumbnail/gallery/detail), SQL/storage mutations/listing/signing0, все46PNG original checksums совпали, все138WEBP корректны, EXIF0. Для трёх производных AL277 доказывается текущее здоровье, не прежняя побайтовая неизменность без baseline.
Фактические backend/worker/edge digest и revision2d7 сохранены, всеhealthy иrestart_count0, StartedAt17.11; production сервисы не перезапускались.

Локальный package-owned PostgreSQL/Garage/worker/edge/Mailpit удалён по своим
точным labels; остатки контейнеров/volumes/network **0/0/0**, шесть package ports
свободны. Прежние пять RKN containers сохранены. Первый cleanup уже удалил свой
стенд, но последняя проверка ошибочно ожидала два посторонних работающих порта;
этот AssertionError не скрыт. Последующая независимая проверка подтверждает
package cleanup, не подменяет первичный ошибочный postcheck зелёным логом.
Production данные каталога и опубликованные медиа — намеренно сохраняемый
результат, не cleanup targets.

## Финальная фиксация

Snapshot/final documentation SHA и внешний ZIP SHA записываются отдельным заключительным documentation commit после упаковки; actual45 map и итоговые проверки уже завершены.

Raw/direct evidence: `production/final549-preservation-proof.json`, `production/runtime-final.json`, `next50/publication-final45-actual-manifest.json`, `next50/publication45-originals-derivatives-witness.json`, `final-audit/final45-anonymous-verification.json`, `final-audit/final6-HOLD-anonymous-verification.json`, `cleanup.json`.

Ограничения: 12 identity conflicts новых кандидатов, 8 недоказанных duplicate bridges, 6 image-reference HOLD и 42 новые карточки в image queue. Для H253A/B framing82.81% принят после ручного просмотра как advisory с целой машиной и естественными пропорциями; чёрная вставка крыши типологически допустима, но низкий ракурс товарного фото не аттестует её отдельно. Точная колориметрия источников не заявляется. В одном сохранённом H253B UI отдельно наблюдался request error Exchange-блока; причина и исправление приложения вне этой data-only операции, изображение независимо проверено успешно. Деплой/сборки/fullrelease gate/devices не выполнялись.

Три санитарные копии для распространяемого ZIP явно связаны с raw SHA: удалены2локальных подписанных URL и userinfo из старых synthetic test IDs; source/raw не перезаписаны. Original masters действительно просмотрены в native1536×1024; fitted UI previews отдельно называются previews. Исторические bytes ledger18888… сохранены byte-exact, текущая точностьe5b1… и errata — отдельные файлы. Production application не выкладывается; новые данные и медиа намеренно сохранены.


## Evidence archive binding

- Exact snapshot/test-support SHA: `32b14c8c2e9c8f512c80d633d68e105a4becaf3b`.
- [Sanitized evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/NAP-EXPANSION-PAIRS-NEXT50-20261118/evidence-build-control/NAP-EXPANSION-PAIRS-NEXT50-20261118/NAP-EXPANSION-PAIRS-NEXT50-20261118-evidence.zip).
- ZIP SHA-256: `e8f7c4d3a4d034d0d41a4f3e99426a2609a47fa48899c4eae2af5c9c119b963c`; bytes `203684456`.
- Separate extraction: **1012/1012 payload hashes PASS**, manifest/inventory bijection PASS; **11/11 Git snapshot files** byte-equal to blobs.
- [External verification](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/NAP-EXPANSION-PAIRS-NEXT50-20261118/evidence-build-control/NAP-EXPANSION-PAIRS-NEXT50-20261118/external-verification.json), SHA-256 `0a4f77466be3d00fcf58a23cd17fba57555a042b78d211c0ee91f44772c8f66b`.
- ZIP contains snapshot32b, not this later archive-binding documentation delta. The final documentation commit is identified by `git rev-parse HEAD` and external delivery receipt, avoiding a self-referential hash.
- Preservation claims concern the exact fields captured by the scoped SQL snapshots; they are not an assertion that every unselected column of every table was separately audited.
- Final source changes after snapshot: documentation only. Application/backend/frontend/schema/dependencies unchanged; no deployment.
