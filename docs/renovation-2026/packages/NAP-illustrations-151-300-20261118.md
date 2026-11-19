# НАП — иллюстрации 151–300

Owner разрешил после завершения 101–150 продолжить непосредственно в production:
проверка, необходимое исправление, публикация следующих 150 иллюстраций, со
сверкой подходящих собственных изображений других серий. Деплой не требуется
и не выполняется. Приложение, схема, main, идентичности и факты каталога не меняются.

## Основание и состав

Base документации: `2f4a0e27b4bba53e7915e0c499545756a94c0812` — завершённая
предыдущая волна, опубликованная на отдельной ветке. Application остаётся
`2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, schema `20261117_0080`.
Рабочая ветка: `codex/nap-illustrations-151-300-20261118`.

Выбраны позиции 151–300 принятого reconstructed frozen order исходных 505,
без новых 43/UAT и предыдущих 150, включая HOLD. Исходный полный API capture
505 задним числом не заявляется. Три группы по 50:

1. 151–200, H602–H745.
2. 201–250, H746–H919.
3. 251–300, H920–H991.

Membership SHA-256: `52d35d2d15385ff4dce51b33f5c314a058978ac3ce1046e6e38c1989807f5381`.
Fresh authoritative cohort SHA:
`5993623596a75f0f2784e3b5da1e02b7010aa615d9cbc604264b01ef9690a8c9`.
Полная allowlisted история и baseline всех 549 строк сняты до первого effect
новой партии. Исходные 150 файлов (127 уникальных) получены exact-key GET;
42 исторических noncanonical canvas сохранены без преобразования.

## Правила проверки и изображения

Действует visual-standard-v2, checksum
`b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda`.
Новый master — opaque PNG 1536×1024, uniform ivory `#F3EAD8`, умеренный передний
ракурс, нос влево, водительский борт, полный естественный автомобиль и оборудование.
Нет crop, mirroring, водяного знака, искажений и подгонки пропорций ради процентов.

Exact reuse требует подходящей идентичности кузова/передка/базы/оборудования и
подтверждённого исполнения. Использование только геометрии или камеры собственного
донора записывается отдельно и не объявляется exact reuse. Сторонние фотографии
проверяют факты; их пиксели не становятся generation input. Built-in image_gen
выполняет отдельный вызов на asset; промпты, реальные входы, native SHA и все
попытки сохраняются. Неизвестное исполнение остаётся конкретным HOLD.

Связанный автопоезд показывается целиком в документированной конфигурации.
К отдельному прицепу не добавляется выдуманный тягач. Прежняя спорная пара
H717/H717-DIS не объединяется. Исключение Owner для синего H452c в предыдущей
волне не переносится на другие исполнения.

## Последовательность и stop boundary

Для каждой группы: original-resolution factual/style audit → source packet →
reuse/коррекция → technical и независимая visual/factual QA → fresh exact-target
guard → раздельные штатные Owner upload/technical/select/suitable/publish →
гостевые RU/EN и actual WEBP → сохранность и evidence checkpoint.

Root — единственный publisher; подготовка мастера не означает publication.
Full original cohort и subset текущей волны остаются разными понятиями.
Подозрительный late/stale response не повторяется вслепую. Прежние originals,
неудачные attempts, approvals и history не удаляются. No SQL product effects,
Quick Publish, bucket/prefix listing, новых карточек, merges, names/UUID edits,
application/schema/dependency changes, PR/main merge или deployment.

После третьей группы — общий отчёт, реестр 150, sanitized evidence ZIP с
content-hash manifest, отдельной распаковкой и точной Git lineage. Обычные
commit/push только рабочей ветки; чужие worktrees, файлы и стенды сохраняются.

## Проверенный результат 2026-11-19

Из 150 позиций опубликованы 144, сохранены 6 конкретных HOLD. Progress v147
содержит 144 уникальных item и 147 publication events с тремя revisions.
Asset modes: 143 new_native и 1 retain_current H708; whole-asset reuse — 0.
Итоги и HOLD приведены в [отчёте](../reports/2026-11-19-NAP-ILLUSTRATIONS-151-300.md),
доказательства — в [evidence index](../evidence/NAP-ILLUSTRATIONS-151-300-20261118-evidence-index.md).
Гостевые RU/EN и actual WebP проверки прошли; root подтвердил сохранность всех
549 строк и 705 exact-key GET. Evidence ZIP проверен после отдельной распаковки: 3466/3466
payload hashes; три документа совпадают с Git snapshot 68653fc90518e302f54cc9ca7af7e2566220ead3.

STOP Owner от 2026-11-19 и его checkpoint сохранены как история; последующее
разрешение возобновило только текущие 150. Следующие 100 не начинаются до
закрытия этой партии. H920, H925 и H945 потребовали дополнительных штатных
Owner UI revisions: прежние файлы, решения, публикации и timestamps сохраняются,
а новые состояния дописываются с exact-SHA errata и квитанциями переходов.
Инженерно точные зазоры лестниц и мелкая заводская оснастка не сертифицируются.

Сохранены 355 уникальных native payload files; это не независимо доказанный
итог всех image_gen calls. Исторические QA/input-receipt gaps и две retired
noncanonical попытки раскрыты в отчёте. Sanitized ZIP и отдельная распаковка завершены. Snapshot и archive SHA указаны
в отчёте; финальная normal-push Git state проверяется отдельно после commit.
Application deployment отсутствует.
