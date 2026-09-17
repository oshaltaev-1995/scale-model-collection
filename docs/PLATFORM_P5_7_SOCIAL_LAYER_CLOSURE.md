# Platform P5.7 — Social Layer & Activity Feed Closure

Status: **CLOSED**. Platform Phase 5 is **CLOSED / COMPLETE**. P6.1 was not started.

## Purpose and authoritative exit criteria

P5.7 is the integrated closure audit for Platform Phase 5. It adds no product feature, endpoint,
schema or migration and does not begin discussions, notifications or moderation. The authoritative
roadmap defines completion by six criteria:

1. public users can be followed;
2. public activity can be produced safely;
3. feed works;
4. private events never leak;
5. visibility changes are respected;
6. basic interaction is available without turning the app into a generic social network.

All six criteria pass. P5.1–P5.6 remain closed and their approved boundaries are unchanged.

## Exit evidence

| Criterion | Result | Integrated evidence |
| --- | --- | --- |
| Public users can be followed | PASS | `PublicProfileFollow` is a one-way, unique, private User-to-PublicProfile relationship. Authenticated users, including users without a profile, can follow/unfollow and manage a bounded Following list. Effective use requires active accounts and an active target profile. Self-follow, friendship, approval, public graph/counts and follower-only visibility are absent. |
| Public Activity is produced safely | PASS | Trusted Collection/Item publication and approved Catalogue-contribution transactions may append one idempotent `SocialActivity` for an active PublicProfile actor. The three types and explicit subject shapes are database constrained; snapshots contain only bounded public-safe title/context. Private actions, Follow, Like, Saved and ShareLink emit nothing. |
| Feed works | PASS | Authenticated `/feed` and `GET /api/v1/feed` compose effective followed profiles with effective Activities, ordered by `created_at DESC, id ASC` with validated bounded cursor pages. Viewers need no PublicProfile. There is no Feed persistence, fan-out, global stream, recommendation or engagement ranking. |
| Private events never leak | PASS | Activity storage and Feed/Like/Saved DTOs structurally exclude account identity, money, seller/source, valuations, notes, Tags/custom fields, private parent context, private Media, ShareLink credentials, reviewer evidence and operational state. Only approved shared Catalogue media can appear. |
| Visibility changes are respected | PASS | `public -> private` retires the publication epoch transactionally. Feed/Like disappear on the next request; Saved becomes a detail-free unavailable relationship. Re-publication creates a new Activity with independent Likes while the canonical bookmark can become available again. Profile/account/archive/delete and every cursor page re-evaluate current policy. |
| Basic interaction without generic social-network scope | PASS | Phase 5 provides Follow, one Activity-scoped Like, and private canonical-resource Saved state. It adds no reaction picker, public liker/saver graph, popularity metric, gamification, comments, messages, notifications, reposts, recommendations, trending or arbitrary posts. |

## Integrated Phase 5 model

P5.1–P5.6 form one coherent, privacy-safe social layer:

- Follow stores private one-way intent toward `PublicProfile`; it grants no visibility or capability;
- Activity is a trusted public-event candidate, not domain truth, authorization, notification or a
  Feed row;
- Feed is a live bounded query over effective follows and effective Activities, not persisted
  follower inboxes;
- Like belongs to the authenticated User, targets only an eligible Activity epoch and exposes only
  aggregate count plus current-viewer state;
- Saved belongs to the authenticated User and references a canonical public Collection or Item,
  independently of Activity, Follow, Like and Wishlist;
- Phase 4 effective visibility, lifecycle and canonical public DTOs remain authoritative;
- Like and Saved enrichment occurs only after Feed eligibility and cannot add candidates;
- private Media remains owner-only; social imagery comes only from the existing approved/current
  Catalogue-media projector;
- ShareLink remains an unlisted bearer capability and never becomes social discovery or Saved
  eligibility for private content.

The authenticated social API consists only of Follow state/list/mutations, Feed, Activity
Like/Unlike, and Saved state/list/mutations. User identity is session-derived; there is no
arbitrary-user Feed, anonymous mutation, public follower/liker/saver list or client-supplied actor.
Unsafe mutations retain the existing exact-origin and session-bound CSRF controls.

## Privacy, lifecycle and cross-phase invariants

The P5.6 adversarial audit remains authoritative. Unfollow, actor profile/account suppression,
subject privacy withdrawal, archive/delete and cursor continuation all fail closed on the next
request. Retired publication Activities never resurface and their Likes never migrate. An
unavailable Saved row contains only owner-authorized relationship metadata; it stores no target
snapshot. Direct UUID/slug knowledge and social state never authorize Collection, Item, Media or
ShareLink access.

`User` remains private account identity while Follow targets and Activity actors use
`PublicProfile`. `CollectionItem` remains the physical ownership record; Catalogue remains shared
descriptive knowledge; Wishlist remains acquisition intent. No Phase 6 notification, discussion,
reporting, blocking or moderation domain was introduced.

## Security and data result

P5.6 closed with zero unresolved Critical and zero unresolved High social/privacy finding. Its one
Medium client stale-state issue was fixed and regression-covered. This closure audit found no new
Critical, High, Medium or Low defect. Production reverse-proxy redaction for token-bearing
ShareLink paths remains the documented Platform Phase 7 concern. Production npm and Python
dependencies are clean; the reviewed Angular CLI development-only advisory path remains outside
the production bundle (`fast-uri` High and `hono`/`qs` Moderate through `@angular/cli`).

Manual development data remained unchanged: 990 CatalogueItems, 990 SourceLinks, 161
CollectionItems, nine private Media, 260 CatalogueMedia, 177 approved prototype illustrations,
750 CatalogueMediaDerivatives, 4,829 CatalogueFactAssertions, three Collections and two Users.
PublicProfile, public Collection, public Item, ShareLink, Follow, Activity, Like and Saved counts
remained zero. No social history or relationship was seeded.

## Deferred work

Public follower/following counts and lists, blocking, recommendations, follower suggestions,
interest ranking, global discovery/trending, multiple reactions, public liker lists, reaction
history, direct Catalogue bookmarks, Saved folders/labels/notes, social portability, realtime or
unread Feed state, and persistent/fan-out Feed architecture are optional later enhancements, not
failed Phase 5 criteria.

Comments, discussions, notifications, mentions, reporting, moderation and abuse controls belong to
Platform Phase 6. Production ShareLink path redaction and measured capacity/deployment hardening
belong to Platform Phase 7. Blocking is non-blocking because Phase 5 has no follower-only audience
or private-profile approval model. Chronological followed-profile Feed satisfies the roadmap
without recommendations or public popularity counts.

## Verification and closure

Existing automated coverage maps directly to all six criteria: Follow lifecycle/isolation;
Activity emission, idempotency and epochs; Feed composition/cursors; Like eligibility and epoch
isolation; Saved public eligibility and unavailable projection; and the integrated P5.6 privacy
withdrawal matrix. No ceremonial test was added for P5.7.

The closure gate passed the focused and full backend suites, Ruff format/check, strict MyPy,
frontend format/lint/unit tests, EN/RU parity and localized builds, full Playwright including current
responsive and serious/critical Axe smoke, Markdown links, diff hygiene, Mailpit opt-in, production
npm and Python audits, one Alembic head and `alembic check`. No migration is required; the head
remains `20260923_0030`. The final baseline is 18 focused Phase 5 integration tests and 408 full
backend tests passed plus the expected normal-suite Mailpit skip; the opt-in Mailpit test passed,
211 frontend unit tests passed, 91 Playwright tests passed, and 1,642/1,642 EN/RU messages matched.

Platform Phase 5 — Social Layer & Activity Feed is complete. The next roadmap boundary is Platform
Phase 6 — Discussions, Notifications & Moderation, specifically P6.1 — Comments / discussions.
P6.1 was not started.
