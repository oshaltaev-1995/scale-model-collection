# R8B1.1 — collector journey gap closeout run report

**Run date:** 2026-11-09  
**Materials branch:** `codex/renovation-r8b1-1`  
**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Material base:** `63d656dc6811e05f98f273161fc2e8e7b44d037a`  
**Application changes:** none

## Verdict

**R8B1.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

All mandatory R8B1.1 additions passed against the immutable RC1. This supersedes neither the
historical R8B1 local `PASS` nor its independent `PARTIAL` / `NEEDS FIX` verdict; it supplies the
missing evidence for a new independent decision. No application defect blocked the collector
journey. One small plural-label defect and two presentation observations are recorded separately.

## Actual environment

- isolated Compose project `smc-r8b11`;
- PostgreSQL database `smc_r8b11_test`, Garage bucket
  `smc-r8b11-private-media-test`, FastAPI, real worker and optimized localized Angular assets;
- package ports `55509`, `13959`, `18159`, `11159`, `18059` and `14359`;
- Chromium CSS viewports 1440, 768, 390 and 320; no physical-device claim;
- ordinary synthetic owner and a separate ordinary foreign participant;
- Alembic sole/current head `20261108_0077` in the isolated stack.

## A–F result map

| Story | Expected addition                                                                                                                                                           | Actual result                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Evidence                                                     |
| ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------ |
| A     | normal guest entry → visible mobile Menu → Catalogue → model → real Back/Forward; ordinary mobile sign-in → visible Menu → Collections; settled RU empty first Collection   | `PASS`; URLs and visible identities agreed, viewport remained 390 px, loading was absent from the RU capture, no horizontal overflow                                                                                                                                                                                                                                                                                                                                                 | `results/stories-a-d.json`; screenshots `01`, `02`           |
| B     | delete the last personal photo from linked item `73b…00c`; restore exact Catalogue media `73b…00b` in detail/list/search after reload; privacy proof on supported endpoints | `PASS`; runtime personal media was processed by the real worker, then deleted; detail/list/search returned the same item and expected Catalogue media. Foreign item detail, media list and detail derivative grant each returned non-disclosing `404`                                                                                                                                                                                                                                | `results/stories-a-d.json`; screenshots `03`, `04`           |
| C     | save overview only, retain an unsaved acquisition draft through **Stay**, discard through **Leave without saving**, open B, return to A and reload                          | `PASS`; API stored `R8B11 SAVED TERRACOTTA` while seller stayed `R8B11 OLD SERVER SELLER`; the UI kept `R8B11 UNSAVED SELLER DRAFT` after **Stay**, B contained neither A value, and A reload showed saved/old authoritative values                                                                                                                                                                                                                                                  | `results/stories-a-d.json`; screenshots `05`, `06`           |
| D     | trap exact issue/model and zero/NULL mistakes; calculate money independently; reject mixed foreign scope without fallback; preserve complete URL after rejected Apply       | `PASS`; exact issue set contained only zero/RUB/EUR rows, exact model found only the model trap, zero and missing filters diverged. Expected and actual totals were exactly `EUR 75.0000` and `RUB 145.0000`; foreign `USD` was absent. Navigator and Analytics mixed scope returned `404` without the known foreign name or All/default fallback. Rejected Apply preserved locale/path/scope/year/curated/two Collection values and multiplicity, normalizing only Collection order | `results/stories-a-d.json`; screenshots `07`–`09`            |
| E     | do not repeat accepted removal; narrow the claim to facts actually proved by R8B1                                                                                           | inherited only: same fixed item UUID `73b…00c`; runtime-bound media ID; detail derivative bytes before/after restore; `owned`, Collection holding role, not archived, zero disposition rows and Cancel. No original-file or whole-history claim is made                                                                                                                                                                                                                              | historical R8B1 logs/result files in its unchanged ZIP       |
| F     | three different images through real offline reload and clean import                                                                                                         | `PASS`; three different SHA-256 values and visible colours; every image decoded as `720×480`; filename, bytes, order `0/1/2` and third-primary survived offline reload and import. Restored technical ID changed and `portableSource.id` retained the source ID                                                                                                                                                                                                                      | `results/story-f-byte-identity.json`; screenshots `10`, `11` |

## Assertion and privacy corrections

The external runner uses a recursive JSON-field traversal with an explicit forbidden-field allowlist
and a separate exact private-value sentinel. It permits `deletion_generation_id` and does not search
arbitrary user text as though it were a key. Detail, list and search projections contained no
forbidden nested names and no private filename/label. Structured output stores only the SHA-256 of
the private upload and derivative URL, not the URL itself.

The privacy test deliberately separates three supported foreign requests: physical-item detail,
physical-item media listing and a `kind=detail` derivative grant. All returned `404`. It makes no
claim from the unsupported `kind=original` validation path.

## Executed checks

- collector runner A–D: `113` explicit assertions, `PASS`;
- local/Portable runner F: `71` explicit assertions, `PASS`;
- three distinct Portable input SHA-256 values, each byte/decode assertion repeated for source,
  actual offline reload and clean restored context;
- both evidence runners: `node --check` and Prettier check, exit `0`;
- all 11 original screenshots inspected at original resolution;
- Alembic current/head: `20261108_0077`;
- full backend, Angular, browser matrix and builds: intentionally inherited, not rerun.

Counts are runner assertions, not a substitute for the broader frozen RC1 test inventory. The
historical invitation/Mailpit and recoverable-removal results remain inherited rather than counted
again.

## Confirmed UX backlog

1. `frontend/src/app/collections/collections-page.html:30,38` combines a number with a fixed
   `Results` / `Результаты` label. Settled source screenshots visibly show `1 Results` and
   `3 Результаты`. Severity: small/P3; not fixed in acceptance materials.
2. After successful verification, **Verify email** should no longer look like the next available
   action. This is a presentation follow-up, not a failure of the inherited Mailpit contract.
3. Mobile personal-photo management is functionally usable but remains vertically dense. This is
   presentation backlog, not a byte-integrity or privacy failure.

## Cleanup

The final exact cleanup removed one synthetic private-media row and issued 11 exact object-delete
calls. Queries then reported `users=0`, `collections=0`, `items=0` for package sentinels. Compose
containers, volumes and the package network were removed; all six package ports were free. The
unrelated `smc-r7g2-result-audit-postgres` container remained running and untouched.

## Evidence binding

- historical R8B1 ZIP retained unchanged:
  `artifacts/renovation-2026/R8B1-20261108-01-evidence.zip`, SHA-256
  `623f1082256d2dd549812f60724068aa74abc7f3ef0c43f4a789adf9528af91f`;
- R8B1.1 Git-derived snapshot: `4ac4717e930b8bb09e296fcbc8669c8dcea567f8`;
- R8B1.1 evidence ZIP:
  `artifacts/renovation-2026/R8B11-20261109-01-evidence.zip`;
- external ZIP SHA-256:
  `bd09b3f8793a06f498d9092951d5199d41d0756d573a4b13ae2b74d3a5d1f772`;
- payload verification after separate extraction: `39/39`.

Independent acceptance remains pending. The next Phase-B block, RC2, production, PR, merge, live
provider and deployment were not started. Production is **NOT TESTED / NOT DEPLOYED**.
