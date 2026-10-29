# R3B.3 Home Image Recovery Isolation

**Date:** 2026-10-29

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3b2` at
`9f76f2e3e30a058c5c2360579175c218a46a21cc`

**Tested application code:** `2a29b22949a45b6704579e7239e193b6c81f45d6`

**Package branch:** `codex/renovation-r3b3`

**Alembic:** unchanged sole head `20261029_0067`; no migration

## Boundary

R3B.3 closes one bounded Home-only race found after independent review accepted all four R3B.2
corrections. The package changes the existing Home recovery state, its template bindings and
component regressions. It does not change the owner-image DTO/projector, API, schema, storage,
publication eligibility, private-media ownership, accepted collector presentation or upload flows.

R3C, Navigator, selected-Collection scope, Analytics, R6, factory and production work remain
outside this package.

## Finding → correction → regression

| Finding                                                                                                                                                                                                                                                                                                                    | Correction                                                                                                                                                                                                                                                                                                                                                                                                                                        | Regression evidence                                                                                                                                                                                                                                                                                                                                                                                 |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Home shared one logical failure flag across Recent and Search. If one section refreshed the same item to a newer URL while the old shared recovery remained pending, its late error—or a later error after partial success—hid the unaffected image too. A section refresh also cleared the other section's failure state. | Keep the one automatic allowance shared by logical item/link/source/media identity, but key visible failure by exact occurrence (`recent` or `results`) and URL/expiry transport. Generation checks decide whether a pending callback is still applicable. Search and dashboard refresh clear only their own occurrence failures. Success clears only the occurrences it actually updated; failure marks only still-current captured occurrences. | The red baseline reproduced `3 failed / 13 passed`. Actual `loadSearch()`, `loadDashboard()` and image-error handlers now cover both refresh orders, late failure, partial late success followed by renewed delivery failure, shared success, shared unavailability and the one-request bound. Final Home is `16/16`; the three affected image components are `116/116`; full Angular is `604/604`. |

## State and callback contract

- `imageRecoveryStates` remains keyed by logical item/link/source/media identity. It preserves the
  R3B.2 rule that changing a signed URL or expiry does not create another automatic attempt.
- Visible failure state is keyed by Home occurrence plus the exact transport revision. A failed
  Recent thumbnail cannot hide a different Search transport, and vice versa.
- Each request captures Home generations and each occurrence's exact transport. A callback may
  update, hide or clear only an occurrence whose generation, item, Catalogue link, media identity
  and transport still match.
- A late success may update the still-current occurrence while leaving an independently refreshed
  occurrence untouched. A late error marks every captured occurrence that is still current, but no
  replacement occurrence.
- Refreshing Search clears only Search failure presentation; refreshing the dashboard clears only
  Recent failure presentation. The logical one-attempt state remains shared and bounded.
- Explicit Retry keeps its existing meaning: reset the shared allowance for an intentional retry,
  clear only the selected occurrence failure, then reuse the same protected item refresh.

## Compatibility, privacy and inherited evidence

- Source priority remains ready private photo → eligible Catalogue photograph/illustration →
  placeholder. No image bytes or rights data are copied.
- Home's compact unavailable presentation, RU/EN strings, Light/Dark styles and responsive layout
  are unchanged. The template change passes occurrence identity only; it adds no text or visual
  element.
- Collector surfaces still omit administrative illustration provenance and show only an explicit
  required public credit.
- No application-backend, worker, schema, fixture or storage code changed. R3B.2's accepted real
  PostgreSQL + Garage + worker + API + browser evidence, exact `17/17` cleanup and R3B.1 backend
  evidence at `9006e012b081c96d9da3ff196ace07b2788a3ecb` are inherited rather than rerun.
- No new screenshot is warranted for a state-isolation-only correction with unchanged strings,
  layout and styles. The accepted R3B.1/R3B.2 visual originals remain the presentation evidence.

## Verification and stop

- expected red Home baseline: `3 failed / 13 passed`;
- final Home: `16/16`; affected Collection/Home/detail image components: `116/116`;
- full Angular: `93` files / `604` tests;
- Angular lint, changed-file Prettier and RU/EN parity (`3,596 / 3,596`) pass;
- optimized localized web and native builds pass. Initial bundle remains `667.76 kB`; inherited
  warnings remain, including unchanged `home-page.scss` at `7.98 kB`;
- Alembic remains the inherited sole head `20261029_0067`; database checks are not applicable to
  this frontend-only package.

Evidence is under ignored root `artifacts/renovation-2026/R3B3-20261029-01/`, including the red
baseline, final focused/full/static/build logs, an executed-versus-inherited gate record and the
sanitized evidence ZIP.

Stop after the documentation commit and normal branch push. No PR, main merge, deployment,
production migration, real-data mutation, factory execution or automatic R3C is part of R3B.3.
