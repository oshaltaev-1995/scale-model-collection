# R6B — Global Shell, Navigation & Product Information

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; independent R6B acceptance pending

**Accepted base:** `codex/renovation-r6a` at
`ed88158de27e2652cbe79e950b55670205dd9964`

**Package branch:** `codex/renovation-r6b`

**Tested application:** `9689b6f36de731b05b4070825418660344d3f640`

**Alembic:** application/schema unchanged; isolated PostgreSQL reports sole/current
`20261031_0071` and `alembic check` clean

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary and accepted entry

Independent review accepted R6A at the exact base as a documentation/current-state visual audit
and design-contract package. R6B is the first bounded implementation slice under that contract.
It changes the Angular shell and the already-authorized auth/product-information presentation; it
does not change backend code, DTOs, authorization, capabilities, session behavior, legal meaning,
PWA logic, storage, schema, data or migrations.

The Owner accepted the detailed PRD-12 information architecture in the R6B authorization. This
package records that decision from R6B onward; it does not rewrite earlier records as though the
exact footer/sidebar composition had already been approved.

## Implemented information architecture

| Surface                 | Work navigation                                                     | Product-information footer                          |
| ----------------------- | ------------------------------------------------------------------- | --------------------------------------------------- |
| Public                  | Catalogue, Apps, Log in, Register, locale and appearance            | Apps, Terms, Privacy, Guidelines, Contacts, Support |
| Authenticated workspace | Product tasks, capability/role-gated tasks, Privacy & sharing, Apps | Apps, Terms, Privacy, Guidelines, Contacts, Support |
| Local/native            | On this device, external OMA account, locale and appearance         | Apps, Terms, Privacy, Contacts                      |

- Terms, Privacy Policy, Community Guidelines and Contacts left the authenticated desktop/mobile
  work navigation without removing their routes.
- Privacy & sharing remains an authenticated task and is not confused with Privacy Policy.
- No About route or second shell was added.
- Role/capability visibility is unchanged: ordinary, Reviewer and Owner Catalogue links remain
  distinct; Messages stays capability-gated; Moderation/Admin remain permission-gated.
- Footer flow is document-based rather than viewport-overlay based. Short 404, auth, long legal,
  workspace and native states were checked at the requested widths.

## Shared shell and product presentation

- Added one semantic Support accent family and removed all shell references to the undefined
  `--ov-rust-300/400/500` variables. Support uses a restrained terracotta heart without borrowing
  error or selected-Wishlist meaning.
- Preserved exactly `system`, `light` and `dark`. The selector now uses explicit monitor, sun and
  moon SVGs and announces `Appearance: <current preference>` in EN/RU.
- Raised compact theme controls to the shared 44 px control height. Mobile menu controls, native
  theme control and tested drawer theme controls meet the same target.
- Modal public/workspace navigation now makes the covered shell inert while open, preserves the
  existing focus trap/Escape/focus return, and exposes `aria-controls` only while the conditionally
  rendered target exists. Language switch containers are named ARIA groups.
- Corrected the light desktop sidebar Appearance label specificity after visual inspection found
  the child component color overriding the shell contrast role.
- Apps now leads with Web/browser, followed by truthful macOS and iPhone preparation states and
  then storage/Portable explanation. No unauthorized store/download link was introduced.
- Auth/session banners, legal acknowledgements, 404 and product-information layouts use bounded
  natural-height geometry. Authentication policy and banner behavior are unchanged.
- Contacts has a readable label/value grid, safe long-email wrapping and explicit available
  mailto actions. Both configured and unavailable states are evidenced, closing `AUD9-018` at the
  repository/package level.

## Regression and accessibility contract

Focused tests assert exact public/workspace/native footer sets, work-only authenticated navigation,
ordinary/Reviewer/Owner Catalogue matrices, capability-OFF Messages behavior, PWA status roles,
drawer state/focus isolation, current-page semantics, ThemeSelector state, Apps order, and Contacts
available/unavailable rendering.

The real isolated campaign used PostgreSQL, Garage, FastAPI, a real worker and the optimized
localized Angular build. It performed 50 assertions and 13 settled captures across EN/RU,
Light/Dark and 1440/768/390/320 CSS px. It used an ordinary synthetic participant through the real
auth API. Only two bounded presentation injections were used and identified: unavailable Contacts
configuration and browser offline state; the native shell was selected with the existing Tauri
runtime detection hook.

Axe reports zero violations on all 13 captures. Its final 43 incomplete nodes are contrast checks
requiring manual review because the affected elements sit on gradients/composited surfaces; the
originals were inspected, and the harness separately asserts the corrected sidebar label and
44 px control geometry. Earlier ARIA incomplete results exposed by the expanded log were corrected
before the final run.

## Verification summary

| Gate                           | Result                                                                                                |
| ------------------------------ | ----------------------------------------------------------------------------------------------------- |
| Focused Angular                | `5` files, `26/26` tests                                                                              |
| Full Angular                   | `102` files, `755/755` tests                                                                          |
| Lint / changed-file formatting | pass / pass                                                                                           |
| i18n / XLIFF XML               | `3777/3777` / pass                                                                                    |
| Optimized localized web/native | pass / pass; hard budgets unchanged                                                                   |
| Browser                        | `50` assertions, `13` captures, no overflow or broken images                                          |
| Axe                            | `13` scans, `0` violations; `43` manual contrast incomplete nodes                                     |
| Schema                         | sole/current `20261031_0071`; no drift; no migration                                                  |
| Cleanup                        | exact six-user fixture removed; zero residual users/follows/conversations/Catalogue items; no objects |

The optimized initial bundle is `690.29 kB` raw / `161.80 kB` estimated transfer versus the
accepted R5E/R6A baseline `686.31 kB` / `161.15 kB`: `+3.98 kB` raw and `+0.65 kB` transfer.
Known warning budgets remain visible; no 4/8 kB component hard limit or bundle setting was raised.
Changed warning-size components are `app.scss 5.02 kB`, `auth-page.scss 5.16 kB` and
`apps-page.scss 4.06 kB`, all below the unchanged 8 kB hard error limit.

## Evidence and limitations

Ignored evidence root:

`artifacts/renovation-2026/R6B-20261101-01/`

The final browser harness SHA-256 is
`3b4b2b4023971cfb90961f8a256e20d9d96e2878d7ff345f90703bf59d42c9c4`. The evidence archive is
`artifacts/renovation-2026/R6B-20261101-01.zip`; its checksum is deliberately external in the
adjacent `.sha256` sidecar to avoid a circular archive hash.

Chromium is tested. Firefox, WebKit, physical Safari/iOS/native devices, screen readers, 200% zoom,
production PWA/network behavior and production data remain `NOT TESTED`. A native optimized build
does not establish device acceptance.

R2-UI-002 remains open for targeted physical Item Edit verification in R6C. Wishlist paired-state,
collector/Analytics work remains R6C; admin/social density/copy/plurals remain R6D; cross-browser,
screen-reader and responsive closeout remains R6E/R8. No later package starts automatically.

## Stop

After documentation, evidence packaging, normal branch push and equality/cleanliness checks, stop
for independent R6B acceptance. No PR, merge, deployment, R6C, R6D, R6E, R7 or R8 is authorized.
