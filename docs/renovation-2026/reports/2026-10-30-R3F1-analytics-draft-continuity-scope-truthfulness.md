# R3F.1 Analytics Draft Continuity & Scope Truthfulness — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3f1` from exact R3F HEAD
`86f2cb04af1342fda70d0f0f7022facbc186aba2`

**Backend correction:** `7077553efcad6317303507c347d22a979ef28996`

**Tested application:** `f0f76708b6eb8e6c2f75e7b90fb296147bdff19c`

**Tested browser/evidence harness:** `e4c658bd603909eed143d821d340c95a51affd7e`

**Final documentation SHA:** the later documentation commit containing this report; recorded in
the final handoff and evidence Git-state file to avoid a self-referential document hash

**Alembic:** sole/current `20261030_0068`; no migration; no drift

## Outcome

Independent review retained R3F's local `PASS` evidence but required this correction. R3F.1 now:

- preserves pending period/valuation settings while opening, cancelling, closing or escaping the
  scope chooser;
- keeps an already-open chooser stable and applies the current intended settings with exact A+B
  membership;
- allows settings-only Apply for the exact normalized applied scope confirmed by the successful
  report even while Collection choices are pending or failed;
- keeps new/unconfirmed membership fail-closed and renders validation beside the main controls;
- derives selected membership/count from the applied request, using safe metadata only for names;
- converts an incomplete backend label lookup into whole-request non-disclosing
  `404 RESOURCE_NOT_FOUND` rather than `KeyError` or partial output.

Aggregate formulas, SQL membership, complete owner validation, Wishlist rules, retry semantics,
invalid-scope recovery and async fences remain unchanged.

## Red and final evidence

| Gate | Result |
| --- | --- |
| exact-base frontend red reproduction | `5 failed / 18 passed`; all requested state/visibility findings reproduced |
| exact-base backend red reproduction | `1 failed / 1 passed`; incomplete second lookup raised `KeyError` |
| backend Analytics + guard | `8/8` |
| backend static | Ruff and changed-file format pass; mypy `176` source files pass |
| focused Angular Router/DOM/service | `2` files / `24/24` |
| full Angular | `94` files / `675/675` |
| existing mocked Analytics Playwright | `4/4` |
| real isolated R3F.1 Playwright | `1/1` |
| frontend static/i18n | lint and changed-file formatting pass; XLIFF valid; `3,681/3,681` |
| optimized localized builds | web/native pass; initial `685.29 kB`; Analytics lazy `43.03 kB` |
| schema | sole/current `20261030_0068`; no drift |
| production/real data | prohibited; unchanged and `NOT TESTED` |

The real browser uses actual PostgreSQL, Garage, worker, FastAPI and the optimized localized
Angular output. It exercises settings-first → chooser → selected A+B, held/failed choice metadata,
settings Apply for the exact confirmed scope, chooser retry, exact transient report Retry,
invalid-scope recovery, late request fencing and RU/EN Light/Dark responsive states. Controlled
API interception is limited to the intended temporary failure/hold; successful reads and fixture
mutations use the isolated real stack.

## Build and inherited performance evidence

R3F's initial bundle was `685.22 kB`; R3F.1 is `685.29 kB` (`+0.07 kB`). The Analytics lazy chunk
moved from `40.99 kB` to `43.03 kB` (`+2.04 kB`). Existing initial-bundle and unrelated
component-style warnings remain visible. No budget, optimization or global-style workaround was
changed.

The R3F 10k dataset was not rerun because the aggregate/query shape is unchanged. Documentation
now states the evidence precisely: the `45`-query one-Collection case was legacy
`scope=collection`; selected was measured with three and five IDs; the table records first and
second measured passes rather than proven cold/warm cache states; and EXPLAIN used separately
handwritten representative SQL rather than captured exact endpoint statements.

## Visual inspection

| Capture | SHA-256 |
| --- | --- |
| `01-settings-first-selected-en-light-1440.png` | `b0d32fd2b59122fb2d66c0a7f8af82c897950eaee08ad57fbb8f15128b03b0f1` |
| `02-unconfirmed-scope-validation-ru-dark-320.png` | `d757336dc76446c9f97d2c379d89134669303cdd79890d3b67e7e611607f5f60` |

Both originals were inspected. The first shows exact selected membership and Monthly/Owned applied
together. The second keeps the truthful count of two Collections while displaying the main-page
metadata-unavailable validation at 320 CSS px. The tested Analytics panel has no horizontal
overflow. General Analytics density and styling remain R6 backlog work.

## Evidence, cleanup, limitations and stop

Evidence root: `artifacts/renovation-2026/R3F1-20261030-01/`. It contains raw red/final logs with
exit codes, browser JSON/logs, two original screenshots, cleanup/stack evidence, command summary,
payload manifest and Git state. The verified ZIP and its external SHA-256 are created after the
documentation commit and reported in the final handoff.

Final cleanup completed `6/6` exact known object deletes and left fixture users, Collections,
CollectionItems, CatalogueItems and CatalogueMedia at zero. The isolated Compose containers,
network and three volumes were removed.

The native result is a build rather than device testing. R3F.1 does not change live-report
semantics and does not independently close cumulative R3. Existing Catalogue/media,
Portable/offline and production campaigns are inherited, not replayed.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, real-data mutation, R4, R6, R7 or R8 occurred. Stop after normal branch push for
independent acceptance.
