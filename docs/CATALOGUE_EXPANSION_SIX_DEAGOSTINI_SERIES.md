# Catalogue expansion — six DeAgostini series

Status: **LOCAL CANDIDATE VERIFIED**, 2026-10-23. This package is based on local portability
candidate `e2216e7` on branch `codex/catalogue-six-deagostini-series`. It has not been pushed,
deployed, or applied to production.

## Bounded result

The owner workbook
`OMA_AL_six_series_research_seed.xlsx` (SHA-256
`4bb21c1fc50ff8573866fa10f0600d17e72171c4459a01537520d95600b3f60a`) is research input, not
an import file. `reference/catalogue/deagostini-six-series-v1.json` is the reviewed normalized
authority. It pins every target series, release identity, operation, source, status, reason,
existing UUID and original series/issue value required for rollback.

| Series | Researched | Existing | Reassigned | Created | Deferred candidate rows | Final |
|---|---:|---:|---:|---:|---:|---:|
| Автолегенды СССР — Лучшее | 148 | 0 | 0 | 148 | 0 | 148 |
| Спецвыпуск «Спорт» | 9 | 9 | 9 | 0 | 0 | 9 |
| Милиция СССР | 11 | 11 | 11 | 0 | 0 | 11 |
| Автолегенды СССР и Соцстран | 133 | 133 | 133 | 0 | 0 | 133 |
| Спецвыпуски | 4 | 4 | 4 | 0 | 0 | 4 |
| УАЗ на службе | 10 candidate rows / 8 numbered releases | 0 | 0 | 8 | 2 | 8 |
| **Total** | **315 candidate rows / 313 releases** | **157** | **157** | **156** | **2** | **313** |

The 133 `Соцстраны` releases already existed as issues 151–283 of the 310-record main series. The
nine Sport, eleven Militia and four general specials also existed there. They move by their exact
UUID; media, provenance and user links are therefore preserved. The three taxi specials remain in
the main series. Its post-reconciliation composition is 153 records: numeric issues 1–150 plus
three taxi specials. No schema migration is needed because one CatalogueItem already has exactly
one `series_id` and each moved release has one unambiguous destination.

The 42 initially blank «Лучшее» names were read from the official schedule covers and corroborated
against collector indexes where available. The manifest contains no invented `Выпуск №…` title.
Primary research references are the [official Best schedule](https://cars.deagostini.ru/ussr-best-grafik),
[Car43 index](https://car43.su/grafik_avtolegendi_best.html),
[SModels comparison](https://smodels.kz/grafics/comparison.php?journal=all), the
[official UAZ announcement](https://www.deagostini.ru/blog/uaz-na-zlushbe.html) and the
[current UAZ collection page](https://www.deagostini.ru/kollekcii/modelizm/avtolegendy-sssr-uaz/).

## Explicit gaps

- UAZ issue 1 is the Martorelli identity and issue 2 is Elbrus, but the official statement and a
  collector list disagree about which issue owns three colour executions. Only one colour-neutral
  base identity per numbered issue is created. Two extra candidate rows remain deferred pending
  original magazine/blister evidence.
- Militia issues 6 and 7 retain their existing canonical titles and stable UUIDs. Series membership
  is established, while the exact `УАЗ-452А/В` and `ГАЗ-24/24-10` execution remains marked
  `review_required` in provenance.
- Seller SKUs were not promoted to publisher article numbers.

## Reconciliation and rollback contract

`smc-deagostini-six-series` is confirmation-gated. It validates the 313-release bound, creates six
deterministic series identities, creates only the 156 absent rows, reassigns the 157 existing UUIDs,
and records one disabled source, closed ingestion batch, immutable source record and item-source
link per release. A second apply is a no-op. Rollback restores every previous `series_id` and issue
value, deletes only newly created identities without dependents, and refuses to proceed if a new
identity has gained user/media dependencies. Managed logo rows are disabled rather than deleted.

The cycle was exercised against the isolated verified 1,042-item database copy:

- dry run: 6 series / 156 create / 157 reassign / 313 provenance rows;
- apply: 1,198 total items, 153 remaining in the main series;
- second apply: 313 already applied, zero changes;
- rollback: 1,042 items, four series and 310 main-series records restored;
- final reapply: exact six-series counts restored;
- 228 existing CatalogueMedia relationships to reassigned identities survived the cycle;
- a controlled CollectionItem link to a moved UUID survived rollback and reapply, then the local
  test row was restored to its original reference.

The six owner-generated PNG originals are unchanged. Exact checksums and deterministic series
targets are appended in `reference/catalogue/catalogue-navigation-logos-v3.json`. The local
append-only workflow retained original bytes and generated only display WebP derivatives in the
isolated object store. It did not create vehicle illustrations or touch `CatalogueMedia`.

## Publication and verification

`complete-reviewed-series-v1` is unchanged. Creating a complete issue registry does not publish an
image cohort. Local API verification found zero publicly selected images for the Militia series
even though moved identities retain internal approved media. New records have no media.

- backend focused Catalogue/media slice: 42 passed, two existing Starlette deprecation warnings;
- new manifest tests: 4 passed;
- frontend Catalogue unit slice: 48 passed across ten files;
- source-controlled Catalogue browser regression: 11 passed, including all ten DeAgostini cards;
- Ruff and focused strict mypy: passed;
- Alembic head remains `20261023_0061`; this package adds no migration;
- local real-browser checks: RU/EN, light/dark, 1440×900 and 390×844; ten DeAgostini series cards,
  six new managed logos, no horizontal overflow or application console errors. The development
  PWA health probe receives a known local-only HEAD 405, so visual captures stubbed that health
  response; production HEAD health was not touched by this package.

Screenshots are under `artifacts/catalogue-six-series/`. Public media, production data, production
storage, user collections, the illustration planner and the Elecon scope were not modified.
