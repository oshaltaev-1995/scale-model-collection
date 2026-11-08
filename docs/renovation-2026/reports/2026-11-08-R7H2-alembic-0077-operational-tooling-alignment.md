# R7H.2 Alembic 0077 operational tooling alignment — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7h2`

**Base:** `ba4819925439a3891f6ec6d1fb7e3b9b647f8eff`

**Implementation/tested application:** `3104e947dc8a97dc493da1cf99791b2eacf6e8b9`

**Browser/evidence harness and final tested source:**
`ca19d1fa7d3308f67470bf9cc81d8b523015e6a2`

**Alembic:** unchanged sole/current `20261108_0077`; no drift

**Verdict:** `LOCAL PASS`; independent acceptance pending

## 1. Finding to correction map

| Finding                                                                           | Correction                                                                               | Regression/evidence                                                                           |
| --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Three operational scripts and deploy-safety expected `0076` after additive `0077` | Added one explicit operational-head module and aligned all four consumers                | exact RED `4 failed`; head contract `8 passed`; operational/deploy `26 passed`                |
| Stale/current head could be compared against an implicitly trusted value          | Independent AST migration-graph parser plus strict current-output equality               | zero/multiple/stale repository and wrong/multiple database-current regressions                |
| Conditional rerun stopped before the real UI gate                                 | Reused the existing workspace and strengthened only its synthetic fixture/E2E            | 7 real Playwright passes across Chromium/Firefox/WebKit and six inspected originals           |
| UI evidence did not prove existing publication continuity                         | Seeded published A, staged B, then verified exact rows after approve/reject/tamper paths | each subject: selection 1, suitability 1, publication 1, revocation 0; public media remains A |

No RED commit was necessary: the exact base's existing four tests deterministically reproduced the
accepted blocker. Their raw failing output is retained. The correction commit contains no
application/domain/schema/dependency change.

## 2. Operational execution

P7.6 passed against real isolated PostgreSQL and includes fresh-head migration, the real
`0076 -> 0077` path, backup/restore, schema/data checks and restart/reconnect. P7.13 passed against
isolated PostgreSQL/Garage with an exact pinned restic image: encrypted backup, wrong-key denial,
fresh restore, backend/worker verification and deliberate corruption detection. P7.13 recorded
971250 database bytes, 8 storage objects / 954 bytes and 2.969 seconds restore time; the complete
offline drill took 107.140 seconds.

Docker registry/credential proxy calls initially timed out. Exact official arm64 images were then
loaded through the host registry API and used via a temporary no-credential Docker configuration;
repository source was not changed. Only the final green smoke logs are acceptance evidence.

`infra2b_cloud_restore_drill.py` requires the production-style `/etc/omaverstas` Cloud.ru
configuration and was deliberately not executed. Running it would violate the package's no-cloud,
no-production boundary. Its exact expected-head contract is source/unit tested; cloud restore
behavior remains explicitly `NOT TESTED`.

## 3. Executed gates

| Gate                                       | Result                                       |
| ------------------------------------------ | -------------------------------------------- |
| exact stale-head reproduction              | `4 failed` as expected                       |
| head contract / operational unit           | `8 passed`; `26 passed`                      |
| real P7.6 / P7.13 smoke                    | pass / pass                                  |
| data-bearing migration                     | `2 passed`; fresh/current/head/no-drift pass |
| pilot mode-integrity carry-over            | `3 passed` on real PostgreSQL/Garage         |
| focused R7H series                         | `29 passed`                                  |
| cumulative R7B–R7H.2                       | `436 passed`                                 |
| authority/recovery/retention               | `130 passed`                                 |
| manual/public/Quick Publish/batch/campaign | `77 passed`, 2 warnings                      |
| full backend                               | `2330 passed, 2 skipped, 2 warnings`         |
| Ruff/mypy changed scope                    | pass / 192 source files pass                 |
| real browser                               | `7 passed`, 17 intentional per-project skips |

The two backend skips are mail opt-ins. The two warnings are the inherited FastAPI/Starlette 422
deprecation. Overlapping selections are not summed into a fictitious unique total. Full root Ruff
reports inherited unrelated findings in `infra1_compose_preflight.py`,
`install_production_mailbox.py` and `dev_reset.py`; every changed Python file passes formatting and
check.

Frontend application, templates, styles, translations, dependencies and lockfiles are unchanged.
R7G.4 Angular `786/786`, RU/EN `3849/3849`, lint/Prettier and optimized web/native results are
inherited. The changed Playwright spec passes focused formatting and the real localized browser
journey; a native build remains not a native-device test.

## 4. Browser and publication safety

The browser stack used isolated PostgreSQL, Garage, FastAPI, worker, Angular and Mailpit. The six
settled screenshots cover RU/EN, Light/Dark and 1440/768/390/320 CSS px. Originals were inspected;
there is no horizontal overflow, broken image, role leakage or false public-success presentation.

Before database teardown the three synthetic subjects retained three exact selections, three
suitability decisions and three publications with zero revocations. All 24 exact browser object
keys were removed, the dedicated bucket was removed, and the unsanitized fixture manifest was
deleted. No credential, storage key or private payload is included in the archive.

## 5. Cleanup and limitations

The final package stack had six empty package-owned buckets. The disposable PostgreSQL database
contained only synthetic test rows and head `0077`; its exact compose database/volume boundary was
removed rather than applying broad row deletion. All `smc-r7h2` containers, volumes and network
were removed. Ports 55507, 14007, 11027, 18027, 18127 and 14327 are free. The unrelated
`smc-r7g2-result-audit-postgres` container remains running.

Remaining limitations:

- production and cloud restore are not tested;
- no live provider/model/search/research service is tested or called;
- Garage does not prove immutable S3 version deletion; inherited fail-closed behavior remains;
- real AWS/MinIO versioned cleanup remains outside this package;
- qualified legal review and live provider terms remain outside engineering evidence;
- R7H.2 and cumulative R7H still require independent acceptance before R7I.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
