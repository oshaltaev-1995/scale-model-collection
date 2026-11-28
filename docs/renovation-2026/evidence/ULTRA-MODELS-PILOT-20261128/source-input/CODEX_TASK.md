# CODEX TASK — OMA VERSTAS — Ultra Models read-only reconciliation

## Inputs

Archive `ULTRA_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.zip`. First run `python3 VALIDATE_DATASET.py`. Expect **27 code groups**, **25 REVIEW**, **2 HOLD**, **109 observations**.

## Non-negotiable standstill

Read-only OMA schema/repo and DB inspection **only**. No DB writes (any environment), commits, migrations, imports, seeding, pushes, publication, deployment, automatic image generation, hotlinks, or mutation of media/files other than audit reports. If an actual DB connection is unavailable, report `DB_UNAVAILABLE` rather than manufacturing reconciliation counts.

## Task

1. Verify current brand and product structure from the actual repo/database, do not assume tables or paths. **Ultra Models** must be distinct from **Наш Автопром** despite business origin; also distinct from ICV Models. Preserve existing IDs/UUIDs.
2. Reconcile each `ultra_candidates.csv` row by code and **exact miniature execution**: manufacturer, body/grille, intended year, roof/doors, paint/livery, route signage, edition and packaging. Distinguish a matching prototype from the actual miniature variant. `UM43-A001`, `A002`, `A003` are different executions of MMZ-4502.
3. Search store code variants only as **fuzzy alias hints**, not as manufacturer codes or new miniatures. Never strip punctuation blindly in `UM43-A2/1` vs `-` vs `.`, or `A5/1` vs `A5/2`. Never convert `uz`, `-X1`, `-X2`, or `ultra-mod_` records into new releases.
4. HOLD issues: check `ultra_hold_and_review_queue.csv`; do not propose import for any HOLD until exact packaging/edition evidence resolves conflicts. Preserve original colour/year discrepancies and attach evidence to the report.
5. For trolleybuses, consult existing catalog scope and output `SCOPE_REVIEW` if unsupported. **Do not** silently remove historical road transport from the research file.
6. Cross-check likely overlaps with НАП, ClassicBus, СОВА, АИСТ, SSM, ЛОМО, ICV. Even identical full-sized prototype is **not** automatic duplicate. Model brand / prototype / miniature release / donor or mould are separate entities.
7. Media: record `EXISTING_EXACT_MATCH`, `EXISTING_NEEDS_VISUAL_REVIEW`, `NEEDS_NEW_IMAGE`, `DB_UNAVAILABLE`, or `OUT_OF_SCOPE`; reuse only after exact body/glazing/grille/roof/paint checks. Do not fetch source images without authorization.
8. Write only reports under an allowed untracked audit output location or stdout (do not alter repo). Produce `ultra_db_reconciliation.csv` (`EXACT_EXISTING`, `VARIANT_OF_EXISTING`, `NEW_CANDIDATE`, `AMBIGUOUS`, `OUT_OF_SCOPE`, `DB_UNAVAILABLE`), `ultra_identity_conflicts.csv`, `ultra_media_gap.csv`, `ultra_missing_evidence.csv`, and `ultra_execution_report.md`.
9. Provide evidence-based counts, source blocked list, the number of truly absent releases **only if DB available**, and a recommendation for a later separately approved import. No automatic next phase.

## Fail closed

No box/livery/authentication evidence -> leave provisional. No verified legal image rights -> no media reuse. No actual DB -> no missing/new claims. Merchant availability is not a production/release date. Historical НАП connection is not product-brand identity.
