# P5.6 — Feed Privacy Enforcement

## Purpose and authoritative requirement

P5.6 verifies the integrated social chain without adding a social feature:

```text
Follow -> SocialActivity -> Feed -> Like -> Saved
```

The authoritative roadmap says:

> Every activity entry must derive from content that is actually visible to the viewer.
>
> Visibility changes must propagate correctly.
>
> If content becomes private, corresponding feed access must disappear.

The audit treats Phase 4 effective visibility and lifecycle policy as authority. Follow, Activity,
Feed membership, Like and Saved state are identifiers or preferences, never access grants.

## Social endpoint inventory

| Package | Endpoint | Boundary |
|---|---|---|
| P5.1 | `GET /api/v1/follows` | authenticated owner list |
| P5.1 | `GET /api/v1/follows/profiles/{handle}/state` | authenticated viewer state |
| P5.1 | `POST/DELETE /api/v1/follows/profiles/{handle}` | authenticated CSRF/origin-protected mutation |
| P5.1 | `DELETE /api/v1/follows/{relationship_id}` | owner-scoped unavailable-edge removal |
| P5.3 | `GET /api/v1/feed` | authenticated viewer-derived read |
| P5.4 | `PUT/DELETE /api/v1/social/activities/{activity_id}/like` | authenticated CSRF/origin-protected mutation |
| P5.5 | `GET /api/v1/saved` | authenticated owner list |
| P5.5 | `GET /api/v1/saved/{collections|items}/.../state` | authenticated viewer state |
| P5.5 | `PUT /api/v1/saved/{collections|items}/...` | authenticated CSRF/origin-protected mutation |
| P5.5 | `DELETE /api/v1/saved/{saved_id}` | owner-scoped CSRF/origin-protected removal |

There is no anonymous social endpoint, arbitrary-user Feed, global Activity stream, follower/liker/
saver list, public social count, notification, ranking or recommendation API.

## Integrated enforcement result

| Boundary | Result | Evidence |
|---|---|---|
| Stored vs effective Follow | PASS | Feed consumes `effective_followed_profile_ids()`, which requires active follower/target accounts and active target profile. |
| Activity eligibility and epochs | PASS | Effective query rechecks actor and subject; public-to-private retires the prior epoch and re-publication appends a new idempotent Activity. |
| Feed viewer isolation | PASS | Viewer comes only from session; no User ID/actor list input exists. Cursor pages repeat the effective query. |
| Like authorization/privacy | PASS | Mutation intersects current effective Follow and Activity; Feed exposes only aggregate count plus current-viewer state. |
| Saved authorization/privacy | PASS | Creation reuses current canonical P4 eligibility; unavailable rows contain no target details; owner predicates protect list/removal. |
| ShareLink isolation | PASS | ShareLink emits no Activity, is absent from Feed, and cannot establish a Saved relation for private content. |
| Private Media | PASS | Social projections use approved shared Catalogue media only; personal `Media` and grant paths are never queried. |
| Sensitive fields | PASS | Explicit DTOs and structural tests exclude account, financial, seller/source, note, Tag/custom-field, ShareLink and private-parent data. |
| Client stale state | PASS after narrow fix | A neutral unavailable Save response now triggers an authoritative Feed refetch, removing the stale card. No Feed/Saved payload is stored in browser durable storage. |

## Privacy and lifecycle matrix

| Current state | Feed | Like mutation/summary | Saved |
|---|---|---|---|
| followed actor + active public subject | eligible chronologically | eligible; count plus viewer state only | creation/list available independently of Follow |
| non-followed actor | absent | neutral unavailable | direct canonical public save remains allowed |
| actor profile inactive | absent | unavailable/hidden | retained row is detail-free unavailable |
| actor account disabled/deleted | absent | unavailable/hidden | retained row unavailable; permanent deletion cascades as applicable |
| subject private | old Activity retired and absent | unavailable/hidden | retained row unavailable without title/owner/image |
| subject archived/recoverably deleted | absent | unavailable/hidden | retained row detail-free unavailable |
| subject permanently deleted | Activity/Like and Saved rows cascade through explicit FKs | absent | relation removed |
| private subject with ShareLink | absent | unavailable | creation rejected; token is never stored |
| private subject re-published | only new Activity epoch appears | new epoch starts independent; old Likes stay old | same canonical bookmark becomes available again |
| viewer unfollows | actor disappears on next request/page | stored Like remains internal | independently public bookmark remains available |

Collection and Item publication epochs were both reconciled. Collection visibility never rewrites
child Item visibility, and an Item under a private Collection remains independently eligible without
projecting its parent.

## Direct access, pagination and tenant isolation

Anonymous Feed/Saved/Like requests require authentication. There is no route for another User's
Feed. The server derives Follow, Like and Saved owners from the session and applies an owner
predicate to opaque relationship removal. Guessed non-followed, retired, private, archived or
actor-suppressed Activity IDs receive the same neutral unavailable response. Guessed private,
archived, deleted, inactive-profile and ShareLink-only targets cannot be saved.

Feed cursors are capped at 512 characters and decode only a timezone-aware timestamp plus UUID.
They carry no viewer authority. Automated coverage loads page one, then unfollows, withdraws subject
visibility or deactivates the actor before requesting page two; the continuation re-evaluates current
policy and returns no stale card.

Unsafe Follow, Like and Saved requests use the existing `UnsafeAuth` dependency, which requires the
active session plus exact Origin/Referer and session-bound CSRF controls. Read endpoints use the
authenticated session without adding a state-changing GET.

## DTO, media and contribution audit

Feed actor projection is limited to handle/display name. Subject projection is a discriminated,
bounded Collection, Item or approved contribution shape. Saved available rows reuse the P4
allowlisted projection; unavailable rows return only `saved_id`, `saved_at`, target kind and null
content. Like responses contain Activity ID, aggregate count and current-viewer boolean only.

Private `Media`, storage keys and owner grants are not loaded. Approved, current, non-hidden,
non-superseded `CatalogueMedia` is selected by the existing Catalogue projector. Prototype
illustrations retain their content-kind/granularity label and are not represented as owner photos.
Contribution Activity exposes only the safe Catalogue identity and contribution kind; reviewer,
evidence, source-record and private contributor-account data remain absent.

The Activity table permits no arbitrary JSON snapshot. Database constraints bind each approved type
to exactly one explicit subject shape, a bounded title, optional bounded contribution kind and a
unique idempotency key.

## Finding and fix

- **MEDIUM, fixed:** a Feed Save mutation that correctly failed with
  `SAVED_TARGET_UNAVAILABLE` after a concurrent privacy change left the already-rendered card in
  component memory until manual refresh. `SavedContentService` now identifies that neutral response,
  and `FeedPage` immediately reloads from the authoritative Feed. Unit coverage proves the withdrawn
  title is removed. No authorization or server DTO defect was present.
- **CRITICAL:** none.
- **HIGH:** none.
- **LOW:** none.
- **INFORMATIONAL/deferred:** production reverse-proxy access-log redaction for token-bearing
  ShareLink paths remains the documented P7 concern; it is outside social application authorization.
  The full npm tree retains one high `fast-uri` and two moderate `hono`/`qs` advisory groups only
  through the Angular CLI development toolchain. Production npm dependencies and Python dependencies
  are clean; no unrelated toolchain upgrade was made.

## Regression and data evidence

Focused P5.6 tests add an integrated withdrawal/re-publication chain and cursor-page privacy
rechecks. They prove that Feed, Like, Saved and the canonical public route change together; old Likes
do not migrate; the Saved relationship stays detail-free while private and safely becomes available
on re-publication. Existing P4/P5 suites retain coverage for private media, cross-tenant mutations,
CSRF/origin, Follow/profile/account lifecycle, archive/delete, ShareLink isolation, contribution
privacy, frontend responsive states and accessibility.

P5.6 requires no migration. The single Alembic head remains `20260923_0030`; no historical or manual
social data is fabricated. Manual development data remained 990 CatalogueItems, 990 SourceLinks,
161 CollectionItems, 9 private Media, 260 CatalogueMedia, 177 approved prototype illustrations,
750 CatalogueMediaDerivatives, 4,829 CatalogueFactAssertions, 3 Collections and 2 Users. PublicProfile,
public Collection, public Item, ShareLink, Follow, Activity, Like and Saved counts remained zero.

Closure verification passed the focused and full backend suites, Ruff format/check, strict MyPy,
frontend format/lint/unit tests, EN/RU parity and localized builds, full Playwright including current
responsive/Axe smoke, Markdown links, diff hygiene, Mailpit opt-in, the single Alembic head and
`alembic check`. The final baseline is 408 backend tests passed plus the expected normal-suite
Mailpit skip, the opt-in Mailpit test passed, 211 frontend unit tests passed, 91 Playwright tests
passed, and 1,642/1,642 EN/RU messages matched.

## Decision and boundary

All P5.6 privacy-enforcement criteria pass with zero unresolved Critical and zero unresolved High
social/privacy finding. P5.6 is closed. Platform Phase 5 remains active; P5.7 is the next package and
was not started.
