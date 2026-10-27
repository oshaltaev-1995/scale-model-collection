# Run Report — R1D Essential Navigation & Social Reliability

## Run identity

| Field | Value |
|---|---|
| Local date | 2026-10-27 EET (`+0200`) |
| Run ID | `R1D-20261027-01` |
| Package | R1D — Essential Navigation & Social Reliability (`OWNER-SOC-001`, `AUD9-017`, `AUD9-001`) |
| Repository | `oshaltaev-1995/scale-model-collection` |
| Branch | `codex/renovation-r1d` |
| Verified base | R1C `9d91ef5c68221ddd917fdc848914ed2368d672fb` |
| R1B reference | `2808de25cbc36c935b5b97de1d28c7324bce69ef` |
| R1A reference | `685582b7e990b99c372544a2880cc940e3d1014b` |
| R0 reference | `b2a152d57c55a2ee0af258193c7f6f762b748a28` |
| Starting `origin/main` | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Historical production application SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; not treated as current |
| Current production SHA | `NOT VERIFIED`; production inspection was outside R1D scope |
| Upstream at report freeze | Not configured for the new R1D branch; the final closeout must verify a normal `origin` push and clean local/remote SHA equality. |
| Final package commit | Not assigned at report freeze: this report belongs to a later documentation commit and cannot contain its own SHA. The owner closeout records the final pushed branch SHA. |
| Worktree at report freeze | Four reviewable implementation commits present; only the intended renovation documentation paths remained uncommitted while this report was authored. |

## Authorization and scope

The owner accepted R1C as `PASS` and authorized R1D from its exact HEAD. The branch was created only
after checking the R1C SHA, upstream, clean worktree, remote, and ancestry back through R1A/R1B.
OPS-01 remained active throughout.

R1D changed frontend navigation/session presentation and isolated test support only. It did not
change a backend endpoint, backend logout/session policy, notification visibility policy, schema,
stored application data, production, `main`, or any R2–R7 surface. No real account, QA object, or
Catalogue image was accessed or mutated.

## Reviewable implementation commits

| Commit | Scope |
|---|---|
| `91afab8c1e41c44f5730fb39dee484d35a2c705f` | Exact Community notification routes and stale-load protection. |
| `e4fcdb1d4a293491d4079bffc11024eec36256aa` | Application scroll/history/fragment coordination. |
| `1ae5d8e7e210bef1bf0ff6ce613cd2af84802347` | Accessible logout-all confirmation and RU/EN copy. |
| `52ddc93b90f180be3dc65f1e08782849288a6141` | Guarded synthetic fixture and real serial R1D browser regression. |

No new product policy or architecture decision was required. `DECISIONS.md` therefore remains
unchanged: ADR-R1-001 and PRD-18 continue to govern their existing scopes, and OPS-01 remains the
release boundary.

## OWNER-SOC-001 — notification to Community discussion

### Initial real reproduction

A guarded real-API fixture persisted two synthetic accounts in PostgreSQL. Account A created a
public Community post; Account B created a real comment; the normal backend notification flow
created `community_post_comment_created` for Account A.

The API projection was correct:

```text
/community/posts/<post-id>#discussion
```

The R1C frontend rendered both read and unread links as
`/en/community/posts/<post-id>%23discussion` (and equivalently in RU). Clicking either form sent
`GET /api/v1/community/posts/<post-id>%23discussion`, returned `422`, and exposed the localized
“check the post” error. A manually correct direct URL loaded the post on first load and refresh, but
the asynchronous `#discussion` target remained outside the viewport.

This runtime evidence established two defects rather than assuming the original hypothesis:

1. A whole `source.route` string supplied to one `RouterLink` command encoded the fragment as path
   data. The unread default navigation could also race navigation after `markRead()`.
2. The app had no unified source of Router scroll events or delayed-fragment coordination.

### Change

- Parse `source.route` into a `UrlTree`; serialize it through Angular `Location` for a locale-aware
  real `href` and native/hash-location compatibility.
- For a primary same-context click, prevent default and navigate exactly once after mark-read
  success or failure. Queue the destination when a separate mark-read request is already pending.
- Preserve modified/new-context browser behavior.
- Replace nested Community detail loads with `switchMap`; guard late comment responses by the
  active post ID.
- Handle delayed, direct, refreshed, and same-URL fragments through the common scroll service.

### Result

The real two-account regression passed for read/unread, copied/direct URL, refresh, same-URL
reactivation, and RU/EN. The request path contains only the exact post ID and the discussion section
is visible after asynchronous render. A followers-only post returns the existing neutral `404` to
the other account; its notification becomes unavailable, the direct UI remains neutral, and reply
text/actor identity is absent. A deleted target also projects as unavailable.

## AUD9-017 — logout-all confirmation

### Initial state and cause

The Account button called the existing protected logout-all operation immediately. The backend
already revoked all server-managed sessions correctly; the missing control was deliberate UI
confirmation and pending/error accessibility.

### Change

The Account page now uses the existing dialog-focus primitive for a compact labelled modal. It
states that the current device is included, gives Cancel initial focus, restores focus on dismissal,
supports Escape/backdrop cancellation, and prevents dismissal while busy. The destructive button
remains focusable with `aria-disabled` while its `busy` guard blocks duplicate calls, so Tab cannot
escape an otherwise control-less modal. API failure stays visible and retryable. EN/RU copy and
mobile bottom-sheet behavior use existing design tokens.

### Result

In a real two-session run, Cancel and Escape emitted no logout-all POST. Double activation emitted
one POST; the current context navigated to login and the second context changed from authenticated
to `401`. Focus/ARIA, 390 px layout, and light/dark rendering passed. The ordinary single-session
logout code path is unchanged.

## AUD9-001 — application scroll policy

### Initial state and cause

The app configured neither Angular's in-memory Router scroller nor a custom coordinator. The first
real fixed-stack attempt proved the unit-only event assumption insufficient: Account was scrolled
to `y=866`, a same-tab RouterLink changed the route and heading to Catalogue, but the browser stayed
at `y=866` because no Router `Scroll` event reached the service.

### Change

`withInMemoryScrolling` now installs Angular's RouterScroller as the event/history-position source
while both built-in scroll effects remain explicitly disabled. The application coordinator:

- sends a distinct logical path to the top;
- gives stored Back/Forward position first priority and retries until reachable;
- decodes and retries initial, changed, delayed, and ignored-same-URL fragments;
- preserves position when only query changes and the path/fragment stay the same;
- cancels stale retry work and accounts for a visible sticky header;
- classifies native `#/...` URLs with the same rules;
- prevents route-focus accessibility handling from moving the viewport or overriding history.

Review found and tests closed three integration edges before acceptance: an unchanged fragment on a
query-only URL must not re-scroll; the first direct fragment event must not be mistaken for a
duplicate; and Angular's `NavigationSkipped` same-URL fragment activation must re-scroll.

### Result

The final real browser run starts a new route at the top, restores the Account position on Back,
restores Catalogue on Forward, and preserves a stable Catalogue position through a real query-form
submission. Direct, refresh, asynchronous, and same-URL Community fragments also pass.

## Changed files and interfaces

| Area | Files / purpose |
|---|---|
| Notification navigation | `notifications-page.ts`, `.html`, `.spec.ts` — exact URL/href, sequenced mark-read navigation, pending-destination race and modifier coverage. |
| Community detail | `community-detail-page.ts`, `.spec.ts` — cancel stale post loads and ignore stale comment results. |
| Scroll orchestration | `app.config.ts`, `app.ts`, `app.spec.ts`, new `core/navigation-scroll.service.ts` and `.spec.ts` — Router event source, scroll policy, and focus integration. |
| Logout-all UI | `account-page.ts`, `.html`, `.scss`, `.spec.ts` — accessible confirmation, pending/error state, mobile treatment. |
| Localization | `messages.xlf`, `messages.ru.xlf` — three logout confirmation/pending strings. |
| Real regression support | `backend/scripts/r1d_navigation_fixture.py`, `frontend/e2e/r1d-navigation-reliability.spec.ts` — guarded synthetic fixture and serial real-browser acceptance. |
| Renovation control plane | R1D package/report plus `README`, `STATUS`, `BACKLOG`, and `ROADMAP`. |

No backend HTTP endpoint, DTO, authorization dependency, database model, migration, feature flag, or
production configuration changed.

## Isolated verification

| Purpose | Isolation | Cleanup |
|---|---|---|
| Pre-fix runtime reproduction | Compose project `scale-model-collection-r1d-notify-baseline`; `_test` PostgreSQL database; two synthetic accounts | Fixture and dedicated stack/volumes removed after capture. |
| Fixed real browser gate | Compose project `scale-model-collection-r1d-notify-fixed`; database `smc_r1d_notify_fixed_test`; separate automation services/ports | Fixture cleanup verified users, collections, profiles, posts, and bounded login-rate rows all `0`; stack/volumes removed. |
| Targeted backend security gate | Compose project `scale-model-collection-r1d-backend`; database `smc_r1d_backend_test`; `*-test` media bucket | 15 tests passed; dedicated containers, network, and volumes removed. |

No manual-development or production database/bucket was targeted.

## Commands and outcomes

| Check | Outcome |
|---|---|
| Backend Ruff format/check | `PASS`: 429 files already formatted; lint clean. |
| Backend strict MyPy | `PASS`: 168 application source files. |
| Targeted migrated backend group | `PASS`: 15/15 covering Community/notification privacy, logout-all sessions, R1A consent, R1B public Catalogue/Exchange, and R1C role denial/history. |
| Full frontend unit suite | `PASS`: 89 files / 477 tests. |
| Frontend lint | `PASS`. |
| Frontend i18n parity | `PASS`: 2,855 EN / 2,855 RU units. |
| Localized production build | `PASS`: RU and EN; pre-existing non-fatal bundle/style budget warnings remain. |
| Final real R1D Playwright | `PASS`: 3/3 serial scenarios for notifications/privacy/fragments, logout-all, and route/history/query scroll. |
| Fixture formatting/safety | `PASS`: Ruff and Python compile; environment/opt-in/`*_test` guards; repeatable rate-limit cleanup. |
| Independent final diff review | `PASS`: no remaining blocker after runtime-discovered event-source and review-discovered race/focus/fragment fixes. |

The complete costly production release gate was deliberately not run under OPS-01.

## Privacy-safe evidence

Ignored evidence is under `artifacts/renovation-2026/R1D-20261027-01/`. The JSON contains only
booleans, redacted route placeholders, synthetic counts, one non-reversible post-ID digest, and
test-environment metadata. It contains no raw UUID, cookie, token, password, personal account,
message, or production value.

| Artifact | SHA-256 | Meaning |
|---|---|---|
| `owner-soc-001-baseline.json` | `c335fc802477552cc88f5e8b868a2e1843bcabebc0aaefb96182c6a8e661d615` | Correct API projection, malformed `%23` read/unread browser paths and `422`, plus missing direct/refresh anchor before R1D. |
| `owner-soc-001-fixed.json` | `641fcb41fb9e1e48bd559759bd60e506917c50dea7aad07616ba5761bc580239` | Exact fragment/request, read/unread/direct/refresh/same-URL/RU/EN, and neutral unavailable/deleted behavior. |
| `aud9-017-logout-all.json` | `d8c19ba58d61751531827f082a01c85656df2bab7823a8d6b3ccaed02b1a5dc3` | Confirmation, cancel/Escape, focus/ARIA, mobile/light/dark, duplicate guard, and second-session revocation. |
| `aud9-001-scroll.json` | `511532a3b04057eb193a879bb3193cd9da3cc777a84cf0edd59857cccbf1580a` | Distinct-route top, Back and Forward restoration, and query-only preservation. |

## Limitations and unverified scenarios

- Production state and current production SHA remain `NOT TESTED`; no release/deployment claim is
  made.
- Native `withHashLocation()` behavior is covered by logical URL units and the application build,
  not a real Tauri runtime or physical device.
- Fragment/history retries stop after approximately two seconds; exceptionally slow content may
  still require a later targeted policy.
- Browser coverage uses Chromium at 390 px. Unit/build coverage supports the wider app, but this
  package did not run a cross-browser matrix or begin general R6 visual work.
- The known owner-only Privacy overview reporting drift remains outside R1D and unchanged.

## Verdict and next recommendation

**R1D: `PASS` at repository/package level.** All three authorized defects have runtime or direct
security evidence, their review-discovered races are covered, synthetic state was removed, and no
production or schema boundary changed. The accumulated R1A + R1B + R1C + R1D work remains
`NOT DEPLOYED` and is not an authorized release candidate.

Stop after R1D. If the owner wants to continue the roadmap, R2 Catalogue Administration is the
recommended next bounded package because R1C already fixed its role contract. R2 must receive a
separate authorization and must not trigger R8, merge, or deployment automatically.
