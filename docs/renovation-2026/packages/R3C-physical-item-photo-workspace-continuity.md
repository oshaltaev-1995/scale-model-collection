# R3C Physical-item and Photo Workspace Continuity

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3b3` at
`57fda5ac552df68854d4a9d5d69e7469307451e4`

**Tested application code:** `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`

**Final browser harness:** `b3f52b011f31bb56f5c471afdce700077698d709`

**Package branch:** `codex/renovation-r3c`

**Alembic:** unchanged sole head `20261029_0067`; no migration and no drift

## Boundary and accepted starting point

Independent acceptance closed cumulative R3B at
`57fda5ac552df68854d4a9d5d69e7469307451e4`. The intermediate R3B.1–R3B.3 reports remain
historical evidence; this package records their accepted checkpoint without rewriting them.

R3C changes the existing physical-item, Collection-list and device-local workspaces only. It does
not add a second Collection model, synchronize local and server data, change public personal-media
policy, introduce a media pipeline, decide R3D issue/price semantics, alter lifecycle policy or
start R3D/R4/R6.

## Reconciliation: existing → corrected

| Area                | Existing behavior retained                                                                                             | R3C correction                                                                                                                                                           |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Physical item       | Existing overview, acquisition, packaging, Tags, characteristics, history, valuation, sharing and lifecycle operations | Route identity now follows `:itemId`; all reads, polls, writes, errors and finalizers are fenced to the item/load episode that created them.                             |
| Editing             | Existing specialist endpoints and independent saves                                                                    | Explicit edit focus, field/section baselines, draft-preserving validation errors, exact section success, Cancel restoration and an accessible dirty Stay/Leave guard.    |
| Return to list      | Existing Collection list, filters, sort, paging, table/gallery and Quick Add                                           | A bounded account-scoped session return key restores the useful list state, page, scroll and physical-item focus across explicit return, refresh and Back/Forward.       |
| Server photos       | Existing private upload/finalize/worker/grant pipeline, ten-photo limit and PhotoViewer                                | Primary, gallery order and deletion remain distinct keyboard actions; current draft state survives photo commands; focus remains stable after a row changes.             |
| Device-local photos | Existing `sortOrder` and `isPrimary` fields and original bytes                                                         | Atomic item-scoped primary/reorder/delete operations, deterministic legacy normalization, safe async/object-URL fencing and v1.3 Portable ZIP primary/order restoration. |

## Route and asynchronous identity contract

- `ItemPage` consumes parameter and relevant query changes rather than one initialization snapshot.
- Every load episode owns its subscriptions, generation token, polling timers and item-specific
  view state. A late A success, error or finalizer cannot populate or clear B after A → B.
- In-flight writes keep the exact item/media identifiers captured at authorization. Navigation may
  detach the UI observer but never retarget or cancel the durable server command.
- Item switch resets stale live/tombstone, editor, gallery selection and feedback state. Existing
  image recovery remains bounded to its logical source episode.
- The direct URL remains valid without a return key and uses the existing default Collection
  fallback.

## Editing and dirty-state contract

- Editable persisted fields are compared with section-specific authoritative baselines. Signed
  URLs, expiry, processing counts, gallery choice and disclosure state are not drafts.
- Overview, acquisition, packaging, Tags and characteristics keep separate persistence boundaries.
  Saving one refreshes only its own baseline; other unsaved sections remain guarded.
- Entering edit focuses the first useful overview field. Client validation and server validation
  preserve the draft and focus the relevant input. Cancel restores authoritative values and focus.
- Internal navigation uses the existing accessible dialog pattern. **Stay** keeps the item and
  draft; **Leave** discards unsaved fields only and does not undo completed photo commands.
- `beforeunload` is registered only while a real draft is dirty. Browser-supplied wording remains a
  platform limitation.

## Bounded return-context contract

The return service stores no item DTO, image URL, token, credential, private draft or arbitrary
destination. Its UUID key is valid for 24 hours in `sessionStorage` and the payload is strictly
bounded to:

- account ID, Collection ID and one of the existing Collection sections;
- applied search, existing filters/Tags, sort, page with fixed page size `24`, and table/gallery;
- originating item ID, bounded scroll position and focus target.

Malformed, expired, cross-account or unknown keys fail to the normal Collection default. Restore
waits for the requested page; an invalid old page clamps to a valid page, and a removed/filtered
item focuses a stable heading instead of inventing a stale card. `NavigationScrollService` remains
the sole scroll-restoration utility.

This is not R3D's complete URL query contract and does not add its new Navigator fields.

## Photo contracts

### Server workspace

- Existing owner-scoped API authorization, upload validation, quarantine, derivatives and grants
  are unchanged.
- Primary selection and gallery position are independent actions. Arrow controls are keyboard
  accessible; drag is not required.
- Deleting the primary promotes the authoritative remaining ready photo. Deleting the last ready
  private photo restores only an eligible Catalogue fallback; the fallback never appears in the
  private manager and has no private mutation controls.
- Upload/polling/errors retain R3B.1–R3B.3 exact-attempt and bounded-recovery behavior. A photo
  command does not reset unrelated text drafts.

### Device-local workspace

- `setPrimaryPhoto`, `reorderPhotos` and deletion validate the exact local item and complete
  membership before one IndexedDB metadata transaction.
- Primary selection does not silently reorder; reorder does not silently change primary.
- Missing or duplicate legacy primary/order metadata is read through deterministic normalized
  order without deleting bytes. Deleting a primary promotes the first deterministic remainder.
- Item/Collection generations fence late IndexedDB reads. Obsolete blob URLs are revoked; missing
  bytes remain a visible local error and never trigger an online Catalogue lookup.
- Portable ZIP stays version `1.3`; import now restores its existing `sort_order` and `is_primary`
  fields, preserving original files and unrelated records.

## Changed files by responsibility

- local persistence/UI: `core/local-collection.service*` and
  `local-collections/local-collections-page*`;
- route/edit/photo workspace: `collections/item-page*` and `app.routes.ts`;
- Collection return: `collections/collections-page*`,
  `core/collection-return-context.service*` and `core/navigation-scroll.service*`;
- localized copy: `messages.xlf` and `messages.ru.xlf`;
- real acceptance: `e2e/r3c-physical-item-continuity-real-api.spec.ts` and
  `e2e/r3c-local-photo-continuity.spec.ts`.

No backend application, worker, schema, migration, Catalogue or public DTO file changed.

## Acceptance summary

- focused Angular: `6` files / `138` tests;
- full Angular: `94` files / `621` tests;
- real server E2E: `1/1` with Ordinary owner, PostgreSQL, Garage, worker, FastAPI and actual upload
  bytes; return context, dirty Stay/save, Quick Add, two-photo processing, primary/order,
  delete-primary promotion and delete-last were exercised;
- local E2E: `1/1` with real IndexedDB, three photos, reload, RU offline PWA reload and zero API
  mutations;
- affected backend boundary: `3/3` PostgreSQL/S3 integration tests; application backend otherwise
  inherited from R3B.1 `9006e012b081c96d9da3ff196ace07b2788a3ecb` and R3B.2
  `68723561ca602e8200be023a09e74dbf7314e979`;
- Angular lint, changed-file Prettier and RU/EN parity (`3,609 / 3,609`) pass;
- optimized localized web and native builds pass. Initial bundle is `674.88 kB` against the
  inherited `500 kB` warning / `1 MB` error budget; existing stylesheet warnings remain, with no
  hard budget failure;
- Alembic current/head is `20261029_0067`; `alembic check` reports no new operations.

All eight original screenshots were inspected at original size. WebKit was not rerun because R3C
did not change the shared PhotoViewer implementation. The native result is an optimized build, not
a physical-device or iPhone test.

## Evidence and stop

Ignored evidence root:
`artifacts/renovation-2026/R3C-20261030-01/`.

It contains raw focused/full/static/build/browser logs, Playwright JSON, eight original PNGs and
their SHA-256 manifest, exact fixture verification/cleanup and stopped-stack evidence. Cleanup
completed every exact target (`16/16` object delete calls) and removed the two synthetic private
media rows without broad bucket deletion.

Stop after the documentation commit and normal branch push. No PR, main merge, production
migration, deployment, release candidate, real-data mutation or automatic R3D is part of R3C.
