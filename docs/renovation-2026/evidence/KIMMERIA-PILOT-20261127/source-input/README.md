# OMA VERSTAS — Kimmeria / «Киммерия» — research inventory (2026-11-23)

**RESEARCH ONLY — NOT IMPORT-READY.** Factory labels, collector packaging, production chronology and current OMA DB NOT inspected.

## Scope and numbers

- **151 research candidate groups**, **105 REVIEW**, **46 HOLD**; **154 page-specific observations**; **26 source pages with observations**.
- **37 observations with probable retailer/stock codes** (incl. 1 excluded used/discount entry), **22 entries requiring thematic policy**, **4 code similarity hints**; no automated merges.
- Grouping is deliberately conservative: identical code within same retailer namespace groups together; different source namespaces and missing codes do not get silently collapsed. Counts are **not** distinct factory miniatures, not new OMA cards.

## Primary sources

1. ModelCarsHeritage Kimmeria catalogue: https://www.modelcarsheritage.ru/model/kimmeriya-kimmeria.php — source-catalogue descriptions and codes, about 37 listings captured.
2. Model-Car catalogue: https://model-car.ru/catalog/builders/kimmeria/ — 1/8 pages plus an older cached page 4: `?PAGEN_1=4`.
3. Mini-Koleso selective archive pages, e.g. https://www.mini-koleso.ru/catalog/27/101/ and https://www.mini-koleso.ru/catalog/250/71/ — K-style articles and `MKa`/`MKN`/`mkaut` merchant codes.
4. Historical and manufacturing background: https://bechet.su/statty/kimmeriya/ ; https://formula143.org/brands/kimmeria/ ; https://modelcars.mbeck.ch/model.php?id=UA&image=aflag_UA.gif&lang=e&mode=tour&num=0&type=welt
5. Ritmonexx manufacturer archive https://ritmonexx.ru/manufacturer/kimmeriya-13 shows **202 archived retail products**; this is *not* an enumerated item list, and no fabricated 202 rows were added.

## Brand and identity rules

- Kimmeria began in Kherson from Techno Exclusive roots; Vector Models and Kherson-Model are **separate final brands**, even if shared workshop history and similar model castings.
- Maker identity, prototype, finished mini variant, tools/donor, color/livery and retail merchant codes are separate metadata fields.
- `K-...`, numeric or `MTC-...` catalogue code, `KIM`, `KMR`, `kim`, `MKa`, `MKb`, `MKN`, `mkaut` are **retailer-published values, not authenticated maker articles**. Do not infer a serial taxonomy or automatically expand gaps.
- `kim030` (MAZ-205 diorama) versus `KIM030` (ZiL-131 refuse truck) is a real catalog collision risk. Preserve case and source namespace.
- `uzkim031` is a discount/condition code, not an independent model. It is present in observations, `kimmeria_excluded_conditions.csv` and merchant-code mapping, and **not counted as a candidate or eligible for import**.
- Kimmeria miniature manufacturing technique differs across background sources (galvanoplasty/metal vs resin). Verify the specific model and year; do not replace source assertions silently.
- Prototypes in military, tram, trolleybus, trailers, construction, 1:24 or exceptional transport require scope decisions. 1:24 was **excluded**.

## Files

- `kimmeria_candidates.csv` / `.jsonl`: all bounded candidate research groups and conservative status; no OMA DB matches claimed.
- `kimmeria_review_candidates.csv` / `kimmeria_hold_candidates.csv`: status split.
- `kimmeria_observations.csv` / `.jsonl`: exact page-level audit trail; retailer years describe **claimed full-size prototype years, not release years**.
- `kimmeria_sources.csv`: URLs and measured coverage; `kimmeria_merchant_identifiers.csv`: seller identifiers.
- `kimmeria_scope_queue.csv`, `kimmeria_excluded_conditions.csv`, `kimmeria_identifier_crosslinks.csv`, `kimmeria_issue_queue.csv`: semantic and policy audit queues.
- Excel: `KIMMERIA_OMA_VERSTAS_RESEARCH_2026-11-23.xlsx` (11 filterable tabs).
- `CODEX_TASK.md`, `SOURCE_CAPTURE_METHOD.md`, `VALIDATE_DATASET.py`, `VALIDATION_REPORT.md`, `summary.json`, `SHA256SUMS.txt`.

**No photos downloaded**. No reuse rights assumed; no OMA backend/frontend/database modified.
