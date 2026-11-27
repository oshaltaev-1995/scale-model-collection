# CODEX TASK — OMA VERSTAS / Русская миниатюра / reconciliation gate

Role: senior collector-catalogue historian, evidence auditor, careful data release engineer. **Do not import this ZIP.** It is a research candidate set with unverified SKUs.

## Absolute constraints

- Read-only stage. **NO** database writes, remote updates, seed/fixture import, API mutation, migrations, image generation/upload, deployment, push/merge/tag or publication. No branch change unless explicitly approved.
- Read `README.md`, `SOURCE_CAPTURE_METHOD.md`, `summary.json`, `sources.csv`, `rm_base_models.csv`, `rm_candidates.csv`, `rm_article_observations.csv`, `rm_variant_features.csv`, `rm_excluded_misattributions.csv`, `rm_hold_queue.csv`, `rm_cross_brand_provenance.csv` first.
- Preserve research IDs only for matching; they are neither factory articles nor OMA UUIDs. **Manufacturer article remains NULL until authenticated via photo of original box or manufacturer period list.** No invented or synthetic SKU.
- If real database or repository not accessible, report `NOT VERIFIED` and never claim actual count of missing models.

## P0 — get real repo and DB baseline (read-only)

1. Determine exact current checkout, branch, commit, working tree state and actual schema for manufacturers, brands, series, prototypes, collectible items, variants, image provenance and publication status.
2. Read catalogue business rules: whether a no-SKU vintage miniature can have an individual item with external identity slug; check current policy before choosing.
3. Query existing RM and cross-brand candidates without writes; count exact RM maker items, images, missing media and identities. Include Saratov Agat/Tantal/Mossar and SSM/НАП/Modimio for prototype overlap but **never merge them as the same release merely because they share mould or prototype**.

## P1 — verify maker and identity

1. Confirm six base families against actual model/box photographs and maker signatures, especially `ТОО Эллипс`, `РМ`, `Made in Russia 1993`, and GAZ bottom markings. Distinguish fact and collector assertion.
2. For each `rm_candidates.csv` row evaluate same collectible issue vs same historical prototype vs mechanical revision. Do not turn `rm_variant_features.csv` into a Cartesian product of issues.
3. Resolve body and livery: UN GAZ-66 body not reliably described; Aeroflot seems yellow tanker, but exact nomenclature MZ-66 needs box proof. Fire GAZ AC-30(66)-184 vs MZ-66 barrel; UAZ AS-65(452D)-111 vs ordinary 452V fire van.
4. Early UAZ metal vs later plastic cab, wheel mould stages, GAZ serial NXXX, pump cannon/hydrants, tank spare-wheel/bench placement, distinctive mold contours: record variants in technical notes unless supported as standalone issue.
5. **Manufacturer article gate:** Quarantine `М.1375`, `М.1376`, `М.1755`, `М.1756` (merchant IDs), `NXXX` (possible serial). Do not infer new articles or claim official SKU list.
6. Exclude AVC-1.7-66 (other workshop) and K-66 (not made by RM). RM-based police KUNG decals/lightbar appear aftermarket; HOLD pending producer documentation.
7. Verify any exact year separately. 1993–1999 is collector estimate, ~1992 is isolated auction guess; 1979/1985 in seller titles often *real vehicle years*.
8. Source provenance: 43forum/DRIVER and mossarincotex list mirror each other and are not independent factory confirmation. Lviv search indexed, page open 403; AutoHobbi category indexed, web open failed encoding. Mark URLs accessed vs indexed only.

## P2 — image donor matrix, no generation

1. For each unique, evidence-backed missing miniature, select `EXACT_MINIATURE_MATCH`, `EXACT_PHYSICAL_PROTOTYPE_BUT_WRONG_LIVERY`, `HISTORICAL_PROTOTYPE_ONLY`, `UNVERIFIED` or `MISSING`.
2. Do not reuse SSM/Agat/НАП artwork just because it depicts GAZ-66. Museum photorealism must reproduce RM prototype/livery and exact attached body. Re-read current OMA V2/R4 visual contract from actual repo before any later generation.
3. No copying third-party copyrighted photos into OMA; use these sources for provenance and manual reference where rights permit.

## P3 — produce four artifacts, no mutation

1. `RUSSKAYA_MINIATYURA_GAP_REPORT.md`: actual DB counts or `UNVERIFIED`; six families, candidate and HOLD reconciliation, maker history, manufacturer article availability, source evidence, exact missing products, image needs, and all disputed items.
2. `RUSSKAYA_MINIATYURA_MATCH_MATRIX.csv`: research candidate ID, family, true manufacturer, observed body, paint, exact claimed release, maker article confirmed yes/no, existing OMA item ID if any, match type, evidence URLs, disposition, confidence, image gate.
3. `RUSSKAYA_MINIATYURA_HOLD_DECISIONS.csv`: each hold/exclusion/merchant-code conflict, evidence available, missing evidence, result/HOLD and explicit reasons.
4. `RUSSKAYA_MINIATYURA_IMAGE_DONOR_MATRIX.csv`: candidate, verified reference photo, body identity, paint/decals, existing art donor, exact-vs-prototype-only verdict, pending action. Include no new images without later approval.

Run `python VALIDATE_DATASET.py` after verifying SHA256. Counts must match summary; unique IDs; URLs present; all candidates publication-gated. Record source availability and gaps honestly. Provide safe staging proposal, **do not execute it**. Ask explicit separate approval for any import, image work or publishing.

**PASS = evidence-based report, identity and source decisions, actual DB gap count if accessible, zero writes.**
