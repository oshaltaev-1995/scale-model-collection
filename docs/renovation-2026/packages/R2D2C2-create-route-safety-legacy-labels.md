# R2D.2C.2 Create-route Safety & Truthful Legacy Timeline Labels

**Date:** 2026-10-29

**Status:** `PASS` for the authorized local corrective package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2c1` at
`6739b6da007345d1b191078dff12051f125e1751`

**Package branch:** `codex/renovation-r2d2c2`

## Scope and preserved contracts

This package closes two bounded independent-acceptance findings in the existing Catalogue item
workspace and protected Timeline. It does not add a new route, event store, migration, role,
publication rule or public DTO.

Preserved behavior includes:

- legitimate `new -> saved CatalogueItem ID` continuity, draft notice and image affordance;
- existing survivor/original merge links, Back/Forward and item-generation request fences;
- immutable moderation audit identity, historical preview authorization and `D -> S -> T` history;
- Owner mutation rights, Reviewer read-only access and Ordinary/Guest denial;
- protected Timeline DTO/proxy privacy and current publication guarantees.

R2D.2D, R3, factory work, R6 redesign and R8 are outside this package.

## Finding → correction → regression

| Finding | Correction | Regression evidence |
| --- | --- | --- |
| Existing/tombstone → `new` compared normalized empty item ID with an empty successful-create marker, skipped reset and retained the previous form | the marker is nullable and a successful-create transition requires a real non-empty exact ID | baseline unit failure reproduced the stale `Guided model`; actual Router tests cover existing → new, tombstone → new and new → saved ID |
| A retained record could make Save use update semantics on the create route | create-route reset clears `record`, form, candidate, history and item-specific state before Save | unit assertion requires `create()` once and no `update()`; real browser captures POST `/authoring/items` and no PATCH to A |
| Legacy row-state review evidence reached the projection payload but was discarded by response mappers | allowlisted `review_basis` is carried through parameters and technical details | PostgreSQL DTO assertion plus Angular rendering test |
| A row-only approved/rejected state looked like a recorded moderation action | visible localized qualification: “Legacy review state; no separate action record” | EN desktop/tablet and RU 320 dark screenshots; normal immutable audit has no qualification |
| Source-map wording implied unresolved first-seen source links might be omitted only after merge | the contract now says they are omitted from every history whenever event-time identity cannot be proven | source-map review and unchanged bounded SQL projection |

## Route contract

The successful-create transition marker is now `null` unless a create response supplied a real
saved ID. `applyRouteState()` preserves state only when that non-empty ID exactly matches the next
route. A normalized create route (`itemId = ''`) can never match it.

Any other identity transition invokes the existing full reset, increments the view generation and
fences earlier reads/errors/finalizers/polls. Same-item history/candidate query changes remain
non-destructive. Durable backend operations already accepted by the server are not cancelled.

The real browser sequence is:

1. Open existing A and record its authoritative fields plus lock version.
2. Navigate A → Catalogue records → `new`.
3. Use browser history `go(-2)` to A and `go(2)` directly back to `new`.
4. Assert an empty writable canonical-name field and no retained A state.
5. Create B through the UI.
6. Assert one POST, no PATCH to A, B has a distinct UUID, and A is byte-for-byte unchanged in the
   selected authoritative response fields.

The fixture verifies B before cleanup and removes B plus its synthetic audit rows exactly.

## Timeline evidence contract

`review_basis` is a closed discriminator:

- `legacy_current_state`: `CatalogueMedia.reviewed_at` plus current final approved/rejected state,
  with no separate allowlisted moderation event. It receives the visible qualification.
- `legacy_unmoved_audit`: an immutable allowlisted audit that lacks item metadata and is therefore
  usable only while current and original attachment still agree. It remains distinct in the DTO
  and technical disclosure, but is not relabelled as row-only state.
- `null`: ordinary current-handler immutable audit evidence; no legacy qualification.

The discriminator adds no policy or eligibility. It contains no review reason, raw metadata,
rights evidence, object key, private original, actor credential or operation payload.

## Honest historical limits

1. `legacy_current_state` proves only the stored final state at `reviewed_at`; it cannot prove
   missing intermediate transitions or a separate action.
2. A legacy audit without item metadata is suppressed after media moves because its event-time
   item identity is no longer provable. It is not attributed to the survivor.
3. A source link without a resolvable first-seen SourceRecord target is omitted generally, not only
   after merge.
4. No historical backfill or speculative event identity was introduced.

## Verification summary

- focused Workspace/Timeline Angular: 40/40;
- complete Angular: 92 files, 559/559;
- affected PostgreSQL Timeline/merge/publication/media: 50/50;
- real optimized browser gate: 3/3, plus a focused evidence recapture 1/1;
- Ruff format/check, mypy, Angular lint, focused Prettier and RU/EN parity: pass;
- exact optimized `npm run build` and `npm run build:native`: pass;
- Alembic: sole head `20261029_0066`, no drift, no migration;
- four original screenshots manually inspected; no horizontal overflow.

Inherited warnings remain visible and unchanged: initial bundle 668.20 kB, item workspace 8.00 kB,
Logos 7.98 kB, and Timeline 4.03 kB against the existing 4 kB warning / 8 kB component error
budgets. No budget or optimization setting changed.

Evidence is stored under ignored
`artifacts/renovation-2026/R2D2C2-20261029-01/` and is packaged in the sanitized evidence ZIP.

## Stop

Production, real Catalogue data and real media were not accessed or tested. No PR, `main` merge,
deployment, release candidate, production migration or later roadmap package occurred. Stop after
R2D.2C.2.
