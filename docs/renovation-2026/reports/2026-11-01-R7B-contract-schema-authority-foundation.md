# R7B Contract, Schema and Authority Foundation — run report

**Run date:** 2026-11-01

**Verdict:** `R7B LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Release scope:** `R7 INCLUDED BY OWNER DECISION`

**Branch:** `codex/renovation-r7b`

**Exact base:** `4ce9b725dfaf8be7cfd553c61ee88466189d3344`

**Inherited application:** `38f0cf375333045a8d97cb54d44546ca22a42671`

**Implementation commit:** `689fe3b3e3f3bd8697cc26e9e0cbe2c1475ac137`

**Tested application/test SHA:** `ac7b32aa4ee40b6da60a7dd56d38a9a88a467227`

**Final documentation SHA:** the commit containing this report; recorded after commit in the
external evidence metadata and final handoff to avoid a self-referential hash.

**Schema:** sole/current `20261101_0072`; production migration `NOT RUN`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Preflight

The branch was created exactly from accepted R7A documentation SHA
`4ce9b725dfaf8be7cfd553c61ee88466189d3344`. At preflight:

- local/upstream/remote R7A SHAs matched;
- divergence was `0/0`;
- tracked and untracked worktree was clean;
- inherited application `38f0cf3...` was an ancestor;
- repository had one Alembic head, `20261031_0071`;
- no application/schema/dependency R7 implementation already existed.

No reset, rebase, history rewrite or force push was used.

## 2. Implemented behavior

### Schema and state

One additive successor, `20261101_0072`, adds the complete R7B typed foundation: 15 contract
concepts plus supporting actor, packet-reference and transition-audit structures. Four downstream
product-effect concepts continue to use existing CatalogueMedia audit/selection/suitability/
publication tables.

Mutable orchestration rows have exact states, lock versions, idempotency/request fingerprints,
authorization references and audit correlations. Immutable evidence rows reject UPDATE/DELETE.
Database state triggers reject invalid edges, incomplete transition evidence and simultaneous
changes to immutable orchestration facts. All links use restrictive deletion.

### Authority

Typed actor snapshots distinguish real users, the bounded service, bounded worker and recovery
operation. Both PostgreSQL constraints and the Python policy deny unknown identities/operations.
The policy authorizes an exact job/resource/state/version/fingerprint/reference/correlation and
performs authorization before idempotent replay.

Service/worker operation enums contain no moderation, selection, suitability, publish/unpublish,
private-media or personal-Collection operation. External provider metadata is not an application
actor.

### Legacy Reviewer fence

`record_campaign_review(..., apply=True)` now requires an active Owner. Active Reviewer preview
remains read-only. Denial happens before replay lookup or mutation. Historical decisions are
unchanged, and Owner-only compatibility behavior remains available without becoming an R7
recommendation/publication system.

### Publication vocabulary

New R7 state uses no `published` value. A legacy factory `published` row without an existing valid
Catalogue publication checkpoint produces no public projection.

## 3. Red/fix/regression ledger

| Observation                                                                                                           | Correction                                                                       | Final evidence                                                                |
| --------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Reviewer could receive product-effect campaign apply/replay                                                           | active Owner gate moved before replay; Reviewer preview only                     | all four decisions denied with zero mutation; Owner compatibility path passes |
| Typed R7 graph/authority did not exist                                                                                | additive typed models, one migration, exact policy/repository/FSM                | unit and PostgreSQL foundation/migration tests pass                           |
| Mutable row could theoretically be altered outside the repository                                                     | PostgreSQL transition trigger enforces edge/evidence and immutable-fact equality | invalid direct SQL and fact-rewrite regressions fail closed                   |
| Transition replay recognition preceded R7 policy                                                                      | policy now runs before replay recognition                                        | wrong-authority replay regression denied                                      |
| Operational smoke scripts and 13 old tests still named obsolete head `0065`                                           | current-head contracts synchronized to `0072`                                    | full migration suite and deploy-safety tests pass                             |
| Old material-export fixture used superseded Reviewer mutation rights                                                  | fixture uses existing Owner-only approval/suitability contract                   | material export integration passes; production code unchanged                 |
| First direct full-suite command inherited `SMC_S3_MANAGE_BUCKET=true` and produced unrelated deployed-config failures | final suite uses repository `HERMETIC_TEST_ENV` exclusions                       | final full backend gate passes                                                |

The first broad red run produced `74 failed, 1841 passed, 2 skipped`: 60 were environment-induced,
13 were obsolete current-head assertions, and one was the stale material-export role fixture.
Corrected failures remain described in the evidence chronology; they were not removed from the run
record.

## 4. Verification results

| Gate                                            | Result                                                        |
| ----------------------------------------------- | ------------------------------------------------------------- |
| R7 unit tests                                   | `19 passed` before consolidation; included in final suite     |
| focused R7 PostgreSQL + migration               | `11 passed`, then consolidated `30 passed` with unit coverage |
| adjacent factory/media/worker regression        | `18 passed`, `672 deselected`                                 |
| affected migration/config/security/export rerun | `162 passed`                                                  |
| Ruff format                                     | `494 files already formatted`                                 |
| Ruff lint                                       | all checks passed                                             |
| mypy                                            | `182 source files`, no issues                                 |
| fresh upgrade                                   | pass to `20261101_0072`                                       |
| existing `0071→0072`                            | pass; base synthetic row preserved                            |
| downgrade/re-upgrade                            | pass; only R7 tables removed; base row preserved              |
| heads/current/drift                             | sole/current `0072`; no new operations detected               |
| full backend                                    | `1915 passed, 2 skipped, 2 warnings` in `791.58s`             |

The skipped tests are the repository's separately enabled Mailpit delivery checks. Warnings are two
inherited FastAPI 422 deprecations. No frontend test/build was run because R7B changes no frontend,
HTTP presentation contract, route, translation or stylesheet; this is a scoped exclusion, not a
whole-application frontend PASS.

## 5. Migration safety

Migration tests exercise:

- fresh upgrade from an empty isolated database;
- upgrade of a real `0071` schema with a retained synthetic Catalogue row;
- downgrade to `0071` and re-upgrade;
- sole head/current and autogenerate drift;
- typed state, XOR/allowlist, checksum, unique/idempotency and restrictive-FK behavior;
- rollback of invalid direct transitions;
- preservation of non-R7 tables/data on downgrade.

No backfill, historical-row rewrite, broad cascade or production migration occurred.

## 6. Security and privacy result

- Reviewer campaign apply is fail-closed for `approved`, `rejected`, `retry` and
  `deep-research-required`.
- Service/worker/recovery identities are non-user rows with exact database allowlists.
- No Owner token/session or user impersonation primitive was added.
- R7 tables reference global Catalogue items/media only at explicitly typed boundaries; they do not
  reference private `Media` or `CollectionItem`.
- No public/internal R7 HTTP endpoint, storage grant, provider secret, provider call or raster
  operation was added.
- Existing privacy and worker-reliability regressions pass in the full suite.

## 7. Test environment and cleanup

Tests used the isolated Compose project `scale-model-collection-r7b`, PostgreSQL database
`smc_r7b_test`, Garage bucket `smc-r7b-private-media-test` and package-only ports `55437`, `23917`,
`21037` and `28037`. Only synthetic users, Catalogue rows and metadata were created. No raster or
storage candidate object was created by R7B.

The final cleanup ledger is stored in the evidence package and proves zero package-owned rows/
objects, removed package containers/volumes/network and free package ports. A cleanup failure would
change this verdict rather than be hidden.

## 8. Evidence package

Evidence directory:

`artifacts/renovation-2026/R7B-20261101-01/`

Archive and external checksum sidecar:

- `artifacts/renovation-2026/R7B-20261101-01.zip`
- `artifacts/renovation-2026/R7B-20261101-01.zip.sha256`

The ignored package contains raw final command/test/migration logs, preflight and Git metadata,
authority/FSM/cleanup summaries, final tracked-document snapshots, a payload SHA-256/byte-size
manifest and a separate extraction/reverification result. The external ZIP checksum is reported in
the final handoff; it is intentionally not self-embedded in the archive.

## 9. Scope exclusions and limitations

Not tested or implemented in R7B:

- production state, data, migration, credentials or deployment;
- provider/research calls, generation, render or handoff execution;
- raster/object-storage candidate ingress;
- candidate-registration command/transport or media-processing enqueue;
- Reviewer recommendation API/UI;
- executable dry-run/cleanup/rollback and controlled pilot;
- frontend/runtime/native/browser behavior;
- R7C–R7I, accumulated candidate, R8, release or deployment.

Legal/provider terms, extended licence/transformation rules, protected instruction retention and
pilot subjects remain future qualified gates. They do not reopen the Owner's R7 inclusion decision.

## 10. Stop and handoff

R7B stops after normal branch push. Independent acceptance is pending. R7C requires an exact
accepted R7B SHA and separate authorization.

`R7B LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
