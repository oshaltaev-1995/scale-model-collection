# R7G.1 — Owner authority, batch resume and effect-fencing closeout

**Package date:** 2026-11-03

**Branch:** `codex/renovation-r7g1`

**Exact correction base / R7G documentation SHA:**
`de0ed8835afecfd93effc9f69ee229dc131b5a1c`

**R7G tested source:** `0f34f39376152ddb05af53086ed29c793d78a36a`

**Committed R7G.1 RED:** `e033ace3915337f27ec1008edd13418664bfcfd1`

**Implementation:** `9e07b4a4a35277fa1ccd278eb07ee7e1e1415b58`

**Compatibility correction / final application and schema:**
`bae5a99588f164b7a96770a74b8db44e96decd69`

**Final tested source:** `c2520df1d95274cc4b3f330c32312183caf6d7a8`

**Schema:** amended unreleased sole head `20261103_0076`

**Status:** `R7G.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## 1. Independent finding and bounded correction

Independent review marked R7G `NEEDS FIX`. Its deterministic manifest, read-only dry-run,
exact-key targeting, durable target outcomes, product-effect fences and manual-media independence
remain useful, but the earlier package overclaimed eight boundaries:

1. a caller-supplied Owner UUID plus a static phrase was not fresh Owner consent;
2. resume used one batch-wide prior instead of one exact prior per subject;
3. cancellation and lease checks were not serialized with the storage effect;
4. a get/check/delete race could remove bytes changed after inspection;
5. retry accounting could be reset through successor chains;
6. PostgreSQL did not enforce every target/grant/event parity claim;
7. authorization and dry-run did not prove one fully locked graph/snapshot;
8. the report conflated operational downgrade preflight with intrinsic Alembic enforcement.

R7G.1 corrects only those findings. It adds no public or ordinary-user route, frontend workflow,
provider/research/render call, automatic CatalogueMedia decision, pilot, release or deployment.
R7H remains unstarted and separately gated.

## 2. Fresh Owner-authenticated grant

The protected Owner-only boundary is
`POST /api/v1/catalogue/review/r7-recovery/grants`. It uses the existing
`OwnerAdminUnsafeAuth` unsafe-request/session controls. The server, not the CLI, creates a durable
`R7OwnerRecoveryGrant` after locking and revalidating the exact current graph.

The grant binds:

- current active, non-deleted Owner and current authenticated session;
- exact job ownership and Owner actor;
- action `execute`, `resume` or `extended_attempt`;
- canonical manifest version/fingerprint and complete graph fingerprint;
- exact subject-to-prior-event map, expected successor IDs and target-manifest fingerprints;
- nonce fingerprint, idempotency key, authorization reference and audit correlation;
- ten-minute expiry and one-way `issued -> consumed/revoked/expired` lifecycle;
- whether the Owner explicitly authorized an 11–25-subject extended batch.

Cancellation is a separate protected action at
`POST /api/v1/catalogue/review/r7-recovery/events/{kind}/{id}/cancel`. Exact replay returns the
same authorization. Changed facts or idempotency conflicts fail closed. The internal CLI accepts
and consumes an issued grant ID; it cannot mint a user/Owner actor or cancellation authorization
from a UUID, host access or a confirmation phrase.

Guest, Ordinary, Reviewer, wrong Owner, inactive/deleted Owner, revoked session, expired/revoked
grant and changed graph are denied before operation rows, jobs or storage effects. No service or
worker gains approve, reject-with-product-effect, select, suitability, publish or unpublish
authority.

## 3. Subject-scoped resume and chain-wide retry

One manifest may contain multiple independent subjects, but execution creates one exact event and
background job per subject. A resume/extension request supplies an exact
`candidate_registration_id -> prior_event_id` map. Each successor must match operation kind, job,
subject, registration, root facts, durable target manifest and exact prior state.

- completed subjects are omitted and cannot reopen;
- cancelled, partial or eligible failed subjects resume independently;
- one prior event has at most one successor;
- exact replay returns that successor;
- trimmed/reordered-with-changed-semantics or cross-job/subject/registration links conflict;
- original durable target rows remain the recovery authority after partial object deletion;
- dry-run reports `would_create`, `would_resume`, `would_clean` and `would_block` per subject.

The durable chain budget is three normal attempts plus exactly one separately Owner-authorized
`extended_attempt`. `resume` never resets the chain counter. Extension is valid only at normal
exhaustion, adds one attempt, cannot be chained again and cannot be used for an unrelated
cancelled/partial state. Python constants, authorization rows, background-job limits, PostgreSQL
checks and this contract all use the same `3 + 1` ceiling.

## 4. Authorization and target sealing

Grant issuance uses one transaction and locks/revalidates the exact item, job, subject identity,
registration, generation packet, current rights, complete QA, external result and current Owner
facts before inserting a grant. The consumed grant seals the expected event identities and exact
target-manifest fingerprints.

PostgreSQL functions/triggers independently validate:

- exact grant/action/Owner/job/event parity;
- authorization, subject, ownership, processor and target-manifest fingerprints;
- contiguous unique target ordinals and declared target count;
- same-job, same-subject, same-registration resume lineage;
- immutable authorization and protected target facts;
- legal target state transitions;
- ordinary DELETE rejection for grants, authorizations, targets and the existing durable R7 graph.

Worker execution locks and recomputes the complete durable target set before every effect. A late
insert, missing/duplicate ordinal, changed reference, forged checksum/ownership/processor facts,
wrong authorization kind or direct-SQL mutation fails closed. Application tests do not stand in
for these PostgreSQL invariants; the package includes direct-SQL negative coverage.

## 5. Effect linearization and storage compatibility

The effect boundary locks the background job, event, authorization, target and Owner grant. It
then revalidates live lease owner/token and expiry, cancellation, event/target state, sealed graph,
authorization facts, exact ownership/registration lineage, processor compatibility, timeout,
chain budget and absence of selection/suitability/publication effects.

Garage 2.3.0 does not provide object versioning and does not enforce conditional `DeleteObject` or
`PutObject` in the tested compatibility surface. It does enforce `CopySourceIfMatch`. Therefore
`S3ObjectStorage.delete_if_version()` uses an exact-key, same-key conditional copy with
`MetadataDirective=COPY` as the storage linearization fence while the corresponding DB ownership
rows remain locked. The returned ETag must still match; only then is the exact key deleted.

Consequences:

- cancellation committed before the conditional copy prevents deletion;
- expired/reclaimed/renewal-lost lease prevents deletion;
- bytes changed after inspection make the conditional copy fail and are retained;
- cancellation after an already-linearized storage effect records the truthful target outcome;
- failure before delete, after delete/before response, or after delete/before DB outcome remains
  idempotently recoverable from the durable target state;
- no bucket/prefix listing, neighbour discovery, wildcard deletion or original fetch is added.

The in-memory store implements the same version-token contract for deterministic tests. Exact
Garage integration proves the real conditional boundary rather than assuming S3 feature parity.

## 6. Repeatable dry-run and privacy

Dry-run executes in one PostgreSQL `REPEATABLE READ READ ONLY` transaction. It parses and evaluates
the same manifest/graph/target rules but creates no grant, actor, authorization, event, target or
job; changes no storage; makes no provider/model/research call; and returns no mutation token.

API, CLI, logs and evidence expose only bounded IDs/statuses and sanitized hashes. They do not
return raw storage keys, credentials, signed URLs, private media, raw prompt/evidence, rights
evidence or protected worker payloads. Public DTOs and manual CatalogueMedia flows are unchanged.

## 7. Migration truth

`20261103_0076` was present only on the unaccepted R7G branch, had no shared or non-ephemeral
consumer and was therefore amended in place in new commits without rewriting Git history. No
accepted migration through `20261103_0075` changed.

The amended migration itself blocks downgrade when any R7G grant, authorization, target, cleanup
or rollback event exists. It supports fresh full upgrade, predecessor-to-head and an empty
`0076 -> 0075 -> 0076` round trip.

The separate operational preflight additionally detects v2 registration/attribution and retained
R7 media that migration `0076` does not intrinsically own or drop. Those conditions require a
forward-compatible application rollback/fix and preserved evidence; they are not described as an
Alembic guarantee. Active, terminal and resumed R7G compensation data are directly proven to make
the migration downgrade refuse.

Legacy compensation rows created under the unaccepted earlier R7G shape remain immutable/readable.
Their new sealing fields are nullable only for that retained history; every newly issued or resumed
R7G.1 event must carry the complete sealed shape and passes stricter trigger checks.

## 8. Acceptance and stop

The exact committed RED is `22 failed, 1 passed`. Final combined R7G/R7G.1 is `36/36`, cumulative
R7B–R7G.1 is `318/318`, affected manual/public/Quick Publish/campaign is `67/67`, and full backend
is `2209 passed / 2 explicit Mailpit skips / 2 inherited FastAPI warnings`. Ruff, mypy, migration
matrix, full Angular `786/786`, lint, Prettier, `3849/3849` i18n and optimized localized web/native
builds pass. Frontend diff is empty, so no screenshots are manufactured.

Evidence is indexed in
[`R7G1-evidence-index.md`](../evidence/R7G1-evidence-index.md) and the run report. Independent
acceptance remains pending.

**R7G.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7H, R7I, cumulative R7, R8,
accumulated-candidate assembly, release and deployment have not started.
