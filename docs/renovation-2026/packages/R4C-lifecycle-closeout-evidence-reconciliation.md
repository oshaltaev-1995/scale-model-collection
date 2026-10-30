# R4C — Lifecycle Closeout & Evidence Reconciliation

**Date:** 2026-10-31 (Europe/Helsinki)

**Status:** documentation/source-review local `PASS`; independent acceptance pending

**Base:** `codex/renovation-r4b3` at
`137776238ab4e5b88c3a98e57994c406ca7a5776`

**Branch:** `codex/renovation-r4c`

**Accepted backend implementation:** `7471f434d361ec2d6f9a47d41c27e481a84f9f59`

**Inherited frontend / browser harness:**
`28f01906769a52f584df429f52300e00bc7c16cd` /
`452ba17ac9cb7fe70ea89dc77fde1d850cb14bd3`

**Alembic:** unchanged sole head `20261030_0069`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R4C is a bounded documentation and read-only source/evidence reconciliation. It changes no runtime
code, tests, schema, migration, dependency, style, translation, data or infrastructure. It starts no
database, application stack, browser, build, benchmark, release gate or deployment.

The current capability/evidence matrix is maintained in
[R4 Lifecycle and Recoverable Removal Contracts](../design/R4-lifecycle-removal-contracts.md).
R4C preserves the R4A discovery rationale and every historical package/report rather than
rewriting an earlier local `PASS` as an independent pass.

## Accepted corrected R4B chain

Independent review accepts R4B.3 and the corrected cumulative R4B slice at the exact base:

| Historical package disposition              | Independent finding                                                                                                                                                  | Later accepted closure                                                                                                                             |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| R4B local `PASS`, independent `NEEDS FIX`   | overlapping Portable attempts shared keys; list callbacks crossed navigation; a retained historical deletion generation could reach uncontrolled uniqueness conflict | R4B.1 adds attempt-owned keys/reference-aware cleanup, navigation/lifetime fencing, response-first list adoption and stable generation-reuse `409` |
| R4B.1 local `PASS`, independent `NEEDS FIX` | lease-loss cancellation could bypass cleanup and a blocking `to_thread` `PUT` could complete after deletion                                                          | R4B.2 shields/settles the real write, propagates cancellation and retains exact retry/deferred identity                                            |
| R4B.2 local `PASS`, independent `NEEDS FIX` | cleanup could run while the shielded SQLAlchemy transaction exit was still committing adopted keys                                                                   | R4B.3 gives adoption its own task and waits for conclusive commit/rollback; an unknown outcome retains exact keys for deferred reconciliation      |
| R4B.3 local `PASS`                          | no remaining accepted-scope defect                                                                                                                                   | independent `PASS` at `1377762...`; cumulative corrected R4B accepted                                                                              |

The independently accepted evidence remains separated by provenance:

- **direct R4B.3:** real PostgreSQL/Garage red race (`1 failed`, cleanup first, four committed
  objects absent), corrected adoption cases `3/3`, all cancellation boundaries `8/8`, and one
  unique final selector run `26/26` at backend `7471f43...`;
- **direct static/schema evidence:** Ruff format/check for `470` files, strict mypy for `177`
  sources, sole/current Alembic `20261030_0069`, no drift, and exact per-test object cleanup;
- **inherited unchanged frontend:** Angular `683/683`, RU/EN `3,697/3,697`, optimized web/native
  builds and `685.73 kB` initial bundle at `28f0190...`;
- **inherited unchanged browser/visual evidence:** real isolated browser `1/1` plus the two settled
  Dark confirmation originals at harness `452ba17...`;
- **R4C source inspection only:** current lifecycle and Exchange routes/actions; no new runtime
  result is inferred from inspection.

Focused reruns are not added together as unique test totals.

## Current capability disposition

The reconciled matrix confirms the agreed R4B behavior:

- real sale/exchange/gift/loss/disposal dispositions and correction/void;
- terminal archive/unarchive and unchanged archive-first terminal deletion;
- truthful owned curated/duplicate mistaken-entry removal;
- exact-generation, same-UUID recovery before deadline and exact final purge/storage retry;
- retention of personal photos, primary/order, history and dependent private facts during recovery;
- coherent item/list/Recently Deleted actions and confirmed-mutation continuity;
- one/selected/All Navigator and Analytics membership with unchanged money/currency meaning;
- current-state public, ShareLink and Exchange suppression/restoration gates;
- Portable new-ID private copy, fresh generation/job and accepted cancellation/adoption fencing;
- immediate, truthfully irreversible local/offline deletion as the approved R4B distinction.

Recoverable local deletion remains a separate unapproved product decision. Negotiated
account-to-account or multi-item transfer remains a distinct absent aggregate, not a hidden R4B
feature. Abrupt process/host loss during in-memory deferred reconciliation remains an accepted
bounded Portable limitation with exact operational identity; it does not reopen normal cancellation.

## AUD9-012

Disposition **B — implemented capabilities, specific observation unverified**.

R0 deliberately retained the private Role UX archive outside Git and indexed it by SHA-256 only.
The normalized `AUD9-012` row says an expected Exchange action was absent but does not preserve the
route, actor, lifecycle/profile/capability state or which action was intended. Current source and
existing evidence distinguish:

- record the owner's physical item as exchanged: item detail → Remove → no longer owned → Exchange;
- offer an owned item: item detail → Available for exchange;
- discover/contact: eligible offer on Catalogue detail, PublicProfile or PublicItem → Propose
  exchange, subject to authenticated non-owner, active profile and messaging availability;
- negotiate/transfer between accounts or multiple items: not implemented and explicitly outside
  X3b/I1 and agreed R4.

Those current capabilities do not prove the original screenshot state. The finding remains open as
one bounded role/action acceptance gap. A proposed `R4D` should reproduce the current matrix and
either close the observation or define the smallest concrete correction before R5A. R4C performs no
runtime fix and does not move the issue to R5 merely to obtain a pass.

## Completion assessment

- **Corrected R4B implementation:** independently accepted.
- **R4C documentation/source reconciliation:** local `PASS`; independent acceptance pending.
- **Overall agreed R4 functional closeout:** `PARTIAL` only for `AUD9-012`'s exact role/action
  evidence gap.
- **Local recoverable deletion:** separate product decision; immediate local deletion remains the
  approved current contract.
- **Production/release:** `NOT TESTED`, `NOT DEPLOYED`; no release candidate exists and R8 remains
  future.

The Owner's high-level unified Saved direction is recorded as approved and separate from Wishlist.
R5 discovery still owns detailed sorting, pagination, unavailable-state, removal, refresh,
navigation and discoverability/incoming-message contracts. R4C does not start R5A.

## Validation and stop

R4C's proportionate checks are exact Git ancestry/upstream/worktree, read-only source/evidence
inspection, Markdown formatting/local links, a documentation-only diff, unchanged migration files
and static sole-head verification. Runtime and production gates are intentionally not repeated.

Stop after the documentation commit and ordinary branch push. No local recovery, transfer system,
R5/R6/R7/R8, PR, main merge, release or deployment is authorized.
