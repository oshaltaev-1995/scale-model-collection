# R7E — Rights, provenance and QA validation

**Date:** 2026-11-03

**Status:** local `PASS`; candidate for independent acceptance

**Branch:** `codex/renovation-r7e`

**Exact independently accepted R7D base:** `1bd739a89d6f394cb4c27fb413f983ebd9174e03`

**RED commit:** `8664269dce354fe3e3c21df5378bef521fb346ed`

**Implementation/tested commit:** `967f80e` (full SHA recorded in evidence metadata)

**Alembic:** sole/current `20261103_0074`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

> **Historical acceptance note (2026-11-03):** this document preserves the original R7E local
> `PASS`. Independent review later assigned `NEEDS FIX`: required CC BY credit was not propagated by
> R7C, the factual rubric admitted a partial pass, exact attempt/result identity was not checked at
> the application completion boundary, and the checksum scope described below exceeded the v1
> implementation. R7E.1 corrects those findings separately; this historical record is not a claim
> of independent R7E acceptance.

## 1. Bounded outcome

R7E implements the first fail-closed executable rights/provenance/QA policy over the accepted
R7B–R7D graph. It adds immutable source and rights corrections, a blocked protected legal-review
queue, exact packet/provenance validation, bounded technical and factual/visual QA, a shared
R7D/R7C eligibility gate and domain-separated receipt signing.

It does not call research, generator, model or provider services. It does not make a legal
conclusion, resolve a legal-review case, create a Reviewer recommendation, moderate/select/mark
suitable/publish media, invoke R7C automatically or expose a participant API/UI.

## 2. Base reconciliation

| Requirement                                              | Base           | R7E result                                                                  |
| -------------------------------------------------------- | -------------- | --------------------------------------------------------------------------- |
| Immutable job/subject/source/rights/packet/result schema | `PARTIAL`      | retained and extended with exact policy/checksum/currentness fields         |
| Canonical source-reference validation                    | `MISSING`      | one deterministic checksum and linear successor service                     |
| Executable rights policy                                 | `MISSING`      | `r7-rights-policy-v1` with PD/CC0/complete CC BY only                       |
| Ambiguous legal handling                                 | `PARTIAL`      | durable protected blocker; qualified resolution deliberately disabled       |
| Shared R7D/R7C eligibility                               | `CONFLICT`     | removed divergent legacy rights/QA predicates and centralized recomputation |
| Exact packet output constraints                          | `PARTIAL`      | enforced at ingress and technical QA from the sealed packet                 |
| Technical QA execution                                   | `MISSING`      | exact-byte local worker operation with immutable successor evidence         |
| Factual/visual QA evidence                               | `PARTIAL`      | guarded test stub or protected operator evidence only                       |
| Receipt key isolation                                    | `CONFLICT`     | versioned domain-separated R7 subkey replaces direct root use               |
| Reviewer/Owner product workflow                          | `OUT OF SCOPE` | remains R7F                                                                 |
| General dry-run/orphan recovery                          | `OUT OF SCOPE` | remains R7G                                                                 |
| Live provider/pilot/publication                          | `OUT OF SCOPE` | absent                                                                      |

## 3. Source, rights and legal-review contract

The canonical source checksum binds exact job/subject lineage, reference key/version, original and
canonical source identifier, source type/role, author/publisher, access date, bounded metadata and
restrictions, retained-asset checksum/permission and policy version. URL normalization rejects
credentials and malformed values while preserving meaningful path/query case. R7E performs no
network fetch and does not retain new third-party bytes.

The rights fingerprint binds the exact source ID/checksum, version, disposition, restrictions,
licence, attribution, transformation use, Owner capability/reference/time and policy version.
Only the current exact authorized active Owner may record the bounded engineering-policy decision.
Reviewer/service/worker/operator/wrong/stale Owner paths are denied.

Unsupported or ambiguous evidence creates `legal_review_required` and one idempotent open case.
No configured qualified resolver exists, so resolution fields remain structurally disabled. The
sanitized queue is readable by Owner/Reviewer but exposes no URL, source metadata, raw evidence,
storage identity, credential, token or private ID.

## 4. Shared packet and downstream eligibility

`validate_r7_packet_eligibility()` recomputes:

1. current job phase, active exact Owner and unchanged CatalogueItem facts;
2. exact current subject and sealed packet, canonical packet/instruction checksums and positive
   private-field denylist;
3. seal actor/correlation and ordered generation-input memberships;
4. current source/rights checksums, policy decisions, successors and legal blockers;
5. packet reference fingerprint;
6. when required, exact result and current passing QA versions/evidence checksums.

R7D export/dispatch calls the shared gate. R7C calls the same gate before and inside its locked
registration transaction and additionally requires current QA. PostgreSQL transition triggers
close direct-SQL bypasses for dispatch and QA completion.

## 5. QA and completion

Technical QA uses object metadata plus a bounded read, decodes JPEG/PNG/WebP, rejects malformed,
animated, oversized or mismatched bytes and enforces the exact packet's media/byte/dimension
limits. Evidence is immutable, versioned and worker-attributed.

Factual/visual findings use allowlisted codes/outcomes and bounded optional detail. The
deterministic model is accepted only under `SMC_ENVIRONMENT=test`; protected operator evidence
requires an explicit bounded reference. Neither path fabricates Reviewer or Owner decisions.

`qa_pending → completed` requires the current exact packet/right graph, exact accepted result,
current technical `pass`, current factual `pass`, no successor/blocker, a valid attempt ceiling
and running parent. R7C remains an explicit later command; completion does not register media.

## 6. Migration

`20261103_0074` is one additive successor to accepted `0073`. Existing rows are not rewritten.
New nullable fields leave incomplete legacy evidence preserved and fail-closed. The new legal case
table is immutable/deletion-fenced. Fresh full-chain upgrade, `0073→0074`,
`0074→0073→0074`, head/current and autogenerate no-drift all pass.

Operator smoke revision constants and migration-chain tests now track the sole `0074` head.

## 7. Verification

| Gate                                    | Result                                                          |
| --------------------------------------- | --------------------------------------------------------------- |
| RED unit/integration                    | expected failures at `8664269...`                               |
| focused R7 unit                         | `76 passed`                                                     |
| focused R7B integration                 | `91 passed`                                                     |
| R7 migration integration                | `2 passed`                                                      |
| R7C/R7D/R7E PostgreSQL + Garage         | `56 passed`                                                     |
| manual CatalogueMedia fallback          | `1 passed`                                                      |
| complete unit inventory                 | `1423 passed`                                                   |
| complete 128-file integration inventory | `693 passed, 2 skipped`                                         |
| complete backend                        | `2116 passed, 2 skipped`                                        |
| Ruff                                    | `514 files already formatted`; all checks passed                |
| mypy                                    | success in `187` source files                                   |
| migration                               | fresh/upgrade/downgrade/re-upgrade/head/current/no-drift passed |

The two skips are existing mail-provider opt-in tests requiring `SMC_RUN_MAIL_TESTS=1`; Garage R7
tests ran with `SMC_RUN_S3_TESTS=1`. The inventory uses 13 lexicographic, non-overlapping fresh
pytest processes and reconciles all 128 files.

No frontend/API route changed, so Angular/browser/screenshot gates are not applicable.

## 8. Cleanup, limitations and stop

The final isolated database inventory contains zero R7, legal-review, QA, background-job and
CatalogueMedia rows; the exact package Garage bucket contains zero objects. The package stack is
removed during closeout and its ports are verified free.

Limits are explicit:

- engineering policy validation is not legal advice;
- qualified legal resolution is unavailable and affected cases stay blocked;
- factual `pass` is deterministic test-stub evidence only in tests or protected operator
  evidence, never a live model result;
- no live provider/research call, pilot, production fact or production secret was tested;
- broader licences/provider terms/retention remain qualified-review questions;
- R7F Reviewer/Owner UI, R7G recovery, R7H pilot and R7I cumulative acceptance remain separate.

**R7E LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7E.
