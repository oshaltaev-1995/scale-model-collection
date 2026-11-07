# R7G.3 commit-time authority and versioned-storage closeout — run report

**Run:** 2026-11-07 through 2026-11-08 (Europe/Helsinki)

**Verdict:** **R7G.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7g3`

**Exact base:** `56d1e7127103a7b335d399868e41dbb3a7e2e41f`

**Inherited tested application:** `dec5f842427d5f50a53c3591a269d9690006ee4e`

**Committed RED:** `2c8b57b4c8cd96fc2f58de355af169a21cbcd0f4`

**Implementation:** `403be669ab28fd23127a6153ae248608aec4ec38`

**Final tested application/schema/tests:** `5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Final documentation SHA:** recorded externally in final Git-state evidence and the handoff; a
commit cannot contain its own SHA.

**Alembic:** sole/current amended unreleased `20261103_0076`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Entry state and RED-first evidence

Preflight verified exact R7G.2 documentation base, clean tracked worktree, ancestry and
local/remote equality before creating `codex/renovation-r7g3`. Independent review's R7G.2
non-acceptance is retained without erasing its authentic successful evidence.

The test-only commit `2c8b57b...` ran against the unchanged R7G.2 application and produced
`22 failed, 10 passed in 35.51s`. It deterministically reproduced the commit-after-revocation and
commit-after-role-removal defect, full-manifest narrowing, forged deferred result sets and unsafe
literal-null storage version handling before implementation changed.

## 2. Finding → correction → regression

| Finding                                                | Correction                                                                                             | Regression evidence                                                                                                        |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| immediate authority could outlive session/Owner change | grant → issuing session → Owner lock order, repeated deferred authority check and DB commit-time clock | real PostgreSQL barriers for A-first/B-first across revocation, role/status/deletion, idle/absolute/grant expiry           |
| resume validated only selected subjects                | full original-manifest lock/revalidation; selected map controls effects only                           | completed unselected A + selected B; independent lineage, current facts, rights/QA and cleanup mutations reject atomically |
| stored result fingerprint and job link were forgeable  | PostgreSQL-canonical result map/reference/fingerprint and exact immutable R7 background payload        | forged fingerprint/IDs/job/kind/payload/maps plus extra/missing/substituted rows reject no later than commit               |
| `VersionId="null"` could delete mutable bytes          | require non-null immutable ID + bucket `Enabled`; exact-key postcondition                              | null variants, missing/empty, suspended/disabled, enabled delete, old/new/concurrent exact-key visibility                  |

The two-session trace contains explicit `A_FIRST`, `B_FIRST` and `EXPIRY` markers. In A-first,
the authority locks block revocation until authority commits; revocation then linearizes after it.
In B-first, the invalidation commits and consumption is rejected. Expiry crossing between body and
commit is rejected using `clock_timestamp()`. The suite completed without a deadlock and checks
zero partial grant/result/event/background rows after every rejected transaction.

## 3. Exact result and background authority

R7 recovery jobs now have a dedicated allowlisted `r7_authority_payload`; non-R7 job payloads are
unchanged. The exact payload is derived from the consumed grant's canonical result identity map
and binds grant, manifest, registration, event, authorization, action, job kind and result
reference. Database constraints make it durable, immutable and non-deletable while part of the
sealed operation.

One cumulative compatibility assertion initially failed because the old durable-table test
registry did not include `background_jobs`. No runtime failure was found. Commit `5effca2...`
updates that exact registry, after which the complete cumulative R7 suite passes. The intermediate
failure is retained in evidence rather than hidden.

## 4. Storage configurations actually exercised

- **Real Garage 2.3-compatible isolated object storage:** no provider-native immutable version is
  available; cleanup fails closed as `atomic_delete_unavailable` and retains the exact object.
- **Deterministic S3-compatible adapter, versioning Enabled:** immutable exact-version deletion is
  issued, followed by exact-key `HEAD`; deletion succeeds only when the key no longer resolves.
- **Deterministic S3-compatible adapter, versioning Suspended/Disabled:** no destructive delete is
  issued.
- **Deterministic concurrent/older/newer-version cases:** any object still resolving at the exact
  key becomes a retained residual and the cleanup is not completed.

No live AWS, MinIO or generation provider was contacted. The enabled/suspended S3 cases are
contract tests, not claims about a deployed external service.

## 5. Schema result

The sole/current head remains `20261103_0076`. It is amended in place because remote ancestry and
programme records show it only on independently unaccepted R7G-series work branches, with no
shared/non-ephemeral consumer and no production migration. The amended head adds exact background
authority, canonical result identity/fingerprints and deferred commit-time session/Owner/grant
enforcement.

Fresh full-chain, predecessor upgrade, empty downgrade/re-upgrade, `heads`, `current`, no-drift and
data-bearing downgrade checks pass. The contract still does not claim protection from a schema
owner disabling triggers or using `TRUNCATE`, nor a separately proven least-privilege runtime DB
role.

## 6. Executed gates

| Gate                                      | Result                                              |
| ----------------------------------------- | --------------------------------------------------- |
| committed R7G.3 RED                       | `22 failed, 10 passed in 35.51s`                    |
| final R7G–R7G.3 focused                   | `119 passed, 1 explicit S3 opt-in skip in 259.95s`  |
| deterministic PostgreSQL ordering subset  | `15 passed, 32 deselected in 27.52s`                |
| real Garage fail-closed                   | `1 passed in 3.99s`                                 |
| deterministic S3 version contract         | `12 passed, 35 deselected in 0.12s`                 |
| cumulative R7B–R7G.3                      | `398 passed, 4 explicit S3 opt-in skips in 541.64s` |
| manual/public/Quick Publish/campaign      | `86 passed, 2 inherited warnings in 124.74s`        |
| full backend                              | `2275 passed, 20 skipped, 2 warnings in 1584.32s`   |
| Ruff format/lint                          | `530` backend files already formatted; lint passes  |
| mypy                                      | no issues in `192` source files                     |
| Alembic full/predecessor/round-trip/drift | pass; sole/current `0076`                           |
| data-bearing downgrade                    | `5 passed in 21.60s`                                |
| full Angular                              | `103` files, `786/786`                              |
| lint / genuine Prettier / i18n            | pass / pass / `3849 EN, 3849 RU`                    |
| optimized web/native                      | pass / pass; initial `693.18 kB`                    |

The 20 backend skips are explicit optional integration/provider tests, including Mail and
destructive S3 campaigns. The two warnings are inherited Starlette HTTP-422 deprecations. Builds
retain the pre-existing initial-bundle and component-style warnings; budgets and optimization are
unchanged. There is no frontend application diff.

Two nonfinal harness mistakes are preserved in evidence: one PostgreSQL trace invocation supplied
an invalid AES test key, and one full-backend invocation exported a direct secret that conflicted
with secret-file tests. Both failed before demonstrating a product defect. Corrected minimal-env
runs and the final complete gates pass; the failures and their exact exit states remain in the
ledger.

## 7. Cleanup, privacy and limitations

The package used isolated PostgreSQL databases, a dedicated Garage test bucket and package-owned
Docker resources. Final evidence records exact zero R7/CatalogueMedia/background-job rows, exact
key-hash storage reconciliation, removal of package databases/objects/containers/volumes/network
and free package ports. Unrelated Docker resources are not touched.

Evidence contains no credentials, private production data, raw protected object keys, signed
URLs, rights evidence, session tokens or opaque worker payloads. No screenshots are supplied
because this package changes no rendered UI.

Not tested: production, deployment, release, merge, live provider/model/research calls, real
external version-enabled/suspended S3 service, qualified legal conclusions, R7H pilot, R7I,
R8, schema-owner/disabled-trigger/`TRUNCATE` resistance, separately proven least-privilege runtime
DB role, native devices or assistive-technology hardware.

Evidence root and ZIP are listed in
[`R7G3-evidence-index.md`](../evidence/R7G3-evidence-index.md). Independent acceptance remains
pending.

**R7G.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7G.3.
