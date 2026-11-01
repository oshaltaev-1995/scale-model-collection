# R6B Global Shell, Navigation & Product Information — run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Verdict:** local `PASS`; independent R6B acceptance pending

**Branch/base:** `codex/renovation-r6b` from independently accepted
`ed88158de27e2652cbe79e950b55670205dd9964`

**Tested application SHA:** `9689b6f36de731b05b4070825418660344d3f640`

**Browser harness SHA-256:**
`3b4b2b4023971cfb90961f8a256e20d9d96e2878d7ff345f90703bf59d42c9c4`

**Schema:** unchanged; isolated PostgreSQL sole/current Alembic head `20261031_0071`, no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

R6B implements the Owner-approved PRD-12 split between work navigation and predictable product
information. Authenticated sidebars/drawers now contain tasks; the compact workspace footer holds
the six approved information destinations. The public footer uses the same six, while local/native
intentionally omits Guidelines and Support. Routes and legal content remain present, Privacy &
sharing remains a task, and no About route was added.

Apps is Web-first without overstating native readiness. Theme remains a three-state preference with
clear monitor/sun/moon representations and a current-state accessible name. Support uses one
semantic terracotta role; the three undefined rust shell references are gone. Contacts available
and unavailable states are both verified. Backend behavior, route guards, auth/session mechanics,
PWA behavior, Catalogue/privacy/domain contracts and storage boundaries are unchanged.

## Reviewable application commits

| Commit    | Purpose                                                                                                          |
| --------- | ---------------------------------------------------------------------------------------------------------------- |
| `98b1422` | shell/footer IA, semantic tokens, ThemeSelector, Apps/auth/legal/Contacts/Support presentation and focused tests |
| `8d288a5` | inert modal backgrounds, 44 px compact theme target and corrected light-shell Appearance contrast                |
| `9689b6f` | valid conditional `aria-controls` and named language groups after expanded Axe inspection                        |

## Changed surfaces and preservation

| Area                  | Implemented                                                                 | Preserved                                                                        |
| --------------------- | --------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Public shell          | compact destinations, six-link footer, Support accent, drawer isolation     | Catalogue/auth routes, locale, focus return, no mega-nav                         |
| Workspace shell       | legal links removed from work list; six-link footer; contrast/target repair | role/capability links, Privacy & sharing, account/logout, current-page semantics |
| Native/local          | exact four-link footer, 44 px theme control                                 | on-device/account distinction, HTTPS external account, storage semantics         |
| Apps                  | Web first, native status retained                                           | no invented release/store claims; Portable separation text                       |
| Auth/status/legal/404 | bounded natural-height and wrapping adjustments                             | auth/legal/PWA meaning and behavior                                              |
| Contacts              | distinct labels/actions and safe long-value wrapping                        | truthful unavailable state and current configuration API                         |

## Executed gates

| Command/gate                | Final result                                                                 |
| --------------------------- | ---------------------------------------------------------------------------- |
| focused Angular             | `5 passed` files, `26/26` tests                                              |
| full Angular                | `102 passed` files, `755/755` tests                                          |
| `npm run lint`              | exit `0`                                                                     |
| changed-file Prettier       | exit `0`                                                                     |
| `npm run i18n:check`        | `3777` EN / `3777` RU                                                        |
| XLIFF XML validation        | exit `0`                                                                     |
| `npm run build`             | exit `0`; optimized/localized                                                |
| `npm run build:native`      | exit `0`; optimized/localized                                                |
| isolated browser            | exit `0`; `50` assertions, `13` captures                                     |
| Axe                         | `13` scans, `0` violations; `43` contrast incomplete nodes manually reviewed |
| Alembic heads/current/check | exit `0`; sole/current `20261031_0071`; no generated operations              |
| exact fixture cleanup       | exit `0`; 6 targeted users and all related fixture rows absent, 0 objects    |
| stack removal               | exit `0`; no `oma-r6b` container, volume, network or listener remains        |

The first changed-file Prettier attempt included XLIFF, for which this repository's Prettier has no
parser. That failed invocation is retained; the supported changed source set passes Prettier and
both XLIFF files pass `xmllint` plus the repository parity check. One evidence-only browser rerun
was also started from the wrong working directory and failed while writing its JSON after browser
work; it is retained separately. Two guarded cleanup attempts stopped before mutation until the
required fixture opt-in variables were supplied; the final exact cleanup passes with zero
residuals. None of these diagnostic invocation errors is presented as an application failure.

## Browser and visual evidence

The final real campaign used the optimized localized bundle with real Angular routing, isolated
PostgreSQL, Garage, FastAPI and worker. The ordinary synthetic participant authenticated through
the real API. Unavailable Contacts, offline state and native runtime selection were the only
bounded presentation injections.

| Original                                      | State                               | Locale/theme/viewport |
| --------------------------------------------- | ----------------------------------- | --------------------- |
| `01-login-en-light-1440.png`                  | public Login/header                 | EN/Light/1440         |
| `02-register-ru-dark-390.png`                 | long Register/legal acknowledgement | RU/Dark/390           |
| `03-short-404-footer-en-light-320.png`        | short-page footer                   | EN/Light/320          |
| `04-long-privacy-footer-ru-dark-1440.png`     | long legal footer                   | RU/Dark/1440          |
| `05-public-drawer-ru-dark-320.png`            | public modal navigation             | RU/Dark/320           |
| `06-workspace-shell-footer-en-light-1440.png` | ordinary workspace and footer       | EN/Light/1440         |
| `07-workspace-drawer-ru-dark-390.png`         | authenticated mobile drawer         | RU/Dark/390           |
| `08-apps-web-first-en-light-768.png`          | Web-first Apps hierarchy            | EN/Light/768          |
| `09-support-ru-dark-320.png`                  | Support hero/semantic accent        | RU/Dark/320           |
| `10-contacts-available-en-light-768.png`      | configured email actions            | EN/Light/768          |
| `11-contacts-unavailable-ru-dark-390.png`     | truthful unavailable channels       | RU/Dark/390           |
| `12-local-native-shell-ru-dark-390.png`       | local/native shell and footer       | RU/Dark/390           |
| `13-offline-banner-en-light-390.png`          | offline banner/header wrapping      | EN/Light/390          |

All 13 final files were inspected at original resolution. There is no document-level horizontal
overflow, broken image, floating footer, obscured action or unintended theme inversion. Tested
menu controls are at least 44 px high; compact public/workspace drawer selectors and native theme
control are 44 px. The workspace full selector is 65.56 px including its visible label.

The expanded Axe output initially identified unsupported `aria-label` on ungrouped language
containers and `aria-controls` pointing to absent conditional drawers. Both were corrected before
the final run. The remaining 43 `color-contrast` incomplete nodes are automated uncertainty over
gradient/composited backgrounds, not declared passes; manual source-resolution inspection and the
explicit shell-label assertion found no remaining changed-shell blocker.

## CSS and bundle accounting

Accepted initial bundle: `686.31 kB` raw / `161.15 kB` transfer estimate. Final web/native initial
bundle: `690.29 kB` / `161.80 kB`, a `+3.98 kB` / `+0.65 kB` delta.

Changed source-style byte deltas from the accepted base:

| File                        | Before |  After | Delta |
| --------------------------- | -----: | -----: | ----: |
| `app.scss`                  |  5,178 |  6,097 |  +919 |
| `app-shell.global.scss`     | 15,139 | 15,599 |  +460 |
| `design-system.global.scss` | 12,360 | 12,762 |  +402 |
| `apps-page.scss`            |  4,670 |  4,924 |  +254 |
| `auth-page.scss`            |  5,555 |  6,325 |  +770 |
| `legal-page.scss`           |  1,179 |  1,823 |  +644 |
| `support-project-page.scss` |  3,498 |  3,471 |   -27 |
| `theme-selector.scss`       |  1,576 |  1,846 |  +270 |

Build warnings remain honest: final compiled `app.scss 5.02 kB`, `auth-page.scss 5.16 kB` and
`apps-page.scss 4.06 kB` exceed the 4 kB warning thresholds but remain below the unchanged 8 kB
hard errors. Other inherited warnings, including near-limit Catalogue components and the 500 kB
initial warning, remain. No budget or optimization was altered. The source audit finds zero
remaining references to `--ov-rust-300/400/500`.

## Evidence, cleanup and limits

Evidence root: `artifacts/renovation-2026/R6B-20261101-01/`

Archive: `artifacts/renovation-2026/R6B-20261101-01.zip` with external
`R6B-20261101-01.zip.sha256`. The archive contains the raw final logs/exit codes, diagnostic failed
invocations, browser JSON, full Axe targets, 13 originals and their hashes, source/token/size audit,
schema evidence, exact cleanup and final Git state. Its checksum is kept outside the archive to
avoid a circular payload.

Not tested: Firefox, WebKit, physical Safari/iPhone/native devices, screen readers, full 200% zoom,
production network/service worker, production data and production deployment. Backend tests are
inherited because no backend/application contract changed; the real stack and schema checks are
fresh R6B evidence.

R2-UI-002 Item Edit remains R6C; all other explicitly deferred R6A findings retain their R6C/R6D/
R6E/R8 ownership. R6B does not claim closure for Wishlist states, collector core, Analytics,
admin/social density, pluralization, cross-browser or device acceptance.

R6B stops here. No PR, merge, deployment or later package has started.
