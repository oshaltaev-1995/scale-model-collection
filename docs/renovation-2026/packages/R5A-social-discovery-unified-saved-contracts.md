# R5A — Social, Discovery & Unified Saved Contracts

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS` for the authorized documentation/source-discovery package; independent R5A
acceptance pending

**Policy status:** ADR-R5-001 and detailed ADR-R5-002 remain `PROPOSED`; PRD-17's high-level one
Saved destination remains `OWNER-APPROVED`

**Base:** `codex/renovation-r4d` at
`701539cda981590eddb3ebdd98bae2eda6a4211f`

**Accepted application/harness inherited from R4D:**
`c71a37f2176db2819eb21fc4da7d4195eef82ba7`

**Package branch:** `codex/renovation-r5a`

**Alembic:** migration files unchanged; recorded sole head `20261030_0069`; no database/drift run

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R5A records the independently accepted R4 closeout, maps current social/Saved behavior from exact
source and accepted contracts, proposes two concrete ADRs and sequences bounded R5 packages. It
changes documentation only.

It changes no backend/frontend application file, test/harness, migration, schema, dependency,
infrastructure, runtime setting, style, translation or data. It starts no Docker/browser/database
stack and executes no runtime, build, migration, benchmark or screenshot campaign.

The detailed discovery and interaction map are in
[R5 Social, Discovery & Unified Saved Contracts](../design/R5-social-discovery-saved-contracts.md).
The policy proposals are:

- [ADR-R5-001](../adr/ADR-R5-001-discovery-followers-incoming-messages.md) — opt-in discovery,
  follower presentation, block effectiveness and ordinary versus Exchange initiation;
- [ADR-R5-002](../adr/ADR-R5-002-unified-saved.md) — typed aggregate semantics over the two current
  save stores.

## R4 closeout recorded by R5A

Independent review accepts R4D and cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`. Historical local `PASS` / independent `NEEDS FIX`
records remain intact. `AUD9-012` closes only against the explicitly defined current public-item
action contract; the original private screenshot, route, actor and state remain unavailable and
are not claimed as reproduced.

Evidence attribution is deliberately narrower than the original supplied run report:

- R4D runtime counts remain supplied execution results; independent review inspected the actual
  test/harness source but did not rerun the real stack;
- the reviewer did not receive or inspect the R4D evidence ZIP, raw logs or original screenshots;
- the real harness demonstrates cancel-time focus restoration but does not itself activate the CTA
  by Tab/Enter;
- exact Exchange-context policy also relies on the existing backend regression; the browser checks
  the returned context against message history rather than independently proving every backend
  predicate;
- the fixture's constant `private_sentinel_exposed` value is not an independent privacy assertion;
- residual-zero cleanup evidence comes from the recorded residual queries, not the cleanup
  function's intended-target counts.

These clarifications change no R4 implementation or runtime verdict. Production remains
`NOT TESTED` and `NOT DEPLOYED`.

## Source-discovered capability result

### Present and reusable

- optional exact-handle PublicProfile with append-only publication consent and owner
  activation/deactivation/revocation;
- outgoing private Following with retained neutral unavailable rows;
- legacy chronological publication Feed plus separate capability-gated Community feeds, authored
  Posts, one-level discussion, reactions, saves, reports and notifications;
- participant-private ordinary direct messages, unread/read state, block/report/moderation and
  contextual Exchange messages;
- private `SavedPublicContent` for public Collections/physical Items and private `SavedPost` for
  Community Posts;
- current allowlisted privacy/lifecycle/consent projections, owner-scoped removal and account
  erasure boundaries.

### Missing or inconsistent

- no collector directory/search endpoint, route, model preference or index;
- no incoming followers surface or approved count/identity visibility;
- no recipient preference for who may start an ordinary conversation;
- the public Profile Message action does not preflight the sender's own active profile, so a
  no-profile sender can reach Compose before server-authoritative Send rejects it;
- Follow/legacy Feed do not visibly use the block predicate that Community/messaging already use;
- `/saved` excludes Community Posts, while Community has a separate Saved section and cursor;
- social navigation/action density and narrow layouts remain owner-observed R5/R6 issues.

### Not missing

R5A does not label profiles, follows, feeds, Community, comments, messages, blocks, reports,
notifications or source-specific saves as absent merely because discovery and aggregation are
missing. Existing tests were inspected for scope but were not executed by this package.

## Proposed policy summary

### ADR-R5-001 recommendation

- authenticated-only directory, default OFF per profile;
- exact profile remains independent from directory opt-out;
- search only normalized handle and display name; exclude email/User ID, bio/location/links/
  interests/holdings/posts/messages/private facts;
- any active account may continue following without creating a profile;
- private incoming follower list/count for the profile owner, no public graph/count; safe active
  identities or neutral private/unavailable rows only;
- symmetric block suppresses effective Follow, directory pair result, legacy/Community feeds and
  contact actions without deleting rows or revealing direction;
- new ordinary DM preference: `people_i_follow` recommended default,
  `any_active_profile`, or `nobody`;
- existing conversations retain history and current send rules; live exact Exchange offers remain
  a separate explicit contextual invitation;
- opt-out, deactivation, consent revocation and erasure remain different operations.

Genuine Owner choices are directory audience, public versus private follower count/presentation,
and the default ordinary-message initiation policy.

### ADR-R5-002 recommendation

- one `/saved` destination with All, Items, Collections and Posts;
- exact kinds are `Collection`, physical `CollectionItem` and Community `Post`; no Catalogue
  bookmark and no Wishlist merge;
- stable relationship identity is source + original saved-row ID; target identity remains typed and
  is omitted when unavailable;
- original source `created_at` is authoritative; mixed order is saved time, fixed type rank and
  saved UUID;
- a new bounded SQL aggregate read endpoint preserves source endpoints/data;
- current unavailable surviving targets remain neutral removable entries and count as private
  saved references; hard deletion retains current cascade behavior;
- typed unsave removes only the owner relationship;
- canonical URL filter/cursor plus bounded return context preserve refresh/Back/Forward/detail
  return;
- no row migration is expected; an index requires measured query-plan evidence.

The only remaining visible ADR-R5-002 approval is the recommended neutral unavailable-row
semantics. The high-level unified destination and Wishlist separation are already approved.

## Interaction and package sequence

Target journeys are deliberately simple:

1. find an opted-in collector → canonical profile → Follow or allowed contact;
2. manage outgoing Following and private incoming follower state without a public graph;
3. open an existing conversation or explicitly send one allowed ordinary/Exchange first message;
4. move through Community/profile/feed/notification links to one canonical discussion;
5. save from any source → find it in one `/saved` view → return to the same filter/focus → remove
   only the typed relationship.

Recommended dependency order:

1. **R5B Unified Saved vertical slice** — recommended next after ADR-R5-002 detail acceptance;
2. **R5C opt-in collector directory** — after ADR-R5-001 directory approval;
3. **R5D follower presentation and incoming-message policy** — after follower/DM decisions;
4. **R5E social journey consolidation** — functional navigation/return cleanup after contracts are
   stable; broad typography/spacing/header/footer polish remains R6.

R5A authorizes none of these implementation slices.

## Validation and stop

Proportionate R5A checks are limited to:

- exact Git base/ancestry/remote/clean preflight and package-branch creation;
- targeted inspection of authoritative contracts, current routes/APIs/models/services/components
  and representative existing tests;
- Markdown formatting and local-link validation;
- exact documentation-only diff boundary;
- migration-file identity and static sole-head metadata `20261030_0069`;
- normal documentation commit/push and final local/upstream/remote equality.

No backend, Angular, Playwright, optimized build, browser, database, Alembic current/check,
performance, storage, screenshot or production command is executed or claimed. No evidence ZIP is
required.

Stop after the documentation commit and ordinary push. R5 functionality remains unimplemented and
not independently accepted.
