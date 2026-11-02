# R7C — Provider-neutral candidate registration run report

**Run date:** 2026-11-02

**Status:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r7c`

**Exact base:** `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`

**RED commit:** `a83cc4bd66dcc6102b4165b2f8dec3e780eb1c08`

**Implementation commit:** `96b31e7ccc9d65ff30cb626fff2afde28b9738e6`

**Final tested application/test revision:** `d204ef3506f41a41bbdcfa8098fb6b779bb48d84`

**Alembic:** sole/current `20261102_0073`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Outcome

R7C implements the first executable bridge from the accepted R7 evidence graph to the existing
CatalogueMedia system. An exact already-rendered `prototype_illustration` can be registered only
when its current Owner authority, sealed packet membership, rights, result receipt, raster bytes and
technical/factual QA all still match. The resulting media enters the normal quarantine and ordinary
processing worker. It is not automatically approved, selected, suitable or public.

No generator/provider call, general result-ingress endpoint, frontend, Reviewer mutation,
publication operation or pilot was added. Manual upload remains independent and fully usable.

## 2. Finding → correction → regression map

| Finding at accepted base                                      | Correction                                                                         | Regression evidence                                                             |
| ------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| no candidate-registration executor                            | internal CLI plus one application service                                          | exact-base RED then focused registration success test                           |
| caller authority/storage could otherwise become ambiguous     | fixed `r7-orchestrator`; server-derived actor/grant/IDs/keys; strict CLI allowlist | direct request/CLI allowlist and no-Owner-impersonation tests                   |
| registration facts insufficient for cross-system restart      | additive exact receipt/bytes/key/media/job fields and append-only stage events     | every prepare/copy/commit/cleanup interruption checkpoint                       |
| no exact bridge to normal media processing                    | shared ordinary enqueue helper and service storage namespace                       | real Garage copy, normal worker, three derivatives and pending-review assertion |
| stale rights/Owner/item/packet/QA could outlive authorization | fresh checks before mutation and again under decisive locks                        | revoked Owner, changed item and concurrent mutation tests                       |
| replay/duplicate semantics undefined                          | deterministic identities, exact command fingerprint and item/output uniqueness     | exact replay, changed command, concurrent replay, manual/R7 duplicate tests     |
| PostgreSQL and object storage cannot be atomic                | explicit prepare/copy/verify/commit/cleanup with exact-key compensation            | injected failure/restart/cleanup recovery and zero residual checks              |
| historical `record-candidate --apply` bypass remained         | apply path fenced; dry-run retained                                                | CLI fence unit regression                                                       |

## 3. Authority and mutation boundary

The operator supplies resource identities and expected facts only. The receipt token is read from
`SMC_R7_TEMPORARY_RECEIPT_TOKEN`; `--apply` and the exact confirmation phrase are mandatory. The
service resolves its fixed actor and exact job grant and derives all storage locations.

Allowed mutations are limited to the exact candidate-registration operation/stage evidence, one
normal CatalogueMedia row, one normal processing job and exact quarantine/derivative objects made
by the ordinary worker. The media has `submitter_user_id = NULL`; a service actor is not disguised
as an Owner. The package creates no moderation audit, selection, suitability, item/cohort
publication or public projection.

## 4. Storage and recovery

The decisive database transaction contains media creation, worker enqueue and registration success.
A crash inside it rolls all three back. Storage is handled as an explicit saga: exact source bytes
are receipt-verified, copied to the deterministic quarantine key, verified again, then referenced
by the database transaction. Before commit, stale or failed execution removes only that exact
quarantine object. After commit, temporary-object deletion is an independently retryable cleanup
stage; failure does not mislabel or duplicate the valid candidate.

R7C performs no bucket-prefix cleanup and no general orphan scan. Those remain R7G scope.

## 5. Migration and compatibility

`20261102_0073` succeeds accepted `20261101_0072`. It adds exact R7C execution fields, constraints,
one partial uniqueness rule and append-only stage evidence. Historical rows are not rewritten.
Upgrade, downgrade to `0072`, re-upgrade, fresh-chain upgrade, sole-head/current and no-drift checks
all pass in isolated PostgreSQL.

The manual finalize path now calls the shared enqueue helper but retains its participant namespace
and established API/authorization behavior. The normal processing worker accepts the service
namespace only through the exact R7 payload shape. Existing public projection and Owner-only media
governance remain unchanged.

## 6. Executed validation

| Gate                                         | Result                                                                                                   |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| accepted-base RED                            | 32/32 cases failed at collection because the executor module was absent; committed before implementation |
| focused R7C PostgreSQL/Garage/worker and CLI | `39 passed`                                                                                              |
| cumulative R7 foundation/R7C                 | `173 passed`                                                                                             |
| complete CatalogueMedia integration          | `31 passed`                                                                                              |
| focused manual/public compatibility          | `5 passed`                                                                                               |
| complete backend                             | `2064 passed, 2 skipped, 2 inherited warnings` in 1313.86 s                                              |
| Ruff                                         | 505 Python files formatted; check clean                                                                  |
| mypy                                         | 184 source files; no issues                                                                              |
| Alembic                                      | one head/current `20261102_0073`; no drift; `0073→0072→0073` and fresh chain pass                        |

The first controlling full-suite attempt exposed one group of migration-head assertions still fixed
to `0072`; those assertions were updated to the new sole head rather than weakened. The next full
run exposed three operational restore-smoke constants with the same stale head; those were updated
and the final complete suite was rerun. Both failed logs are retained as evidence.

No frontend changed, so no Angular/build/browser/screenshot campaign was run. No provider or image
generation call was made.

## 7. Evidence and cleanup

Evidence directory:
`artifacts/renovation-2026/R7C-20261102-01/`

Archive:
`artifacts/renovation-2026/R7C-20261102-01.zip`

Archive SHA-256 is recorded outside the archive in
`artifacts/renovation-2026/R7C-20261102-01.zip.sha256` and in the final handoff. This avoids a
circular self-hash.

The evidence contains exact commands and exit statuses, raw RED/focused/full-suite/static/migration
logs, schema and Git snapshots, fixture/storage residual checks, a payload SHA-256 manifest and
archive verification. Synthetic rows and objects are checked by exact package ownership before the
isolated Docker project and its volumes are removed. Production credentials/data are absent.

## 8. Limitations and next gate

- R7C registers only `prototype_illustration`; it is not general media ingestion.
- The temporary receipt is an internal operator handoff, not an HTTP/provider integration.
- General orphan detection, dry-run, broad cancellation/resume and operator recovery remain R7G.
- Reviewer recommendation/Owner UI remains R7F; existing Owner CatalogueMedia workflow is the only
  product-effect path.
- Provider/legal policy beyond the current accepted exact Owner rights disposition remains R7E.
- Production, real data, provider operation, native/browser UI, pilot, release and deployment were
  not tested.

R7D has not started. It requires independent R7C acceptance and separate exact-SHA authorization.

## 9. Verdict

`R7C LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

Independent R7C acceptance remains pending. Production is unchanged, `NOT TESTED` and
`NOT DEPLOYED`.
