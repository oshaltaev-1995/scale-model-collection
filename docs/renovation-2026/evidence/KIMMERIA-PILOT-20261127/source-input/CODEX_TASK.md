# CODEX TASK — OMA VERSTAS — Kimmeria read-only catalogue reconciliation

## Inputs & validation

Unpack `KIMMERIA_OMA_VERSTAS_RESEARCH_2026-11-23.zip`, run `python3 VALIDATE_DATASET.py` in the unpacked folder, read `README.md`, `kimmeria_issue_queue.csv` and `kimmeria_scope_queue.csv` first.

## Strict standstill

**Read-only only.** No import, no seed, migrations, DB writes, pushes, commits, deployment, production changes, user-facing edits or image generation/download. Write audit report outputs outside source dataset. If OMA DB is not accessible, output `DB_UNAVAILABLE` rather than invent counts of missing releases.

## Work required

1. Inspect actual repository, schema, maker IDs and any accessible read-only OMA catalog DB; do not assume old import paths or structures. Preserve existing stable model IDs/UUIDs.
2. Treat `Киммерия / Kimmeria` as brand distinct from `Vector Models`, `Kherson-Model` and earlier `Techno Exclusive`. Common tooling or identical original vehicle is **not** a duplicate.
3. Process each candidate with traceable observations. Check exact miniature: prototype, chassis, wheelbase, body/equipment, color/livery, signs, edition and 1:43 scale. For rows with no code, use composite descriptions only as *search hints*.
4. **Do not treat vendor codes as factory articles.** Keep `identifier_namespace`, code case/punctuation, and `identifier_type`. `kim030` and `KIM030` are different products on the same retailer page. `uzkim031` is a seller discount identifier and cannot create a new release. Review all collisions in `kimmeria_identifier_crosslinks.csv`.
5. HOLD means **no publication candidate** until factory packaging, authentic provenance or a second independent source resolves. Inspect `kimmeria_hold_candidates.csv` and all `kimmeria_issue_queue.csv` items; don't silently edit conflicting claims such as retailer prototype year 1968 on ZiL-4331.
6. Validate thematic policy for tram LM-57/K-1, trolleybus KTG-1/SVARZ-TS1, BTR-40, standalone trailer and construction equipment. Do not silently discard from research.
7. For media matching check exact visible execution. Reuse only when legal rights and body, glazing, cabin, chassis, attachments and paint match. Photo at a retailer is not license to download, hotlink or regenerate.
8. Report `EXACT_EXISTING`, `SAME_PROTOTYPE_DIFFERENT_EXECUTION`, `MISSING_REVIEW_CANDIDATE`, `AMBIGUOUS`, `OUT_OF_SCOPE` or `DB_UNAVAILABLE`. Distinguish `possible missing` from evidenced *new* models.
9. Write audit outputs: `kimmeria_db_reconciliation.csv`, `kimmeria_identity_conflicts.csv`, `kimmeria_media_gaps.csv`, `kimmeria_qa_followups.csv`, `kimmeria_execution_report.md`, and a separate coverage gap note for unaccessed Model-Car pages and Ritmonexx 202-item archive.
10. Stop after the audit, require new explicit approval before any catalogue changes.

## Fail-closed

No verified maker code -> provisional. No original packaging -> source trace only. Missing DB -> don't claim novel issues. Retailer year -> prototype seller claim, never model release date. Same casting -> not same miniature release. Discount/used listing -> not new issue. Cross-brand contamination forbidden.
