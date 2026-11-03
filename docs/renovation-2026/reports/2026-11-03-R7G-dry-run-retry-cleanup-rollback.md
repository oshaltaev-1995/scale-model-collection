# R7G deterministic recovery — run report

**Run date:** 2026-11-03

**Verdict:** **R7G LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

> **Later independent verdict:** `NEEDS FIX`. The local results below remain historical evidence,
> but independent review rejected the fresh-Owner, multi-subject resume, effect-fence/current-lease,
> retry-ceiling, direct-SQL parity, repeatable-snapshot and downgrade-enforcement claims. Their
> bounded correction is reported in
> [`2026-11-03-R7G1-owner-authority-batch-resume-effect-fencing-closeout.md`](2026-11-03-R7G1-owner-authority-batch-resume-effect-fencing-closeout.md).

**Branch:** `codex/renovation-r7g`

**Exact base:** `d0f1a6ddc99753b1821c27969070bc7735a5372b`

**Committed RED:** `d057f092d1c98fd00a866cfcf9b5e7c87d759274`

**Implementation:** `5ddae7f028b9cb33390b64aa8243caf4ad30a835`

**DB-boundary regression:** `90a9085`

**Durability/smoke closeout:** `1584640`, `75381bf`

**Final tested source:** `0f34f39376152ddb05af53086ed29c793d78a36a`

**Final documentation SHA:** recorded in the external Git-state evidence and final handoff because
a commit cannot contain its own SHA truthfully.

**Alembic:** sole/current `20261103_0076`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Entry and reconciliation

The branch was created from exact accepted R7F.1 documentation SHA `d0f1a6d...`; source local,
upstream and remote were equal with divergence `0/0` and a clean tracked worktree. Corrected R7F
and R7F.1 independent `PASS` is recorded without rewriting their historical reports.

The existing R7 cleanup/rollback event headers were insufficient for reconstructing exact target
facts/outcomes after a process or DB/storage boundary. R7G therefore uses one minimal additive
successor rather than JSON/log-only state: exact authorization and target rows are durable,
append-only/transition-fenced and tied to the accepted operation graph.

## 2. RED and implemented result

Committed RED `d057f09...` defines seven strict manifest/plan/target tests. An exact detached run
failed `7/7` because `scale_model_collection.r7_recovery` did not exist. No RED fixture or migration
was left behind.

Implementation `5ddae7f...` adds:

- `r7g-manifest-v1` and byte-canonical `r7g-dry-run-plan-v1`;
- server-enforced read-only dry-run with zero mutation authority;
- internal confirmed operator CLI and no participant HTTP route;
- exact current-Owner authorization, encrypted ordinary-worker dispatch and lease fencing;
- durable per-target cleanup/rollback outcomes and exact residual inventory;
- restart from a proven target boundary, cancellation, fresh resume and three-attempt ceiling;
- exact-key-only storage access, current ownership/product-effect checks and retained history;
- processor/config/Pillow compatibility fingerprint;
- read-only data-bearing rollback preflight and additive schema `0076`.

The final implementation also adds an explicit database-outcome failure after an already-completed
storage delete. The first worker run leaves the exact target durably `deleting`; the retry sees the
same key absent and commits `already_absent`, then completes the remaining exact targets once.

## 3. Manifest and zero-effect proof

Two evaluations of the same manifest return byte-identical canonical plans. The integration proof
records baseline/final R7G counts `cleanup=0`, `targets=0`, `authorizations=0`, `background=0` and
zero storage `put/copy/delete` during dry-run. It performs only four exact reads for the synthetic
candidate. There is no provider/research/render adapter dependency in the service or CLI and the
test stack has no live provider credential/call.

Unknown fields/version, duplicate identity, stale fingerprints, changed idempotent facts and mixed
operation kinds fail closed. Ten subjects are the default maximum, 11–25 need an explicit extended
Owner reference and 26 fails before effects. Dry-run output carries no object reference, credential,
signed URL, private media, raw evidence or prompt and has `mutation_authorization=null`.

## 4. Failure/retry/cancellation matrix

| Boundary                                     | Injected condition                            | Durable observation                                      | Final result                                                         |
| -------------------------------------------- | --------------------------------------------- | -------------------------------------------------------- | -------------------------------------------------------------------- |
| before delete                                | storage outage                                | target remains `deleting`; background retries            | attempt 3 becomes failed; fresh extended authorization completes     |
| after delete, before caller receives success | storage raises after exact delete             | object absent; target `deleting`                         | retry records `already_absent`; other targets delete once            |
| after delete, before DB outcome commit       | target-outcome write raises                   | transaction rolls back to `deleting`; object absent      | retry records `already_absent`; event completes                      |
| two workers                                  | second claim and foreign lease                | second claim none; foreign execute `recovery_lease_lost` | one worker owns the target                                           |
| cancellation                                 | exact cancel authorization before next effect | no storage mutation; event/targets cancelled             | no automatic reopen; fresh resume event required                     |
| attempt ceiling                              | three exact storage failures                  | job dead at `3/3`; event failed                          | separate `extended_attempt` authorization creates a new linked event |
| processor change                             | compatibility fingerprint mismatch            | all targets residual; bytes retained                     | bounded `processor_compatibility_mismatch`                           |
| changed/missing object                       | one changed, one absent                       | changed residual; absent already-absent                  | event partial; unchanged exact targets deleted                       |
| product effect                               | selected media                                | all targets `blocked_current`                            | no object deleted                                                    |
| stale authority                              | Owner role revoked                            | fresh locked check denies                                | no operation/cancel authorization                                    |

No test or production code lists a bucket or discovers neighbours by prefix. An unrecorded synthetic
object remained unchanged in both memory and real Garage runs.

## 5. Cleanup and rollback outcomes

Rejected R7 cleanup deletes the exact original plus recorded derivatives only after matching current
registration/media ownership, processor boundary, checksum, size and type. Completed cleanup sets
`objects_deleted_at`; terminal recommendation/Owner-decision detail remains readable and
non-actionable. Changed bytes remain a residual and prevent the media-level deletion marker.

Rollback was exercised against a real failed R7C registration after storage copy and stale-item
commit prevention. Only the recorded temporary/quarantine targets were removed; an unrecorded
object remained. The registration and immutable evidence stayed readable with its exact failure.
Rollback does not undo Owner decisions or any selection/suitability/publication effect.

Real Garage execution deleted every recorded exact target, returned `StorageNotFound` for each and
left the unrecorded object byte-identical until explicit test cleanup.

## 6. Authority and privacy

No public/operator HTTP route was added. Guest, Ordinary and Reviewer therefore cannot plan,
authorize, cancel or execute through application surfaces. The CLI requires an exact nonzero Owner
ID, explicit `--apply` confirmation and a service-side fresh active/non-deleted Owner/job-owner
check. The worker receives no Owner credential and can execute only an exact authorized event under
its current lease. Existing R7 non-user database allowlists grant no approve/select/suitable/
publish/unpublish operation.

Public DTOs, personal media, Catalogue publication projections and manual upload behavior are
unchanged. The sanitized evidence contains no raw storage keys, credentials, signed URLs, session
tokens, private data, protected prompt or rights-evidence payload.

## 7. Schema and rollback

Fresh upgrade and `0075 → 0076` pass. Empty `0076 → 0075 → 0076` passes, `heads/current` reports
one head and Alembic detects no upgrade operations. Schema `0076` adds only compensation
authorization/target facts and resume linkage; the existing tables and evidence are not rewritten.

Data-bearing downgrade is a separate fail-closed policy, not inferred from the empty round-trip.
A fixture with v2 registration/attribution, retained objects or active compensation returns bounded
reason codes and refuses downgrade while remaining at `0076`. The operational response is to stop
R7 execution, preserve evidence and use a compatible forward fix/application rollback. Automatic
destructive export/delete is not provided.

## 8. Gates

| Gate                                 | Result                                                   |
| ------------------------------------ | -------------------------------------------------------- |
| committed exact RED                  | `7 failed`                                               |
| focused R7G final                    | `20 passed in 38.36s`                                    |
| cumulative R7B–R7G                   | `295 passed in 176.79s`                                  |
| manual/public/Quick Publish/campaign | `67 passed in 50.91s`                                    |
| full backend final                   | `2186 passed, 2 skipped, 2 warnings in 1230.63s`         |
| Ruff                                 | `526` files formatted; all checks passed                 |
| mypy                                 | no issues in `191` source files                          |
| full Angular                         | `103` files, `786/786`                                   |
| lint / i18n                          | pass; `3849/3849`                                        |
| optimized web/native                 | pass; initial `693.18 kB`, media-review lazy `175.00 kB` |
| Alembic                              | fresh/round-trip/current/head/no-drift pass; sole `0076` |

The two backend skips require a Mailpit-enabled integration run and are unchanged. The two warnings
are the inherited FastAPI HTTP-422 deprecation in existing Catalogue tests. Web/native preserve the
existing initial/component budget warnings. Full Prettier exits 1 for three inherited unchanged
files (`r2c2-selective-batch-publication-real-api.spec.ts`, Catalogue workspace HTML and Community
HTML); R7G has no frontend diff and did not rewrite unrelated formatting.

The first complete backend attempt honestly remains in evidence: `2183 passed / 3 failed / 2
skipped`. All three failures were stale `CURRENT_REVISION=0075` constants in operational smoke
scripts. Commit `75381bf...` updates them to `0076`; the focused check passes `3/3` and the final
full execution passes.

## 9. Evidence, cleanup and limitations

Evidence root is `artifacts/renovation-2026/R7G-20261103-01/`; the external ZIP checksum is recorded
beside the archive and in the final handoff. It includes RED/GREEN logs, manifest/plan examples,
zero-effect and failure matrices, migration proof, Git patches/state, exact cleanup output and a
payload SHA-256 manifest. No screenshots were created because there is no frontend/UI change.

The isolated PostgreSQL/Garage project and the separate schema database are removed after evidence
capture. Package-owned fixture rows/objects are exact-test scoped; real Garage tests explicitly
remove their unrecorded sentinel and every recorded target, and Compose volume removal is the final
isolated-state boundary. Other Docker projects are untouched.

Explicitly not tested: production; deployment/release/merge; live provider/model/research; qualified
legal conclusions; R7H pilot; cumulative R7; R8; schema-owner/TRUNCATE resistance; distinct
least-privilege runtime DB role; physical/native devices; assistive-technology hardware.

Independent acceptance remains pending.

**R7G LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7G.
