# R5B.1 — Saved State, Pagination and Post Removal Concurrency

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Required base:** `85cb7b698a4627648da95a8cc29d223c8a2d8b62`

**Branch:** `codex/renovation-r5b1`

**Tested frontend application:** `1bcae640a22e19b4a433b78525c57559d24e3bdc`

**Browser/evidence harness:** `e388fe29c438d312161b5b4ad8f468390c9e19e5`

**Final tested backend source:** `a053a76834b0f38ca3494c3d69289e8af08f236e`

**Alembic:** unchanged sole/current head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Disposition

The original R5B local result remains historical, but independent review marked that package
`NEEDS FIX`. R5B.1 closes the four bounded findings without changing the accepted Unified Saved
product or persistence architecture. `SavedPublicContent` and `SavedPost` remain authoritative,
Wishlist remains separate, Community OFF remains neutral/remove-only, and ADR-R5-001 remains
`PROPOSED`.

## Finding → correction → regression map

| Finding                                                                       | Correction                                                                                                                                                                                                                                                                                                      | Regression evidence                                                                                                                                                                                                                                                                                      |
| ----------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F1: failed Posts/page read could show the previous All rows, total and cursor | A route/list signature change clears the displayed result before the new request. Result data is associated with its originating state; error and Retry describe the intended filter without falling back. Confirmed removals remain separately authoritative during a same-view failed refresh.                | Real Angular DOM test starts with All, changes to Posts, fails the request and asserts no old row/count/Next; focused tests retain Retry and invalid-state recovery. The real browser injects one Posts `503` and captures the settled empty-error surface.                                              |
| F2: Previous used arbitrary browser history                                   | `SavedReturnContextService` now keeps a bounded account-scoped map from exact `(kind, cursor)` to its known Saved predecessor. Next records the edge; Previous performs Saved navigation. Unknown deep-link predecessors use an honest same-filter first-page action. Browser Back/Forward remains independent. | Service and Router/DOM tests cover known predecessor, direct cursor and account isolation. The real page-size-24 journey proves page 1 → page 2 → Item → Back to Saved → Previous → page 1 → browser Back/Forward with the returned entry focused.                                                       |
| F3: late Remove could double-decrement a fresh total and change a later visit | Navigation `visitId`, list-request generation and confirmed relationship removals are independent. Reconciliation removes/decrements only when the exact typed row is still present. A stale callback may preserve the deletion fact, but cannot set messages, reload, focus or rows for another visit.         | Deferred Angular tests cover All → Posts → All, same-view Refresh, a fresh list already lacking the row, failed follow-up refresh, overlapping successful removals, failed removal, account switch and teardown.                                                                                         |
| F4: typed Post Remove and source Unsave could deadlock                        | All affected Post save/remove paths acquire the established User quota lock first, then re-read/lock the exact `SavedPost` relationship before recording `COMMUNITY_SAVE_CHANGED`. Unknown/foreign/already removed rows remain no-op; an old `saved_id` cannot remove a later re-save.                          | A deterministic PostgreSQL test controls both typed-first and source-first interleavings. Both requests finish without deadlock/500, leave no relationship, and add exactly one event per actual change; a later re-save survives an old-ID retry. Existing OFF/quota/foreign/source tests remain green. |

## Backend serialization contract

The shared `lock_community_interaction_user()` helper exposes the pre-existing User `FOR UPDATE`
serialization point. `save_saved_post()`, `remove_saved_post_for_post()` and typed
`remove_saved_post()` all use this order:

1. lock the exact authenticated User used by the shared Community interaction quota;
2. re-read the exact owner/Post or owner/saved-ID relationship under the same transaction;
3. return a repeat-safe no-op when no current relationship can change;
4. record one shared `COMMUNITY_SAVE_CHANGED` event only for an actual mutation;
5. insert/delete the relationship and commit through the existing endpoint transaction.

No broad retry, exception-to-success conversion, separate rate limit, posting restriction, queue,
table or migration was added. Community OFF continues to deny source reads/new saves while the
owner-private aggregate can remove a neutral relationship.

## Frontend continuity contract

- A `SavedUnifiedResponse` is displayable only for the exact applied filter/cursor request that
  produced it.
- `visitId` represents a navigation instance even when kind/cursor repeats; list generations only
  fence individual reads.
- Confirmed typed removals are tracked independently and applied idempotently to any current result.
- A stale mutation callback cannot own another visit's messages, reload, focus or loading state.
- Predecessor entries are account-scoped, kept for at most 24 hours and bounded to 48 per account.
- Logout/account changes clear removal/image state and isolate predecessor history.
- A direct cursor with no known predecessor never calls arbitrary browser history; it offers
  **Return to first page** for the same filter.

The Saved return context for target visits remains account-scoped and target-free. Existing
Item/Collection/Post return focus and safe heading fallback are preserved.

## Copy and evidence corrections

The neutral card now says **This content is currently unavailable / Материал сейчас недоступен**
and its action says **Remove from Saved / Убрать из сохранённого**. The page avoids repeating a
long explanation when all visible entries are unavailable. It still exposes no hidden target
title, owner, route, image or reason.

The historical R5B report is corrected rather than erased:

- its browser journey ran with Community ON, soft-deleted a Post, and removed the resulting neutral
  relationship; source Saved-Post requests returned `200` before and after;
- Community OFF evidence was PostgreSQL integration only: neutral DTO, guarded source `404`, shared
  quota `429`, successful aggregate Remove and sequential no-op retry;
- the backend count was `14` unit + `14` integration;
- browser and benchmark fixtures created no storage objects, which is fixture scope rather than an
  independently enumerated object-store inventory;
- the inherited 10k observations describe one synthetic author/viewer dataset without media and
  are not universal production guarantees.

## Verification summary

| Gate                       | Result                                                                  |
| -------------------------- | ----------------------------------------------------------------------- |
| red frontend baseline      | `10` tests: `6 passed`, `4 failed` on F1/F2/F3                          |
| red backend baseline       | deterministic PostgreSQL deadlock reproduced for F4                     |
| backend focused            | `29 passed`: `14` unit + `15` integration, including the new race test  |
| backend static             | Ruff check/format pass; strict mypy pass for `179` source files         |
| focused Angular            | `47 passed`, `7` files                                                  |
| full Angular               | `703 passed`, `95` files                                                |
| frontend static/i18n       | lint pass; changed files formatted; `3,710 EN / 3,710 RU`               |
| optimized localized builds | web/native pass; initial bundle `685.73 kB` (R5B delta `0`)             |
| real isolated browser      | `4 passed`; real PostgreSQL/FastAPI/optimized Angular and actual APIs   |
| schema                     | sole/current `20261030_0069`; `alembic check` reports no new operations |

The aggregate SQL/enrichment shape is unchanged, so the bounded R5B 10k campaign is inherited and
not rerun. Native is build evidence only, not device testing. Unchanged R1–R4 and production gates
were not replayed.

## Visual evidence and limitations

Three new inspected originals cover the changed surfaces:

- RU/Dark/320: concise neutral Post and **Убрать из сохранённого**;
- EN/Light/1440: Posts read failure with no All rows/count/cursor;
- EN/Light/768: actual page two after target return, count `26`, and restored keyboard focus.

No horizontal page overflow was observed. Large inherited no-image placeholders/card height and
tablet/header whitespace remain R6 work; R5B.1 does not disguise them with a broad redesign.
Existing build warnings and hard budgets remain unchanged.

## Stop

R5B.1 is a local correction candidate pending independent acceptance. OPS-01 remains active. No
production access, PR, main merge, migration, deployment or later R5/R6/R7/R8 package occurred.
