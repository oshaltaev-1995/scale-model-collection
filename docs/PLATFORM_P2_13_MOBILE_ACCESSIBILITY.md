# Platform P2.13 — Mobile, Responsive, and Accessibility Completion

## Closure status and boundary

P2.13 is complete as a frontend-only reconciliation of the frozen Collector Cabinet. It introduces
no backend or API change, domain change, migration, visual-system replacement, or P2.14 work.
Repository Alembic head remains `20260829_0012`.

## Session and navigation behavior

A 401 from a private/authenticated API request clears authenticated state once and navigates to the
existing auth entry. Concurrent 401 responses coalesce behind that transition. Guest authentication
requests—CSRF bootstrap, login, registration, verification, and password-reset operations—retain
their local error behavior and cannot start a redirect loop. Private content and the authenticated
shell disappear with the auth transition.

The localized skip link is the first useful hard-load keyboard stop and targets the single,
focusable `main` landmark in either shell. The first route activation does not steal that focus.
After a later meaningful SPA path change, the main target receives focus; query/filter mutations on
the same path do not. Existing dialog and mobile-drawer focus return remains authoritative.
Authenticated mobile navigation exposes `aria-current="page"`.

## Dialogs, tabs, disclosures, and labels

Wishlist create/edit and conversion dialogs use the shared focus directive, explicit dialog names,
modal semantics, Escape/focus return, dialog-local alert errors, busy state, disabled affected
controls, and duplicate-submit protection. Failed mutations preserve the draft. Wishlist list
requests cancel and generation-guard stale success, failure, and finalization; loading, failure with
Retry, and genuine empty state are distinct.

Collection state navigation is a complete tablist with one selected/keyboard-reachable tab,
Arrow/Home/End behavior, `aria-controls`, and a labelled tabpanel. Tables declare column scope and a
named Actions column. Item actions remain an ordinary disclosure of semantic buttons rather than
claiming unimplemented ARIA menu behavior. Repeated Collection Item, Wishlist, Tag, and photo
actions include human-readable Item/Tag/photo context without exposing IDs or filenames.

## Shared visual and motion rules

The focus treatment keeps the Cabinet brass ring and adds a dark walnut outer edge. The walnut edge
has greater than 3:1 contrast against dominant paper/ivory surfaces, while brass remains visible
against the dark shell. Compact touch-oriented Tag, photo, and Analytics actions use approximately
44×44 CSS px hit areas without enlarging their icons disproportionately.

With `prefers-reduced-motion: reduce`, nonessential transitions, card lifts, image scaling, and the
continuous import spinner stop. Loading text and state remain present, so reduced motion does not
remove status information.

## Loading and workflow state

Home does not present a default-Collection zero count before Collection loading resolves. Wishlist
and import history independently distinguish loading, recoverable failure, and successful empty
state. Import steps expose completed, current, and pending text in addition to styling. Existing
import/export, Analytics, Item history, photo, and lifecycle behavior is unchanged.

## Automated and responsive verification scope

The restored pre-P2.13 Playwright gate contains 50 mocked cases. P2.13 adds bounded checks for:

- login, Collections, Item, Wishlist dialog, Transfers, and Analytics with
  `@axe-core/playwright`, failing serious or critical WCAG-tagged findings;
- a 320×568 critical-flow smoke across auth, shell, Collections, Item, Wishlist, Transfers, and
  Analytics, including viewport-bounded dialog behavior;
- skip-link, SPA route focus, Collection tab keyboard operation, Wishlist Escape/focus return, and
  session expiry from Collection and Item requests;
- a 683×384 effective CSS viewport, equivalent to a 1366×768 desktop at 200% browser zoom;
- the existing 360×740, Pixel 7 (~412×839), 820 px tablet, desktop, 1920-wide, and EN/RU long-copy
  scenarios already present in the regression suite.

The axe smoke is deliberately narrow and is not a WCAG certification. Local scrolling inside a
data table or tab strip remains valid; document-level horizontal overflow is not.

## Verification result

Frontend formatting, lint, application/spec TypeScript checks, EN/RU catalogue validation, and the
localized production build pass. The unit suite passes 132 tests across 18 files. The restored
pre-P2.13 Playwright gate passes 50 of 50 cases, and the complete gate passes 62 of 62 cases,
including the six bounded axe smoke surfaces. Alembic remains at the single repository head
`20260829_0012`, and `alembic check` reports no new upgrade operations.

## P2.14 boundary

P2.14 retains the final Collection Core regression, security, tenant-isolation, and documentation
reconciliation. P2.13 does not make any claim about future Catalogue, public, social, marketplace,
or native-app surfaces.
