# R7 Controlled Media Recovery Contract

**Date:** 2026-11-08

**Status:** corrected cumulative R7H independently accepted at frozen checkpoint `f642764...`;
historical R7H/correction dispositions remain unchanged; R7I cumulative matrix is locally `PASS`,
pending explicit independent cumulative R7 acceptance

**Decision:** R7 is included in the next accumulated release by Owner decision

**Scope:** provider-neutral recovery, candidate preparation and controlled handoff into the existing
CatalogueMedia workflow

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Evidence labels

Every material conclusion in this contract uses one of these labels:

- **[directly verified]** — inspected in the exact R7A repository checkout;
- **[source-confirmed]** — established by current application source;
- **[test-confirmed]** — asserted by a current repository test, without rerunning it in R7A;
- **[migration/schema-confirmed]** — established by models or Alembic history;
- **[historical-evidence-confirmed]** — present only in retained historical manifests/reports;
- **[not verified]** — not established at the R7A boundary;
- **[requires implementation]** — a required R7 capability not yet present;
- **[requires qualified legal review]** — a legal conclusion that engineering evidence cannot make.

R7A is read-only with respect to application state. Historical reports, manifests and ignored
artifacts are evidence inputs, not executable instructions or current production truth.

## 2. Owner decision and package boundary

**RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION.**

The inclusion decision is final for this programme stage. R7A narrows R7 into safe, bounded,
independently reviewable implementation slices; it does not reconsider inclusion, substitute a
manual-only process or authorize R8. **[directly verified]**

R7A changes documentation only. It does not create a schema, API, service identity, media candidate,
storage object, provider request, generation attempt or pilot. **[directly verified]**

Manual CatalogueMedia upload remains a first-class fallback and uses the same downstream gates.
It does not satisfy the mandatory R7 integration by itself. **[source-confirmed]**

### 2.1 R7B implementation checkpoint

R7B starts from independently accepted R7A SHA
`4ce9b725dfaf8be7cfd553c61ee88466189d3344` and locally implements the contract/schema/authority
foundation at tested application/test SHA `ac7b32aa4ee40b6da60a7dd56d38a9a88a467227`.
Migration `20261101_0072` is the sole additive successor to `20261031_0071`. The implementation
adds typed provider-neutral state/evidence, exact database-enforced FSM transitions, immutable
checksummed records, restrictive relationships, typed transition audit and deny-by-default exact
service/worker/recovery identities. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

R7B also fences the retained campaign apply path to active Owner authority, leaves Reviewer preview
read-only, and proves that legacy factory status `published` cannot create a public projection.
It adds no endpoint, frontend, provider call, render, raster/storage ingress, processing enqueue,
candidate-registration executor, recommendation UI/API, pilot or production mutation.
Independent review subsequently marked this R7B checkpoint `NEEDS FIX`; its local result remains
historical evidence rather than acceptance. **[historical-evidence-confirmed]**

R7A's historical report text said “17 entities/equivalents”; its actual matrix has 19 rows: 15 new
R7 concepts and four retained downstream CatalogueMedia concepts. R7B records this correction
prospectively without rewriting the historical R7A evidence.

### 2.2 R7B.1 corrective checkpoint

R7B.1 starts exactly from final R7B documentation SHA
`b02ba5dc6d87997771d1a1563dab14123179a7f0`. Its tested application/tests SHA is
`82d462900e6ca07334cfacd769bfd4e6f95309dc`; independent acceptance remains pending.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

The corrective contract adds database-enforced initial states to all eight mutable aggregates,
typed edge-specific transition outcomes, an atomic accepted-correction consumption/next-attempt
operation, structural case-sensitive URL canonicalization and fail-closed cross-lineage triggers.
The PostgreSQL transition function is exhaustively compared with every Python state pair, and the
complete backend suite passes at the tested SHA. The unreleased migration `20261101_0072` was
corrected in place after destruction of all isolated bases carrying its old form; no `0073` was
created and no shared/non-ephemeral old-`0072` dependency was found. **[directly verified]
[migration/schema-confirmed] [test-confirmed]**

R7B.1 performs no provider request, generation, raster/storage ingress, CatalogueMedia registration,
endpoint/UI work, pilot or production action. It does not authorize R7C. **[directly verified]**

### 2.3 R7B.2 durable-foundation checkpoint

Independent review marked R7B.1 `NEEDS FIX` while preserving its useful corrections. R7B.2 starts
exactly from `88900daf5a98659bb92046bb6e2a6d8a68f01c54`; tested implementation/tests SHA is
`55946db978be6eca815edcfdb64c3ac7d0af485d`. Independent acceptance remains pending.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

R7B.2 makes PostgreSQL the owner of exact immutable transition receipts, supports authorized
historical replay after later transitions, closes every mandatory NULL outcome, enforces exact
actor/authority pairs, binds every mutable child to its job grant and blocks forward work after
cancel/terminal parent state. It serializes correction consumption with cancellation and rejects
ordinary DELETE across all 18 R7 tables. Cleanup/rollback remain explicit compensation FSMs and no
hidden recovery/job edge is added. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

The delete trigger is a runtime invariant, not a claim against a PostgreSQL schema owner or
`TRUNCATE`; a distinct least-privilege runtime DB role is not yet proven. Migration
`20261101_0072` remains the sole/current head and was corrected in place because it remains
unreleased, independently unaccepted and without a shared/non-ephemeral consumer. R7B.2 makes no
provider, raster/media/storage, candidate-registration executor, endpoint/UI, pilot or production
change and does not authorize R7C. **[directly verified]**

### 2.4 R7B.3 exact Owner/phase/replay checkpoint

Independent review marked R7B.2 `NEEDS FIX` while retaining its database-owned audit, ordinary
replay, outcome, lineage, correction-ceiling and deletion guarantees. R7B.3 starts exactly from
`3dca538dd105d4f31959a59c035ef7cb298f1f66`; tested implementation/tests SHA is
`10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`. Independent acceptance remains pending.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

R7B.3 binds every Owner operation to the current active role and the job's exact
`authorized_owner_user_id`, revalidates Owner/Reviewer role at actor creation and use, and applies a
fail-closed parent-phase allowlist. Forward service/worker work and correction consumption require
`running`; compensation is limited to cancellation/terminal phases. Repository and PostgreSQL
child writes serialize on the parent row. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

Compound correction replay resolves the immutable receipt/successor before current execution
gates, while a new mutation remains phase-locked. Exact identity binds both actors, lineage, grant,
correlation, fingerprints, version, ordinal, packet checksum, ceilings and successor facts.
Job-create replay also binds actor and correlation. No endpoint, provider, raster/storage,
candidate executor, UI, pilot or production action is added. **[directly verified]
[test-confirmed]**

### 2.5 R7B.4 fresh authorization/packet-seal checkpoint

R7B.4 starts exactly from final R7B.3 documentation SHA
`888522b8808464a940ea678cd018dba4c45ebae5`; tested implementation SHA is
`261368b07e629c71e581c7c37105239dc36f2af9`, with formatting-only application successor
`d54454d9c5b86c57cb502ce4895e0bfaf7b98d98` used for final gates. Corrected cumulative R7B–R7B.4
was independently accepted at `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

Every user-authorized command refreshes the current user role before scope or replay lookup. The
generic transition path scopes and locks the parent to the exact Owner or non-user grant before it
loads the child or receipt; known idempotency does not disclose a foreign resource. Create replay
refreshes the current job row. **[source-confirmed] [test-confirmed]**

Generation packets now move from `assembling` to `sealed` exactly once. Each ordered membership is
attributed, and both Python and PostgreSQL compute the same canonical SHA-256 membership
fingerprint. Sealed membership is immutable and attempts, handoffs, factual QA and registration
lineage verify that exact seal. Rights dispositions currently accept only the current exact
authorized Owner; qualified-legal/operator authority remains fail-closed until R7E models it.
Repository and database paths reject all-zero R7 identities. **[source-confirmed]
[migration/schema-confirmed] [test-confirmed]**

Repository writes keep parent-first lock order. Raw direct child SQL can hold the child before its
trigger locks the parent and may receive SQLSTATE `40P01`; the supported direct-SQL contract is
whole-transaction rollback and retry, with no surviving partial mutation or receipt. No endpoint,
provider, raster/storage, candidate executor, UI, pilot or production action is added.
**[source-confirmed] [test-confirmed]**

### 2.6 R7C provider-neutral registration checkpoint

R7C starts exactly from independently accepted R7B.4 SHA
`c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`. Its behavior-level RED contract is committed at
`a83cc4bd66dcc6102b4165b2f8dec3e780eb1c08`; implementation is
`96b31e7ccc9d65ff30cb626fff2afde28b9738e6`. Additive migration `20261102_0073` succeeds the
accepted `20261101_0072` without rewriting it. **[directly verified]
[migration/schema-confirmed] [test-confirmed]**

One internal CLI and application service validate the exact current Owner-authorized job, subject,
sealed packet, attempt, handoff, result, lawful rights, completed QA and receipt-bound bytes. The
fixed `r7-orchestrator` service identity derives exact media/job/storage identities server-side and
cannot impersonate Owner or perform moderation, selection, suitability, publication or revocation.
No HTTP route or UI is added. **[source-confirmed] [test-confirmed]**

The exact raster enters ordinary CatalogueMedia quarantine and the normal processing worker. It
does not become approved or public. Exact replay is stable; changed facts and duplicate exact
item/output registration conflict; restart checkpoints and exact-key compensation cover every
cross-database/storage boundary without broad orphan scanning. Manual upload remains independent
and downstream-equivalent. **[source-confirmed] [test-confirmed]**

R7C is bounded to `prototype_illustration`; it neither exports a packet nor accepts a general
provider result. Provider/generator calls, handoff execution, Reviewer recommendation, pilot and
production remain outside the package. **[directly verified]**

### 2.7 R7D bounded handoff checkpoint

R7D starts exactly from independently accepted R7C SHA
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`. Its behavior-level RED contract is committed at
`911bdf77263db394962ccd30516402cba2afd042` and
`eb0baf038153d38e4b71038619b9ede9efb01eb7`; implementation is
`82583b89f361054321a9b9ce6d882cf7f0513d7f`; exact tested application is
`fe22f2834c0ca565e63b2c1aceaf95386bf58267`. No migration is added and sole/current head remains
`20261102_0073`. **[directly verified] [test-confirmed]**

One recursive positive-schema builder creates canonical provider-visible bytes from exact sealed
packet facts. A narrow adapter protocol accepts no database/storage/settings/authority object. Its
only implementations are the operator-assisted `interactive_file_v1` contract and a deterministic
local stub; the exercised stub has a direct no-socket regression. Backend generator calls,
credentials and live-provider tests are absent. **[source-confirmed] [test-confirmed]**

Result ingress validates actual decoded raster bytes and server-computes type, dimensions and
checksum. Result UUID and temporary key are server-derived. An encrypted durable
`r7_result_ingress` intent is queued before the exact object write, and the ordinary shared worker
uses its existing lease/heartbeat/retry/redacted-error boundary plus a second lease proof in the
atomic R7 commit. Dispatch, acknowledgement, timeout, cancellation and result replay are exact and
idempotent; changed facts conflict. **[source-confirmed] [test-confirmed]**

Cancellation reconciles only the exact derived key. Timeout rejects a late result. Stale workers
cannot commit or delete another lease owner's object. Historical result/registration replay remains
truthful after later terminal parent states. The end-to-end regression proves checksum equality
from R7D ingress through explicitly supplied QA, explicit R7C registration and the ordinary media
worker. R7D itself stops at `accepted_for_qa` and creates no QA, candidate, moderation, selection,
suitability or publication effect. **[source-confirmed] [test-confirmed]**

Independent review accepted R7D at
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. **[historical-evidence-confirmed]**

### 2.8 R7E rights, provenance and QA checkpoint

R7E starts exactly from accepted R7D SHA
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. RED contract is
`8664269dce354fe3e3c21df5378bef521fb346ed`; exact tested implementation is
`967f80e2818e3ddcc7c870ce5acfe49ec3e2cccb`. Additive migration `20261103_0074` is sole/current.
**[directly verified] [migration/schema-confirmed] [test-confirmed]**

`r7-rights-policy-v1` validates only complete PD, CC0 or attribution-complete CC BY 4.0
engineering-policy evidence. Ambiguous/custom/incomplete evidence becomes an immutable open
legal-review blocker; qualified resolution is disabled and no application role is treated as legal
authority. Source and rights corrections are immutable linear successors. **[source-confirmed]
[test-confirmed]**

One shared gate recomputes current exact Owner/item/subject/packet/instruction/reference evidence
for R7D and R7C. Technical QA binds actual stored bytes and exact packet constraints; factual
evidence is a test-only deterministic stub or protected operator reference. Only current exact pass
evidence may complete the attempt or satisfy a new R7C registration. No live provider/model call,
automatic registration or product/publication effect exists. **[source-confirmed] [test-confirmed]**

Independent review retained those foundations but marked R7E `NEEDS FIX`: R7C did not preserve
required CC BY public credit, the factual rubric admitted a partial pass, application completion
did not explicitly bind the external result to the exact attempt, and the documented source
checksum scope exceeded its implementation. **[historical-evidence-confirmed]**

### 2.9 R7E.1 public attribution and QA closeout

R7E.1 starts exactly from R7E documentation SHA
`11c2efc3d01ce8821eed4c6687d6d82eec2cf6c6`. RED contract is
`05b9ce511e413cfb7e8c45da0f1809ea770610ad`; tested application is
`ccfd22aff52ae807f1b9388087706b600ce947f9`. Additive migration `20261103_0075` is sole/current.
**[directly verified] [migration/schema-confirmed] [test-confirmed]**

`r7-public-attribution-v1` derives only exact Owner-recorded CC BY credit from the current eligible
packet rows. PD/CC0 produces `false/null`; multiple CC BY values preserve packet order, normalize
whitespace, deduplicate exact text and use the U+0020/U+00B7/U+0020 delimiter. The projection
fingerprint binds the exact
rights set. Unsafe output blocks R7D before dispatch, and R7C v2 stores/revalidates exact projection
evidence before prepare, under the locked commit and on replay. The resulting media remains an
inactive ordinary CatalogueMedia candidate. **[source-confirmed] [test-confirmed]**

`r7-factual-visual-qa-v2` requires all four identity/geometry/colour/markings findings to pass and
derives fail/needs-review from the two explicit blocker codes. Python and PostgreSQL prevent an
incomplete rubric from completing an attempt. Application completion locks the result and proves
its exact attempt/job identity before transition. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

`r7-source-reference-checksum-v2` now binds job, subject, reference key/version and both original
and canonical source identifiers in addition to the previously recorded source, rights, policy and
retention fields. Historical source schema v1 and registration v1 remain preserved but fail closed
for new actions; there is no permissive backfill. PostgreSQL enforces structural and transition
parity, while canonical cryptographic recomputation remains an application responsibility.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

### 2.10 R7G–R7G.4 deterministic recovery checkpoint

Corrected R7F/R7F.1 were independently accepted at exact documentation SHA
`d0f1a6ddc99753b1821c27969070bc7735a5372b`. R7G committed RED is `d057f09...`, implementation is
`5ddae7f...` and final tested source is `0f34f39...`; independent review marked it `NEEDS FIX`.
R7G.1 starts from exact R7G documentation SHA `de0ed883...`, has committed RED `e033ace...`, final
application/schema revision `bae5a99...` and final tested source `c2520df...`; independent review
also marked it `NEEDS FIX`. R7G.2 starts from exact R7G.1 documentation SHA `2a7e73b...`, has
committed RED `9ad5bbc...`, implementation `942d169...` and final tested source `dec5f84...`.
Independent review retained its evidence but did not accept its implementation. R7G.3 starts from
exact R7G.2 documentation SHA `56d1e71...`, has committed RED `2c8b57b...`, implementation
`403be66...` and final tested source `5effca2...`.
Amended unreleased migration `20261103_0076` remains the sole/current head. **[directly verified]
[migration/schema-confirmed] [test-confirmed]**

`r7g-manifest-v1` is the one strict planner/executor fact envelope. It binds exact item, job,
registration, packet, rights, QA and result fingerprints; canonical ordering/digest, 10 default/25
hard subjects and 15-minute execution policy are enforced. A ten-minute server-issued
`R7OwnerRecoveryGrant` additionally binds the authenticated exact current Owner/session, action,
full locked graph, per-subject prior/expected event maps, exact target manifests, nonce,
idempotency and audit correlation. The CLI consumes but cannot mint this authority.
**[source-confirmed] [migration/schema-confirmed] [test-confirmed]**

`R7CompensationAuthorization` and `R7CompensationTarget` retain exact durable authorization,
lineage, object facts, processor boundary, chain ID/offset/limit and outcomes. Resume preserves the
exact original manifest and uses a separate strict per-registration prior map; one eligible prior
has at most one successor and completed subjects remain represented but do not reopen. The chain
budget is three normal attempts plus one separately Owner-authorized extension. **[source-confirmed]
[migration/schema-confirmed] [test-confirmed]**

Grant issue and consumption lock/recompute the current item, job, subject, registration, packet,
references, rights/legal, complete QA, external result, media ownership and product-effect graph.
A stale subject rejects the whole submitted request. The grant is consumed/result-sealed before
dependent rows are inserted; a deferred PostgreSQL invariant proves the complete authorization,
event and background result set. PostgreSQL independently verifies the current Owner/session,
action, manifest and result parity. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

The ordinary worker locks/revalidates the exact consumed grant, current graph, live lease,
cancellation, event, authorization and target immediately before every effect. PostgreSQL time is
authoritative. Storage mutation requires provider-native deletion of the exact immutable version
already inspected. Tested Garage exposes no such version; it fails closed as
`residual/atomic_delete_unavailable` and retains the object for bounded manual recovery.
Conditional copy followed by unconditional delete is not atomic and is prohibited. There is no
bucket/prefix listing or neighbour discovery in the application path. **[source-confirmed]
[test-confirmed]**

R7G.3 serializes the grant, exact issuing session and exact Owner in that lock order and repeats
current session/role/status/deletion/grant-expiry checks at deferred commit using PostgreSQL time.
The full original manifest is validated independently of the selected effect subset. PostgreSQL
recomputes the result identity/reference/fingerprint and proves exact event, authorization and
immutable allowlisted background-job ID/kind/payload linkage. **[source-confirmed]
[migration/schema-confirmed] [test-confirmed]**

Storage deletion now additionally requires bucket versioning exactly `Enabled` and rejects
missing/empty/literal-null versions. An exact-key post-delete `HEAD` must prove absence; any older,
newer or concurrent object leaves an explicit retained residual and no cleanup completion. Real
Garage proves the unsupported fail-closed path; Enabled/Suspended/Disabled S3-compatible behavior
is covered by deterministic contract tests without a live external provider. **[source-confirmed]
[test-confirmed]**

Dry-run uses one `REPEATABLE READ READ ONLY` transaction and returns no mutation token. Empty schema
round trip is supported. Migration `0076` intrinsically blocks downgrade for its grant/
authorization/target/event rows; the wider v2-registration/attribution/retained-media check is a
separate read-only operational preflight. Both require evidence-preserving forward fix/application
rollback rather than destructive migration. **[source-confirmed] [migration/schema-confirmed]
[test-confirmed]**

R7G.3 retains a protected Owner-only internal administration API but adds no ordinary/public UI,
provider call, Owner product effect or pilot. **[directly verified]**

Independent review retained the R7G.3 authority/storage corrections but assigned `NEEDS FIX` after
confirming that generic 30/90-day terminal-job pruning selected durable R7 authority rows. R7G.4
adds a null-`r7_authority_payload` condition to both generic pruning predicates. Ordinary history
still expires; exact R7 jobs remain linked to the complete durable graph, direct deletion remains
blocked, and worker startup/repeated maintenance remain healthy. Migration `0076` is unchanged.
**[source-confirmed] [test-confirmed]**

## 3. Reconciliation result

### 3.1 Foundations that already exist

- The manual Owner upload/finalize flow validates rights declarations, uploads to a bounded
  quarantine namespace, processes exact bytes, creates derivatives and leaves a candidate at a
  non-public review boundary. **[source-confirmed] [test-confirmed]**
- `CatalogueMedia`, derivatives, explicit selection, suitability and append-only item publication
  form the authoritative public-media boundary. Technical approval alone is not publication.
  **[source-confirmed] [migration/schema-confirmed] [test-confirmed]**
- Quick Publish and selective batch publication already demonstrate durable, idempotent Owner
  authorization without giving the worker general Owner credentials. They are patterns, not R7
  authorization primitives. **[source-confirmed] [test-confirmed]**
- `CatalogueIllustrationJob`, item plans, references and attempts preserve useful historical
  identity, reference, provider/model and QA evidence. **[migration/schema-confirmed]**
- The current factory source contains no backend image-generator call. Provider/model are metadata;
  current network code performs reference discovery only. **[source-confirmed]**
- A historical `record-candidate` CLI exists, but R7C fences its apply path so it cannot bypass the
  durable registration service. Its read-only dry-run remains available for historical inspection.
  **[source-confirmed] [test-confirmed]**
- The shared background-job system has durable idempotency keys, bounded attempts, leases, fencing,
  retry scheduling, redacted failures and operator visibility. **[source-confirmed]
  [migration/schema-confirmed] [test-confirmed]**

### 3.2 Gaps and conflicts that R7 must close

- Existing `record-candidate` combined attempt recording, candidate-object persistence, QA outcome,
  CatalogueMedia registration and worker enqueueing. R7C closes registration, R7D closes bounded
  handoff/result ingress, and R7G closes zero-effect planning plus recorded-exact-key cleanup and
  rollback without enabling broad object discovery. **[source-confirmed] [test-confirmed]**
- Historical factory job states include `published`, but current publication authority is the
  layered CatalogueMedia selection/suitability/publication graph. R7 must not use the factory job
  word `published` as evidence of public availability. **[source-confirmed] [CONFLICT]**
- The executable historical assistant campaign accepts Catalogue Reviewer or Owner and can directly
  approve/reject `CatalogueMedia`. Current ADR-R1-001 and current API enforcement make Reviewer
  global-media access read-only and reserve product-effect moderation for Owner. That legacy write
  path must be fenced from R7 and removed or converted to recommendation-only before any pilot.
  **[source-confirmed] [test-confirmed] [CONFLICT]**
- The current R7 chain now durably binds packet, rights, handoff/result, QA, correction,
  recommendation and cleanup/rollback evidence. Qualified legal conclusions remain separately
  blocked rather than inferred. **[migration/schema-confirmed] [test-confirmed]**
- Bounded service/worker/recovery identities and deny-by-default operation matrices are implemented;
  schema-owner/`TRUNCATE` and a distinct least-privilege runtime database role remain unproven R8
  infrastructure facts. **[source-confirmed] [test-confirmed] [not verified]**
- R7G proves end-to-end no-write dry-run and exact cleanup/rollback recovery. A controlled
  non-production R7H pilot remains unimplemented and separately authorized. **[source-confirmed]
  [test-confirmed] [requires implementation]**

None of these findings blocks inclusion. They are mandatory implementation and exit gates.

## 4. Architectural invariants

1. Production backend never calls an image generator. Render is an explicit external or interactive
   handoff. **[Owner decision]**
2. Provider/model/model version are provenance; provider availability is not a runtime dependency
   of Catalogue reads, manual upload, media processing or publication. **[Owner decision]**
3. External providers receive no production credentials, private media, personal data or storage
   authority. **[Owner decision]**
4. Every render result enters through a provider-neutral candidate-registration boundary.
   Registration is not approval, selection, suitability or publication. **[Owner decision]**
5. Manual and R7-produced candidates converge before technical processing and thereafter use the
   same CatalogueMedia gates. Factory lineage never raises priority or authority. **[Owner decision]**
6. Reviewer can read and append a recommendation only. Owner alone can approve/reject with product
   effect, select, record suitability, replace, publish and unpublish. **[Owner decision]**
7. Service and worker operations are allowlisted, resource-scoped, auditable and deny by default.
   Neither identity receives Owner-equivalent permission. **[Owner decision]**
8. No candidate becomes public automatically. **[Owner decision]**
9. Rights-qualified generation inputs and complete provenance are prerequisites for registration as
   an R7 candidate. Unknown or forbidden rights fail closed. **[Owner decision]**
10. Attempts, retries, cancellation, cleanup and resume are durable state, not one mutable Markdown
    file per image. **[Owner decision]**
11. CI uses deterministic provider stubs/fixtures only and performs no live research or generation.
    **[Owner decision]**
12. Existing published images and manual operations remain available during provider outage or R7
    failure. **[Owner decision]**

## 5. Required workflow and transition contract

The target workflow is:

`identity → research → rights-qualified references → bounded generation packet → external or
interactive render → technical QA → factual/visual QA → correction → CatalogueMedia candidate →
Reviewer recommendation → Owner review → selection/suitability → publication`

The table specifies the minimum transition evidence. “DB” and “storage” mean only the R7 service's
explicitly allowlisted resources.

| Transition              | Input → output                                                                        | Actor / authority                                                                                                                          | Mutations and provenance                                                                                                                                                            | Validation, retry and idempotency                                                                                                                | Failure, cleanup, resume and Owner boundary                                                                                                                       |
| ----------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Identity                | exact CatalogueItem/item-plan facts → versioned subject identity                      | Owner starts bounded job; service may derive                                                                                               | DB: job + immutable subject snapshot/fingerprint; no storage                                                                                                                        | deterministic subject fingerprint; one active job per idempotency key; replay returns same job                                                   | conflict/ambiguous identity → `identity_review_required`; resume after Owner correction; no media/publication mutation                                            |
| Research                | subject version → bounded research dossier                                            | bounded operator/service; external research only through approved adapter/handoff                                                          | DB: source-reference metadata and factual assertions for this job; no private media                                                                                                 | credential-free public source policy, size/time/source caps, deterministic ordering/checksum; bounded retry                                      | transport failure remains distinct from no lawful source; cancel closes requests; Owner may stop/replace sources                                                  |
| Rights qualification    | source references → versioned rights dispositions                                     | current exact Owner in the R7B.4 foundation; future qualified legal/operator identity requires R7E modelling; service validates shape only | DB: immutable disposition version linked to reference checksum                                                                                                                      | allowlisted disposition, restrictions and attribution completeness; correction creates new version                                               | `unknown`/`forbidden` cannot be generation input; no automatic retry to permissive state; legal ambiguity requires qualified review                               |
| Generation packet       | subject + facts + qualified references → assembled then sealed packet                 | current exact Owner seals; bounded service may prepare only within a future explicit allowlist                                             | DB: attributed ordered memberships plus packet version/instruction checksum/canonical membership fingerprint; optional handoff contains no secret/private data                      | contiguous deterministic order; PostgreSQL recomputes the Python fingerprint; downstream work requires the exact immutable seal                  | incomplete facts/rights or empty/noncontiguous membership → blocked; changed membership requires a superseding packet; Owner authorizes handoff, not publication  |
| Render handoff          | packet → external/interactive request receipt                                         | Owner-authorized operator or bounded service; provider has no app authority                                                                | DB: handoff event; external provider receives sanitized packet only; no app storage grant                                                                                           | timeout, provider allowlist metadata, request checksum, max attempts; idempotency key per packet+attempt                                         | outage/cancel produces terminal/paused state; no CatalogueMedia effect; resume needs explicit next attempt within ceiling                                         |
| External result         | provider result → immutable result receipt + quarantined bytes                        | operator/bounded ingress service                                                                                                           | storage: exact bounded quarantine object; DB: result checksum/size/type/provider receipt                                                                                            | upload constraints, checksum ownership, one result per attempt key; duplicate checksum is idempotent                                             | malformed/missing result fails; exact orphan key is cleanup target; retry cannot change prior result evidence                                                     |
| Technical QA            | result bytes → technical QA result and permitted derivatives                          | existing media worker or bounded R7 preflight                                                                                              | DB: QA event; storage: validated derivatives only after candidate registration path permits it                                                                                      | decoder/MIME/size/pixel/animation/malware/style checks; deterministic checksum; bounded worker retry                                             | failure is explicit and non-public; invalid bytes quarantined/expired by exact keys; worker resumes by durable job                                                |
| Factual/visual QA       | subject + packet + result → versioned QA result                                       | bounded tooling may calculate; human Reviewer may recommend                                                                                | DB: structured QA evidence, rule/model version and result checksum; no publication state                                                                                            | exact subject/result/packet binding; allowlisted outcomes; rerun creates new result version                                                      | `fail`/`needs_review` blocks candidate or recommendation; correction links to failed result; Owner decision still required                                        |
| Correction              | failed/needs-review result → correction request + next attempt                        | Reviewer may recommend; Owner accepts/rejects/cancels; bounded service consumes accepted request                                           | DB: append-only correction request; old attempt becomes terminal `correction_required`; atomic consumption creates exactly one linked `prepared` successor; no publication mutation | explicit reason, target fields, previous result checksum, exact lineage, attempt ceiling; deterministic next ordinal; replay-safe                | exhaustion → terminal human decision; previous attempt/evidence are immutable; resume at next authorized handoff only after accepted correction                   |
| Candidate registration  | QA-qualified exact result → one CatalogueMedia candidate + processing job             | bounded service operation; no user impersonation                                                                                           | DB: candidate-registration event, CatalogueMedia, normal processing job; storage: transfer/copy into normal quarantine under exact key                                              | full provenance/rights/packet/result checksums; exact item and bytes; idempotency key; duplicate-safe                                            | atomic DB transaction plus compensating exact-key cleanup; registration failure creates no approval/selection/publication; resume from durable registration state |
| Reviewer recommendation | processed candidate/evidence → append-only recommendation                             | current active Reviewer, freshly locked/reloaded                                                                                           | DB: recommendation event; zero CatalogueMedia moderation/selection/publication writes                                                                                               | authority before lookup/replay; exact actual original/derivative bytes; candidate/review fingerprint; one versioned recommendation per actor/key | recommendation may be superseded; failure changes nothing; Owner is not bound by it                                                                               |
| Owner review            | exact candidate/evidence/recommendation → Owner decision                              | current active exact authorized Owner, freshly locked/reloaded                                                                             | existing Owner moderation event and CatalogueMedia state; rejected R7 objects remain private pending durable cleanup                                                                | authority before lookup; exact actual original/derivative bytes, row lock, review fingerprint, rights/QA completeness, explicit reason           | reject/approve is product effect but never selection/suitability/publication; stale/storage conflict fails closed; manual recovery remains available              |
| Selection/suitability   | approved candidate + item facts → exact selection and decision                        | Owner only                                                                                                                                 | existing append-only selection and suitability rows                                                                                                                                 | exact checksums/fingerprints; replacement safety; concurrency checks                                                                             | stale state fails closed; existing public image remains where ADR-R2-002 allows; no worker autonomy                                                               |
| Publication             | ready exact item/media → append-only publication event and verified public projection | Owner only                                                                                                                                 | existing item publication event; public derivative grant only after fail-closed projector                                                                                           | exact readiness/optimistic token; public DTO + derivative verification; idempotent recovery                                                      | verification failure is not success; existing image preserved by safe cutover; revoke requires Owner                                                              |

## 6. Provider-neutral state contract

All identifiers are UUIDs unless the implementation ADR establishes a stronger typed identifier.
Every entity has `schema_version`, UTC `created_at`, an immutable audit correlation ID and the exact
actor user ID or non-user service/worker operation identity that created it. Mutable orchestration
entities additionally have `updated_at`, lock/version and last-transition actor; immutable evidence
entities do not pretend to have editable state. JSON payloads use canonical serialization before
SHA-256.

| Entity                       | Required immutable fields                                                                                                                                              | Mutable state / transitions                                                                                                      | Retention, privacy and audit                                                                               |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Job                          | id, owner authorization reference, idempotency key, manifest version, created subject ID                                                                               | `draft → ready → running → paused/cancel_requested/cancelled → completed/failed`; terminal states never reopen without a new job | retain with attempts/events; Owner/Reviewer protected projection; audit every transition                   |
| Subject identity             | id, CatalogueItem ID, relevant fact/version fingerprint, normalized identity, granularity                                                                              | correction creates a new version and supersedes prior version                                                                    | no personal data; immutable historical versions; audit reason/actor                                        |
| Source reference             | id, job/subject version, source URL or local source ID, source type, author/publisher, access date, reference checksum                                                 | metadata correction creates a new version; bytes are not silently replaced                                                       | protected admin evidence; third-party bytes retained only if policy explicitly allows; audit access/import |
| Rights disposition           | id, reference version, disposition, restrictions, reviewer/authority, decision timestamp                                                                               | new decision version may supersede; `unknown/forbidden` never mutates into allowed in place                                      | protected legal evidence; qualified legal-review marker where applicable                                   |
| Generation packet            | id, packet version, subject, instruction checksum; attributed ordered source-reference/rights memberships; canonical membership fingerprint and seal actor/correlation | `assembling → sealed` once; membership changes only while assembling; changed inputs require a superseding packet                | provider-visible sanitized subset; no secrets/personal/private media; audit membership and seal/handoff    |
| Render handoff               | id, packet ID/checksum, attempt number, provider/model/model version, handoff mode, idempotency key, deadline                                                          | `prepared → dispatched → acknowledged → result_received/cancelled/timed_out/failed`                                              | protected operational data; provider receipt sanitized; audit dispatch/cancel                              |
| Attempt                      | id, job, packet, ordinal, handoff ID, max-attempt policy version                                                                                                       | status follows handoff/QA/correction; never changes ordinal or parent                                                            | retain full lineage; protected admin projection; audit every state transition                              |
| External render result       | id, attempt, provider result reference (sanitized), output checksum, size/type/dimensions, receipt time                                                                | `received → quarantined → rejected/accepted_for_qa`; bytes immutable                                                             | exact quarantine key hidden from DTO; bounded retention; audit ingress/cleanup                             |
| Technical QA result          | id, result checksum, ruleset/version, checks and outcome                                                                                                               | immutable; rerun is a new result linked to predecessor                                                                           | protected evidence; no provider secrets; audit actor/service and tool version                              |
| Factual/visual QA result     | id, subject/packet/result checksums, rule/model version, findings, outcome                                                                                             | immutable; correction or re-evaluation is a new version                                                                          | protected evidence; explainable allowlisted findings; audit                                                |
| Correction request           | id, failed QA IDs, bounded instructions, requested-by, authorized-by, next-attempt ceiling                                                                             | `open → accepted/rejected → consumed/cancelled`                                                                                  | append-only lineage; no hidden prompt rewrite; audit decision                                              |
| Media candidate registration | id, exact item/result/rights/QA IDs, idempotency key, expected checksum                                                                                                | `prepared → registering → registered/failed/cleanup_required`; never implies moderation                                          | retained with CatalogueMedia ID; protected operation details; audit DB/storage outcomes                    |
| Reviewer recommendation      | id, candidate ID, exact review fingerprint, outcome `recommend_approve/recommend_reject/needs_owner_review`, reason                                                    | immutable; newer recommendation may supersede                                                                                    | Reviewer-visible/Owner-visible; no public exposure; audit actor and evidence                               |
| Owner decision               | existing moderation event/row bound to candidate fingerprint and reason                                                                                                | existing Owner-only approve/reject/hide/restore semantics                                                                        | existing protected history; no R7 shortcut                                                                 |
| Selection                    | existing append-only exact media selection and fingerprint                                                                                                             | superseded only by new Owner selection                                                                                           | existing protected/public-safe projection rules                                                            |
| Suitability                  | existing append-only decision bound to selection and item facts                                                                                                        | superseded only by new Owner decision                                                                                            | existing protected history; no R7 auto-write                                                               |
| Publication event            | existing append-only item publish/revoke checkpoint                                                                                                                    | immutable event stream; latest event controls                                                                                    | public projection remains fail closed; Owner only                                                          |
| Cleanup event                | id, operation/job, exact DB/storage target set, reason, actor/service, precondition fingerprints                                                                       | `planned → executing → complete/partial/failed`                                                                                  | retain result and residual keys; never broad-prefix delete; audit                                          |
| Rollback event               | id, operation/job, committed boundary, compensating actions, actor, reason                                                                                             | `planned → executing → complete/partial/failed`                                                                                  | cannot erase immutable evidence or published history; audit every compensation                             |

Checksums bind bytes, canonical manifests and instructions separately. A provider/model name is not a
checksum and does not prove which instructions or bytes were used.

## 7. Rights and provenance contract

### 7.1 Minimum required fields

Every candidate-registration operation must trace to:

- exact subject identity and version;
- source URL or bounded local source identifier;
- source type and role (`generation_input` or `visual_verification_only`);
- author/publisher and access date;
- rights/licence disposition, restrictions and decision authority;
- reference checksum where reference bytes were lawfully retained/assessed;
- transformation description;
- generation-packet version and checksum;
- provider, model and model version;
- prompt/instruction checksum (the protected instruction may be separately retained);
- attempt number and parent attempt/correction links;
- output checksum, dimensions, media type and ingress receipt;
- technical QA result/version;
- factual/visual QA result/version;
- Reviewer recommendation, if one exists;
- Owner decision and existing selection/suitability/publication history.

### 7.2 Immutability and correction

- Subject snapshots, reference checksums, packet checksums, instruction checksums, attempts, results,
  QA results, recommendations, Owner decisions and publication events are immutable.
- Display corrections to source title/author/licence do not overwrite a used version. They create a
  successor version linked to the predecessor and state whether the old disposition remains valid.
- A new packet or corrected instruction creates a new packet version and normally a new attempt.
- Repeated attempts share the job/subject lineage but retain distinct handoff, result and QA IDs.
- `unknown`, `unverified`, `restricted` or `forbidden` rights cannot become generation-eligible by a
  service default. A qualified human decision and new disposition version are required.
- Engineering validates completeness and policy shape; it does not decide whether ambiguous rights
  are legally sufficient. Such cases are **[requires qualified legal review]**.
- R7E implements `r7-rights-policy-v1`: the current exact authorized Owner may record only complete
  PD, CC0 or attribution-complete CC BY 4.0 engineering-policy evidence with explicit
  transformation use and no restrictions. Ambiguous/custom/incomplete evidence becomes a durable
  blocker.
- No qualified-legal resolver is approved. `qualified_legal_review` and `operator_record` remain
  non-authorizing vocabulary; legal-review resolution fields are disabled. Owner review is not
  legal advice.

## 8. Candidate-registration contract

R7 must expose one internal provider-neutral command/service operation; the final transport (API,
operator CLI or both) is chosen in the implementation ADR. It is not a public participant endpoint.

### 8.1 Request

Required request fields:

- registration idempotency key;
- R7 job, subject version, packet and attempt IDs;
- exact CatalogueItem ID and expected item identity/facts fingerprint;
- render-result ID and output SHA-256;
- rights-disposition and reference-set fingerprints;
- technical and factual/visual QA result IDs;
- content kind and granularity;
- submitter/service operation identity;
- expected quarantine object receipt/ownership token;
- operation version.

### 8.2 Server checks

The server must verify current item existence, exact lineage, allowed job state, attempt ceiling,
rights eligibility, result checksum/size/type, QA completeness, object ownership, absence of private
media, idempotency and duplicate semantics. It must reject a changed subject/packet/result rather
than broadening authority.

### 8.3 Result

Success returns the stable registration ID, `CatalogueMedia` ID, processing-job ID and a sanitized
state. It creates no Owner decision, selection, suitability or publication. A retry with the same
key and identical request returns the same result; the same key with different facts is a conflict.

### 8.4 Atomicity and cleanup

Database rows are committed in one transaction. Storage cannot share that transaction, so the
operation uses prepare/commit/compensate:

1. verify an exact temporary object receipt;
2. persist a durable `registering` operation and intended final key;
3. copy/promote to the normal Catalogue quarantine namespace;
4. create `CatalogueMedia` and normal processing job atomically;
5. mark registration `registered`;
6. delete only the exact temporary object after proof of committed ownership.

On interruption, the durable operation determines whether to resume, verify, compensate or mark
`cleanup_required`. An orphan detector examines only operation-owned exact keys. No prefix-wide or
bucket-wide delete is permitted.

## 9. Authority and mutation matrix

`R` means protected read, `W` means the exact bounded write described, and `—` means forbidden.

| Operation                          | Anonymous | Ordinary | Reviewer         | Owner                     | Bounded service                   | Worker            | External provider             |
| ---------------------------------- | --------- | -------- | ---------------- | ------------------------- | --------------------------------- | ----------------- | ----------------------------- |
| Public published Catalogue image   | R         | R        | R                | R                         | R only if needed                  | R only if needed  | —                             |
| Protected R7 job/evidence read     | —         | —        | R (sanitized)    | R                         | exact job only                    | exact job only    | sanitized packet/receipt only |
| Create/cancel bounded R7 job       | —         | —        | —                | W                         | execute exact authorized job only | —                 | —                             |
| Record subject/research metadata   | —         | —        | recommend/read   | W                         | W allowlist                       | W allowlist       | return bounded result only    |
| Record bounded rights disposition  | —         | —        | read only        | W engineering policy      | validate only                     | validate only     | —                             |
| Resolve qualified legal case       | —         | —        | —                | —                         | —                                 | —                 | —                             |
| Create packet/handoff              | —         | —        | read             | authorize W               | W exact job                       | W exact job       | receive sanitized packet      |
| Upload/return rendered bytes       | —         | —        | —                | interactive W             | W exact receipt                   | W exact receipt   | bytes to bounded handoff only |
| Record technical/factual QA        | —         | —        | read only        | protected read            | —                                 | W exact operation | —                             |
| Register candidate                 | —         | —        | —                | W                         | W exact operation                 | W exact operation | —                             |
| Recommend approve/reject           | —         | —        | W recommendation | W recommendation/decision | —                                 | —                 | —                             |
| Approve/reject with product effect | —         | —        | —                | W                         | —                                 | —                 | —                             |
| Select / suitability               | —         | —        | —                | W                         | —                                 | —                 | —                             |
| Publish / unpublish                | —         | —        | —                | W                         | —                                 | —                 | —                             |
| Cleanup exact operation objects    | —         | —        | —                | authorize/execute         | W allowlist                       | W allowlist       | —                             |

Allowed service/worker writes require a non-user operation identity, exact job/resource ID,
operation kind, expected state/fingerprint and audit correlation. The authorization layer denies all
unlisted operation kinds. The service cannot call existing Owner endpoints and cannot carry an
Owner session/token. Private `Media` and `CollectionItem` data are outside every R7 query and
provider payload. These properties require direct negative tests before a pilot.

### 9.1 Operation constraints

| Operation                   | Allowed input → output                                                | DB/storage and audit                                                           | Forbidden transition / Owner boundary                                                    |
| --------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| Create job                  | valid manifest + exact subjects → `draft/ready` job                   | insert job/subject snapshots; no storage; `r7.job_created`                     | service/provider cannot self-authorize; Owner authorization required                     |
| Research/reference          | authorized job → versioned references/dossier                         | reference metadata only; bounded external adapter; `r7.reference_recorded`     | no private media, credentials or automatic lawful-use decision                           |
| Rights disposition          | exact reference version → allowed/blocked disposition version         | insert immutable disposition; no storage; `r7.rights_decided`                  | service cannot convert unknown/forbidden to allowed; qualified human boundary            |
| Packet/handoff              | ready facts/rights → immutable packet and prepared/dispatched handoff | packet/handoff rows; optional sanitized evidence object; audit create/dispatch | no dispatch after cancel/stale facts; Owner authorizes handoff                           |
| Result ingress              | active handoff → exact quarantined result                             | exact temp object + result receipt; audit checksum/size/outcome                | provider gets no direct DB/general storage access; no changed bytes under same result ID |
| QA/correction               | exact result → immutable QA and optional correction/next attempt      | QA/correction rows; no public storage; audit rule/model/version                | no invented human/AI result; next attempt requires ceiling and authorization             |
| Candidate registration      | qualified result in expected state → registered media/processing job  | exact storage promotion + transactional rows + audit/cleanup state             | no moderation/selection/suitability/publication; Owner approval not delegated            |
| Reviewer recommendation     | processed exact candidate → recommendation                            | append-only recommendation; no storage; audit actor/fingerprint                | cannot call moderation or change candidate state                                         |
| Owner moderation            | current candidate fingerprint → approved/rejected/hidden/restored     | existing media/audit rows                                                      | Owner only; stale input conflicts                                                        |
| Owner selection/suitability | approved exact media/item facts → append-only selection/decision      | existing rows/audit                                                            | Owner only; service/worker/Reviewer forbidden                                            |
| Owner publish/unpublish     | ready exact checkpoint → publication/revocation + verification        | existing event and derivative grant/verification; audit                        | Owner only; registration/QA cannot imply publication                                     |
| Cancel/cleanup/rollback     | active/failed exact operation → terminal/compensated state            | operation row + exact-key storage actions + audit residuals                    | no broad delete, no erasure of immutable history, no implicit resume                     |

## 10. Manual-upload parity and fallback proof

The convergence point is the ordinary `CatalogueMedia` quarantine/processing boundary:

| Gate               | Manual candidate                         | R7 candidate                                                    | Required parity                                                |
| ------------------ | ---------------------------------------- | --------------------------------------------------------------- | -------------------------------------------------------------- |
| Rights/provenance  | Owner enters bounded rights declaration  | R7 registration references complete versioned rights/provenance | both fail closed when incomplete                               |
| Byte validation    | upload intent/finalize then media worker | exact render receipt/registration then same media worker        | same decoder, type, size, pixel, derivative and checksum rules |
| Technical approval | Owner only                               | Owner only                                                      | no factory/service priority                                    |
| Reviewer           | protected read only                      | protected read + append-only recommendation                     | never product-effect moderation                                |
| Selection          | Owner exact selection                    | Owner exact selection                                           | same append-only selection/fingerprint                         |
| Suitability        | Owner decision                           | Owner decision                                                  | same item-facts/selection binding                              |
| Publication        | Owner checkpoint                         | Owner checkpoint                                                | same ADR-R2-002 projector and safe replacement                 |
| Failure/outage     | remains usable                           | may pause/fail                                                  | manual path never depends on provider/R7 worker                |

Current source and tests already prove that a manual generated image can enter review without a
factory job and that publication needs no factory. **[test-confirmed]** R7B adds the symmetric
authority/public-projection proof for the new foundation; later registration and workflow stages
must retain it.

## 11. Dry-run, retry, idempotency and cleanup

### 11.1 Dry-run

A complete dry-run accepts the same bounded manifest and performs validation, planning, rights and
authority checks against a read-only snapshot. It must create zero database rows, zero storage
objects and zero provider/research/render requests. It emits a deterministic sanitized plan with
would-create/would-block counts, exact subject IDs, versions/checksums and reason codes. A dry-run
result is never reusable as mutation authorization.

### 11.2 Bounded execution

- default maximum batch: 10 subjects; hard maximum: 25 for R7 release scope;
- deterministic order: normalized subject key, CatalogueItem UUID;
- maximum render attempts: 3 per packet version unless a separate Owner-authorized recovery record
  grants one bounded additional attempt;
- per-handoff deadline and provider timeout are explicit in the manifest;
- cancellation is durable, cooperative and checked before every external/storage/DB effect;
- a cancelled job never resumes implicitly; Owner creates an explicit resume authorization bound to
  unchanged facts or a new job/version;
- each operation has a unique idempotency key and conflicting replay is rejected;
- duplicate output checksums preserve separate provenance but do not multiply media/publication;
- partial jobs expose per-subject state and never report aggregate success while work is blocked,
  failed, stale or cleanup-required;
- retries resume only from a proven committed boundary; they never repeat Owner decisions;
- orphan detection is scoped to recorded exact keys and operation IDs;
- database rollback never deletes immutable audit/history; storage rollback removes only uncommitted
  operation-owned objects;
- operator status contains no raw prompts, credentials, private data, storage keys or provider
  secrets.

## 12. Minimum R7 scope for the next accumulated release

The following capabilities are mandatory:

1. durable provider-neutral R7 job/subject/reference/rights/packet/handoff/attempt/result/QA/
   correction/registration/recommendation/cleanup state with one sole Alembic head;
2. non-user bounded service identity and deny-by-default operation allowlist;
3. provider-neutral candidate registration that converges into normal CatalogueMedia processing;
4. explicit external/interactive render handoff; no backend generator dependency;
5. complete rights/provenance/checksum chain and unknown/forbidden fail-closed behavior;
6. Reviewer read/recommend only and Owner-only product-effect decisions, including fencing the
   legacy executable reviewer-write campaign path;
7. no-write dry-run, deterministic manifest, bounded batch/attempts and durable cancellation;
8. exact idempotency, restart recovery, orphan detection and DB/storage cleanup evidence;
9. controlled isolated non-production pilot with at most 10 subjects and at least these lifecycle
   cases: licensed-reference success, text-only/research-grounded success, QA correction/retry,
   cancellation/resume and manual fallback during provider unavailability;
10. direct role/security/privacy tests, real PostgreSQL/object-storage/worker integration, provider
    stub CI, and separately recorded interactive handoff pilot evidence;
11. unchanged existing public projection and an explicit Owner decision before any public
    publication; the pilot itself must not mutate production or real Catalogue records.

Permitted documented residuals:

- only one interactive/provider adapter in the first release, provided the contract is neutral;
- operator-assisted handoff rather than unattended dispatch;
- batch hard limit 25 and attempt ceiling 3;
- no autonomous research/generation, no public factory UI and no bulk auto-approval;
- unresolved lawful-use cases remain blocked for qualified legal review.

Release-blocking failures:

- any service/Reviewer path can approve, select, mark suitable, publish or unpublish;
- provider/backend runtime coupling or production credentials in a packet;
- private media/personal data in research or provider payloads;
- incomplete rights/provenance accepted for registration;
- replay creates duplicate attempts/media/events or widens stale authorization;
- cancellation/restart loses state or leaves unbounded unknown objects;
- current manual workflow or existing public images regress;
- pilot cleanup is incomplete or production is touched;
- missing independent R7 cumulative acceptance.

R8 receives cross-browser/device/assistive-technology, accumulated release-candidate, production
configuration/secret, backup/rollback and post-deploy smoke verification. R8 cannot replace the R7
security, state, pilot or cleanup gates.

## 13. Bounded implementation sequence

Future commit SHAs cannot be known honestly during R7A. Therefore every implementation
authorization must pin the exact accepted predecessor SHA; a stage may not start from a moving
branch name. Stage 1 starts from the final R7A documentation SHA reported in the R7A handoff. Every
later stage starts from the exact independently accepted final SHA of its predecessor.

| Stage                                    | Goal and allowed changes                                                                                                                                                     | Forbidden / impact                                                                                  | Entry criteria                                                             | Exit/evidence/stop                                                                                                                          |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| R7B Contract/schema/authority            | additive schema, enums, repository/service interfaces, service-operation auth; update ADRs                                                                                   | no provider call, raster import, pilot or publication; schema/security impact                       | exact accepted R7A SHA; contract accepted; one planned Alembic successor   | upgrade/downgrade, one head/no drift, role denial matrix, model/repository tests, docs/evidence; stop if service isolation cannot be proven |
| R7C Candidate registration/state machine | provider-neutral job/attempt/result/registration API/CLI and normal CatalogueMedia convergence                                                                               | no render/provider adapter; no approve/select/suitable/publish                                      | exact independently accepted R7B.4 SHA                                     | independently accepted at `3249728...`; real PostgreSQL/storage/worker registration, compensation and manual parity                         |
| R7D Bounded worker/handoff               | sanitized packet export, interactive/external receipt, operation allowlist, cancellation/resume                                                                              | backend generator calls, broad provider credentials, unattended bulk run                            | exact accepted R7C SHA `3249728...`                                        | independently accepted at `1bd739a...`; stub/no-network, lease/restart/cancel/timeout and zero private data                                 |
| R7E / R7E.1 Rights/provenance validation | versioned evidence, exact attribution projection, complete QA and lineage closeout                                                                                           | no permissive default, legal conclusion, live model/provider or historical backfill                 | exact accepted R7D SHA, then exact R7E correction base `11c2efc...`        | corrected R7E + R7E.1 independently accepted at `47846be...`                                                                                |
| R7F / R7F.1 Reviewer/Owner closeout      | recommendation/Owner UI plus fresh authority, exact stored-byte verification and terminal history                                                                            | no reviewer product effect, generic R7 deletion, UI auto-publication or new publication path        | exact accepted R7E.1, then R7F correction base `b5e2cff...`                | R7F `NEEDS FIX`; corrected R7F/R7F.1 independently accepted at `d0f1a6d...`                                                                 |
| R7G–R7G.4 Dry-run/cleanup/recovery       | deterministic dry-run, exact recorded-key reconciliation, fresh commit-linearized Owner grants, full-original-manifest resume, provider-safe effects and durable maintenance | no broad bucket/prefix delete, product effect, production cleanup or generic R7 evidence deletion   | exact accepted R7F.1, then exact R7G-series correction bases               | R7G.4/cumulative R7G independently accepted at `b394073...`                                                                                 |
| R7H–R7H.5 Controlled pilot/corrections   | version exact packet evidence, execute ≤8 isolated subjects, align strict restore gates, prove existing-publication continuity and isolate local tooling destinations        | no production/real-data mutation, automatic publication, live calls or unrelated foundation changes | exact accepted R7G.4; explicit bounded authorizations; qualified preflight | corrected cumulative R7H independently accepted at exact checkpoint `f642764...`                                                            |
| R7I Cumulative acceptance                | reconcile all R7 code/evidence against this contract and freeze exact candidate SHA                                                                                          | no new behavior, release assembly, R8 or deployment                                                 | exact accepted R7H SHA `f642764...`                                        | local matrix/handoff `PASS`; explicit independent cumulative R7 acceptance remains the next gate                                            |

R7B, R7B.1 and R7B.2 were independently marked `NEEDS FIX`; R7B.3 required R7B.4. Corrected
cumulative R7B–R7B.4 is independently accepted at `c62feb8...`. R7C is independently accepted at
`3249728...`. R7D is independently accepted at `1bd739a...`. R7E started from that exact SHA and
implemented rights/provenance/legal blockers and bounded QA, but was independently marked
`NEEDS FIX`. R7E.1 closes only the four review findings; corrected R7E + R7E.1 were independently
accepted at `47846be...`. R7F implemented one canonical v2-only review context and explicit Owner
moderation but was independently marked `NEEDS FIX`; corrected R7F/R7F.1 are independently accepted
at `d0f1a6d...`. R7G at final tested source `0f34f39...` and R7G.1 at `c2520df...` were
independently marked `NEEDS FIX`; R7G.2 remained unaccepted. R7G.3 at final tested source
`5effca2...` retained strict zero-effect planning and exact-target evidence while adding
commit-linearized authority, full-original-manifest validation, canonical exact result/background
linkage and immutable-version deletion with an exact-key absence postcondition. Garage and any
unverifiable version configuration retain a visible residual rather than claiming automatic
cleanup. Independent review assigned R7G.3 `NEEDS FIX` for its generic retention collision. R7G.4
at final tested source `0285141...` excludes exact R7 authority rows from generic pruning while
retaining normal operational cleanup and direct-delete protection; R7G.4/cumulative R7G are
independently accepted at `b394073...`.

Owner-authorized R7H then found a concrete parity gap at mandatory P2. The domain contract permits
`research_grounded_text_only` with no selected image references when the dossier is complete, but
Python packet sealing/rights QA and PostgreSQL packet sealing require nonempty reference
membership. The pilot stopped before handoff with zero downstream effect and is `NEEDS FIX`.
R7H.1 locally implements three explicit version-1 modes while preserving the old licensed-visual
fingerprint and rights contract. Text-only binds a complete exact dossier with zero memberships.
Owner-guided reconstruction also binds a current Owner attestation, is interactive/manual-only,
supplies/retains no third-party pixel or URL and is not presented as licensed or legally cleared.
Additive migration `20261108_0077` aligns Python/PostgreSQL seal, eligibility and lineage. Phase-A
tested source is `8848b10...`. The conditional rerun harness at `9588633...` passed all eight
subjects and its focused R7 selections, but the shared full backend suite found three operational
restore/deploy smoke constants and one deploy-safety assertion still bound to `20261103_0076`.
Because Phase B prohibited another foundation patch, that rerun stopped `NEEDS FIX` before browser
acceptance. Separately authorized R7H.2 now proves the operational `0076 -> 0077` contract through
real local restore drills and completes the deferred Owner/Reviewer browser gate while preserving
the existing publication. Independent review retained those results but required stricter complete
revision checks, actual isolated INFRA-2B execution and temporal A-before-B proof. R7H.3 implements
those bounded corrections at tested source `659ccc7...`. Independent review accepted those groups
but found the local restore adapter and direct fixture insufficiently bound to their package-owned
destinations. R7H.4 at tested source `13e10ea...` validates one local Unix Docker endpoint and the
effective rendered Compose contract before daemon operations, and exact source/restore DSNs before
database construction. Independent review retained its real restore but identified inherited
libpq-client and buildx-selection override paths. R7H.5 at tested source `eaee99d...` rejects
`PGHOSTADDR`, `PGSERVICE` and `PGSERVICEFILE` before database construction, and runs Compose through
the validated local context with the explicit built-in builder and `up --no-build`. Owner records
R7H.5 and corrected cumulative R7H as independently accepted at exact checkpoint `f642764...`.

R7I freezes that checkpoint and supplies the self-contained section 12/14 matrix plus section 15
handoff. Its local disposition is `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT
ACCEPTANCE`. The explicit independent cumulative R7 decision remains pending and is not
self-awarded.

Operational revision checks consume the complete literal repository graph and complete restored
database revision set. One explicit expected head remains independent. Missing parents,
duplicate/cyclic or unsupported declarations, zero/multiple database rows and any nonmatching
identifier fail closed. A restore binds declared source revision, backup metadata and actual
restored revision before any migration. The local INFRA-2B path performs an actual current restore,
R7 function/trigger/constraint and rejected-mutation check plus a distinct historical
`0076 -> 0077` upgrade; it is not cloud/production evidence.

Publication-continuity evidence is chronological: ordinary services publish exact A first, and
only then may the harness create B inputs, register B and run the real worker. A's exact selection,
current suitability, item publication, derivative and public projection remain stable at every
checkpoint with no new revocation. B has no selection/suitability/publication effect. Guest and
Ordinary public projections are compared as complete allowlisted DTOs after normalizing only
ephemeral signed-URL fields.

Each stage uses focused commits and a separate branch, documents application/harness/documentation
SHAs, cleans exact isolated fixtures and stops for independent review. Deployment relevance is
`none` through R7I; accumulated candidate assembly remains a separate authorization.

## 14. R7 acceptance criteria

R7 is acceptable only when all of the following are evidenced at one exact cumulative SHA:

- all mandatory scope items in section 12 are implemented;
- authority matrix negative tests pass for Anonymous, Ordinary, Reviewer, service, worker and
  provider boundaries; Owner-only product-effect paths remain intact;
- provider outage, cancellation and worker restart do not affect manual media or existing public
  images;
- each candidate has a complete immutable lineage from subject/reference/rights through output/QA/
  recommendation/Owner decision;
- dry-run proves zero writes and zero provider calls;
- registration is idempotent, stale-safe and cleanup-complete under injected partial failure;
- a controlled non-production pilot covers the required lifecycle cases with zero residuals;
- current CatalogueMedia/Quick Publish/batch/public projection regressions pass;
- no private data, storage keys, credentials or raw protected evidence enter public DTOs/logs;
- migrations have one head, documented rollback and no production execution;
- R7 receives explicit independent cumulative acceptance.

R7I reconciles the first ten criteria and all eleven mandatory section 12 rows at frozen checkpoint
`f642764...` in the [cumulative acceptance matrix](R7I-cumulative-acceptance-matrix.md). The final
bullet remains the next external gate; a local package cannot self-award independent acceptance.

## 15. R7-to-R8 handoff

R8 must receive:

- exact accepted R7 application/schema/documentation SHA and migration head;
- operation and provider configuration allowlists with secret locations but no secret values;
- pilot manifest/checksum/audit/cleanup package and qualified legal-review dispositions;
- threat-model results, dependency/SBOM changes and negative role/privacy tests;
- manual fallback/provider-outage/restart/rollback procedures;
- documented residual limits (adapter count, batch size, attempts, interactive steps);
- production migration, backup, rollback, observability and post-deploy smoke plan;
- accessibility/device/browser checks for any new Owner/Reviewer UI.

R8 must not treat an optimized build, provider-stub CI or non-production pilot as production proof.

## 16. Unresolved questions

These questions do not reopen the inclusion decision:

1. Which first interactive/provider adapter is approved, and what exact provider terms/data
   retention apply? **[requires qualified legal review]**
2. Which reference licences and transformation uses are acceptable beyond the current PD/CC0/
   attribution-complete CC BY allowlist? **[requires qualified legal review]**
3. Should protected prompt/instruction text be retained encrypted, or only its checksum plus a
   separately controlled evidence object? **[requires implementation decision]**
4. Resolved by ADR-R7-001: retained illustration and CatalogueMedia history is complemented by
   additive versioned `r7_*` operation/evidence tables; downstream moderation, selection,
   suitability and publication remain authoritative. **[source-confirmed]
   [migration/schema-confirmed]**
5. Resolved for R7C–R7E: the internal operator CLI over shared services is sufficient for the
   bounded registration/handoff/QA packages; no participant HTTP API was added.
6. What exact retention periods apply to failed render bytes, temporary handoff objects and provider
   receipts? **[requires qualified legal/privacy review]**
7. Which non-production subjects are licensed and suitable for the controlled pilot? **[not
   verified]**
8. Current production data, factory state, object inventory and credentials remain unknown and must
   not be inferred from historical reports. **[not verified]**

## 17. Independent-review handoff

Independent review should verify, from the exact R7A branch:

1. every application/schema/test/manifest assertion maps to the source inventory;
2. the current Reviewer-write conflict is described accurately and no historical decision is
   rewritten;
3. provider independence, candidate registration and manual parity do not create a second media or
   publication system;
4. service/worker authority ends before every Owner-only transition and private media is excluded;
5. rights/provenance fields and versioning are sufficient to bind references, packet, instructions,
   result, QA and decisions;
6. dry-run, retry, cancellation, compensation and orphan cleanup are testable rather than
   aspirational;
7. minimum release scope includes a controlled pilot and cumulative R7 acceptance;
8. R8 receives only later release/device/production gates and is not used to defer missing R7 work;
9. the branch diff is documentation-only and production was neither accessed nor tested.

Review acceptance authorizes only the next separately scoped implementation prompt. A requested
contract revision yields `REVISE R7 CONTRACT`; a proven evidence gap that makes inclusion unsafe and
cannot be bounded yields `STOP: R7 INCLUSION BLOCKED BY MISSING EVIDENCE`. Neither outcome is inferred
silently.

## 18. R7A disposition

No inclusion-blocking evidence gap was found. Existing conflicts are concrete and bounded by the
mandatory implementation gates above. R7A therefore recommends:

**PROCEED TO BOUNDED R7 IMPLEMENTATION**

This means only that the contract is ready for independent review and later separate implementation
authorization. It does not authorize any R7 implementation, pilot, accumulated candidate, R8,
release or deployment.
