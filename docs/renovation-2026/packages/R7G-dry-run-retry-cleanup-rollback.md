# R7G — deterministic dry-run, retry, cleanup and rollback

**Package date:** 2026-11-03

**Branch:** `codex/renovation-r7g`

**Exact base:** `d0f1a6ddc99753b1821c27969070bc7735a5372b`

**Committed RED:** `d057f092d1c98fd00a866cfcf9b5e7c87d759274`

**Implementation:** `5ddae7f028b9cb33390b64aa8243caf4ad30a835`

**Final tested source:** `0f34f39376152ddb05af53086ed29c793d78a36a` (full backend at semantically
identical parent `75381bf15da9f467a170553a5338e1db3a26d9ca`;
formatter-only CLI change followed by focused/static/frontend gates)

**Schema:** additive sole head `20261103_0076`

**Status:** `R7G LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

> **Independent disposition:** `NEEDS FIX`. This historical package retains its local results,
> but its claims about fresh Owner consent, subject-scoped batch resume, cancellation/current-lease
> storage linearization, chain-wide attempt ceiling, direct-SQL target parity, repeatable dry-run
> snapshot and data-bearing downgrade enforcement were not accepted. R7G.1 corrects those bounded
> findings; see
> [`R7G1-owner-authority-batch-resume-effect-fencing-closeout.md`](R7G1-owner-authority-batch-resume-effect-fencing-closeout.md).

## 1. Authorized boundary

R7F and R7F.1 are independently accepted. R7G implements only deterministic recovery planning,
durable exact-target cleanup/rollback and bounded execution. It does not add a participant API,
public UI, provider call, research/render adapter, moderation/product effect, pilot, R8, release or
deployment. Manual CatalogueMedia and existing public images remain independent.

The package reuses the accepted R7 job, packet, result, candidate-registration, review and worker
graphs. It does not create a second media or moderation pipeline.

## 2. One strict manifest and dry-run plan

The only accepted input is `r7g-manifest-v1`. It has an exact idempotency UUID, current Owner/job
authorization reference, attempt ceiling `3`, timeout policy `bounded-15m-v1`, recovery intent
`exact-recorded-objects-v1`, and ordered subject rows. Each subject binds CatalogueItem, job,
identity and registration UUIDs plus exact item, packet, rights, QA and result fingerprints.

- strict field equality rejects unknown fields and versions;
- canonical subject ordering is normalized subject key then CatalogueItem UUID bytes;
- duplicate semantic or job/registration identities fail closed;
- the default limit is 10 subjects; 11–25 require an explicit extended Owner reference; 26 fails
  before effects;
- cleanup and rollback cannot be mixed in one manifest;
- canonical JSON produces the manifest SHA-256 and `r7g-dry-run-plan-v1` bytes;
- the manifest contains no object key, credential, signed URL, private-media content or raw prompt.

`dry_run()` uses the same parser, graph/fingerprint/current-Owner assessment and target planner as
authorization, inside PostgreSQL `SET TRANSACTION READ ONLY`. It creates no operation/audit/job
row, performs no storage mutation, calls no provider/research/render adapter and returns no mutation
token. Its sanitized plan reports exact subject/version references, `would_create`, `would_resume`,
`would_block`, `would_clean`, target/residual counts and bounded reason codes. Blocked or residual
work cannot produce aggregate success.

## 3. Durable authorization and execution

`R7CompensationAuthorization` records one append-only current-Owner authorization for an exact
cleanup or rollback event. `R7CompensationTarget` records every exact target ordinal, type,
operation/registration/media lineage, protected object reference, expected checksum/size/type,
processor/ownership/target fingerprints, attempt and terminal outcome. The protected reference is
never returned in the dry-run plan.

The existing ordinary worker receives only encrypted event/authorization/manifest identifiers. It
must hold the exact `BackgroundJob` lease owner/token, matching event kind and manifest digest.
Before every target effect it locks and revalidates the lease, event, cancellation, 15-minute
deadline, processor boundary, exact ownership and absence of selection/suitability/publication
effects. It uses only exact `get` and `delete`; wildcard, prefix and bucket-list discovery are not
implemented.

Target outcomes are `deleted`, `already_absent`, `residual`, `blocked_current` or `cancelled`.
Changed bytes/type/ownership are residual and are retained. Missing objects become idempotent
`already_absent`. Product-effect media are retained as `blocked_current`. Event success is possible
only when no residual/blocked target remains. Rejected CatalogueMedia gets `objects_deleted_at`
only after all exact targets complete; immutable R7 evidence, recommendations, Owner decision and
terminal history remain.

The internal `smc-r7-recovery` CLI exposes read-only dry-run/preflight plus explicitly confirmed
Owner authorization/cancellation. There is no HTTP route. A dry-run plan is not accepted as
execution authority.

## 4. Retry, cancellation and recovery boundaries

- exact idempotency replay returns the existing durable event, authorization and background job;
- the same key with changed facts conflicts;
- a target moves to `deleting` before the object effect; if the process/storage/DB boundary fails,
  restart reads the durable row and missing exact object becomes `already_absent`;
- lease fencing prevents a second worker or an old lease from committing the target;
- cancellation is checked before the next target effect and makes the event terminal;
- cancelled work never reopens automatically;
- resume or an attempt beyond the fixed three requires a fresh current-Owner authorization and a
  new event linked to the unchanged prior event/facts;
- terminal background retry exhaustion records an explicit failed compensation event;
- recovery never repeats an Owner moderation/selection/suitability/publication decision.

## 5. Cleanup, rollback and processor policy

Cleanup supports rejected R7 CatalogueMedia only. Rollback supports uncommitted operation-owned
temporary/quarantine objects for failed/cancelled/cleanup-required registration. Both retain all
immutable history and report exact residuals. Generic CatalogueMedia cleanup remains fenced from
R7-owned objects; manual upload/rejection behavior is unchanged.

The processor boundary is `r7g-media-processor-v1` plus derivative settings and installed Pillow
version. A mismatch yields `processor_compatibility_mismatch`; it is not treated as byte corruption
and no object is removed. Exact current-byte checks remain mandatory.

## 6. Authority and privacy matrix

| Actor                       | Plan/authorize                                        | Execute                            | Product effects | Result                                  |
| --------------------------- | ----------------------------------------------------- | ---------------------------------- | --------------- | --------------------------------------- |
| Guest / Ordinary / Reviewer | no participant/operator route; no Owner authorization | no                                 | no              | protected surfaces unchanged            |
| current exact Owner         | may authorize/cancel exact eligible manifest          | no worker impersonation            | none in R7G     | fresh locked role and job-owner binding |
| bounded worker              | no planning/authorization                             | exact leased target allowlist only | none            | no Owner credential; deny by default    |
| recovery identity           | rollback target allowlist only                        | exact event/target only            | none            | no moderation/publication authority     |
| provider                    | no runtime integration                                | no                                 | no              | no calls or credentials                 |

Dry-run/result DTOs and logs exclude storage keys, credentials, signed URLs, rights evidence,
private media and raw instructions. Schema-owner and `TRUNCATE` powers are explicitly not claimed
as runtime protection.

## 7. Schema and rollback policy

Schema `0075` could not reconstruct exact per-target state after crash, so additive `0076` adds the
two durable tables, resume links/target count, strict checks/FKs/uniqueness, transition/lineage
triggers and ordinary-delete fences. It also aligns cleanup/rollback PostgreSQL FSM with Python.

Empty schema supports `0075 → 0076 → 0075 → 0076`. A data-bearing `0076` downgrade fails closed.
The read-only preflight separately counts registration-v2, attribution-v2, active compensation and
retained R7 objects. If any exist, automatic downgrade below `0075` is unsafe: disable R7
execution, preserve data/evidence and use a compatible forward fix/application rollback. No
destructive export/delete is automatic.

## 8. Acceptance evidence and stop

Committed RED fails `7/7` before `r7_recovery` exists. Final focused R7G is `20/20`; cumulative
R7B–R7G is `295/295`; affected manual/public/Quick Publish/campaign regression is `67/67`; full
backend is `2186 passed / 2 explicit Mailpit skips / 2 inherited FastAPI warnings`. Ruff and mypy
pass. Full Angular is `786/786`, i18n `3849/3849`, lint and optimized localized web/native builds
pass with inherited bundle warnings. Full Prettier reports three inherited unchanged frontend
files; the R7G frontend diff is empty and no unrelated sweep was made.

Evidence is indexed in `docs/renovation-2026/evidence/R7G-evidence-index.md` and the run report.
Independent acceptance is pending. Production is unchanged and `NOT TESTED / NOT DEPLOYED`.
R7H, cumulative R7, R8, release and deployment have not started.
