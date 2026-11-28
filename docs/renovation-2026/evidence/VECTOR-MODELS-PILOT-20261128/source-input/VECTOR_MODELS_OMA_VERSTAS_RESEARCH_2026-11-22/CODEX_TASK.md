# CODEX TASK — OMA VERSTAS / Vector Models — strict READ-ONLY identity audit

**Baseline input:** `VECTOR_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.zip`. It is research evidence, NOT an import batch. Expected: `325` candidate code groups / `275` REVIEW / `50` HOLD / `330` source observations / `4` merchant-only excluded. Source pages 2/7/9 have NO captured rows; do not hallucinate missing entries.

## NON-NEGOTIABLE

- Do not modify any DB (local, staging, prod), fixtures, migrations, catalogue, photos or user data. No imports, generation, deploy, merge, push, publish or even data migrations. Report-only.
- Never assume data availability; if DB or repo is inaccessible, report `DB_UNAVAILABLE` and stop DB-specific conclusions.
- Preserve original raw code (including Cyrillic Р vs P, lowercase v, underscore/dots). Do not overwrite raw with ASCII hint; normalisation is for possible matching only.
- Creator/brand vs donor/prototype: `C` conversions and READY Vector releases must remain separate from NAП/АИСТ/SSM/ClassicBus/СОВА/ModelPro issues even when same chassis or tooling. Confirm manufacturer with original box, provenance, real miniature.
- `KIT` products are distinct object type and outside the ready-made model import queue until site policy is approved.
- No hotlinking or downloading/copying protected store photos into OMA as if rights-free. Current rights contract and same-vehicle colour/body pose must both pass.

## STEP 0: archive integrity and actual baseline

1. Read README, summary, schema, coverage, sources, code crosslinks and hold tables. Run `python3 VALIDATE_DATASET.py` and `sha256sum -c SHA256SUMS.txt` from archive directory.
2. Inspect current actual repository branch, schema and model identity (manufacturer, series, actual release, livery, scale, user collection, images, provenance). Never fabricate production counts or UUIDs.
3. Read-only list current OMA manufacturers/series/entries and verify whether Vector Models exists. Identify models already represented by alternate brand without assuming duplicates.

## STEP 1: each candidate separately

For all `325` rows compute reconciliation status: `EXACT_VECTOR_RELEASE_PRESENT`, `SAME_PROTOTYPE_OTHER_BRAND`, `MISSING_VECTOR_RELEASE`, `CODE_COLLISION_OR_VARIANT`, `OUTSIDE_SCOPE_PENDING`, `DB_UNAVAILABLE`. Every match needs exact model ID if DB available, actual distinguishing evidence, and status.

- Prioritise 4 explicit conflicts: `V9-24` (6213.20/6213.10); `P1-01` (LK-2/LK-1); `VZ-21` vs `VZ-31` (school BAZ); `V6-51-*` (O325 vs O317). Preserve both source labels.
- Compare `V3-51.*`, `V3-54.*`, `V3-20.*`, `V3-31.*`, `V3-32.*`, `V3-04.4`/`V3-05`; do not collapse by first digits.
- Preserve all Cyrillic `Р*` code evidence and cross-check roman P lookalikes before changing any identifier.
- Confirm suffix `-dis`, `-ucen`, `auk` is variant vs damaged/store status. Merchant-only excluded list is not a list of additional factory variants.
- Treat `V2-60` vs `V2-60-61` as a *string prefix collision*, not same model. Treat conversion `C4-22.2` as Vector output on NAП donor, not an NAП factory release.
- For `Ikarus`, Żuk, Nysa, Bogdan, Berliet, Mercedes, tractor, tram and armour mark `SCOPE_POLICY_REQUIRED`, do not remove or import silently.

## STEP 2: source and visual identity gates

For each missing/high-risk release, open the row's `primary_source_url` when available, compare actual photos with prototype/reference and manufacturer carton; distinguish exact body, windows, rear construction, door layout, livery, route signs, special equipment, service marks and scale. Record source links, photo rights, checked or missing evidence. No generated model imagery.

Inspect existing OMA images read-only: show candidate existing asset ID/hash/rights if there is a visually exact donor; otherwise mark `NO_APPROVED_IMAGE` and keep from publish pipeline. Do not reuse another brand's image on basis of prototype name.

## STEP 3: output only into research artifacts, never DB

Produce under a new explicitly named local research folder (not existing production import directory):
- `vector_oma_reconciliation.csv` with source candidate ID/code/raw name, actual OMA IDs or NO_DB, exact-match evidence, status, decision.
- `vector_variants_and_collisions.csv` with paired codes, factory carton proof and visual diff or pending.
- `vector_media_readiness.csv` with rights and exact-livery asset status.
- `vector_scope_decisions_needed.md` foreign prototypes, kits, conversions, tram/armour/tractor.
- `vector_sources_unavailable.md` note 2/7/9 not captured + research plan.
- `REPORT.md` exact read-only tests, git baseline, unresolved, next recommended action.

**Never call a passing row automatically importable; user must separately approve a future write-phase.**
