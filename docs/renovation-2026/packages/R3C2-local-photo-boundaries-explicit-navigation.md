# R3C.2 Local Photo Boundaries & Explicit Collection Navigation

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required base:** `codex/renovation-r3c1` at
`f8f16c077123b2e21de1d330a613fdbea007d8ec`

**Tested application code:** `41da37393245fd4a0e1b630b33fd64f98771243c`

**Final browser harness:** `c701064dfbb136074e61ccdc0675830879a5784d`

**Package branch:** `codex/renovation-r3c2`

**Alembic:** unchanged sole/current head `20261029_0067`; no migration and no drift

## Boundary and independent disposition

Independent review accepted the original four R3C finding groups closed by R3C.1, its Portable
v1.3 proof and its local evidence. It nevertheless assigned cumulative R3C.1 `NEEDS FIX` after
reproducing two directly related boundary defects. R3C.2 corrects only those two cases. It does not
reopen accepted draft/delete/history corrections, change local or server storage, add Navigator
queries, change lifecycle policy, start R3D or touch production.

## Finding → correction → regression

| Finding                                                                                                                                                            | Correction                                                                                                                                                                                                                                                                                                                                                                                                  | Regression evidence                                                                                                                                                                                                                                                                                                                                                                             |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Switching local editor A → B left A's photos and viewer visible until B's `listPhotos()` succeeded; rejection left A indefinitely and escaped the editor lifetime. | An actual item-identity transition now closes the viewer, clears the abandoned gallery, releases only its object URLs and starts a B-scoped loading episode. Current B failure resolves into an accessible error/Retry surface; obsolete failure is ignored and Retry targets only the displayed item. Same-item refresh remains separate and may retain its known gallery until authoritative replacement. | Required-base red tests prove A remained and B rejection escaped. Final deferred component tests prove pending, success, failure, Retry, late A completion/rejection, busy/finalizer and destruction boundaries. The real IndexedDB browser path switches between two items and proves each editor shows only its own bytes.                                                                    |
| The Collection-name link combined an explicit current destination with the old list-return snapshot; the saved origin won after a real holding-role change.        | The explicit Collection-name link now carries only the current `collectionId` and section derived from authoritative item state. The top Back/Return action alone carries the bounded return key and continues to restore the captured source list.                                                                                                                                                         | An actual Router/component test clicks the real link after `collection → duplicate`, asserts the effective request/rendered section, then uses the ordinary return action to restore the old search/section. The real API/browser journey performs the same role change and later restores the item to Collection. Existing stale-query and immutable-history tests remain in the focused gate. |

## Preserved contracts

- R3C.1 pre-clear applicability checks remain: a late A operation cannot clear, revoke or publish
  feedback into B.
- Confirmed deletion, section drafts, late-save fencing, immutable return snapshots and Collection
  read fencing are unchanged.
- Local photo writes retain their exact original item target. Only display/viewer state crosses the
  new identity boundary.
- IndexedDB schema and Portable ZIP remain unchanged at v1.3. Primary/order/original-byte semantics
  are not rewritten.
- Explicit navigation and return-to-origin are intentionally different commands. Direct entry and
  invalid/expired return-key fallback retain their existing behavior.
- Backend DTOs, privacy, public projections, Catalogue fallback and collector attribution rules are
  unchanged and inherited.

## Changed files by responsibility

- local editor boundary and scoped loading/error/Retry:
  `frontend/src/app/local-collections/local-collections-page.ts`, its template and component spec;
- explicit Collection destination and Router integration:
  `frontend/src/app/collections/item-page.html` and `item-page.spec.ts`;
- real acceptance extensions:
  `frontend/e2e/r3c-physical-item-continuity-real-api.spec.ts` and
  `frontend/e2e/r3c-local-photo-continuity.spec.ts`.

No backend, migration, public DTO, IndexedDB schema, localization or stylesheet file changed.

## Acceptance summary

- required-base red proof: `3 failed / 96 passed` across the two affected component files;
- focused final Angular: `5` files / `139` tests pass;
- full final Angular: `94` files / `635` tests pass;
- real server browser: `1/1`, including a real holding-role transition, explicit current-section
  link, ordinary origin restore, Back/Forward and the inherited private-photo recovery flow;
- real local browser: `1/1`, using two actual IndexedDB items with different PNG bytes, then the
  inherited reload and RU offline PWA flow; no API mutations;
- lint and changed-file Prettier pass. No strings changed, so accepted RU/EN parity is inherited
  unchanged at `3,609 / 3,609`;
- optimized localized web/native builds pass. Initial bundle is `678.28 kB`, up `1.68 kB` from
  R3C.1's `676.60 kB`; existing warnings remain and no hard budget fails;
- Alembic `heads`, `current` and `check` report sole `20261029_0067` and no new operations.

## Evidence and stop

Ignored evidence root: `artifacts/renovation-2026/R3C2-20261030-01/`.

The single new original `10-local-item-boundary-en-dark-320.png` was inspected at original
resolution. It shows the second item's single synthetic photo while both item cards retain their
distinct thumbnails; the browser assertion reports no horizontal overflow. SHA-256:
`2f907dd4f13fee1a95317ae7239e2d899a691e76126520c150787ff204f19d72`.

Fixture verification retained both synthetic reference items, reported no active/failed private
media on those references and retained both Catalogue publications. Exact cleanup then removed the
two private-media rows created by the separate browser item and completed all `16/16` targeted
object deletions. The temporary stack is stopped and its final Compose listing is empty.

Stop after the documentation commit and normal package-branch push. No PR, main merge, deployment,
production migration, real-data mutation, release candidate or automatic R3D is part of R3C.2.
