# R7D evidence index

**Package:** R7D bounded worker and external/interactive handoff

**Run date:** 2026-11-02

**Branch:** `codex/renovation-r7d`

**Accepted base:** `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`

**Tested application:** `fe22f2834c0ca565e63b2c1aceaf95386bf58267`

**Status:** local `PASS`; independent acceptance pending

**Production:** unchanged; `NOT TESTED / NOT DEPLOYED`

## Committed contract and report

- [Package specification](../packages/R7D-bounded-worker-external-interactive-handoff.md)
- [Run report](../reports/2026-11-02-R7D-bounded-worker-external-interactive-handoff.md)
- [ADR-R7-001](../adr/ADR-R7-001-controlled-media-recovery-foundation.md)
- [Controlled recovery contract](../design/R7-controlled-media-recovery-contract.md)

## Local archive

Evidence root:
`artifacts/renovation-2026/R7D-20261102-01/`

Expected closeout artifacts:

- `R7D-20261102-01.zip` — self-contained sanitized evidence archive;
- `R7D-20261102-01.zip.sha256` — external archive digest;
- `payload-sha256.txt` — content hashes for the ZIP payload, excluding itself and the ZIP;
- `inventory.txt` — payload path/size inventory;
- `metadata.txt` — exact Git lineage, tested/final SHAs and environment boundary;
- `command-ledger.md` — commands, outcomes and applicable exit codes;
- `cleanup.log` — exact zero-row/object and Compose/port teardown evidence;
- `git/` — base-to-tested and base-to-final patches plus changed-file inventories;
- `logs/` — raw RED, focused, full backend, static-analysis, migration and documentation logs.

The evidence directory is intentionally ignored by Git. The final branch SHA is written to the
external metadata after the documentation commit; a commit cannot include its own SHA.

## Raw logs

| File                                                               | Meaning                                                               |
| ------------------------------------------------------------------ | --------------------------------------------------------------------- |
| `logs/red-unit.log`, `red-unit.exit`                               | expected missing-module RED baseline                                  |
| `logs/red-integration.log`, `red-integration.exit`                 | expected missing-module RED integration baseline                      |
| `logs/red-r7c-terminal-replay.log`, `red-r7c-terminal-replay.exit` | reproduced terminal-parent replay defect                              |
| `logs/focused-final.log`                                           | R7D unit, PostgreSQL/Garage/worker, corrected R7C and manual fallback |
| `logs/full-unit.log`                                               | complete unit inventory, `1404 passed`                                |
| `logs/full-integration-chunked.log`                                | complete 126-file integration inventory, `685 passed, 2 skipped`      |
| `logs/full-backend-interrupted-monolithic.log`                     | retained interrupted monolithic attempt, not a passing gate           |
| `logs/full-unit-missing-env.log`                                   | retained initial environment mistake, not a passing gate              |
| `logs/full-unit-wrong-path.log`                                    | retained initial path mistake, not a passing gate                     |
| `logs/ruff-format.log`                                             | `509 files already formatted`                                         |
| `logs/ruff-lint.log`                                               | Ruff checks passed                                                    |
| `logs/mypy.log`                                                    | no issues in 186 source files                                         |
| `logs/migration-cycle.log`                                         | fresh/head/current/downgrade/re-upgrade/no-drift evidence             |
| `logs/docs-validation.log`                                         | Prettier, local Markdown links and cumulative diff check              |

## Interpretation boundary

- **Source-confirmed:** provider-positive schema, fixed authority, exact-key derivation, durable
  ingress intent, lease-fenced commit and product-effect fences.
- **Test-confirmed:** deterministic export, negative privacy matrix, no-socket stub, replay/conflict,
  cancellation races, timeout, worker lease recovery, exact Garage object and byte continuity.
- **Stub-confirmed:** adapter behavior only. This is not evidence of a live provider or pilot.
- **Not tested:** production, provider credentials/terms/runtime, production database/storage,
  deployment, R7E–R7I and R8.

No raster or media artifact is committed. No screenshots exist because R7D changes no user-facing
frontend surface.
