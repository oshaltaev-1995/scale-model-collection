# R0 Baseline

**Observed:** 2026-10-26, Europe/Helsinki

**Verdict:** `PARTIAL` — the product is substantial and deployed, but the renovation target has
open conflicts and current verification gaps.

## Repository and release

| Field | Observation |
|---|---|
| Canonical working copy | `~/Code/scale-model-collection` |
| R0 branch | `codex/renovation-r0` |
| Starting repository/docs HEAD | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Recorded production release / inspected matching application tree | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; current served SHA not independently queried |
| Alembic | one head, `20261023_0061` |
| Architecture | Angular web/Tauri shell, FastAPI, PostgreSQL/Alembic, worker, private object storage |

The starting repository HEAD adds release documentation on top of the application release; it does
not represent a later application-code build. The historical protected release record reports
1,733 backend tests passed with four skipped, 455
frontend tests passed, 175 browser tests passed with one skipped, complete i18n checks, zero
Critical/High image findings, and verified backup `20261025T225313Z-25c66591`. These are release
records, not tests repeated by R0.

## Read-only current observations

Read-only checks against the configured production web origin returned:

- liveness and readiness HTTP 200;
- runtime capabilities HTTP 200 with Community and Messaging enabled;
- anonymous Catalogue list HTTP 200 with `1198` published records;
- anonymous Catalogue item API HTTP 200;
- direct browser navigation to the same Catalogue detail redirected to login.

The browser redirect is explained by the current interaction chain: Catalogue detail requests an
Exchange offers endpoint protected by participant authentication; its HTTP 401 reaches the session
expiry interceptor; Catalogue routes are absent from the public-route allowlist. R0 records this as
`AUD1-001` reopened and production-reproduced. It does not change the code.

No authenticated production endpoint, database, object store, worker queue, or administrator
surface was mutated or inspected in R0. Current private production counts are therefore `NOT
TESTED`; the older owner-observed `1199 / 161` audit snapshot must not be substituted for the
current public API count.

## Capability reconciliation

| Area | R0 class | Baseline |
|---|---|---|
| Guest Catalogue API | `COMPLETE` | Anonymous-safe published list/detail use optional auth and bounded projections. |
| Guest Catalogue browser detail | `PARTIAL` | List works; live detail is invalidated by an auth-only Exchange request. |
| Catalogue owner administration | `PARTIAL` | Owner CRUD exists, but authoring, media, review, and duplicates are fragmented. |
| Catalogue media/review core | `COMPLETE` | Owner media actions, reviewer/owner review, provenance, decisions, and primary-image history exist. |
| Ordinary contributions | `CONFLICT` | Authenticated contribution/correction API and UI remain active; PRD-01 says to retire them. |
| Special catalogue destinations | `PARTIAL` | DeAgostini has a destination; NAP/Saratov still resolve as query-backed views. |
| Physical item/media core | `COMPLETE` | Owner-scoped item data, acquisition, packaging, events, tags/characteristics, private media, and viewer exist. |
| Collection-card catalogue fallback | `PARTIAL` | Item detail has personal → catalogue → empty fallback; list/gallery cards do not consistently use it. |
| Lifecycle/archive/delete | `CONFLICT` | Current contract permits recoverable delete only after terminal disposition and archive; mistaken owned-item deletion asks for an exception. |
| Import/export/portable restore | `COMPLETE` core | Workflows and idempotent restore exist; not dynamically re-tested in R0. |
| Public profile consent | `REOPENED` / static P1 gap | Direct fail-closed helper includes optional `location`; the correlated predicate omits it, so an otherwise suppressed profile can remain eligible in correlated identity/content projections. Direct location-value leakage and current production exposure are not proven; urgent fix plus isolated two-account acceptance is required. |
| Collector directory/search | `MISSING` | Exact public handle lookup exists; opt-in directory, search, and followers list do not. |
| Follow/DM/block/report core | `COMPLETE` core | Core persistence and controls exist; incoming-message policy and simplified UX do not. |
| Community | `COMPLETE` core / `PARTIAL` target | Posting, feeds, reactions, comments, saves, reports exist; redesign remains future work. |
| Community notification deep link | `PARTIAL` | Owner-observed failure and a credible fragment/read-path hypothesis exist; root cause is not yet verified. |
| Unified Saved | `MISSING` aggregate UI | Saved public collection/items and Community post saves are intact but separate. PRD-17 proposes one filtered destination over them; Wishlist remains separate. |
| Native foundation | `COMPLETE` foundation | Shared Angular/Tauri architecture and portable local data exist; current physical-iPhone regression was not run. |
| Scroll restoration | `MISSING` | Router has no in-memory scroll restoration and the app does not restore scroll/history position. |
| Analytics simplification | `MISSING` target | Lost/disposed and other lifecycle cards remain prominent; history remains available. |
| Shared design details | `PARTIAL` | Theme, footer, responsive layouts, and localization exist with documented polish gaps. |

## Social screen audit

This screen audit combines owner-observed Social QA evidence with static code inventory. “Observed
working” below is not formal multi-browser acceptance.

| Surface | R0 observation | Gaps / required verification |
|---|---|---|
| Public profile | Optional public profiles and exact-handle routes exist; owner screenshots show two QA profiles. | No opt-in directory/search/followers; long-word wrapping and RU counter pluralization need correction. |
| Follow | Owner QA observed follow state/change working; backend supports outgoing Following and state/create/delete. | Followers presentation, discoverability, block/opt-out matrix, and multi-account acceptance are missing. |
| Feed | Current/latest/following feed foundations exist and owner QA shows active content. | Information density and vertical length are high; privacy predicates require urgent R1A correction/re-acceptance. |
| Composer | Post/media composer exists and owner evidence shows publishing workflow. | Simplification, narrow-action layout, validation/error clarity, and full RU/EN coverage remain open. |
| Discussions | Reactions and comments were owner-observed working. | Notification-to-discussion reliability is open under `OWNER-SOC-001`; request URL/root cause not verified. |
| Notifications | Backend source routes and read/unread UI paths exist. | Community fragment link can fail; actor/text spacing also needs polish. |
| Direct messages | Two-account owner smoke observed DM mostly working; block/report/rate-limit foundations exist. | Existing-conversation “new” presentation was not reverified; incoming-message policy is absent. |
| Privacy | Opt-in profile/consent controls and direct fail-closed path exist. | Correlated predicate omits the direct helper's optional-location check and can keep an otherwise hidden profile eligible; direct field leakage, current production exposure, and the two-account matrix are `NOT TESTED`. |
| Saved | Community Saved and collection/item Saved both work as separate concepts. | Sidebar Saved does not aggregate Community posts; PRD-17 aggregation/pagination/unavailable-state semantics are pending; Wishlist stays separate. |
| Responsive/theme/locale | Evidence covers selected narrow/wide and light/dark RU states. | Crowded narrow actions remain; EN plus full RU/EN × light/dark × viewport matrix is `NOT TESTED`. |

## Data and evidence boundaries

- Historical release snapshot: `1198` Catalogue records and `158` owner physical items.
- Later owner audit snapshot: `1199` Catalogue records and `161` owner items, attributable to
  authorized QA activity. It is evidence, not a deletion target and not a current count.
- Historical media assessment: `972` review, `67` suitable, `3` replacement, `157` missing across
  a `1199`-record assessment. It is not authorization to generate, upload, or publish media.
- Owner evidence includes disposable QA objects, imported copies, private photos, handles, email
  addresses, and internal identifiers. Raw values are intentionally excluded from Git.

## Feature and deployment notes

- Configuration defaults are not evidence of production state; the read-only runtime endpoint
  reported Community and Messaging enabled on 2026-10-26.
- Closed Alpha, backup, rollback, and deployment facts are inherited from the latest release report
  unless independently rechecked.
- Authoritative deployment/open-question documents contain stale early statements that conflict
  with their own later sections and newer release evidence. `DEPLOYMENT.md` retains authority under
  `AGENTS.md`; the conflict must be reconciled rather than making the release report outrank it.

## R0 verification actually performed

- `uv run alembic heads` — PASS, one head `20261023_0061`.
- Focused Angular notifications/session tests — PASS, 17 tests.
- Focused Angular Catalogue detail tests — PASS, 8 tests; their successful Exchange mock does not
  cover the live guest 401 interaction.
- Bounded Catalogue integration test — SKIPPED because an isolated `*_test` database and explicit
  database-test opt-in were not configured; no database was touched.
- An initial direct Vitest invocation failed before collection because it bypassed the Angular test
  setup. This is an operator invocation error, not a product regression; the supported Angular
  runner passed.

## Explicitly NOT TESTED

- full backend, frontend, browser, i18n, accessibility, or security gate;
- authenticated production paths or current private production totals;
- two-account consent grant/revoke across every projection;
- Community deep-link read/unread/copied-link/refresh matrix;
- physical iPhone regression and current native packaging;
- external social-card clients;
- formal product-wide screen-reader/WCAG acceptance;
- current backup freshness, host capacity, or rollback rehearsal;
- dynamic import/export/portable-restore and deletion recovery flows.
