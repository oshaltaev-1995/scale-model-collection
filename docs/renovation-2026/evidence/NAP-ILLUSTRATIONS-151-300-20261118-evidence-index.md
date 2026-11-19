# НАП 151–300 — evidence index

[Отчёт](../reports/2026-11-19-NAP-ILLUSTRATIONS-151-300.md) ·
[Пакет](../packages/NAP-illustrations-151-300-20261118.md).

Evidence root: `artifacts/renovation-2026/NAP-ILLUSTRATIONS-151-300-20261118`.
Фактический итог: 144 уникальных опубликованных item, 147 events с тремя
revisions, 6 HOLD. Public и protected preservation checks завершены. Archive
seal, отдельная распаковка и Git snapshot завершены.

| Evidence в root | Что подтверждает |
| --- | --- |
| `cohort-frozen150.json`, `membership-canonical150.json` | 150 UUID, позиции 151–300 и честная reconstructed-order lineage |
| `live-inventory-before.json`, `live-history-before.json` | Все 549 metadata/ordered history до первого effect текущих 150 |
| `current-originals-receipt.json`, `current-originals/` | 150 отношений к 127 уникальным старым originals, exact-key bytes/SHA |
| `wave1/`, `wave2/`, `wave3/` source/QA/masters/prompts | Exact-reference facts, собственные inputs, attempts, native copies, producer/peer review |
| `root-approved*.json` внутри каждой wave | Отдельные exact-SHA root approvals; учитывать errata/partial suspensions |
| `wave3/root-approval-erratum-first3-v1.json`, `root-approval-erratum-H978-v1.json` | Старые оценки сохраняются, затронутые exact SHA перестают быть текущим разрешением |
| `wave3/sealed-current50-root-review-index-v18.json` | Закрытый review последней группы: 49 exact-SHA ROOT approvals и 1 final HOLD H921 |
| `wave3/publication-queue-final49-after-progress109-v1.json`, `root-approved-publication-pending38-progress109-v1.json` | 11 уже опубликованных current masters и 38 разрешённых pending rows; только локальная очередь, fresh guard перед каждым UI действием |
| `wave3/qa/H969-H970-deep-skirt-source-erratum-v1.json` | Сохранённое исправление ошибочного shallow-beam направления только для H969/H970, с front/rear/pack source roles |
| `publication-progress-v147.json`, `owner-ui/` | 144 уникальных UI публикации, 147 events, три сохранённые revision chains |
| `publication-guards*/`, `correction-operator-v2-draft/` | Fresh guards, сохранённые отказы, reviewed continuation/revision helpers |
| `public-verification/` | Семь непересекающихся item/media/master witnesses: 144 unique item, 294 DTO, 147 WebP GET; revisions считаются отдельно |
| `evidence-audit/v009-progress147-final/` | Machine ledger150, 355 retained native payload files, 144 current published/root bindings; input/source-role/hash audit с явными retired gaps |
| `evidence-audit/historical-receipt-gap-triage-v1.json` | Три retired QA hash mismatch и два старых input-receipt gaps без переписывания истории |
| `evidence-audit/self-contained-provenance-v1/`, `external-bound-evidence-v1/` | Byte-identical aliases уже использованной внешней локальной provenance; не новые render inputs |
| `evidence-audit/payload-v002-progress104/payload-inventory.json` | Промежуточные 3 584 файла, 1 161 150 592 bytes, 518 external bindings имеют локальные exact-byte aliases |
| `correction-operator-v2-draft/final147-witness-plan-v1/execution/` | PASS all549 reconciliation и 705 protected exact-key GET; root-run receipt 11:52:01–11:53:53 UTC |
| `screenshots/H991-final-public-card.jpg` | Root visual check actual H991 image/card; unrelated Exchange region error не входит в product remediation |
| `STOP-20261119-owner-request.json`, `wave1/STOP-20261119-wave1-resume.json` | Сохранённая STOP history; не итоговый статус после разрешённого возобновления |

Ключевые SHA-256:

- Frozen150: `5993623596a75f0f2784e3b5da1e02b7010aa615d9cbc604264b01ef9690a8c9`.
- Baseline549: `f3b91d92749235a7b0c51a546236b262e23694b3cf645592161484b89df8df89`.
- Before history549: `a7d86ec0c0b9204bb8bbc84c6570897301a7be6438ef5609551804bfcd5ece0e`.
- Final50 review index v18: `88b00c1491ba082c8c7777cfe4b471ec36fff49fa8bd95a06c37369ec19d6f97`.
- Final progress v147: `9e6b4d7f314315f6f8ee72f332049e598805b715926248c735ce2d6f37b13e59`.
- Final ledger v009: `f58dcc1db5ca87c31a41f64e7245cdc1c624bb62978f3d22674695c379f7eede`.
- Anonymous final increment38: `3735208b11aa39fdb4cfbb4d6d3451ed6608e64222bb21d66d10dd4c13de22f9`.
- Root protected runner receipt: `8c33cf1ccc14b543ba30136dc1ec1f8a5c4032a043d893b50594c40b01c87fd4`.
- All549 after: `4a32a05921fafa37090b78dac9974768cdff69bc5baad3aa7e42e37c20ec56e6`.
- All549 preservation: `09a369e2df093affe3fd0c155ff29676fa4cb3eaace73b00d8fdf625b9b7a3d2`.
- Protected exact-key results: `6906ed06dbf5dd7298a1556fb1cda49848cc777c4918ab3cab711b757f8f633c`.
- Payload inventory v002: `fd4633acddc61eb2ab0fad5d9a35cc252723532966a8521f79ac6e95c6ea18d3`.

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
