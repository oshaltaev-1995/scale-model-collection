# R4C Lifecycle Closeout & Evidence Reconciliation — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** documentation/source-review local `PASS`; independent acceptance pending

**Overall R4 functional closeout:** `PARTIAL` for the bounded `AUD9-012` evidence gap

**Branch/base:** `codex/renovation-r4c` from
`137776238ab4e5b88c3a98e57994c406ca7a5776`

**Accepted backend implementation:** `7471f434d361ec2d6f9a47d41c27e481a84f9f59`

**Inherited frontend / browser harness:**
`28f01906769a52f584df429f52300e00bc7c16cd` /
`452ba17ac9cb7fe70ea89dc77fde1d850cb14bd3`

**Alembic:** unchanged sole head `20261030_0069`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R4C records independent `PASS` for R4B.3 and cumulative acceptance of the corrected R4B server/
Portable slice at the exact starting checkpoint. It preserves the original R4B, R4B.1 and R4B.2
local `PASS` / independent `NEEDS FIX` histories and maps each finding to the later accepted
correction instead of rewriting their reports.

The source-backed capability matrix in
[R4 Lifecycle and Recoverable Removal Contracts](../design/R4-lifecycle-removal-contracts.md) now
describes current rather than R4A-baseline behavior. In particular, it records implemented
mistaken-entry removal, accepted one/selected/All membership evidence and current exact-generation
repeat/restore semantics.

No application behavior changed. The documentation package is
[R4C Lifecycle Closeout](../packages/R4C-lifecycle-closeout-evidence-reconciliation.md).

## Sources inspected

R4C read the root repository instructions, Renovation roadmap/status/backlog/decision register,
R4 contract, accepted ADR-R4-001 and R4A/R4B/R4B.1/R4B.2/R4B.3 package/run records. Targeted
read-only source inspection covered:

- `api/history.py`, `jobs.py`, `portable_restore.py`, item models and the accepted lifecycle tests;
- item/list owner UI and focused lifecycle/removal tests;
- owner Exchange control, public Exchange projections and contextual messaging entry points;
- X3b/I1 contracts that distinguish offer intent/contact from a transfer engine;
- R0 source index, which proves the private Role UX archive was intentionally retained outside Git
  and indexed only by hash.

Source inspection is not presented as another runtime test.

## Evidence reconciliation

| Finding retained historically                                                               | Accepted closure                                                                                                    | Evidence attribution                                                                              |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| R4B shared restore keys, cross-navigation list callbacks and historical generation conflict | R4B.1 attempt ownership, exact reference-aware cleanup, route/lifetime fencing and stable generation-reuse conflict | direct R4B.1 backend/Angular/browser evidence; later accepted cumulatively                        |
| R4B.1 cancellation could bypass cleanup or race a continuing S3 `PUT`                       | R4B.2 shielded write settlement, exact cleanup/retry identity and deferred reconciliation                           | direct R4B.2 PostgreSQL/Garage cases; inherited frontend/browser identified separately            |
| R4B.2 cleanup could precede adoption transaction commit                                     | R4B.3 exact adoption-task commit/rollback/deferred fence                                                            | direct real red race, green `3/3`, total cancellation `8/8`, final unique `26/26` at `7471f43...` |

Ruff/mypy, sole/current head/no-drift and exact object cleanup are accepted direct R4B.3 evidence.
Angular `683/683`, RU/EN `3,697/3,697`, optimized web/native builds, browser `1/1` and the two
settled Dark captures are inherited unchanged at their exact frontend/harness SHAs. Focused reruns
are not summed into inflated unique totals.

## AUD9-012 disposition

R4C assigns disposition **B**: current Exchange capabilities are implemented, but the exact Role UX
observation remains unverified.

The retained normalized record does not say whether the observer meant:

- the owner recording an exchanged disposition;
- the owner offering an active owned item;
- another authenticated collector discovering/contacting an eligible offer;
- or a negotiated transfer, which the current product deliberately does not implement.

Current source proves the first three have distinct contextual actions and eligibility rules. It
does not recover the original screenshot's route, actor, lifecycle/profile/capability state. The
raw Role UX archive is unavailable in Git by design, so claiming closure would invent evidence.
The finding stays open only for a bounded current role/action verification. If that verification
reproduces a required missing action, its smallest correction must precede R5A.

## Completion assessment and remaining boundaries

- corrected R4B implementation: independently accepted;
- R4C documentation/source review: local `PASS`, independent acceptance pending;
- agreed overall R4 functional scope: `PARTIAL` only for `AUD9-012` verification;
- local/offline recovery: separate unapproved product decision; immediate local deletion is the
  approved truthful R4B behavior;
- negotiated account-to-account/multi-item transfer: distinct future contract, not R4 completion;
- abrupt host/process loss during in-memory Portable reconciliation: accepted bounded limitation,
  exact operational identity retained;
- production/native-device/R8 release acceptance: `NOT TESTED` / not implied.

The high-level unified Saved destination is now recorded as Owner-approved and separate from
Wishlist. Detailed Saved and discoverability/incoming-message contracts remain R5 discovery work;
R4C starts none of it.

## Proportionate validation

The closeout validation is documentation-only:

| Check                                                            | Result                                                                             |
| ---------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| exact starting branch/SHA, ancestry, upstream and clean worktree | pass before branch creation; base local/upstream/remote equal, divergence `0/0`    |
| package branch                                                   | created from exact accepted R4B.3 checkpoint without reset/rebase                  |
| Markdown formatting and local documentation links                | pass at closeout                                                                   |
| diff boundary                                                    | pass; documentation only, no runtime/test/schema/dependency/style/translation file |
| migration files / static Alembic heads                           | unchanged; sole head `20261030_0069`; no database started                          |
| runtime gates                                                    | deliberately not run; accepted evidence inherited at exact SHAs above              |
| final branch/upstream/worktree                                   | recorded after the normal push in the final Git handoff                            |

No backend, Angular, browser, build, performance, database-current/drift, screenshot or production
campaign was run. No evidence ZIP was needed because R4C adds no runtime evidence. The final
documentation commit cannot self-record its own SHA; the pushed branch HEAD is reported in the
handoff and Git history.

## Changed documentation

- R4 lifecycle/removal contract and ADR implementation annotation;
- Renovation ROADMAP, STATUS, BACKLOG and DECISIONS reconciliation;
- this run report and the R4C package record.

Historical package reports remain untouched.

## Stop

Production and real user/Catalogue/media data remain unchanged and `NOT TESTED`. No stack, PR,
main merge, migration, release candidate, deployment, local recovery, transfer system or
R5/R6/R7/R8 work occurred. Stop after the normal `codex/renovation-r4c` documentation push.
