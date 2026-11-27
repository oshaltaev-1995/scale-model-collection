# CODEX TASK — OMA VERSTAS — MiniGrad / Миниград — READ-ONLY RECONCILIATION

## Purpose
Compare research ZIP with CURRENT local repository/database, not assumptions or historic chat. Report only. No mutations.

### Hard gates
- DO NOT INSERT/UPDATE/DELETE; DO NOT RUN migrations/seeds/imports; DO NOT PUBLISH; DO NOT DEPLOY.
- DO NOT create/generate/copy images, logos or media. DO NOT hotlink seller product photos.
- DO NOT invent factory SKUs, years, release dates, colours, editions, ISBN, UPC/EAN, packaging or categories.
- Keep case/punctuation/raw identifiers. Never turn Mini-Koleso `mkaut...` into maker SKU.
- Separate MiniGrad (brand), GMM participant Kempal-Models (credited maker), donor tooling (Elecon/Promtraktor), and separate АБ/SCALE/SPBM workshops.
- Maintain existing UUID, data lineage and image ownership. No automatic merge across brands.
- If DB inaccessible, mark NOT CHECKED, include exact commands attempted and stop at file-level research audit.

## Inputs
- `minigrad_candidates.csv` & `.jsonl` (principal research queue)
- `minigrad_observations.csv` & `.jsonl` and `minigrad_sources.csv` (lineage)
- REVIEW/HOLD and `minigrad_issue_crosslinks.csv`
- `minigrad_kits_excluded.csv` (NOT ready-made)
- `minigrad_ambiguous_ab_attribution.csv` (NOT MiniGrad-confirmed)
- `minigrad_scope_review.csv` (tractors, offroad, foreign prototype)

## Steps
1. Run `python3 VALIDATE_DATASET.py` and verify checksum manifest. Report results.
2. Locate actual catalogue schema/models and permitted local read-only access. Log branch/commit/date and existing brand entries. NO database writes.
3. Match candidate by precise issue and brand plus chassis/body/equipment/colour/scale; protect differences in firefighter ladder, excavator accessories, and tractor blade or plough.
4. Compare brand identity against earlier Elecon, MiniGrad, SSM, AIST, ModelPro, Vector, Kimmeria, NAП and any other prior archive actually present. Manufacturer and donor must not be equated. No collapse of distinct releases just because chassis matches.
5. Cross-check manufacturer article authenticity separately. Raw seller/code strings should be untrusted unless corroborated on original maker packaging. A missing SKU is allowed.
6. Triage `M-T180BGP` vs printed T-108, Model-Car K-700 generic vs D-661, MAZ-7910 flatbed vs tube, KRAZ-255 crane designation, ZIL-131 unknown tanker, Kempal-related excavator, forum AB+MiniGrad 2005 group.
7. Keep 4 conversion kits outside ready-built catalog. `minigrad_ambiguous_ab_attribution.csv` is research leads, NOT 13 confirmed MiniGrad product issues.
8. Evaluate scope policy: include tractors and construction machines? include US Studebaker sold in Soviet use? do not assume decision.
9. Check which images are already owned/licensed, exact matching configuration and media rights. Similar donor images are NOT ready to reuse.
10. Write new reports ONLY inside a designated research-artifacts output folder (not product DB or code): `mini_catalogue_reconciliation.csv` with candidate_id, candidate_name, article_raw, matched_uuid, match_type, matched_release, variant, action, evidence, image_status; `mini_hold_disputes.csv`; `mini_media_gap.csv`; `mini_brand_provenance.csv`; `mini_scope_decisions.md`; `MINIGRAD_RECONCILIATION_REPORT.md` with counts and explicit no-import status.

## Acceptance
- Counts in reports reconcile with input REVIEW/HOLD.
- Every `new`/`duplicate` decision includes real OMA DB evidence or remains `UNVERIFIED`.
- No changes outside reports, no generated/published images or release.
- Preserve historical provenance and uncertainty in outputs.
