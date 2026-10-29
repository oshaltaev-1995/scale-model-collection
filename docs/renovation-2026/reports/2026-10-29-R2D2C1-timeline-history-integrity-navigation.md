# R2D.2C.1 Timeline History Integrity & Navigation — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local corrective package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2c1` from
`cacceb74a582a4196ee742819cd599ffced242fa`

**Backend integrity commit:** `11c1c2efc91678c6ff7495ce696097893f082bef`

**Tested code commit:** `68148f92e0d766b915ec6694c51fdf527da67b9f`

**Documentation closeout:** recorded by the final Git/evidence handoff

## 1. Independent finding and bounded outcome

The original R2D.2C report remains historical evidence. Its tests passed, but independent
acceptance correctly found that the fixture had manually represented a merge rather than executing
the real merge path, and its same-route browser assertion checked link presence/URL rather than the
new workspace identity. It also found mutable review-state history, an advertised-but-unfetchable
post-merge preview and a captured Sources screen still in loading state.

R2D.2C.1 closes those findings against actual behavior. The final fixture executes the real merge,
the backend projects event-time identity instead of current attachment, the frontend reacts to
route identity and fences old requests, and the browser clicks reciprocal links with Back/Forward
while checking both URL and displayed record/history.

No merge mutation, public Catalogue projection, publication policy, role, event store or production
state was changed.

## 2. Finding → correction → regression evidence

| Finding | Authoritative evidence | Correction | Regression |
| --- | --- | --- | --- |
| D history disappeared/appeared under S after real rewiring | original item columns, first-seen SourceRecord, immutable item-scoped rows | event-specific attribution; current attachment is only current context | real `D -> S`, then `S -> T`; stable IDs/times; no duplicate event IDs |
| approval at T1 became later mutable state | exact moderation audits | immutable approval/rejection/hide/unhide/withdraw rows; narrow legacy fallback | real approve → hide → unhide and rejection handlers; truthful actor/outcome |
| D advertised a preview rejected by proxy | historical item/media evidence | one shared bounded predicate for enrichment and proxy | available advertised URL fetches for Owner/Reviewer; unrelated `404`; Guest `401`; Ordinary `403` |
| RouterLink changed URL but retained S | route snapshot was read only once | route param/query subscription, state reset and generation fences | S → D → S → Back → Forward; every step asserts URL and heading/history |
| late old response could overwrite new item | uncancelled/finalizing Observable and poll callbacks | item/generation fence on reads, errors, finalizers, polls and mutation UI callbacks | delayed-old-response Angular regression |
| exponent cursor crashed | `int(1e1000)` | strict JSON types, allowlisted rank and bounded context | `1e1000`, oversized/unrecognized rank, wrong item/filter → `422`; tie traversal exact |
| Owner shown as Quick/batch executor | only parent authorization was recorded | `authorized_by` relationship and ordinary localized result | success/blocked/skipped/stale/failed copy assertions |
| Logos fallback text clipped | 320 px evidence | natural-height no-logo explanation with Add logo | RU dark 320 and EN light 1440 screenshots; no overflow |

## 3. Backend history integrity

### 3.1 Event identity through merge

- Source records remain correlated by their own target.
- A source link uses its persisted first-seen SourceRecord target. It is not attributed through its
  mutable current `catalogue_item_id`.
- A fact uses `original_catalogue_item_id`.
- Submission uses `original_target_catalogue_item_id`.
- Selection, suitability, item/cohort publication, Quick Publish and batch rows use their own
  immutable `catalogue_item_id` and retain source IDs/timestamps.
- The merge row is emitted once for D and once for S, with explicit original/survivor context.

The PostgreSQL integration creates D with media, derivative, provenance, selection, suitability,
item/cohort publication, Quick Publish and batch evidence. It records IDs/times, invokes the real
`execute_catalogue_merge(D, S)`, performs post-merge moderation, then invokes a supported
`execute_catalogue_merge(S, T)`. D, S and T histories keep their provable events without requiring S
to remain live.

### 3.2 Moderation

Approval, rejection, hide, unhide and withdraw audit actions are allowlisted. Current handlers
record the exact Catalogue item in audit metadata. The projection uses audit ID, `created_at` and
`actor_user_id`; hide/unhide no longer moves approval time or substitutes its actor/outcome.

The legacy media-row fallback is emitted only with `reviewed_at`, a final approved/rejected row
state, no recorded moderation audit, and a still-provable original relationship. It is explicitly
labelled as current-state evidence and cannot manufacture intermediate actions.

### 3.3 Bounded reads and cursors

SQL still performs family filtering, keyset comparison, descending
`(occurred_at, source_rank, event_id)` ordering and page limit before enrichment. Existing query
count coverage remains bounded with unrelated rows. Preview enrichment operates only on page media
IDs; there is no whole-history Python scan or recursive merge traversal.

Cursor parsing accepts only version integer `1`, exact item string, exact canonical family list,
timezone-aware timestamp string, a JSON integer in the finite allowlisted source-rank set, and a
non-empty event ID of at most 200 characters. Exponent floats and oversized/unrecognized integers
return the existing `CATALOGUE_TIMELINE_CURSOR_INVALID` `422`.

## 4. Historical preview authorization and privacy

The projection and proxy now share a recorded item/media relationship over current/original media
identity or immutable selection, suitability, item/cohort publication, Quick Publish, batch result
or exact item-tagged media audit. This permits a provable D/media preview after D's media moves to S
and after S later moves to T, without accepting an unrelated UUID pair.

The final real-stack run loaded actual synthetic WebP thumbnail/detail/gallery/original fixture
objects and asserted `naturalWidth > 0` before healthy screenshots. A separate missing thumbnail
produced an unavailable preview. The frontend image-error handler turns a later storage failure into
a local fallback with no broken image/retry loop.

Timeline DTOs and screenshots were checked for the private sentinel. They expose no storage key,
signed URL, original, rights evidence, worker payload, token, grant, private CollectionItem image or
financial field. The proxy retains Owner/Reviewer authorization, `private, no-store`, `nosniff` and
allowlisted thumbnail content types.

## 5. Route and presentation result

`CatalogueItemWorkspacePage` now observes `paramMap` plus the relevant `history`, `candidate` and
safe `return` query state. Item changes reset all item-specific live/tombstone, candidate, form,
notice/error, confirmation and public-image state. Every asynchronous UI effect is fenced by both
item ID and generation. Browser navigation does not revoke or cancel a durable server operation
that was already authorized.

Same-item history/candidate query changes remain non-destructive. Existing create/edit/Quick
Publish behavior passed the full frontend suite. The merged duplicate remains read-only, Reviewer
has no mutation controls, and reciprocal merge links preserve return context.

Quick/suitability/batch results are now readable without technical disclosure. Automation child
rows say **Authorized by** rather than claiming Owner execution. No worker/System actor is invented.

The Logos text fallback no longer reserves a blank image frame. The explanation and Add logo action
use a natural-height normal-width layout; active-logo preview, rights, confirmation, recovery and
all target kinds are unchanged.

## 6. Verification results

| Command / gate | Exit / result |
| --- | --- |
| `uv run ruff format --check .` | `0`; 453 files formatted |
| `uv run ruff check .` | `0`; no findings |
| `uv run mypy` | `0`; 173 source files |
| affected PostgreSQL timeline/merge/publication/media modules | `0`; 50/50 in 42.80 s |
| focused Workspace/Timeline/Logos Angular | `0`; 50/50 |
| complete `npm test` after final test-code change | `0`; 92 files / 555 tests |
| `npm run lint` | `0` |
| focused changed-file Prettier | `0` |
| `npm run i18n:check` | `0`; 3,454 EN / 3,454 RU |
| exact `npm run build` | `0`; optimized localized web |
| exact `npm run build:native` | `0`; optimized localized native output |
| `make r2d2c1-real-e2e` | `0`; 2/2 in 7.4 s; verify and cleanup `PASS` |
| Alembic upgrade / heads / check | `0`; sole `20261029_0066`; no drift |

The real browser gate uses PostgreSQL, Garage, the real FastAPI app, worker, optimized Angular and
Playwright. It performs one actual synthetic merge, post-merge moderation, protected byte fetches,
role denials, reciprocal Angular navigation and Back/Forward. It does not mock successful timeline
responses and does not substitute `page.goto` for link acceptance.

The final build remains at 668.20 kB initial against the inherited 500 kB warning. The Logos
component is 7.98 kB and item workspace 8.00 kB against the unchanged 4 kB warning / 8 kB error
budgets. Both builds exit `0`; optimization and budgets were not changed.

## 7. Visual evidence

All ten final original viewport captures were inspected. The Sources capture is taken only after
`Source record applied` is visible and `Loading history…` is absent. Healthy preview images are
complete with positive natural width before capture; unavailable preview is separate.

| Capture | Coverage | SHA-256 |
| --- | --- | --- |
| `01-survivor-moderation-en-light-1440.png` | survivor, merge link, hide/unhide | `408677b0d0faae99d9f525c6718de3cb9fcde85218a8fc0280817462f2b99620` |
| `02-original-sources-en-dark-768.png` | loaded Sources, no loading state | `5164b61568ec17e394a9c5825d546db0d5703a34d53980a63a79563f43511fe6` |
| `03-original-previews-en-light-1440.png` | healthy post-merge previews | `54b5a86a813c13a051f38209492802758a788fbecbb9e2863bde85d58cc13ab5` |
| `04-original-preview-unavailable-en-light-390.png` | explicit local unavailable fallback | `37177d73338d3936c406b44e4b227879ccae74278b59831d2c9c6958ef8958fd` |
| `05-automation-outcomes-en-dark-768.png` | authorization plus success/blocked outcomes | `ea9867e35a2141f446c163a7120850fbe4383a2b23ef6b75e241046829d9ab6f` |
| `06-moderation-sequence-ru-dark-320.png` | RU hide/unhide mobile sequence | `384bef61df0bf62757c14c8d68c176ac96ec4f2624c90eaa628a66d99e70e983` |
| `07-original-automation-ru-dark-390.png` | RU original identity and authorization | `4f3db0c3c7228402c9011f41ad729462d81e693a200c2b2202ccd4e766d1bff7` |
| `08-logos-empty-en-light-1440.png` | corrected desktop no-logo state | `46f58f3446e5977356dd40a6cac490a0ea615f189662faa38f2a38b3c496be82` |
| `09-logos-empty-ru-dark-320.png` | corrected RU 320 no-logo state | `f55545cc4850b7fc118db4c8a0133d264d62d6d7320b00d1ea1a0cb1c76c478c` |
| `10-reviewer-original-history-en-dark-768.png` | Reviewer read-only original history | `064e6cdc7b15dd3826892b6284cdf2d165b0ef2ad461c748e0924909ced5daab` |

The supplemental contact sheet hash is
`ab2572a02623692b2ba4494a6e25c57ba5f69cde405cb6fe804731e60ab2d74b`.

## 8. Honest legacy limitations

1. A legacy source link without a resolvable first-seen SourceRecord does not prove its event-time
   item after reassignment. The projection does not guess.
2. A legacy media audit without item metadata is safe only while current and original attachment
   agree. Once moved, its historical item identity is unknown and it is suppressed.
3. A row-only media review proves a final current approved/rejected state at `reviewed_at`, not a
   missing sequence of moderation actions.
4. Coverage remains limited to evidence persisted by existing domain/audit rows. No speculative
   backfill or new event store was introduced.

Overall Timeline/Logos proportions, repeated large mobile family chips and broader administration
spacing remain R6 visual-polish observations; this corrective package does not turn them into a
general redesign.

## 9. Evidence, cleanup and stop

Ignored evidence root:
`artifacts/renovation-2026/R2D2C1-20261029-01/`. The sanitized ZIP contains commands and raw logs,
Playwright JSON, tested/final Git metadata, source map, before/after assertions, navigation
evidence, original screenshots and SHA-256 manifest. The final trap verified the synthetic merge
fixture and then reported exact fixture rows and object removed.

Production application, schema, storage and data are unchanged and `NOT TESTED`. No production
access, production migration, real Catalogue/Logo mutation, PR, `main` merge, deployment, release
candidate, R2D.2D, R3, factory integration, R6 redesign or R8 gate occurred. Stop after R2D.2C.1.
