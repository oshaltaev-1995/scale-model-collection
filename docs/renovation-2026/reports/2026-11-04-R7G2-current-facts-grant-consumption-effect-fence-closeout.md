# R7G.2 current facts, grant consumption and effect-fence closeout — run report

**Run date:** 2026-11-04

**Verdict:** **R7G.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7g2`

**Exact base:** `2a7e73b5bb44f085cad9c50c8779e8b4e61f084c`

**Committed RED:** `9ad5bbc81bac9b4e729399b3879cdbb7a744dd2f`

**Implementation:** `942d1698273a5d32b3d6b5643d47b79a4fdba453`

**Mechanical formatting:** `f5ebd8063c96eca3f44c33e9feac4f4a64ef0904`

**Final tested application/schema:** `dec5f842427d5f50a53c3591a269d9690006ee4e`

**Final documentation SHA:** recorded externally in final Git-state evidence and the handoff; a
commit cannot contain its own SHA.

**Alembic:** sole/current amended unreleased `20261103_0076`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Entry state and independent verdict

Preflight verified the exact R7G.1 documentation SHA, clean tracked worktree, ancestry, upstream
and remote equality before creating `codex/renovation-r7g2`. Independent review's R7G.1
`NEEDS FIX` verdict is retained. Its successful local tests remain historical evidence, but its
current-facts, consumption, clock, Garage, cancellation and formatting claims are not carried
forward as accepted facts.

Remote/branch inspection proved migration `0076` existed only on the independently unaccepted
R7G/R7G.1 lineage and had no shared/non-ephemeral consumer. R7G.2 therefore amended that same
unreleased revision in ordinary new commits, as authorized.

## 2. Committed RED and correction map

The last test-only commit before implementation is exact RED `9ad5bbc...`. Running its complete
new suite against the unchanged R7G.1 implementation produced `34 failed in 54.32s`. A separate
real Garage barrier test failed because the old post-copy replacement was silently deleted.

| Independent finding                          | Correction                                                                            | Final regression                                                                                                  |
| -------------------------------------------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| stale resume/extension facts                 | deterministic current graph lock and recomputation at issue, consume and every effect | item/job/subject/registration/packet/reference/rights/QA/result/media/effect matrix; atomic two-subject rejection |
| revoked/expired session SQL bypass           | PostgreSQL rechecks exact session, grant and current Owner at consumption             | direct-SQL revoked/idle/absolute/grant expiry and role/status/deletion cases                                      |
| issued grant could back executable authority | grant consumed and result-sealed before rows; deferred exact-set invariant            | issued-grant, partial-set and forged worker execution negatives                                                   |
| application-clock authority                  | database clock for validity, deadlines, lease and security transition times           | deterministic skewed app clock plus held storage boundary                                                         |
| unreplaceable invalid grant                  | separate issuance nonce from immutable operation identity                             | exact retry, fresh-auth reissue and old-grant rejection                                                           |
| Garage copy/delete gap                       | version-specific delete only; unsupported provider becomes visible residual           | pre-copy/replacement and post-copy barrier; real Garage retains bytes                                             |
| new terminal cancellation                    | authenticate replay first; new authorization only for planned/executing               | four terminal states, zero-row assertion and direct-SQL negative                                                  |
| trimmed resume manifest                      | original manifest plus strict selected-prior map                                      | completed subject retained/no successor; eligible subjects independently resumable                                |
| false Prettier PASS                          | explicit historical correction plus isolated mechanical commit                        | actual final `npm run format:check` exit `0`                                                                      |

## 3. Authority and execution result

Grant issue and consumption now use the same current graph and fail atomically if any submitted
subject is stale. Exact immutable prior targets still permit idempotent recovery after a missing
object, but they no longer substitute for current item, lineage, rights, QA, media or publication
facts.

The consumed grant is the transaction boundary. It stores its exact result fingerprint before
authorization/event/background insertion. Deferred constraints prove the full multi-subject result
set at commit. PostgreSQL rejects stale session/Owner/grant authority and every authorization that
references a still-issued grant. The worker locks and revalidates that exact consumed grant before
each physical effect and finalization.

The application clock was deliberately skewed in deterministic tests. PostgreSQL time still
prevented an expired lease/deadline from reaching the storage call. No timing-only sleep is used as
the proof.

## 4. Resume, cancellation and Garage outcome

Resume keeps the exact original manifest and operation idempotency. A strict per-registration map
selects only eligible prior events; completed subjects remain in the manifest but never reopen.
Fresh authentication may replace an expired/session-invalid unconsumed grant without changing the
operation. Consumed authority cannot be replaced to re-execute work.

Historical cancellation replay remains stable after terminalization. A first new cancellation of
completed, partial, failed or cancelled work conflicts before an actor/grant/authorization is
created. Transaction ordering is serialized with execution/finalization locks.

The old Garage path was removed. Garage 2.3 supplies no exact immutable version identifier, so the
application does not call unconditional delete after a conditional copy. It records
`atomic_delete_unavailable`, retains the exact object and requires bounded manual recovery. The
real Garage positive campaign proves the replacement remains; the package cleanup then removes
the five deliberately retained synthetic residual objects by their exact keys and verifies zero.

## 5. Schema result

The sole/current head remains `20261103_0076`. The amended migration adds consumption-time
session/Owner/grant checks, original-manifest parity, terminal-cancellation parity, a deferred
complete-result-set constraint and the bounded truthful `planned -> failed` compensation outcome.

Fresh full-chain, predecessor-to-head, empty downgrade/re-upgrade, sole/current/no-drift and six
data-bearing refusal tests pass. No accepted migration through `0075`, production schema or real
data changed. Schema-owner/trigger-disable/`TRUNCATE` resistance and a separate least-privilege DB
role remain unproven and are not claimed.

## 6. Executed gates

| Gate                                              | Result                                            |
| ------------------------------------------------- | ------------------------------------------------- |
| committed R7G.2 RED                               | `34 failed in 54.32s`                             |
| real Garage post-copy RED                         | `1 failed`; old code deleted/reported no error    |
| final R7G/R7G.1/R7G.2 focused                     | `72 passed, 1 explicit S3 opt-in skip in 186.79s` |
| final real Garage effect cases                    | `2 passed in 4.78s`                               |
| cumulative R7B–R7G.2                              | `355 passed in 418.46s`                           |
| manual/public/Quick Publish/campaign              | `86 passed, 2 inherited warnings`                 |
| full backend                                      | `2246 passed, 2 skipped, 2 warnings in 1558.33s`  |
| Ruff format/lint                                  | `529` backend files formatted; checks pass        |
| mypy                                              | no issues in `192` source files                   |
| Alembic full/predecessor/round-trip/drift         | pass; sole/current `0076`                         |
| data-bearing downgrade refusal                    | `6 passed`                                        |
| full Angular                                      | `103` files, `786/786`                            |
| lint / actual Prettier / i18n                     | pass / pass / `3849 EN, 3849 RU`                  |
| optimized web/native                              | pass / pass; initial `693.18 kB`                  |
| Markdown links / secret hygiene / cumulative diff | pass; final ledger                                |

The two full-backend skips are unchanged opt-in Mailpit identity/notification tests. The two
warnings are inherited FastAPI/Starlette HTTP-422 deprecations. Optimized builds retain the
existing initial-bundle warning and component-style warnings, including the two stylesheets at
the unchanged `8.00 kB` error boundary; budgets and optimization were not changed.

R7G.1's Prettier claim is explicitly corrected. On its final source the actual command exited
`1` for the three named inherited files while the archived evidence stopped at “Checking
formatting…”. R7G.2 formatted only those files and the complete final command exits `0`.

## 7. Invariants and privacy

Focused and cumulative suites directly retain zero automatic approve, reject-with-product-effect,
select, suitability, publish or unpublish behavior. Reviewer/service/worker receive no Owner
authority. Manual upload and Quick Publish remain independent. No provider/model/research service
was called, no raster/candidate was created outside synthetic fixtures and the worker uses no
broad storage discovery.

Evidence stores bounded IDs, sanitized hashes and results. It excludes credentials, session
tokens, signed URLs, raw protected object keys, private media, rights evidence and raw worker
payloads. The R7 application path performs no bucket/prefix listing. The package operator listed
only its dedicated `*-test` bucket to prove cleanup and recorded SHA-256 key identities rather
than raw keys.

## 8. Cleanup and limitations

The isolated PostgreSQL database contained zero R7 rows, R7 background jobs and CatalogueMedia
rows after tests. Five intentionally retained Garage residual objects were enumerated in the
package-owned isolated bucket, logged only by exact-key SHA-256, deleted one exact key at a time
and verified at zero. Auxiliary exact test databases, the detached RED worktree, package
containers, volumes and network are removed; package ports are verified free. Unrelated Docker
resources are not touched.

No screenshots are supplied: the only frontend diff is deterministic whitespace formatting and
there is no UI behavior or visual state to accept.

Not tested: production, deployment, release, merge, live provider/model/research, qualified legal
conclusions, R7H pilot, cumulative R7, R8, schema-owner/`TRUNCATE` resistance, separate runtime DB
role, native devices or assistive-technology hardware.

Evidence root and ZIP are listed in
[`R7G2-evidence-index.md`](../evidence/R7G2-evidence-index.md). Independent acceptance remains
pending.

**R7G.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7G.2.
