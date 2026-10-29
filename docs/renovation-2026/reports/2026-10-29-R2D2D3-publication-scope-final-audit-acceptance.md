# R2D.2D.3 Publication Scope Parity & Final Audit Acceptance — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local corrective package

**Independent acceptance:** pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2d3` from
`9d4dcc75763be2ba957f998514fff4369cdf2bb6`

**Backend correction:** `c8db2f291e8347e4f4fb535ec51acf7a3c4781bc`

**Navigation acceptance:** `eaede0aa2956c87c366df6463e502dd30482c536`

**Final tested code:** `e8cd4ba441ec1d8ca18421fe5e89a6fcbfe33bd9`

**Inherited frontend application:** `53fc20001e8d7b1420c7066d48b53656b0987c0d`

## Result

The final media-audit acceptance defects are closed locally. Audit `current` now follows the same
source-specific parent eligibility as the authoritative public image projector, and the SQL
fingerprint serializer now exactly escapes DEL under the existing Python contract. No public or
write policy was altered.

The missing acceptance depth is also present: 28 cohort members create 140 interleaved events and
traverse identically at page sizes 1, 2 and 25. Existing navigation implementation remained
unchanged; stronger unit and real browser assertions prove compatible filters and actual requests.

No migration was added. Sole/current Alembic head remains `20261029_0067`, and drift is clean.

## Red -> green evidence

| Case                                        | Exact-baseline failure at `9d4dcc7...`                                                                                                                               | Final evidence at `e8cd4ba...`                                                                                                                                                              |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| manufacturer cohort + draft-Series reparent | real public detail still returned A, but audit `publication=current` returned no A and classified the recorded basis as stale                                        | real Owner create/PATCH path keeps A public/current; no false `stale_publication`/`rejected_replacement`; real revocation removes A, records `revoked` and exposes rejected B as actionable |
| DEL in accepted facts                       | real Owner update accepted `display_name_en` containing `U+007F`; valid publication appeared publicly but the audit fingerprint comparison omitted it from `current` | PostgreSQL equals Python's `ensure_ascii=True` oracle for ASCII+DEL and Unicode+DEL; real publication is current before, stale after a supported fact edit                                  |

The baseline runs were performed against the exact source with the new regressions in the isolated
PostgreSQL stack. The long History test was not treated as a baseline product failure: it is a
promised-coverage gap, and the expanded case passes the existing projection implementation.

Two discarded broad attempts are retained as harness diagnostics rather than product evidence: one
omitted the repository reference mounts, and another reused exhausted synthetic registration rate
buckets. A later candidate-fixture attempt revealed that 26 `awaiting_upload` rows correctly block a
new upload; those unrelated rows were changed to older failed candidates. The authoritative final
run used a freshly reset automation database and passed `103/103`.

## Final gates

| Gate                                             | Result                                                             |
| ------------------------------------------------ | ------------------------------------------------------------------ |
| focused reparent/revocation + long History       | 2/2 pass in 8.17 s                                                 |
| exact Unicode+DEL PostgreSQL oracle on final SHA | 1/1 pass in 2.20 s                                                 |
| complete media-audit file                        | 20/20 pass                                                         |
| affected audit/Timeline/media/merge/Quick/batch  | 103/103 pass in 97.76 s                                            |
| Ruff format/check                                | 457 files; pass                                                    |
| strict mypy                                      | 174 source files; pass                                             |
| focused Angular                                  | 2 files / 39 tests; pass                                           |
| Angular lint / changed-file Prettier             | pass                                                               |
| RU/EN parity                                     | 3,579 / 3,579                                                      |
| real API/browser                                 | 3/3 pass in 18.6 s                                                 |
| Alembic                                          | sole/current `20261029_0067`; no drift                             |
| fixture cleanup / stack                          | exact verification pass; 10,000/10,000 rows removed; stack stopped |

The full Angular `93 files / 576 tests` and optimized localized web/native builds are inherited from
tested application `53fc200...`, not rerun. A Git content comparison from that application commit to
D.3 contains only the two changed test files under `frontend/`; application code/templates/styles,
dependencies and build configuration are identical. Existing bundle/CSS warnings and hard budgets
therefore remain exactly as reported by D.2.

## Final 10,000-row measurement

| Projection            | Queries | Local latency | Response bytes | Rows |
| --------------------- | ------: | ------------: | -------------: | ---: |
| Images, small control |      12 |    391.211 ms |         31,293 |   25 |
| Images, 10,000 rows   |      12 |    184.020 ms |         31,293 |   25 |
| Needs attention       |      13 |    419.353 ms |         29,440 |   25 |
| History               |       4 |     49.516 ms |         21,661 |   25 |
| Unicode search        |      14 |    233.870 ms |         31,952 |   25 |
| publication=current   |      14 |    445.074 ms |          1,464 |    1 |
| publication=stale     |      13 |    388.897 ms |          1,482 |    1 |
| publication=revoked   |      12 |  1,731.848 ms |          1,465 |    1 |

The exact current/stale/revoked EXPLAIN statements ran in the endpoint-equivalent transaction with
`SET LOCAL jit = off`; each plan returned one actual row. Default/attention/history plans, query
counts and full JSON remain in the evidence archive. The slower revoked filter remains visible for a
later authorized performance gate; no speculative index or optimization was added.

## Browser and visual evidence

The existing real audit spec passed all three scenarios and now explicitly proves API query
arguments, URL/chip/row alignment across Apply/Clear/Back/Forward, incompatible reason/event cleanup
and keyboard focus/Enter activation. Owner/Reviewer/Ordinary/Guest role and privacy assertions
remain active; no mutation request was issued.

No D.3 screenshot was necessary or generated because visible application code is unchanged. This is
intentional, not a visual-PASS claim. D.2's six inspected originals remain the applicable UI
evidence.

## Evidence and stop

Evidence directory:
`artifacts/renovation-2026/R2D2D3-20261029-01/`

It contains final JUnit, Playwright JSON, the complete 10k measurement/plans, cleanup result,
red/green and command/gate summaries, Git/Alembic state and the documentation snapshots. The final
ZIP checksum is recorded after documentation closeout.

Remaining limitations are unchanged: live cursors are not snapshot isolation, predecessor history
is bounded to 12 cursors, mobile filter/header density remains in `R2-UI-003`, and the revoked local
sample is the slowest measured predicate.

Production remains unchanged and `NOT TESTED`. No production migration/access, real Catalogue or
Logo/media mutation, PR, main merge, release, deployment, factory action, R3, R6 or R7 occurred.
Stop after R2D.2D.3.
