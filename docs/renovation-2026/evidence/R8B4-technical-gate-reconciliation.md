# R8B4 technical gate reconciliation

Frozen application: `081f41ea33e1694366652384b61279c0e219fff6`.

## Restore and migration

The R8B4 runner created a populated synthetic source on `20261031_0071`, including one account,
private Collection/item/media, one unpublished approved Catalogue media candidate and eight exact
Garage objects. It backed up that source, restored it into an empty target still at 0071 and then
migrated the restored target to sole head `20261108_0077`.

Source, restored-0071 and final-0077 counts matched. All eight objects matched exact key, byte count
and SHA-256. A deliberate extra key and a deliberate missing known derivative were both detected;
after exact repair, reconciliation passed. FastAPI and worker started; the authorized private
Collection/media and public Catalogue projections passed; the synthetic candidate remained
unpublished; the R7 seal trigger was present. The existing local INFRA-2B drill separately passed
current-0077 and historical 0076→0077, including conflicting metadata rejection.

This proves repository-local recovery semantics only. The deployed source revision and production
rollback/forward-fix conditions remain unknown.

## Gate ledger

| Gate                                                    | Result                      | Exact evidence / disposition                                                                              |
| ------------------------------------------------------- | --------------------------- | --------------------------------------------------------------------------------------------------------- |
| backend Ruff format/check + mypy                        | PASS                        | 539 files formatted; Ruff clean; mypy 192 files clean                                                     |
| backend pytest aggregate                                | **FAIL**                    | 2357 passed, 4 skipped, 1 failed; missing `/compose.backup-test.yaml` in the container mount set          |
| failing backend test with exact missing read-only mount | PASS                        | 1 passed; proves the application assertion, but does not make the project gate green                      |
| Alembic current/head/drift                              | PASS                        | sole/current `20261108_0077`; only the two already documented dialect warnings                            |
| Angular unit                                            | PASS                        | 103 files, 786 tests                                                                                      |
| format / lint / RU-EN                                   | PASS                        | Prettier, lint, 3849/3849 parity                                                                          |
| optimized web/native                                    | PASS with warnings          | 693.18 kB initial / 162.10 kB estimated transfer; inherited initial/component warnings, no hard error     |
| standard Playwright                                     | **FAIL**                    | 247 collected: 134 passed, 61 skipped, 52 failed                                                          |
| current targeted journeys                               | inherited accepted evidence | R8B1.1 collector; R8B2.1 public/social/Catalogue/R7; R8B3.1 routes/actions; R8B4 contrast                 |
| P7.13 backup/restore                                    | PASS                        | encrypted DB/object backup, empty restore, private/Catalogue smoke, corruption/missing-object checks      |
| P7.14 deployment safety                                 | PASS, local simulation      | additive upgrade, readiness, worker replacement, rollback/recovery; strict production ready remains false |

### Backend gate cause

`BACKEND_TEST_REPO_MOUNTS` mounts the scripts and several Compose contracts but omits
`compose.backup-test.yaml`. The unit test executes `/scripts/p7_13_backup_restore_smoke.py`; its
repository root therefore resolves to `/` and its expected `/compose.backup-test.yaml` is absent.
Adding that single file as a read-only mount makes the exact test pass. Frozen RC1 was not edited,
so the official aggregate remains nonzero and must be repaired/re-run on a new candidate.

### Standard E2E gate cause and inherited equivalence

The 52 failures span historical mocked phone tests whose selectors/fixtures no longer match the
current R6/R8 shell and workspaces (examples include old item action/photo labels, old card image
markup, the former Appearance select and former Catalogue workspace headings). They are not
declared product failures solely from selector timeouts. Equally, accepted targeted journeys do
not convert a red project gate into green:

- item/photo/local/return behavior is covered by accepted R8B1.1 real-stack stories;
- public/social/Saved/notification/message/Catalogue/R7 behavior is covered by accepted R8B2.1;
- routes, menu/dialog focus and cross-engine interaction are covered by R8B3.1;
- the questioned Dark close control is covered by the R8B4 live state matrix.

The release correction is to modernize the 52 tests against current semantics, retaining useful
behavior assertions, then rerun the whole standard suite on the new candidate.

## What still separates RC1 from a closed-deployment decision

1. Owner authorization of a narrow new candidate for gate-harness and dependency-lock changes.
2. Green full backend and standard E2E gates, plus affected frontend/audit/build regression.
3. Independent acceptance of R8B4 and the corrective candidate.
4. Separate `origin/main` integration and immutable registry publication/scan authorization.
5. Protected-environment backup, digest-pinned deployment, bounded smoke and rollback decision.

No external or production action was performed.
