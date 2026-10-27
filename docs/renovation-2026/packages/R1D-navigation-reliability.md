# Package R1D — Essential Navigation & Social Reliability

**Run:** `R1D-20261027-01`

**State:** complete

**Package verdict:** `PASS`

**Programme verdict:** `PARTIAL`

**Branch:** `codex/renovation-r1d`

**Verified base:** R1C `9d91ef5c68221ddd917fdc848914ed2368d672fb`

**Schema/data/deploy changes:** none

## Objective

Close the repository-level reliability issues `OWNER-SOC-001`, `AUD9-017`, and `AUD9-001`
without widening Community visibility, changing logout-all server semantics, or beginning the R5/R6
redesign. R1D must preserve the R1A publication-consent controls, R1B Guest Catalogue continuity,
R1C Catalogue governance, and Production Freeze OPS-01.

## Included

- real isolated two-account reproduction of the Community-notification failure before the fix;
- exact, locale-aware Community source links whose `#discussion` remains a URL fragment;
- deterministic read/unread navigation, including an already-pending mark-read request;
- cancellation/guarding of stale Community post and comment responses;
- a compact accessible confirmation dialog around the existing logout-all operation;
- one application-level scroll coordinator for new routes, browser history, fragments, asynchronous
  targets, query-only transitions, and native hash-location logical URLs;
- RU/EN strings, focused unit coverage, a localized production build, targeted API/security
  regressions, and a real isolated three-scenario browser gate;
- privacy-safe structured evidence and guarded synthetic-fixture cleanup.

## Excluded

- changes to notification generation or API projection policy;
- changes to logout, logout-all, session, CSRF, or rate-limit production semantics;
- Community, Saved, profile, Catalogue Admin, or shared-design redesign;
- schema/data migrations, real-user or QA-object mutation, image work, production access, merge to
  `main`, release gating, or deployment;
- a real Tauri/native-runtime acceptance run or an unbounded wait for asynchronously rendered
  anchors.

## Confirmed defects and corrections

### OWNER-SOC-001 — Community notification continuity

The real R1C baseline established that the backend correctly projected
`/community/posts/<id>#discussion`. The frontend passed that complete string to a single Angular
`RouterLink` command, which encoded `#` as `%23`. Both read and unread paths then requested a post
whose path parameter ended in `%23discussion`, received `422`, and displayed the generic invalid
request message. The unread path also allowed default RouterLink navigation to race the later
mark-read navigation. A correct direct URL loaded the post, but no coordinator retried the
fragment after the asynchronous detail/comments render.

R1D parses the projected route into a `UrlTree`, builds a locale-aware native `href` through
`Location`, and performs exactly one same-context navigation after mark-read succeeds or fails.
Modified/new-context clicks retain browser-native behavior. If the explicit mark-read button is
already pending, the destination is queued behind that request instead of being lost. Community
detail now uses `switchMap` for post loads and post-ID guards for comment responses, so a stale
request cannot overwrite the active route.

Unavailable, private, and deleted targets retain the existing neutral API/UI handling. R1D does
not make a post public and does not add a source link to an unavailable notification.

### AUD9-017 — logout-all confirmation

The Account security action now opens a labelled `aria-modal` using the existing
`DialogFocusDirective`. The copy states that every session, including the current device, will end.
Cancel, Escape, and backdrop dismissal are non-mutating; the destructive action calls the existing
protected operation. A busy guard prevents parallel requests, API errors remain visible in the
dialog, and the confirmation remains the sole focusable control while the request is pending so
the focus trap does not collapse. The ordinary current-session logout path is unchanged.

### AUD9-001 — scroll restoration

`withInMemoryScrolling` is enabled only to provide Angular `Scroll` events and stored history
positions; its built-in anchor and restoration effects stay disabled. `NavigationScrollService`
owns the resulting policy:

- a distinct logical path starts at the top;
- Back/Forward position takes precedence and retries until the document can reach it;
- a new/changed/initial/same-URL fragment is decoded and retried while asynchronous content
  renders, with a sticky-header offset;
- a different URL whose path and fragment are unchanged (query-only filters/tabs) preserves its
  position;
- a newer navigation cancels stale fragment/position work;
- `#/...` native logical URLs use the same path/query/fragment classification.

Route-focus movement uses `preventScroll` and does not override history navigation or query-only
state. The retry is deliberately bounded to approximately two seconds.

## Acceptance matrix

| Requirement | Result | Evidence |
|---|---|---|
| Real pre-fix two-account reproduction | `PASS` | Correct API route, malformed `%23` browser href/request, read/unread `422`, and missing direct/refresh anchor captured on the isolated R1C build. |
| Read/unread/direct/refresh/copied Community route | `PASS` | Real browser requests exact post ID, keeps `#discussion`, and reaches the asynchronous section in EN/RU. |
| Private/deleted target remains neutral | `PASS` | Real API/browser unavailable projection and direct denial expose no reply/actor detail; deleted projection is neutral. |
| Logout-all deliberate and accessible | `PASS` | Cancel/Escape cause no POST; focus/ARIA/mobile/light/dark checks pass; double activation emits one POST. |
| Existing logout-all security semantics | `PASS` | A second real session changes from authenticated to `401` only after confirmation; backend session regression passes. |
| New path, history, fragments, and query-only scroll | `PASS` | Real distinct-route top, Back/Forward restoration, direct/refresh/same-URL fragment, and stable query-only position. |
| Native hash-location compatibility | `PASS` | Logical URL unit coverage and localized/native-capable build; real Tauri runtime not executed. |
| R1A/R1B/R1C regression boundary | `PASS` | Targeted consent, Guest Catalogue/Exchange, and Catalogue role API cases plus the complete frontend suite. |
| Production Freeze | `PASS` | No production access, migration, merge, release gate, or deployment. |

## Operational and rollback boundary

The browser fixture refuses to run unless the environment is `test`, database name ends in
`_test`, and both destructive-test and R1D opt-ins are present. Its two synthetic users, profiles,
collections, posts, and bounded login-rate rows were removed; post-cleanup counts were all zero.
All isolated Compose projects used by R1D and their volumes were removed.

R1D has no schema or stored-data change. A normal Git revert of the frontend/service/test changes
restores the previous behavior. There is no production rollback because production was untouched.

## Stop condition

Stop after R1D. R2 is the next roadmap candidate because ADR-R1-001 makes its role boundary ready,
but it requires separate owner authorization. R8, merge, release, migration, and deployment remain
separately gated under OPS-01.
