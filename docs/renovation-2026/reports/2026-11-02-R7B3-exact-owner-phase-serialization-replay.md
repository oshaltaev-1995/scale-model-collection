# R7B.3 exact Owner binding, parent-phase serialization and compound replay — run report

> **R7B.4 correction notice (2026-11-02):** the successful local results below remain historical,
> but independent review found remaining cached-role/create-replay, resource-disclosure,
> packet-membership, rights-authority and raw-SQL lock-order gaps. The bounded R7B.4 package/report
> supersedes those affected conclusions without rewriting this run record.

**Run date:** 2026-11-02 (Europe/Helsinki)

**Local verdict:** `R7B.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b3`

**Base:** `3dca538dd105d4f31959a59c035ef7cb298f1f66`

**Inherited application/tests:** `55946db978be6eca815edcfdb64c3ac7d0af485d`

**RED commit:** `69996c886d5c0644ad0f3bbefef9a45595d6210f`

**Tested implementation:** `10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`

**Final documentation SHA:** reported in the handoff because this report cannot contain the commit
that first contains itself

**Alembic:** sole/current `20261101_0072`; no drift

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Preflight and independent disposition

Preflight verified exact R7B.2 final SHA, ancestry, clean tracked worktree and equality of the source
branch with upstream/remote before creating this branch. Independent review's controlling
dispositions are `R7B NEEDS FIX`, `R7B.1 NEEDS FIX` and `R7B.2 NEEDS FIX`; their local successes
remain historical.

No shared/non-ephemeral old-`0072` consumer was found. Only package-owned PostgreSQL received the
corrected schema. Garage, provider and image tooling were not started. Production was not read.

## 2. Implementation result

Implementation commit `10cf676…` adds current-role actor validation, exact authorized-Owner
binding, the fail-closed parent-phase allowlist, parent-row locking for direct/repository child
mutations, exact job-create replay identity and durable compound correction replay.

The compound replay returns its immutable transition receipt and the one current successor after a
later parent transition without creating a duplicate. New work still requires the current job to
be `running`. Owner and Reviewer snapshots retain historical meaning but cannot authorize new work
after role/status revocation.

No endpoint, UI, dependency, lockfile, provider/generation, raster/storage, CatalogueMedia
registration executor, publication change or pilot is present.

## 3. RED and final evidence

The committed RED test commit is preserved separately. Running the expanded final tests unchanged
against exact base produced `27 failed, 6 passed in 17.64s`. A later identity extension reproduced
the remaining compound gaps as `3 failed, 3 passed`. Final R7B.3-only tests produced `54 passed in
32.01s`; the controlling focused gate produced `118 passed in 65.71s`.

The complete backend suite at the exact implementation SHA produced `1995 passed, 16 skipped, 2
warnings in 918.94s`. The skips are two Mailpit, nine S3 import/export and five S3 destructive-
safety cases that require separately enabled services. The two warnings are inherited FastAPI /
Starlette HTTP 422 deprecations in Catalogue tests.

## 4. Two-session serialization results

Independent PostgreSQL sessions exercise both lock orderings for attempt, handoff, external result,
technical/factual QA, candidate registration, child INSERT and correction consumption:

- parent pause/cancel/completion lock first → child mutation is rejected and leaves no partial
  row, outcome or audit;
- child parent-lock first → child commits atomically, then the parent transition observes the
  committed state;
- duplicate correction consume → one successor and one historical replay;
- cancellation-first correction consume → no successor;
- consume-first → correction, successor and receipt commit together before cancellation.

No deadlock or partial success was observed in the bounded suite. The raw traces retain session
ordering and terminal assertions.

## 5. Migration and static gates

Fresh application, `0071→0072`, downgrade to `0071`, re-upgrade, `heads/current` and autogenerate
drift all pass. Final output remains `20261101_0072 (head)` with no new upgrade operation. Ruff
format/check pass; mypy reports success for 182 source files. Final Markdown links, Prettier and
`git diff --check` are recorded after the documentation commit.

## 6. Evidence and cleanup

Evidence root: `artifacts/renovation-2026/R7B3-20261102-01/`.

It contains raw RED/final logs, source/migration/test patches, schema snapshot, authority/phase/
replay matrices, concurrency traces, Git lineage, exact cleanup proof, inventory and payload
checksums. The detached ZIP checksum is stored beside, not inside, the archive.

The isolated Compose project is `scale-model-collection-r7b3`; PostgreSQL uses package port 55440.
Garage was never started. Final cleanup destroys only the exact test/fresh databases and this
project's container, volume and network, then verifies zero package rows/media/objects and a free
port. Unrelated Docker projects are not touched.

## 7. Scope and limitations

Not executed: frontend/Angular, browser, RU/EN builds, Garage/S3, provider/generation, candidate
registration execution, pilot, production and deployment. These are out of scope rather than
claimed as passes. The ordinary-delete fence still does not protect against a schema owner or
`TRUNCATE`, and a separately proven least-privilege runtime database role remains future work.

Independent R7B.3 acceptance is pending. R7C requires separate authorization from the exact
accepted checkpoint.

## 8. Verdict

`R7B.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
