# R7B.4 packet sealing, fresh authorization and non-disclosing replay — run report

**Run date:** 2026-11-02 (Europe/Helsinki)

**Local verdict:** `R7B.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b4`

**Base:** `888522b8808464a940ea678cd018dba4c45ebae5`

**Inherited tested application/tests:** `10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`

**RED:** `24638a1eec58a9cad106cfa6609e6804efb4c087`

**Functional implementation:** `261368b07e629c71e581c7c37105239dc36f2af9`

**Final formatted/tested application:** `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`

**Final documentation SHA:** reported in the handoff because this file cannot contain the commit
that first contains itself

**Alembic:** sole/current `20261101_0072`; no drift

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Preflight and migration decision

Preflight verified exact base, ancestry, clean tracked worktree and source-branch local/upstream/
remote equality with divergence `0/0`. The inherited application SHA remains an ancestor. Read-only
repository/Docker inspection found no accepted, deployed, shared or non-ephemeral consumer of the
old `0072` form. No production or manual-development database was accessed.

The isolated Compose project is `scale-model-collection-r7b4`; PostgreSQL uses package port
`55441` and database `smc_r7b4_test`. Garage, Mailpit, backend, worker and provider tooling were not
started. The same unreleased `0072` is corrected in place; no `0073` or history rewrite exists.

## 2. RED and implementation

Committed RED on exact base: `10 failed, 1 passed`. It retains long-lived ORM objects to reproduce
the stale-role and stale-create-replay defects, compares missing/foreign scope results, inserts a
late packet membership, exercises ambiguous rights authority and checks zero UUID parity.

Implementation adds fresh `User` reads, authorization-before-scope/resource/receipt lookup,
refreshed create replay, packet assembly/seal fields and attribution, canonical Python/PostgreSQL
fingerprinting, downstream seal checks, exact Owner rights attribution, zero-UUID triggers and an
honest raw-SQL transaction-retry boundary.

There are no frontend/API/dependency/lockfile changes and no provider, render, raster, storage or
CatalogueMedia operation.

## 3. Executed verification

- R7B.4 focused final: `16 passed`;
- cumulative R7B/R7B.1/R7B.2/R7B.3/R7B.4: `91 passed`;
- focused R7/Reviewer/factory/migration gate: `149 passed`;
- migration fresh/round-trip/no-drift: `2 passed` plus explicit `0072→0071→0072` commands;
- complete backend from the required `backend/` working directory: `2011 passed, 16 skipped, 2`
  inherited FastAPI deprecation warnings;
- backend Ruff format `500` files, Ruff check and mypy `182` source files: pass;
- Markdown links, Prettier and cumulative `git diff --check`: pass;
- Alembic sole head/current/no-drift: `20261101_0072`, no new operations detected;
- exact post-test cleanup inventory: all `18` R7 tables, `catalogue_media` and `background_jobs`
  contain zero rows; Garage/S3 was not started.

One first full-suite invocation from the repository root was invalid because Pydantic loaded the
root `.env`, contaminating unrelated Settings/worker tests. Its raw traceback repeated local
environment values and was removed; a sanitized `99 failed / 1912 passed / 16 skipped` operator-
error record remains. The correctly scoped full gate above ran at the same final application SHA
from `backend/` and is the controlling application evidence.

The deterministic concurrency trace observes SQLSTATE `40P01` for a raw child `UPDATE` racing a
repository parent-first mutation. This is expected characterization, not a successful raw
mutation. PostgreSQL rolls back the victim transaction; direct callers must retry the entire
transaction.

## 4. Executed versus inherited

Executed here: isolated PostgreSQL migration/constraints, repository and direct-SQL R7 foundation
tests, cumulative R7B regression, static Python checks, backend suite, documentation validation and
exact cleanup.

Inherited unchanged: frontend/Angular/browser/localized builds, manual upload behavior and prior
Catalogue publication gates. Not tested: Garage/S3, provider/generator, raster/media ingress,
candidate-registration execution, pilot, production, release or deployment.

## 5. Evidence and cleanup

Evidence root: `artifacts/renovation-2026/R7B4-20261102-01/`.

The final sanitized archive contains raw RED/final logs, commands and exit codes, commit lineage,
source/migration patches, schema snapshot, packet/rights/authorization/concurrency evidence,
inventory with payload SHA-256 values and exact cleanup proof. Its detached ZIP checksum is stored
beside the ZIP rather than inside it.

Cleanup verified zero rows in all `18` R7 tables, zero CatalogueMedia/background-job fixtures and
zero storage objects by construction. Final evidence records removal of only the package-owned
container, volume and network and verifies port `55441` is free. Unrelated Docker projects and
volumes are untouched.

## 6. Limitations and stop

The corrected migration remains unreleased and pending independent acceptance. Unmodelled
qualified-legal/operator decision identities deliberately fail closed until R7E. Raw direct child
UPDATE can deadlock and requires whole-transaction retry; only the repository path claims a fixed
parent-first order. Ordinary DELETE fences do not claim schema-owner or `TRUNCATE` protection.

Independent R7B.4 acceptance is pending. R7C requires separate authorization from the exact
accepted checkpoint and has not started.

`R7B.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
