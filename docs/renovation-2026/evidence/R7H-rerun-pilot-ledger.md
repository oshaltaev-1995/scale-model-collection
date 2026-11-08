# R7H rerun sanitized pilot ledger

**Schema:** `r7h-controlled-pilot-ledger-v2`

**Date:** 2026-11-08

**Subject limit / used:** `8 / 8`

Exact disposable UUIDs and evidence checksums are retained in the ignored machine ledger and the
sanitized evidence ZIP. This tracked ledger records stable case meaning without making temporary
fixture identifiers part of the product contract.

| Key | Evidence mode                                                   | Supplied pixels / external declaration   | QA and lineage                                                        | Candidate/review                                                        | Final disposition                                                      |
| --- | --------------------------------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| P1  | `licensed_visual_conditioning` v1                               | platform `true`; Owner external `false`  | technical pass; factual/visual pass                                   | registered; normal media processed; Reviewer recommends; Owner approves | approved candidate; not selected/suitable/published                    |
| P2  | `research_grounded_text_only` v1                                | platform `false`; Owner external `false` | exact dossier; both QA pass                                           | same P1 path                                                            | approved candidate; no false reference provenance; not published       |
| P3  | `licensed_visual_conditioning` v1                               | platform `true`; Owner external `false`  | attempt 1 technical fail; exact correction; attempt 2 pass            | corrected result registered and reviewed                                | prior failure immutable; corrected candidate not published             |
| P4  | `licensed_visual_conditioning` v1                               | platform `true`; Owner external `false`  | attempt 1 blocking visual ambiguity; exact correction; attempt 2 pass | corrected result registered and reviewed                                | gate not downgraded; candidate not published                           |
| P5  | `licensed_visual_conditioning` v1                               | platform `true`; Owner external `false`  | cancelled before adoption                                             | no candidate/media                                                      | exact object absent; no partial effect                                 |
| P6  | `owner_guided_visual_reconstruction` v1                         | platform `false`; Owner external `true`  | exact Owner attestation; both QA pass                                 | manual local result uses same registration/media/review path            | no stored/transmitted reference pixels or licence claim; not published |
| P7  | `licensed_visual_conditioning` v1 with incomplete legacy rights | platform path blocked                    | no handoff/result/QA                                                  | no candidate/media                                                      | blocked before provider/storage effect                                 |
| P8  | `licensed_visual_conditioning` v1                               | platform `true`; Owner external `false`  | exact receipt replay; conflict rejected; current facts changed        | no candidate/media                                                      | stale adoption fails closed                                            |

Common assertions:

- target granularity: `exact_modification`;
- deterministic package-owned raster bytes only;
- live provider/research calls: `0`;
- selection/suitability/publication/revocation: `0`;
- ordinary/Guest internal R7 access: denied;
- Reviewer product-effect authority: denied;
- final validated pilot database rows: `0` across R7/Catalogue/background tables;
- final validated Garage bucket objects: `0`;
- two objects from a non-final harness attempt and one unrelated full-suite synthetic fixture graph
  were removed only with the exact disposable package volumes; no shared cleanup was used;
- mandatory final backend gate: `NEEDS FIX` because operational migration-smoke tooling still
  declares Alembic `0076` while repository/database head is `0077`.
