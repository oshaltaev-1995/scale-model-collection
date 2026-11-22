# НАП — Nov22 Owner-reference closeout

22 ноября 2026. **LOCAL PASS по разрешённому content scope:21/21 опубликованы, НАП548/548 с основным изображением;0 пропусков.** Это не релиз приложения и не утверждение о доказанной уникальности всех исторических артикулов.

## Что завершено

Сохранились548 публичных UUID; 527 прежних изображений +21 новое. Отдельный H921 «Огнеопасно» был единственным VISUAL HOLD прошлого прохода, а остальные20 — SOURCE HOLD. Создания/слияния/удаления карточек, исправления каталоговых полей или личных данных нет. [Точный реестр21](../data/NAP-OWNER-REFERENCES-CLOSEOUT-20261122-register.md).

Получен41 native PNG на21 UUID, все41 побайтно равны generator outputs; 1536×1024, opaque, background/clipping PASS. Только финальные21 приняты по фактам; это не визуальный PASS для всех промежуточных41. Own-image/text inputs, foreign photos facts/QA only; без crop/pad/mirror/resample/recolour. Нос влево/умеренный3/4, naturalframe exceptions записаны. Четыре bounded root budget extensions до3 результатов; предыдущее Nov20 разрешение и история не переписаны. Independent означает другого внутрикомандного автора QA, не внешнюю приёмку.

Исправлены точные тенты/кабины NEXT, решётки и комплектация, цвета двух углевозов, хром ГАЗ-4, МАЗ «Геология», транспортный ковш и размер КрАЗ-экскаватора, белобокие колёса/передок Волги, запаска ЗИС-6 и неподтверждённые боковые запаски довоенного ГАЗ-ААА. [Источники и конкретные остаточные metadata caveats](../data/NAP-OWNER-REFERENCES-CLOSEOUT-20261122-source-qualification.md).

## Проверки

| Проверка          | Фактический результат                                                                                                                                                                   |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Owner workflow    | 21 exact item/media/master; отдельно upload/technical approve/select/suitable/explicit publish.                                                                                         |
| Анонимный доступ  | 42 RU/EN DTO PASS, без cookies/Authorization; точные имена и mediaID.                                                                                                                   |
| Производные       | 21 actual detail WebP1536×1024 +21 actual gallery960×640; decode/SHA/noEXIF/XMP PASS.                                                                                                   |
| Миниатюры         | 21 exact registered thumbnail320×213 GET/decode PASS, public eligibility checked; original/list/presign0.                                                                               |
| Публичный census  | 548 уникальных активных публичных UUID, у548 есть primary;6 metadata pages. Old527 bodies не перечитывались.                                                                            |
| Сохранность       | 549→549 protected UUID,528 внеscope raw-row equality включая527 публичных; все sources/aliases/canonical/personal-link aggregates сохранены.                                            |
| История           | Ровно21 новых media/selection/Ownerdecision/publication/history successor; прежняя история сохранена, прежние current selections штатно superseded.                                     |
| Гостевой браузер  | Четыре загруженных representative views: H921RU, P101BEN, H745RU, ЗИС6RU; complete1536×1024, contain, overflow0 при фактической ширине544. Это не новый полный browser/mobile campaign. |
| Helper validation | 22 локальных теста +Ruff/format/compile PASS; root/current SHA/UUID/review pins. Полный backend/frontend/release gate не запускались: application source не менялся.                    |

Анонимный verifier:90 GET (6census+42DTO+42image), thumbnailreader21 exactGET; browser requests считаются отдельно. SQL reads: REPEATABLE READ READ ONLY +ROLLBACK. No bucket/prefixlisting, privateMedia queries, originalbodyreads или SQL/storage writes из readers.

## Операционные ограничения и cleanup

Первый SSH read отказал до выполнения по отсутствующей загруженной identity; восстановлена существующая keychain identity без создания ключей. H2411T после ожидания upload timeout продолжен по точному уже созданному media/nativeSHA; повторного upload нет. Ранние непригодные H553B/H717 SHA заблокированы до effects. Уточнения источников и неверная max2 формулировка раннего provenance шаблона раскрыты отдельно, история сохранена.

Локальный стенд/контейнеры/volumes/синтетические fixtures не создавались; удалять production media или audit graph ради cleanup нельзя. Свои две действующие Owner/guest вкладки закрыты, существующие пользовательские вкладки не тронуты; viewport override не применялся. Опубликованные21 и их production history намеренно сохранены. Изменения других серий не выполнялись; их bodies этим пакетом заново не проверялись.

## Git и runtime

База материалов `13afb4354887f936b06aa2a4c650a7d1b97b313c`; ветка `codex/nap-final-closeout-20261120`. Production application/main `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, schema `20261117_0080`; backend/worker `sha256:d88af148b79df91f48630b5fbb5f9b73c4bf2a97320262cd55298358fdb5c9e8`; edge `sha256:4b912a47b71494aef32b9358bc84e37d52f7a9d6251542f4bde6b3a07183b397`. Protected recordSHA `77bc429d49522c804f65afa03e5db8eb4faf4b7cda204155398cbb915f148f2a` и exact clean checkout/healthy services сверены read-only guards. Main/config/schema/приложение не менялись; **DEPLOY НЕ ВЫПОЛНЯЛСЯ**.

[Evidence index](../evidence/NAP-OWNER-REFERENCES-CLOSEOUT-20261122-evidence-index.md) будет дополнен фактическим snapshot/ZIP seal после snapshot commit. Final docs-only SHA передаётся отдельно; круговой self-hash не заявляется. Новая волна не начата.

## Фактический snapshot / ZIP seal

- База: `13afb4354887f936b06aa2a4c650a7d1b97b313c`.
- [Git snapshot](https://github.com/oshaltaev-1995/scale-model-collection/commit/54d6cc23c0f27f2736aee793142b43c29b5388be): `54d6cc23c0f27f2736aee793142b43c29b5388be`, фактический parent равен базе.
- [Скачать evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-OWNER-REFERENCES-CLOSEOUT-20261122/seal-v1/NAP-OWNER-REFERENCES-CLOSEOUT-54d6cc23c0f2-evidence.zip) — 90 538 500 bytes.
- SHA-256: `486b3dbafbc4b8b8d8fac093c79b2a69974aa7f680c7d3b6d44674dd9f470039`.
- Отдельная root-распаковка: **903/903 payload-хэшей PASS**, **6/6 документов побайтно равны actual Git blobs**, **41/41 native-пар PASS**.
- [Root-проверка после распаковки](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-OWNER-REFERENCES-CLOSEOUT-20261122/seal-v1/root-post-extraction-verification-v1.json) · [точная уборка временного payload](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-OWNER-REFERENCES-CLOSEOUT-20261122/seal-v1/temporary-stage-cleanup-v1.json).

Архив содержит снимки шести документов именно snapshot-коммита. Последующий final documentation commit добавляет только этот фактический seal в report/index; его SHA передаётся отдельно после commit/push. Старые ZIP, исходные41 результата, Owner-референсы и production media/history сохранены. Main/application/schema не менялись.
