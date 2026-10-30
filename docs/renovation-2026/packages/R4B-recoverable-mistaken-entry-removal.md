# R4B — Recoverable Mistaken-entry Removal & Portable Recovery Safety

**Date:** 2026-10-30  
**Base:** `6e37cc7c35ad820aa6d9b8efd6ec10ec1649082d`  
**Branch:** `codex/renovation-r4b`  
**Status:** local `PASS`; independent acceptance pending  
**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Adopted contract

R4B implements accepted ADR-R4-001 Option A. An owned curated or duplicate `CollectionItem` may be
removed with purpose `mistaken_entry` without a disposition or archive. It keeps its UUID, holding
role, Collection, private media and attached facts for one 30-day recovery generation. The existing
terminal archived deletion path remains `terminal_archive`.

Both commands are bound to exact item state and a persisted UUID generation. A repeated request for
the current generation is idempotent, while an old remove, restore or purge job cannot act after a
restore/new deletion cycle. Restore is accepted only before the stored deadline. The migration
admits exactly active, terminal-archived deleted and owned-unarchived deleted states; downgrade
refuses while a newly valid owned tombstone exists.

## Implementation

- Alembic `20261030_0069` adds `deletion_generation_id` and replaces only the deletion-state check.
- The API accepts explicit purpose, generation, previous generation and item revision; audit and one
  encrypted purge job are committed with the deletion state.
- The worker validates exact generation, timestamp and coherent purpose before and after storage
  cleanup.
- Portable imports validate deletion coherence. A deleted source becomes one new private item with
  new IDs, one fresh 30-day generation and one matching purge job. Imported rows, job and durable
  restore outcome now share one transaction, closing the prior commit/retry object-loss boundary.
- The item workspace exposes one **Remove / Убрать** decision: real outcome uses the established
  disposition workflow; mistaken entry uses the recoverable path. Recently Deleted distinguishes
  mistaken owned records from former records and shows the deadline. Local-only deletion explicitly
  remains immediate and irreversible on that device.
- In-place restore retains stored visibility/share/Exchange intent, while each projection still
  reapplies its own eligibility, consent and revocation rules. No grant is created or revived.

## Compatibility and exclusions

No lifecycle enum, disposition meaning, money rule, Catalogue media, public DTO, local trash,
transfer engine, collector event store or production data changed. Permanent purge and Wishlist
nullable-link behavior remain the existing implementation. Local recoverable deletion remains a
future Owner decision.

## Acceptance map

| Contract                                                 | Evidence                                                   |
| -------------------------------------------------------- | ---------------------------------------------------------- |
| curated/duplicate remove, repeat, restore and ABA safety | PostgreSQL lifecycle integration tests                     |
| terminal archive/delete/restore and purge                | existing lifecycle path rerun with exact command           |
| Portable fresh generation and commit-boundary retry      | focused real PostgreSQL/Garage integration tests           |
| guided RU/EN Remove and Recently Deleted                 | Angular Router/DOM tests plus isolated real browser        |
| exact stale-generation rejection                         | backend integration and real browser/API assertion         |
| migration                                                | isolated upgrade/downgrade/upgrade, sole head and no drift |

The full executed commands and screenshot hashes are recorded in the R4B run report and bounded
evidence archive. OPS-01 remains active; R4 closeout and later packages are not started.
