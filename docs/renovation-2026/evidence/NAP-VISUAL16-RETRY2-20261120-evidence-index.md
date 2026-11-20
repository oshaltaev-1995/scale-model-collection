# NAP-VISUAL16-RETRY2-20261120 — evidence index

[Отчёт](../reports/2026-11-20-NAP-VISUAL16-RETRY2-20261120.md) · [Реестр16](../data/NAP-VISUAL16-RETRY2-20261120-register.md) · [Референсы20](../data/NAP-VISUAL16-RETRY2-20261120-missing-references20.md).

Материалы: `/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/NAP-VISUAL16-RETRY2-20261120`. Новый delta-пакет, не замена прежнего NAP-FINAL-CLOSEOUT архива SHA `56dd7cdc749a766b47b82fa1c6ee7002cde776464b80664da0087f17463cad7c`.

Scope authorization SHA `a28d381683605ca7e8a7ed6124d4c93b49d7d8637513e5ebf3f49b41cb283737`; final15 pin `1b074b477d5e0cb286f8acd4daa3ec56fa119e07fca3dec3f6f012ba8c4e4eb5`; final ledger `da9d8b618d84ea4e049f0f5a84cd1ba905f8885573dc37503effedc806790c0d`.

| Payload                      | Основной exact receipt SHA-256                                     |
| ---------------------------- | ------------------------------------------------------------------ |
| Anonymous15 consolidation    | `8946fb670646de76d5050dca0299dcedd24e6b5152e02bd06646c6dbd072afca` |
| Registered thumbnail15       | `7ce3f456e9224c81037f00cc19f62c7f9ef34182b1a21a3d3149c479099f4645` |
| NAP549 preservation          | `948a347ca1ee8de6e1ce3b27a03e921c756a0ada69d8eeba91b520c40d2d939c` |
| Other catalogues metadata    | `ae05d0f3a017b0f0818346281aa92167351a8d89ab499852de255f1828030eea` |
| Representative guest browser | `508e9748c76b1b22485543960cac56038f67aaf421c473449c77383e92d6f012` |

В архив войдут все23 native результатов, prompts/precall/input hashes, точные referenced источники/собственные inputs, rejected QA, final reviews,15 Owner receipts, публичные/thumbnail witnesses, before/after сохранность, исходные guest screenshots и точные Git snapshots документов. `source-inventory.json` разделяет source SHA и sanitized payload SHA; URL query/секреты/private account данные исключаются. SHA256SUMS проверяется по отдельной файловой распаковке, screenshots остаются исходными JPEG.

Snapshot/ZIP seal добавляется после коммита: полный SHA берётся из Git, не вводится заранее. Final documentation SHA будет последующим seal и передаётся отдельно от содержимого ZIP.

## Фактический seal

- База: `c2677fe3cb828394b08ba5590b542b9fb2aa1c38`.
- [Git snapshot](https://github.com/oshaltaev-1995/scale-model-collection/commit/1cf38845c6ad12c865710176133a1fc58f40c9fb): `1cf38845c6ad12c865710176133a1fc58f40c9fb`; parent совпал с базой.
- [Скачать evidence ZIP](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-VISUAL16-RETRY2-20261120/seal-v1/NAP-VISUAL16-RETRY2-1cf38845c6ad-evidence.zip) — 172282730 bytes.
- SHA-256 ZIP: `93443bf88cf5a8457e50f809cc81c0a07bb6f68c7120bb29d3d456f64873bfd7`.
- Отдельная распаковка: **1069/1069 payload-хэшей PASS**, **6/6 Git blobs PASS**, **23/23 native masters PASS**, 11 исходных публичных screenshots.
- [Проверка архива и Git blobs](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-VISUAL16-RETRY2-20261120/seal-v1/root-post-extraction-verification-v1.json); [квитанция удаления только временной распаковки](/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/evidence-build-control/NAP-VISUAL16-RETRY2-20261120/seal-v1/extraction-cleanup-v1.json).

Архив содержит снимки шести документов именно snapshot-коммита. Последующий final docs-only commit добавляет только фактический seal в index/report. Его собственный SHA передаётся отдельно после commit/push и не выдаётся за содержимое ZIP. Исторический NAP-FINAL ZIP заново проверен: `56dd7cdc749a766b47b82fa1c6ee7002cde776464b80664da0087f17463cad7c`; он не перезаписан.
