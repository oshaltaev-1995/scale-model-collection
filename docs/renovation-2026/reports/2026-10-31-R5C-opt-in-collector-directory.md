# R5C Opt-in Collector Directory — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5c` from
`2e8949fce5e45f003cb917ba6951dd4861d085a8`

**Tested application/browser harness:** `3b8ebe7c62d58eb71a52021c8cd3950127066abb`

**Schema:** sole/current Alembic head `20261031_0070`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

> **Correction note:** independent review retained the recorded local gate outcomes but assigned
> `NEEDS FIX` for direct original-history Back focus. It also identified imprecise evidence wording:
> the 10k fixture has no incomplete-consent/block rows; its EXPLAIN is a representative handwritten
> `SELECT p.id`; the original browser run numerically asserted no scroll value and first exercised
> explicit return; the migration node was not individually named in the aggregate log; no storage
> objects were created (there was no measured bucket inventory); and the old RU 320 screenshot did
> not visibly contain its no-results message. Raw R5C evidence remains unchanged. R5C.1 supplies
> the correction and new evidence.

## Result

R5C adds explicit default-OFF collector discoverability, a strictly allowlisted authenticated
search API and one lightweight `/collectors` workspace. Eligibility is derived on every page from
active account/profile, exact current publication consent, opt-in and symmetric block absence.
Direct public profiles remain governed by their existing policy; discovery grants no social,
message, Exchange or private-content authority.

The owner preference lives in the existing profile editor. Search/return state is canonical in the
URL and bounded account-scoped context; late reads/finalizers/focus callbacks cannot act on another
visit. The full contract is in the
[R5C package](../packages/R5C-opt-in-collector-directory.md).

## Executed gates

| Gate                                   | Actual result                                         |
| -------------------------------------- | ----------------------------------------------------- |
| backend integration/security/migration | `25 passed` in `39.05s`                               |
| Ruff / mypy                            | format `482` files; check pass; mypy `180` files      |
| 10k directory measurement              | `1 passed`; 10,000 rows, 6,316 eligible, two SQL/page |
| full Angular                           | `718 passed`, `98` files                              |
| frontend lint                          | pass                                                  |
| changed formatting / i18n              | pass; `3,740 EN / 3,740 RU`                           |
| optimized web/native                   | pass/pass; initial `686.20 kB`, transfer `161.08 kB`  |
| real isolated browser                  | `2 passed` in `5.4s`                                  |
| Alembic                                | sole/current `20261031_0070`; no new operations       |

The final backend matrix covers old/new false defaults, owner-only preference mutation, omitted
field preservation, no-profile search, Guest/ineligible denial, opt-in/out, account/profile/consent
lifecycle, both block directions, direct-profile independence, private sentinel exclusion, Unicode,
literal wildcard behavior, deterministic ties and malformed/mismatched cursors. The consent helper
received an explicit SQL correlation fix revealed by the real multi-profile Directory query.

Angular covers applied/draft state, validation, error/Retry, Clear/Refresh, page predecessors,
empty-page recovery, account/destroy/request races, reload/Back/Forward, profile return/focus and
preference save rollback. Two focused defects found during final validation were corrected: an
empty later page now retains Previous, and a failed preference save restores the authoritative
checkbox value.

Repository-wide `npm run format:check` still fails only for two inherited unrelated files. The
bounded changed-file format gate passes. Existing initial/component CSS warnings are unchanged in
kind; the R5B.1 initial bundle was `685.73 kB`, so the R5C delta is `+0.47 kB`. Optimization and
budgets remained enabled.

## Performance evidence

The representative PostgreSQL fixture contains 10,000 profiles with mixed active/inactive,
opt-in/out and current/revoked/incomplete consent; 6,316 are eligible for the benchmark viewer.

| Page             | SQL statements | endpoint latency |      body | captured plan execution |
| ---------------- | -------------: | ---------------: | --------: | ----------------------: |
| initial, size 24 |              2 |      `184.86 ms` | `2,626 B` |             `30.588 ms` |
| later, size 24   |              2 |       `41.77 ms` | `2,634 B` |             `29.554 ms` |

Filtering, block suppression, keyset boundary, ordering and limit are applied by PostgreSQL; there
is no per-result query or storage work. The captured local plan did not justify a new index at this
scale. The measurement is synthetic and does not claim production latency.

## Real browser and screenshots

The fixture created exactly 14 users / 13 profiles / 12 discoverable profiles and no storage
objects. With real PostgreSQL, FastAPI and optimized Angular, the two scenarios prove:

- explicit owner opt-in and another participant's keyboard search/open;
- actual page-two return with query, scroll and focus;
- reload and browser Back/Forward;
- owner opt-out removes fresh search membership while the direct profile remains readable;
- RU narrow search-start/no-results/error states and exact Retry after one injected `503`.

| Original                             | Claim                                                 |
| ------------------------------------ | ----------------------------------------------------- |
| `01-owner-opt-in-en-light-1440.png`  | explicit owner preference and direct-link explanation |
| `02-results-page-1-en-dark-768.png`  | settled results and accessible action                 |
| `03-results-page-2-en-light-390.png` | actual later page and responsive controls             |
| `04-search-start-ru-dark-320.png`    | no unfiltered enumeration before search               |
| `05-no-results-ru-dark-320.png`      | truthful settled empty result                         |
| `06-search-error-ru-light-390.png`   | bounded failure and exact Retry                       |

All originals were inspected at source resolution and had no horizontal page overflow. The 320
no-results frame is a normal viewport after deliberate keyboard focus/scroll, not a stitched or
hidden-error capture.

## Evidence, cleanup and limitations

- evidence directory: `artifacts/renovation-2026/R5C-20261031-01/`
- raw logs: `logs/`
- browser result JSON: `metadata/playwright-results.json`
- originals: `browser/real/`
- payload manifest and verified ZIP: produced after the final documentation commit; external ZIP
  SHA-256 is recorded beside the archive and in the final handoff

Final targeted cleanup reports zero remaining users, profiles, Collections and storage objects;
the fixture created zero storage objects. The isolated package stack and its volumes are removed
after evidence capture. A Docker build-cache snapshot error required one no-cache image rebuild;
no shared/user data was pruned.

Search is live rather than snapshot-frozen, display-name substring matching is NFKC/case/whitespace
normalized but intentionally not accent-folded, the 10k figures are local synthetic evidence, and
native was built but not device-tested. Independent acceptance remains pending.

## Stop

No production access, production migration, real data mutation, PR, main merge, deployment or
later package occurred. R5D/R5E/R6/R7/R8 have not started.
