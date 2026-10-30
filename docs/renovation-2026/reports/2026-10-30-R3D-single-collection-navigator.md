# R3D Single-Collection Navigator — run report

**Run date:** 2026-10-30

**Verdict:** original local repository/package `PASS`; subsequent independent review `NEEDS FIX`;
bounded correction tracked by R3D.1

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3d` from
`6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`

**Tested application code:** `f5d63bdc99725e711e430ccd2e3f21a08c8c8b92`

**Alembic:** sole/current head `20261030_0068`; additive nullable field, no backfill/index

## Disposition and implementation map

Cumulative R3C is independently accepted at the required base. R3D newly authorizes and implements
the optional private personal issue field and currency-qualified Acquisition price semantics. It
then completes the bounded one-owned-Collection Navigator and stops before R3E/R3F.

1. `1a98619` — additive field/migration, owner-private API predicates and sorts, transfer/privacy
   parity, PostgreSQL regressions and guarded 10k performance fixture.
2. `f5d63bd` — canonical Angular state, compact advanced filters/chips/error focus, server/local
   issue editing/transfers, request fencing, RU/EN and real browser harness.
3. The documentation commit follows. Exact final documentation/remote SHA is recorded in evidence
   metadata and the final handoff; published history was not rewritten.

## Implemented behavior

- Inclusive interval-overlap filters preserve historical date precision and distinguish known,
  unknown and missing acquisition/production dates.
- Exact model/issue/seller predicates trim and compare case-insensitively without substring false
  positives; issue `01` remains distinct from `1`.
- Acquisition record, seller and price presence are independent. Zero is present. Gift/exchange/
  other prices participate exactly like purchase prices, but only inside the explicitly selected
  currency.
- Acquisition date, price and seller sorts use null-last deterministic item-ID ties. Existing
  natural model-number ordering and every prior valid filter/sort remain.
- Count and page rows share one predicate set. Owner authorization remains mandatory and image
  projection remains page-bounded/set-wise.
- Applied state is canonical in the URL before the first request. Advanced drafts wait for Apply;
  chips, Clear, Refresh, reload, item return, Back/Forward and legacy return-key precedence are
  covered by Router/component and real browser assertions.
- `issue_number` has server/editor/local/XLSX/readable export/Portable v1.3 parity. It works without
  Catalogue, creates no uniqueness rule, has no inferred backfill and does not enter public DTOs.

## Executed gates

| Gate                                | Result                                                                           |
| ----------------------------------- | -------------------------------------------------------------------------------- |
| backend list/ownership/truth table  | `14/14` pass                                                                     |
| Portable v1.3 integration           | `1/1` pass; issue plus existing photo order/primary/original bytes               |
| public privacy allowlist            | `1/1` pass; issue sentinel absent                                                |
| import/export/domain units          | `63/63` pass                                                                     |
| Ruff / backend format / mypy        | pass / pass (`182` files) / pass (`175` source files)                            |
| focused Angular                     | `5` files / `159/159` pass                                                       |
| full Angular                        | `94` files / `639/639` pass                                                      |
| lint / changed-file Prettier / i18n | pass / pass / `3,658 / 3,658`                                                    |
| real isolated browser               | `1/1` pass using PostgreSQL, Garage, worker, FastAPI and optimized Angular       |
| optimized localized web/native      | pass / pass; `680.55 kB` initial bundle                                          |
| migration                           | downgrade `0068→0067`, old-row preservation, upgrade, one head and no drift pass |
| production/real data                | prohibited; unchanged and `NOT TESTED`                                           |

Backend truth-table records jointly cover standalone/linked copies, duplicate issue values, A2/
A20/suffixes/nulls, `01`/`1`/alphanumeric issues, exact/month/year/range/approximate/unknown/missing
dates, seller trim/case/missing, zero/positive/missing EUR/RUB and non-purchase prices, combined
predicates, both sort directions, ties/page boundaries and malformed/contradictory input.

The real Playwright journey uses actual API writes and reads. Its only controlled timing is a
`600 ms` delay on an obsolete exact-issue list request; the newer request must win. It does not
mock successful list, edit, sort or navigation responses. It also verifies all seven capture
states have no document-width overflow.

## Performance and migration evidence

The 10k fixture kept query count fixed at five across datasets of 100 and 10,000 records; every
response page contained at most 24 rows. Large-dataset
latencies were `13.707–16.906 ms` with approximately `23 kB` page responses. PostgreSQL plans for
price, interval and exact issue completed in `2.937–3.653 ms`; no measured plan justified an index.
The exact fixture owner cascade left `0` users, `0` items and `0` acquisitions.

Migration `20261030_0068` adds only nullable `VARCHAR(64)`. A synthetic row created on `0067`
survived re-upgrade with null issue. The final chain has one head and `alembic check` reports no
drift. Production migration was neither attempted nor authorized.

## Visual review

Seven settled originals were inspected:

1. EN/Light/1440 advanced draft controls;
2. EN/Dark/768 applied date and exact-issue chips with result;
3. RU/Light/390 applied mobile result;
4. RU/Dark/320 currency validation with focused field;
5. RU/Dark/320 no-results/Clear recovery;
6. EN/Light/768 personal issue editor;
7. EN/Dark/1440 acquisition-price table ordering.

The final desktop date group was compacted locally, then the 1440 and 768 originals were
re-inspected. Mobile controls remain single-column with discoverable actions. No screenshot hides
errors or mutations; all are normal viewport captures from the real synthetic journey.

## Warnings and limitations

- Initial bundle is `680.55 kB`, `+2.27 kB` from accepted R3C.2 `678.28 kB`. The inherited 500 kB
  initial warning and existing component-style warnings remain; no error budget was raised or
  failed. The changed Collection page has no component-style budget warning.
- Native evidence is an optimized build, not physical-device acceptance.
- URL traversal is a live paged list, not a frozen snapshot; a legitimate mutation may change
  membership and page count. Page clamping and truthful refresh remain intentional.
- Seller is exact normalized matching, not a new fuzzy taxonomy. There is no FX conversion,
  automatic currency choice, selected multi-Collection scope or selected-scope Analytics.
- The local workspace receives issue-field parity only; R3D does not clone the server Navigator or
  create local/server synchronization.
- No production observation supports runtime/deployment claims.

## Cleanup, evidence and stop

The 10k performance fixture self-cleaned exactly. The browser fixture cleanup completed all `6/6`
known object deletes and removed its fixed synthetic users through exact IDs; a final query found
zero targeted synthetic accounts. No broad bucket prefix or user data was scanned/deleted. The
automation backend, worker, PostgreSQL, Garage and Mailpit containers were stopped; the final
Compose listing is empty.

Ignored evidence root: `artifacts/renovation-2026/R3D-20261030-01/`. It contains raw outputs,
performance JSON and plans, browser metadata, original screenshots and SHA-256 manifests, exact
cleanup and stopped-stack evidence. The sanitized ZIP is assembled after the documentation commit
to bind final Git SHAs.

Production remained unchanged and `NOT TESTED`. No PR, merge, deployment, production migration,
real-data mutation, R3E, R3F, R4, R6 or R7 occurred. Stop after the normal branch push pending
independent acceptance.
