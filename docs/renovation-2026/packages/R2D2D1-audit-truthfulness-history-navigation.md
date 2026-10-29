# R2D.2D.1 Truthful Media Audit, Complete History & Reliable Navigation

**Date:** 2026-10-29

**Status:** `PASS` at repository/package level; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2d` at
`463aa2c8e926a6fbc675fdfd7781afb649211462`

**Package branch:** `codex/renovation-r2d2d1`

**Tested application:** `860fef1ff18d5be1fe4d1a3e056ed02e8bd4109e`

**Alembic:** unchanged sole head `20261029_0067`

## Correction boundary

Independent review did not accept R2D.2D as a complete package. R2D.2D.1 corrects the confirmed
read-projection, history identity, navigation and local layout defects without replacing the
existing `/catalogue/media-review` workspace or changing any mutation path.

The package adds no event store, queue table, backfill, public DTO, publication command, Reviewer
permission, factory operation or schema change. Models / Images / Needs attention / History remain
one workspace. The R2C Models/no-image/selective-batch workflow and every R2D.2C historical-identity
qualification remain intact.

## Finding → correction → regression map

| Independent finding                                                                                              | Corrected behavior                                                                                                                                                                                                                 | Regression evidence                                                                                     |
| ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| SQL publication filtering, public enrichment and DTO mapping disagreed                                           | SQL now recreates the established item-facts, media-review and derivative-manifest fingerprints and validates exact item/cohort publication, selection, decision, checksum, parent scope and derivative evidence before pagination | fact mutation, checksum mutation and cohort-A → item-B tests; unfiltered/current/stale/attention parity |
| Rows could be selected with a weaker predicate and dropped after `LIMIT`                                         | every candidate/publication/attention predicate is applied before deterministic order and `LIMIT + 1`; response mapping no longer silently removes mismatches                                                                      | static multi-page traversal and fixed-query 10,000-row measurements                                     |
| an approved alternative could falsely mean missing selection; a rejected alternative could falsely break valid A | `missing_active_selection` is item-aware while still displayed candidate-specifically; `rejected_replacement` respects a valid exact public fallback                                                                               | valid public A + approved/rejected B positive and negative assertions                                   |
| batch parent/old attempt state leaked onto an exact member                                                       | the latest exact media member by `(created_at, id)` controls current DTO and attention; earlier attempts remain immutable History rows                                                                                             | running sibling, recovered failed attempt and history-retention assertions                              |
| cohort member events shared one event identity and disappeared across cursors                                    | published/revoked event IDs now include immutable publication, member item and action identity                                                                                                                                     | three-member cohort traversed completely at limits 1 and 2 with tied timestamps                         |
| History return focus used media identity instead of event identity                                               | DOM/return state uses typed `event:<event_id>` independently from the media UUID used to open the model                                                                                                                            | same-media distinct event IDs and real non-first cohort-event round trip                                |
| chips read mutable draft fields; incompatible filters survived view changes                                      | a reactive applied-filter snapshot drives request, chips and context; tabs atomically clear incompatible candidate/attention/history parameters                                                                                    | Apply/change/Clear/Back/Forward and real in-page tab transitions                                        |
| Previous delegated to arbitrary browser history                                                                  | URL state carries a filter-bound rolling path of up to 12 prior cursors; Previous is explicit, forward traversal never stops at the retention boundary, and a deep link without history exposes a truthful First page action       | Page 1 → 2 → item → return → Previous; 14 forward unit transitions; deep-link first-page fallback       |
| UTC conversion could overflow outside exception handling                                                         | cursor and query dates normalize inside narrow `OverflowError`/`ValueError` handling                                                                                                                                               | both year-1/year-9999 offset overflow examples return bounded `422`                                     |
| audit cards and unavailable previews consumed the initial viewport                                               | bounded thumbnails, compact desktop rows/mobile cards, visible 2×2 mobile tabs and progressive filters keep identity/state/action near the image                                                                                   | eight inspected 1440/768/390/320 RU/EN Light/Dark captures; no overflow                                 |
| Russian actions overlapped at 320 px                                                                             | the filter actions stack below 22 rem without changing larger layouts                                                                                                                                                              | final 320 px unavailable-preview capture and E2E no-overflow assertion                                  |

## Authoritative state contract

### Publication

`current` means the existing fail-closed public projector returns this exact media UUID and the SQL
predicate independently proves the same exact evidence:

- published, non-merged item and published parent manufacturer/series or valid presentation group;
- exact item or cohort publication association;
- current item facts and media-review fingerprints;
- exact selection, decision, bytes/checksum and allowed canonical media;
- current derivative manifest and thumbnail.

`stale` requires a recorded basis for this media whose current evidence no longer validates.
`historical` covers an earlier media whose old cohort/item basis has been superseded by a later item
checkpoint. `revoked` requires recorded revocation. `never` means no recorded basis was found. These
definitions are used consistently by SQL filtering, DTO state and `stale_publication` attention.

The accepted safe-replacement rule remains: A can stay public while B is staged. An approved or
rejected B is not allowed to relabel A or create a model-wide false warning.

### Suitability and attention

Current suitability requires the active selection and decision to agree with each other **and**
with the media row's current checksum/fingerprint. A decision for old bytes is `stale`.

Attention stays candidate-specific:

- `missing_active_selection` applies only to the newest approved candidate when the item has no
  active selection at all;
- `rejected_replacement` applies to a real replacement-required decision, or to the newest rejected
  candidate only when there is no valid current publication fallback;
- Quick Publish remains exact because the schema permits one durable intent per media UUID;
- batch current state uses only the latest exact media member; older terminal attempts remain in
  History.

### Global History

Cohort events retain their source publication UUID and exact member media/item identities. Their
projected IDs are now:

```text
cohort_publication:<publication UUID>:item:<item UUID>:published
cohort_publication:<publication UUID>:item:<item UUID>:revoked
```

This makes `(occurred_at, source_rank, event_id)` unique for each member without rewriting the
immutable domain rows. Merge `D → S → T`, C.2 legacy qualifications, authorizer/executor meaning and
unknown-evidence omission remain unchanged.

## Navigation and live-cursor contract

The API cursor is still an opaque, context-bound live keyset. The client additionally retains a
rolling, context-bound return path for at most 12 prior pages. Forward traversal is unlimited; the
retention limit only bounds URL history. Once the retained backward window is exhausted, the UI
offers **First page** rather than pretending that browser Back means previous results. A valid
later-page URL can reload without its old path; it remains on that page and exposes the same safe
First-page action. Malformed path metadata is discarded without weakening the server cursor.

Applied state is URL-driven. Draft filter edits do not change chips or requests until Apply.
Changing view/filter clears cursor/path/focus atomically. Candidate return identities are
`media:<UUID>`; History identities are `event:<event_id>`. Request generations fence late success,
error and finalizer callbacks.

## Performance and privacy

The final representative run retained the established fixed page-query profile at 10,000 synthetic
media rows:

| Projection                               | Queries | Local latency | Response bytes |
| ---------------------------------------- | ------: | ------------: | -------------: |
| Images, small control                    |      12 |    217.530 ms |         31,293 |
| Images, 10,000 rows                      |      12 |    104.968 ms |         31,293 |
| Needs attention, 10,000 rows             |      13 |    206.953 ms |         29,440 |
| History, 10,000 rows                     |       4 |     40.837 ms |         21,661 |
| manufacturer + approved                  |      12 |    104.826 ms |         29,125 |
| exact item + stale publication           |       2 |    142.075 ms |             66 |
| exact item + stale-publication attention |       3 |    139.857 ms |             69 |

The exact stale combined filters returned no row in this neutral performance fixture; behavioral
regressions separately prove their positive and negative membership. Plans and raw timings remain
in evidence. No list path performs per-row SQL, storage `HEAD`, original fetch or grant generation.

Owner and Reviewer retain protected read access; Reviewer remains read-only. Ordinary receives
`403`, Guest `401`, and an unrelated item/media preview pair returns `404`. DTO allowlists still
exclude private personal media, originals, storage keys, rights evidence, raw worker/audit payloads,
tokens and collector data. Audit browsing issued no mutation request.

## Verification summary

- red-phase evidence: 7/12 initial backend regressions and 5/31 focused frontend regressions failed
  before the corrections; the raw logs preserve both behavioral counterexamples and the fixture
  adjustments needed to construct valid processed media;
- final focused backend: 13/13;
- affected PostgreSQL media/Timeline/merge/publication/Quick/batch: 96/96;
- Ruff format/check and strict mypy: pass, 174 source files;
- focused Angular: 34/34; complete Angular: 93 files / 572 tests;
- Angular lint and changed-file Prettier: pass; RU/EN parity 3,579/3,579;
- optimized localized `npm run build` and `npm run build:native`: pass;
- real PostgreSQL + Garage + FastAPI + worker + Angular + Playwright: 3/3;
- final eight screenshots manually inspected; no horizontal overflow or unresolved loading state;
- Alembic sole/current head `20261029_0067`, no drift and no new migration.

The inherited initial bundle warning remains `668.20 kB` against `500 kB`. Audit panel CSS is
`6.71 kB`; parent media-review and item-workspace styles are at the existing `8.00 kB` hard boundary.
No budget or optimization setting changed.

## Limitations and stop

- cursors remain live, not snapshot-isolated; changing membership may require a refresh;
- the client retains at most 12 previous-page cursors and then offers a truthful first-page jump;
- legacy identity is shown only where recorded evidence proves it;
- no unbounded total count is calculated;
- production scale/data/storage were not accessed or tested.

R2D.2D.1 does not authorize production, real Catalogue/Logo mutation, PR/main merge, deployment,
release, R3, R6, R7 or another package. Stop after the normal branch push and independent handoff.
