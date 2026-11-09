# R8B3.1 — interface recheck and technical acceptance preparation

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`

**Materials base:** `3ad0b6320e5de2e8485373833b3e72f1b9e2d314`

**Branch:** `codex/renovation-r8b3-1`

**Scope:** evidence runners, isolated synthetic execution and documentation only. No application,
backend, schema, migration, dependency, lockfile or release-tool change.

## Outcome

R8B3.1 narrows the R8B3 claims to what its runners actually asserted, fills the specified weak
rows on the unchanged candidate and prepares an executable technical-acceptance plan.

- all 52 router rows and 18 action families now state `ACTION`, `OPENED` or `INHERITED` with an
  exact runner/scenario source;
- no-token verification/reset, Terms→Privacy, Contacts, visible Home→Feed, loaded Reviewer Media
  Review and settled Admin/workspace captures are newly proved;
- A and B created an exact post/comment through the UI; A opened the exact notification target and
  returned with browser Back;
- Chromium, Firefox and WebKit each toggled and restored Appreciate on the same exact post;
- real Tab/Shift+Tab/Enter/Escape covered drawer and dialog focus return;
- native Firefox passed text-only 200% on a long page/form and normal 200% zoom interaction;
- desktop Safari loaded the real local Privacy surface;
- a guest Dark mobile close-icon contrast defect is confirmed and intentionally not fixed in the
  frozen RC1.

## Confirmed defect

`R8B3-UX-004` — guest mobile drawer close icon in Dark at 390 px computes foreground
`rgb(31, 41, 38)` over `rgb(30, 55, 48)`, contrast **1.17:1**. The control is 44×55.19 CSS px,
has accessible name `Close navigation`, Escape works and focus returns, but the visible icon is
nearly indistinguishable. Severity: **P2 accessibility**. The authenticated drawer uses
`rgb(243, 239, 229)` and passes at **11.12:1**. A fix changes frontend source and therefore needs a
new candidate SHA and separate authorization.

## Boundaries

- The two-account login setup used the real isolated session API; post, comment, link, Back and
  cross-engine reaction actions were UI-operated. No production account or data was used.
- Physical iPhone, Android and packaged-native runtime are `NOT TESTED`.
- VoiceOver is `NOT TESTED`: it was not already active and the package did not change the owner's
  macOS accessibility setting. The run report contains a no-login handoff route.
- Safari is a short desktop smoke, not a VoiceOver or full browser campaign.
- The original R8B3 ZIP remains historical and unchanged at SHA-256
  `14c41e6f8ae8150dabe6a115a6f67956dbdbc8c691a1820c63482c90cdfccc4a`.

## Deliverables

- [route/action reconciliation](../evidence/R8B31-route-action-reconciliation.md)
- [technical acceptance plan](../evidence/R8B31-technical-acceptance-plan.md)
- [evidence index](../evidence/R8B31-evidence-index.md)
- [run report](../reports/2026-11-09-R8B31-interface-recheck-technical-acceptance-prep.md)

Independent acceptance remains pending. Production is unchanged: `NOT TESTED / NOT DEPLOYED`.
