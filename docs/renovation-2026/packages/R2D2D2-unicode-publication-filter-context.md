# R2D.2D.2 Unicode-Safe Audit, Publication-State Parity & Preserved Filter Context

**Date:** 2026-10-29

**Status:** `PASS` at repository/package level; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2d1` at
`8b053451158a70bd37859f0c4ee696a5ccc5bf3b`

**Package branch:** `codex/renovation-r2d2d2`

**Backend correction:** `e2f2982f02c78ae507ad245aa6e9eb977c6d8dad`

**Frontend correction / tested application:**
`53fc20001e8d7b1420c7066d48b53656b0987c0d`

**Alembic:** unchanged sole head `20261029_0067`

## Boundary

Independent review accepted the D.1 event-identity, UTC, checksum, batch-attempt, cursor-path and
compact-preview corrections, but did not accept D as complete. R2D.2D.2 closes six concrete
read-projection and navigation defects without changing the media/publication mutation paths, the
public Catalogue DTO, Owner/Reviewer roles, or the existing `/catalogue/media-review` workspace.

No event store, queue, backfill, background repair, administration route or migration was added.
Models/no-image/selective-batch behavior, exact media identity, merge history, Quick Publish and
safe replacement remain governed by their existing contracts.

## Finding -> correction -> regression map

| Independent finding                                                                                                    | Corrected behavior                                                                                                                                                                                   | Regression evidence                                                                                                                                                                    |
| ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PostgreSQL rendered Unicode JSON literally while persisted item/derivative fingerprints use Python `ensure_ascii=True` | the SQL serializer now reproduces Python's compact ASCII-escaped JSON, including supplementary-plane surrogate pairs; media review deliberately retains raw Unicode parity with `ensure_ascii=False` | direct PostgreSQL-expression versus actual Python-oracle assertions for ASCII, Cyrillic, accented Latin, punctuation, emoji, escaping, null/empty and dates; baseline fail, final pass |
| a valid cohort-backed A did not suppress `rejected_replacement` on unselected rejected B                               | item-wide usable fallback now validates either the effective item checkpoint or a valid active cohort with exact scope, selection, decision, review, checksum, rights and derivative evidence        | valid cohort fallback has no false reason; cohort revocation makes B actionable; independent fallback and explicit `replacement_required` remain covered                               |
| an old revoked cohort overlapped a later valid item publication of the same media                                      | one effective precedence classifies each row as `current`, `stale`, `revoked`, `historical` or `never`; any item publication event supersedes cohort state for current classification                | cohort publish -> revoke -> item publish is current only; later item revoke is revoked; immutable cohort revocation remains in History                                                 |
| `btoa(JSON.stringify(...))` threw for Cyrillic and Unicode punctuation                                                 | the bounded page path encodes and decodes UTF-8 bytes before/after Base64 while preserving the 12-cursor rolling window and all validation bounds                                                    | exact Cyrillic/Unicode round trip, oversized rejection and real Page 1 -> 2 -> workspace -> return -> reload -> Previous E2E                                                           |
| Angular merge removed candidate filters supplied as `undefined`                                                        | view transitions now patch only keys that actually change and clear incompatible state explicitly                                                                                                    | real Router harness and real in-page Images -> Attention -> Images transitions retain `technical`/`publication`; leaving Attention removes only `reason`                               |
| Models manufacturer scope used `manufacturer:<UUID>` while audit requests require a bare UUID                          | transitions normalize the representation in both directions and clear unsupported group scope instead of keeping a misleading URL/chip                                                               | real Router Models -> Images -> History -> Models checks URL and request context; group scope is removed on entry to audit                                                             |

The exact baseline red run produced four server failures and three client failures. The same
regressions pass on the tested application. Raw red/green output is retained in the evidence
archive rather than being inferred from the final implementation.

## Fingerprint compatibility contract

Persisted checkpoints are not rewritten:

- item facts use sorted compact Python JSON with default `ensure_ascii=True`;
- derivative manifests use the same ASCII-escaped convention;
- media-review fingerprints intentionally use sorted compact JSON with `ensure_ascii=False`.

The bounded SQL projection now matches each established byte contract independently. Its ASCII
serializer walks valid JSON text by Unicode code point, preserves existing JSON quote/control
escapes, emits four-digit `\u` escapes for BMP characters and paired UTF-16 surrogate escapes for
supplementary characters. Fingerprints are still compared before SQL order and `LIMIT + 1`; no
Python post-filter was introduced.

A valid publication containing Cyrillic facts is therefore `current` in both the public projector
and audit filters. A supported image-significant edit changes the authoritative facts fingerprint
and makes the same checkpoint `stale` without modifying its immutable history.

## Effective publication and attention contract

Publication filters and DTO state share one precedence:

1. `current`: a valid effective item checkpoint, or a valid active cohort only when no item event
   has taken precedence;
2. `stale`: the effective recorded basis exists but current fail-closed evidence no longer matches;
3. `revoked`: the effective item publication was revoked, or a cohort was revoked before any item
   event superseded cohort authority;
4. `historical`: publication history exists but is neither the effective current/stale/revoked
   basis;
5. `never`: no item or cohort publication history exists.

These classes are mutually exclusive on a static fixture. History remains append-only: changing
the effective read state does not remove the earlier cohort publication or revocation event.

`rejected_replacement` now asks whether the item still has a fail-closed usable public image from
either permitted source. It remains positive for an explicit current `replacement_required`
decision even while an earlier image is public. A rejected unselected alternative alone does not
claim that a valid cohort or item publication is broken.

## Navigation compatibility policy

Shared human context is preserved where the destination supports it: `q`, manufacturer, series and
compatible source. Candidate filters survive between Images and Needs attention. The following
state is cleared atomically where it is not meaningful:

- Models-only `status`, batch selection and group manufacturer scope on entry to audit;
- `reason` when leaving Needs attention;
- candidate technical/rights/selection/suitability/publication/orchestration filters on History;
- History `event` on entry to a candidate view;
- every view/filter transition's cursor, page, bounded path and focus identity.

Models represents a manufacturer as `manufacturer:<UUID>`; audit views use the same UUID without a
prefix. Unsupported `group:<key>` is cleared when entering audit because this package does not add a
new group-filter API. An audit source of `unknown`, which Models cannot express, is cleared on the
return transition. URL, controls, chips and server request therefore describe the same scope.

Unicode pagination still binds the page path to the complete applied filter context. The encoded
path is limited to 40,000 characters; each cursor/context field and the rolling 12-entry history
retain their earlier bounds. Forward traversal is not capped, and an absent or rejected predecessor
path still gives the documented truthful First-page fallback.

## Verification summary

- exact-baseline red phase: 4/4 selected backend regressions fail and 3/3 selected frontend
  regressions fail as expected;
- corrected green phase: the same backend cases pass 4/4 and frontend cases pass 3/3;
- focused PostgreSQL audit/media: 24/24 pass;
- affected audit, Timeline, media, merge safety/merge, Quick Publish and batch suites: 101/101 pass
  on a fresh isolated database;
- Ruff format/check and strict mypy: pass, 174 source files;
- complete Angular: 93 files / 576 tests; lint and changed-file Prettier pass;
- RU/EN parity: 3,579 / 3,579;
- optimized localized `npm run build` and `npm run build:native`: pass with unchanged optimization
  and budgets;
- real PostgreSQL + Garage + FastAPI + worker + Angular + Playwright: 3/3;
- Alembic sole/current head `20261029_0067`; `alembic check` reports no drift;
- six original RU/EN, Light/Dark, 1440/768/390/320 captures inspected at original resolution.

The inherited initial bundle warning remains `668.20 kB` against `500 kB`. Audit panel CSS is
`6.71 kB`; media-review and item-workspace styles remain at the existing `8.00 kB` hard boundary.
No budget or optimization setting changed.

## Performance and privacy

The final 10,000-row synthetic run retained fixed page-query profiles: Images 12 queries,
Attention 13, History 4. Non-empty Unicode/current/stale/revoked samples returned 25/1/1/1 rows
respectively. The measured local latencies were 183.527/326.083/198.828/1424.028 ms; they are
diagnostic local timings, not production SLO claims. Plans, response sizes and exact cleanup are in
the evidence archive.

Owner and Reviewer retain protected read access; Reviewer remains read-only. Ordinary/Guest denial,
exact item/media preview correlation and strict DTO allowlists are unchanged. No originals, storage
keys, rights evidence, raw worker/audit payloads, tokens or private CollectionItem media were added
to the projection. The real browser walkthrough issued no mutation request.

## Limitations and stop

- audit cursors remain live, not snapshot-isolated;
- the client retains at most 12 predecessor cursors and then offers First page;
- unsupported Models group scope is cleared rather than silently approximated;
- the local revoked-filter plan is materially slower than the other measured samples and remains a
  bounded R6/R8 performance observation, not a reason to weaken publication truth;
- overall mobile filter/header density remains in `R2-UI-003` for R6;
- production data, scale, storage and runtime were not accessed or tested.

R2D.2D.2 does not authorize production, real Catalogue/Logo/media mutation, PR/main merge,
deployment, release, R3, R6, R7 or another package. Stop after the normal branch push and
independent handoff.
