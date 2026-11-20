# AL13 + NAP100 + remainder47 evidence

Editorial/data outcome:148 published /12 HOLD out of160. Actual native NAP results:289 (226+63), including rejected attempts; donor copies/reuse/unused plans are not additional calls.

Artifact source root: `/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/AL-CLOSEOUT-NAP-REMAINDER-20261119`.

- Frozen publication map148: `root-final-publication-map148-v1.json`, SHA `08c4e3edd450b05b95c4a828c37077090b4c133a31b6c421cf061eb400509c34`.
- NAP final snapshot: `ownnap-inventory/final-NAP135-v1/all-nap-history-before.json`, SHA `b114403a11bff1f80d42eae306b6759d2b58c68d8b99aef4eb988f0512107caf`; preservation135/414 PASS.
- AL final snapshot: `al-authority/final-AL13-v1/history17.json`, SHA `c7f1a4c4eb5b999c1c0a418d499546d22e3127959e243749405239c4d50091cf`;13 publications/4 facts/4 untouched donors PASS.
  -40 disjoint anonymous receipts bind148 items,296 RU/EN DTO and148 actual WEBPs,0 failures. Earlier overlapping AL4/AL6 checks are retained as history, not added to totals.
- `final-storage-draft-v2/final148-root-plan-v1/execution/receipt.json`: actual PASS669 exact-object GETs,77 old originals+592 new originals/derivatives; output raw hash `1d860450c724d152ffa70b87ab3e12c35052baa50862f4d95844cd42112fc2b3`.
- Both H7680 comment-limit and GAP012 freshness recoveries preserve original inputs/times, exact single media ID and complete journal; partial snapshots are not final PASS.
- `root-public-screenshots4-v1.json` permits exactly four original JPEG captures. Foreign pixels/HTML are intentionally omitted with source URL/hash/role; own raw/master/input pixels are deduplicated by SHA with path aliases. Quarantine is integrity-only and never final-eligible.

The documentation snapshot precedes archive construction. Archive SHA, extraction/hash totals, exact Git snapshot and normal branch push equality are written in the subsequent external seal below, after execution. No self-referential hash is claimed inside the payload.

<!-- EXTERNAL-SEAL -->

## External archive and Git seal

[Скачать evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/AL13-NAP100-REMAINDER47-evidence.zip).

- ZIP SHA-256: `c876a4dd2b43dc9ed3a4315f557f543c2ef138971825f688907cbd04ad29cdfa`; размер:639587296 байт.
- Точный documentation snapshot: `d06b56e3e286acf9086174dc55097c72f6f29e8b`, parent/base `303e3a274ef53ad3bf6982124900bf16643946ab`. Последующий delivery commit меняет только этот report/index; его фактическая идентичность и local/upstream/remote записываются во внешнем `post-push-git-state.json`.
- Отдельное извлечение: **3586/3586 payload SHA PASS**,3587 ZIP members с checksum-файлом. Все файлы записаны на диск, закрыты и заново прочитаны для SHA; затем ненужные временные копии удалены по одной. Полное распакованное дерево одновременно не удерживалось. Для структурных проверок заново извлечены193 критических файла;738 исходных pixel aliases и три Git blobs сверены.
- [Фактическая квитанция проверки](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/streamed-extraction-v3-verification-receipt.json), SHA `1230f85d90cc7c4762cce2cdcf41bcb5c84c5d740c1d7d43f5ae749b004810cf`; [пофайловый ledger](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/streamed-extraction-v3-per-file-extraction-ledger.json), SHA `df31379b1c7f99e7a9c2a292c9334f1db02c2b782e18b5695d2331d3d8e766ba`.
- [Исполненный bounded verifier](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/verify-evidence-streamed-extraction-v3.py), SHA `79339b3ab3b1e942f42ec760fe97135b101eff7c2d33b7f4e9c12a8587972817`. Он не меняет ZIP/source/production, удаляет только собственные новые временные извлечённые копии после проверки. Эти post-build controls остаются внешними: checksum архива не включается в сам архив.
- Первый full-tree verifier остановился с `ENOSPC` при распаковке335 файлов/506291697 байт. [Первичный лог](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/separate-verification.log) и [точная уборка](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/incomplete-extraction-cleanup.json) сохранены. Удалена только собственная незавершённая `separate-extraction`; архив и исходники не менялись. V2 streamed source был подготовительным; фактически исполнен V3 с закреплёнными корнями. Ошибка диска не обозначается ошибкой payload и не скрывается.
- [Независимая root-проверка критического состава](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/AL-CLOSEOUT-NAP-REMAINDER-20261119/seal-v1/root-critical-membership-check.json), SHA `c6cdec9f2cd1117790cce6ffd7de0f439593fdd995b6313f52798c8404f8d282`:306 scoped native SHA (289 NAP+17 сохранённых AL результатов),148 выбранных мастеров,4 оригинальных screenshots,390 own raster SHA-блобов; секретные поля/URLs не получили исключений из privacy-проверки.
  -58 исторических source-text aliases сохранены byte-exact;11 дополнительных исторических own rasters удержаны отдельно от306 scoped returns. Старые H732v2/H734v2 имеют только metadata-only omission; полного замыкания всех глубоких исторических raster ancestors не заявляем. Это не новые попытки, не текущие final approvals и не подмена старого provider raw-capture.

Публикации:13 AL+92 NAP100+43 remainder=148;12 конкретных HOLD перечислены в отчёте. Локальная проверка пакета завершена; внешняя независимая приёмка ещё не проведена. Production catalogue/media обновлены; application/schema/main/deployment в этом пакете не менялись.
<!-- END-EXTERNAL-SEAL -->
