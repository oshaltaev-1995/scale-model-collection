# R6E.2 — Messages Reflow, Target Geometry & Evidence Repair

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Exact documentation base:** `772eb336107dc2b39a91493e18c620f265462b0d`

**Inherited R6E.1 application:** `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`

**Tested R6E.2 application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Package branch:** `codex/renovation-r6e2`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

Independent review marked R6E.1 `NEEDS FIX`. Its successful unaffected Menu, PhotoViewer,
Community, privacy, localization, build and migration results remain historical evidence, but
cumulative R6 acceptance is not restored automatically. R6E.2 changes only the Messages
short-viewport layout and one focused component regression. It replaces the affected evidence
methods and wording without changing roles, privacy, messaging actions, routes, persistence,
dependencies, backend or schema.

The application diff from the inherited tested application is exactly two files, `36` insertions
and `2` deletions:

- `frontend/src/app/messages/messages-page.scss` gives Report a real 24 CSS px target and lets
  short/narrow Messages use document flow instead of compressing history beneath the composer;
- `frontend/src/app/messages/messages-page.spec.ts` preserves header → scrollable history →
  independent composer ownership and exercises the real Report button/dialog.

Git history and an exact red checkout show that the defect was **inherited**, not introduced by
R6E or R6E.1: no Messages source changed between the independently accepted R6D checkpoint and
the inherited R6E.1 application. The Messages workspace itself predates R6.

## Finding → correction → regression map

| Finding                                                                                                    | Correction                                                                                                                                                                   | Direct evidence                                                                                                                                          |
| ---------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| At 720×450 CSS/DPR 2, the composer covered message history and Report; Report centre hit `#message-draft`. | Retain a 34 rem short-viewport workspace in document flow; make Report inline-flex and 24 px high.                                                                           | Exact inherited red exits non-zero; green has 182 px usable history, no composer overlap, Report owns its centre hit, and pointer/Enter open the dialog. |
| Centre-to-centre spacing could pass a small target whose 24 px circle intersected a large neighbour.       | Direct size first; otherwise compare the 12 px target circle with a peer circle or actual/effective clickable rectangle, with 0.25 px tolerance.                             | `9/9` deterministic cases, including red Messages coordinates; 895-record route inventory has zero failures.                                             |
| Generic route evidence did not prove named content/actions.                                                | Fourteen declarative route specs require expected heading, route-specific critical content and named control, with real pointer and keyboard probes.                         | `194/194` assertions; 564 available, 331 excluded, 454 direct-size, 108 spacing and 2 evidenced inline-link decisions.                                   |
| R6E.1 Menu baseline used incorrect phase metadata.                                                         | Run exact pre-fix checkout with `R6E1_PHASE=baseline`; bind final runs to tested SHA.                                                                                        | Baseline Chromium `16/17`, one `1.0885:1` failure; final Chromium `68/68`, Firefox `34/34`, WebKit `34/34`, minimum `9.6002:1`.                          |
| Menu current-page and focus claims were incomplete.                                                        | Assert exactly one current Collections link and distinct styling; separate sequential Tab from programmatic focus-visible inspection.                                        | 32 originals and 136/136 final assertions with raw focus/current evidence.                                                                               |
| Axe hidden glyphs lacked owner/applicability evidence.                                                     | Retain owner, accessible name, ARIA snapshot/state, status context and computed colours; measure meaningful non-text state and use N/A only for redundant/decorative glyphs. | 14 zero-violation scans; 240 nodes → 175 pass / 65 N/A / 0 unresolved; 171/171 owning controls verified.                                                 |
| Community return was called exact source focus.                                                            | Record `Discuss` origin and the same card's stable `Open post` restored action.                                                                                              | Atomic journey `12/12`; implementation unchanged and no overclaim.                                                                                       |
| Corrected R6D docs were not explicitly bound.                                                              | Snapshot corrected R6D package/report and record exact Git blobs.                                                                                                            | Evidence contract metadata names both paths and blob IDs.                                                                                                |

## Correct target geometry

The minimum is 24×24 CSS px. A target passes directly when its effective clickable rectangle is at
least 24 px in both axes. Otherwise a 12 px circle is centred on it. Two undersized targets use
circle-circle geometry; a larger neighbour uses its actual/effective rectangle, including an
associated checkbox-label union. Boundary contact within 0.25 CSS px passes; deeper overlap fails.
Closed `<details>` descendants are unavailable while `<summary>` remains independently measured.
The inline-text exception requires explicit semantic and layout evidence and is not granted to all
anchors.

## Gate summary

- Messages red/green: exact inherited failure and exact application pass;
- geometry unit matrix `9/9`; declarative reflow `194/194`, 14 routes, zero failures;
- Menu baseline `16/17`; final Chromium `68/68`, Firefox `34/34`, WebKit `34/34`;
- Axe: 14 scans, zero violations, `240/240` mapped and zero unresolved;
- PhotoViewer canonical `45/45`, guest `401`, other user `404`, real derivatives and exact cleanup;
- Community `12/12`, truthful same-card stable-action return and exact cleanup;
- focused Angular `8/8`; full Angular `779/779` in `102/102` files;
- lint, scoped Prettier and RU/EN `3784/3784`: pass;
- optimized web/native `692.87 kB / 162.10 kB`; Messages CSS `6.60 kB`; limits unchanged;
- each build retains 24 warnings: one initial-bundle plus 23 component-style warnings;
- PostgreSQL role/privacy `2/2`; sole/current/no-drift Alembic `20261031_0071`;
- final synthetic rows and storage objects zero; stack/volumes/network removed and ports free.

One first PhotoViewer evidence attempt timed out while waiting for exact focus restoration after
the dialog had closed. Its graph still cleaned exactly. Without an application change, two complete
immediate reruns then passed `45/45`; the failed attempt is retained as an automation-timing
observation rather than hidden or represented as a product correction.

The reflow claim remains **200%-equivalent geometry** (720×450 CSS, DPR 2), not actual zoom.
Actual browser/text zoom, physical touch geometry, VoiceOver, NVDA, physical Safari/iPhone,
native-device runtime, production, deployment and release-candidate behavior remain `NOT TESTED`.
Independent acceptance and cumulative R6 acceptance remain pending. R7A/R8 did not start.
