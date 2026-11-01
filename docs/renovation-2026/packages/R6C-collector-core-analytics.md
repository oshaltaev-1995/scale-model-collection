# R6C — Collector Core & Analytics

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; independent R6C acceptance pending

**Accepted base:** `codex/renovation-r6b` at
`9da45167d026e9a1900563f650178a4855521ef5`

**Package branch:** `codex/renovation-r6c`

**Tested application:** `0bb4dc37d4865770168a0721f9e68a72d2ef0587`

**Alembic:** backend/schema unchanged; isolated PostgreSQL reports sole/current
`20261031_0071` and clean drift check

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary and outcome

Independent review accepted R6B at the exact base. R6C changes only the authorized ordinary
collector presentation and accessibility boundary: Home, Collections, physical Item/editor/photo
surfaces, Wishlist, public Catalogue/maker/series, Analytics, Transfers and owner settings. It
preserves the R6B shell/footer/theme information architecture and changes no backend product code,
DTO, authorization, storage, schema, data or migration.

The shared visual lanes now express standard tasks and wide workspaces without route-specific
maximum widths. Home/Item/Account/Profile/Privacy use the task lane; Collections, Catalogue,
Analytics and Transfers use the wide lane where their data benefits. Narrow layouts stack
structurally without horizontal page dependence.

## Implemented collector presentation

- Physical Item remains media-first. Name, essential facts, Collection/lifecycle context and
  primary actions precede specialist disclosures. The Edit action now uses the shared primary
  control contract, and the heading outline no longer skips from `h1` to `h3` before `h2`.
- Description and private notes remain distinct. Acquisition, packaging, Tags and characteristics
  retain independent drafts and saves; progressive disclosure was made calmer without inventing a
  Save-all transaction.
- Personal ready photo, eligible Catalogue fallback, delivery-error and true placeholder states
  retain their accepted R3 semantics. Catalogue photograph/prototype labels, explicit required
  credit and Add/manage-photo action occupy separate flow regions and do not cover the artwork.
- Wishlist buttons on list/detail/maker/series surfaces use a neutral outline heart when absent and
  a filled terracotta heart when present. Text and `aria-pressed` also distinguish the states, so
  color is not the sole signal. Wishlist remains separate from Saved.
- Catalogue detail exposes the current canonical maker/series destinations. Existing NAP and
  Saratov query-backed public groups remain authoritative; no taxonomy or alias layer was added.
- Analytics deliberately uses the desktop workspace, reflows remaining panels after disclosure
  collapse, and keeps lost/disposed truthful but visually secondary. Scope, period, valuation,
  Wishlist and currency-separated aggregation contracts are unchanged.
- Transfers keeps import, export, Portable restore and histories separate while prioritizing the
  current action. Home, Collections and Account/Profile/Privacy adopt the same task hierarchy
  without changing filters, consent text or privacy consequences.

## Preserved functional contracts

- one `CollectionItem` remains one physical ownership episode and distinct from `CatalogueItem`;
- private photo → eligible Catalogue projection → placeholder order remains server-authoritative;
- known delivery failure never masquerades as absence;
- R3 scope, URL filters, dirty drafts, race fencing and return/scroll/focus contexts remain intact;
- currency/zero/null/purchase-only Analytics meaning remains intact, with no FX;
- R4 lifecycle, mistaken-entry recovery, Portable v1.3 and local/server separation remain intact;
- guest Catalogue continuity and public/private projection boundaries remain intact.

## Backlog disposition

| Item              | Baseline                                            | R6C change and evidence                                                                                                                             | Disposition                                                          |
| ----------------- | --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `R2-UI-002`       | dark Item Edit measured `3.04:1`                    | semantic primary tokens measure Dark `4.85/5.55/6.56` for normal/hover/disabled and Light `13.35/10.26/5.74`; focus outline and runtime Axe checked | `CLOSED` locally for Item/shared-primary boundary                    |
| Item heading skip | runtime `h1 → h3 → h2`                              | logical `h1/h2` outline asserted in component and browser DOM                                                                                       | `CLOSED` locally                                                     |
| `OWNER-UX-018`    | Item detail/editor visually heavy                   | photo/name/facts/context/actions now precede specialist material; task lane and calmer surface hierarchy                                            | `CLOSED` locally for the authorized Item hierarchy                   |
| `OWNER-UX-019`    | description/private-notes presentation unreconciled | separate fields retained in one clearly labelled narrative disclosure, with independent overview save unchanged                                     | `CLOSED` locally for presentation; schema distinction preserved      |
| `OWNER-UX-020`    | specialist sections tall/fragmented                 | repeated visual weight reduced and disclosures aligned, but the intentionally independent specialist workflows remain long                          | `PARTIAL`; final cross-surface reflow/assistive closeout remains R6E |
| `AUD9-014`        | exact prototype/credit/action risk not recreated    | photograph/prototype, required/no-credit, processing fallback and 320/390 copy/layout hooks plus inspected originals and real delete-last fallback  | `CLOSED` locally                                                     |
| `PRD-09`          | shell semantics done; paired Wishlist unproved      | real add/remove, neutral/filled state, text and `aria-pressed`, list/detail screenshots                                                             | `CLOSED` locally                                                     |
| `PRD-10`          | generic routes known; NAP/Saratov parity unproved   | canonical maker/series links and actual Back journey; NAP/Saratov public-group queries, legacy Saratov mapping and exact 52-ID registry regressions | `CLOSED` locally; existing taxonomy retained                         |
| `AUD7-001`        | Analytics left avoidable desktop space              | wide lane and balanced panel grid at 1440                                                                                                           | `CLOSED` locally                                                     |
| `AUD9-022`        | collapsed panel left an accidental hole             | CSS grid reflow asserted after collapse and inspected at 768                                                                                        | `CLOSED` locally                                                     |
| `PRD-14`          | lost/disposed had peer emphasis                     | explicit secondary lifecycle treatment; rows/history/data remain                                                                                    | `CLOSED` locally                                                     |

R2-UI-001/003, AUD9-011/019/020/021, OWNER-SOC-003/004 and OWNER-UX-022/023 remain
R6D. Cross-browser, screen-reader, full 200% zoom and physical-device acceptance remain R6E/R8.

## Verification summary

| Gate                                                      | Result                                                                                                |
| --------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Red baseline on accepted source with final behavior tests | expected nonzero: `9 failed / 202 passed` across 6 files                                              |
| Focused Angular                                           | `6` files, `211/211` tests                                                                            |
| Full Angular                                              | `102` files, `762/762` tests                                                                          |
| Lint / changed-file formatting                            | pass / pass                                                                                           |
| i18n                                                      | `3777/3777`                                                                                           |
| Optimized localized web/native                            | pass / pass; unchanged budgets                                                                        |
| Bounded backend regressions                               | `5/5`; one inherited Starlette deprecation warning                                                    |
| Ruff / mypy                                               | pass / `180` files clean                                                                              |
| Browser                                                   | `23/23` visual assertions, `4/4` interaction journeys, `18` settled originals                         |
| Axe/manual                                                | `12` scans, `0` violations; incomplete contrast nodes manually reviewed on changed controls/originals |
| Schema                                                    | sole/current `20261031_0071`; clean check; no migration                                               |

The optimized initial bundle is `692.38 kB` raw / `162.02 kB` transfer versus accepted R6B
`690.29/161.80`: `+2.09/+0.22 kB`. Component warning/error budgets remain `4/8 kB`; no setting or
optimization changed. Home compiles at `7.99 kB`, Catalogue detail at `5.88 kB`, and inherited
warnings remain visible.

## Real browser and evidence

The isolated campaign used optimized localized Angular, PostgreSQL, Garage, FastAPI and a real
worker with synthetic accounts/data. It proves real Wishlist mutation, Catalogue maker/series
routing, photo upload/worker delivery, PhotoViewer Escape/focus return, keyboard Item edit/save,
Collection return focus, delete-last Catalogue fallback, a true no-image placeholder, Analytics
collapse/reflow and a real export job. No capture has horizontal overflow or broken media.

Evidence root: `artifacts/renovation-2026/R6C-20261101-01/`

Archive: `artifacts/renovation-2026/R6C-20261101-01.zip`; the SHA-256 is kept in the adjacent
external `.sha256` sidecar to avoid a circular payload hash.

Chromium is tested. Firefox, WebKit, physical Safari/iOS/native devices, screen readers, full 200%
zoom, production data and production deployment remain `NOT TESTED`. Three browser console status
messages are expected optional-state probes: two absent own-public-profile reads (`404`) and one
public-context auth probe (`401`); there are no failed network transports or broken images.

## Stop

Stop after documentation, exact synthetic cleanup, evidence packaging and normal push. Independent
R6C acceptance is pending. Do not start R6D, R6E, R7 or R8 automatically.
