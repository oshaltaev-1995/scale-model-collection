# R7I cumulative R7 acceptance and R8 handoff — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7i`

**Exact base / frozen tested R7:** `f6427647fd2ba5d1819e0942fedbdba1319895c6`

**R7H.5 application/tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Final documentation SHA:** recorded by the Git closeout and archive; a commit cannot contain its
own SHA

**Alembic:** sole/current `20261108_0077`

**Verdict:** `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`

## 1. Preflight

Local, upstream and remote `codex/renovation-r7h5` equalled the required exact checkpoint
`f642764...`, with divergence `0/0`, correct ancestry and a clean tracked worktree. The R7I branch
was created from that SHA, not from `main` or a moving branch tip.

The Owner-provided acceptance of R7H.5/cumulative R7H at `f642764...` is recorded without changing
the historical R7H–R7H.4 local/independent dispositions. Independent acceptance of whole R7 remains
pending.

## 2. Work performed

R7I inspected the current source, schema, APIs, tests, reports and historical evidence against the
eleven mandatory section 12 rows and section 14. It created one source-complete acceptance matrix
and R8 handoff.

No application, backend, frontend, migration, dependency, lockfile, infrastructure or test harness
file was changed. No database/storage mutation, provider/model/research call, image generation,
production access or release assembly was performed.

## 3. Evidence reconciliation

The following non-overlapping results are retained with their actual provenance rather than summed:

| Evidence boundary                        | Result                                            | Purpose                                                                                      |
| ---------------------------------------- | ------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| fresh P1–P8 at `9588633...`              | `8/8`                                             | lifecycle modes, corrections, cancellation, fallback, rights block and replay/stale behavior |
| R7H.3 full backend at `659ccc7...`       | `2337 passed / 2 expected mail opt-in skips`      | final shared backend compatibility at the later schema/tooling boundary                      |
| R7H.3 browser                            | `7 passed / 17 expected project skips`            | one read-only/keyboard case per Chromium/Firefox/WebKit plus four stateful Chromium cases    |
| R7H.5 directed/isolation/affected        | `8/8`, `23/23`, `56/56`                           | database-client/buildx isolation and current local restore path                              |
| R7G.4 cumulative R7                      | `401 passed / 4 explicit skips`                   | pre-pilot R7B–R7G.4 compatibility                                                            |
| R7G.4 manual/public/Quick/batch/campaign | `86/86`                                           | existing CatalogueMedia workflow compatibility                                               |
| inherited frontend from R7G.3/G.4        | Angular `786/786`; RU/EN `3849/3849`; builds pass | unchanged frontend source and dependencies                                                   |

P5 is cited only for cancellation. Fresh resume/restart evidence comes from
`test_r7g_cancellation_and_fresh_resume_authorization`, the committed-target and database-failure
recovery tests, and candidate-registration prepare/commit restart tests.

P6's `owner_guided_visual_reconstruction` uses real `interactive_file_v1` handling and a
deterministic synthetic local raster. The automated harness, not a human operator, performs the
steps. It is not described as a live generator, licensed conditioning or qualified legal proof.

## 4. Archive and applicability verification

R7I verified archive ZIP integrity, available external sidecars and every internal payload-manifest
entry for R7B.4, R7C, R7D, R7E.1, R7F.1, R7G.3, R7G.4, the R7H rerun, R7H.3 and R7H.5. R7G.3 is
`77/77`; the other payload counts and hashes are in the evidence ledger. The R7H rerun archive had
no historical external sidecar, so R7I records a newly calculated external SHA and does not
misrepresent it as contemporaneous evidence; its internal `26/26` manifest verifies.

Path-level diffs establish that the pilot's R7 domain/frontend/schema/dependency inputs are
unchanged at `f642764...`. Later changes affect restore tooling and acceptance harnesses. Migration
file hashes, dependency-file deltas and frontend path diffs are retained in the evidence package.

## 5. Acceptance conclusion

All mandatory section 12 capabilities and the locally verifiable section 14 criteria converge at
`f642764...`. The explicit independent cumulative R7 decision remains the next external gate. The
package therefore reports local `PASS` and readiness for that review, not an independently accepted
R7 or a release candidate.

The third-party dependency/SBOM set is unchanged from R6; only three internal R7 console entry
points were added to `backend/pyproject.toml`. No lockfile or dependency version changed.

## 6. Residuals passed to R8

- Cloud.ru and production restore/migration/deployment are not tested and remain disabled.
- Real immutable-version object storage is not tested; Garage/unverifiable versioning fails closed.
- No live provider, provider outage/terms campaign, credential path or external research was used.
- Qualified legal review is not replaced by test evidence; unknown/forbidden rights remain blocked.
- The interactive path is harness-driven, not a human-operator acceptance run.
- Optimized native/web builds are not physical-device or assistive-technology evidence.

These limits do not hide an R7 mandatory gap. They define release-candidate checks and decisions
for R8, which remains unstarted and requires separate authorization.

## 7. Evidence and stop

The sanitized R7I ZIP contains the matrix, package/report/index, applicability and archive ledgers,
schema check, documentation validation and exact Git state. It references rather than duplicates
the historical large archives. Its external SHA-256 and post-extraction payload verification are
recorded in the final handoff and evidence index.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. No PR, merge, release candidate,
release, deployment or R8 work occurred.
