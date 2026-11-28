# OMA VERSTAS — Vector Models / research catalogue 1:43

Snapshot: **2026-11-22** · **RESEARCH ONLY / NO IMPORT / NO PUBLISH**.

## Collected

| Metric | Count | Meaning |
|---|---:|---|
| Catalogue-code groups | **325** | NOT equal to unique boxed manufacturer releases or net-new OMA cards |
| REVIEW | **275** | Mention found, identity still needs checks |
| HOLD | **50** | Contradictions, Cyrillic homograph, incomplete variants, kit/formats |
| Source observations | **330** | 300 from six MCH page excerpts + 30 additional retailer/detail mentions |
| Kits | **4** | Separate list, never mix with factory-finished models |
| Conversions flagged by C-prefix | **2** | Source can use a donor from another brand; never automatically merge |
| Merchant-only excluded | **4** | Damaged, auction and shop-internal codes do not create factory releases |
| Crosslinks | **18** | Hypotheses requiring manual comparison, not merges |

## Research coverage: important limitation

ModelCarsHeritage lists **nine pages** for Vector Models; in this session we could transcribe **pages 1, 3, 4, 5, 6 and 8**, 50 rows each. Page **1 was captured from a search-index excerpt**, not a full-page fetch. Pages **2, 7, 9 could not be opened**, and remain explicitly NOT_CAPTURED. We make **NO claim** that 325 is the complete lifetime catalogue. Source `sources.csv` and `vector_catalogue_page_coverage.csv` describe this precisely.

The store Mini-Koleso indexes ~808 Vector product listings (including damaged/used/store IDs), **not a verified number of unique released factory models**. We only added evidence-based snippets from that store, not 808 invented rows. The maker's own site provides a materials legend, **not a checked factory-level article inventory**.

## Manufacturer taxonomy (official site)

- `V`: metal body
- `P`: plastic body
- `W`: enhanced models with interior lining
- `C`: conversions
- `Z`: subsidiary Zero output

The catalog also contains `PZ`, `VZ`, `K`, `CZ`, `MB`, `KM`, Cyrillic `Р` and lower-case `v` identifiers which are **not automatically reconciled** with the official basic legend. Do not infer an official article code from the prefix alone.

## High-priority collisions

1. **`V9-24`** Russian label 6213.20 vs English 6213.10.
2. **`P1-01`** Russian LK-2 vs English LK-1.
3. **`VZ-21`/`VZ-31`** two school BAZ-2215 entries.
4. **`V3-51.4-dis`** suffix may indicate discount/condition, not boxed variant.
5. **`V6-51-3` through `V6-51-5`** described as Mercedes O325 by Mini-Koleso while MCH `v6-51` is O317; do not forcibly merge.
6. **`PZ-43_0`** underscore-suffixed code from secondary catalogue; not proven factory code.
7. **`V2-60` vs `V2-60-61`** completely different prototypes; string-prefix similarity is not duplicate evidence.
8. **`C4-22.2`** Vector GAZ-93B conversion on НАП donor, separate from NAП issue and other GAZ-93B issues.
9. Cyrillic `Р` in a page-8 code must remain as originally published; ASCII search hint is for comparison only.

## Scope

The set intentionally retains Ikarus, Nysa/Żuk, Tatra, BAZ/Bogdan, some non-Soviet buses, a tram, armoured vehicles and a tractor with scope flags. Do not silently remove or add new site categories; issue a separate policy decision.

## Included files

- `vector_candidates.csv` / `.jsonl` — investigated code groups, identity fields and source URLs.
- `vector_observations.csv` / `.jsonl` — each directly traceable observation.
- `vector_review_candidates.csv`, `vector_hold_candidates.csv`, `vector_hold_queue.csv`.
- `vector_kits_separate.csv`, `vector_conversions_separate.csv`, `vector_merchant_identifiers.csv`.
- `vector_code_variant_crosslinks.csv`, `vector_cross_brand_reconciliation.csv`.
- `vector_catalogue_page_coverage.csv`, `sources.csv`.
- `VECTOR_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.xlsx` — working Excel with source links.
- `CODEX_TASK.md`, `SOURCE_CAPTURE_METHOD.md`, `schema_notes.json`, `summary.json`, `VALIDATE_DATASET.py`, `VALIDATION_REPORT.md`, `SHA256SUMS.txt`.

**All rows are suggestions for read-only reconciliation, not a ready-to-import batch.** No manufacturer box/SKU proofs, rights-cleared catalogue photos or live OMA database results were obtained.
