# CODEX TASK — OMA VERSTAS / Moscow Progress — RESEARCH-ONLY / READ-ONLY

## The boundary is absolute
- DO NOT INSERT/UPDATE/DELETE anything in DB, migrations or fixtures.
- DO NOT IMPORT, PUBLISH, DEPLOY, GENERATE images or hotlink third-party photographs.
- DO NOT create final new catalogue records from the raw research alone.
- Existing UUID, provenance, article exact syntax and image ownership must be preserved.
- Do not invent any manufacturing years, release quantities, scale values, official factory catalogue codes or packaging.

## Steps
1. Run `python3 VALIDATE_DATASET.py`, verify `SHA256SUMS.txt` and document archive/file results.
2. Report actual local repository revision and read-only database schema/access. If DB unavailable, say NOT_CHECKED; do not infer current catalogue from chat history.
3. Reconcile **10 1:43** main candidate groups using exact manufacturer *plus* prototype, form (plastic/metal), scale, body, decals, wheel/packaging details. Report exact UUID where matched.
4. **Do not import Dvigatel** from `progress_dvigatel_not_progress.csv` into brand Progress. Evaluate whether a separate Dvigatel dataset exists in current repo; report only.
5. Check existing `Советские ремейки`, `Саратовская линия`, Тантал/Радон/Агат, АТЭ-1, and all other actual brand/series entries. Protect maker provenance. Distinguish Italian template references A5/A9/A10/A16 from Progress MG article markings. Protect ЗАЗ-966 vs seller label ЗАЗ-968.
6. Hold VAZ-2102 three claimed configurations and 1988 chrome Maserati until original-object/packaging or independent corroboration. Never interpret 'public sale' and 'test batch' as equivalent.
7. Treat technical variants of ZAZ-966 (12 configurations) as descriptions, not automatic 12 catalog records; only propose distinct card when a materially and independently documented *collectible issue* is established.
8. `progress_scope_separate.csv` contains ZIL 1:50, AMO/Stanley kits 1:24 and prototypes. Do not import while current product scope remains 1:43 ready-made.
9. Create reports **in a separate audit folder** (not live database): `PROGRESS_RECONCILIATION.md`, `progress_matches.csv`, `progress_missing.csv`, `progress_duplicates_risks.csv`, `progress_images_needed.csv`, `progress_factory_attribution_questions.csv`.
10. For each conclusion include source URL and observed original research IDs; unresolved -> HOLD; document counts and source gaps. End with NO CHANGES confirmation.

## Required completion note
- Checked repository and current local DB? yes/no with commands and revision.
- Existing exact same releases / potential duplicates / new candidates / unresolved / scale-excluded / images needed.
- No production schema/data/media modified.
