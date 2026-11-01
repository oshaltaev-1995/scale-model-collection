# R6E.3 — R6 Authority, Evidence Ledger & Focus Reliability Closeout

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; renewed cumulative R6 independent acceptance pending

**Exact documentation base:** `7f9725b7507951d9e2226be8d3beb0d22c0cc569`

**Unchanged tested application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Package branch:** `codex/renovation-r6e3`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary and entry disposition

Independent review marked R6E.1 `NEEDS FIX`, accepted the bounded R6E.2 Messages application
correction as `PASS`, and marked the R6E.2 package `PARTIAL`. R6E.3 changes no application,
backend, schema, migration, dependency, lockfile, budget or product behavior. It reconciles current
R6 authority and closes only the command-ledger, Menu state, Axe glyph and repeated PhotoViewer
focus-evidence boundary.

R6A–R6D remain independently accepted. Cumulative R6 independent acceptance is not granted by
this package. R7A, R7B, R8, merge, release, deployment and production access remain unauthorized.

## Finding → correction → evidence map

| Finding                                                                             | Correction                                                                                                                           | Direct evidence                                                                                                                                                                   |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Current R6 authority still presented R6E.1 as the current local `PASS` and old SHA. | Reconciled R6 contract, DECISIONS, STATUS, ROADMAP and BACKLOG; kept historical reports intact.                                      | Current authority names application `38f0cf3...`, R6E.1 `NEEDS FIX`, R6E.2 application `PASS` / package `PARTIAL`, R6E.3 local `PASS`, and the pending cumulative gate.           |
| R6E.2 command summary did not reproduce the full execution history.                 | Generated one chronological ledger from actual R6E.3 executions and imported exact R6E.2 PhotoViewer command records/logs.           | Each retained entry has command/argv, cwd, relevant env, checkout and expected/actual SHA, isolated resources/ports, timestamps, exit, log and artifact. Failures remain visible. |
| One R6E.2 exact-opener focus timeout remained uncertain.                            | Added bounded focus telemetry and ran three consecutive cold-path journeys with a new graph each time.                               | Each run `45/45`; five focus traces per run; exact connected opener restored after Chromium/WebKit Escape and visible Close; privacy `401/404`; exact cleanup.                    |
| Menu “normal” could be the initially focused first drawer link.                     | Measure a non-current comparison link with explicit `focusVisible=false`/`hovered=false`; assert distinct normal/hover/focus.        | Chromium `80/80`, Firefox `40/40`, WebKit `40/40`; 32 raw state captures; WebKit programmatic focus separate from sequential Tab.                                                 |
| Generic hidden-glyph disposition could hide unknown nodes.                          | Removed generic no-owner treatment; require explicit selector/context or owner evidence; mapped history-preview diamonds explicitly. | 14 scans, zero violations; 240/240 mapped, 175 pass / 65 N/A / 0 unresolved; 171/171 owning controls named.                                                                       |
| Target-size eligibility was described as current actionability.                     | Separate inclusion in size evaluation from viewport centre-hit and named-control pointer probes.                                     | 895 records: 559 eligible, 336 excluded, 91 current centre hits, 468 eligible offscreen/not centre-hit, 452 size, 105 spacing, 2 inline, 0 failures.                              |

## PhotoViewer focus contract

The opener selector and identity, connection state, active element immediately before open,
post-Escape/Close active element, bounded polling samples, dialog-detach time and exact restoration
time/timeout are retained for every focus path. A run succeeds only after:

1. a fresh private-media graph starts empty;
2. the UI requests upload intent and transfers real bytes to isolated Garage;
3. finalize plus the real worker create a ready permitted derivative;
4. Chromium and WebKit open the viewer and restore the exact opener after Escape and visible Close;
5. WebKit's unavailable-delivery UI state restores focus after Escape;
6. guest receives `401` and another owner receives `404`;
7. the exact row, derivatives and all known object keys are absent after cleanup.

Certification runs `01`, `02` and `03` each pass `45/45`, use different media UUIDs and complete
one-row plus 11-object deletion. The earlier R6E.2 focus timeout and intervening login `401` remain
in the ledger. Because the timeout did not recur and no actual cause was established, it is recorded
only as a retained non-reproduced observation—not as proven automation timing and not as a product
fix.

## Current evidence semantics

- The historical R6E.2 Menu conclusion remains `136/136`. R6E.3's corrected harness adds explicit
  state-validity assertions, so its own total is `160/160`; it does not rewrite the old total.
- The current target-size inventory is the corrected 895-record inventory above. The historical
  R6E.1 625-target inventory is not current authority.
- Reflow is `194/194` on 14 named routes at 720×450 CSS/DPR 2. This is
  **200%-equivalent geometry**, not actual browser or text zoom.
- Axe “not applicable” is reserved for explicitly evidenced redundant/decorative context. An
  unknown hidden glyph without owner/context evidence remains unresolved.
- Current viewport centre-hit is separate from eligibility. A scrollable offscreen target is not
  currently pointer-actionable until scrolled into view and probed.

## Gate summary

- Messages: retained exact red 42.28×19.34 px/intercepted centre; green 47.06×24 px, 182 px
  history, no overlap, pointer and Enter pass;
- target geometry `9/9`; 14-route reflow `194/194`; corrected inventory zero failures;
- Menu Chromium `80/80`, Firefox `40/40`, WebKit `40/40`;
- Axe 14 scans, zero violations, `240/240` mapped and zero unresolved;
- PhotoViewer certification `45/45` × 3 consecutive new-media runs;
- Community final `12/12` (one retained earlier same-card focus-wait failure remains in the ledger);
- focused Angular `8/8`; full Angular `779/779` in `102/102` files;
- lint, scoped Prettier and RU/EN `3784/3784`: pass;
- optimized web/native: `692.38 kB / 162.08 kB`; unchanged 24 warnings and budgets;
- PostgreSQL privacy `2/2`; sole/current/no-drift Alembic `20261031_0071`;
- application diff from `38f0cf3...`: none outside documentation/evidence closeout;
- synthetic database/storage residuals zero; isolated containers, volumes, network and six ports
  absent.

## Evidence package

Evidence root: `artifacts/renovation-2026/R6E3-20261101-01/`.

The portable archive contains the full ledger, historical/new PhotoViewer attempts and cleanup,
Menu raw states, Axe raw/disposition, target/reflow data, Git lineage, current contract snapshots,
original screenshots with dimensions/hashes, raw gate logs and a payload SHA-256 manifest. The
external ZIP SHA-256 and post-extraction verification totals are recorded adjacent to the archive
and in the final handoff; they cannot be embedded inside the archive without a circular hash.

## Explicit limitations and stop

Actual browser/text zoom, VoiceOver, NVDA, physical Safari/iPhone/touch, native-device runtime,
production data/runtime, deployment, rollback and release-candidate behavior remain `NOT TESTED`.
An optimized native build is not a device test. No cumulative R6 independent acceptance is claimed.

R6E.3 local PASS; candidate for renewed cumulative R6 independent acceptance.
