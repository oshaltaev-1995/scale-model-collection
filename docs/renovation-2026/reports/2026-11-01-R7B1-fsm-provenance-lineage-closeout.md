# R7B.1 FSM, provenance and lineage corrective closeout — run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Local verdict:** `R7B.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b1`

**Base:** `b02ba5dc6d87997771d1a1563dab14123179a7f0`

**RED commit:** `ef6348ee0ad87eb6a23bd6ecf0564512a020d31b`

**Tested application/tests:** `82d462900e6ca07334cfacd769bfd4e6f95309dc`

**Final documentation SHA:** final documentation commit reported in the handoff (the report does not
self-reference a commit that contains itself)

**Alembic:** `20261101_0072` is the sole/current head; no drift

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Starting state and independent disposition

Preflight verified the exact R7B documentation base, ancestry, clean tracked worktree and equality of
local/upstream/remote R7B at `0/0` divergence. Independent review's `NEEDS FIX` status is accepted as
the controlling disposition. Original R7B local green results are retained as historical evidence,
not promoted to acceptance.

Read-only environment inspection found no shared/non-ephemeral database depending on the old
unreleased `0072`. Only the package-owned disposable stack had received it. Those volumes were
destroyed before tests against the corrected migration. No production system was accessed.

## 2. Implementation result

Application commit `82d4629…` makes PostgreSQL, Python FSM/policy and repository agree:

- initial-state INSERT triggers cover all eight mutable aggregates;
- one PostgreSQL transition function mirrors every Python edge;
- typed outcomes bind receipt/quarantine/correction/media/compensation facts only on their edges;
- failure/success shapes and terminal immutability are database-enforced;
- accepted correction consumption atomically creates exactly one linked next attempt;
- `correction_required` is terminal for the old attempt;
- URL normalization is structural and retains path/query case;
- lineage triggers reject cross-job/subject/packet/attempt/result/media graphs;
- service/worker operation families remain exact and deny by default;
- the Reviewer legacy product-effect fence remains effective.

No provider/render/generation, raster, storage-ingress, CatalogueMedia-registration executor,
endpoint, frontend, dependency or lockfile change was made. R7C was not started.

## 3. RED and regression evidence

The pre-fix regression commit was executed before implementation. Raw log
`003-initial-red-contract.log` records `6 failed, 1 passed`, reproducing the six required defects.
After correction, `011-red-regressions-green.log` records `21 passed`; the expanded final focused
gate records `50 passed in 17.63s`.

The PostgreSQL coverage includes direct noninitial INSERT denial for each table, exhaustive
Python/SQL state-pair comparison, complete lifecycle edges, typed result atomicity, replay/conflict,
stale version, terminal immutability, exact correction successor cardinality, lineage mismatch
denial and valid Reviewer recommendation. The existing factory integration demonstrates that a
factory-era `published` status is not Catalogue publication.

## 4. Migration evidence

Migration `20261101_0072` was corrected in place because it is unreleased, unaccepted and had no
shared/non-ephemeral consumer. Fresh chain application and the migration integration test cover:

1. empty database through corrected head;
2. `20261031_0071→20261101_0072`;
3. downgrade to `0071`;
4. re-upgrade to `0072`;
5. sole head/current;
6. autogenerate drift check.

Final output is `20261101_0072 (head)` and `No new upgrade operations detected.` No schema `0073`
exists and no production migration ran.

## 5. Gate ledger

| Gate                              | Result                               | Evidence                                                   |
| --------------------------------- | ------------------------------------ | ---------------------------------------------------------- |
| Required RED baseline             | expected fail: `6 failed, 1 passed`  | `logs/003-initial-red-contract.log`                        |
| Corrected RED contract            | `21 passed`                          | `logs/011-red-regressions-green.log`                       |
| Final focused R7/Reviewer/factory | `50 passed`                          | `logs/026-focused-r7b1-final-precommit.log`                |
| Migration round-trip              | `2 passed`                           | `logs/018-migration-roundtrip-preliminary.log`, full suite |
| Full backend                      | `1935 passed, 2 skipped, 2 warnings` | `logs/036-full-backend-final.log`                          |
| Ruff format                       | `496 files already formatted`        | `logs/037-ruff-format-full.log`                            |
| Ruff lint                         | pass                                 | `logs/038-ruff-check-full.log`                             |
| mypy                              | `182 source files`, no issues        | `logs/039-mypy-full.log`                                   |
| Alembic head/current/drift        | sole/current `0072`, no drift        | `logs/040-alembic-head-current-drift-final.log`            |
| Markdown links / Prettier / diff  | pass                                 | final documentation logs in evidence archive               |

The two skips require the separately enabled Mailpit integration switch and are unchanged. The two
warnings are inherited FastAPI/Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecations.

Two operational attempts are deliberately retained and not called final evidence:

- `024` referenced a misspelled test path and collected no tests;
- `025` omitted `SMC_ENVIRONMENT=test`, so destructive-safety guards failed before SQL;
- `027/028` diagnosed a missing `SMC_S3_REGION`; after adding the test-only region, smoke passed;
- `032` was stopped after transient failures in unchanged Community ordering; the exact file then
  passed `8/8`, the stack was destroyed/recreated, and final full run `036` passed all 1935 executed
  tests. No code was changed to hide that transient attempt.

## 6. Cleanup and evidence

The package uses Docker project `scale-model-collection-r7b1`, database `smc_r7b1_test`, bucket
`smc-r7b1-private-media-test` and dedicated ports. Final cleanup verifies zero rows in every R7
table, no synthetic CatalogueMedia, an empty bucket, removal of exact containers/volumes/network and
free ports. Cleanup failure would keep the gate failed and report exact residual identifiers.

Evidence directory:
`artifacts/renovation-2026/R7B1-20261101-01/`

Archive:
`artifacts/renovation-2026/R7B1-20261101-01.zip`

Archive SHA-256 is recorded in the detached
`artifacts/renovation-2026/R7B1-20261101-01.zip.sha256` file and final handoff. It is intentionally
not embedded in a report represented by the evidence inventory, avoiding circular archive identity.

The archive includes command/result logs, RED/final tests, migration output, schema snapshot,
lifecycle/authority/lineage matrices, Git identity, patches, payload manifest, file inventory and
cleanup proof. Its detached checksum is outside the ZIP; archive verification extracts and checks
the payload manifest.

## 7. Residual boundaries

- independent R7B.1 acceptance is pending;
- provider/legal facts, live provider behavior and production state are not tested;
- no external/interactive handoff, result byte ingress or candidate-registration execution exists;
- cleanup/rollback persistence is proven, but its later executable operator workflow remains R7G;
- Reviewer recommendation API/UI remains a later bounded slice;
- no frontend/browser/device/production test is claimed because no such surface changed;
- R7C, pilot, accumulated candidate, R8, release and deployment remain unauthorized.

## 8. Final disposition

`R7B.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
