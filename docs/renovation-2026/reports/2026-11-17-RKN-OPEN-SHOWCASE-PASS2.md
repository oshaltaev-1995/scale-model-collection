# RKN / открытая регистрация и публичная витрина — проход 2

Дата: 2026-11-17. Функциональный выпуск **DEPLOYED / PASS**. Дополнительно разрешённые Owner проверенные НАП опубликованы: **47/50**, три предметных HOLD сохранены.

## Точная привязка

- Принятый код прохода 1.1: `9e9da8e085cd73d3fcca01d64459e95e4ab98170`; исходная документационная точка ветки Милы: `7636d6e5c1eab6e97395a12f52a91aeb3a07cc5f`.
- Исходный main/edge: `71fc416f7ba2999132b721d7de4387967acb102f`; предыдущий backend/worker: `487a1844369e9a122a0a660b8ab49a3fceacddea`, схема `20261116_0079`.
- Исправления runtime: `f972ab87ce2db2fb9647871da8a5011c6a3a3e46`; затем только исправления тестовых fixtures/assertions (`4ac79cb9adc23eca2b2a1d549439ab1bfa20abee`, `56ccfe2fc0d5297f16c93e65797bcacbe878e68c`) и pin фактически предшествующего backend в штатном P7.18.
- **Проверенный и выложенный source/main:** `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, tree `7552d0e6d37944ce4c9d8d94fab1a561a49ef92e`. История сохранена, интеграция штатным fast-forward. Последующая документационная точка отделена от tested source; её SHA передаётся в handoff.

## Исправленное поведение

Файловое поле менеджера занимает 1×1 px и исключено из общих размеров обычных input. Перед disable фокус переносится внутрь текущего диалога без прокрутки; поздняя операция не возвращает его в другой редактор. Реальные загрузки 0→1→2→3 проверены на 1371/1440/390/320 px, RU/EN, в обеих темах и отдельно при настоящем Chromium zoom 200%.

Черновик публичного выбора и обложки включён в существующий dirty guard. Переходы, Back и refresh учитывают выбор; остаться, явно сохранить или отказаться имеют разный результат. Неудачное сохранение удерживает черновик. Выбор сам не открывает коллекцию или private-экземпляр. Сокращены «Закрыть» и RU/EN пояснения о ссылках и приватности; серверные границы и receipts из-за редакторского текста не менялись.

Водяные знаки и пользовательские кнопки скачивания не добавлялись. Личные оригиналы/экспорт сохранены; новые публичные фото выдаются отдельной текущей guest-проекцией с `no-store`, без EXIF/GPS и приватных исходных имён. Уже сохранённые посетителем копии отозвать нельзя. Старые share links остаются в прежней ограниченной проекции. Публичная фотоссылка — same-origin proxy, а не долгоживущий S3 URL: допуск перепроверяется на каждом GET, `Cache-Control: private, no-store, max-age=0` задаёт нулевой разрешённый cache TTL. У самого маршрута нет отдельного обещанного времени истечения; отзыв прекращает новые разрешённые ответы, но не изымает уже полученные байты.

## Gate и сборки

GitHub Actions: запуск заблокирован billing, повтор не запускался. **Штатный Selectel rootless release gate: PASS**, 46/46 шагов точного source SHA, 14:48:42–16:49:04 UTC, **7221,353 с**.

| Проверка | Фактический результат |
| --- | --- |
| Backend integration / unit | 915 passed + 1498 passed, 4 opt-in skipped; **2413 уникальных passed** |
| Ruff format/check, operational Ruff, mypy, Alembic drift | PASS |
| Angular | 914/914 |
| Playwright | 190 passed / 62 explicit skipped / 0 failed; 252 collected |
| Живой R1B Catalogue | Установлен, сценарий выполнен, fixture удалён |
| RU/EN, lint, полное форматирование, optimized localized web | 4148/4148 / PASS |
| Production dependency audits | Python 0, npm 0 |
| Полный read-only npm audit | 10 Moderate, 0 High/Critical, exit 1; все затронутые lock nodes dev=true |

Исторический принятый остаток 16 Moderate не переписан: актуальный полный audit дал 10 в ESLint/TypeScript ESLint и зависимостях. Они остаются видимым dev-tooling остатком для ограниченного пересмотра до следующего выпуска. `audit fix`, зависимости и lockfiles в этом проходе не менялись.

Начальный пакет финального Linux gate/edge build — **725,18 kB**, transfer 168,71 kB, soft warning 500 kB превышен на 225,19 kB. Ранее локальная Mac-сборка показала 725,87 kB. Предупреждения отдельных SCSS сохранены; оптимизация и hard budgets не ослаблялись. Native/mobile не входят в этот проход, native build и физические устройства здесь не заявляются.

Время основных фаз: cold test-image build 1741,336 с, backend integration 3174,283 с, frontend 633,140 с, P7.13 183,756 с, P7.14 84,511 с, P7.18 442,198 с. Неудачные/остановленные промежуточные gate сохранены отдельно. Причины: старая privacy-заглушка без `selected_media_ids`, устаревшие тестовые тексты/Settings-шаг и pin P7.18 до появления legal endpoint. Исходные assertions, console checks и skip contracts сохранены; старый PASS новому SHA не присваивался.

## Опубликованные и действующие образы

- Backend/worker/migrator: `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:d88af148b79df91f48630b5fbb5f9b73c4bf2a97320262cd55298358fdb5c9e8`.
- Edge: `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:4b912a47b71494aef32b9358bc84e37d52f7a9d6251542f4bde6b3a07183b397`.

Оба фактических OCI config имеют revision точного source SHA; index/runtime/config blobs независимо хэшированы. Получены сами SPDX/SBOM и SLSA v1 predicates, проверены их hashes и subject/runtime/revision. **Trivy каждого immutable digest: 0 Critical / 0 High.** SHA-256 `gate.json`: `e6debaad23d2ac6caf878831f077f08b2aa4b3b0f34fb0ba82de132873e94952`.

## Production backup, cutover и наблюдение

Свежий независимый Cloud.ru snapshot `2d87c89ed2fa7ef1e6c60ec07971f0b51c84931ec5f299aadf41a3512c51504a`: **8858 объектов / 5 277 858 507 байт**, полный bucket, DB dump 7 934 658 байт. Транзакционная граница 16:51:01 UTC, verified 17:13:47 UTC. Repository-check, фактический изолированный restore **0079→0080**, backend/worker, wrong-key и corruption — PASS; cleanup **0 containers / 0 volumes / 0 networks**. Restore 511,772 с. Backup-tool совпал с Git blob, restore helper точного checkout не менялся. Первичные закрытые материалы остаются на сервере, в обезличенном receipt — их хэши.

Первый strict preflight остановился до drain/DDL из-за argv0 Git loader. Старый адаптер/лог сохранены; однострочное `--argv0 git` исправило только операционную оболочку. Неизменённый `deploy_ops --strict-production` из принятого backend подтвердил **1 миграцию / CONDITIONALLY_REVERSIBLE / verified_independent / restore_required_if_incompatible / required_approvals=[]**, аутентифицированные права migration-role проверены.

Controlled cutover **17:30:12–17:31:44 UTC, 92 с**: drain 8 с, миграция 10 с, первоначальная invite-only стадия 33 с, открытие регистрации 27 с. Миграция выполнена примерно через 39 минут от DB backup boundary. Current/sole head **20261117_0080**, drift отсутствует. Backend/worker/edge healthy, регистрация открыта (`registration_invite_only=false`), независимые Community/Messaging и participant/legal guards сохранены.

Перед/после DDL: users 6, collections 10, physical items 28, Catalogue 1204, CatalogueMedia 1982 — без изменения. Все 10 прежних коллекций получили `catalogue_only`, public-photo selections 0. До последующих разрешённых редакционных замен совпали **10/10** media ID и anonymous detail/thumbnail bytes; отдельно — защищённый образец 4×thumbnail/gallery/detail. Это выборка производных, а не новый byte-by-byte audit всех originals.

Реальные RU/EN регистрация→Mailganer→явный POST→вход прошли, доставка по 5 с. Scanner GET оставляет login 403 до подтверждения; обычные новые пользователи не получили Owner/Reviewer, Owner API 403. Реальные upload, dirty guard, public selected/closed unselected/withdrawn 404, прежний share, private Portable originals, РКН/capabilities, уникальные 153 позиции и обновление демо без потери правок — PASS. Дополнительный узкий delta проверил фактический decode 720×420, viewer Enter/Escape и возврат фокуса; его API setup и наследуемые A/B checks явно отделены от UI.

Диагностика CDP body lifetime не названа ошибкой приложения: исходные ответы/статусы и JSON assertions сохранены; успешный login проверяется по фактическому статусу, странице и сессии, без ненужного чтения уже освобождённого body. Базовый успешный smoke сохранён отдельно. Контрольные публичные fixtures скрыты/ссылка отозвана/профили деактивированы, приватные синтетические строки оставлены для точного операторского review. Временный файл тестовой сессии и его директория удалены, секреты не включены в evidence.

Наблюдение: **16 healthy-сэмплов / 909 с**, 17:44:23–17:59:32 UTC. Отдельный более длинный HTTP audit 17:31:44–17:59:32: **550 событий, 0 5xx/исключений**, photo 200×4/404×4, 38,462–158,793 мс. Три stale-heartbeat за октябрь сохранены; проверялись текущий instance, отсутствие новых stale/dead/expired lease и стабильные runtime. 367 queued — все будущие, due/retry/running/expired/dead 0.

Два временных gate-образа и unused cache выделенного rootless builder удалены: освобождено **11 082 919 936 байт**, диск 59%, monitor healthy/heartbeat delivered; production Docker/data/env и пороги не менялись.

**Protected deployment record committed 18:01:02 UTC**, SHA-256 `77bc429d49522c804f65afa03e5db8eb4faf4b7cda204155398cbb915f148f2a`. Auxiliary phase marker связан с этим record под lock в 18:04:08; первый редакционный read-only guard корректно остановился до его появления.

## Выполненное наполнение после релиза

Все операции — normal Owner UI с текущими guards, без извлечения cookie, прямых SQL-записей и Quick Publish.

| Серия | Итог |
| --- | --- |
| Грузовики | №56 логически удалён, UUID/14 исторических записей сохранены, RU/EN 404; 55 карточек / 55 изображений |
| Новая эпоха | completed / complete / 39, изображения 39/39 |
| Автомобиль на службе | completed / complete / 80, изображения 80/80 |
| Лучшее | 7 точных display-name/prototype corrections, UUID/номера/историческое name сохранены; 148 карточек / 140 изображений |

Десять отдельных candidate→review→selection→suitability→publication flows: «Катюша», два издания «Старта», Best №34/36/38/39/40/43/53. Анонимно 20/20 RU/EN, 10/10 detail delivery, 8/8 donor views unchanged. Независимая read-only проверка **14 originals + 42 derivatives = 56 exact-key reads** сверила все master SHA и 4 неизменных донора, размеры/декодирование; storage listing/mutations 0.

Best HOLD: **71/84/92/93/99/100/103/104** — конфликты источников/модификаций или парного номера. Полный PASS всему составу иллюстраций «Лучшего» не присваивается. Отдельная панель Exchange в существующей Owner-сессии вернула три ответа 403 при корректно загруженных новых иллюстрациях. Проверены действующие ParticipantAuth/legal guards; точный отказавший guard по одному статусу не установлен. Чужие документы не принимались автоматически, права и код не менялись; новый положительный runtime-тест панели не заявляется.

## НАП — отдельное разрешение Owner

Заморожены первые 50 UUID текущего порядка производителя, не журнальные номера. Исходный audit и локальный corrections ZIP сохранены побайтно. Последний: `NAP-FIRST50-CORRECTIONS-20261117-evidence.zip`, SHA-256 `cc03a3e5e86d27a2c3f78d48490b5f1e001c83b131e24185e167b3600df1956e`, 107/107 payload hashes после отдельной распаковки.

Owner дополнительно разрешил публикацию проверенных и исправленных НАП. Повторная независимая проверка выявила передок H159B/H160A/H160B: исправлены горизонтальная решётка, три полосы на капоте и whitewalls, сохранены открытый/поднятый тент и разные окраски. Три новых оригинала прошли независимый повторный осмотр по точным миниатюрам; первоначальный ZIP с прежними версиями сохранён как история. H0121/H0122 (точная привязка окраски БелАЗа к артикулу) и H164 (модификация «Чайки») остаются HOLD. КИМ-10-50 использует точный собственный донор АЛ СССР №51; открытый КИМ-10-51 сохраняет его передок с отдельным открытым кузовом.

После guarded fresh preflight завершены **22 + 22 + 3 = 47** отдельных обычных Owner UI flows; это 47 новых media ID и 46 уникальных master SHA. Независимая защищённая проверка сверила exact media ID всех трёх ledgers и реальные bytes: **47 originals + 141 derivatives**, дополнительно **1 original + 3 derivatives** неизменного донора АЛ СССР №51 — всего **192 exact-key GET**, без listing или storage writes. Все оригиналы 1536×1024 PNG, производные WebP декодируются. Рекомендательные замечания высоты естественно низких кузовов сохранены, ради метрики изображения не растягивались.

Финальная REPEATABLE READ / READ ONLY проверка 19:00:06 UTC: все 50 зафиксированных карточек сохранили метаданные; 47 точных новых selections/suitability/publications совпали с Owner ledgers и master SHA; три HOLD не изменились и не получили publication events. Первая независимая подгруппа дополнительно прошла 44/44 RU/EN и 22/22 real detail delivery. Итоговая независимая анонимная проверка всей партии 19:00:55–19:01:17 UTC: **94/94 RU/EN DTO + 47/47 real detail WEBP 1536×1024**, decode/EXIF — PASS, 0 failed; оба итоговых read-only прогона exit 0. Приватные полноэкранные Owner-captures удалены точными путями после фиксации хэшей; исходные безопасные main-only снимки сохранены.

[Серый КИМ-10-50 в каталоге](https://omaverstas.com/ru/catalogue/items/ab0d5138-040e-4c0f-8dbb-640bd196e40d).

## Evidence и граница восстановления

Точный документационный evidence snapshot: `3d8ecabb219d1c8f8af1afed7e10ae76a93f0231`, parent — tested/deployed source `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`. Три вложенных Markdown-снимка побайтно сверены с его Git blobs; последующий документационный commit добавляет только ссылки и фактические контрольные суммы ниже. Его полный SHA и окончательное local/upstream/remote состояние передаются отдельно в handoff, чтобы не создавать циклический хэш.

- [Итоговый релизный evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/RKN-OPEN-SHOWCASE-PASS2-20261117/RKN-OPEN-SHOWCASE-PASS2-20261117-final-evidence.zip) — **207/207 payload hashes PASS** после отдельной распаковки, 208 файлов, 11608321 байт. SHA-256: `00382cdd357681f89713f486297757818ec022e4b2fc3bdfa0e1afb577c900f9`.
- [Публикация первой партии НАП — evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/NAP-FIRST50-AUDIT-20261117/NAP-FIRST50-PUBLICATION-20261117-evidence.zip) — **165/165 payload hashes PASS** после отдельной распаковки, 166 файлов, 58180158 байт. SHA-256: `3cb8ac9e8f5446015baec3cbd16b5ebb48d0fa192a3989054e6dc57c1d2f05e3`.

Root повторно проверил каждый payload hash обоих архивов, безопасные пути/отсутствие дубликатов, три Git blob и неизменные bytes защищённого deployment record / gate.json. Код из архивов при проверке не исполнялся. Старые audit/corrections/checkpoint ZIP не перезаписаны. Секреты, приватные authstate, Owner chrome с адресом аккаунта, signed URL и реальные storage keys в распространяемые payload не включены.

Предыдущий backend ожидает 0079. При проблеме предпочтительны закрытие новых регистраций или `catalogue_only` для затронутой витрины. Downgrade 0080 удаляет только новые режимы/выбор фото и требует повторного явного выбора после возврата функции. Фактический production DB restore требует отдельного решения с точными targets; он не является обычным откатом после новых signup/правок.

Сохранённый изолированный стенд: `http://127.0.0.1:24302`, Mailpit `http://127.0.0.1:28027`; его synthetic volumes/data не сбрасывались. NOT TESTED в этом проходе: physical devices, packaged native runtime, VoiceOver и новая широкая browser/device campaign. Старое независимое R6/R8 evidence не выдаётся за новый прогон.
