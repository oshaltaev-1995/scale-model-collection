# R7F protected human-review workflow — run report

**Run date:** 2026-11-03

**Verdict:** **R7F LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7f`

**Exact base:** `47846be91f2d858f397210939e61da591002234e`

**RED:** `03587527748bc842dee2e9d0a01fb71cbe6dcf3d`

**Backend implementation:** `f82ea9ba53dc5be065ee99515e12d36cafe62035`

**Frontend implementation:** `4844f46bd803f2cd7e2567872d674ec83e7b4091`

**Tested application/browser harness:** `2619c10c445aac5ba8a78a4b33c21b9954fc1629`

**Alembic:** unchanged sole/current `20261103_0075`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Preflight and lineage

The branch was created from exact requested R7E.1 documentation SHA `47846be...`; that SHA contains
predecessor tested application `ccfd22a...`. At branch creation the tracked worktree was clean,
the source branch matched `origin/codex/renovation-r7e1`, and divergence was `0/0`. Published
history was retained linearly; there was no reset, rebase, merge, force-push or migration rewrite.

The Owner authorization records independent `PASS` for R7E + R7E.1. That disposition is recorded
without rewriting their local reports. R7 inclusion remains mandatory, but this package stops
before R7G.

## 2. RED-first result

Commit `0358752...` introduces the smallest version/normalization/advisory contract before the
implementation module exists. The exact-base detached-worktree run produced the expected
`9 failed` and exit `1`, all because `scale_model_collection.r7_review` did not yet exist. The RED
worktree was then removed cleanly. Raw output is retained in `logs/red-r7f-contract.log` and
`logs/red-worktree.log`.

The PostgreSQL/API implementation tests then cover the behavioral boundaries that a pure RED
contract cannot prove: role freshness, cross-account denial, exact graph revalidation, v1/tamper
fail-closed behavior, linear concurrency, replay, explicit Owner moderation and zero product
effects.

## 3. Implemented backend

Implementation `f82ea9b...` adds:

1. one canonical `r7-review-context-v1` proof over the exact current v2 registration, R7E
   eligibility, source/rights/QA evidence, attempt/result, media bytes, derivatives, attribution,
   item facts and review fingerprint;
2. a bounded deterministic protected queue and allowlisted detail DTO;
3. append-only Reviewer recommendations with exactly three advisory outcomes, normalized bounded
   reason, exact-context idempotency and locked linear supersession;
4. current-role revalidation and exact authorized-Owner binding;
5. integration of R7 currentness into existing CatalogueMedia approve/reject transactions;
6. explicit preservation of the manual-media path when no R7 registration exists.

No recommendation path writes `CatalogueMedia.processing_status`, selection, suitability,
publication or storage. No schema change was needed because the accepted `0072`–`0075` graph and
`r7_reviewer_recommendations` table already express the required immutable evidence.

## 4. Implemented frontend

Implementation `4844f46...` integrates the protected workflow into the existing media-review page
rather than creating a second admin product. Reviewer and Owner see the same exact candidate
context with role-appropriate actions. Reviewer UI contains no approve/reject control. The
recommendation form says explicitly that it does not approve, select or publish.

Commit `2619c10...` adds the guarded real fixture/browser harness and corrects one real acceptance
finding: a single animation-frame focus attempt could run before the detail heading was rendered.
The final implementation uses a bounded second animation-frame check; the focused component test
and Chromium/Firefox/WebKit keyboard journey prove detail focus plus Escape return focus.

## 5. Role, privacy and product-effect evidence

The API and real-browser matrices prove:

- Guest queue/detail access is `401`; ordinary authenticated access is `403`;
- current Reviewer can read safe projections and append advice, but existing Owner approve/reject
  is `403` and no Owner-only control appears;
- role revocation is effective on the next recommendation transaction;
- the exact authorized Owner can explicitly approve/reject; another Owner receives non-disclosing
  `404` for the mutation;
- service/worker retain their pre-existing deny-by-default operation families and receive no
  participant/Owner credential;
- raw storage/provider/source/evidence fields are absent from queue/detail responses;
- v1, tampered attribution/media, stale fingerprint and changed evidence fail closed;
- concurrent recommendations form one supersession chain; exact retry returns the same row;
- Reviewer advice and one explicit Owner approve/reject each leave selection, suitability and
  publication counts at zero.

The exact matrix is retained in `matrices/role-authority-product-effects.md`.

## 6. Final automated gates

### Backend

| Run | Result |
| --- | --- |
| cumulative focused R7B–R7F | `253 passed, 2 skipped in 118.59s` |
| manual upload/public visibility/Quick Publish/campaign regressions | `53 passed in 48.44s` |
| complete unit/integration inventory | `2148 tests collected` |
| Ruff | all checks passed |
| mypy | no issues in `189` source files |
| Alembic | sole/current `20261103_0075`; no upgrade operations detected |

The two skips are explicit `SMC_RUN_S3_TESTS=1` destructive-safety opt-ins. The real R7F
PostgreSQL/Garage/worker acceptance ran separately. The 2148 line is an inventory, not a claim that
the entire repository suite was executed in this bounded package.

### Frontend and builds

| Run | Result |
| --- | --- |
| focused R7 panel | `1` file, `5/5` tests |
| full Angular | `103` files, `785/785` tests |
| lint | passed |
| i18n | `3846 EN / 3846 RU` |
| changed-file Prettier | passed |
| optimized localized web | passed; initial `693.18 kB`; media-review lazy `174.23 kB` |
| optimized localized native | passed; same application sizes |

Existing component/initial budget warnings remain visible in both build logs. No budget or
optimization was disabled, and the new R7 panel stylesheet produced no new component-budget
warning. The pre-existing media-review page remains at its 8.00 kB hard boundary.

### Real isolated browser

The final stack used fresh PostgreSQL, Garage, FastAPI, the ordinary media worker and the optimized
localized Angular build. It created three synthetic R7C candidates through the actual registration
service and worker; each retained one original and three derivatives. No provider/model/research
call occurred.

Playwright produced `6 passed, 10 intentionally skipped`:

- Chromium, Firefox and WebKit each exercised protected queue/detail, loaded image, keyboard
  entry, detail focus, Escape return focus, reflow and Axe;
- serial stateful Chromium exercised Guest/ordinary/Reviewer denials, Reviewer advice, explicit
  Owner approval/rejection and tampered-attribution fail-closed behavior.

Axe reported zero violations in all three engines. Each engine returned one `incomplete` item; the
JSON reporter retained the count but not the rule name. It is classified as unresolved manual
review evidence, not invented or overclaimed. Six original screenshots were inspected at
1440/768/390/320 across RU/EN and Light/Dark; viewport assertions found no horizontal overflow.

Post-run verification recorded:

- approve candidate: `approved`, one recommendation, `0` selections, `0` suitability, `0`
  publications, four objects;
- reject candidate: `rejected`, one recommendation, the same zero effects and four objects;
- tampered candidate: still `pending_review`, no recommendation, the same zero effects and four
  objects.

## 7. Cleanup

Only Compose project `oma-r7f-e2e` was removed. Five package containers, three named volumes and
network `oma-r7f-e2e_automation` were removed. Ports `55438`, `13907`, `18107`, `11027`, `18027`
and `14307` were confirmed closed. The exact temporary screenshot backup was removed. No unrelated
Docker project, image, database, bucket or user data was touched.

The isolated volumes were the fixture cleanup boundary: pre-removal verification proved all exact
fixture rows/effects/objects, then `down -v --remove-orphans` removed the package database and
object store. `logs/cleanup.log` records the target and postconditions.

## 8. Evidence package

Evidence root:
`artifacts/renovation-2026/R7F-20261103-01/`.

The payload contains raw test/build/browser outputs, parsed inventories, role/privacy/product-
effect matrices, a sanitized synthetic fixture manifest, screenshot hashes, Git/patch evidence,
cleanup proof and actual snapshots of the tracked R7F package/report/index/contract/status files.
The payload manifest hashes every included file except itself. The ZIP is stored beside the
directory and its SHA-256 is stored in a separate `.sha256` file, avoiding circular hashing.

## 9. Limits and stop

Not tested: production; deployment/release/merge; live provider/model/research; qualified legal
resolution; data-bearing `0075` downgrade; physical/native device or assistive-technology hardware;
R7G–R7I; cumulative R7; accumulated candidate and R8. These are not inferred from local evidence.

Independent acceptance remains pending.

**R7F LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7F.
