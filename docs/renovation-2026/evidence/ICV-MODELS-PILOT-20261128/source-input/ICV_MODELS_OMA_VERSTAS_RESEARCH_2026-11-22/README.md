# OMA VERSTAS — ICV Models research inventory — 2026-11-22

## Status: research-only, no import

**134 distinct raw-code candidate groups** extracted from public sources: 100 REVIEW and 34 HOLD. **147 source observations**, 20 source records, 17 non-vehicle or non-ICV products kept in a separate exclusion table, and 53 variant checks.

These are not 134 authenticated manufacturer releases or 134 missing OMA cards. All raw codes remain unverified against original ICV factory box labels. REVIEW means "enough public description to reconcile read-only"; HOLD means "critical ambiguity or no strong source". The OMA repository, database and media library were not accessible and were not modified.

## Research conclusions

- **ICV Models and Ultra Models are different brands**. Ultra is reported historically as a NAП-associated manufacturer; it is not part of this dataset.
- Early ICV used existing donor models for hand-built conversions; sources also describe newer ICV releases as in-house designs. Do **not** infer donor manufacturer for any single SKU without evidence.
- Article suffixes are significant: color, service, region, year and cinema-linked execution can differ. Raw examples `ICV260С` (Cyrillic С), `ICV245А` (Cyrillic А), `ICV172b` (lowercase b). ASCII search hints are not canonical articles.
- Many forum sections were not fully accessible. The 2026 printed *ICV Collector's Guide* has a public sales listing, but its pages have **not** been inspected. This dataset is **partial**. No blanket catalogue completeness is claimed.
- Retailer records may be abbreviated, stale or inconsistent. Historical release date, production run size, metal/resin material, model/box identity and physical body details should be verified case by case.
- Parts, figure, transkits, 2026 book and packaging listed separately in `icv_accessories_separate.csv`; `VIP43.002` is marked as an **other-brand retail category collision**.

## Contents

| File | Purpose |
|---|---|
| `icv_candidates.csv`, `.jsonl` | All code groups with status and URLs |
| `icv_review_candidates.csv` | Candidates for read-only reconciliation |
| `icv_hold_candidates.csv`, `icv_hold_queue.csv` | Ambiguities and explicit missing evidence |
| `icv_observations.csv`, `.jsonl` | Source-granular record of every sighting |
| `sources.csv`, `icv_source_coverage.csv` | Source provenance, methods, incomplete source sections |
| `icv_accessories_separate.csv` | Parts, kits, figurine, book, packaging, external brand |
| `icv_code_variant_crosslinks.csv` | Related article codes, **not** duplicate decisions |
| `icv_cross_brand_provenance.csv` | Brand identity policies |
| `ICV_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.xlsx` | Excel workbook with 10 sheets |
| `CODEX_TASK.md` | Codex instructions, strictly read-only |
| `VALIDATION_REPORT.md`, `SHA256SUMS.txt` | QA and checksums |

## Research source clusters

- ICV catalog forum: `https://forum.dipmodels.com/viewforum.php?f=90` and child categories VAZ, ZAZ, GAZ-21, GAZ-24 and snippet-only sections.
- `https://bechet.su/icv/`, `https://model-car.ru/catalog/builders/icv/`.
- Individual identified ScaleCar pages (in observations) and auction/collector references.
- Accessory catalogue: `https://www.modelcarsheritage.ru/model/icv.php`.

Do not download or republish shop photos without appropriate rights. Do not generate illustrations or production-correct names just from a retailer SKU.
