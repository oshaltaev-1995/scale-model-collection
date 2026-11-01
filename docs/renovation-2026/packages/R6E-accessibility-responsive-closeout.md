# R6E — Accessibility & Responsive Visual Closeout

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; cumulative R6 is a candidate for independent acceptance

**Independently accepted base:** `codex/renovation-r6d` at
`cc9422be4c3cbcd35aa51125113dc1bd959653b7`

**Package branch:** `codex/renovation-r6e`

**Tested application:** `66f8e0062c3d0b3426a389f8ddd9ffa41ea10a6b`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R6E freezes the accepted R6B–R6D visual system through representative browser, reflow, keyboard,
focus, semantic, localization, theme and capability checks. It is a closeout, not a redesign. It
changes no route architecture, product policy, backend DTO, authorization predicate, persistence,
schema or migration. R7, R8 and production work did not start.

Firefox 153.0 and WebKit 26.5 were installed into the local Playwright cache for the repository's
existing Playwright 1.62.1. No dependency or lockfile changed. Chromium was 151.0.7922.34.

## Confirmed finding → smallest correction → regression

The accepted checkpoint was tested before application edits. Four current semantic patterns, and
no broader visual-system defect, required correction.

| Finding                       | Observable baseline failure                                                                            | Correction                                                           | Regression evidence                                                                      |
| ----------------------------- | ------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Community Post actions        | `aria-label` on a generic action container was indeterminate/invalid without an allowed semantic role. | Add `role="group"` while preserving every action and state.          | Red semantic run; component assertion; final Chromium/Firefox Axe.                       |
| Catalogue candidate strip     | Labelled focusable candidate strip lacked a compatible group role.                                     | Add `role="group"`; selection, scrolling and Owner rights unchanged. | Red semantic run; workspace component assertion; final Axe/ARIA snapshot.                |
| Admin invitations empty state | The header-only table produced an unresolved header/data-cell association.                             | Render one localized five-column empty data cell.                    | Red semantic run; empty-state/`colSpan` assertion; populated and empty table inspection. |
| Collections view switch       | Firefox exposed the same prohibited-ARIA pattern on the labelled generic switch container.             | Add `role="group"`; pressed buttons and view state unchanged.        | Firefox red `1 failed / 58 passed`; green `59/59`; final Firefox Axe.                    |

The application diff is ten files, `32` insertions and one deletion. There is no stylesheet,
backend, schema, product-state or permission change.

## Cross-browser and interaction result

The real isolated PostgreSQL + Garage + FastAPI + worker + optimized Angular stack used exact
synthetic R2D2D/R3B/R5B/R5C/R5D/R5E fixtures.

- Cross-browser closeout: `77/77` broad-matrix assertions plus `13/13` exact physical-Item
  PhotoViewer assertions; `29` originals (`16` Chromium, `5` Firefox, `8` WebKit), `23` ARIA
  snapshots and `23` target samples.
- Chromium retained the broad 1440/768/390/320 matrix. Firefox and WebKit covered meaningful
  public, collector, social, Owner and Reviewer states in both themes/locales.
- Every settled capture had no document-level horizontal overflow and no broken final image.
- Real smoke actions passed: Followers DELETE/count, Community publish/reaction-or-save and return,
  Saved target/return plus neutral unavailable removal, Notification mark-read/exact target/
  `#discussion`/return, and keyboard Message Send.
- Owner actions remained visible, Reviewer remained read-only, and capability-aware navigation did
  not acquire an unauthorized task.

### AUD9-015

Automated WebKit/Chromium PhotoViewer regression passed. A real UI upload to a synthetic physical
`CollectionItem` passed through Garage, finalize and the real worker; its detail projection then
reported `display_image.source=personal`. Keyboard activation on `/items/:id` moved focus inside
the named dialog; Escape and visible Close returned focus to the exact opening control; the
contract also passed after narrowing to 390 CSS px. WebKit exercised truthful unavailable private-
derivative delivery and `prefers-reduced-motion: reduce`. This is not physical Safari/iPhone
acceptance.

## Accessibility incomplete disposition

The local current-state Chromium baseline differed in fixture volume from the historical R6D
count: zero violations and `579` incomplete nodes (`564` contrast, `14` prohibited-ARIA, one table
association). Final Chromium has zero violations and no ARIA/table incomplete; its `575` remaining
incomplete nodes are all color-analysis limitations.

The semantic disposition has four distinct corrected patterns and zero known invalid ARIA/table
patterns left. Contrast was grouped instead of manually clicking each node:

- `439` gradient-background nodes map to six text-bearing shell token roles. Twelve endpoint
  measurements (six roles × solid and lightest 6% overlay) are valid; the minimum is `4.59:1`.
- `118` non-text glyph nodes are `aria-hidden` decorative glyphs whose named parent controls remain
  in the ARIA snapshots.
- `17` partially obscured and one background-image case were inspected in settled originals.
- corrected material contrast patterns: zero were required after deterministic evaluation;
  materially unresolved text/control patterns: zero. Axe still mechanically labels the `575` raw
  nodes incomplete, and the raw results remain in evidence rather than being hidden.

Final sampled Firefox/WebKit Axe also reports zero violations. Its remaining incomplete entries are
the same grouped non-text/gradient limitations; Collections/Admin/Saved semantic samples are clean.
This is an accessibility-tree/source closeout, not screen-reader certification.

## Reflow, keyboard, target and theme closeout

- Documented 200% equivalent: 720×450 CSS viewport at device scale factor 2, producing 1440×900
  physical output and exercising responsive media queries. All `14` required routes reflowed with
  no document overflow, broken settled image, lost content or unreachable primary control.
- `68/68` supplemental assertions cover those routes, six keyboard journeys and System theme under
  light/dark OS preferences.
- Representative keyboard journeys cover skip link, ThemeSelector, Login error action, Item
  Edit/Cancel, real Message Send, Owner technical disclosure, Reviewer inspection and Owner
  moderation. The main cross-browser harness additionally covers mobile drawer Escape/focus,
  PhotoViewer, Community, Saved and Notification return focus.
- Target sampling observed `194` sub-24-pixel element boxes across browsers: category A standalone
  actions `0`; category B inline text links `43`; category D native checkbox boxes inside clickable
  labels `151`. All requested standalone commands/tabs/chips were at least 24 CSS px in both
  dimensions. Physical touch testing remains R8.
- Explicit Light, Dark and System-following-light/dark passed without media recoloring or product
  state changes. Reduced motion retains feedback without essential motion.

`OWNER-UX-020`: **presentation/accessibility slice CLOSED; independent transactional sections
intentionally preserved.** Acquisition, packaging, Tags and characteristics remain separate saves;
R6E did not invent a Save-all transaction.

## Repository gates

| Gate                 | Result                                                                                                             |
| -------------------- | ------------------------------------------------------------------------------------------------------------------ |
| behavior red/green   | initial semantic `3 failed / 36 passed` → `39/39`; Firefox view-switch `1 failed / 58 passed` → `59/59`            |
| focused Angular      | `44/44`                                                                                                            |
| full Angular         | `778/778` in `102/102` files                                                                                       |
| lint / i18n          | pass; RU/EN `3784/3784`                                                                                            |
| formatting           | scoped supported changed files pass; XLF is well formed; diff check pass                                           |
| optimized web/native | pass; `692.57 kB / 162.00 kB`, versus accepted `692.57 / 162.02` (`+0.00 / -0.02 kB`)                              |
| component budgets    | unchanged 4/8 kB; existing warnings retained; workspace and Media Review remain `8.00 kB`, Logos `7.98 kB`         |
| schema               | sole/current `20261031_0071`; `alembic check` clean; no migration                                                  |
| cleanup              | all exact fixture rows/objects absent; `oma-r6e` containers, volumes and network removed; six package ports absent |

Backend product source did not change. Existing role/privacy contracts were exercised by real API
browser actions and inherited from the independently accepted R6D base; a broad backend replay was
not warranted.

## Cumulative disposition and remaining boundary

The final R6 matrix in `BACKLOG.md` closes the repository-level presentation/accessibility slices
for R2-UI-001/002/003, AUD7-001, AUD9-011/014/018/019/020/021/022, OWNER-SOC-003/004,
OWNER-UX-018/019/020/022/023 and PRD-09/10/11/12/14. AUD9-015 is closed only as an automated
Chromium/WebKit regression; physical Safari/iOS remains intentionally deferred to R8.

Actual VoiceOver/NVDA interaction, physical Safari/iPhone, native-device runtime, production,
deployment, email/storage/worker release behavior, backup/rollback and exact release-candidate
digests remain `NOT TESTED` here. They are not hidden R6 failures; they are explicit R8/device and
release boundaries.

R6 is a candidate for cumulative independent acceptance. It is not declared independently accepted
by this package.
