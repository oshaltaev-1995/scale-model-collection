# CODEX TASK — OMA VERSTAS — ICV Models read-only reconciliation

## Inputs and expected checks

Research artifact `ICV_MODELS_OMA_VERSTAS_RESEARCH_2026-11-22.zip`. Expected: **134** raw article groups, **100 REVIEW**, **34 HOLD**, **147** observations, **17** accessory/excluded items. Run `python3 VALIDATE_DATASET.py` before any repo examination.

## Strict standstill

**READ-ONLY ONLY:** no DB writes local/staging/prod, migrations, import, commit, push, deploy, publish, photo generation/download or modification of catalogs. Do not repair code or UI in this task. If repo or database cannot be accessed: say `DB_UNAVAILABLE` or `REPO_UNAVAILABLE`; do not invent findings.

## Work to perform

1. Detect live repository schema and actual manufacturer/collection distinctions (do not assume path). Find existing **ICV Models** identity, possible aliases, and examine importer constraints without edits.
2. For each row in `icv_candidates.csv`, match against actual catalog using raw code first, then ASCII search hint as *fuzzy lookup only*, then exact miniature execution. Respect first-party owner/UUID preservation. Never use `numeric_stem_research` alone as unique key.
3. Report one of `EXACT_EXISTING`, `VARIANT_OF_EXISTING`, `NEW_CANDIDATE`, `AMBIGUOUS`, `OUT_OF_SCOPE`, `DB_UNAVAILABLE` **with evidence and record IDs**. Do not claim counts absent a database query.
4. Separate levels **prototype** (e.g., GAZ-24), **miniature release** (ICV raw article, livery, body, film, date), and **donor/provenance** (some early conversions). Two ICV codes sharing GAZ-24 body are not automatically duplicates; ICV is never merged into Ultra Models or donor IST/DiP by visual similarity.
5. HOLD queue: validate Cyrillic C/A, lowercase suffix and OCR/store mistakes against original boxes or manufacturer/dated enthusiast threads. `ICV051G` is listed as a four-model set — no child SKU creation. `ICV264` has two registration numbers in a forum topic — no automatic creation of separate variants. `ICV279` name CHАРЗ-274 / CHАРЗ-А274 requires comparison.
6. Do NOT import accessories, catalog books, packaging, figurines, ICV030TK/ICV033TK transkits or VIP43.002 as ready-made 1:43 vehicles.
7. Image coverage: locate existing eligible photos/illustrations via exact model and execution. Define reuse only where visible body, cabin, lights, year, signage and colour match. Do not use merchant photos without license; no hotlinks. Report `NEEDS_NEW_IMAGE`, `EXISTING_MATCH_REVIEW`, or `NOT_CHECKED`.
8. Produce **reports only** at allowed audit/report path (or as stdout if read-only filesystem): `icv_db_reconciliation.csv`, `icv_identity_conflicts.csv`, `icv_media_gap.csv`, `icv_pending_evidence.csv`, `icv_execution_report.md`. No source or DB code modifications.
9. Provide inventory counts, blocked sources, release confidence and a go/no-go recommendation for any *future* human-approved import. Publication remains prohibited without explicit further authorization.

## Fail closed

No valid original article + execution evidence -> HOLD. No actual DB -> DB_UNAVAILABLE. No verified image permissions -> no merchant images. Seller quantity/presence is not proof of release date. Respect copyright and collection policy.
