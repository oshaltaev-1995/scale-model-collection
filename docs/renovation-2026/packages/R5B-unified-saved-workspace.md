# R5B — Unified Saved Workspace

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** historical local `PASS`; independent review `NEEDS FIX`, corrected by R5B.1;
corrected package acceptance pending

**Accepted base:** `4f208dc74426c769655c593aca6e00a5507b40ac`

**Branch:** `codex/renovation-r5b`

**Tested application/browser harness:** `35eed81a077790e89a37fe9430fe845353814fae`

**Alembic:** unchanged sole/current head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

R5B implements the Owner-approved Unified Saved boundary without replacing either authoritative
save store. An eligible signed-in collector now uses one `/saved` workspace for existing public
physical Item, public Collection and Community Post references. The four applied filters are
**All / Items / Collections / Posts**. Wishlist remains a separate acquisition-intent product and
the global Catalogue did not gain a bookmark target.

R5A was independently accepted only as documentation/source discovery at the required base. R5B
accepts and implements the precise ADR-R5-002 choices authorized by the Owner prompt: neutral
retention of surviving unavailable references, an OFF-safe Post management boundary and typed
owner-scoped removal. ADR-R5-001 remains proposed; R5C and later social packages are not started.

Independent review retained that product/architecture boundary but found four implementation
defects in list-state isolation, Saved-page predecessor navigation, late Remove reconciliation and
SavedPost lock ordering. The bounded [R5B.1 correction](R5B1-saved-state-navigation-concurrency.md)
records their red/green evidence. This notice preserves R5B's original local result rather than
retroactively presenting it as independently accepted.

## Source-to-section checklist

| Saved section | Authoritative relationship              | Existing population/authorization reused                                                                                           | R5B membership and projection                                                                                        |
| ------------- | --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Collections   | `SavedPublicContent.collection_id`      | public profile/consent/account, Collection visibility and lifecycle through `saved_content.py`                                     | owner-qualified `collection` branch; current safe Collection DTO or neutral row                                      |
| Items         | `SavedPublicContent.collection_item_id` | public profile/consent/account, physical Item visibility/lifecycle and public Catalogue image through the existing Saved projector | owner-qualified `physical_item` branch; current safe physical Item DTO or neutral row                                |
| Posts         | `SavedPost.post_id`                     | Community capability, audience, author/profile/account, moderation/deletion, follow and symmetric-block policy                     | owner-qualified `community_post` branch; current safe Post DTO or neutral row; always neutral while Community is OFF |
| All           | both source tables                      | the three exact rules above                                                                                                        | SQL `UNION ALL`; no browser/source-list merge and no generic persistence table                                       |
| Remove        | exact source row                        | existing `remove_saved()` and shared `COMMUNITY_SAVE_CHANGED` enforcement                                                          | `(source, saved_id, authenticated owner)`; repeat-safe and target-readability independent                            |

No source response schema changed. Existing Save/Unsave controls and APIs remain compatible.
Community's duplicate full Saved-post list was replaced by a compact link to
`/saved?kind=posts`; ordinary Post-card Save controls remain in place.

## Implemented API and ordering

- `GET /api/v1/saved/unified?kind=all|items|collections|posts&cursor=...&limit=...`
- `DELETE /api/v1/saved/unified/{source}/{saved_id}`
- default page size `24`, hard maximum `48`, with one lookahead row;
- exact private filtered relationship total, including neutral unavailable rows;
- relationship identity is always `(source, saved_id)`; target identity appears only inside an
  authorized current projection;
- order is `saved_at DESC`, fixed kind rank
  `collection(0) < physical_item(1) < community_post(2)`, then `saved_id DESC`;
- cursor v1 binds the applied filter and exact ordering tuple. It strictly validates key set,
  version, filter, timezone-aware timestamp, rank and UUID with a maximum encoded length of 768;
- traversal is live rather than snapshot-frozen. Refresh keeps the applied filter and returns to a
  genuinely reloaded first page.

The relationship page and total are selected in PostgreSQL before enrichment. Only page target
IDs are batch-loaded. The endpoint performs no per-row SQL or object-storage HEAD call and creates
no grants for non-page rows. Required relationship/enrichment failure returns stable
`SAVED_READ_UNAVAILABLE` rather than a false empty or partial page.

## Authorization, privacy and Community OFF

The aggregate uses the signed-in participant as save owner; global Owner/Reviewer roles are not a
prerequisite. Guest access remains `401`. Every read/delete is owner-qualified.

An unavailable response contains only source-safe relationship identity, target kind, saved time,
`available=false` and Remove capability. It has no former target UUID/title/body/owner/handle,
route, image, privacy or moderation reason, storage key, rights evidence or private parent facts.
This is enforced by the backend response model and projection, not by Angular hiding fields.

When Community is OFF, existing Community routes retain their guards. Unified Saved can count and
list the owner's existing Post relationships only as neutral entries and can remove the exact row.
It does not load/project Post content, create media grants, enable Community or permit a new Post
save. Post removal reuses the same `COMMUNITY_SAVE_CHANGED` rate-event transaction and `429`
boundary as the legacy source endpoint; a no-op retry does not spend another event.

## UI and continuity

The existing `/saved` route now provides the four compact filters, truthful loading/empty/
all-unavailable/error states, readable cards and one Remove action. Unavailable rows contain no
link or inferred reason. Available Posts use a compact discussion preview rather than a second
interaction surface.

Applied filter and keyset cursor are canonical URL state. Filter change resets the cursor;
Back/Forward restores it. Malformed or incompatible state receives a bounded recovery action and
never falls back silently. Retry repeats the exact applied request. Refresh performs an actual
first-page request even when Angular would otherwise treat navigation as same-URL.

Available targets carry only a typed `savedReturn` key plus filter/cursor. The corresponding
session context is account-scoped, expires after 24 hours, is bounded to 24 entries per account and
contains only filter, cursor, scroll and typed relationship focus key. It has no target content or
arbitrary redirect URL. Late list/remove responses are fenced by navigation, account and component
lifetime. A confirmed removal remains absent if its follow-up refresh fails; a separate refresh
error and Retry remain visible.

## Verification summary

| Evidence                                     | Result                                                                                    |
| -------------------------------------------- | ----------------------------------------------------------------------------------------- |
| backend cursor + Saved/Community integration | `28 passed`: `14` unit + `14` integration                                                 |
| backend static                               | Ruff format/check pass; strict mypy pass for `179` source files                           |
| focused Angular                              | `35 passed` in `7` files                                                                  |
| full Angular                                 | `691 passed` in `95` files                                                                |
| frontend static/localization                 | lint pass; changed files formatted; `3,710 EN / 3,710 RU`                                 |
| optimized localized builds                   | web/native pass; initial bundle `685.73 kB`                                               |
| real isolated browser                        | `3 passed`; Community ON, actual PostgreSQL/FastAPI/optimized Angular, real APIs/keyboard |
| schema                                       | sole/current `20261030_0069`; `alembic check` reports no new operations                   |
| exact fixture cleanup                        | all named database residuals `0`; fixtures create no storage objects; stack removed       |

The real journey ran with Community ON. It creates all three source relationships through current
APIs/UI, changes filter, opens an exact target and restores scroll/focus, removes an exact public
relationship and confirms source parity, soft-deletes one Post and removes the resulting neutral
relationship, and verifies that Community contains only the compact Saved destination link. Its
source `/api/v1/community/saved` requests returned `200` before and after removal. It uses
Enter/Space for real save/remove interaction. Community OFF is PostgreSQL integration evidence:
neutral DTO, guarded source `404`, shared quota `429`, successful Remove and sequential no-op retry.

## Bounded performance

The guarded PostgreSQL fixture contains 10,000 owned relationships for one synthetic author and
one viewer: 200 Collections, 6,800 physical Items and 3,000 Posts, without media. The fixture
creates no storage objects. At page size 24, both the
100-row and 10,000-row mixed sets use 20 SQL statements; page size 48 also uses 20. Type-specific
48-row pages use 10 statements for Items/Collections and 19 for Posts. The measured large-set
latencies were 13.496–26.742 ms and responses 19,883–36,238 bytes on that local synthetic stack;
these are shape-specific observations, not universal query guarantees or a production SLA.

Representative hand-written equivalent plans show mixed page/count execution at 2.529/2.733 ms
and the Post page index-only path at 0.035 ms. The 10k sequential scans remain small in this local
shape and did not justify a migration or speculative index. The plan is explicitly representative,
not claimed as captured exact SQL text from the endpoint.

## Visual evidence and limitations

Five inspected originals cover 1440/768/390/320 CSS px, RU/EN and Light/Dark: mixed results,
return focus, a neutral Post, invalid-state recovery and the compact Community link. The neutral
320 px card is readable and exposes no former target detail. Assertions check page/panel overflow.

Inherited global header/whitespace density remains R6 work. `community-page.scss` is now 4.49 kB,
above the inherited 4 kB warning but below the unchanged 8 kB hard limit. The initial bundle remains
the inherited `685.73 kB`; existing component and 500 kB initial warnings remain visible. Native is
a build only, not device acceptance.

The list is deliberately live, not a frozen snapshot. Hard target deletion continues to cascade
the source relationship, so no historical neutral row can be manufactured afterward. R5B adds no
full-text search, folder/tag/note/ranking system, local/offline Saved or Community/Feed redesign.

## Stop

R5B's local result is retained, but independent review required R5B.1. OPS-01 remains active. No
PR, main merge, production migration, release or deployment occurred. R5C/R5D/R5E/R6/R7/R8 have
not started.
