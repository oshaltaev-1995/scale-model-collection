# R5C — Opt-in Collector Directory

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Accepted base:** `2e8949fce5e45f003cb917ba6951dd4861d085a8`

**Branch:** `codex/renovation-r5c`

**Tested application/browser harness:** `3b8ebe7c62d58eb71a52021c8cd3950127066abb`

**Alembic:** sole/current head `20261031_0070`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

> **Independent acceptance correction (2026-10-31):** R5C received `NEEDS FIX` because direct
> browser Back from a result profile did not restore selected-result focus on the original list
> history entry. The review verified lineage, the evidence archive and `22/22` payload hashes, and
> ran a source-level stub probe; it did not rerun Angular, PostgreSQL or a browser. R5C.1 corrects
> that bounded defect and the evidence descriptions below without erasing this historical local
> result. See [R5C.1](R5C1-collector-return-context-acceptance-corrections.md).

## Disposition and boundary

R5C implements only the Directory decision accepted from ADR-R5-001. An eligible Closed Alpha
participant can search opted-in collectors by public handle or display name and return from an
exact public profile to the same directory result. Directory visibility is an explicit
owner-controlled `PublicProfile` preference that defaults to false for existing and new rows.

This package does not approve or implement incoming followers/counts, broad Follow/legacy-Feed
block harmonization, ordinary-message initiation defaults, R5D/R5E or a social redesign. Exact
public-profile URLs retain their existing public-identity policy and do not depend on Directory
opt-in.

Independent review accepted cumulative R5B/R5B.1 at the required base. That review verified the
GitHub source/lineage, evidence ZIP and `37/37` payload hashes, inspected three originals and ran
bounded source/state probes; it did not independently rerun Angular, PostgreSQL or Playwright.

## Persistence and owner preference

Migration `20261031_0070_public_profile_directory` adds the non-null boolean
`public_profiles.directory_discoverable` with a false application/server default. No row is opted in
by migration and no index was added without measured need.

The existing owner profile `PATCH` accepts the preference while preserving omission semantics,
optimistic concurrency, unsafe-request protections and unrelated fields. Enabling cannot create or
reactivate a profile or replace publication consent. A change records a dedicated internal audit
action; it creates no notification or consent event. Account/profile/consent ineligibility still
suppresses discovery even when the stored value is true.

## Protected search contract

`GET /api/v1/collectors` uses `ParticipantAuth` and returns only:

- `handle`;
- `display_name`;
- canonical `profile_path`.

The SQL query applies active account/profile state, the authoritative current-publication-consent
predicate, explicit opt-in and both directions of `UserBlock` before keyset ordering and limit. It
does not search or return email, IDs, biography, location, interests, links, Collections, Items,
posts, messages, money, notes, block direction, suppression reason, avatar or media grant.

Queries are NFKC-normalized, whitespace-collapsed and lower-cased. Length is `2..80`; control
characters are rejected. Handle matching is prefix-based (an optional leading `@` is ignored for
that branch), display-name matching is substring-based, and `%`, `_` and backslash are literal.
The original display name remains unchanged in the response.

Pages default to 12 and are bounded to 24. The opaque versioned cursor contains only normalized
query context and the public normalized handle, is limited to 512 characters and is rejected with
the stable 422 family when malformed or used with another query. Ordering is normalized handle
ascending. Traversal is live: later eligibility changes are re-evaluated and may change membership;
Refresh starts from the first page.

## Collector workspace and continuity

Angular adds guarded `/collectors`, a compact navigation entry and the owner preference in the
existing profile editor. Empty input is a search-start state rather than an unfiltered directory.
Draft text is separate from the applied URL query; Search resets the cursor, Clear is explicit and
Retry repeats the exact intended request.

The URL owns `q` and `cursor`. Bounded account-scoped session context records known predecessors and
return focus/scroll without target content or arbitrary redirect URLs. Known Previous navigates to
the exact directory predecessor; unknown later-page context offers first-page recovery. A later
empty page retains Previous. Profile return, reload and browser Back/Forward restore query/page;
missing results focus the heading safely. Request, error/finalizer and queued focus work are fenced
by visit, account and component lifetime.

The owner toggle explains that opt-out removes search visibility but does not hide an otherwise
eligible direct profile. A failed save restores the stored checkbox value and preserves other
profile edits.

## Verification summary

| Gate                                          | Result                                                            |
| --------------------------------------------- | ----------------------------------------------------------------- |
| backend focused PostgreSQL/security/migration | `25 passed`                                                       |
| backend static                                | Ruff format/check pass; strict mypy pass for `180` files          |
| representative 10k measurement                | 10,000 profiles; 6,316 eligible; fixed `2` SQL/page               |
| Angular                                       | `718 passed`, `98` files; lint pass                               |
| i18n / changed formatting                     | `3,740 EN / 3,740 RU`; changed R5C files pass                     |
| optimized localized builds                    | web/native pass; initial `686.20 kB` / transfer `161.08 kB`       |
| real isolated browser                         | `2 passed`; PostgreSQL + FastAPI + optimized Angular, actual APIs |
| schema                                        | sole/current `20261031_0070`; `alembic check` clean               |

The 10k synthetic shape measured initial/later pages at `184.86/41.77 ms`, `2,626/2,634` bytes and
two statements. Captured plan execution was `30.588/29.554 ms`. The plan used existing consent
indexing plus bounded top-N ordering; no speculative Directory index was justified at this scale.
These local synthetic observations are not a production SLA.

The real fixture created 14 users, 13 profiles, 12 discoverable profiles and zero storage objects.
It proves explicit owner opt-in, another participant's keyboard search/open, actual later-page
return/focus, reload/Back/Forward, opt-out omission, unchanged direct-profile readability, RU narrow
states, no-results and an injected `503` with exact Retry. Deterministic API/Angular tests cover the
larger lifecycle/block/cursor/race matrix.

## Visual result, warnings and limitations

Six inspected originals cover owner opt-in, page one/two, search start, no results and request
failure across EN/RU, Light/Dark and 1440/768/390/320 CSS px. No horizontal page overflow was
observed. The 320 no-results capture is intentionally focused/scrolled to the result state.

The inherited initial and component CSS budget warnings remain visible; no budget was raised.
Repository-wide Prettier still reports two unrelated inherited files
(`r2c2-selective-batch-publication-real-api.spec.ts` and
`catalogue-item-workspace-page.html`); all changed R5C files pass. Native is build evidence, not a
device test. One Docker image build hit local cache snapshot corruption and was retried once with
`--no-cache`; no data or shared volumes were pruned.

## R5B.1 carry-over

Cumulative R5B is independently accepted at the base above. A confirmed Remove may idempotently
reconcile its exact typed relationship in a newer same-account result when that row remains; an old
visit cannot set messages or start its follow-up reload. Nonblocking Saved polish remains recorded:
an empty cursor page has Refresh/filter recovery but lacks an explicit Previous action, and its
queued return animation-frame callback lacks a second visit/account/lifecycle check. Large no-image
cards and inherited tablet/header whitespace remain R6.

## Stop

R5C is a local package candidate pending independent acceptance. Production was not accessed or
tested. No PR, main merge, deployment, real-data mutation, R5D/R5E or later package occurred.
