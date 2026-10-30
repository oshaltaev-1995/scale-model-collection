# R3F.1 Analytics Draft Continuity & Scope Truthfulness

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required base:** `codex/renovation-r3f` at
`86f2cb04af1342fda70d0f0f7022facbc186aba2`

**Package branch:** `codex/renovation-r3f1`

**Backend correction:** `7077553efcad6317303507c347d22a979ef28996`

**Tested application:** `f0f76708b6eb8e6c2f75e7b90fb296147bdff19c`

**Tested browser/evidence harness:** `e4c658bd603909eed143d821d340c95a51affd7e`

**Alembic:** unchanged sole/current head `20261030_0068`; no migration; no drift

## Independent disposition and package boundary

R3F retains its original local `PASS` evidence. Independent review marked it `NEEDS FIX` for two
ordinary frontend workflows: opening/cancelling the Collection chooser discarded pending report
settings, and main-page Apply silently rejected an exact server-confirmed scope when the separate
Collection-choice request was pending or failed. Review also found a misleading selected-scope
summary under incomplete choice metadata and a bounded backend second-lookup race.

R3F.1 corrects only those findings. Aggregate formulas, selected membership SQL, ownership,
Wishlist semantics, URL recovery, report fencing, schema and the existing report layout are
unchanged. It adds no reporting engine, state framework, migration, FX policy or broader selector
redesign.

## Finding → correction → regression map

| Finding | Correction | Regression evidence |
| --- | --- | --- |
| Opening the chooser restored the whole applied request and erased pending period/valuation settings. | Scope draft restoration is separate from settings draft restoration. Open preserves period/valuation; Cancel, Close and Escape restore only scope; opening an already-open chooser is a no-op. | Router/DOM tests set Monthly + Owned before opening, select A+B and assert the exact request; separate Cancel/Close/Escape and reopen cases preserve the settings draft. Real browser repeats settings-first → A+B → Apply. |
| Main Apply validated already-confirmed IDs against an empty choices list and hid its error inside the closed chooser. | An exact applied scope may reuse the matching successful report as server confirmation while changing only settings. New/unconfirmed scope still requires choice metadata. Main-page validation is an accessible visible alert. | Pending and failed choices cases for selected and singleton scope; direct unconfirmed rejection; real browser holds/fails choices, applies settings to the exact scope, then retries the chooser. |
| A+B could be rendered as one Collection when choices contained only A. | Membership/count comes from the normalized applied request. Matching report and choices enrich names only and cannot shrink the set. | Empty, partial and stale metadata tests retain “2 collections selected”; the RU narrow error capture retains the same count. |
| A Collection could disappear between ownership and label lookups, causing `KeyError`. | The second result must contain the complete normalized set; otherwise the whole request returns the established non-disclosing `404 RESOURCE_NOT_FOUND`. | Deterministic incomplete/complete resolver controls plus the existing selected-scope PostgreSQL integration suite. |

## Applied and draft state contract

- The canonical URL and displayed report remain tied to the last applied request until successful
  normal navigation applies another request.
- Scope and settings are independent drafts. Chooser cancellation discards only chooser scope
  changes; URL navigation remains authoritative for all fields.
- Settings-only Apply may proceed without choice metadata only when scope kind and normalized IDs
  exactly equal the applied request and the current successful report confirms that same request.
- New IDs, a different scope kind, a recovery state or an unconfirmed request never receives this
  exception. There is no partial-set acceptance or fallback to All/default/previous scope.
- Choice loading, choice failure, report failure and invalid/unavailable scope remain separate
  states with independent recovery. Existing navigation/request generation and destruction guards
  remain in force.
- Summary membership uses exact IDs; report/choice metadata may supply safe names but missing names
  cannot alter count or membership.

## Evidence and compatibility

The exact R3F base produced the required red evidence: frontend `5 failed / 18 passed` and backend
guard `1 failed / 1 passed` with the reproduced `KeyError`. Final focused results are backend
`8/8` and Angular `24/24`; the full Angular suite is `675/675`. Existing mocked Analytics
Playwright is `4/4`, and the real isolated PostgreSQL + Garage + worker + FastAPI + optimized
Angular journey is `1/1`.

Ruff, backend formatting, mypy `176` source files, frontend lint, changed-file formatting,
XLIFF parsing and RU/EN parity `3,681/3,681` pass. Optimized localized web/native builds pass with
initial bundle `685.29 kB` (`+0.07 kB` from R3F) and Analytics lazy chunk `43.03 kB`
(`+2.04 kB`). Existing initial and unrelated component-style warnings remain; budgets and
optimization were not changed.

R3F's 10k campaign is inherited because aggregate/query shape did not change. Its `45`-statement
“one Collection” case was legacy `scope=collection`; selected scope was measured directly with
three and five IDs. The two latency columns are first and second measured passes, not proven
cold/warm database-cache states. The EXPLAIN files use separately handwritten representative SQL,
not captured exact endpoint statements. Those qualifications do not change the recorded endpoint
measurements or constant selected query count.

Two originals were inspected at original resolution:

1. EN/Light settings-first selected A+B at 1440 CSS px —
   `b0d32fd2b59122fb2d66c0a7f8af82c897950eaee08ad57fbb8f15128b03b0f1`;
2. RU/Dark 320 CSS px visible unconfirmed-scope validation —
   `d757336dc76446c9f97d2c379d89134669303cdd79890d3b67e7e611607f5f60`.

No horizontal Analytics-panel overflow was found. Broader spacing, tablet alignment and global
button styling remain R6 work.

## Cleanup, limitations and stop

Final exact cleanup removed the fixture user graph and completed `6/6` known object deletes.
Verification found zero fixture users, Collections, items, Catalogue items and Catalogue media.
The isolated containers, network and three volumes were removed. Production and real data were
not accessed.

Reports remain live rather than snapshot-frozen. The native result is a build, not native-device
testing. This package does not independently accept R3F or close cumulative R3. Stop after normal
branch push for independent R3F.1 acceptance; R4/R6/R7/R8 are not started.
