# R7B.4 — Packet sealing, fresh authorization and non-disclosing replay closeout

**Date:** 2026-11-02

**Status:** `R7B.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b4`

**Exact base:** `888522b8808464a940ea678cd018dba4c45ebae5`

**Inherited tested application/tests:** `10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`

**RED commit:** `24638a1eec58a9cad106cfa6609e6804efb4c087`

**Functional implementation:** `261368b07e629c71e581c7c37105239dc36f2af9`

**Final formatted/tested application:** `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`

**Alembic:** sole/current `20261101_0072`, corrected in place because this schema remains
unreleased, independently unaccepted, undeployed and without a shared/non-ephemeral consumer

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

**Release scope:** R7 is included in the next accumulated release by Owner decision.

## 1. Disposition and bounded scope

Independent review retained the useful R7B.3 corrections but found six remaining foundation gaps:
cached current-role authorization, existence-disclosing generic replay lookup, stale create-job
replay rows, unsealed generation-packet membership, ambiguous rights authority and incomplete
all-zero UUID/direct-SQL concurrency claims. R7B.4 closes only these boundaries.

No API, frontend, candidate-registration executor, provider call, generation, raster/storage
ingress, CatalogueMedia mutation, pilot or production action is added. Manual CatalogueMedia upload
is unchanged. R7C has not started.

## 2. Finding → correction → regression map

| Finding                                                                     | Corrected boundary                                                                                                                                                                                                | Regression evidence                                                                                                                                                |
| --------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| long-lived ORM sessions could reuse a cached Owner/Reviewer `User`          | every user-authorized call performs an explicit fresh current user read with `populate_existing` before replay or resource lookup                                                                                 | two PostgreSQL sessions prove replay-before-revocation succeeds historically and committed-revocation-before-check denies; Reviewer freshness is covered           |
| generic transition loaded job/child before authorization and exact scope    | actor shape, operation family and fresh role precede an Owner/grant-scoped parent lock; child and receipt are read only after scope succeeds                                                                      | missing/foreign parent, missing/cross-job child and known historical receipt key produce the same bounded scope denial where the actor is otherwise valid          |
| exact create-job replay could return a cached job snapshot                  | conflict lookup refreshes the existing ORM row                                                                                                                                                                    | another session advances the job; replay returns the same ID with current state/version/transition actor; changed immutable identity still conflicts               |
| packet membership could change after attempts existed                       | packet starts `assembling`, each membership records actor/correlation, and one Owner-only seal computes the canonical ordered membership fingerprint; all downstream consumers require a verified `sealed` packet | PostgreSQL rejects late INSERT, every UPDATE/DELETE, arbitrary fingerprint, unsealed attempt and missing membership; exact fingerprint agrees in Python/PostgreSQL |
| rights authority admitted NULL, unrelated or unmodelled decision identities | this foundation accepts only a current exact authorized Owner; `qualified_legal_review` and `operator_record` fail closed until explicit identities are modelled in R7E                                           | NULL/other Owner, revoked Owner and both unmodelled authority kinds are rejected                                                                                   |
| zero UUID and lock-order claims diverged                                    | Python and a generic PostgreSQL trigger reject zero actor/audit/idempotency identities; repository uses parent-first locks while raw direct child UPDATE is documented as transaction-retryable                   | DB/Python zero matrix; deterministic raw-SQL/repository trace records PostgreSQL `40P01`                                                                           |

The committed exact-base RED produced `10 failed, 1 passed`. The unchanged corrected core then
passes, with additional positive/sealing/concurrency coverage added after the RED checkpoint.

## 3. Fresh authorization and non-disclosure contract

An immutable actor row is audit evidence, not live authority. User actors are usable only while the
corresponding `users` row is currently active and still has the exact Owner or Reviewer role. An
exact historical replay performs the same fresh check as a new mutation. A replay completed before
revocation remains historical fact; a revocation committed before the next check denies that call.

Generic transition order is now:

1. validate nonzero actor/request identities, operation family, state/outcome shape and current role;
2. lock an exact parent scoped to the authorized Owner or non-user capability reference;
3. load and lock the exact child inside that parent;
4. only then inspect an immutable historical receipt;
5. apply current phase/grant/version gates only for a new transition.

Before successful scope authorization, missing and foreign resources share
`resource_scope_denied`; a known idempotency key grants no read authority.

## 4. Packet aggregate and canonical seal

A generation packet has two states:

- `assembling`: fingerprint/seal fields are absent; current exact Owner may add ordered memberships;
- `sealed`: at least one contiguous 1-based membership exists and PostgreSQL has verified the
  supplied fingerprint against the actual rows.

The canonical byte stream for each ordinal is PostgreSQL `int4send(ordinal)` +
`uuid_send(source_reference_version_id)` + `reference_record_checksum` +
`uuid_send(rights_disposition_id)` + `disposition_fingerprint`, concatenated in ordinal order and
hashed with SHA-256. Python uses the same network-order bytes. A membership stores its actual
`created_by_actor_id`, `audit_correlation_id` and database timestamp.

The repository seal command locks parent then packet, reloads the complete membership, computes the
fingerprint and performs the sole permitted packet update. PostgreSQL independently recomputes it.
Direct INSERT cannot create a pre-sealed packet. After seal, membership INSERT/UPDATE/DELETE and
every further packet edit fail closed. Attempts, handoffs, factual QA and candidate-registration
lineage require the sealed packet and current recomputed fingerprint. A changed set requires a new
versioned/superseding packet; existing packet/evidence history is never rewritten.

## 5. Rights and UUID authority

At this bounded foundation checkpoint, `decision_authority='owner'` requires a non-null user equal
to both the current evidence actor and `job.authorized_owner_user_id`. Current status and Owner role
are checked in PostgreSQL. Engineering does not synthesize a legal/operator identity:
`qualified_legal_review` and `operator_record` remain schema vocabulary but cannot be persisted
until R7E supplies an explicit, auditable authority model.

All-zero UUID is denied for R7 row identities, actor/audit references and idempotency fields in
PostgreSQL. Repository commands additionally reject zero job/item/Owner/resource/audit/idempotency
identities before mutation.

## 6. Concurrency claim

Repository/runtime mutations preserve parent-job → child/packet lock order. Direct SQL remains a
fail-closed enforcement path, not a no-deadlock API: PostgreSQL acquires a target child tuple before
a `BEFORE UPDATE` trigger can lock the parent, so a competing parent-first transaction can produce
SQLSTATE `40P01`. The required contract is rollback and retry of the complete direct-SQL
transaction. No partial mutation or transition receipt survives the abort.

## 7. Migration and preserved boundaries

Read-only preflight again found no accepted/deployed/shared consumer of the old `0072` form. The
unreleased migration is corrected in a new commit, without Git history rewrite or `0073`. Fresh
upgrade, `0071→0072`, downgrade/re-upgrade, sole head/current and autogenerate no-drift pass.

R7B–R7B.3 FSMs, immutable receipts, typed outcomes, exact Owner/Reviewer/non-user allowlists,
correction cardinality, ordinary DELETE fences and no-automatic-publication guarantees remain.
Schema-owner/`TRUNCATE` resistance and a distinct runtime DB role are still not claimed.

## 8. Verification and verdict

The run report and evidence index contain exact commands, raw results, schema/migration evidence,
two-session traces, cleanup proof and hashes. Frontend/browser, Garage/S3, provider/generation,
candidate execution, production and deployment are out of scope and `NOT TESTED`.

Final application gates: R7B.4 `16 passed`; cumulative R7B–R7B.4 `91 passed`; focused
R7/Reviewer/factory/migration `149 passed`; complete backend `2011 passed, 16 skipped, 2`
inherited FastAPI deprecation warnings; backend Ruff format/lint and mypy `182` source files pass;
Alembic sole head/current/no-drift is `20261101_0072`. The complete suite was intentionally run
from `backend/`; an earlier root-CWD invocation that loaded the local `.env` is retained only as a
sanitized operator-error record and is not application evidence.

`R7B.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
