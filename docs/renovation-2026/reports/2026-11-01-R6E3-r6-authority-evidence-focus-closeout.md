# R6E.3 — R6 Authority, Evidence Ledger & Focus Reliability Closeout run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** local `PASS`; renewed cumulative R6 independent acceptance pending

**Branch:** `codex/renovation-r6e3`

**Exact documentation base:** `7f9725b7507951d9e2226be8d3beb0d22c0cc569`

**Unchanged tested application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Final documentation SHA:** recorded in the evidence Git metadata and final handoff; this tracked
report cannot contain the hash of its own commit.

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

No application source changed. The package makes the current R6 authority unambiguous, replaces the
incomplete command summary with a chronological actual-execution ledger, corrects Menu/Axe/target
evidence methods and resolves the PhotoViewer uncertainty through three consecutive complete
new-media journeys.

Independent disposition is preserved exactly: R6E.1 `NEEDS FIX`; R6E.2 Messages application
correction `PASS`; R6E.2 package `PARTIAL`; cumulative R6 independent acceptance still pending.

## PhotoViewer attempt chronology

The final ledger imports four exact R6E.2 commands from the original Codex command-execution record:

1. initial focus-restoration wait timeout after real processing/privacy and exact cleanup;
2. intervening login `401` before a media graph was created;
3. diagnostic success `45/45`;
4. canonical success `45/45`.

R6E.3 retains its own Garage-port mismatch/finalize failure and login failure rather than hiding
them. After the isolated origin/port and seed lifecycle were corrected, one diagnostic full journey
passed, followed by the required consecutive certification sequence:

| Run              | Media graph                            | Assertions | Focus traces       | Privacy   | Cleanup                                   |
| ---------------- | -------------------------------------- | ---------- | ------------------ | --------- | ----------------------------------------- |
| certification-01 | `4d4a5ac3-2c45-4fb5-8d23-b64552c21dad` | `45/45`    | `5/5` exact-opener | `401/404` | 1 row; `11/11` object deletes; residual 0 |
| certification-02 | `313fe952-0a43-43d2-a165-ed39aa410ae5` | `45/45`    | `5/5` exact-opener | `401/404` | 1 row; `11/11` object deletes; residual 0 |
| certification-03 | `a12439e7-f288-4f38-bdee-a71ee16a939a` | `45/45`    | `5/5` exact-opener | `401/404` | 1 row; `11/11` object deletes; residual 0 |

Each graph runs UI upload intent → isolated Garage upload → finalize → worker → ready private
derivative → Chromium/WebKit Escape and visible Close → unavailable-state Escape → privacy checks
→ exact cleanup. Telemetry retains selector/identity, opener connection, active elements, bounded
poll samples, dialog detach and restoration times. No application focus defect reproduced, so the
original timeout remains a non-reproduced observation without an asserted root cause.

## Corrected evidence

Menu normal now samples a genuinely unfocused, non-hovered, non-current link; hover and focus are
separate deliberate states. Final assertions are Chromium `80/80`, Firefox `40/40`, WebKit
`40/40`. All 32 state captures and eight focus/drawer evidence sets are retained. These new totals
include explicit state-validity checks; the historical R6E.2 `136/136` conclusion remains intact.

Axe again scans 14 settled states with zero violations. The classifier maps `240/240` incomplete
nodes: 175 pass, 65 explicitly not applicable, zero unresolved, and 171/171 owning controls with
verified names. It has no generic hidden/no-owner fallback. The history-preview diamond group has
an explicit selector/source/rendered disposition: the diamond is hidden redundant decoration next
to readable preview status/event content, not an unnamed state control.

Target geometry passes `9/9`. Reflow passes `194/194` across 14 declarative routes. The corrected
inventory has 895 records: 559 eligible for target-size evaluation, 336 excluded, 91 current-
viewport centre hits, 468 eligible offscreen/not centre-hit, 452 direct-size, 105 spacing and 2
inline decisions, zero failures. Eligibility is not described as current pointer actionability.

## Exact gate results

| Gate                   | Result                                                                                                 |
| ---------------------- | ------------------------------------------------------------------------------------------------------ |
| Messages red / green   | expected red nonzero; green pass with 182 px history, no overlap/overflow, pointer and keyboard action |
| geometry / reflow      | `9/9`; `194/194`, 14 routes, 895 records, 0 failures                                                   |
| Menu                   | Chromium `80/80`; Firefox `40/40`; WebKit `40/40`                                                      |
| Axe                    | 14 scans, 0 violations; 240 → 175 pass / 65 N/A / 0 unresolved; owners `171/171`                       |
| PhotoViewer            | three consecutive `45/45`; unique graphs; real Garage/worker; privacy `401/404`; exact cleanup         |
| Community              | final `12/12`; exact created graph residual post/reaction/save `0/0/0`                                 |
| focused / full Angular | `8/8`; `779/779` in `102/102` files                                                                    |
| lint / Prettier / i18n | pass; `3784/3784`                                                                                      |
| web / native           | both `692.38 kB / 162.08 kB`; 24 inherited warnings; limits unchanged                                  |
| PostgreSQL privacy     | `2 passed in 2.74s`                                                                                    |
| schema                 | sole/current `20261031_0071`; no drift; no migration                                                   |
| application boundary   | no application/backend/schema/migration/dependency/lockfile diff from `38f0cf3...`                     |
| cleanup                | exact synthetic residual rows/objects 0; isolated containers/volumes/network absent; six ports free    |

## Retained failures and evidence honesty

The ledger retains initial backend-before-migration startup, Garage port/origin mismatch, missing
R3B login seed, alternate-origin CSRF failures, first Community same-card focus wait, historical
PhotoViewer timeout/401 and every successful correction run. Only failures proven by resource/log
state are described as harness/infrastructure-side. The historical focus timeout is not given a
root cause that the evidence does not establish.

The method remains **200%-equivalent geometry** at 720×450 CSS/DPR 2, not actual zoom. Current
viewport centre-hit is explicitly separate from target-size eligibility. WebKit programmatic focus
inspection is explicitly separate from genuine sequential Tab evidence.

## Git, evidence and cleanup

The documentation branch is linear from `7f9725b7507951d9e2226be8d3beb0d22c0cc569`; the application
candidate remains `38f0cf375333045a8d97cb54d44546ca22a42671`. Final branch/upstream equality,
divergence, clean-worktree proof, command-attempt count, screenshot/payload counts, external ZIP
SHA-256 and post-extraction totals are recorded in portable metadata and the final handoff.

Evidence root: `artifacts/renovation-2026/R6E3-20261101-01/`.

Archive: `artifacts/renovation-2026/R6E3-20261101-01.zip`.

Synthetic fixtures were deleted by exact fixture cleanup in reverse dependency order. The final
verifier reports zero synthetic users/posts/reactions/saves/private media and zero storage objects.
The isolated frontend, Compose project, volumes and network are removed and package ports 14330,
18130, 13930, 11055, 18055 and 55462 are free.

Actual browser/text zoom, VoiceOver/NVDA, physical Safari/iPhone/touch, native-device runtime,
production, deployment, rollback and release-candidate behavior remain `NOT TESTED`. R7A, R7B and
R8 did not start.

R6E.3 local PASS; candidate for renewed cumulative R6 independent acceptance.
