# R7H controlled non-production pilot — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Verdict:** **R7H NEEDS FIX**

**Branch:** `codex/renovation-r7h`

**Accepted base:** `b394073ba05f4eabc859e1169877312066467607`

**Inherited accepted application/tests:** `02851417cfbd2a34393a369293bdb16b5320b8f7`

**Pilot harness/reproduction:** `b690720cc5e9c4bd0679b56809847778f0ce7ad9`

**Final documentation SHA:** recorded externally in Git-state evidence and the final handoff.

**Alembic:** unchanged sole/current `20261103_0076`, no drift

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Preflight and accepted entry

Preflight verified the exact independently accepted R7G.4 checkpoint, clean tracked worktree,
local/upstream/remote equality, divergence `0/0`, accepted application ancestry and no unaccounted
application/backend/schema/dependency change before branching. R7G.4 and cumulative R7G are
recorded as independently accepted; their correction groups are not reopened.

The isolated namespace was `smc-r7h`, with PostgreSQL database
`smc_r7h_pilot_test`, PostgreSQL port `55495`, Garage 2.3 port `13995` and bucket
`smc-r7h-pilot-test`. Migration from an empty database reached sole/current head
`20261103_0076`; Alembic check reported no drift.

## 2. Required P2 RED

The harness constructs a package-owned Owner and CatalogueItem, creates and starts one R7 job,
records an exact-modification subject identity with a complete synthetic dossier, and creates a
`research_grounded_text_only` packet with `reference_pixels_supplied=false`. It intentionally
creates no generation-input reference because that absence is the required P2 condition.

Normal `R7FoundationRepository.seal_generation_packet()` raises
`packet_reference_ordinals_invalid`. Running the required-success test with `--runxfail` gives the
committed RED result `1 failed in 0.94s`. The exact source/schema conflict is:

- domain/pilot contracts allow and require text-only with no selected image reference;
- canonical Python packet membership rejects an empty set;
- rights/QA rejects no references; and
- migration `0072` rejects packet sealing with fewer than one membership row.

This is an application/schema capability gap, not a missing live provider, legal ambiguity,
fixture failure or merely a UI problem.

## 3. Independent fail-closed proof

The final focused harness result is `1 passed, 1 xfailed in 1.44s`:

- the service rejects before packet seal;
- the explicit negative direct-SQL probe is independently rejected by PostgreSQL with
  `R7 packet sealing requires reference membership`;
- packet state remains `assembling`, with no reference-set fingerprint;
- R7 job remains at the safe pre-handoff `running` boundary;
- handoffs, receipts, registrations, CatalogueMedia, background jobs, source references, rights
  dispositions and packet references all remain zero;
- provider calls, research calls, storage mutations and publication operations remain zero.

The second instance exists only to capture a clean postcondition independently of the expected
failure. Pytest fixture teardown then removes both complete synthetic graphs. Final database and
Garage inventories are zero.

## 4. Executed, inherited and stopped gates

| Gate                                     | Result                                                            |
| ---------------------------------------- | ----------------------------------------------------------------- |
| exact required-success P2 RED            | `1 failed in 0.94s` as expected                                   |
| final blocker/fail-closed harness        | `1 passed, 1 xfailed in 1.44s`                                    |
| harness Ruff format/check                | pass                                                              |
| Alembic fresh upgrade/current/head/check | pass; sole/current `20261103_0076`, no drift                      |
| isolated PostgreSQL/Garage inventories   | zero package rows and zero storage objects after fixture teardown |
| inherited R7G.4                          | independently accepted at base `b394073...`                       |

An initial nonfinal harness run failed because the test fixture assembled the packet before
flushing the subject UUID. That harness-only ordering issue was corrected before the committed
reproduction and is retained in the evidence log.

The complete P1–P8 campaign, authority/browser matrix, worker/restart/cancellation paths,
recovery/cleanup cases, cumulative/full backend suites and browser screenshots were not run after
the mandatory capability blocker. Full Angular/build gates are inherited only as unchanged
accepted application provenance; they are not presented as R7H pilot evidence.

## 5. Pilot accounting and safety

- logical required cases attempted: `1` (P2);
- isolated synthetic subject instances: `2` of maximum `8`;
- actual reference pixels: `0`;
- live provider/model/search/research calls: `0`;
- storage writes/deletes: `0`;
- CatalogueMedia rows: `0`;
- selection/suitability/publication/revocation operations: `0`;
- production or shared-development records: `0`.

No successful end-to-end subject is claimed. P1/P3–P8 remain not executed, not silently treated as
pass or failure.

## 6. Required next correction and residual limits

The package proposes bounded R7H.1: a versioned explicit text-only evidence mode, additive schema
alignment, factual-dossier requirements, strict continued reference membership for visual modes,
and Python/PostgreSQL eligibility/fingerprint parity. R7H.1 is not implemented here and requires
separate authorization and independent acceptance before rerunning R7H.

Qualified legal review, live provider terms, external AWS/MinIO, production, release/deployment,
the successful P1–P8 matrix, real UI journey and R7I/R8 remain `NOT TESTED`.

Evidence is indexed in
[`R7H-evidence-index.md`](../evidence/R7H-evidence-index.md). The local ZIP checksum and final Git
state are recorded after final documentation and branch push.

**R7H NEEDS FIX**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7H; R7I and R8 have not
started.
