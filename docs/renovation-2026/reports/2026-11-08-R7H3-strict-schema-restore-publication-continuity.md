# R7H.3 strict schema, restore and publication continuity — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7h3`

**Exact base:** `8f3f8491aa2f31b6cbc4734ddb078e2484524473`

**RED:** `b8b44b5f64dba0efcf5902770d05825aff279a5b`

**Operational/restore implementation:** `bf83d6b89f5fa187835b903e50a5f101495839e8`

**A-before-B harness and tested source:** `659ccc7b9ea7a52b72f629493999616f48c0578d`

**Final documentation/branch:** recorded after commit in the archive's `git/final-state.txt` and
the final handoff (a Git commit cannot contain its own SHA)

**Alembic:** unchanged sole/current `20261108_0077`; no drift

**Verdict:** `R7H.3 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Entry and independent disposition

Preflight proved the requested base, local source branch and remote source branch all equal
`8f3f849...`, divergence `0/0`, clean tracked worktree and correct ancestry before creating
`codex/renovation-r7h3`. R7H.2 historical local `PASS` is preserved. Independent review's
`NEEDS FIX` is recorded separately and is the reason for this package.

The diff changes operational/restore scripts, isolated fixture/test code, one Playwright acceptance
spec and Renovation documentation. It changes no `backend/src`, `frontend/src`, Alembic migration,
dependency or lockfile. Migration `0077` remains byte-identical at
`d43dc38292b3d5908ed2a07b5c55b96d638d5b1e0affd140f415bc18552f329f`.

## 2. RED to correction

Commit `b8b44b5...` adds the two required exact-base regressions. They fail `2/2`: the former parser
accepts `0077` plus arbitrary `branch_head`, and the former autonomous graph accepts `0077` whose
declared `0076` parent is absent. Commit `bf83d6b...` makes the database set and literal graph
complete and fail closed; the expanded strict schema/restore contract selection passes `18/18`.

The real repository and disposable PostgreSQL migration run prove one actual `0077` head and no
autogenerate drift. No `0078` is added and `0077` is not amended.

## 3. Actual isolated INFRA-2B restore

The new local adapter used only disposable PostgreSQL, Garage and restic. It created a current
`0077` source and backup, rejected a deliberate `0076` declaration before restore, restored into a
distinct empty database, and checked the declared source, backup metadata and actual restored row
before migration. On the restored copy it verified:

- functions `r7_factual_dossier_fingerprint(uuid)`,
  `r7_packet_evidence_fingerprint(uuid)` and `r7h1_packet_evidence_is_valid(uuid)`;
- enabled trigger `trg_r7_generation_packets_seal_only`;
- validated mode/version/shape constraints; and
- expected immutable-packet rejection inside a rollback transaction, with the row unchanged.

The separate historical path restored a correctly declared `20261103_0076` backup, upgraded it to
`20261108_0077` and preserved its sentinel. P7.6 and P7.13 were then independently repeated with
explicit exit zero. The protected Cloud.ru entry point, `/etc/omaverstas`, production credentials,
real backup/storage and public networks were not used.

## 4. Chronological publication continuity

Commit `659ccc7...` changes only the synthetic real-review harness and E2E assertions. For approve,
reject and tampered scenarios, the fixture first processes A and explicitly creates the ordinary
selection, suitability and independent item-publication checkpoint. It records exact A and public
derivative identities. Only afterward does it construct B's current R7 graph, register B through
the actual service and run the actual worker.

The sanitized ledger proves five ordered checkpoints. Post-review SQL verification reports three
A selections, three suitability decisions and three publications, zero revocations, and no B
selection/suitability/publication. All recorded A snapshots match. The browser obtains the full
public item DTO as Guest and Ordinary, compares the exact allowlist after normalizing only signed
URL and expiry fields, and finds no B job/registration/media identifier.

Playwright is `7 passed / 17 expected project skips`: one read-only accessibility/keyboard test in
each of Chromium, Firefox and WebKit, plus four stateful Chromium tests (role/public DTO, staged
Owner view, explicit review decisions and tamper failure). This is not seven independent
cross-browser executions. Guest protected read is `401`, Ordinary is `403`, and Reviewer Owner
mutation is `403`.

The inherited spec emitted captures of unchanged product UI, but R7H.3 introduces no visual state
and chronology cannot be proved by a screenshot. They are therefore not claimed or included in the
compact archive; the exact ledger, SQL verification and public HTTP responses are the acceptance
evidence. R7H.2 visual evidence remains historical and unmodified.

Two setup invocations were corrected before the acceptance run: the first fixture command omitted
the repository test import path and stopped before database work; the first browser command used a
gateway origin different from the backend's allowed test origin and stopped at login `403` before
business assertions. Neither is counted as an application result. The final isolated fixture and
browser run use the aligned guarded configuration above.

## 5. Executed and inherited gates

| Gate                                 | Result                                                                |
| ------------------------------------ | --------------------------------------------------------------------- |
| exact committed schema RED           | `2 failed` as expected                                                |
| strict schema/shared restore GREEN   | `18 passed`                                                           |
| affected operational/deploy unit     | `44 passed`                                                           |
| actual local INFRA-2B                | pass; current conflict/current restore/R7 behavior/historical upgrade |
| real P7.6 / P7.13                    | pass / pass; explicit exit `0/0`                                      |
| migration data-bearing               | `2 passed`; exact preservation test named below                       |
| focused candidate/review/evidence    | `81 passed`                                                           |
| final full backend                   | `2337 passed`, `2` expected skips, `2` inherited warnings, exit `0`   |
| Ruff changed / mypy                  | pass / `192` source files pass                                        |
| changed E2E Prettier / frontend lint | pass / pass                                                           |
| real browser                         | `7 passed`, `17` expected project skips                               |

The exact data-bearing claim comes from
`test_r7h1_upgrade_preserves_existing_visual_packet_and_defaults`; the second migration test proves
that a nonvisual packet blocks lossy downgrade. Overlapping selections are not added into a false
unique total.

One non-authoritative full-suite invocation omitted the repository automation profile's bounded
Argon2 test settings and was stopped without failures at 18% because its runtime was several times
the established gate. Its entire disposable PostgreSQL/Garage project and volumes were removed.
A second complete invocation exported the whole backend service environment; 97 configuration
tests correctly detected that those global Messaging/Community/public URL/secret variables
overrode the defaults they were testing (`2240 passed, 97 failed, 2 skipped`). That was a harness
configuration failure, not an application result. Its disposable project and volumes were also
removed. The reported final suite starts from another fresh migrated database, carries only the
destructive-test DB/Garage settings plus bounded Argon2 parameters, and is the sole counted full
gate.

Frontend application/templates/styles/translations/dependencies are unchanged. Angular `786/786`,
RU/EN `3849/3849`, full Prettier and optimized web/native builds are inherited from tested R7G.4/
R7H.2 provenance rather than rerun. P1–P8 `8/8` is inherited from frozen rerun source `9588633...`
and was not repeated under the explicit R7H.3 instruction.

## 6. Evidence wording reconciliations

The R7H.2 authority selection's `130` is exactly the collection count of
`test_r7g_recovery` 13, `test_r7g1_recovery` 26, `test_r7g2_recovery` 34,
`test_r7g3_closeout` 47, `test_r7g4_retention` 3 and `test_r7g_recovery_contract` 7. The historical
ledger calls its `140` scope “protected review roles plus R7G–R7G.4”; current collection
reconstructs the ten-case difference as one role matrix, one revoked-Reviewer case, three Reviewer
status/deletion cases, three Owner status/deletion cases and two Owner-handler cases. The raw old
command is not retained, so this is an evidence-backed selector reconciliation, not a claim of
test loss. The full backend suite is the common complete gate.

P7 has a stored synthetic rights-disposition row, but the deliberately incomplete record is not an
engineering or legal conclusion that use is permitted. The primary observed result is
`blocked_before_handoff_and_storage`: no external result, provider/storage effect, candidate or
publication is written. Qualified legal review and live provider terms remain untested.

## 7. Cleanup, archive and limitations

The browser harness deleted `27` exact object keys with zero residuals, removed its database/
containers/volumes/network and left all six ports free. The unsanitized fixture manifest was
deleted before packaging. INFRA-2B, P7.6 and P7.13 removed their own isolated projects and volumes.
The final backend database reached sole/current `20261108_0077`; the suite left zero
`background_jobs` and zero `catalogue_media`. Its package-owned PostgreSQL/Garage containers,
volumes and network were then removed, and ports `55467` and `13967` were verified free. Exact
pre-cleanup and teardown output is recorded in the archive.

Sanitized evidence archive:

- path:
  `artifacts/renovation-2026/R7H3-20261108-01-evidence.zip`;
- SHA-256: external sidecar
  `artifacts/renovation-2026/R7H3-20261108-01-evidence.zip.sha256` and final handoff;
- payload hashes: the archive's `SHA256SUMS` is verified after separate extraction; the exact
  count is recorded in the final handoff.

Explicit limitations:

- production and Cloud.ru restore are `NOT TESTED / NOT DEPLOYED`;
- no live provider/model/research call occurred;
- Garage does not prove immutable version-enabled cloud deletion; inherited fail-closed behavior
  remains;
- no physical/native-device run occurred;
- R7H.3 and cumulative R7H require independent acceptance before a separately authorized R7I.

**Final status:** `R7H.3 LOCAL PASS — cumulative R7H pending independent acceptance`.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
