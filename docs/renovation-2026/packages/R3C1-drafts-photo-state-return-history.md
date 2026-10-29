# R3C.1 Drafts, Photo State and Return History

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3c` at
`d4c5db06628e32cf0ded42799efc15531296b400`

**Tested application code:** `04241a42b848666d4e789d584639d5f7e8edc7fd`

**Final browser harness:** `cd9b15bdde4df024b915534c02137a116bb6eace`

**Package branch:** `codex/renovation-r3c1`

**Alembic:** unchanged sole/current head `20261029_0067`; no migration and no drift

## Boundary and disposition

The original R3C package remains historical evidence of the route/edit/photo workspace. Independent
review found four bounded continuity defects and one test gap, so R3C is not independently accepted
solely on its earlier result. R3C.1 corrects only those findings. It does not add Navigator fields,
change photo privacy or storage contracts, redesign the workspace, change schema, start R3D or touch
production.

## Finding → correction → regression

| Finding                                                                                                                                           | Correction                                                                                                                                                                                                                                                                         | Regression evidence                                                                                                                                                                                                        |
| ------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Catalogue link/unlink, holding-role, lifecycle and reload responses replaced unsaved overview fields; an older save could erase newer input.      | Authoritative responses are adopted without replacing a dirty overview draft. Section saves carry a draft version and update only the matching saved baseline; a late response cannot overwrite newer edits.                                                                       | Item component regressions cover link/unlink, holding role, archive/unarchive/restore/reload and a deferred save response. The real server path changes the name, unlinks the Catalogue record and retains the draft.      |
| Local item/Collection reads and photo operations could complete after A → B, revoke B URLs, replace B rows or publish A feedback/finalizers in B. | Item and Collection identity/generation are captured before every async read or operation. Applicability is checked before state, URL, error, focus, loading or finalizer effects; obsolete created URLs are released without revoking current-view URLs.                          | Deferred IndexedDB mutation/read regressions cover success, rejection, overlapping busy state, destroyed views and Collection A/B loads.                                                                                   |
| A stale `section` query could override the list actually left, and reusing one return key made older browser-history entries mutable.             | A valid saved return context wins over its stale originating query. Each restored list visit receives a fresh UUID snapshot; the restored payload is copied immediately so Forward works before another click. Storage remains account-scoped, 24-hour and bounded to 32 contexts. | Router/component tests exercise stale `section`, search A → item A → search B → item B, Back/Forward, list requests and rendered identity. The real browser traverses both item/list histories and asserts actual content. |
| Successful DELETE followed by a failed media-list GET left the deleted card, selection and viewer state actionable.                               | Confirmed deletion immediately removes the exact media ID, its selection, viewer/grant and failure state. Other photos and drafts remain. A failed refresh stays visible with Retry and cannot restore the deleted row.                                                            | Component regression plus a real DELETE followed by controlled `503`: deleted card absent, remaining card present, error/Retry visible, then a real successful retry.                                                      |
| Portable ZIP coverage made the primary photo first in the stored order and did not prove independent semantics.                                   | No format change. A service round-trip keeps order `[A, B, C]` while primary remains `C`, including original bytes.                                                                                                                                                                | Focused `LocalCollectionService` regression; the existing real IndexedDB/offline journey remains a broader storage check.                                                                                                  |

## State and storage contract

- Completed writes remain bound to the item on which they were authorized; only stale view effects
  are fenced.
- Draft preservation is field/section scoped. It does not invent a cross-endpoint Save-all
  transaction or roll back completed photo/lifecycle commands.
- Object URLs are owned by the load episode that created them. Superseded reads release only their
  own URLs; current B URLs remain valid through late A completion.
- Return payloads continue to exclude DTOs, signed URLs, credentials and drafts. Expired or missing
  keys use the established safe list fallback.
- A confirmed deletion is stronger than a failed later list read. Retry can restore only records
  that still exist in the authoritative response.
- Portable ZIP remains `1.3`; server schema and local IndexedDB version are unchanged.

## Changed files by responsibility

- server physical-item draft/media state: `frontend/src/app/collections/item-page.ts` and its spec;
- Collection read/return behavior: `frontend/src/app/collections/collections-page.ts`,
  `frontend/src/app/core/collection-return-context.service.ts` and their specs;
- device-local async state: `frontend/src/app/local-collections/local-collections-page.ts` and its
  spec;
- portable primary/order test: `frontend/src/app/core/local-collection.service.spec.ts`;
- real acceptance: `frontend/e2e/r3c-physical-item-continuity-real-api.spec.ts`.

No backend application, worker, migration, DTO, public route, stylesheet or localization file
changed.

## Acceptance summary

- raw required-candidate baseline: `7` new failures with `117` pre-existing focused tests passing;
- focused Angular after final code: `5` files / `136` tests pass;
- full Angular after final application code: `94` files / `632` tests pass;
- real server browser: `1/1` using synthetic PostgreSQL, Garage, worker, FastAPI and actual private
  upload/delete bytes, with controlled failure only for the GET immediately after successful DELETE;
- real local browser: `1/1` using IndexedDB, three original PNGs and an RU offline localized reload;
- Angular lint and changed-E2E Prettier pass. No strings changed; RU/EN parity is inherited unchanged
  at `3,609 / 3,609` from accepted R3C source;
- optimized localized web and native builds pass. Initial bundle is `676.60 kB`, up `1.72 kB` from
  R3C's `674.88 kB`; item lazy is `226.56 kB`, Collection lazy is `89.62 kB`. Existing warning
  categories remain and no hard budget fails;
- Alembic `heads`, `current` and `check` report sole `20261029_0067` and no new operations.

Backend/privacy behavior is unchanged and inherited from R3B.1
`9006e012b081c96d9da3ff196ace07b2788a3ecb`, R3B.2
`68723561ca602e8200be023a09e74dbf7314e979` and the accepted cumulative R3B checkpoint
`57fda5ac552df68854d4a9d5d69e7469307451e4`.

## Evidence and stop

Ignored evidence root: `artifacts/renovation-2026/R3C1-20261030-01/`.

The one new original capture records the materially changed deletion/recovery state at 320 px;
R3C's eight already inspected originals are inherited because layout and copy did not change.
Fixture cleanup removed the two synthetic private-media rows and completed all `16/16` exact object
deletions. The temporary stack is stopped and its final Compose listing is empty.

Stop after the documentation commit and normal package-branch push. No PR, main merge, deployment,
production migration, real-data mutation, release candidate or automatic R3D is part of R3C.1.
