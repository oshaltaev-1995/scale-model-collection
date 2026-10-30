# R4A Lifecycle Discovery & Recoverable Removal Contracts

**Date:** 2026-10-30 (Europe/Helsinki)

**Status:** `PASS` for the authorized documentation/source-discovery package

**Policy status:** ADR-R4-001 is `PROPOSED — OWNER DECISION REQUIRED`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3f1` at
`a413214f18c47896f735bf104e9297cb99889d2d`

**Package branch:** `codex/renovation-r4a`

**Alembic:** unchanged sole head `20261030_0068`

## Boundary

R4A reconciles the accepted cumulative R3 checkpoint, maps the exact current lifecycle/removal
implementation and proposes a reviewable R4 policy. The authoritative discovery result is
[R4 Lifecycle and Recoverable Removal Contracts](../design/R4-lifecycle-removal-contracts.md).
The pending decision is
[ADR-R4-001](../adr/ADR-R4-001-recoverable-mistaken-entry-removal.md).

The package changes documentation only. It changes no application source, template, style,
schema, migration, dependency, runtime configuration, API/DTO, test, fixture or data. It starts no
stack and executes no later R4 implementation.

## R3 closeout reconciliation

Independent review accepted R3F.1 and closed the planned functional R3 scope at the exact starting
HEAD. The current programme documents now distinguish that later acceptance from historical local
outcomes:

- R3B, R3C, R3D/R3D.1 and R3E/R3E.1 remain independently accepted at their recorded checkpoints;
- original R3F local `PASS` plus independent `NEEDS FIX` remains historical;
- R3F.1 is independently accepted at cumulative HEAD `a413214...`;
- R3 is functionally accepted only within its approved repository scope;
- R6 presentation/accessibility, native-device acceptance, release-candidate and production gates
  remain open or `NOT TESTED`.

The inherited R3F.1 evidence is backend `8`, focused/full Angular `24/675`, browser `4 + 1`, RU/EN
`3681/3681`, optimized web/native builds, `685.29 kB` initial bundle, `43.03 kB` Analytics chunk and
unchanged sole/current Alembic head `20261030_0068`. Independent review's 16-method control script
is recorded as a bounded source control, not another Angular/browser suite. The accepted evidence
ZIP SHA-256 is `f0e70b676ed1721578c0adfa2f1a10736ba6a0deff7aa978a02170d9854e6f26`.

## Source-verified current behavior

### Reusable mechanisms

- one stable physical-item UUID with owner-qualified composite boundaries;
- independent owned holding role, terminal lifecycle and archive visibility;
- append-only disposition/correction history with one active disposition;
- exact row locks for lifecycle commands;
- a real owner-only Recently Deleted view;
- 30-day deletion timestamps and encrypted exact-generation purge jobs;
- restore before deadline and idempotent stale/already-purged worker outcomes;
- private media retained throughout recovery and removed before final row purge;
- current list/Navigator/Analytics/public/share/Exchange fail-closed deletion predicates;
- Portable v1.3 snapshot and explicit local/server separation.

### Confirmed conflicts and gaps

1. An owned curated or duplicate item cannot enter Recently Deleted. Current constraints and API
   require a terminal disposition plus archive, so correcting a mistaken entry would require a false
   history.
2. The owner timeline includes specialized history but not archive/delete/restore audit actions.
   Audit existence must not be presented as collector-visible chronology.
3. `CollectionItemExchangeOffer` is stored intent, not a physical transfer. No cross-account or
   multi-item exchange transaction aggregate exists.
4. Server Portable restore can copy deletion timestamps into new item IDs without creating the
   corresponding purge job. Existing v1.3 tests do not cover deleted-row recovery generation.
5. Local IndexedDB delete is immediate and has no archive/Recently Deleted/background purge.
   Local Portable import keeps source JSON but does not enforce server deletion state.

## ADR recommendation

Recommend a narrow, explicit `mistaken_entry` policy branch on the existing deletion/recovery
pipeline:

- allow only an exact owned, active, owner-qualified item;
- keep lifecycle and holding role unchanged and do not set archive;
- create no disposition, financial event, transfer or second item;
- reuse deletion timestamps, exact purge job, Recently Deleted, restore and purge;
- broaden the database check only to the coherent owned/unarchived deletion state;
- preserve the current terminal/archive-first path unchanged.

A dedicated removal ledger is viable only if the Owner requires durable collector-visible
remove/restore chronology after restoration or purge. New lifecycle values, fake dispositions,
owned archive and immediate hard delete are rejected.

The Owner still must decide:

1. whether to approve the recommended exception or require the dedicated ledger;
2. whether restore preserves prior visibility/share/Exchange eligibility (recommended) or forces a
   separately specified private/revoked state;
3. whether audit-only history is sufficient (recommended);
4. whether Portable restore creates a fresh 30-day generation/job (recommended);
5. whether immediate local delete remains explicitly separate in the first slice (recommended).

## Recommended first implementation slice

After explicit ADR approval, one bounded R4B vertical slice should add server recoverable removal
for owned curated/duplicate mistakes. It should reuse the current worker, restore, Recently Deleted,
R3 route/dirty/image boundaries and current terminal flow. Its bounded scope includes the exact
constraint migration, explicit purpose/current-state token, repeat/race semantics, public/share/
Exchange and one/selected/All list/Analytics regressions, and safe server Portable deleted-row
restore generation.

The UI should expose one **Remove / Убрать** action, then distinguish **I no longer own it / Модель
больше не у меня** from **I added it by mistake / Я добавил модель по ошибке**. Deadline and
permanent consequences stay visible. Local recovery, cross-account transfer, multi-item exchange,
R5/R6/R7/R8 and production are out.

R4A does not authorize R4B.

## Validation and stop

R4A's proportionate gate is limited to:

- exact Git baseline/upstream/clean preflight and branch creation;
- authoritative source, contract and existing-test inspection;
- Markdown formatting, relative links and cross-document status consistency;
- documentation-only diff verification;
- final local/upstream/remote equality and clean worktree after normal push.

No backend, Angular, browser, optimized build, migration, 10k, screenshot, storage or production
test is executed or claimed. Runtime evidence is inherited only where labelled. OPS-01 remains
active. Stop after the documentation commit and ordinary branch push.
