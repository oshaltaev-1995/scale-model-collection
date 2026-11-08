# RC-PREP — accumulated Renovation RC1

**Date:** 2026-11-08

**Branch:** `codex/renovation-rc1`

**Base:** `aaff1ec9009895071d2b46d8847833de68233568`

**Frozen application/source:** `f6427647fd2ba5d1819e0942fedbdba1319895c6`

**Sole Alembic head:** `20261108_0077`

**Result:** `RC1 PREPARED AND FROZEN — READY FOR SEPARATELY AUTHORIZED R8`

## Preflight and composition

`origin/main` was observed at `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1`; it is the merge-base
and an ancestor of accepted R7I. Local, upstream and remote R7I matched
`aaff1ec9009895071d2b46d8847833de68233568` with divergence `0/0` and a clean tracked worktree.
The RC branch was created directly from that SHA, without merge, rebase or cherry-pick.

R0, all R1 correction endpoints, cumulative R2–R6, both agreed R2B UX polish commits, frozen R7
and R7I are ancestors. The candidate keeps all accepted product code and adds documentation only.
No application, backend, frontend, schema, migration, dependency, lockfile, test harness, raster or
media artifact changed.

## Corrections made to the current ledger

- The R7I matrix now records the real R7H.1 recovery fingerprint/eligibility and migration `0077`
  changes after R7G.4, followed by the fresh R7 compatibility and R7H.3 full-backend evidence.
- It attributes manual/public/Quick Publish/batch/campaign `77 passed` to the R7H rerun/R7H.2, not
  R7H.3. R7H.3 remains `81 passed` focused, `2337 passed / 2 expected skips` full backend, plus
  A-before-B and role/browser evidence.
- It records independent acceptance of cumulative R7 at frozen code `f642764...` and R7I at
  closing documentation `aaff1ec...` without altering historical reports, archives or verdicts.

## Validation performed

- read-only Git lineage, merge-base, ancestry, branch/upstream/remote and diff checks;
- read-only lockfile SHA-256 inventory;
- read-only `uv run alembic heads`, yielding only `20261108_0077 (head)`;
- Markdown formatting/link/path checks and docs-only diff inspection;
- final verification that product/schema/dependency/lockfile diffs are empty.

No backend/frontend/browser/full release gate, database migration, storage action, provider call,
image build, registry action or production check was run. The exact final documentation SHA is
reported in the external handoff because a commit cannot contain its own SHA.

## Prepared R8 handoff

The [RC1 manifest](../release/RC1-accumulated-candidate-manifest.md) fixes the R0–R7/UX lineage,
schema/lockfiles, invitation-only run mode, evidence links and residual limits. It defines Phase A
traceability/authority review followed by Phase B integrated platform acceptance, including a
human-operated official R7 CLI export/return path and proof of zero automatic publication.

R8, production, Cloud.ru restore, live provider/legal work, physical-device/AT acceptance, merge,
tag, release and deployment remain unstarted and unauthorized.

**Production unchanged — NOT TESTED / NOT DEPLOYED.**
