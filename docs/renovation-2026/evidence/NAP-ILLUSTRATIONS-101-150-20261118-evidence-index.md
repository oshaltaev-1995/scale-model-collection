# НАП 101–150 — evidence index

Base: `5482f4eba8a216cd6025c0d0e98ec760130fcf5d`.
Runtime: `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, schema `20261117_0080`.

[Отчёт](../reports/2026-11-18-NAP-ILLUSTRATIONS-101-150.md) ·
[Пакет](../packages/NAP-illustrations-101-150-20261118.md) ·
[Реестр 50](../data/NAP-illustrations-101-150-20261118/final-wave50-review.json).

Локальный evidence root:
`/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/NAP-ILLUSTRATIONS-101-150-20261118`.
Оригинальный архив предыдущего пакета не перезаписывается.

| Evidence                                                       | Содержание                                                                                            |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `cohort-frozen50.json`, `membership-canonical.json`            | Exact 50 UUID и честная reconstructed-order lineage                                                   |
| `live-inventory-before.json`, `current-originals-receipt.json` | Fresh 549 baseline и 50 exact-key originals / 32 уникальных raster                                    |
| `research/`, `references*/` metadata                           | Фактические URL/photo SHA и квалификация источников; фотографии не generation inputs                  |
| `generation*/`, `prompts/`, `qa/`                              | 71 render, реальные входы, native checksums, отклонения, technical/factual/original-resolution review |
| `publication-guards/`, `publication-guards-history/`           | Fresh exact target guards, сохранённые отказы и обновления                                            |
| `publication/observed-publication-map-final47.json`            | 47 завершённых Owner UI публикаций; не raw HTTP trace                                                 |
| `anonymous-unique47-coverage-v1.json`                          | 94 DTO + 47 actual WEBP, непересекающиеся 30 + 17                                                     |
| `final549-preservation-reconciliation.json`                    | 549 строк, 47 разрешённых transitions, 502 неизменных                                                 |
| `H452c-donor-after-preservation.json`                          | Донор без изменений, target-bound reuse/base_vehicle                                                  |
| `final-runtime-and549-preservation-summary.json`               | Exact runtime, schema и граница истории первых двух                                                   |
| `publication139-protected-witness.json`                        | 140 identities × 4 exact-key GET: 47 новых, 92 прежних и донор; 560/560 PASS                          |
| `final47-readonly-closeout-summary.json`                       | Итог всех финальных read-only проверок, primary exits 0                                               |
| `PAUSE-CHECKPOINT*`                                            | Историческая безопасная пауза, не итоговый статус                                                     |

Новый архив запечатывается после всех проверок. Payload SHA-256 manifest,
file inventory, внешний ZIP hash и отдельная распаковка имеют разные функции;
круговых хэшей нет. Итоговая ссылка и точный snapshot SHA добавляются последним
documentation-only commit.
