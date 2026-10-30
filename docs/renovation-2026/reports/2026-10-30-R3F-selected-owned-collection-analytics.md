# R3F Selected-owned Collection Analytics — run report

**Run date:** 2026-10-30

**Verdict:** original local repository/package `PASS` retained; independent review `NEEDS FIX`,
corrective R3F.1 follows separately

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3f` from independently accepted cumulative R3E/R3E.1
checkpoint `6b860f64352ee2275270a75b873939e93bb1e7b7`

**Backend implementation:** `13c9e970be46f56c9651d16167048dbb49581473`

**Tested application and browser/evidence harness:**
`822cb31a1fb614425a3ac06937f51fca02e848d9`

**Documentation SHA:** the later documentation commit containing this report; recorded in the
final handoff and evidence Git-state file to avoid a self-referential document hash

**Alembic:** unchanged sole/current head `20261030_0068`; no migration; no drift

## Outcome

R3F extends the existing private Analytics endpoint and page; it does not create another engine,
aggregate store, charting system or local/server union.

- `scope=all|collection|selected` is explicit. Selected accepts `1..50` normalized unique owned
  IDs with at most `100` raw occurrences. All rejects IDs; collection requires exactly one.
- The entire set is owner-resolved before labels or metrics. Missing/foreign/mixed sets return the
  established non-disclosing `404`; malformed/empty/contradictory/boundedness failures return
  `422`; Guest remains `401`.
- Every existing aggregate uses the selected Collection predicate in PostgreSQL: overview,
  recent additions, missing metadata, acquisitions, dispositions, composition, valuations and
  custom-event history. No report loops once per Collection or item.
- Physical `CollectionItem.id`, deleted/current/former/archive overlap, purchase-only spending,
  zero/null and date precision, per-currency Decimal totals, valuation row selection and category
  identity retain their established meanings.
- All Wishlist counts the whole nondeleted user population; legacy collection matches its explicit
  target; selected matches explicit targets in the selected set. Untargeted rows remain All-only.
- Existing All/single response fields remain compatible. Selected metadata adds only the bounded
  normalized IDs and safe Collection labels; All is never expanded into an ID list.

## URL, recovery and interface behavior

Applied scope, normalized IDs, period and valuation scope are canonical URL state. A selected deep
link does not first request or flash All. Draft selection is separate: Apply commits, Cancel keeps
the applied state and URL, and duplicate/permuted equivalent IDs do not trigger a semantic reload.

Invalid or unavailable state stays rejected; Retry, Collection-choice responses and obsolete
report work cannot broaden it. Opening the explicit recovery chooser removes unavailable IDs only
from that draft, so a valid set can be selected without rewriting the rejected URL first. A valid
transient failure retains exact Retry. Navigation/request generations and component lifetime fence
old success, error, completion and finalizer paths across scope/settings changes and destruction.

The existing report remains visually intact. One compact selector summarizes All/one/selected,
shows the `50` limit before Apply, distinguishes same-name Collections with a short ID only where
needed, supports keyboard/Escape, RU/EN and Light/Dark, and avoids horizontal overflow at
1440/768/390/320 CSS px. Local/offline Collections are not offered or sent to server Analytics.

## Correctness and security evidence

The real PostgreSQL fixture uses owner Collections A/B/C and a second owner. Assertions cover:

- selected A equals legacy collection A apart from scope metadata;
- selected A+B excludes C in every report section;
- selected every owned Collection equals All item aggregates, while untargeted Wishlist produces
  the intentional Wishlist difference;
- two physical items sharing one Catalogue identity remain distinct;
- same-name categories remain separate, including an inactive retained assignment;
- current/former, archived/deleted, curated/duplicate, purchase/nonpurchase, zero/missing price,
  RUB/EUR/USD and insufficient date precision;
- current/superseded/voided valuations, multiple currencies and month/year grouping;
- targeted/untargeted/fulfilled/dismissed Wishlist;
- duplicate/permuted UUIDs, `50/51` unique and `100/101` raw bounds, malformed/empty/
  contradictory input, foreign/missing/mixed-owner denial and Guest denial;
- excluded Collection/owner sentinel values do not enter the DTO.

Angular service/Router/DOM tests cover the corresponding canonical serialization, first request,
Apply/Cancel, reload/Back/Forward, valid A → invalid → Back, temporary Retry, unavailable recovery
and controlled late response/error/finalizer/destruction cases. The real browser uses actual
PostgreSQL, FastAPI and the optimized localized Angular build; direct API assertions are not
counted as UI behavior.

## Gate results

| Gate                                 | Result                                                          |
| ------------------------------------ | --------------------------------------------------------------- |
| backend Analytics integration        | `6/6`                                                           |
| backend static                       | Ruff pass; mypy `176` source files pass                         |
| focused Angular service/Router/DOM   | `2` files / `17/17`                                             |
| full Angular                         | `94` files / `668/668`                                          |
| existing mocked Analytics Playwright | `4/4`                                                           |
| real isolated R3F Playwright         | `1/1`                                                           |
| frontend static/i18n                 | lint and changed-file formatting pass; `3,679 / 3,679`          |
| optimized localized builds           | web/native pass; initial `685.22 kB`; Analytics lazy `40.99 kB` |
| schema                               | sole/current `20261030_0068`; no drift                          |
| production/real data                 | prohibited; unchanged and `NOT TESTED`                          |

The accepted R3E.1 initial bundle was `682.61 kB`; R3F delta is `+2.61 kB`. Existing initial and
unrelated component-style warnings remain. Optimization and warning/error budgets were not
disabled, raised or moved to global CSS.

## Bounded 10k performance

The guarded fixture created exactly 10,000 physical items over five owned Collections, with mixed
acquisitions, valuations, history and Wishlist. Metadata rows were sufficient; it generated no
mass media.

| Scope                                      | SQL statements | first measured ms | second measured ms | response bytes |
| ------------------------------------------ | -------------: | ----------------: | -----------------: | -------------: |
| legacy one (`scope=collection`)            |             45 |           222.769 |            127.764 |          6,848 |
| selected three IDs                         |             45 |           159.888 |            205.430 |          8,352 |
| selected all five IDs                      |             45 |           431.175 |            280.794 |          9,843 |
| All                                        |             43 |           292.580 |            235.496 |          9,415 |

Selected scope was directly measured with three and five IDs; the one-Collection row is the legacy
`scope=collection` path. The selected count is constant across the directly measured selected
sets and does not grow per item. The first pass was simply the first measured pass; the run did not
prove an explicitly cold database cache. Separately handwritten representative PostgreSQL SQL
plans completed around `1.84 ms` (state), `1.50 ms` (purchase totals) and `5.39 ms` (latest
valuations); they are representative shapes, not captured exact endpoint statements. The existing
owner+Collection index is used; no demonstrated plan required another index or migration.
Endpoint latency is synthetic local evidence, not a production SLA.

## Visual evidence

All originals were inspected at original resolution and passed the asserted document/panel bounds:

| Capture                               | SHA-256                                                            |
| ------------------------------------- | ------------------------------------------------------------------ |
| `01-selected-two-en-light-1440.png`   | `ad0e62dd1bb538b63fe9d04af3384f6e9f36b6f976a612cba60ee2db5a86f9b7` |
| `02-single-ru-dark-768.png`           | `041720fdcb59c12c0d4e09ef6ba13c330e9141f4b27ccd0d6c1e4650286179bb` |
| `03-all-after-race-en-light-390.png`  | `b9fd04299bf28824d8546d7dfa7c132956cb24a71a474aa434ae31a0b1c7c17c` |
| `04-invalid-recovery-ru-dark-320.png` | `50391bcdb27cb669726c1253945016ebfa163689f840d9a190ceba94f5c14ed4` |

The inspection caught and corrected a two-pixel mobile inner overflow and an unreadably narrow
side-by-side recovery alert before the final capture. Broader report density/collapsed-panel
layout remains the recorded R6 concern, not an R3F redesign.

## Evidence, cleanup, limitations and stop

Evidence root: `artifacts/renovation-2026/R3F-20261030-01/`. It contains exact command logs and
exit codes, Playwright JSON, 10k measurements/plans, source-to-section contract, four originals,
hash manifests, fixture/cleanup proof and Git state. The sanitized ZIP and its external SHA-256
are recorded after the documentation commit.

Performance cleanup left users, Collections, items, acquisitions, valuations, events and Wishlist
targets at zero. Final browser cleanup deleted `6/6` exact known objects; verification found all
fixed synthetic database counts at zero and all six storage keys absent. The isolated Compose
containers, network and three volumes were removed.

Limitations: pages/aggregates remain live rather than snapshot-frozen; the native result is a build,
not device testing; local Analytics is not merged with account data; no FX conversion exists; the
existing report still issues `43/45` bounded SQL statements and broader query consolidation was not
needed for selected-scope correctness. Catalogue/media/Portable/offline and production campaigns
are inherited, not replayed.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, real-data mutation, R4, R6, R7 or R8 occurred. Stop after normal branch push for
independent R3F acceptance.
