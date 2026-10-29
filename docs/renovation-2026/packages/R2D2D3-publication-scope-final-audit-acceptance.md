# R2D.2D.3 Publication Scope Parity & Final Audit Acceptance

**Date:** 2026-10-29

**Status:** `PASS` at repository/package level; final independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2d2` at
`9d4dcc75763be2ba957f998514fff4369cdf2bb6`

**Package branch:** `codex/renovation-r2d2d3`

**Backend correction:** `c8db2f291e8347e4f4fb535ec51acf7a3c4781bc`

**Navigation acceptance:** `eaede0aa2956c87c366df6463e502dd30482c536`

**Final tested code:** `e8cd4ba441ec1d8ca18421fe5e89a6fcbfe33bd9`

**Inherited frontend application:** `53fc20001e8d7b1420c7066d48b53656b0987c0d`

**Alembic:** unchanged sole/current head `20261029_0067`; no drift

## Boundary

R2D.2D.3 closes the remaining independent findings in the protected global Catalogue media audit.
It changes only audit read predicates, the established Python-compatible SQL serializer, focused
tests, diagnostics and documentation. It does not change publication execution, authoring
permissions, public visibility policy, public DTOs, media mutations, roles or persisted history.

No schema change, migration, event store, queue, backfill, new route, visual redesign or factory
operation was added. The accepted D/D.1/D.2 projection, exact media identity, item-event precedence,
Reviewer read-only boundary and R2C Models/batch workflow remain intact.

## Finding -> correction -> regression map

| Independent finding                                                                                                                                   | Corrected behavior                                                                                                                                                                         | Real regression evidence                                                                                                                                                                   |
| ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| audit applied a linked-series publication guard to every source, although a manufacturer cohort intentionally covers the whole published manufacturer | shared item/manufacturer/merge eligibility remains global; independent item, manufacturer cohort, series cohort and presentation-group cohort now apply their own established parent rules | real upload/approval/selection/suitability, real manufacturer publish, real Owner draft-Series create and item PATCH; public DTO and audit agree before and after a real cohort revocation |
| SQL's ASCII fast path and character walker preserved DEL (`U+007F`) while Python `json.dumps(..., ensure_ascii=True)` emits `\u007f`                  | DEL now leaves the fast path and is escaped by the same SQL renderer used for item-facts and derivative-manifest fingerprints                                                              | direct PostgreSQL/Python oracle parity plus a real Owner update that persists DEL, publishes successfully, appears as `current`, then becomes `stale` after a supported fact edit          |
| D.2's History claim exceeded its three-member/six-cohort-event fixture                                                                                | D.3 uses 28 members and 140 mixed events, including tied timestamps, and traverses both mixed and cohort-filtered feeds                                                                    | page sizes 1, 2 and 25 produce identical complete expected identity sets, stable ordering, exact item/media/source attribution, no duplicate/omission and termination                      |
| a few requested navigation assertions were not explicit                                                                                               | existing implementation is unchanged; tests now assert actual API arguments, compatible URL cleanup, chips/rows and one real keyboard path                                                 | focused Angular `39/39`; real Playwright `3/3` including Apply/change/Clear/Back/Forward, Attention -> Images, History -> Images and keyboard activation                                   |
| D.2 EXPLAIN did not mirror endpoint `jit=off` and its stale plan addressed an empty old fixture                                                       | current/stale/revoked plans target exact non-empty synthetic rows and execute after `SET LOCAL jit = off`                                                                                  | 10,000-row diagnostic returns one row for each state; all three plans report one actual row and the evidence records `jit=off`                                                             |

## Source-specific publication contract

All publication sources still require a published, non-merged `CatalogueItem` and a published
manufacturer. Beyond that common boundary:

- independent item publication requires no linked series or a published linked series;
- manufacturer cohort publication requires the current manufacturer to equal its published scope;
  a later link to a draft Series does not revoke the whole-manufacturer grant;
- series cohort publication requires the exact current published series;
- presentation-group publication requires current membership in the published group and no linked
  series or a published linked series.

Exact policy version, item-event precedence, selection, suitability, rights, media/canonical
checksums, review fingerprints and derivative evidence are unchanged. A real manufacturer-cohort A
therefore remains the public and `current` image after the supported reparent operation. A newer
rejected unselected B does not become `rejected_replacement` while A remains valid. A later real
cohort revocation removes A from the public DTO, moves A to `revoked` and makes B actionable.

The negative controls keep independent item, series and presentation-group sources fail closed for
an ineligible linked parent. Their defensive parent mismatch is seeded directly because the normal
authoring endpoint correctly refuses to archive a Series that still has published children.

## Serializer compatibility

The persisted contracts remain unchanged:

- item facts and derivative manifests use sorted compact Python JSON with default
  `ensure_ascii=True`;
- media-review fingerprints intentionally use sorted compact JSON with `ensure_ascii=False`.

The SQL expression now treats only code points below `U+007F` as directly safe and permits the
all-ASCII fast path only when DEL is absent. Existing quotes, backslashes and JSON control escapes
remain intact. Direct comparisons cover ASCII+DEL, Unicode+DEL, Cyrillic, accents, supplementary
Unicode, quotes/backslashes, null and the existing date/empty cases. Stored checkpoints and hashes
are not rewritten.

## History and navigation acceptance

The corrected History regression creates 28 real item/media identities with lightweight synthetic
selection, suitability and cohort rows. Each member contributes submitted, selected, suitable,
cohort-published and cohort-revoked events. Exact expected event IDs are asserted, rather than
inferring completeness from a page-size parameter. The earlier D.2 run result remains historical;
its report now carries an explicit coverage correction.

The frontend application is byte-identical to the D.2 tested application. Only unit/E2E assertions
and the D.3 harness changed. They prove resulting request arguments and URL state for:

- Apply -> change -> Apply -> Clear -> browser Back -> Back -> Forward;
- `processing_failed` Needs attention -> Images, with the reason removed before the request;
- filtered History -> Images, with the incompatible event removed before the request;
- exact candidate keyboard focus and Enter activation;
- retained Unicode pagination/return, Reviewer read-only, role denial and no-mutation behavior.

## Verification

- exact-baseline PostgreSQL red phase reproduced both confirmed defects: public manufacturer-cohort
  A was omitted from audit `current`, and a DEL-bearing valid publication was also omitted;
- focused final reparent/revocation + long-history acceptance: `2/2` pass;
- final exact Unicode+DEL PostgreSQL oracle: `1/1` pass on final tested code;
- audit file: `20/20` pass;
- final affected audit/Timeline/media/merge/Quick/batch run: `103/103` pass in `97.76 s` on a fresh
  isolated database, with required reference mounts and no live competing worker;
- Ruff format/check: pass, 457 files; strict mypy: pass, 174 source files;
- focused Angular: 2 files / 39 tests; lint and changed-file Prettier: pass;
- RU/EN parity: 3,579 / 3,579;
- real PostgreSQL + Garage + FastAPI + worker + Angular + Playwright: `3/3` pass in `18.6 s`;
- Alembic sole/current `20261029_0067`; `alembic check` reports no drift;
- exact fixture verification and object cleanup pass; all 10,000 performance rows removed; temporary
  automation stack stopped.

The full Angular `93 files / 576 tests`, optimized localized web/native builds and unchanged budgets
are inherited from application SHA `53fc200...`; they were not rerun or described as new D.3
evidence because no application TypeScript, template, style, dependency or build configuration
changed. The inherited initial bundle warning remains `668.20 kB` against `500 kB`; audit CSS is
`6.71 kB`, and the media-review/item workspace styles remain at the existing `8.00 kB` hard
boundary.

## Performance and privacy

The final local 10,000-row diagnostic retained fixed page-query profiles: Images 12, Attention 13
and History 4. Current/stale/revoked each returned one real synthetic row. Their endpoint latencies
were `445.074 / 388.897 / 1731.848 ms`, and their exact plans returned one actual row with
`jit=off`. The revoked sample remains materially slower and stays an honest bounded R6/R8 follow-up;
these local timings are not production SLO claims.

Owner/Reviewer protected reads and Reviewer read-only behavior are unchanged. The real browser
walkthrough issued no administrative mutation. DTO/proxy privacy remains covered: no private
CollectionItem media, originals, storage keys, rights evidence, raw payloads, tokens or collector
data were added.

## Visual evidence and limitations

No new screenshot matrix was created. D.3 makes no visible application change, and manufacturing a
new capture would not demonstrate the backend parity correction. The six inspected D.2 originals
remain the applicable visual evidence; mobile filter/header density remains in `R2-UI-003` for R6.

Other retained limitations:

- audit cursors are live, not snapshot-isolated;
- the client retains at most 12 predecessor cursors, then truthfully offers First page;
- Models group scope remains cleared rather than approximated;
- changing the public policy for published items linked to draft Series would require a separate
  product decision; D.3 only matches the current source-specific projector;
- production data, storage, scale and runtime were not accessed or tested.

R2D.2D.3 authorizes no production action, real data/media mutation, PR/main merge, deployment,
release candidate, factory work, R3, R6, R7 or later package. Stop after the normal branch push and
independent handoff.
