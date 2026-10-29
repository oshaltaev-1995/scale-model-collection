# R2D.2D.2 Unicode-Safe Audit, Publication-State Parity & Preserved Filter Context — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local corrective package

**Independent acceptance:** pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2d2` from
`8b053451158a70bd37859f0c4ee696a5ccc5bf3b`

**Backend correction:** `e2f2982f02c78ae507ad245aa6e9eb977c6d8dad`

**Frontend/navigation correction / tested application:**
`53fc20001e8d7b1420c7066d48b53656b0987c0d`

## Result

> **Post-review coverage correction (R2D.2D.3):** the historical D.2 run and its `101/101`
> result are unchanged, but the cohort-history fixture contained only three members (six cohort
> publication/revocation events). Supplying `limit=25` therefore did not prove traversal beyond a
> normal page, and the mixed-feed claim was broader than the evidence. D.3 adds the promised
> 28-member, 140-event mixed and cohort-filtered traversal at page sizes 1, 2 and 25.

R2D.2D.2 closes the six independently confirmed defects while preserving every accepted D.1
correction. SQL filter membership, displayed publication state and the established public projector
now agree for Unicode facts and overlapping historical publication sources. Unicode pagination no
longer throws, and real workspace tabs retain only compatible applied context with truthful
manufacturer normalization.

No migration, public DTO, write endpoint, role expansion, mutation-path change or new persisted
state was needed. The sole Alembic head remains `20261029_0067` and drift check is clean.

## Red/green evidence

New regressions were run against the exact baseline source in a temporary detached worktree while
using only the isolated automation database:

| Case                                         | Baseline evidence                                                                     | Corrected evidence                                                                             |
| -------------------------------------------- | ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| item/derivative Unicode fingerprint mismatch | direct SQL/Python digest inequality; valid Cyrillic publication absent from `current` | PostgreSQL equals the actual Python oracle; current before edit and stale after supported edit |
| cohort fallback attention                    | rejected B appears in `rejected_replacement` despite valid cohort A                   | no reason while A is valid; reason appears after exact cohort revocation                       |
| revoked cohort/current item overlap          | same media returned by both `current` and `revoked`                                   | current only after independent publish; revoked only after later item revoke                   |
| Unicode Next                                 | `InvalidCharacterError` from `btoa` and no page path                                  | UTF-8 round trip retains exact query and predecessor path                                      |
| candidate-filter loss                        | `technical`/`publication` removed on tab transition                                   | both survive Images <-> Attention; `reason` alone clears on exit                               |
| manufacturer-scope loss                      | prefixed maker remains in URL but cannot scope audit request                          | prefix is removed for audit and restored for Models; unsupported group is cleared              |

Raw logs are `logs/red-backend-baseline.log`, `logs/red-frontend-baseline.log`,
`logs/green-backend-corrections.log` and `logs/green-frontend-corrections.log` inside the evidence
archive.

## Backend changes

The audit SQL now has a tested Python-compatible ASCII JSON renderer for the two historical
fingerprint contracts that require it. The media-review expression intentionally remains raw
Unicode. Direct SQL-expression assertions cover the relevant data types rather than comparing with
a second Python emulation.

Effective publication predicates are shared by filters and attention. They validate exact current
item/cohort authority and make current/stale/revoked/historical/never mutually exclusive on static
data. A per-item event takes precedence over older cohort state without deleting cohort History.
Item-wide fallback checks now include valid cohort publication, parent/scope eligibility, exact
selection/decision/checksum, review/rights and thumbnail evidence.

The tied cohort History test now traverses interleaved published/revoked events at page sizes 1, 2
and 25 while retaining unique event identity.

## Frontend and E2E changes

The audit path encodes JSON as UTF-8 bytes before URL-safe Base64 and reverses the operation during
decode. Existing context equality, field/cursor validation, 40,000-character path bound and
12-cursor predecessor window remain enforced.

Workspace view navigation now builds an explicit change-only query patch. Shared search,
manufacturer, series and compatible source stay applied; candidate filters survive only between
candidate views; attention reason and History event are removed where invalid. Models' prefixed
manufacturer representation is normalized to the bare audit UUID and restored on return. Cursor,
page, path, focus, item and batch selection are reset together.

The real walkthrough uses more than 25 matching Cyrillic rows, follows Page 1 -> Page 2 -> exact
workspace -> return -> reload -> Previous, changes tabs in-page, returns to a later History event
for the same media, exercises actual audit-view accessibility, and asserts no mutation request.

## Verification

| Gate                                             | Result                                                                   |
| ------------------------------------------------ | ------------------------------------------------------------------------ |
| exact baseline backend red phase                 | 4 selected / 4 failed as expected                                        |
| exact baseline frontend red phase                | 3 selected / 3 failed as expected; real `InvalidCharacterError` retained |
| corrected case-level green phase                 | backend 4/4; frontend 3/3                                                |
| focused PostgreSQL audit/media                   | 24/24 pass in 34.24 s                                                    |
| affected audit/Timeline/media/merge/Quick/batch  | 101/101 pass in 70.29 s on freshly reset automation DB                   |
| Ruff format/check                                | pass; 457 files formatted/check-clean                                    |
| strict mypy                                      | pass; 174 source files                                                   |
| complete Angular after final application changes | 93 files / 576 tests pass                                                |
| Angular lint / changed-file Prettier             | pass                                                                     |
| RU/EN parity                                     | 3,579 / 3,579                                                            |
| optimized localized web build                    | pass; 668.20 kB initial, 148.03 kB media-review lazy chunk               |
| optimized localized native build                 | pass; same unchanged budgets/optimization                                |
| real isolated API/browser                        | 3/3 pass in 13.8 s; exact fixture cleanup passes                         |
| Alembic                                          | sole/current `20261029_0067`; no upgrade operations detected             |

Two discarded broad-suite attempts are retained as harness diagnostics: the first left the live
worker competing for jobs and omitted reference mounts; the second reused a database whose
intentional red/green runs had exhausted auth rate-limit buckets. Neither was treated as product
evidence. The authoritative affected run used a fresh, migrated automation volume, stopped
application worker and required reference mounts, and passed 101/101.

## Final 10,000-row measurement

| Projection            | Queries | Local latency | Response bytes | Rows |
| --------------------- | ------: | ------------: | -------------: | ---: |
| Images, small control |      12 |    350.822 ms |         31,293 |   25 |
| Images, 10,000 rows   |      12 |    122.416 ms |         31,293 |   25 |
| Needs attention       |      13 |    296.126 ms |         29,440 |   25 |
| History               |       4 |     46.067 ms |         21,661 |   25 |
| Unicode search        |      14 |    183.527 ms |         31,952 |   25 |
| publication=current   |      14 |    326.083 ms |          1,464 |    1 |
| publication=stale     |      13 |    198.828 ms |          1,482 |    1 |
| publication=revoked   |      12 |   1424.028 ms |          1,465 |    1 |

The exact fixture removed all 10,000 synthetic rows and its bounded object set. Query plans and raw
JSON are included. These are local diagnostics, not production latency claims.

## Visual evidence

All six originals were inspected at source resolution:

| Screenshot                                     | Purpose                                      | SHA-256                                                            |
| ---------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------ |
| `01-images-exact-facts-en-light-1440.png`      | desktop exact-media facts and filters        | `23c2c5c468df84d6771256611338288248a25aff1c3d03160c21134a135e47aa` |
| `02-unicode-pagination-return-en-dark-390.png` | Unicode later page/return context on mobile  | `f9b03083703e8570baa2ad3956f1b39af33beb2eca7d6455fd09bc42a6fde7a4` |
| `03-attention-reason-ru-dark-390.png`          | settled RU attention/filter state            | `f599e3cb92f73e416a9099a5e65951361369c4d323e81c381325a74dc64d3d10` |
| `04-same-media-history-return-en-dark-768.png` | exact later History event for the same media | `36e3fbc106124541d28503af11977e03fa6e587f0c4b5629caea3b4e542cd4ac` |
| `05-unavailable-preview-ru-light-320.png`      | readable unavailable-preview fallback        | `8cdd3c6791e7a92db9874b698ec9885b84853d2c99a2ad206ee23f1da9ed1bbb` |
| `06-reviewer-readonly-ru-dark-320.png`         | Reviewer read-only mobile state              | `0b3586fe8893feda5030e6dd2bd53400ad5323682ba01938734d5c51efd07520` |

The captures are purposeful acceptance views, not a Cartesian matrix. Remaining mobile
filter/header density stays in `R2-UI-003` for R6.

## Warnings, limitations and stop

- inherited initial bundle warning: `668.20 kB` versus `500 kB`;
- audit CSS `6.71 kB`; media-review and item workspace remain at `8.00 kB` hard limit;
- live cursors can change membership and are not snapshot isolation;
- bounded predecessor history retains 12 cursors, then truthfully offers First page;
- unsupported Models group scope is cleared rather than approximated;
- revoked-filter plan is the slowest local corrected sample and remains visible for a later
  separately authorized performance gate;
- production remains unchanged and `NOT TESTED`.

Evidence directory:
`artifacts/renovation-2026/R2D2D2-20261029-01/`.
The final sanitized ZIP, documentation SHA, remote equality and clean worktree are recorded after
the documentation commit and normal branch push.

R3, R6, R7 and any subsequent package have not started. Stop after R2D.2D.2.
