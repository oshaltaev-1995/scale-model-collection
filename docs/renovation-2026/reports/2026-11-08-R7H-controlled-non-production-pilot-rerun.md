# R7H controlled non-production pilot rerun — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7h1-r7h-rerun`

**Frozen R7H.1 application/schema source:** `8848b10b94c35e941add3fec18c45551a81d2607`

**R7H rerun harness/tested source:** `95886331ab1d408ef11c1193f1c3821b120cd0c7`

**Alembic:** sole/current `20261108_0077`

**Verdict:** `NEEDS FIX`; independent acceptance pending

## 1. Entry and isolation

Phase B began only after R7H.1 focused, cumulative, compatibility, static, migration and cleanup
gates were green and the correction checkpoint was frozen. The rerun used fresh Compose project
`smc-r7h-rerun`, PostgreSQL database `smc_r7h_rerun_test`, isolated Garage buckets and package
ports `55497` / `13997`. No historical R7H row/object was reused.

The later `9588633...` commit adds only the deterministic test harness. Application, domain,
migration, dependency, lockfile and frontend source remain identical to `8848b10...`.

## 2. Actual pilot result

Eight fresh synthetic subjects executed the P1–P8 matrix. Five positive cases reached normal
CatalogueMedia processing, Reviewer recommendation and explicit Owner approval. P3/P4 each retain
two exact attempts and immutable correction evidence. P5/P7/P8 stop at their intended fail-closed
boundaries. No case creates a selection, suitability decision, publication or revocation.

The actual machine rows, including packet/identity/result/QA fingerprints and disposable UUIDs,
are extracted from `pilot-p1-p8-final.log` into `matrices/pilot-ledger.jsonl`. The tracked
[`R7H-rerun-pilot-ledger.md`](../evidence/R7H-rerun-pilot-ledger.md) is the sanitized stable view.

An initial uncommitted harness run had three harness-only failures: a successor handoff used the
wrong test actor, one factual finding shape was unnecessarily mandatory, and one assertion matched
an overly broad string. These were corrected only in the test harness before commit `9588633...`;
no application/domain/schema behavior changed. The final eight-subject run is the authoritative
pilot log.

## 3. Evidence truthfulness

- Candidate bytes are deterministic package-owned PNG files and are labelled interactive/manual;
  no provider generation is claimed.
- Licensed P1/P3/P4 use package-owned synthetic Public Domain evidence.
- P2 has a complete dossier and no reference rows/pixels.
- P6 is explicitly Owner-guided, interactive-only, claims no qualified legal review and exposes no
  source URL/pixels to the handoff.
- P7 uses deliberately incomplete legacy rights and is rejected before a storage/provider effect.
- Qualified legal review, live provider terms and external legal conclusions remain untested.

## 4. Executed gates

| Gate                                       | Result                                                              |
| ------------------------------------------ | ------------------------------------------------------------------- |
| P1-P8 rerun harness                        | `8 passed`                                                          |
| focused historical R7H + R7H.1 + rerun     | `29 passed`                                                         |
| cumulative R7B-R7H                         | `436 passed`                                                        |
| authority/recovery/retention               | `140 passed`                                                        |
| manual/public/Quick Publish/batch/campaign | `77 passed`, 2 inherited warnings                                   |
| Ruff format/check and mypy                 | pass; 192 source files typed                                        |
| Alembic                                    | sole/current `20261108_0077`; no drift; 2 known SQLAlchemy warnings |
| single shared full backend suite           | **`4 failed, 2323 passed, 2 skipped`**                              |
| exact blocker reproduction                 | **`4 failed`**                                                      |

Selections overlap and are not summed as unique tests. The four final-suite failures are all the
same contract mismatch: three operational smoke scripts and the deploy-safety expected-head test
still use `20261103_0076`, while the repository graph and isolated database correctly use
`20261108_0077`. This is a real migration/deployment-tooling compatibility defect, not a pilot-data
failure.

The Phase-B contract forbids fixing a newly discovered foundation defect after the R7H.1 source
freeze. Work therefore stopped without a browser run, screenshot claim or frontend mutation. A
separate bounded correction is required before another final-suite/browser closeout.

Frontend application source is unchanged. The accepted R7G.4 Angular `786/786`, RU/EN
`3849/3849`, lint/Prettier and optimized web/native build provenance is inherited. The bounded
Reviewer/Owner browser journey was intentionally not run after the mandatory stop condition; no
UI evidence is claimed for this rerun.

## 5. Cleanup

Before teardown, all R7 tables, Catalogue items/media and background jobs were empty. The final
validated Garage bucket contained `0` objects. A non-final harness attempt had left two objects in
the first, package-exclusive Garage bucket, and the full-suite database retained one synthetic
Tag-lifecycle user/Collection/session. Their exact shared boundary was the disposable
`smc-r7h-rerun` database/Garage volumes; both volumes, both containers and the package network were
removed. Ports `55497`, `13997`, `18107`, `14307`, `11027` and `18027` were verified free. No
shared or production resource was touched.

## 6. Remaining limitations

- Garage has no immutable version IDs; atomic destructive cleanup remains fail closed.
- Real AWS/MinIO versioned deletion is not exercised; deterministic S3 contract tests are used.
- No live provider/model/search/research system is called.
- Owner-guided attestation is not qualified legal review.
- A general generation-job dry-run is not exposed; preflight inventory is distinct from the real
  R7G cleanup/rollback dry-run.
- Operational deploy/restore smoke tooling does not yet track additive Alembic head `0077`; this is
  the blocking defect and requires a separately authorized bounded correction.
- The current R7 Reviewer/Owner browser journey was not executed after the stop condition.
- Production, accumulated candidate, release, deployment, R7I and R8 remain outside authorization.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
