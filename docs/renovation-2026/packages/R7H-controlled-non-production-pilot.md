# R7H — Controlled non-production pilot

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h`

**Independently accepted R7G.4 base:**
`b394073ba05f4eabc859e1169877312066467607`

**Inherited accepted application/tests:**
`02851417cfbd2a34393a369293bdb16b5320b8f7`

**Committed pilot harness / reproduction:**
`b690720cc5e9c4bd0679b56809847778f0ce7ad9`

**Schema:** unchanged sole/current head `20261103_0076`

**Status:** `R7H NEEDS FIX`

## 1. Authorized boundary and early stop

The Owner authorized one isolated pilot with at most eight synthetic subjects, no live
provider/research calls, no publication and no application/domain/schema correction. R7G.4 and
cumulative R7G are independently accepted at the exact base above.

The first mandatory positive case, P2, exposed an application/schema contract defect before any
external handoff or storage effect. The accepted domain contract permits a
`research_grounded_text_only` generation packet with no supplied generation-input pixels when its
factual dossier is complete. The implemented packet-seal and rights/QA boundaries require at least
one source-reference membership. A conforming P2 packet therefore cannot reach handoff.

The package obeys the authorized stop rule: it preserves the exact reproduction, proves that the
failure is fail closed, makes no foundation correction and does not continue through P1/P3–P8 or
claim a partial end-to-end pilot as a pass.

## 2. Confirmed contract conflict

| Source                                                                 | Current statement/behavior                                                                           | Classification                        |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------- |
| `docs/DOMAIN_MODEL.md:593-594`                                         | permits `research_grounded_text_only` with no selected image references when the dossier is complete | authoritative product/domain contract |
| `docs/renovation-2026/design/R7-controlled-media-recovery-contract.md` | makes text-only/research-grounded success a required R7H case                                        | pilot contract                        |
| `r7_media_recovery.py:790-803`                                         | rejects an empty packet-reference set as `packet_reference_ordinals_invalid`                         | application blocker                   |
| `r7_rights_qa.py:1328-1330`                                            | rejects a packet without references as `rights_not_eligible`                                         | downstream application blocker        |
| migration `20261101_0072`, packet-seal trigger                         | rejects `membership_count < 1` with `R7 packet sealing requires reference membership`                | database blocker                      |
| migration `20261103_0074`, `r7e_packet_is_eligible`                    | eligibility is reference-membership based                                                            | database/downstream blocker           |

The negative SQL probe is evidence only; normal creation and sealing use the existing repository
services. Both layers reject the same zero-reference shape. The implementation is safe but does
not implement the accepted P2 capability.

## 3. Executed pilot slice

One logical P2 case used two isolated synthetic instances: the required-success RED instance and
an independent fail-closed inventory instance. This stays below the hard limit of eight.

- real isolated PostgreSQL at migration head `20261103_0076`;
- isolated Garage 2.3 bucket, verified empty throughout this pre-handoff case;
- package-owned synthetic Owner, CatalogueItem, R7 job, identity version and packet;
- packet mode `research_grounded_text_only`, complete synthetic factual dossier, no reference
  pixels, no source-reference or rights rows;
- normal packet-seal service call fails with `packet_reference_ordinals_invalid`;
- direct SQL attempt is rejected by the unchanged database trigger;
- no handoff, receipt, QA, registration, CatalogueMedia, background job, provider request,
  research call, storage mutation, selection, suitability, publication or revocation is created.

The sanitized tracked ledger is
[`R7H-pilot-ledger.md`](../evidence/R7H-pilot-ledger.md); exact synthetic UUIDs and checksums are in
the local evidence ledger and ZIP.

## 4. P1–P8 disposition

| Case                                     | Disposition                                                                    |
| ---------------------------------------- | ------------------------------------------------------------------------------ |
| P1 eligible reference-backed success     | not executed after mandatory P2 blocker                                        |
| P2 text-only/research-grounded success   | `NEEDS FIX`; required success reproduced as RED; fail-closed behavior verified |
| P3 technical-QA correction               | not executed                                                                   |
| P4 factual/visual-QA correction          | not executed                                                                   |
| P5 cancellation and exact resume         | not executed                                                                   |
| P6 provider unavailable/manual fallback  | not executed                                                                   |
| P7 rights blocker                        | not executed                                                                   |
| P8 stale/conflicting/idempotent boundary | not executed                                                                   |

This is not a statement that P1/P3–P8 fail. They remain untested because the prompt required the
affected pilot path to stop on a foundation defect.

## 5. Required bounded R7H.1

R7H.1 should correct the product/schema parity without weakening visual-reference cases:

1. introduce an explicit, versioned packet evidence mode;
2. permit zero generation-input references only for `research_grounded_text_only`;
3. retain nonempty, contiguous, rights-qualified membership for every visual-conditioning mode;
4. require a sealed complete factual dossier and visual-verification-only evidence for text-only
   packets, with no invented reference or rights row;
5. align Python packet sealing, rights/QA eligibility, PostgreSQL constraints/triggers and
   canonical fingerprints;
6. add an additive migration after `0076`, not an in-place R7H edit;
7. cover zero-reference text-only success, reference-backed success, empty visual packet denial,
   incomplete dossier/rights blockers, replay, stale facts and zero automatic product effects;
8. rerun R7H from a separately accepted correction checkpoint.

R7H.1 must not turn “no reference pixels” into “no factual evidence”, bypass rights checks for
actual sources or permit automatic publication.

## 6. Acceptance boundary

Application/backend/schema/dependency/lockfile source is unchanged from the accepted base. The
only tracked implementation-side addition is the test-only reproduction. No pilot UI journey,
full backend suite, cumulative pilot matrix or browser capture is claimed after the mandatory
early stop. Accepted R7G.4 evidence remains inherited and is not reopened.

Production is unchanged and `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started. Independent
R7H acceptance cannot proceed until a separately authorized R7H.1 closes the contract conflict
and the full P1–P8 pilot is rerun.

**R7H NEEDS FIX**
