# R8A run report — requirements traceability on frozen RC1

**Run date:** 2026-11-08  
**Branch:** `codex/renovation-r8a`  
**Tested candidate:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Verdict:** `R8A LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`  
**Independent acceptance:** pending  
**R8 Phase B:** NOT STARTED  
**Production:** NOT TESTED / NOT DEPLOYED

## 1. Outcome

Phase A accounts for all 152 stable obligation IDs found in the current PRD/Backlog authority:

- 19 PRD directions;
- 33 AUD findings (`AUD9-013` is intentionally unused);
- 17 OWNER addenda;
- 15 R2 corrective IDs;
- 68 R7 findings/mandatory boundaries.

Classification totals reconcile to 152: `11 VERIFIED ON RC1`, `133 INHERITED — APPLICABLE`,
`0 NOT PROVEN`, `0 CONTRADICTED`, `8 DEFERRED BY DECISION`. Deferred rows are the already recorded
physical/native/Safari/optional-polish, production/legal/runtime-role and destructive-rollback
boundaries; none is silently treated as passed.

The detailed PRD-19 matrix separately reconciles one/selected/all scope, all-or-nothing ownership,
50/100 bounds, natural model codes, issue number, date precision, seller, price/currency zero/null,
category identity, Back/Forward and the Navigator acquisition-price versus Analytics purchase-only
distinction. It is a decomposition of `PRD-19`, not extra rows in the denominator.

## 2. Candidate and Git proof

The source repository and remote were inspected before work:

- local and `origin/codex/renovation-rc1` were exactly
  `081f41ea33e1694366652384b61279c0e219fff6`;
- accepted R7I is `aaff1ec9009895071d2b46d8847833de68233568` and is the merge-base/parent-side
  checkpoint; divergence from RC1 was `0/1`;
- RC-PREP's delta from R7I is exactly eight Renovation documentation files;
- no product, backend, frontend, schema, migration, dependency, lockfile or media artifact changed;
- the separate worktree `/Users/olegshaltaev/Code/scale-model-collection-r8a` and branch
  `codex/renovation-r8a` were created directly at the candidate SHA;
- the external full-product acceptance plan was not present and, per authorization, did not block
  Phase A.

Lock hashes match the frozen manifest:

| File | SHA-256 |
| --- | --- |
| `backend/uv.lock` | `9443e5b0f570d4d13cdd1f7d17356fad0b334a7612739d8547e7fbb7e4ad637b` |
| `frontend/package-lock.json` | `bf2f25a89195e37cda7aa8f56e4795f51b4d727ae532267c1ae587adfb07c0de` |
| `frontend/src-tauri/Cargo.lock` | `c996dfcf16cf34dfd30959fda57933158b9876e077aa00dc0648f84277a7c5a7` |

## 3. Actual RC1 executions

One package-owned Docker Compose namespace `smc-r8a` used:

- PostgreSQL database `smc_r8a_test` on host port `55488`;
- Garage bucket `smc-r8a-private-media-test` on host port `13988`;
- Mailpit on host ports `11188/18188`;
- synthetic test identities and objects only.

The backend image was built from exact RC1. A fresh database upgraded through the complete chain to
`20261108_0077`; `alembic heads`, `current` and `check` reported one head/current revision and no
new upgrade operations. The known SQLAlchemy dialect-option warnings from `alembic check` were
retained; the command exited successfully.

### Focused backend seams

`36 passed in 48.17s`, zero failures/errors/skips. The exact JUnit includes:

- Owner/ordinary Catalogue media rights, manual no-factory candidate, private rights boundary,
  safe manual and Quick Publish replacement, merge publication safety;
- single-Collection Navigator, personal media tenant/delete, recovery/purge, mistaken-entry exact
  generations, selected Analytics/Wishlist/ownership bounds;
- Unified Saved, retained/neutral Follow/Followers and Exchange policy;
- R7 text-only/Owner-guided handoff, Reviewer/Owner zero product effects, registration restart and
  exact recovery reconciliation.

### Focused frontend seams

Eight exact RC1 spec files ran twice: the first direct run established `255 passed`; the second
identical run generated JUnit and also reports `255 tests`, zero failures/errors. Covered
Collections, item detail, Analytics, Saved, Catalogue item workspace, media review, R7 review and
PhotoViewer. This is focused route/state/UI evidence, not the full Angular or visual campaign.

`npm ci --ignore-scripts` reported 23 registry advisories (1 low, 18 moderate, 4 high) for the
unchanged lockfile. No audit fix, dependency or lockfile change was authorized. Candidate-wide
dependency/security disposition remains a Phase B/release-gate input rather than an R8A product
change.

## 4. Inherited evidence applicability

For each inherited row, Phase A checked the responsible accepted/corrective SHA, scenario,
environment and later code/schema/UI changes. Important conclusions:

- R1 role/privacy/public entry has no later policy-widening diff;
- R2 manual/Quick/batch/merge/timeline/audit remains the publication boundary used by R7;
- R3/R4/R5 later changes preserve physical identity, private media/finance and social capability
  boundaries;
- cumulative R6 was accepted at documentation SHA `64e208a...`; the contract header's earlier
  pending statement is historical;
- R7H.1 materially changed recovery fingerprints/eligibility and introduced `0077`, so the frozen
  R7I row-8 “unchanged after G.4” sentence is not used;
- R7H/H.2 are the `77` compatibility source; H.3 records focused `81` and full backend `2337/2`;
  P8 is replay/conflict/stale only; restart/cleanup use their separate tests; H.5 proves local
  restore isolation only;
- automated P6 is not a human-operated CLI trial and no live provider/legal decision is inferred.

## 5. Discrepancies and residuals

Five bounded items are carried forward:

1. the stale frozen R7I row-8 applicability sentence (corrected here, frozen source not edited);
2. R6 package-time pending language versus later cumulative acceptance (historical chronology);
3. R7 compatibility/restart/cleanup evidence must keep its separate source attribution;
4. human R7 export→ingress and live-provider/legal work are not the same as automated P6;
5. actual zoom, physical Safari/iPhone/native runtime and VoiceOver/NVDA are not proven by
   200%-equivalent geometry, engine automation or native builds.

The first three are evidence-ledger reconciliation, not current product violations. The latter two
are explicitly Phase B/Owner-environment boundaries. Production facts, Cloud restore, real
versioned object storage and production feature flags remain unknown.

## 6. Documentation-only change boundary

R8A adds/updates only Renovation Markdown and ignored local evidence. It does not change
application/backend/frontend source, migrations/schema, dependencies/locks, tests, budgets,
release tooling, raster/media files or the frozen RC branch. `git diff --check` and the repository
Markdown-link checker pass after the final documentation set.

The exact documentation commit and pushed remote equality are recorded in the final handoff,
because a commit cannot contain its own SHA. The tested application/candidate remains the immutable
RC1 SHA above.

## 7. Cleanup and stop

The `smc-r8a` containers, named volumes and network were removed after the checks; package ports
were verified free. No production, shared development database, real Catalogue/media or user data
was read or mutated. No provider/model/research call was made.

Evidence was snapshotted at documentation commit
`6cd98d55edc8f378d21c4ea5bac0895df2b9e660` into
`artifacts/renovation-2026/R8A-20261108-01-evidence.zip`. Its external SHA-256 is
`a8a41d1e32368fe8bbbd63c82144a72f4b37f83764d4d01656ea7f98e859fdcf`; all 14 payload hashes
were verified after separate extraction. This final report/checksum note is the only intentional
documentation delta after the evidence snapshot; the final pushed documentation SHA is recorded
in the Git handoff and final response.

**R8A LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**  
**INDEPENDENT ACCEPTANCE PENDING**  
**R8B NOT STARTED**  
**PRODUCTION NOT TESTED / NOT DEPLOYED**

