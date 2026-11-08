# ADR-R7-001 — Controlled media recovery foundation

Status: **CORRECTED CUMULATIVE R7H ACCEPTED; R7I LOCAL PASS / INDEPENDENT CUMULATIVE R7 ACCEPTANCE PENDING**
Date: 2026-11-08
Decision owner: OMA VERSTAS Owner
Implementation package: R7B plus bounded R7B.1/R7B.2/R7B.3/R7B.4 corrective closeouts, R7C–R7H.5;
R7I cumulative acceptance
Base: `4ce9b725dfaf8be7cfd553c61ee88466189d3344`
Corrective base: `b02ba5dc6d87997771d1a1563dab14123179a7f0`
R7B.2 base: `88900daf5a98659bb92046bb6e2a6d8a68f01c54`
R7B.3 base: `3dca538dd105d4f31959a59c035ef7cb298f1f66`
R7B.4 base: `888522b8808464a940ea678cd018dba4c45ebae5`
R7B.4 RED: `24638a1eec58a9cad106cfa6609e6804efb4c087`
R7B.4 functional implementation: `261368b07e629c71e581c7c37105239dc36f2af9`
R7B.4 final formatted/tested application: `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`
R7B.4 independently accepted checkpoint: `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`
R7C base: `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`
R7C RED: `a83cc4bd66dcc6102b4165b2f8dec3e780eb1c08`
R7C implementation: `96b31e7ccc9d65ff30cb626fff2afde28b9738e6`
R7C independently accepted checkpoint: `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`
R7D RED: `911bdf77263db394962ccd30516402cba2afd042`,
`eb0baf038153d38e4b71038619b9ede9efb01eb7`
R7D implementation: `82583b89f361054321a9b9ce6d882cf7f0513d7f`
R7D tested application: `fe22f2834c0ca565e63b2c1aceaf95386bf58267`
R7D independently accepted checkpoint: `1bd739a89d6f394cb4c27fb413f983ebd9174e03`
R7E RED: `8664269dce354fe3e3c21df5378bef521fb346ed`
R7E implementation/tested application: `967f80e2818e3ddcc7c870ce5acfe49ec3e2cccb`
R7E/R7E.1 independently accepted checkpoint: `47846be91f2d858f397210939e61da591002234e`
R7F/R7F.1 independently accepted checkpoint: `d0f1a6ddc99753b1821c27969070bc7735a5372b`
R7G RED: `d057f092d1c98fd00a866cfcf9b5e7c87d759274`
R7G implementation: `5ddae7f028b9cb33390b64aa8243caf4ad30a835`
R7G final tested source: `0f34f39376152ddb05af53086ed29c793d78a36a`
R7G independent verdict: `NEEDS FIX`
R7G.1 base: `de0ed8835afecfd93effc9f69ee229dc131b5a1c`
R7G.1 committed RED: `e033ace3915337f27ec1008edd13418664bfcfd1`
R7G.1 final application/schema revision: `bae5a99`
R7G.1 final tested source: `c2520df1d95274cc4b3f330c32312183caf6d7a8`
R7G.1 independent verdict: `NEEDS FIX`
R7G.2 base: `2a7e73b5bb44f085cad9c50c8779e8b4e61f084c`
R7G.2 committed RED: `9ad5bbc81bac9b4e729399b3879cdbb7a744dd2f`
R7G.2 implementation: `942d1698273a5d32b3d6b5643d47b79a4fdba453`
R7G.2 final tested application/schema: `dec5f842427d5f50a53c3591a269d9690006ee4e`
R7G.3 base: `56d1e7127103a7b335d399868e41dbb3a7e2e41f`
R7G.3 committed RED: `2c8b57b4c8cd96fc2f58de355af169a21cbcd0f4`
R7G.3 implementation: `403be669ab28fd23127a6153ae248608aec4ec38`
R7G.3 final tested source: `5effca2b8c86987e78d443a4f442f8a3e8a15c65`
R7G.4 base: `a61b785fd8eda1e7a32d0d32383706a31401686c`
R7G.4 committed RED: `e4ff8f3b72516606654819ad89f447024df5542a`
R7G.4 implementation/final tested source: `02851417cfbd2a34393a369293bdb16b5320b8f7`
R7G.4 independently accepted checkpoint / R7H base:
`b394073ba05f4eabc859e1169877312066467607`
R7H pilot harness/reproduction: `b690720cc5e9c4bd0679b56809847778f0ce7ad9`
R7H.1 committed RED: `dcd4656a78f82c122c17b8b9d309b72a2d44426c`
R7H.1 implementation/tested source: `8848b10b94c35e941add3fec18c45551a81d2607`
R7H rerun harness/tested source: `95886331ab1d408ef11c1193f1c3821b120cd0c7`
R7H.5 tested source: `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`
R7H.5/cumulative R7H independently accepted checkpoint / R7I base:
`f6427647fd2ba5d1819e0942fedbdba1319895c6`

## Context

R7 must be included in the next accumulated release. R7A established that the retained
`catalogue_illustration_*` graph is useful historical evidence but is not a safe orchestration
contract: it has no complete versioned rights/handoff/result/cleanup graph, uses the historical
factory state `published`, and contains a legacy Reviewer product-effect campaign path. The current
CatalogueMedia review and publication system is already authoritative and must not be duplicated.

R7B is limited to the additive state/authority foundation. It performs no provider request, render,
raster read/import, object-storage write, candidate registration, processing enqueue or publication.

Independent review marked the original R7B checkpoint `NEEDS FIX`: direct terminal inserts were
possible, permitted edges could not atomically persist their result fields, correction consumption
was unreachable for its service actor, source URL canonicalization erased path/query case, and
PostgreSQL did not reject every cross-lineage combination. R7B.1 corrects those foundation defects
without starting R7C. The original R7B package/report remain historical evidence.

Independent review also marked R7B.1 `NEEDS FIX`: replay relied on the current row rather than
durable transition history, audit creation remained repository-optional, SQL outcome checks admitted
NULL, actor/authority meanings diverged, child grants/parent lifecycle were incomplete, correction
consumption raced cancellation and durable mutable rows remained deletable. R7B.2 closes those
remaining foundation defects while preserving the R7B.1 corrections. R7C remains unstarted.

Independent review then marked R7B.2 `NEEDS FIX`: its structural actor pair did not bind Owner
operations to the job's exact authorized Owner or revalidate current user role; permissive parent
phases admitted forward work; most child mutations were not serialized with parent transitions;
compound correction replay applied current phase before historical receipt resolution; and
job-create replay omitted actor/correlation facts. R7B.3 closes these gaps without starting R7C.

Independent review retained those corrections but found that current-role and create-replay reads
could remain cached, generic replay inspected resources before exact scope authorization,
generation-packet membership was not sealed, rights-decision identities were ambiguous, all-zero
UUID rejection was incomplete and direct-SQL locking was overclaimed. R7B.4 closes these remaining
foundation gaps and corrected R7B–R7B.4 was independently accepted at `c62feb8...`.

R7C consumes that accepted foundation without introducing a generator or provider dependency. It
adds one provider-neutral exact-result registration service/CLI, the additive execution evidence
needed for restart-safe storage convergence and a bridge to the existing CatalogueMedia processing
worker. It does not grant the service Owner authority or add any product-effect transition.

R7C was then independently accepted at `3249728...`. R7D consumes that exact checkpoint and adds
only the bounded provider-visible export, interactive-file/local-stub adapter boundary, durable
dispatch/acknowledgement/result ingress and existing-worker execution. It makes no provider call,
stores no provider credential and stops at `accepted_for_qa`.

R7D was then independently accepted at `1bd739a...`. R7E consumes that exact checkpoint and adds
the executable versioned engineering rights policy, immutable legal blockers, exact technical and
factual QA, shared R7D/R7C eligibility and domain-separated receipt signing. It makes no legal
conclusion, live provider/model call or product/publication effect. Detailed policy is in
[ADR-R7-002](ADR-R7-002-rights-provenance-qa-policy.md).

## Decision

### Existing tables retained

- `catalogue_illustration_jobs`, item plans, references and attempts remain historical compatibility
  records. They are not rewritten, backfilled or treated as R7 authorization.
- `catalogue_media` and its derivative, moderation-audit, selection, suitability and item/cohort
  publication rows remain the only downstream media/publication boundaries.
- `background_jobs` remains a generic queue primitive. R7B does not enqueue a new worker kind.
- Existing Quick Publish and batch-publication authorization rows are not reused as R7 authority:
  their grants are deliberately bound to different Owner commands.

### Complementary typed graph

R7B adds one actor table and 15 explicit R7 concept tables: job, subject identity version, source
reference version, rights disposition, generation packet, render handoff, attempt, external result
receipt, technical QA result, factual/visual QA result, correction request, candidate-registration
operation, Reviewer recommendation, cleanup event and rollback event. A bounded packet-reference
join preserves a many-reference packet without hiding referential integrity in JSON.

The four downstream concepts — Owner moderation decision, selection, suitability and publication —
are not recreated. Candidate-registration operations can retain restrictive references to the
existing media/audit/selection/decision/publication rows when later stages legitimately produce
them. R7B never populates those result references.

### R7C exact-result registration

R7C adds no HTTP endpoint. An internal operator CLI invokes one application service with typed R7
identities and expected fingerprints; the receipt token comes only from the process environment.
The service resolves the fixed `r7-orchestrator` actor, grant and server-derived object keys. Caller
input cannot choose an actor, authority, grant, bucket or storage key.

Only one exact `prototype_illustration` result is executable. Registration requires a current exact
Owner, current lawful rights with no superseder/restriction, the exact sealed packet membership,
completed technical and factual/visual QA, exact receipt-bound bytes and unchanged item facts. It
creates a CatalogueMedia row with no participant submitter, enqueues the ordinary media processor
and records the registration atomically. The candidate remains non-public and needs the normal
Owner approval/selection/suitability/publication workflow.

Migration `20261102_0073` adds exact registration execution facts and append-only storage-stage
evidence. Exact replay is stable, changed facts conflict, duplicate item/output registration fails
closed and injected partial failures compensate only exact recorded keys. Because PostgreSQL and
object storage are not one transaction, storage progress is explicit; successful registration is
terminal while a later temporary cleanup failure is represented by append-only cleanup-required
stage evidence and can be retried exactly.

Critical identity, state, checksum, idempotency and authority fields are typed columns with foreign
keys and checks. JSON is limited to versioned bounded findings/instructions/diagnostics.

### R7D bounded external/interactive handoff

R7D adds no migration and no participant HTTP/UI. A recursive positive-schema builder exports
canonical byte-identical provider bundles from exact sealed packet facts. The adapter interface is
credential-free and has only `interactive_file_v1` plus a deterministic local test stub. A
provider/operator receives no application actor, database session, object-storage client,
credential, receipt token, authorization reference, bucket or storage key.

Dispatch and acknowledgement are immutable exact-fingerprint operations. Result ingress distrusts
provider claims, decodes/sniffs the raster, calculates checksum and dimensions server-side and
derives the sole result identity and R7C-compatible temporary key. It persists an encrypted
`BackgroundJob` intent before the cross-system write. The ordinary worker proves the live
lease/fence before storage access and again in the parent-first domain transaction.

Cancellation and timeout are rechecked at every effect boundary. Cancellation reconciles only the
exact deterministic temporary key; no prefix/bucket cleanup occurs. Identical replay converges,
changed facts conflict, terminal handoffs never resume implicitly and a stale worker cannot commit
or delete a newer worker's object. An already committed result remains honest immutable history.

At the R7D boundary the bounded service/worker could export, record handoff evidence and accept the
exact raster at `accepted_for_qa` but could not create successful QA evidence. R7E adds only the
fixed worker's exact QA operation family. Neither boundary invokes R7C automatically, moderates
CatalogueMedia, selects, decides suitability, publishes/unpublishes or recommends. Manual upload
remains independent and downstream-equivalent.

### R7E rights, provenance and QA boundary

R7E's `r7-rights-policy-v1` accepts only current complete PD, CC0 or attribution-complete CC BY 4.0
generation inputs with explicit transformation use and no restrictions. Ambiguous/custom/
incomplete evidence creates an immutable open legal-review blocker. Qualified resolution is
disabled; no Owner, Reviewer, service, worker or operator is treated as legal authority.

Source and rights corrections use immutable linear successors. One shared validator recomputes the
current exact Owner/item/subject/packet/instruction/reference graph for R7D export and R7C
registration. Registration additionally requires current passing exact technical and factual QA.
The fixed worker may record only exact bounded QA; it gains no Owner product authority.

Technical QA enforces stored bytes plus the exact sealed packet's limits. Factual evidence is a
test-only deterministic stub or a bounded protected operator reference; no live model is called.
Attempt completion remains explicit and does not automatically invoke R7C.

### Actor identity and authority

`r7_operation_actors` distinguishes `user`, `service`, `worker` and `system_recovery`.

- A user actor has an existing `users.id` and no non-user identity.
- A non-user actor has no user ID and has a nonblank allowlisted identity.
- Provider/model metadata is never an application actor.
- Every R7 write has an audit-correlation UUID and an operation kind.
- Actor kind and authority kind are exact pairs: user with Owner/Reviewer, service with bounded
  service, worker with bounded worker, and system recovery with system recovery. Mixed pairs fail
  before operation/edge checks.
- An Owner actor can be created only for a current active Owner Admin, and a Reviewer actor only for
  a current active Catalogue Reviewer. Every later user-authored operation rechecks current status
  and role; an immutable actor snapshot does not retain authority after revocation.
- Every Owner-authored operation for an existing job additionally requires
  `actor.user_id = job.authorized_owner_user_id`, the exact Owner operation family and exact job
  lineage. Rights evidence resolves that job through source reference and subject identity.
- The internal policy is deny-by-default. It binds actor kind/identity, operation kind, exact job,
  exact resource, expected state/version, request fingerprint, authorization/manifest reference and
  audit correlation. It does not issue Owner credentials or expose participant/private-media APIs.

R7B permits only foundation operations in isolated tests. Owner product-effect operations remain in
existing Owner-only services. Service, worker and Reviewer capabilities never include moderation,
selection, suitability, publication or revocation.

The legacy `record_campaign_review(..., apply=True)` path is fenced before replay lookup or any
lock/mutation: only an active Owner Admin may apply. An active Catalogue Reviewer may still request
the existing read-only preview (`apply=False`). R7F will add recommendation-only workflow.

## State machines

All mutable rows use a positive `lock_version`. PostgreSQL accepts an insert only in the aggregate's
defined initial state: job `draft`; handoff, attempt and candidate registration `prepared`; external
result `received`; correction `open`; cleanup and rollback `planned`. A transition requires exact
current state, `lock_version`, request fingerprint and authorization/manifest reference. Same
idempotency key plus the same canonical request and typed outcome is a replay; the same key with
different facts is a conflict. Replay is resolved from immutable audit history after authorization
and before stale current-state checks, so later valid transitions do not erase an earlier receipt.
Terminal states never reopen.

| Aggregate              | Allowed transitions                                                                                                                                                                                                                               | Terminal states                                                       | Capability family                                                                                                      |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Job                    | `draft→ready`; `ready→running/cancel_requested/failed`; `running→paused/cancel_requested/completed/failed`; `paused→running/cancel_requested/failed`; `cancel_requested→cancelled/failed`                                                         | `cancelled`, `completed`, `failed`                                    | Owner creates/authorizes/requests cancellation; bounded service alone advances execution; no hidden recovery edge      |
| Handoff                | `prepared→dispatched/cancelled/failed`; `dispatched→acknowledged/result_received/cancelled/timed_out/failed`; `acknowledged→result_received/cancelled/timed_out/failed`                                                                           | `result_received`, `cancelled`, `timed_out`, `failed`                 | bounded service only; no worker/provider application identity                                                          |
| Attempt                | `prepared→handoff_pending/cancelled/failed`; `handoff_pending→rendering/cancelled/failed`; `rendering→result_received/cancelled/failed`; `result_received→qa_pending/rejected/failed`; `qa_pending→correction_required/completed/rejected/failed` | `correction_required`, `completed`, `rejected`, `cancelled`, `failed` | bounded service only within exact job grant; accepted correction atomically creates exactly one next attempt           |
| External result        | `received→quarantined/rejected/failed`; `quarantined→accepted_for_qa/rejected/failed`                                                                                                                                                             | `accepted_for_qa`, `rejected`, `failed`                               | worker validates exact receipt only; no moderation/publication                                                         |
| Correction             | `open→accepted/rejected/cancelled`; `accepted→consumed/cancelled`                                                                                                                                                                                 | `rejected`, `consumed`, `cancelled`                                   | Reviewer may later recommend; Owner accepts/rejects product direction; service only consumes an accepted exact request |
| Candidate registration | `prepared→registering/cancelled/failed`; `registering→registered/failed/cleanup_required`; `cleanup_required→failed`                                                                                                                              | `registered`, `cancelled`, `failed`                                   | R7C bounded service only; R7B defines but does not execute it                                                          |
| Cleanup                | `planned→executing/cancelled`; `executing→completed/partial/failed`                                                                                                                                                                               | `cancelled`, `completed`, `partial`, `failed`                         | recovery/worker exact allowlist and exact target manifest only                                                         |
| Rollback               | `planned→executing/cancelled`; `executing→completed/partial/failed`                                                                                                                                                                               | `cancelled`, `completed`, `partial`, `failed`                         | system-recovery/Owner-authorized exact compensation only                                                               |

Cancellation is explicit. A cancelled job/operation is not resumable; a new authorization and new
ID/idempotency key are required. Retries create or advance the exact attempt allowed by the ceiling
and never repeat an Owner moderation/selection/suitability/publication decision.

Each successful transition records the last actor, audit correlation and sanitized outcome/failure
code on the current row and PostgreSQL creates exactly one immutable transition receipt in the same
transaction. The repository reads that receipt rather than inserting one independently.
Edge-specific typed outcomes atomically bind the handoff receipt, quarantine locator, correction
request, registered CatalogueMedia ID, or cleanup/rollback result and residual count.
Those fields are empty before their edge and immutable afterwards. Invalid or stale transitions
leave the transaction unchanged and return a bounded conflict.

Correction consumption is a dedicated atomic repository operation. Owner accepts, rejects or
cancels a correction; only `r7-orchestrator` with exact `CORRECTION_TRANSITION` authority may
consume an accepted correction. Consumption locks and rechecks job, failed attempt, correction,
packet and existing successor in fixed order. It links the old terminal `correction_required`
attempt and creates exactly one new `prepared` attempt with the same job/packet/subject lineage,
ordinal `+1`, a ceiling no wider than the job and a restrictive correction link. PostgreSQL
deferred constraints reject zero or multiple successors. Two-session tests prove both
cancellation-first and consume-first orderings without partial mutation.

Parent phase is an explicit fail-closed operation allowlist. Narrow Owner evidence preparation is
allowed before execution; service/worker forward work and correction consumption require
`running`; `paused` permits only listed Owner human decisions plus resume/cancel; cancellation and
terminal phases permit compensation only. Cleanup/rollback cannot revive a job. Repository and
PostgreSQL direct-write paths lock the parent job before evaluating phase and mutating a child.

Compound correction replay authorizes exact actors/scope, resolves the immutable consumed receipt
and exact successor, and only then applies current-phase gates to a genuinely new mutation. Its
identity binds both actors, all lineage IDs, grant, correlation, request/transition fingerprints,
version, ordinal, packet checksum, ceilings and successor command facts. Exact replay after later
pause/cancellation/terminal state creates no new attempt or audit. Job-create replay likewise binds
the created-by actor and audit correlation; neither is trace-only.

## Checksums and versioning

- `reference_record_checksum` is mandatory and binds canonical URL/local identifier, source
  type/role, author/publisher, access date, rights metadata, restrictions and version.
- `retained_asset_checksum` is optional and exists only when bytes may lawfully be retained. It does
  not establish lawful use.
- packet, instruction, external-result, technical-QA evidence, factual/visual-QA evidence and
  request/conflict fingerprints are separate SHA-256 values.
- subject, reference, rights and evidence corrections create successor versions linked with
  restrictive foreign keys; used evidence is not edited in place.

Canonical checksums use UTF-8 JSON with sorted keys, stable separators, Unicode preserved, explicit
nulls where the contract requires them, and SHA-256 over those bytes.

HTTP(S) source identifiers use versioned structural canonicalization: scheme and DNS hostname are
lowercased, the hostname uses Python's built-in IDNA codec, and default ports 80/443 are removed.
Path and query remain case-sensitive; percent escapes are validated and their hexadecimal digits are
uppercased without decoding. Fragments, userinfo, controls, spaces, backslashes, malformed escapes
and invalid hosts are rejected. Local/non-URL identifiers are trimmed only and are never subjected
to URL normalization. No stored historical checksum is rewritten by R7B.1.

## Migration and downgrade

One migration, `20261101_0072`, succeeds `20261031_0071`. It creates only the R7 foundation tables,
constraints, indexes and scoped validation functions/triggers. The migration was unreleased,
independently unaccepted and not deployed; the isolated bases that had received its old forms were
destroyed. R7B.1, R7B.2, R7B.3 and R7B.4 therefore correct `0072` in place rather than manufacturing a
compensating `0073`. No
shared/non-ephemeral dependency on the old form was found. No historical row is backfilled.
Downgrade drops only that additive scope and cannot alter R6/R7A data. PostgreSQL fresh upgrade,
`0071→0072`, downgrade/re-upgrade, one-head/current and autogenerate-drift checks are gates.

PostgreSQL is an independent fail-closed boundary: trigger functions mirror every allowed FSM edge,
validate initial states and edge outcomes, enforce actor/operation families, and reject mismatched
job/item/subject/packet/reference/rights/attempt/handoff/result/QA/correction/registration/media
lineage. Repository validation remains defense in depth, not the only protection.

Every mutable child authorization reference must equal the parent job grant. Forward handoff,
attempt, result, correction consumption, QA and registration work requires a `running` parent;
`draft`, `ready`, `paused`, `cancel_requested`, `cancelled`, `completed` and `failed` fail closed.
Cleanup/rollback remain separate explicit compensation FSMs in cancel/terminal phases and cannot
revive the parent job. PostgreSQL also owns exact transition-audit insertion and rejects
forged receipts. At the R7B.2 checkpoint 18 R7 tables rejected ordinary hard DELETE; later accepted
and R7G.1 additions bring the current count to 23. This does not claim protection from a schema owner
disabling triggers or using `TRUNCATE`; a distinct least-privilege runtime database role is not yet
proven.

### R7G–R7G.4 exact-target schema, rollback and durable-retention policy

Migration `20261103_0076` succeeds accepted `20261103_0075`. R7G.1 proved that `0076` had no shared
or non-ephemeral consumer and amended that unreleased/unaccepted revision in normal new commits.
It adds append-only exact Owner recovery grants and compensation authorizations/targets plus
cleanup/rollback resume linkage and sealing facts. Strict FK/check/uniqueness, grant/actor/lineage,
transition, target-manifest and ordinary-delete triggers keep exact per-target state reconstructible
after process or DB/storage failure. It does not rewrite R7B–R7F evidence or CatalogueMedia/
publication history; pre-R7G.1 compensation rows remain immutable history-only records.

Empty `0076 → 0075 → 0076` is supported. The migration intrinsically refuses when any R7G grant,
authorization, target, cleanup or rollback row exists, including active, terminal and resumed
shapes. A separate read-only application preflight also rejects automatic downgrade below `0075`
when registration-v2, attribution-v2 or retained R7 media exists. That wider preflight is not an
intrinsic Alembic guarantee. The required response is to stop R7 execution, preserve evidence and
use a compatible forward fix/application rollback. No automatic destructive export/delete is
authorized.

R7G.2 retains that same unreleased sole head after again proving no shared/non-ephemeral consumer.
It adds consumption-time session/Owner/grant checks, exact original-manifest parity, a deferred
complete grant-result-set constraint, terminal-cancellation state checks and the bounded truthful
`planned -> failed` compensation outcome. The downgrade restores the prior shared transition
validator and continues to refuse data-bearing R7G shapes. No accepted migration through `0075`
changes.

R7G.3 retains the same unreleased head after repository/remote inspection confirms that `0076`
remains confined to independently unaccepted R7G-series work branches. It adds a constrained
durable R7 background authority payload, canonical result identity/reference/fingerprint,
grant/session/Owner commit-time serialization and exact deferred background linkage. No accepted
migration through `0075` changes and no `0077` is introduced.

Operational compensation and schema downgrade remain different operations: cleanup/rollback can
delete only exact authorized operation-owned objects while preserving immutable records; it cannot
undo Owner moderation, selection, suitability or publication.

### R7G.2 current-facts and effect contract

Independent review marked R7G.1 `NEEDS FIX`. The protected Owner boundary, exact targets,
subject-scoped lineage, attempt ceiling, dry-run and product-effect fences remain, but authority
must be based on current facts rather than immutable prior targets alone.

Grant issuance and consumption lock/recompute the current item, merge/deletion state, job, subject,
registration, packet membership, source/rights/legal facts, complete QA, exact result, media
ownership and product effects. The whole submitted request fails before authority/effect if one
subject is stale. The worker repeats this check immediately before each effect.

Resume/extension keep the exact original manifest and use a separate strict per-registration
prior-selection map. Completed subjects remain represented but closed; one eligible prior has one
successor; exact replay is stable. Grant issuance has its own nonce: a fresh authenticated Owner
may replace an expired/session-invalid unconsumed grant for the unchanged operation, but old and
consumed grants cannot reauthorize execution.

The grant is consumed and result-sealed before dependent rows are inserted. A deferred PostgreSQL
constraint proves the complete exact authorization/event/background set at commit. PostgreSQL and
the worker require the exact current session, Owner, action, manifest, event and result parity.
PostgreSQL time controls grant/session validity, lease/deadline and the final effect decision.

The physical storage boundary is provider-native deletion of the exact immutable version already
inspected. Garage 2.3 exposes no such version, so it fails closed as
`residual/atomic_delete_unavailable` and retains bytes for bounded manual recovery. Conditional
self-copy followed by unconditional delete is prohibited because it can delete a post-copy
replacement. Exact-key application behavior and absence of prefix/bucket discovery remain fixed.

Historical cancellation replay is authenticated before the mutation-state gate. A first new
cancellation is permitted only for `planned`/`executing`; terminal work conflicts with zero new
authority. A terminal pre-effect failure may record the bounded truthful `planned -> failed`
outcome without weakening other compensation transitions.

Independent review retained R7G.2 evidence but did not accept the implementation. It reproduced
commit-after-authority-invalidation, selected-only resume validation, incomplete deferred
result/background identity and mutable literal-null S3 version handling.

### R7G.3 commit-time authority and versioned-storage contract

Grant consumption and the deferred complete-set check use the same lock order: grant, issuing
session, Owner user. Both re-evaluate session revocation/idle/absolute expiry, current active
non-deleted Owner role and grant state/expiry with PostgreSQL `clock_timestamp()`. The lock winner
defines the linearization point: authority-first makes revocation wait; revocation-first makes
authority fail. Expiry at commit also fails the complete transaction.

The full original manifest is the immutable authority/safety set. Issue, consume and resume lock
and revalidate every retained subject even when it is completed and not selected for another
effect. The selected-prior map only controls successor creation; it never narrows validation.

PostgreSQL canonically derives the result identity map, result reference and result fingerprint.
Every selected entry binds the exact action, registration, event, authorization, background-job
ID/kind and target map. The R7 background job carries an immutable allowlisted authority payload
whose fingerprint is checked against the grant. Extra, missing, substituted or forged durable
sets cannot commit.

Storage deletion requires a non-empty non-null immutable version and bucket status exactly
`Enabled`. After version-specific deletion, exact-key `HEAD` must prove absence. An older, newer or
concurrent object at the same key remains a visible retained residual; `objects_deleted_at` and
cleanup completion stay unset. Garage and suspended/disabled/unverifiable providers never receive
the destructive delete.

Independent review retained those R7G.3 correction groups but assigned the package `NEEDS FIX`:
generic terminal-job pruning still selected its immutable exact-authority background rows and the
database correctly rejected their deletion, which could abort worker startup before polling.

### R7G.4 durable authority-job retention contract

R7 exact cleanup/rollback jobs with non-null `r7_authority_payload` are durable members of the
grant/authorization/event/target/result graph. Generic `SUCCEEDED`/`DEAD` pruning may delete only
rows with a null authority payload. Ordinary retention periods and worker maintenance remain
active; the correction does not catch/ignore a database error or suppress startup pruning.

Migration `0076`, its durable-delete trigger and restrictive compensation-authorization foreign
key are unchanged. A direct deletion remains forbidden, while real startup and repeated pruning
must retain the complete exact graph and still remove eligible ordinary history. Any future R7
archival/deletion lifecycle requires a separate audited whole-graph policy and is not inferred
from operational retention.

## Publication terminology

Historical `CatalogueIllustrationJob.status='published'` means only a retained factory-era state.
New R7 states use `completed`, `registered` and `processed`; none means public. Current public
availability continues to require the existing exact media selection, current suitability and valid
item/cohort publication projector.

## Human review and remaining separately authorized packages

Corrected R7F/R7F.1 are independently accepted. Reviewer remains append-only advisory;
service/worker retains no moderation authority; manual media remains independent. Independent
review marked R7G and R7G.1 `NEEDS FIX` and did not accept R7G.2. R7G.3 retains the protected
Owner-authenticated grant/cancel API and adds no participant/public UI. Its repeatable read-only
plan and commit-linearized exact grant feed only sealed leased cleanup/rollback worker operations
and create no Owner product effect.

- R7G: independent `NEEDS FIX`; historical local evidence retained.
- R7G.1: independent `NEEDS FIX`; historical local evidence retained.
- R7G.2: evidence retained; implementation not independently accepted.
- R7G.3: historical local `PASS`; independent `NEEDS FIX` for the generic retention collision.
- R7G.4: independently accepted with cumulative R7G at `b394073...`.
- R7H: `NEEDS FIX`; mandatory text-only success cannot pass the minimum-reference seal.
- R7H.1: focused versioned evidence-mode correction is locally green at additive head
  `20261108_0077`, but the shared final backend gate exposes unaligned operational head tooling.
- conditional R7H rerun: P1-P8 and focused R7 gates pass, but full backend ends
  `4 failed, 2323 passed, 2 skipped`; overall `NEEDS FIX`, browser gate not run.
- R7H.2: operational `0077` alignment and deferred browser gate are locally complete at
  implementation `3104e947...` / harness `ca19d1f...`; independent review records `NEEDS FIX`.
- R7H.3: strict complete revision checks, actual isolated INFRA-2B restore and chronological
  A-before-B publication continuity are locally implemented at tested source `659ccc7...`.
- R7H.4/R7H.5: exact local destination, libpq-client and buildx isolation close the remaining
  restore-tooling findings; corrected cumulative R7H is independently accepted at `f642764...`.
- R7I: cumulative matrix is locally `PASS`; independent whole-R7 acceptance remains pending.

R7H authorization allowed at most eight isolated subjects and no live provider/research or
publication effect. Its P2 reproduction proves zero downstream effect but also establishes that
the accepted `research_grounded_text_only` mode is absent from the current seal/eligibility
implementation. R7H.1 must preserve reference-backed rights gates while adding explicit versioned
text-only evidence semantics before the complete pilot can be rerun.

### R7H.1 versioned packet-evidence contract

One immutable version-1 mode defines every packet's evidence shape. Licensed visual conditioning
retains the existing nonempty contiguous generation-input memberships, exact current source/rights
versions and byte-for-byte fingerprint. Text-only has zero memberships and binds a complete exact
factual dossier. Owner-guided reconstruction also has zero OMA-managed memberships and binds a
current Owner attestation; it is accepted only by the interactive/manual handoff, stores/transmits
no third-party URL or pixel and makes no licence or qualified-legal-review claim.

The dossier binds the packet, subject identity, current CatalogueItem facts, target granularity,
view and bounded required facts. The guided attestation additionally binds the current authorized
Owner, dossier and explicit responsibility/no-retention/no-clearance/new-rendering declarations.
Python and PostgreSQL independently validate and fingerprint these records. Unknown versions,
incomplete evidence, nonvisual memberships, stale facts/identity or direct/automated guided
handoff fail closed.

Migration `20261108_0077` backfills old assembling/sealed packets as licensed visual without
rewriting packet JSON/checksum/fingerprint and blocks lossy downgrade when nonvisual packets exist.
The legacy-named `reference_set_fingerprint` stores the exact mode-specific packet-evidence
fingerprint. Downstream QA/registration/media review remain mandatory and create no automatic
approval, selection, suitability, publication or revocation.

### R7H conditional-rerun disposition

Eight fresh isolated P1-P8 subjects pass the production-shaped pilot harness with no live provider,
selection, suitability, publication or revocation effect. The shared full backend suite nevertheless
finds a separate operational compatibility defect: `p7_6_postgres_smoke.py`,
`p7_13_backup_restore_smoke.py`, `infra2b_cloud_restore_drill.py` and deploy-safety still encode
head `20261103_0076` while the repository/database head is `20261108_0077`. The frozen-source rule
forbids repairing that newly found foundation defect in Phase B. The exact pilot evidence is
retained, but it is not acceptance; R7H remains `NEEDS FIX` until a bounded R7H.2 proves the
`0076 -> 0077` previous/current-head operational contract and completes the deferred gates.

### R7H.2 operational tooling and UI closeout

One explicit release-tooling constant names `20261108_0077`; an independent migration-graph parser
and strict database-current parser reject stale, missing, branched or multi-current states. P7.6
and P7.13 use that contract and retain `20261103_0076` only as the predecessor exercised by the
real local upgrade/restore path. The `0077` migration and product schema are unchanged.

The deferred browser gate reuses the existing R7F workspace and strengthens only synthetic test
fixtures. Reviewer remains advisory and Owner decisions still stop before selection, suitability
and publication. A separately seeded published image remains public through recommendation,
approval, rejection and tamper failure. R7H.2 does not authorize or implement R7I, R8, release or
deployment. Historical R7H/rerun `NEEDS FIX` records remain historical truth.

### R7H.3 strict schema, restore and publication-continuity closeout

The expected release head remains an independent constant. Repository inspection requires one
literal revision/down-revision declaration per migration and rejects missing parents, duplicates,
cycles and unsupported declarations. Database inspection consumes the complete restored
`alembic_version` row set and accepts exactly one row equal to `20261108_0077`; an arbitrary extra
identifier cannot disappear during parsing.

INFRA-2B restore must bind the declared source revision, immutable backup metadata and actual
restored database revision before migration. A disposable local PostgreSQL/Garage/restic adapter
executes current `0077`, contradictory-declaration rejection and historical `0076 -> 0077` paths,
including R7 function/trigger/constraint checks and an expected immutable-packet rejection. It
does not test or authorize the protected Cloud.ru entry point.

The browser acceptance fixture publishes A through the normal exact selection/suitability/item
publication services before it creates B inputs. Registration, real worker processing and later
Reviewer/Owner review of B must retain A's exact active identities and public projection with zero
revocation; B receives no selection, suitability or publication effect. Guest and Ordinary read
the complete allowlisted public DTO, while protected role denials remain unchanged.

### R7H.4 local restore-isolation closeout

The local INFRA-2B adapter is test-only but fail-closed independently: it discards target-affecting
Docker/Compose/restic inheritance, accepts only one unambiguous local Unix Docker endpoint, and
validates the effective rendered package Compose destinations before any daemon operation. The
direct seed/verify fixture separately requires exact `test` environment and exact
`source-db/smc_p713_source_test` or `restore-db/smc_p713_restore_test` identity before constructing
its database engine. Query overrides, swapped roles and unknown destinations are rejected without
printing credentials or a full DSN.

This is a local operational test boundary only. It does not alter the protected Cloud entry point,
global Docker configuration, migration, product behavior, publication or authority policy.

### R7H.5 client and builder override closeout

The direct test fixture also rejects nonempty `PGHOSTADDR`, `PGSERVICE` and `PGSERVICEFILE`
before constructing its database engine, so an allowlisted URL cannot be redirected by inherited
libpq client settings. The local adapter invokes Compose build through the explicit already
validated Docker context and built-in `default` docker-driver builder; environment and saved
buildx choices do not receive a command or build context. Startup uses `--no-build`.

These are local test-tool boundaries only. No production/cloud entry point, migration, product,
publication or provider authority changes.

### R7I cumulative acceptance disposition

Owner records corrected cumulative R7H as independently accepted at exact checkpoint
`f6427647fd2ba5d1819e0942fedbdba1319895c6`. R7I freezes that checkpoint and reconciles all eleven
mandatory section 12 requirements and section 14 criteria against exact source/schema/API paths,
tested SHAs and verified evidence applicability. It changes documentation/evidence only.

The local disposition is `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`.
Explicit independent cumulative R7 acceptance remains an external gate and is not self-awarded.
No accumulated candidate, R8, production migration, release or deployment is authorized by this
disposition.

## Consequences

The schema is intentionally explicit and larger than the historical four-table factory graph. This
cost preserves independent evidence versioning, restrictive deletion, auditable non-user identity,
bounded retries and clean separation from publication. Manual CatalogueMedia remains a fully
functional fallback and has no dependency on R7 availability.
