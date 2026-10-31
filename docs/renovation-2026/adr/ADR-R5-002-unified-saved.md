# ADR-R5-002 — Unified Saved

**Status:** `ACCEPTED`; the original R5B implementation received independent `NEEDS FIX`, and
corrected cumulative R5B/R5B.1 is independently accepted at
`2e8949fce5e45f003cb917ba6951dd4861d085a8`

**High-level direction:** `OWNER-APPROVED` by PRD-17 / OWNER-SOC-002

**Proposal date:** 2026-10-31

**Package:** R5A source discovery; R5B bounded implementation at
`35eed81a077790e89a37fe9430fe845353814fae`; R5B.1 correction on
`codex/renovation-r5b1`; R5E preserves and regression-tests its return contract

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Context

The Owner has approved one user-facing **Saved** destination. That decision is not reopened. The
destination aggregates existing private save relationships while preserving their source identity:

- public Collections and public physical Items currently use `SavedPublicContent`;
- Community Posts currently use `SavedPost`;
- Wishlist remains separate acquisition intent;
- the global Catalogue has no approved bookmark target.

Today `/saved` reads only `SavedPublicContent` using page/offset pagination. Community renders a
separate Saved-post section using a keyset cursor. Both stores already retain a neutral removable
row when a surviving target is no longer authorized. The contract must combine them without
copying targets, rewriting timestamps, inventing one generic save table or deleting data.

The current source map is in
[R5 Social, Discovery & Unified Saved Contracts](../design/R5-social-discovery-saved-contracts.md).
The existing [P5.5 Saved contract](../../PLATFORM_P5_5_SAVED_PUBLIC_CONTENT.md) and
[Community contract](../../COMMUNITY_NETWORK.md) remain authoritative until a later approved
implementation adopts this ADR.

## Decision proposal

Create one owner-private aggregate read model and one `/saved` workspace over the two existing
authoritative stores. Keep all source mutations and rows compatible. Add no Catalogue target,
Wishlist relation, snapshot or destructive migration.

### Supported target types

| Unified kind     | Exact meaning                                     | Source store                            | Existing source mutation            |
| ---------------- | ------------------------------------------------- | --------------------------------------- | ----------------------------------- |
| `collection`     | another collector's canonical public `Collection` | `SavedPublicContent.collection_id`      | `/api/v1/saved/collections/...`     |
| `physical_item`  | another collector's physical `CollectionItem`     | `SavedPublicContent.collection_item_id` | `/api/v1/saved/items/...`           |
| `community_post` | one authored Community `Post`                     | `SavedPost.post_id`                     | `/api/v1/community/posts/{id}/save` |

`physical_item` does **not** mean global `CatalogueItem`. Catalogue records, profiles, Activities,
messages, ShareLinks, private Media, comments and Wishlist entries are not Saved targets.

### Stable typed identity

Every aggregate entry has two deliberately different identities:

1. **relationship identity:** `(source, saved_id)`, where the API source is
   `public_content | post` and `saved_id` is the original unchanged source-row UUID;
2. **target identity:** `(target_kind, target_id)`, returned only when the target is currently
   authorized and the source DTO already permits that target ID.

The client may derive an `entry_key` such as `saved_post:<saved_id>` for rendering/focus. The
server does not create a replacement primary key. A raw UUID without its source/type is never
globally meaningful, and an unavailable entry never reveals its former target ID.

This preserves existing IDs, timestamps, source APIs and account-export semantics.

### Authoritative time and mixed ordering

`saved_at` is the original `created_at` from the relationship row. It is never changed by target
edits, privacy changes, moderation, re-publication, list reads or migration into the unified view.

The common order is:

```text
saved_at DESC,
target_kind rank ASC,
saved_id DESC
```

The fixed engineering tie rank is `collection`, `physical_item`, `community_post`. It carries no
relevance or popularity meaning; it only makes equal timestamps deterministic. The same filter and
unchanged data produce the same page sequence.

### Filters

The first UI and API support only:

- `all`;
- `items` → `physical_item`;
- `collections` → `collection`;
- `posts` → `community_post`.

No folders, labels, notes, manual ranking, full-text search, Catalogue filter or Wishlist tab is
introduced. Filter labels use ordinary RU/EN terms while the DTO remains unambiguous.

## Aggregate API and query shape

### Compatible surface

Add a new aggregate endpoint, for example:

```text
GET /api/v1/saved/unified?kind=all|items|collections|posts&cursor=...&limit=24
```

Do not silently replace the response schema of existing `GET /api/v1/saved` or
`GET /api/v1/community/saved`; existing source pages/tests/clients remain compatible while the
Angular `/saved` workspace adopts the aggregate.

The endpoint:

1. requires the authenticated alpha participant and derives owner ID from session;
2. builds one SQL `UNION ALL` over owner-qualified `SavedPublicContent` and `SavedPost` relationship
   rows;
3. normalizes source, target kind, saved row ID, target ID and saved time;
4. applies type filter and strict cursor comparison in PostgreSQL;
5. orders and limits to at most 48 plus one before enrichment;
6. batch-loads the page's distinct target/profile/audience/media facts by type;
7. projects available targets through their existing allowlists and returns neutral unavailable
   entries otherwise.

It must not call each source list endpoint, fetch all saves into Python/browser memory, query once
per row, create image grants for non-page rows or materialize a second ownership table.

### Cursor contract

The opaque cursor is strictly validated and bound to:

- schema/version;
- selected type filter;
- last `saved_at`;
- last target-kind rank;
- last saved relationship UUID.

Authentication supplies owner authority; a cursor never does. Wrong filter/version/types,
non-finite/oversized values, malformed timestamps or UUIDs receive a predictable bounded `422`.
Static traversal with equal timestamps has no duplicate or omission.

The list is live rather than snapshot-frozen. New saves above the current boundary appear after a
refresh from the first page. Removing or hard-deleting an entry between pages may shorten later
pages; it must never expose another row or broaden the filter. The UI offers an explicit Refresh
that returns to the first page while keeping the selected type.

### Privacy and pagination

Owner and type membership are applied before pagination. Under the recommended neutral-retention
policy, current target visibility is not an exclusion predicate: an owner-authorized relationship
remains a page member and is projected either available or neutral. This means privacy changes do
not cause a browser-selected page to be filtered in Python or silently filled with later targets.

Page-bounded enrichment still evaluates every target's current authoritative policy before any
detail is returned:

- Collection/physical Item: current P4 public profile, consent, owner, visibility and lifecycle;
- Community Post: capability, audience, author/profile/account, moderation/delete and symmetric
  block state;
- media: only the already permitted public/Community derivative, never personal/private Media or
  object keys.

If a future Owner decision chose omission rather than neutral retention, current eligibility would
have to be applied in SQL before cursor/limit. Filtering only the selected page afterward would
produce false empty pages and counts. That alternative is not recommended.

### Truthful total

Return an exact `total` for relationship rows owned by the viewer under the selected type filter,
including neutral unavailable rows. Label it as saved references, not visible targets. Do not
return another user's totals or a public target popularity count.

Hard target deletion currently cascades the save row, so the relationship then disappears from the
total. No target snapshot exists to reconstruct it. That limitation is truthful and unchanged.

## Target lifecycle matrix

| Target transition                                                                                      | Unified Saved behavior                                                                                 | Relationship behavior                                         |
| ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------- |
| remains currently authorized                                                                           | show current safe projection and route                                                                 | original row/ID/time unchanged                                |
| public Collection/Item becomes private, archived, deleted, owner/profile ineligible or consent-revoked | neutral type + saved time + Remove only                                                                | retain row while FK target survives                           |
| same Collection/Item becomes eligible again                                                            | current safe projection returns                                                                        | same row/ID/time                                              |
| Community Post becomes audience-ineligible, blocked, user-deleted or moderation-removed                | neutral type + saved time + Remove only                                                                | retain row while Post survives                                |
| Community capability OFF                                                                               | neutral Post entry; no Post details or route                                                           | retain `SavedPost`; aggregate Remove remains owner-authorized |
| Community Post/Collection/Item is permanently hard-deleted                                             | no entry                                                                                               | existing FK cascade removes save row                          |
| author account erased                                                                                  | apply current source contract: safe erased-author public Post may remain; ineligible target is neutral | no new identity snapshot                                      |
| publication epoch/activity changes                                                                     | Saved canonical target remains independent                                                             | do not retarget to Activity or copy Likes                     |
| Catalogue item behind a physical Item changes/merges                                                   | show current authorized physical Item projection                                                       | target remains exact physical `CollectionItem`                |

Unavailable rows expose only `entry_key`/source-safe `saved_id`, `target_kind`, `saved_at`,
`available=false` and Remove capability. They expose no former title, owner, handle, target UUID,
image, route, privacy reason, moderation state, block direction, storage key or private parent.

## Duplicates and collisions

- Database uniqueness already prevents two `SavedPublicContent` rows for the same user/Collection
  or user/physical Item and two `SavedPost` rows for the same user/Post.
- Repeated save remains idempotent and preserves the first relationship timestamp.
- A saved physical Item and a saved Post that links that Item are two intentional entries with
  different meaning; the aggregate does not deduplicate them.
- UUID collisions across source tables are harmless because source/type is part of identity.
- A Collection and physical Item never merge into one card even if they share title/image.
- Catalogue merge cannot retarget a Saved physical Item into a Catalogue bookmark.

## Unsave contract

**Remove from Saved** removes only the current user's exact typed relationship.

Recommended aggregate mutation shape:

```text
DELETE /api/v1/saved/unified/{source}/{saved_id}
```

The server validates the enum, derives the owner and dispatches to the matching source table with
an owner predicate. Unknown/foreign/already-removed IDs are repeat-safe and reveal no target.
Removal must not:

- delete or edit the target;
- remove another source relationship;
- change Wishlist, Like, Follow, Feed, recommendation or visibility;
- require the unavailable target to be readable;
- create a social notification or Activity.

Existing source Save/Unsave endpoints remain authoritative on source pages. After aggregate
removal, revisiting or refreshing a source page obtains `viewer_saved=false`. After source-page
removal, Refresh on `/saved` removes that relationship. Frontend optimistic state may update only
after authoritative success; failures retain the row and offer Retry.

## UI, URL and return behavior

The existing authenticated `/saved` route remains the one user-facing destination.

- Header explains briefly that Saved is private and Wishlist is for acquisition intent.
- Filter is canonical URL state, for example `kind=all|items|collections|posts`.
- Page cursor is URL state; changing filter clears it. Equivalent/default state canonicalizes
  without an extra semantic request.
- Refresh repeats the exact applied filter from page one.
- Loading does not show a false empty result. Delivery failure keeps the applied filter and offers
  Retry of the exact request.
- An invalid/mismatched cursor produces a bounded recovery state, never a fallback that silently
  changes type.
- Opening a target stores a bounded, account-scoped Saved return context containing filter, cursor,
  scroll and focused `entry_key`; it stores no target-private detail.
- Browser Back/Forward and explicit **Back to Saved** restore the applicable page/focus when
  possible. If membership changed, reload truthfully and focus the nearest safe heading/card.
- A neutral unavailable row has no target link but always has Remove.
- Empty means zero owned relationships under the selected type. A page containing only unavailable
  rows is not empty.

The first implementation reuses existing Saved and Community Post card components only where their
semantics match. It must not duplicate a full Post interaction surface inside Saved or make Save
status itself public.

## Failure and consistency behavior

- A normal unavailable target is a successful neutral row, not a request error.
- If the aggregate relationship query or required page enrichment fails unexpectedly, return one
  bounded `503`/stable error and no misleading partial page.
- A missing/unavailable image uses the existing safe fallback while retaining readable text; an
  image delivery failure is not evidence that the target is private.
- Concurrent unsave/save is resolved by existing uniqueness and owner predicates. A successful
  retry returns the authoritative relationship state without duplicating rows or changing time.
- A Community capability change cannot erase rows. It changes only whether Post details are
  currently projectable.
- The aggregate endpoint does not cache personalized responses publicly and returns no cross-user
  save count.

## Compatibility and data migration

No save-row migration is recommended:

- keep existing `SavedPublicContent.id`, `SavedPost.id` and `created_at` values;
- keep both source unique constraints and foreign-key lifecycle behavior;
- keep source APIs for existing buttons/pages/account export;
- add no generic target type, nullable polymorphic ID, target snapshot or backfill;
- preserve account-erasure cascades and current private export boundaries.

A new endpoint/UI may need no schema migration. An index is justified only by a measured union plan
on representative data; R5A runs no benchmark and claims no index need.

## Alternatives considered

### A. SQL aggregate over existing stores — recommended

Smallest read-only integration, stable source identity, no copied data and straightforward
source-specific removal. Costs are an aggregate cursor and page-bounded multi-type enrichment.

### B. Copy all saves into a new generic table — rejected

Would require destructive/dual-write migration, timestamp and ID reconciliation, polymorphic
integrity, rollback and source drift handling without a user benefit.

### C. Browser merges two source endpoints — rejected

Cannot provide correct global ordering, bounded pagination, truthful totals or one failure model;
it risks downloading entire sources and filtering private eligibility after pagination.

### D. Omit unavailable references — not recommended

Reduces neutral cards but silently loses owner intent during reversible privacy/moderation/block or
feature-gate changes and destabilizes pages/counts. Hard deletion already removes rows by FK.

## R5B implementation decision

The R5B Owner authorization accepts the detailed recommendation: surviving but currently
unavailable references remain neutral removable entries and count toward the private filtered
Saved total. It also accepts a narrow Community-OFF management path that can list only neutral Post
relationships and remove the exact owner row without projecting Post content or enabling a new
save. The high-level destination, target set, Wishlist separation and non-destructive persistence
boundary remain unchanged.

R5B implements the aggregate GET and typed DELETE, moves `/saved` to the four-filter aggregate,
replaces Community's duplicate Saved-post list with a link, and adds bounded URL/return state. The
source APIs and schemas remain compatible. No table, backfill, dual-write or migration was added.

## R5B and R5B.1 evidence

- mixed Collection/physical Item/Post relationships, equal timestamps, typed UUID collisions and
  deterministic cursor traversal are covered by PostgreSQL integration;
- owner/Guest/foreign boundaries, unavailable DTO sentinel absence, reversible public-resource
  eligibility, Community OFF and exact repeat-safe removal are covered;
- source parity, genuine unsave/resave identity, stable idempotent save time, shared Post rate
  events and required-query failure are covered;
- cursor filter mismatch, malformed/oversized/type/rank/time/UUID bounds and truthful totals are
  covered;
- the guarded 10k fixture records fixed page query counts, response sizes, local latency and
  representative plans without justifying a new index;
- Angular covers request/remove races, exact Retry, filters/URL, same-URL Refresh, account
  isolation, neutral rows and bounded return/focus;
- the R5B browser used all three types with Community ON, keyboard actions, source parity, target
  return, a soft-deleted neutral Post and the compact Community link; Community OFF neutral DTO,
  guarded source, quota and removal are PostgreSQL integration evidence;
- inspected originals cover RU/EN, Light/Dark and 1440/768/390/320 CSS px.

Independent review retained this ADR boundary but marked R5B `NEEDS FIX`. R5B.1 adds exact
route-state ownership for rows/count/cursor, bounded account-scoped Saved predecessors,
idempotent confirmed-removal reconciliation and one User-first SavedPost serialization order. Its
red baseline reproduces all four findings, and its final focused PostgreSQL/Angular/browser gates
pass. No schema, aggregate SQL shape or accepted product policy changed.

## Consequences and stop

The implemented decision gives collectors one simple Saved destination while keeping the core
typed, owner-private and reversible. Corrected cumulative R5B/R5B.1 is independently accepted at
`2e8949fce5e45f003cb917ba6951dd4861d085a8`. R5E preserves the decision and closes only two bounded
Saved return/focus observations. Neither package authorizes production access or deployment.
