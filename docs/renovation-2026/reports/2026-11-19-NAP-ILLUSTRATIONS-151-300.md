# НАП 151–300 — результат выполнения

**Опубликованы 144 из 150 позиций, 6 сохранены в HOLD.** Owner UI, public
verification и bounded preservation witness завершены. Sanitized ZIP и
отдельная распаковка проверены; Git snapshot зафиксирован.

[Пакет](../packages/NAP-illustrations-151-300-20261118.md) ·
[Evidence index](../evidence/NAP-ILLUSTRATIONS-151-300-20261118-evidence-index.md).

## Граница и основание

Ровно 150 существующих позиций 151–300 принятого reconstructed frozen order
исходных 505, три непересекающиеся группы по 50. Новые 43/UAT и следующие 100
в эту работу не входят. Исходный полный capture 505 задним числом не заявляется.
Сохранены UUID, названия и остальные факты каталога. Root публикует только
через штатный Owner UI с отдельными technical/select/suitable/publish действиями.

Frozen cohort SHA-256:
`5993623596a75f0f2784e3b5da1e02b7010aa615d9cbc604264b01ef9690a8c9`.
Все 549 baseline rows и полная ordered history сняты до первого effect текущей
партии. Исходные 150 originals представлены 127 уникальными exact-key файлами;
исторические noncanonical rasters сохранены без преобразования.

Application `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, schema `20261117_0080`.
Документационная base `2f4a0e27b4bba53e7915e0c499545756a94c0812`.
Application/schema/dependency changes и deployment не выполняются.

## Фактические итоги

| Показатель | Зафиксированное свидетельство | Результат |
| --- | --- | --- |
| Cohort | 150/150, позиции 151–300 | membership frozen |
| Группа 151–200 | 47 опубликовано, 3 HOLD | завершено |
| Группа 201–250 | 48 опубликовано, 2 HOLD | завершено |
| Группа 251–300 | 49 опубликовано, 1 final HOLD H921 | завершено |
| Public verification | 144 уникальных item, 294 RU/EN DTO и 147 actual WebP GET с отдельными проверками трёх revisions | PASS |
| Все 549 metadata/history | 144 разрешённых target, 147 package events, 405 untouched rows, включая 6 HOLD | PASS |
| Protected originals/derivatives | 705 exact-key GET, 457 232 824 bytes; max derivative EXIF entries = 0 | PASS |
| Реестр 150 | final ledger v009, 144 current publication/root bindings | готов |
| Sanitized evidence ZIP и Git snapshot | 3466/3466 hashes после отдельной распаковки; 3 exact Git blobs | PASS |

Финальный progress v147 содержит 144 уникальных item и три дополнительные
публикации H920/H925/H945. Asset modes: 143 new_native + 1 retain_current H708,
whole-asset reuse = 0. В 147 events входят 146 new_native и один retain_current.
Producer/independent-peer PASS не подменяет отдельное root approval.

## Конкретные HOLD и сохранность истории

Подтверждённые final HOLD: H717-DIS — exact DIS не разрешён;
H730 — расхождение 64372/64371; H745 — 260/6322; H783+H855 — финальная
попытка сохранила chrome вместо blue grille surround; H919 — закрытая нижняя
панель вместо требуемого открытого зазора; H921 — full-height ladder вместо
двух коротких лестниц только ниже платформы. Production этих HOLD сохраняется.
В последней группе остальные 49 текущих мастеров получили отдельные root
approvals. Неудачная попытка не становится PASS из-за достижения ceiling.

H920, H925 и H945 исправлены отдельными штатными UI revisions после
повторной root проверки. Старые masters, approvals, публикации, timestamps,
ошибочные оценки и exact-SHA errata остаются в evidence. Их не удаляют и не
заменяют задним числом. STOP Owner и разрешённое возобновление также остаются
историей текущего пакета.

Для H920 выполнена отдельная fresh full150 continuation-проверка уже выбранного
подходящего candidate перед replacement publish. Для H925 после задержки UI
read-only snapshot подтвердил тот же готовый candidate; повторной загрузки не
было. Fresh full150 upload-ready continuation предшествовала остальным действиям.
Обе проверки сохраняют исходные pre-effect witnesses. Для H945 точный upload
start не записан: `10:47:38.445Z` — начало completion-фазы, а не загрузки.
Загрузка ограничена исходным guard `10:44:05.611687Z` и этой completion-фазой;
публикация наблюдалась `10:47:44.454Z`. Это явно сохранённое ограничение evidence.

Для H969/H970 сохранён отдельный source-fact erratum: прежнее указание shallow
beam было ошибочным для этих двух исполнений. Exact front/rear фото H969
и front/pack H970 подтвердили deep continuous skirt с двумя широкими
секциями. Исправленное направление и старые ошибочные claims хранятся вместе;
оно не переносится на H972–H974 по сходству семейства.

## Проверки и пределы доказательств

Built-in image_gen: отдельный вызов на asset/attempt, собственные допустимые
pixel inputs, prompt/input SHA до вызова и byte-identical native copy после.
Сторонние фотографии служат фактам, их пиксели не подаются в generation.
Текущие 143 новые masters: opaque RGB PNG 1536×1024, ivory `#F3EAD8`, nose-left,
видимый водительский борт, полный естественный автомобиль. Фрейминг грузовиков
оценивается вручную без искажения пропорций ради advisory процентов.
До трёх обычных попыток и одной reasoned focused; пятые вызовы запрещены.
Мелкие надписи/оснастка и инженерно точные зазоры лестниц не сертифицированы.

Локальный ledger v009 фиксирует 355 уникальных сохранённых native payload
files. Это не независимо доказанный total image_gen calls. Среди наблюдаемых
payloads/attempt labels числовых нарушений ceiling не найдено. Две retired
попытки noncanonical: H783+H855v1 — 1774×887, H859v1 — 1918×820. Их история
сохранена; они не объявляются текущими canonical masters.
Три старые QA hash-ссылки H738v2/H739v1/H740v1 не совпадают с историческими
файлами; для H749v2/H753v2 не найден полный input-hash receipt, а для H753v2 —
native-source witness. Эти версии superseded; текущие root-bound masters
проверяются отдельно. Пробелы сохранены в triage, retroactive pre-call proof
не выдумывается.

Гостевые RU/EN DTO и actual WebP GET сохраняют HTTP status, bytes, SHA и
effective media ID; placeholder не считается успехом. Семь receipts не
пересекаются по item/media/master bindings; revisions не прибавляются к числу
уникальных item. Последний increment проверил 38 новых item: 76 DTO + 38 WebP.

Root выполнил final read-only witness 11:52:01–11:53:53 UTC. Сверены все 549
metadata/immutable ordered history prefixes, разрешённые append/supersession
переходы и точные media sets. 705 GET = 127 старых originals + 3 superseded
package originals + 144×4 current variants − 1 shared H708 original. Старые
originals, прежние публикации и history сохранены. Listing, signing и SQL/storage
mutations отсутствуют. Application/schema/UUID/name/catalogue facts не менялись.
Эти нулевые mutations относятся к read-only witness; разрешённые Owner UI
публикации действительно изменили media/review/selection/suitability/publication
данные. Полные backend/frontend/build gates в data-only проходе не запускались.

Root визуально проверил `screenshots/H991-final-public-card.jpg`: actual image
и карточка H991 отображаются. В текущем DOM также был unrelated Exchange
region-request error; он не связан с изображением и не исправлялся в этом
data-only пакете.

## Архив и Git lineage

[Sanitized evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-ILLUSTRATIONS-151-300-20261118/NAP-ILLUSTRATIONS-151-300-20261118-evidence.zip) — 719 070 679 bytes.
SHA-256: `a9da219cdba96af89a8c6c2e9eac2704fd7195da1c0d4bd05bab0d332b727097`.
Отдельная распаковка: **3466/3466 payload hashes PASS**, три документа
побайтно совпадают с Git blobs snapshot
`68653fc90518e302f54cc9ca7af7e2566220ead3`.

`EVIDENCE-DISPOSITION.json` фиксирует 4196 исходных путей: 678 явных
пропусков, 494 raster aliases к 435 уникальным byte-identical blobs
(433 own inputs/outputs/current-master SHA плюс два original UI screenshots).
Все 355 наблюдаемых own attempt payloads сохранены. Foreign reference
rasters/HTML, caches и неиспользованные старые originals остаются локально;
их hashes/источники/причины исключения доступны в disposition/QA.
Один scanner false positive — только exact-SHA поле `/authorization` с
редакционным GO9 description — проверен отдельно; credentials не включены.

`PAYLOAD-SHA256SUMS` не хеширует себя. ZIP checksum и extraction receipt
хранятся снаружи ZIP, поэтому circular hashes отсутствуют. Snapshot содержит
документы перед archive seal; следующий документационный commit меняет только
эти три документа, записывая фактические snapshot/ZIP значения. Финальные
local/upstream/remote SHA, divergence и чистота фиксируются после обычного push
в `evidence-build-control/NAP-ILLUSTRATIONS-151-300-20261118/delivery-git-state.json`.

**Итог: текущие 150 обработаны — 144 опубликованы, 6 final HOLD.**
Независимая приёмка пакета не заявлена. Production media изменены разрешёнными
Owner действиями; application/runtime/schema/main не менялись, deployment нет.
Следующие 100 отдельно разрешены Owner и начинаются после этого closeout.
