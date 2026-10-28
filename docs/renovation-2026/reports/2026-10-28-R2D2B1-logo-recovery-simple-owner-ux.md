# R2D.2B.1 Logo Recovery Fixes & Simple Owner UX — run report

**Run date:** 2026-10-28

**Verdict:** `PASS` for the authorized local corrective slice

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2b1` from
`18907f525751f4f50f0ad3c9d4ea69bf14cd4263`

**Implementation commits:** backend `bcfb10cc29d8ee859357b514c65fcb2d65e94c33`;
Owner UX/recovery/E2E `65e1af845dc1bd5a2d59a1df2a5fe60d615589c3`

## 1. Outcome

The independent `NEEDS FIX` findings against the R2D.2B base are resolved in the repository. Fresh
recovery no longer dereferences rollback-expired ORM attributes, pagination uses one truthful key,
latest-operation enrichment is bounded, and expired execution attempts are fenced by fresh locked
state. The Owner UI cannot mix an old target response or mutable form values into another target's
submission.

Interrupted upload recovery now resumes the exact persisted intent through a narrow Owner-only
grant. Stale is terminal and requires a separately reviewed new attempt; a lost response reconciles
the same operation. The default page is compact, the editor appears only when requested, and
completed activation returns to a calm current-logo view.

## 2. Correctness changes

### Backend

- retain immutable operation/logo IDs and scalar status snapshots across rollback/commit;
- reload fresh locked rows before recovery/fencing decisions;
- use requested-locale effective label, SQL lower/`C` collation and UUID for both order and cursor;
- keep cross-kind page order deterministic without re-sorting a limited SQL page in Python;
- rank one latest operation per paged logo in SQL;
- add exact Owner-only/CSRF `resume-upload` over the existing intent/checksum;
- preserve old active logo, operation idempotency, unique active-target invariant, append-only rows,
  operation-scoped cleanup and public/private projection boundaries.

### Frontend

- freeze the reviewed command before hashing/upload and disable relevant mutation controls;
- fence search/detail/history/operation responses and reject target/operation mismatches;
- invalidate rights confirmation when reviewed target/file/evidence changes;
- separate same-intent retry from an explicit new attempt after stale;
- resume exact bytes only after checksum match; reconcile finalized/lost-response state;
- keep preview-unavailable a successful state;
- simplify default/editing/completed/error states while retaining required legal information,
  accessibility, RU/EN and Light/Dark.

No schema or public DTO changed.

## 3. Tests and commands

| Command/check                                         | Result                                                                                        |
| ----------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| baseline defect regressions                           | pre-fix reproduced `MissingGreenlet`, stale lease fencing failure and repeating target cursor |
| `uv run ruff format --check .`                        | `PASS`; 449 files                                                                             |
| `uv run ruff check .`                                 | `PASS`                                                                                        |
| `uv run mypy`                                         | `PASS`; 172 source files                                                                      |
| `pytest tests/integration/test_catalogue_logos.py -q` | `PASS`; 11/11                                                                                 |
| focused `catalogue-logo-page.spec.ts`                 | `PASS`; 11/11                                                                                 |
| `npm test -- --watch=false`                           | `PASS`; 540/540, 90 files                                                                     |
| `npm run lint`                                        | `PASS`                                                                                        |
| focused changed-file Prettier                         | `PASS`                                                                                        |
| `npm run i18n:check`                                  | `PASS`; 3,364/3,364                                                                           |
| `npm run build`                                       | `PASS`, exit 0; 668.20 kB initial                                                             |
| `npm run build:native`                                | `PASS`, exit 0; 668.20 kB initial                                                             |
| `make r2d2b1-real-e2e`                                | `PASS`; 3/3, verify/cleanup `PASS`                                                            |
| Alembic heads/current                                 | `PASS`; sole/current `20261028_0065`                                                          |

Both optimized builds produced EN/RU output. The unchanged initial-bundle warning is present.
Component CSS is 7.62 kB, retaining about 0.38 kB beneath the unchanged 8 kB error budget.

The repository-wide Prettier command is not claimed as green: it reports the unchanged
`frontend/e2e/r2c2-selective-batch-publication-real-api.spec.ts`. That file is outside this package
and has no B.1 diff. B.1 changed files pass focused Prettier; the full application passes lint.

## 4. Real isolated recovery evidence

The current backend, worker, PostgreSQL, Garage and optimized Angular application ran against
synthetic fixtures only. The three serial cases prove:

1. bounded human target search and direct Guest/Ordinary/Reviewer denial of protected operations;
2. a real second Owner session wins replacement while the first finalize is paused, producing a
   server stale result; the first Owner reviews and authorizes a new same-file intent successfully;
3. finalize completes on the server while its browser response is aborted; reload reads the exact
   persisted success, creates no duplicate active row/audit, and keeps resume/evidence/status
   inaccessible to non-Owners.

Fresh Guest API reads return the permitted public DTO and nonempty derivative without the synthetic
private legal sentinel, original storage key or operation payload. Exact disable restores the public
text fallback. Fixture verification found exactly the expected operation/logo/audit graph; cleanup
removed those rows and exact fixture object keys.

## 5. Visual evidence

All originals below were manually inspected after the final 320 px correction.

| Capture                                       | Coverage                               | SHA-256                                                            |
| --------------------------------------------- | -------------------------------------- | ------------------------------------------------------------------ |
| `01-compact-empty-en-light-1440.png`          | compact default/no logo                | `56c6f0b6b87fc66b555de82af46eae7192058d8a22fbcf4f4046c3035a4f0715` |
| `02-complete-editor-en-light-1440.png`        | complete editing/legal form            | `5b451647bfe34d1fb10c23ec6e97b763f2ddbb0d68c07e644b08b22526e56803` |
| `03-bounded-comparison-en-dark-768.png`       | bounded current/new comparison         | `4474bab60f9289d48db5c0bc151253dd64f390befea6083984375c8913eecebd` |
| `04-real-stale-recovery-en-dark-320.png`      | real stale, explicit new attempt       | `9b2c53774c30eced086a34f2f856b76fc8740416afd9e894a51e1e1b0b113b22` |
| `05-calm-success-ru-light-390.png`            | calm terminal/current state            | `f4771ff9abe79e3f618392f999c0cf1fcc1207e3adcd6b15770b64a5520824b3` |
| `06-mobile-editor-ru-dark-390.png`            | full mobile comparison/rights/action   | `2f32bac4ce35e4197a31bc79b7331288ef56bf85078f2b39a126c22b2ddce666` |
| `07-lost-response-reconciled-ru-dark-390.png` | authoritative lost-response recovery   | `9191982e0bed7314b1feeb4ac5c590a111618fb0d0eaf338eafb5ab6fba56bd8` |
| `08-disabled-text-fallback-ru-dark-320.png`   | disabled/fallback and long-name stress | `ed7d09393199563bd34cdbc8765d4d99734eb6272fc2497c6364bfc80e85f8e9` |

The first visual pass exposed excessive name wrapping at 320 px; a narrow breakpoint stacks the
status below the full-width target name. The regenerated original is readable and passes the
no-horizontal-overflow assertion. Required legal confirmation is never preselected.

## 6. Limitations, sequencing and stop

Production runtime/schema/storage/data and real Catalogue logos/evidence are `NOT TESTED` and
unchanged. Production migration/rollback, native Tauri runtime, full multi-hour R8 and deployment
were not run.

Per the existing roadmap, the remaining core administrative candidates are the separately gated
R2D.2C read-only Catalogue-item activity projection and R2D.2D owner-wide media audit; broader
visual/shared-shell polish can remain deferrable to R6. R3 still begins only after a separately
authorized discovery/API/UX audit. This recommendation does not approve, reduce or start any scope.

No PR, `main` merge, production action, real mutation, R2D.2C/D, R3, R7/factory, accumulated release
candidate or deployment occurred. The package stops at R2D.2B.1 under OPS-01.
