# Package R1B — Guest Catalogue Continuity

**Run:** `R1B-20261027-01`

**State:** complete

**Package verdict:** `PASS`

**Programme verdict:** `PARTIAL`

**Branch:** `codex/renovation-r1b`

**Verified base:** R1A `685582b7e990b99c372544a2880cc940e3d1014b`

**Schema/data/deploy changes:** none

## Objective

Close `AUD1-001` by keeping the published Catalogue continuous for anonymous visitors while
preserving the participant-only Exchange policy and the global expired-session protection.

## Root cause

The public Catalogue item endpoint returned the detail DTO to a guest, after which
`CatalogueDetailPage` unconditionally called
`GET /api/v1/catalogue/items/{id}/exchange-offers`. That endpoint intentionally requires
`ParticipantAuth`. Its guest `401` passed through the shared auth interceptor, which correctly
called `expireSession()` for a protected API response and moved the otherwise public Catalogue
route to Login.

The defect was therefore an unauthorized request made by a public page, not a missing permission
on the Catalogue detail and not a reason to broaden Exchange access.

## Corrected contract

1. A guest can open published Catalogue list, detail, public image/characteristics, manufacturer,
   and series routes in RU and EN, including hard-load, refresh, and browser back.
2. A guest Catalogue detail never requests the participant-only Exchange-offers endpoint.
3. When Exchange is enabled, the guest sees a localized sign-in invitation with a detail
   `returnUrl`; when disabled, the Exchange section stays hidden.
4. An authenticated participant continues to request Exchange offers normally.
5. A protected `401` still triggers the existing session-expiry path. No global interceptor
   exception was added.
6. Collection access, Wishlist mutation, Messaging, Exchange mutation, and other private actions
   keep their existing authorization requirements.
7. Public Catalogue DTOs keep neutral ownership/Wishlist state and omit the tested private
   collection fields.

## Included

- an authentication guard at the single Catalogue-detail Exchange load boundary, covering initial
  load, retry, and pagination;
- localized guest Exchange prompt and sign-in action in EN/RU;
- unit regression proving that a guest does not call Exchange and is not shown a false empty state;
- integration coverage for guest and invalid-session-cookie Catalogue list/detail/provenance and
  a private-field denylist;
- Playwright coverage for RU/EN direct URL, refresh, list → detail → back, manufacturer/series
  links, public image rendering, 320/390 px overflow, Exchange capability ON/OFF, protected `401`,
  and unchanged authenticated-shell expiry;
- a browser run against a real isolated backend Catalogue row, in addition to deterministic
  route-backed rendering coverage;
- a fail-closed, namespaced `make e2e` fixture that creates that row only in an explicitly enabled
  `SMC_ENVIRONMENT=test` / `*_test` database and removes it after the suite;
- full frontend, backend, browser, i18n, migration, dependency, and hygiene gates;
- this package, run report, decision, backlog, and status reconciliation.

## Excluded

- public access to Exchange offers or any backend authorization-policy change;
- a global `401` bypass or a Catalogue-specific interceptor allowlist;
- successful authenticated production inspection, production mutation, deployment, merge, or
  migration;
- R1C, R2, redesign, Catalogue image work, or QA-object deletion;
- changes to R1A publication-consent controls.

## Acceptance result

| Requirement | Result | Evidence |
|---|---|---|
| Guest does not call protected Catalogue Exchange offers | `PASS` | Unit spy plus Playwright request capture remained empty in EN/RU and real isolated API flow. |
| Public list/detail and invalid cookie | `PASS` | Integration list/detail/provenance return 200; real browser hard-load and refresh remain on detail. |
| RU/EN list → detail → back and maker/series links | `PASS` | Deterministic and real-backend Playwright navigation matrices. |
| Public image and mobile Catalogue | `PASS` | Deterministic public-image render; 390 px EN and 320 px RU overflow checks/screenshots. |
| Exchange capability ON/OFF | `PASS` | Real ON capability and protected API; browser OFF capability; existing in-process backend route-boundary feature-gate test. |
| Guest/authenticated/expired session | `PASS` | Guest suppression, existing authenticated Exchange coverage, real protected 401, and authenticated-shell redirect regression. |
| Private information stays absent | `PASS` | Public DTO denylist and neutral ownership/Wishlist assertions in integration and real-backend browser setup. |
| R1A privacy controls | `PASS` | Unmodified R1A sources plus full backend suite, 1741 passed. |
| Frontend runner and localized build | `PASS` | 88 files / 455 tests; lint, format, EN/RU builds, and 2850/2850 i18n units. |
| Full browser suite | `PASS` | Clean isolated `make e2e`: 179 passed, 1 explicitly conditional skip, 0 failed; real R1B API scenario included. |
| Alembic and security hygiene | `PASS` | Sole current/head `20261023_0061`, no generated operations; dependency, secret, link, Compose, and diff checks passed. |
| Deployment | `NOT APPLICABLE` | Explicitly prohibited in R1B. |

## Evidence boundaries

- The real isolated Catalogue fixture contains no catalogue image. Public image rendering was
  exercised with a deterministic public DTO and the repository's existing media/API regressions;
  R1B did not create or modify Catalogue imagery.
- The browser Exchange-OFF response was deterministic route-backed coverage; the real backend OFF
  authorization/capability behavior is covered by the existing in-process ASGI route-boundary
  test.
- Authenticated Exchange UI behavior retains existing unit/browser coverage, while the R1B expiry
  regression sends the Exchange request to the real protected endpoint. The real guest Catalogue
  browser scenario used the isolated backend and was not mock-only.
- Current production SHA and production candidate behavior remain `NOT VERIFIED` / `NOT TESTED`.

## Rollback

R1B has no schema or data migration. A normal Git revert of the R1B commit restores the previous
frontend behavior and tests. No production rollback exists because R1B was not deployed.

## Release-gate assessment

The cumulative R1A + R1B candidate is ready to enter a protected release gate, not ready to deploy.
That gate must bind an immutable commit, verify current production SHA, confirm backup/rollback and
deployment access, repeat candidate-scoped checks as required, and run authorized post-deploy
production smoke.

R1A is a smaller privacy-only change and can be released independently if R1B release preparation
would delay it. Its P1 privacy nature makes that split reasonable, but it still needs a separate
protected release gate and explicit deployment authorization.

## Stop condition

Stop after R1B. No R1C, R2, redesign, merge, release, or deployment is included or started.
