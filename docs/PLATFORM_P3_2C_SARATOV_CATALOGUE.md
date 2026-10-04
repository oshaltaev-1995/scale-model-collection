# Platform P3.2c — Saratov Catalogue / Historical Production Evidence

## Closure status

P3.2c is **CLOSED** as the focused Saratov domain and curated-data extension inserted between the
closed P3.2 ingestion package and P3.3 matching. It adds typed factory-execution, article,
historical-price, and production evidence without changing the existing 990 Catalogue items or the
optional Collection-to-Catalogue boundary. P3.3 matching has not started.

Alembic `20260901_0016` is additive. No frontend or public Catalogue browser is included.

## Closure verification — 2026-09-01

- The manual development database upgraded normally from `20260831_0015` to `20260901_0016`.
  Alembic reports one head and no pending autogenerate operations. Normalized data-only dumps taken
  before and after the migration are identical for all 990 `CatalogueItem` rows, all 990
  `CatalogueItemSourceLink` rows, and all 161 private `CollectionItem` rows.
- Isolated migration tests pass fresh-base upgrade, `0015 → 0016`, and downgrade/re-upgrade coverage.
  The isolated Saratov acceptance run stages 50 SourceRecords, permits explicit review/apply for 44
  approved candidates, retains six conflicts in review, and verifies 44 Items, 15 Variants, 34
  ArticleCodes, 52 ArticleAssignments, 52 PriceEvidence rows, and 29 ProductionAssignments.
- Backend formatting and lint pass; strict MyPy reports no issues in 38 source files; pytest reports
  249 passed and one intentionally opt-in Mailpit case skipped. That Mailpit case passes separately.
- Frontend formatting and lint pass; 18 unit-test files / 138 tests pass; the localized production
  build succeeds; i18n validation reports 1011 English messages and 1011 Russian translations.
- The existing Playwright regression passes 66/66. P3.2c adds no production frontend behavior.
- The private workbook remains ignored and untracked at its reviewed SHA-256. The backend image
  contains the sanitized manifest and no private workbook. No copied HTML, forum text, or media is
  committed.
- Implementation commits `b9cb03d` and `5c5ed2a` were pushed to `origin/main`. Catalogue ingestion
  was exercised only against isolated automation state; no Saratov rows were applied to the manual
  development database.

## Curated v2 reconciliation — 2026-10-04

The later source-release reconciliation keeps the original P3.2c closure history above intact but
supersedes its v1 manifest as the runtime curation authority. The adapter now uses
`reference/catalogue/saratov-curated-v2.json` and parser `saratov-curated-workbook-2`. The private
workbook checksum and incomplete-source safety boundary are unchanged.

The sanitized v2 manifest contains 52 approved SourceRecords, 15 Variants, 34 ArticleCodes,
52 ArticleAssignments, 52 PriceEvidence rows, and 43 ProductionAssignments. The former six
provisional conflict records were resolved or rejected through explicit evidence rather than
silently inferred. A28, A29, A30, A33, and A43 remain reserved planned numbers and cannot create
CatalogueItems; the manifest explains each one separately from the 52 produced identities. It also
records bounded evidence-source identifiers, reviewed manufacturing lineage, seven lineage-
uncertain candidates, and six rejected candidate identities without including private inventory
facts or copied source material.

The isolated acceptance path stages and applies all 52 approved records and closes the incomplete
batch without creating any reserved-number Item. The verified live result is 1,042 CatalogueItems
and 1,042 SourceLinks. The v1 manifest remains packaged only as historical evidence and rollback
context; absence from either incomplete snapshot never implies deletion.

## Evidence hierarchy and historical rule

Saratov history is preserved as evidence, including contradictions. The evidence order is:

1. original packaging, stamps, inserts, base markings, and surviving factory documentation;
2. curated collector reconstructions, initially the project workbook;
3. independent specialist references such as RCForum and specialist Saratov material.

The private workbook `reference/private/collection-reference.xlsx` was verified at SHA-256
`1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081`. It is approved curated
collector evidence, not a complete factory manifest and not infallible. Its `Коллекция` range
`A5:R163` contains 158 inventory rows beneath 18 columns; `Бывшие` contributes one retained row.
Factory-relevant columns are model, number, colour, article, Soviet price, manufacturer, production
date, box evidence, and notes. Acquisition dates, sellers, purchase amounts, current valuation,
condition/restoration remarks, and personal notes are private and are never emitted by the adapter.

Direct competitor Catalogue databases are not ingestion authorities and were not copied or scraped.
Commercial sources may aid discovery only. A competitor-only fact remains unresolved until suitable
independent verification exists.

## A-number identity and reserved numbers

A documented produced A-number is a strong base `CatalogueItem` identity. The curated manifest
contains 38 approved numbered identities: 35 from the strict workbook-confirmed audit set, plus
independently reviewed A21 and A38 and the supported A41 tooling/production-line identity. A8 and
A17 remain base Items, not Variants, because their dedicated numbers establish factory identity.

A28, A29, A30, A33, and A43 are retained in the manifest-level reserved-number policy. No approved
record may use one of them. Proposed A28, A30, A33, and A43 claims are explicit conflict records;
they create no Item. Numerical gaps are never filled by inference.

Approved unnumbered base identities are explicit curated keys for ВАЗ-2108, ВАЗ-2109, ВАЗ-21099,
ВАЗ-2110, Москвич-2141, and ГАЗ-А. No A-number is synthesized. Газель, ВАЗ-2112, and other late
models remain deferred without sufficiently strong source evidence.

## Variant semantics

`CatalogueVariant` is a documented factory execution of one base Item that lacks its own base
Catalogue identity. It has an optional designation, normalized designation, and one bounded general
execution type: `decoration`, `packaging`, `material`, `bundle`, `transitional`, or `other`.

Decoration does not itself decide identity. A11 Olympic/tampo executions may be Variants; A8 and
A17 are Items. Shade, wear, repairs, restoration, replacement parts, and specimen condition remain
private `CollectionItem` facts. P3.2c deliberately curates only 15 useful documented executions and
does not attempt a tamp/decal or colour explosion.

## Article and historical price evidence

`CatalogueArticleCode` preserves source spelling and is unique only by
`(namespace_key, normalized_code)`. Initial Saratov codes use namespace `saratov`; identity
normalization is trim/NFKC/casefold without transliteration. Cyrillic/Latin distinctions, percent
signs, hyphens, spaces, suffixes, and leading zeroes remain significant in display text.

`CatalogueArticleAssignment` relates a code to one Item and optionally one of that Item's Variants.
One code may serve many Items and one Item may have multiple historical assignments. Relative order
uses nullable positive `sequence_ordinal`; exact dates are not invented. The curated applied set has
34 unique article codes and 52 assignments. Three codes are reused across approved base Items:
`С-СО-51Д` across 12, `С-СО-96Д` in seven assignments across six Items, and `С-СО-119Д` across two.
A19 retains both
`С-СО-98Д` (earlier) and `С-СО-51Д` (later) by relative sequence without fabricated dates.

`CataloguePriceEvidence` is an observation, not an Item price. It stores exact `NUMERIC(20,4)`,
three-letter historical currency, raw source text, optional Item-local Variant/ArticleAssignment,
optional historical period, and permanent source fact identity. Soviet observations use `SUR` and
retain strings such as `3 р. 50 коп.`; they are never converted to RUB. The initial manifest has 52
price observations. Repeated and contradictory observations can coexist, and no article-to-price
rule exists.

## Production and manufacturer history

`CatalogueItem.manufacturer_id` remains the required primary/reference manufacturer used by the
existing Catalogue display. `CatalogueProductionAssignment` additively records a real
manufacturer/factory and role: `designed_by`, `tooling_owner`, `produced_by`, `assembled_by`, or
`other`. It may target a Variant, carry relative order, and retain an optional historical period.

ПО “Тантал”, АО “Тантал”, Радон, Агат, Аргон, УАЗ, and ГАЗ remain distinct. “Saratov” is not a fake
manufacturer, and `CatalogueSeries` is not misused as a cross-manufacturer umbrella. The initial
manifest has 29 production assignments, including evidence-backed UAZ/GAZ participation where it
explains a Saratov-developed/tooling lineage. Transfer or different packaging does not create a new
Item. Independently produced ГАЗ-14 and broad GAZ/UAZ/Elekon catalogues remain out of scope.

## Source, adapter, staging, and provenance

The source key is `saratov.project-curated-workbook`; adapter key is
`structured-file.saratov-curated-workbook`; parser version is
`saratov-curated-workbook-1`. Every snapshot is incomplete, so absence never means deletion. When
the private workbook is present, its exact bytes provide the snapshot hash and must match the
reviewed SHA; parsing still uses the sanitized manifest. A deployment without the workbook uses the
same versioned manifest as an explicitly warned incomplete fallback.

`reference/catalogue/saratov-curated-v1.json` is compact factual curation, not a private-inventory
export. It holds stable base/Variant/fact keys, workbook row numbers, factual articles/prices,
reviewed production relationships, and verification references. It contains no seller, acquisition,
valuation, condition/restoration, personal note, copied page, prose archive, or media.

The adapter emits 50 SourceRecords: 44 approved Item candidates and six intentional conflicts.
Facts follow the normal Source → Batch → SourceRecord → typed candidate → review → explicit apply
flow. Apply creates Item, Variant, ArticleCode, ArticleAssignment, ProductionAssignment, and
PriceEvidence in dependency order inside the record transaction, then advances SourceLink and audit
state. Each nested fact is unique by `(source_record_id, source_fact_key)`. A changed external claim
stages drift/conflict and never silently overwrites workbook evidence.

Current retained conflicts cover A18/A27 ambulance identity, A20/Skif bundle identity, and proposed
A28/A30/A33/A43 identities. Leaving those records in review is the correct result.

The host-authorized operator workflow remains explicit and per record:

```bash
docker compose exec backend uv run smc-catalogue saratov-source-bootstrap \
  --operator ops/saratov-curation
docker compose exec backend uv run smc-catalogue ingestion-request SOURCE_UUID \
  --request-key p3.2c:saratov:RUN_ID --operator ops/saratov-curation
docker compose exec backend uv run smc-catalogue batch-summary BATCH_UUID
docker compose exec backend uv run smc-catalogue approve-create RECORD_UUID \
  --operator ops/saratov-curation
docker compose exec backend uv run smc-catalogue apply RECORD_UUID \
  --operator ops/saratov-curation
```

Incomplete-source status intentionally prevents P3.2b clean-create bulk approval. A reviewer must
inspect and approve each curated Saratov Item candidate; conflict records cannot be approved as
creates.

## Optional Collection and P3.3 boundary

`CollectionItem.catalogue_item_id = NULL` remains complete, supported Collection Core state.
Unsupported ГАЗ-14, Elekon, or any other physical model can be created, edited, searched, imported,
exported, and retained without Catalogue data. P3.2c does not copy Catalogue facts into private
Items and does not export the historical Catalogue graph in a personal backup.

Future P3.3 may treat exact A-number plus Saratov context as strong and a reviewed exact Variant as
strong. Item + article + corroborating historical context may be useful. A reused article
(`С-СО-51Д`, `С-СО-96Д`, or any other), decoration word, manufacturer alone, year-derived era, and
fuzzy name resemblance are unsafe alone. No matching is implemented here.

## Future Catalogue UX constraints

The internal evidence graph must remain invisible unless useful: image-first cards, one obvious
“Add to collection” action, clear CatalogueItem-versus-physical-copy language, visual Series/group
shelves, owned/total only with a reliable denominator, progressive metadata disclosure, and an easy
“Report an error” path. Normal collectors should not need to understand ingestion, provenance, or
matching internals. Catalogue media requires known rights/provenance. No UI or media is delivered by
P3.2c.

## Deferred scope

Deferred: exhaustive tamp/decal and colour variants; inferred prices, dates, manufacturer boundaries,
or fuzzy reconstruction; full GAZ/UAZ/Elekon/Soviet industrial catalogues; weakly sourced Gazelle or
late models; public Catalogue UI; Catalogue media; and all P3.3 matching.
