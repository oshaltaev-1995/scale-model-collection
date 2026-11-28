# OMA VERSTAS — Ultra Models (ULTRA models) research inventory — 2026-11-22

**Status:** Research-only. No import, no production write, no image generation.

## Headline

- **27 distinct candidate miniature issue codes**: **25 REVIEW**, **2 HOLD**.
- **109 source-specific observations**, **13 source records**, **29 seller SKU/used/discount aliases** kept separate, **14 variant link suggestions** (not duplicate decisions).
- Main one-page seller catalogue (UnoMag) shows 29 listings, **2 used-condition goods** and **27 standard listings**. This is a bounded sample corroborated with Model-Car’s two pages and other retailers. It is **not proof of the manufacturer’s entire historical range**.
- All candidates are 1:43 ready-made miniature releases **per retailer descriptions**, but **none is authenticated by a photo of the original manufacturer packaging**.
- Current OMA database was not accessed; 27 is **not** the number of new cards.

## Research conclusions

1. **Ultra Models ≠ Наш Автопром (НАП)** as catalog brand. Contemporary October 2012 article describes Ultra as a sister/daughter commercial project of «Наш Автопром» (ООО «Феран»), but a separately marketed collection: https://www.gruzovikpress.ru/article/18116-avtobusniy-park-ultra-models-masshtabnye-modeli-avtobusov-laz-695-i-laz-695b/.
2. **ICV Models ≠ Ultra Models.** No cross-brand SKU assumptions.
3. Core families: LAZ-695/695B buses, NATI-A and YA-2 buses, MTB-82D/TBU-1/YTB-3 trolleybuses, ZIL-130 and MMZ-4502 trucks, YAG-5D/YAG-10D/YAG-12 trucks.
4. **Code formats differ.** `UM43-A2/1`, `UM43-A2-1` and `UM43-A2.1` may describe the same model but must retain original seller source spellings. `A001/A002/A003` are abbreviated versions of `UM43-A001/A002/A003` as listed by Ritmonexx; do not silently rewrite data as a maker-authenticated label.
5. **Not SKUs:** `uzUM43...`, `UM43-B002R-X1`, `-X2`, `ultra-mod_...`, `YaG5`, `U130bl`, `UM43-YATB3` etc are kept in a seller-code table; none generates an independent miniature card automatically.
6. **Critical HOLD:** `UM43-A5/2` (two-door YTB-3 body / conflicting retail paint descriptions), `UM43-B004` (beige/red vs blue paint in different stores). Other year/colour/code discrepancies remain REVIEW issues.
7. **Trolleybuses** require an OMA thematic scope check before future import; do not silently delete them.
8. Prototype production dates and miniature release dates are distinct. `1956` and `1958` retail year labels refer to the **prototype claim**, not evidenced miniature release dates. A 2012 review distinguishes early LAZ-695 versions (1957) and LAZ-695B (1958); do not silently overwrite a retailer's year field.

## Bundle files

- `ultra_candidates.csv` / `.jsonl`: full candidate registry + review/hold status.
- `ultra_review_candidates.csv`, `ultra_hold_candidates.csv`, `ultra_hold_and_review_queue.csv`: actionable queues.
- `ultra_observations.csv` / `.jsonl`, `sources.csv`, `ultra_source_coverage.csv`: traceability, source addresses and partial coverage.
- `ultra_merchant_code_aliases.csv`, `ultra_variant_crosslinks.csv`, `ultra_cross_brand_policy.csv`: noncanonical identifiers and relationship checks.
- `ULTRA_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.xlsx`: filterable human-readable workbook.
- `CODEX_TASK.md`, `SOURCE_CAPTURE_METHOD.md`, `VALIDATE_DATASET.py`, `VALIDATION_REPORT.md`, `SHA256SUMS.txt`.

**Do not download, reuse or hotlink shop photos without adequate rights.** Catalog seed descriptions are for identity comparison, not historical claims about a full-sized prototype. No OMA frontend, backend, DB, repository or media was modified during research.
