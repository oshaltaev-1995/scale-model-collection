# R5A Social, Discovery & Unified Saved Contracts — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS` for the authorized documentation/source-discovery package; independent
acceptance pending

**Policy:** ADR-R5-001 and detailed ADR-R5-002 remain `PROPOSED`; high-level Unified Saved remains
`OWNER-APPROVED`

**Branch/base:** `codex/renovation-r5a` from
`701539cda981590eddb3ebdd98bae2eda6a4211f`

**Inherited accepted application/harness:**
`c71a37f2176db2819eb21fc4da7d4195eef82ba7`

**Schema:** migration files unchanged; recorded sole Alembic head `20261030_0069`; no database run

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R5A completed targeted source discovery and produced concrete contracts without changing runtime
behavior. It establishes that the current platform already has substantial social functionality;
the bounded R5 gaps are opt-in discovery, incoming follower presentation, new-conversation policy,
one aggregate Saved read model and journey-level simplification.

Deliverables:

- [R5 design/source map](../design/R5-social-discovery-saved-contracts.md);
- [ADR-R5-001](../adr/ADR-R5-001-discovery-followers-incoming-messages.md);
- [ADR-R5-002](../adr/ADR-R5-002-unified-saved.md);
- [R5A package](../packages/R5A-social-discovery-unified-saved-contracts.md);
- updated programme [Status](../STATUS.md), [Roadmap](../ROADMAP.md),
  [Backlog](../BACKLOG.md) and [Decisions](../DECISIONS.md).

No runtime, schema, harness, dependency, style or translation file changed.

## R4 disposition recorded

Independent repository/source review accepts R4D and cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`. The accepted application/harness remains
`c71a37f2176db2819eb21fc4da7d4195eef82ba7`. Historical local and independent correction records
remain unchanged.

The closeout is evidence-precise:

- runtime counts are the supplied R4D execution results; source was reviewed independently;
- the reviewer did not rerun the stack or inspect the evidence ZIP/raw logs/original screenshots;
- the real browser proves focus restoration after cancel, not Tab/Enter activation of the CTA;
- exact contextual policy is jointly supported by the backend regression and browser comparison of
  returned context/message history;
- a constant fixture `private_sentinel_exposed` flag is not an independent privacy assertion;
- cleanup residual zero is attributed to residual-query evidence, not intended cleanup counts.

`AUD9-012` closes only under the defined current public-item action contract. The original private
screenshot/route/actor/state remains unavailable and was not claimed as reproduced.

## Capability findings

| Area                  | Existing current capability                                                                                  | Bounded gap                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| Profile               | optional exact public handle; consented safe fields; active/inactive/revoke                                  | no default-OFF directory preference or search                                                                                        |
| Follow                | private one-way stored edge; outgoing list/state/removal; no profile required for follower                   | no incoming surface/count; base Follow/legacy Feed do not visibly apply block                                                        |
| Feed/Community        | legacy publication Feed plus separate Posts, Latest/Following/For You, discussion, reports and notifications | functional navigation/density reconciliation; do not merge stores implicitly                                                         |
| Messages              | canonical participant-private conversation, retry-safe send, unread/read, symmetric block, reporting         | no recipient policy for a new ordinary conversation; Profile action lacks sender-profile preflight, while Send remains server-denied |
| Exchange contact      | exact live-offer contextual message with current send revalidation                                           | must stay separate from ordinary initiation preference                                                                               |
| Saved Collection/Item | private idempotent relationships, All/Collections/Items, neutral unavailable row                             | `/saved` omits Posts; page/offset only                                                                                               |
| Saved Post            | private idempotent relationship, cursor list, neutral unavailable row                                        | separate Community section/API and capability boundary                                                                               |
| Wishlist              | separate acquisition intent                                                                                  | deliberately excluded from Unified Saved                                                                                             |

## Main source references inspected

Backend:

- `api/public_profiles.py`, `public_profiles.py`, `public_profile_consent.py`, `models.PublicProfile`;
- `api/follows.py`, `follows.py`, `models.PublicProfileFollow`;
- `api/feed.py`, `feed.py`, `api/community_feeds.py`, `api/community_posts.py`,
  `api/community_interactions.py`;
- `api/direct_messaging.py`, messaging/block helpers, `DirectConversation`, `DirectMessage`,
  `UserBlock` and account-erasure handling;
- `api/saved_content.py`, `saved_content.py`, `SavedPublicContent`, `SavedPost`;
- notifications/preferences and feature-gate/router inclusion where they affect the journeys.

Frontend:

- `app.routes.ts` and `app.html`;
- Profile/PublicProfile, Following, Feed, Community, Messages, Saved and Notifications components,
  templates and typed services.

Contracts:

- P5.1 Follow, P5.5 Saved, P5.6 Feed privacy;
- M3/M4 Direct Messaging and I1 Contextual Exchange Messaging;
- Community Network plus current DOMAIN_MODEL, ARCHITECTURE and SECURITY sections.

Existing backend/frontend/Playwright test names were inspected to bound what prior evidence claims.
No test file was executed in R5A and its existence is not reported as a fresh pass.

## Existing versus proposed behavior

### Existing and preserved

- exact active consented profile may be public to Guests;
- following is private and never an ACL;
- any active account can follow without creating its own profile;
- ordinary new DM currently permits any two eligible live profiles, absent block/self;
- contextual Exchange additionally requires the exact live offer;
- source-specific saves remain owner-private, typed and independent of Wishlist/Like/Follow;
- surviving unavailable saves remain detail-free and removable in their source list;
- account/lifecycle/privacy/consent current checks remain server authoritative.

### Proposed, not implemented

- explicit default-OFF authenticated directory over handle/display name only;
- private incoming follower management with no public graph/count;
- symmetric block suppression for effective Follow and legacy Feed;
- recipient policy for new ordinary conversations, recommended default `people_i_follow`;
- live Exchange offer remains a separate contextual invitation;
- one keyset-paginated Saved aggregate over existing stores with neutral unavailable rows;
- filter/URL/return-context continuity and typed owner-only unsave.

## Consolidated Owner decisions

1. **Directory audience:** recommend authenticated participants only; alternative anonymous search
   is not recommended.
2. **Followers:** recommend private owner list/count and no public count/identity; alternative public
   aggregate count only.
3. **New ordinary DM default:** recommend `people_i_follow`, with owner choices
   `any_active_profile` and `nobody`; alternative preserve current open default.
4. **Unavailable Unified Saved:** recommend retaining neutral removable entries in the private
   total; omission is not recommended.

PRD-17's one Saved destination, exact target set, source preservation and Wishlist separation are
already approved and are not requested again.

## Package recommendation

Recommended next slice after R5A independent acceptance and detailed ADR-R5-002 approval:
**R5B Unified Saved vertical slice**. It has the fewest unresolved privacy choices, reuses both
existing stores and can be independently tested without changing public identity or contact rules.

Then:

1. R5C opt-in directory after ADR-R5-001 directory approval;
2. R5D incoming follower/message policy after the visible privacy decisions;
3. R5E functional social journey consolidation;
4. R6 broad typography, spacing, shell, footer and visual polish.

No later package is pre-authorized.

## Validation performed

| Check                                    | Result                                                                     |
| ---------------------------------------- | -------------------------------------------------------------------------- |
| exact base and ancestry                  | pass; branch created from `701539cda981590eddb3ebdd98bae2eda6a4211f`       |
| base remote/divergence/worktree          | pass at preflight; exact accepted base, divergence `0/0`, clean            |
| targeted contract/source/test inspection | complete for the R5A map; no runtime execution claimed                     |
| documentation formatting                 | pass after final documentation check                                       |
| Markdown local links                     | pass after final documentation check                                       |
| diff boundary                            | documentation only; no runtime/test/schema/config/style/translation change |
| migrations                               | unchanged; static revision graph still records sole head `20261030_0069`   |
| database/Alembic current/check           | not run and not claimed                                                    |
| final Git remote/divergence/worktree     | recorded in the final handoff after normal push                            |

R5A ran no backend, Angular, Playwright, optimized build, browser, Docker, PostgreSQL, Garage,
worker, Mailpit, benchmark, database drift, screenshot or production command. No evidence ZIP was
required.

## Limitations and stop

- Current production SHA, feature-gate state, social record counts and real-user behavior were not
  inspected.
- Current Follow/block and Community-capability/Unified-Saved interactions are source findings;
  later implementation must reproduce them in isolated multi-account tests.
- The proposed ADRs are not approved merely because this documentation is complete.
- R5 functionality is not implemented or independently accepted.

Production and real data remain unchanged, `NOT TESTED` and `NOT DEPLOYED`. No PR, main merge,
release candidate, deployment, R5B, R6, R7 or R8 work occurred. Stop after the normal R5A
documentation push.
