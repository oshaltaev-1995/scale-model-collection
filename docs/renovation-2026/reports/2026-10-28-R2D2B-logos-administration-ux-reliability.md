# R2D.2B Logos Administration UX & Reliability — run report

**Run date:** 2026-10-28

**Verdict:** `PASS` for the bounded local package

**Production:** `NOT TESTED`; unchanged under OPS-01

**Branch:** `codex/renovation-r2d2b`

**Base:** `182d218ae20934ffe7141d2b0a2022b9ddf3f36d`

**Backend commit:** `6195f9c0c8dcaa19af3d1ce38016982bafc16660`

**Owner UI/E2E commit:** `73e807ded3a08049fcb1427b6c0be6c801d58eba`

**Complete implementation/test source SHA:** `47d1c3f3d765f9eb1ca3a07511299faa60ad7884`

> Historical status notice (2026-10-28): this report preserves the original local `PASS`. A later
> independent review set R2D.2B to `NEEDS FIX`; the report's original tests did not establish
> fresh-session rollback recovery, stable missing-translation pagination, exact same-intent upload
> retransmission, or frontend race safety. Corrective package R2D.2B.1 records the fixes and new
> acceptance evidence without relabelling those paths as previously passed.

## 1. Outcome

The Owner can now search one human-labelled manufacturer, series or configured manufacturer group,
see its current public logo, stage a replacement, document the applicable rights, and activate it
with one primary action. The previous version remains public until the exact replacement commits.
The page recovers the persisted operation after reload and reports committed activation even when a
preview grant is temporarily unavailable.

History remains append-only and per-target. Disable addresses one exact active version, preserves
history and restores public text fallback. Reviewer, Ordinary and Guest cannot access the protected
logo workspace, evidence or operation status.

No `CataloguePresentationGroup`, vehicle media path, Quick Publish/factory behavior, new legal
policy, public DTO expansion or automatic rights inference was introduced.

## 2. Implementation

### Backend

- additive `catalogue_logo_operations` table and sole Alembic head `20261028_0065`;
- bounded target search and per-target detail/history projections;
- protected evidence and authoritative operation status;
- server trimming plus conditional validation for all six existing rights bases;
- explicit expected-active precondition, including meaningful null;
- owner-scoped durable idempotency and changed-command conflict;
- target advisory lock plus existing partial unique index;
- exact first activation, replacement and disable semantics;
- execution lease/token, bounded failure codes and retryable classification;
- persisted success independent of signed preview generation;
- deterministic operation object keys and lock-protected reference-safe reconciliation.

### Frontend

- remote server-paged `SearchablePicker` with human type/parent labels;
- current versus proposed image comparison and truthful no-logo/preview-unavailable states;
- conditional rights fields, accessible contextual disclosures and explicit legal confirmation;
- one **Save and activate** action, durable status/reload recovery and exact disable dialog;
- collapsed paginated history and technical disclosure;
- URL target/operation/return restoration, RU/EN and responsive Light/Dark layouts;
- focus restoration, Escape behavior, keyboard navigation and no page-level overflow;
- one test-only R2D.2A merge fixture shape update so the full Angular suite compiles; runtime is
  unchanged.

## 3. Concurrency, recovery and storage

The exact command binds actor, target, logo ID, bytes checksum, immutable request fingerprint,
observed active version and idempotency key. A same-key exact retry returns the same operation. A
different command conflicts. A target-derived advisory lock serializes even the first activation,
where no logo row exists to lock.

Finalize reads and hashes the quarantine bytes, performs existing safe image processing, writes an
operation-specific original and display derivative, and only then compares and activates in one
transaction. The old active row is flushed to disabled before the new row becomes active; the unique
partial index remains an independent invariant.

Controlled tests prove that malformed bytes, content mismatch, partial storage write and activation
transaction failure do not remove the old active logo. Reconciliation holds the operation row lock
against a retry, rechecks references and deletes only the failed operation's exact unreferenced
original/display keys. Quarantine and all referenced/history objects remain.

## 4. Real isolated acceptance

The guarded real fixture refuses non-test environment/database use. It uses the automation
PostgreSQL database ending in `_test`, isolated Garage bucket, current API source, optimized Angular
output and current Playwright.

The three serial browser/API scenarios passed:

1. Owner bounded target search; Reviewer/Ordinary `403`, Guest `401`.
2. First real upload/processing/activation, Guest public DTO and nonempty derivative, replacement
   cutover, authoritative status/reload, controlled stale-file preservation, exact disable, fresh
   Guest text fallback, keyboard/Escape/focus and Axe serious/critical = 0.
3. Full evidence and operation status remain Owner-only after public disable.

The public projection was read from a fresh unauthenticated context. It did not contain the synthetic
private legal sentinel, legal note, private original key or operation payload. Fixture verification
then found two disabled historical logos, two successful activation operations, one exact disable
and the expected audit evidence. Cleanup separately removed the exact synthetic database graph and
exact fixture objects.

## 5. Commands and results

| Command/check                             | Result                                           |
| ----------------------------------------- | ------------------------------------------------ |
| `uv run ruff format --check .`            | `PASS`; 449 files                                |
| `uv run ruff check .`                     | `PASS`                                           |
| `uv run mypy`                             | `PASS`; 172 source files                         |
| focused PostgreSQL logo + migration suite | `PASS`; 9/9                                      |
| legacy logo/generated artwork selection   | `PASS`; 2/2 selected                             |
| focused Angular logo + picker             | `PASS`; 12/12                                    |
| `npm test`                                | `PASS`; 535/535, 90 files                        |
| `npm run lint`                            | `PASS`                                           |
| focused Prettier                          | `PASS`                                           |
| `npm run i18n:check`                      | `PASS`; 3,338/3,338                              |
| `npm run build`                           | `PASS`, exit 0; 668.20 kB initial                |
| `npm run build:native`                    | `PASS`, exit 0; 668.20 kB initial                |
| `make r2d2b-real-e2e`                     | `PASS`; 3/3; fixture verify/cleanup `PASS`       |
| Alembic heads/current/check               | `PASS`; sole/current `20261028_0065`; no new ops |
| screenshot visual inspection              | `PASS`; 7/7                                      |

Both exact optimized builds produced EN/RU output. The unchanged 500 kB initial warning is present.
`catalogue-logo-page.scss` is 7.95 kB: 3.95 kB above the 4 kB warning and below the unchanged 8 kB
error. No production threshold, optimization or locale setting was weakened.

## 6. Visual evidence

Ignored root: `artifacts/renovation-2026/R2D2B-20261028-01/browser/real/`.

| Capture                                              | SHA-256                                                            |
| ---------------------------------------------------- | ------------------------------------------------------------------ |
| `01-owner-target-search-en-light-1440.png`           | `fb3e3be9eb44efc47820239551fcfa99ae39e65dda77b906ecae0e6d5d50974e` |
| `02-first-logo-ready-en-light-1440.png`              | `64009c48519dbb56773b09654eeb9936fd9d672554c8b870319cc73ad2e18a4a` |
| `03-current-and-replacement-en-dark-768.png`         | `3ba37c4cad72016fd842a31a441bec634e622cac23bd51a81851b501fb7e622a` |
| `04-reloaded-operation-ru-light-390.png`             | `f9137fe1414b12b1e4e64ae3a8163b5a762b7086ed050d7b90db9ab5c70db9fc` |
| `05-controlled-stale-file-preserved-ru-dark-320.png` | `d2156c280a24bb4e9d6e41065975d642714dab9c932494a5121cf3e41522ad79` |
| `06-authoritative-recovery-ru-dark-320.png`          | `a745d0ca0c3c6fe2b66f1ba1f978efa732fbd53a2e6d51c4f82c47587b96bc37` |
| `07-disabled-text-fallback-ru-dark-320.png`          | `71daa064b1ebe8ba28c2a8218a32dee34445ac06a738b228b141292358b5aaf1` |

All seven original-resolution images were inspected. The 320 px controlled error is readable and
retains the selected file; recovery and disabled fallback are explicit. The 768 px image comparison
shows both current and proposed versions. No page-level horizontal overflow was observed. Long
synthetic picker text clips inside its bounded input at 320 px but is repeated in full below; this is
an evidence-fixture content observation, not data loss.

## 7. Evidence bundle

Evidence root: `artifacts/renovation-2026/R2D2B-20261028-01/`. It contains:

- complete optimized web/native logs with true exit codes and size warnings;
- Ruff/mypy, PostgreSQL, Angular, lint, i18n, Alembic and real-E2E logs;
- Playwright JSON results;
- source/branch/tool metadata and exact launch/test commands;
- fixture verification/cleanup output;
- screenshots plus SHA-256 manifests.

The independent-review ZIP is generated from that ignored directory after final Git closeout. It
contains no tokens, cookies, signed grants, secrets, real personal data or real legal evidence.

## 8. R2D.2A reconciliation and remaining items

The accepted R2D.2A report is corrected to distinguish its `build:low-memory` reusable target from
separate optimized build claims, and to state that no complete raw fallback launch/build log survives.
The external reviewer did not rerun that suite. Its database preservation assertion is separated
from the public DTO request, which used Owner context and did not explicitly assert a private
sentinel's absence.

Non-blocking follow-ups remain:

- restore intentional **Published** success-color treatment during bounded media-grid/R6 polish;
- review low-contrast light-theme sidebar **Appearance** text in R6.

R2D.2B did not alter those surfaces.

## 9. NOT TESTED and stop boundary

- Production runtime/schema/storage/data: `NOT TESTED`, unchanged.
- Production migration and rollback: not run.
- Real Catalogue records/logos/legal evidence: not touched.
- Full multi-hour R8/release gate and native Tauri runtime: not run.
- R2D.2C, R2D.2D, R3, R7/factory, release candidate preparation, PR, merge and deployment: not
  started.

The package stops at R2D.2B under OPS-01.

## 10. Independent review resolution pointer

R2D.2B remains the code base for its additive operation model and Owner workflow, but is not the
last independently accepted package. The follow-up run report
`2026-10-28-R2D2B1-logo-recovery-simple-owner-ux.md` records the reproduced failures, exact fixes,
real two-Owner stale conflict, lost-response recovery, responsive screenshots and final B.1 gate.
