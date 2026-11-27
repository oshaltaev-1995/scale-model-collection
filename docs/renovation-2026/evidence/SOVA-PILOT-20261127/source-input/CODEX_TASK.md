# CODEX TASK — OMA VERSTAS / СОВА (Советский Автобус) / evidence-first reconciliation

You are a model-catalogue research auditor and careful read-only database engineer. This archive is RESEARCH, not import payload.
First read `README.md`, `summary.json`, `schema_notes.json`, `sources.csv`, `sova_candidates.csv`, `sova_article_observations.csv`, `sova_hold_queue.csv`, `sova_retailer_only_codes.csv`, and `sova_identifier_crosslinks_to_check.csv`.

## ABSOLUTE GUARDS
- NO write to local, staging or production DB; NO edit, mutation, migration, seed, ingest, image upload or generation, publishing, deploy, push, merge, tag. No background jobs.
- Inspect the actual current OMA checkout and database in read-only mode. If inaccessible, say UNVERIFIED, not PASS. Do not fabricate item IDs, photos, counts or article authority.
- Brand identity **SOVA / Советский Автобус** is distinct from ClassicBus, АИСТ, SSM, ModelPro and Modimio even if a vehicle model shares tooling or same real-world prototype.
- A valid EAN-13 checksum is evidence of barcode-like structure, NOT of factory SKU. Keep `EAN` and `manufacturer_article` as different fields; verify actual package/label before using the latter.
- Retain 12-digit codes as observed and Cyrillic/Latin suffix glyphs exactly. Never guess missing zero/6, or collapse 360003.бк vs 360003BK by normalizer only.
- `DEF*`, `-X1`, `-Z1`, `-OW`, `-KNF` are merchant/shop-variant or discount flags and are NOT separate releases without independent packaging evidence.
- Model colours, bus doors, windscreen, fascia, body, route boards, destination display, markings, articulated-section details and special coachwork all affect issue identity.

## PHASE 0 — BASELINE / read-only
1. Find repo and current branch / commit / clean status, catalogue schema, already imported manufacturers, bus manufacturer and prototype entities, variant model, image provenance and donor rules.
2. Search DB for all SOVA items, SOVA aliases, ClassicBus overlaps and catalogue media; get exact counts with read-only queries or label unavailable.
3. Reconcile prior ClassicBus research package, if present. Cross-brand same tooling is NOT a duplicate by itself.

## PHASE 1 — EVIDENCE RESOLUTION
1. Per `sova_candidates.csv` row, verify original factory article/code/box if possible and released-vs-shop-index. Keep retailer-reported numbers separate from manufacturer code and EAN-13 barcode.
2. Investigate listed high-risk cases in `sova_identifier_crosslinks_to_check.csv` and `sova_hold_queue.csv`. Do not auto-merge similarly named models: 900148/900209, 900261/900537, 900162/900513, older 6900... vs newer 900..., and 900353/900360.
3. Inspect color conflicts 900438, 6900078900056; review 900078300009 and its EAN 6900078900063 cited by foreign retailer. Investigate 800004 versus 6900078800004.
4. Separate 3 levels: collectible SOVA issue, historical real-world bus prototype, tooling/provenance. Distinguish SOVA 900452 Magnoliya from Modimio journal release; same tooling cannot be assumed based on shop comments.
5. Classify Ikarus prototypes (Hungarian design/manufacture, Soviet/Russian operation) against OMA established scope policy. If not specified, flag USER_DECISION_REQUIRED; don't delete or import automatically.
6. Some 2024 individual retailer cards have dated release claims; treat as retailer claims and avoid copying launch dates across the model family.
7. Source independence: Mini sorting pages are one shop, Bechet1/2 same shop, Ritmonexx print ad and catalog one seller, Uraligrushka pages same seller. Do not inflate independent support.

## PHASE 2 — DEDUPE / ILLUSTRATION POLICY
1. For each verified SOVA *issue*, search existing DB for exact brand+issue+variant+code, and separately search equivalent historical prototype across ClassicBus/AIST/Modimio/SSM.
2. Do not reassign a ClassicBus or Modimio donor image to a SOVA product unless exact model painted scheme + body/doors/accessories are established by photographic evidence.
3. For each confirmed gap, report one of `EXACT_DONOR_MATCH`, `PROTOTYPE_ONLY`, `NEEDS_NEW_IMAGE`, `IDENTITY_UNRESOLVED`. Honour latest OMA illustration standards only after reading actual repository.
4. Keep foreign-origin/scope evaluation explicit and non-destructive. Trolleybuses are not buses in taxonomy.

## PHASE 3 — REPORTS ONLY
Generate in research artifacts area (no production or staging writes):
- `SOVA_IMPORT_GAP_REPORT.md`: actual SOVA/ClassicBus DB baseline, research inputs, verified/rejected/review counts, actual missing/duplicates, media missing, coverage and limits.
- `SOVA_MATCH_MATRIX.csv`: 1 row per candidate, raw code, EAN-like flag, actual manufacturer code or blank, source(s), prototype/family, exact variant, DB item UUID (or blank), missing/existing/hold, confidence and image gate.
- `SOVA_HOLD_DECISIONS.csv`: article/color/door/reissue ambiguity, input evidence, needed additional proof, decision and reason.
- `SOVA_CLASSICBUS_TOOLING_MATRIX.csv`: source of tooling vs collectible brand identity, variant, visual differences, donor image gate; mark UNVERIFIED when unproven.
- `SOVA_IMAGE_DONOR_MATRIX.csv`: each *confirmed* missing SOVA candidate with matching illustration candidates and limitations.

Validate SHA256SUMS and run `VALIDATE_DATASET.py`. Include reproducible read-only SQL queries, exact counts and evidence URLs. PASS means research audit and reliable gaps report only; a future import, image creation or publication requires separate explicit approval.
