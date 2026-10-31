# R5B Unified Saved Workspace — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent R5B acceptance pending

**Branch/base:** `codex/renovation-r5b` from independently accepted R5A
`4f208dc74426c769655c593aca6e00a5507b40ac`

**Tested application/browser harness:** `35eed81a077790e89a37fe9430fe845353814fae`

**Schema:** unchanged sole/current Alembic head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R5B implements one private `/saved` destination over the unchanged `SavedPublicContent` and
`SavedPost` stores. It adds a bounded SQL aggregate/read DTO, exact typed removal, four URL-backed
filters, neutral unavailable entries, account-scoped return continuity and a compact Community
link. Existing source Save/Unsave endpoints and relationship IDs/timestamps remain authoritative.

R5A's independent PASS covered documentation/source discovery only. The Owner prompt directly
accepted ADR-R5-002's neutral-retention boundary for this package. ADR-R5-001 remains proposed and
no directory/follower/new-message policy was implemented.

The complete source checklist, API/cursor contract, privacy matrix and performance interpretation
are in the [R5B package](../packages/R5B-unified-saved-workspace.md) and updated
[ADR-R5-002](../adr/ADR-R5-002-unified-saved.md).

## Executed gates

| Gate                                                                   | Actual result                                                                                                                               |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_unified_saved.py`, Saved, Community interaction/Post integration | `28 passed`                                                                                                                                 |
| Ruff format/check                                                      | pass on all changed backend files                                                                                                           |
| strict mypy                                                            | pass, `179` source files                                                                                                                    |
| focused Saved/return/Community/public-target Angular                   | `35 passed`, `7` files                                                                                                                      |
| final full Angular                                                     | `691 passed`, `95` files                                                                                                                    |
| Angular lint                                                           | pass                                                                                                                                        |
| changed frontend formatting                                            | pass                                                                                                                                        |
| full repository frontend formatting                                    | inherited failure in unchanged `r2c2-selective-batch-publication-real-api.spec.ts` and `catalogue-item-workspace-page.html`; R5B files pass |
| i18n parity                                                            | `3,710 EN / 3,710 RU`                                                                                                                       |
| optimized localized web/native                                         | pass/pass; initial `685.73 kB`                                                                                                              |
| real isolated browser                                                  | `3 passed`                                                                                                                                  |
| Alembic heads/current/check                                            | sole/current `20261030_0069`; no upgrade operations                                                                                         |
| exact fixture cleanup                                                  | named residual database rows all `0`; storage objects `0`                                                                                   |
| stack cleanup                                                          | automation containers, network and package volumes removed                                                                                  |

No unchanged R1–R4 campaign, production gate or device suite was rerun. Existing public-resource,
Community and source-save policy tests are reused where their code remains authoritative; new
integration tests cover aggregate membership, privacy, OFF behavior, typed collisions, cursor,
rate event and removal/source parity boundaries.

## Real journey and screenshots

The browser journey uses an ordinary eligible collector, actual PostgreSQL/FastAPI endpoints and
the optimized localized Angular output. It saves one Collection with Enter, one physical Item with
Space and one Post with Enter; verifies the mixed/filter projections; removes an exact Collection
relationship and confirms source state; opens/returns from the Item with restored focus; soft
deletes the Post and verifies a target-free neutral row; removes that row while Community is OFF;
and confirms the duplicate Community list is gone. API fixture setup and exact cleanup are not
counted as UI coverage.

Inspected originals:

| File                                  | SHA-256                                                            | Claim                                                |
| ------------------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------- |
| `01-mixed-all-en-light-1440.png`      | `b42a8af8eff7a955bd5c60f2e988d5c7b584b4b1e7f775dc4ae95f4c312b9ae5` | settled mixed All view                               |
| `02-returned-item-en-light-390.png`   | `c5c28a399c21459659169e11a4a1525d8e61beeae5387d3e22790ad13e8bce13` | restored focused physical Item                       |
| `03-neutral-post-ru-dark-320.png`     | `434d157abdfe4e612fa2f601d62db95ab23eed5257eb49da2c05c9ee17e5b181` | readable target-free neutral Post and Remove         |
| `04-invalid-state-en-dark-768.png`    | `487037b187569b930b5f3f49d6e9e4d95b828730559dec5f33f9435ce66223fb` | invalid cursor recovery without fallback             |
| `05-empty-posts-link-ru-dark-768.png` | `ffc7551c68bf6bd964f0752484bbd1de984665cb2009e33428157f0de8f2f9fb` | empty Posts filter and compact Community destination |

The screenshots cover 1440/768/390/320 CSS px, RU/EN and Light/Dark without a redundant Cartesian
matrix. All originals were inspected at source resolution. Inherited shell/header whitespace at
768 px remains recorded for R6 rather than being hidden or redesigned here.

## Performance evidence

The exact 10,000-row fixture contains 200 Collection, 6,800 physical Item and 3,000 Post
relationships. Final measurements:

| View        | Rows / limit | SQL |   Local elapsed | Response |
| ----------- | -----------: | --: | --------------: | -------: |
| small All   |     100 / 24 |  20 | 233.395 ms cold | 17,584 B |
| large All   |  10,000 / 24 |  20 |       25.030 ms | 17,586 B |
| large All   |  10,000 / 48 |  20 |       26.742 ms | 34,778 B |
| Items       |   6,800 / 48 |  10 |       16.006 ms | 36,238 B |
| Collections |     200 / 48 |  10 |       13.496 ms | 19,883 B |
| Posts       |   3,000 / 48 |  19 |       20.039 ms | 31,246 B |

Query counts do not grow with relationship count or page size. The local numbers are not a
production SLA. Representative plan evidence did not justify a new index. Exact fixture cleanup
reports zero users/Collections/Items/Posts/public saves/Post saves and zero storage objects.

## Evidence paths

- evidence directory: `artifacts/renovation-2026/R5B-20261031-01/`
- raw command logs: `logs/`
- browser result JSON: `metadata/playwright-results.json`
- screenshots: `browser/real/`
- 10k measurements/plans: `performance/r5b-unified-saved-10k.json`
- payload manifest and sanitized ZIP: recorded at final handoff beside the evidence directory

## Limitations and stop

The aggregate is intentionally live; it does not freeze mutable membership across pages. Existing
hard-delete cascades remove the source save row. No historical snapshot is invented. The 320 px
neutral capture is deliberately scrolled to the claimed row; it is not presented as a top-of-page
composition screenshot.

The optimized build retains existing budget warnings. `community-page.scss` is 4.49 kB; no budget
was raised and no styles were moved globally to hide it. Native is build evidence only.

R5B is locally complete but not independently accepted. Production remains unchanged and
`NOT TESTED / NOT DEPLOYED`. No R5C/R5D/R5E/R6/R7/R8, PR, main merge, release or deployment was
started.
