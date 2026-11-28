# CODEX TASK — OMA VERSTAS / «Наши Грузовики» — evidence-first reconciliation

Role: careful model-collector researcher + read-only catalogue-data auditor. The ZIP is **not** a ready import batch.

## ABSOLUTE SAFETY / SCOPE

- No writes to ANY DB (dev/staging/prod), no migrations, ingest, changes to model registry, image uploads, generation, publishing, deployment, push, merge, tag, or destructive cleanup. All catalog actions are report-only.
- Do not assume repo path, active branch, schema, already existing models, DB connection, or existing image stock. Inspect actual checkout + services; if unavailable, mark `NOT_VERIFIED` rather than fabricating PASS.
- **Brand issue identity:** «Наши Грузовики» / `TR####` vs DeAgostini «Автолегенды СССР. Грузовики», MODIMIO, АИСТ, SSM, LOMO, ModelPro etc. One historic prototype can have MANY collectible releases. Do not conflate by chassis alone.
- Original manufacturer SKU is NOT proven by carton: `manufacturer_article_verified` stays empty until visual factory proof. Never promote store code (e.g. Uraligrushka `2379`) or MM93 `nashi-gruz_TR*` to factory SKU.
- `TR1029` is an **unresolved sequence hole**; it is NOT among 45 candidates and must NEVER become a blank/artificial model.
- `first_sale_date_as_collector_claim` derives from an enthusiast chronology, not factory manufacture date or confirmed official date. Do NOT turn into vehicle production year.
- DO NOT read/use/mirror copyrighted seller photographs as rights-free illustrations. Resolve permissions and follow current OMA licensing contract.

## STAGE 0 — FILE AND DB BASELINE

1. Read `README.md`, `summary.json`, `schema_notes.json`, `sources.csv`, `ng_candidates.csv`, `ng_article_observations.csv`, `ng_hold_queue.csv`, `ng_merchant_only_identifiers.csv`, `ng_cross_brand_reconciliation.csv`.
2. Run `python3 VALIDATE_DATASET.py` and `sha256sum -c SHA256SUMS.txt` after entering archive directory. Verify exact 45 rows with one missing code TR1029, 37 REVIEW and 8 HOLD; date chronology check must not assume code order.
3. Inspect current git tree/commit and actual OMA catalogue structures; identify manufacturer, series, release, physical prototype, variant, media and source-evidence schema, supported batch-import workflow. READ ONLY.
4. Read-only audit current OMA DB and existing prior research ZIPs when available: AIST, ClassicBus, SOVA, LOMO, DeAgostini, MODIMIO and SSM. No invented counts/IDs.

## STAGE 1 — MODEL-BY-MODEL VERIFIED GAP AUDIT

For EACH of 45 rows: compare `brand + product code + exact physical model + livery + accessories` against actual DB. Classify `EXACT_BRAND_RELEASE_PRESENT`, `SAME_PROTOTYPE_DIFFERENT_RELEASE`, `MISSING_BRAND_RELEASE`, `IDENTITY_UNRESOLVED`, `OUT_OF_SCOPE`, `DB_UNAVAILABLE`. Never claim all 45 are net-new.

High-priority holds: `TR1007` milk-tanker colour, `TR1011` heater vs fire truck taxonomy, `TR1022` MAZ-200/205 chassis, `TR1025` conflicting MAZ-5551 livery, `TR1031` Ural-4322/43223/НЗАС-4211, `TR1032` ZIL-4321/4331 and OdAZ body, `TR1040` medical designation / 157 vs 157K, `TR1042` tipper vs flatbed description. A missing code or disputed variant cannot be filled by guesswork.

- `TR1035` PMZ-1 / ZIS-11 and `TR1036` PMZ-2 / ZIS-5 share prototypes with the prior LOMO research. Keep different physical brands as DISTINCT issues. Historical tooling provenance (claimed MODIMIO relationship) requires evidence, not assumptions.
- `TR1001`, `TR1007` have likely DeAgostini prototype overlaps, including milk tanker series issue #13, with a different livery. No cross-brand reuse without exact visual match.
- TR1036 (2019-01-19 per source) chronologically predates TR1023 and TR1035 — do not derive release order from code suffix.
- Merchant variants: Uraligrushka numeric IDs, MM93 shop prefix, replacement Maestro tyres or display boxes (TR1002) MUST NOT be new factory releases.

## STAGE 2 — MEDIA AND DONOR GATES

For each confirmed gap, enumerate candidate images already in OMA by actual object ID. Define image decision `EXACT_ISSUE_IMAGE`, `EXACT_VISUAL_DONOR_WITH_PROVENANCE`, `PROTOTYPE_ONLY`, `NEW_IMAGE_NEEDED`, or `UNKNOWN`. Never promise an illustration donor solely by model/chassis. Don't generate images at this stage.

## STAGE 3 — REPORTS ONLY

Write outputs only in a **new research-artifacts folder**, not in production datasets / DB:
- `NG_IMPORT_GAP_REPORT.md` — audited repo branch/HEAD, real DB baseline counts, missing/present/conflict cases, images, limits.
- `NG_MATCH_MATRIX.csv` — 45 rows, code, source evidence, normalized title, exact body/livery, original manufacturer SKU status, DB item UUID if observed, result and reasoning.
- `NG_HOLD_DECISIONS.csv` — the 8 research HOLD rows plus any newly discovered evidence conflicts, with proof needed and disposition.
- `NG_MERCHANT_IDENTITY_MATRIX.csv` — map shop-only numbers to TR, keep source and distinguish uncertain crosslinks.
- `NG_IMAGE_DONOR_MATRIX.csv` — one row per confirmed missing issue, exact media UUID, license status and image gate, or UNVERIFIED.
- `NG_CROSS_BRAND_PROTOTYPE_MATRIX.csv` — distinction release/scale/tooling/variant between NG and DeAgostini/MODIMIO/LOMO/SSM/AIST.
- `NG_UNRESOLVED_SEQUENCE_REPORT.md` — TR1029 remains unresolved, unless actual external photographic proof is found.

Include read-only SQL or reproducible query methodology for real counts. Finish at reports-only with clear `PASS_RESEARCH_AUDIT` or `BLOCKED` based on database access; actual import/publication requires explicit separate authorization.
