# R4A Lifecycle Discovery & Recoverable Removal Contracts — run report

**Run date:** 2026-10-30 (Europe/Helsinki)

**Verdict:** `PASS` for the authorized documentation/source-discovery package

**Policy status:** ADR-R4-001 remains `PROPOSED — OWNER DECISION REQUIRED`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r4a` from
`a413214f18c47896f735bf104e9297cb99889d2d`

**Alembic:** unchanged sole head `20261030_0068`

## Result

R4A completed the requested source/API/UX discovery and documentation without changing runtime
behavior. The detailed source map, current transition matrix, recovery/compatibility consequences,
collector interaction contract, first-slice contract and acceptance matrix are in
[R4 Lifecycle and Recoverable Removal Contracts](../design/R4-lifecycle-removal-contracts.md).
The package record is
[R4A Lifecycle Discovery](../packages/R4A-lifecycle-discovery-removal-contracts.md), and the pending
decision is
[ADR-R4-001](../adr/ADR-R4-001-recoverable-mistaken-entry-removal.md).

## Accepted checkpoint reconciliation

The current programme summaries now record the Owner-provided independent acceptance of R3F.1 and
the cumulative functional R3 scope at the starting checkpoint. They preserve original R3F local
`PASS`/independent `NEEDS FIX` and correction-package histories rather than rewriting them.

Inherited accepted R3F.1 evidence:

- backend: `6` affected Analytics integration tests plus `2` deterministic resolver controls;
- frontend: `24` focused and `675` full Angular tests;
- browser: `4` existing mocked cases plus `1` real isolated journey;
- localization/builds: RU/EN `3681/3681`, optimized web and native builds;
- sizes: initial `685.29 kB`, Analytics lazy chunk `43.03 kB`;
- schema: sole/current `20261030_0068`, no drift;
- independent review: exact GitHub diff/HEAD, raw evidence, archive checksum/payload manifest, both
  originals and a bounded 16-method control script.

The accepted R3F.1 evidence ZIP SHA-256 is
`f0e70b676ed1721578c0adfa2f1a10736ba6a0deff7aa978a02170d9854e6f26`.

That script is not reported as another Angular or browser suite. R4A did not rerun any R3 gate.

## Inspection performed

R4A inspected the exact-base authoritative product/domain/security/architecture and Renovation
contracts, then the actual implementation and representative existing tests for:

- physical-item creation, owner qualification and holding-role transitions;
- disposition creation, correction/void and concurrency;
- terminal archive/unarchive;
- 30-day soft delete, exact purge intent, restore and worker cleanup;
- owner list, single/selected/All Navigator and Analytics membership;
- private media retention/cleanup and R3 Catalogue fallback boundary;
- public Collection, ShareLink, social and Exchange-offer eligibility;
- Portable v1.3 export/server restore and local IndexedDB import/delete;
- current item/list removal UI and timeline composition.

No inspected test is presented as newly executed.

## Finding → contract → regression map

| Finding                                                        | Contract/recommendation                                                           | Required later evidence                                                                  |
| -------------------------------------------------------------- | --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| owned item cannot be deleted without false disposition/archive | explicit `mistaken_entry` branch on existing recovery pipeline                    | curated/duplicate state matrix, exact owner denial, no disposition, 30-day restore/purge |
| current terminal path is already coherent                      | keep disposition → Former → optional Archive → Delete unchanged                   | existing lifecycle suite plus focused non-regression                                     |
| remove/restore audit is not owner timeline history             | audit-only by default; dedicated ledger only if Owner requires visible chronology | DTO/timeline absence asserted; no fabricated generic events                              |
| list/Analytics/public/share/offer already exclude deleted      | reuse predicates; approve exact restoration policy                                | one/selected/All counts and public/share/offer suppress/restore tests                    |
| media remains until purge                                      | preserve same UUID, primary/order and R3 fallback                                 | real Garage recovery and storage-before-row purge                                        |
| Portable restore copies deleted timestamps without a job       | fresh approved 30-day generation/job or explicit rejection                        | deleted v1.3 restore, old archive compatibility, no orphan expired state                 |
| local delete is immediate                                      | keep separately labelled in first slice; no false server parity                   | local wording/behavior regression; no IndexedDB migration unless separately approved     |
| Exchange offer is intent, not transfer                         | defer cross-account/multi-item transaction contract                               | no fake transfer/multi-item claims in R4B                                                |

## Recommended decision and first slice

The recommended ADR option is the narrow policy exception. It reuses the exact deletion generation,
Recently Deleted, restore and worker purge, while adding only the coherent owned/unarchived deleted
state and an explicit command purpose/current-state token. It does not invent a lifecycle,
disposition, transfer or financial event.

Once approved, the first useful vertical slice is bounded server R4B: backend constraint/API and
Portable generation safety, one progressive RU/EN Remove flow, and focused state/concurrency/
privacy/media/R3 regressions. Local recovery and real transfer aggregates remain separate decisions.

## Validation performed

| Check                                      | Result                                                     |
| ------------------------------------------ | ---------------------------------------------------------- |
| required branch/base                       | pass; exact `a413214f18c47896f735bf104e9297cb99889d2d`     |
| base local/upstream/remote and worktree    | pass; equal, divergence `0/0`, clean before branch         |
| package branch                             | `codex/renovation-r4a` created from exact accepted base    |
| source/contracts/existing-test inspection  | complete for bounded R4A map; no runtime execution claimed |
| runtime/schema/dependency/config/test diff | none                                                       |
| Markdown format/links/status consistency   | checked at closeout                                        |
| Alembic                                    | unchanged sole head `20261030_0068`; no migration run      |
| final branch/upstream/worktree             | recorded in final Git handoff after push                   |

No backend, Angular, Playwright, optimized build, browser, storage, migration, benchmark or
production command was run. No screenshots or evidence archive were required for this docs-only
package.

## Limitations and stop

R4A establishes source-backed contracts; it does not prove future runtime behavior. The proposed
restore-publicity rule, visible-history depth, Portable deleted-row policy and local scope require
Owner decisions. The discovered Portable/local gaps remain unchanged in code.

Production and real user/Catalogue/media data remain unchanged and `NOT TESTED`. No PR, main merge,
release candidate, deployment, cleanup, R4 implementation, R5, R6, R7 or R8 work occurred. Stop
after the normal `codex/renovation-r4a` documentation push.
