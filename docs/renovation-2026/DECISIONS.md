# Renovation Decision Register

**Status:** updated through independent acceptance of the planned R2 and functional R3 scopes and
cumulative functional R4 at `701539cda981590eddb3ebdd98bae2eda6a4211f`; original `NEEDS FIX`
findings remain historical. R5A maps current social/Saved behavior and proposes ADR-R5-001 and the
detailed ADR-R5-002. The R5B authorization accepts ADR-R5-002's neutral-retention/OFF-management
details; independent review retained the architecture, required R5B.1 corrections and then accepted
cumulative R5B at `2e8949fce5e45f003cb917ba6951dd4861d085a8`. Cumulative R5C is independently
accepted at `2a5798fbd7931cbd03caf281dc343a1297988de7`. ADR-R5-001 is accepted: R5C owns
Directory and the 2026-10-31 R5D authorization accepts private Followers, symmetric social block
suppression and the new ordinary-conversation policy while preserving exact Exchange invitations;
corrected cumulative R5D is independently accepted at
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`. R5E functional journey consolidation is local `PASS`
and independently accepted with cumulative functional R5 at
`36bbf17834489b68d2270ee81c961235d5fb6ade`. R6A is independently accepted at
`ed88158de27e2652cbe79e950b55670205dd9964`. R6B is independently accepted at
`9da45167d026e9a1900563f650178a4855521ef5`. R6C is independently accepted at
`253ec4fc2e742b8968edeb98d1690109b5e08730`, and R6D at
`cc9422be4c3cbcd35aa51125113dc1bd959653b7`. Independent review marked R6E.1 `NEEDS FIX`, accepted
the bounded R6E.2 Messages application correction as `PASS`, and marked its package `PARTIAL`.
R6E.3 closes only the authority/ledger/focus-evidence boundary at unchanged tested application
`38f0cf375333045a8d97cb54d44546ca22a42671`; cumulative R6 was subsequently independently accepted
at documentation SHA `64e208acbaf1091ae143f901251096dc058ca6cd`. R7A was independently accepted
at `4ce9b725dfaf8be7cfd553c61ee88466189d3344`. Independent review marked R7B, R7B.1 and
R7B.2 `NEEDS FIX`; it retained R7B.3's useful corrections and required R7B.4. Corrected cumulative
R7B–R7B.4 is independently accepted at `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`. R7C is
independently accepted at `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`, and R7D at
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. R7E local `PASS` at `967f80e...` was
independently marked `NEEDS FIX`; corrected R7E + R7E.1 are independently accepted at
`47846be...`. R7F was independently marked `NEEDS FIX`; corrected R7F/R7F.1 are independently
accepted at `d0f1a6d...`. R7G at final tested source `0f34f39...` and R7G.1 at final tested source
`c2520df...` were independently marked `NEEDS FIX`. R7G.2 evidence was retained but its
implementation was not independently accepted. R7G.3 corrected commit-time authority,
full-original-manifest, exact deferred result/background and immutable-version storage findings at
final tested source `5effca2...`, but independent review found a generic retention collision with
its durable authority jobs. R7G.4 corrects that bounded maintenance defect at final tested source
`0285141...` and is independently accepted with cumulative R7G at `b394073...`. Owner-authorized
R7H stopped `NEEDS FIX` at mandatory P2 because the accepted text-only packet contract conflicts
with the implemented minimum-reference seal/eligibility constraint.
`BRIEF-RECORDED DIRECTION` means the owner-supplied roadmap
describes a prior product agreement. It is planning context, not fresh authorization to implement
and not proof that the authoritative contract has already changed. `OWNER-APPROVED` records a
direct decision in the current renovation programme; implementation still requires the relevant
package.

## Product directions from the owner brief

| ID     | Direction                                                                                                                                         | R0 state                                                                                                                                                                                                                        | Implementation condition                                                                                                                                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PRD-01 | Catalogue authoring and global-media mutation are owner-admin only; retire ordinary-user contribution/correction writes while preserving history. | `OWNER-APPROVED`; R1C implemented canonical governance and R2B.2A narrowed Reviewer media access to read-only; not deployed.                                                                                                    | Enforce Owner-only canonical/media/publication mutations; preserve delegated reads and all historical records.                                                                                                                     |
| PRD-02 | Catalogue reference records and physical collection items remain separate.                                                                        | `BRIEF-RECORDED DIRECTION`, also a current invariant.                                                                                                                                                                           | Preserve throughout every package.                                                                                                                                                                                                 |
| PRD-03 | Guests can move continuously from Catalogue list to public detail. Exchange offers remain participant-only.                                       | `OWNER-APPROVED` for R1B on 2026-10-27; implemented and fix-verified on the R1B work branch, not deployed.                                                                                                                      | Preserve anonymous list/detail/navigation and prevent guest Exchange requests. Any public-Exchange policy change requires a separate owner decision.                                                                               |
| PRD-04 | Personal item photo has priority; eligible published Catalogue image is the fallback, then placeholder; collector presentation stays simple.      | `OWNER-APPROVED` detailed contract on 2026-10-27; R3B implements the resolver; R3B.1 Owner Addendum makes authoring provenance administrative and is local `PASS`, not deployed.                                                | Preserve private priority, delivery/deletion/relink truth and privacy. Quietly identify Catalogue on detail, omit universal card labels, and render only explicit required public credit.                                          |
| PRD-05 | `description` and `private_notes` remain distinct.                                                                                                | `BRIEF-RECORDED DIRECTION`, also implemented.                                                                                                                                                                                   | No schema collapse.                                                                                                                                                                                                                |
| PRD-06 | Acquisition, packaging, tags, categories, and characteristics are retained.                                                                       | `BRIEF-RECORDED DIRECTION`, core implemented.                                                                                                                                                                                   | Regression coverage in R3/R4.                                                                                                                                                                                                      |
| PRD-07 | One removal experience covers disposition and mistaken entry; recoverable deletion must not create a foreign item.                                | `OWNER-APPROVED`; implemented by R4B, corrected through R4B.3 and independently accepted at `1377762...`; not deployed.                                                                                                         | Preserve exact-generation same-UUID server recovery, unchanged terminal history, fresh Portable copy semantics and truthful immediate local deletion; local recovery remains a separate decision.                                  |
| PRD-08 | Social relationship is subscription/follow, with optional public handle and opt-in search.                                                        | `OWNER-APPROVED`; R5C Directory and corrected R5D private Followers/contact policy are independently accepted; R5E functional consolidation is local `PASS`.                                                                    | Preserve private one-way Follow, no public graph/count, default-OFF search and recipient-directed ordinary-message policy; R6 remains separately scoped.                                                                           |
| PRD-09 | Theme icons are semantically clear; Support heart stays terracotta; Wishlist heart is filled only when selected.                                  | R6B implements monitor/sun/moon and Support semantics; R6C verifies neutral outline/filled terracotta Wishlist states; R6E preserves them through Light/Dark/System and ARIA closeout.                                          | `CLOSED` for R6; preserve the distinct Support/Wishlist meanings through R8 and release acceptance.                                                                                                                                |
| PRD-10 | Maker/series destinations are consistent, including NAP and Saratov.                                                                              | R6C verifies canonical maker/series links, NAP/Saratov query-backed groups, Saratov legacy mapping and the exact registry contract; R6E introduces no route/taxonomy change.                                                    | `CLOSED` for R6; preserve these destinations through R8 and release acceptance.                                                                                                                                                    |
| PRD-11 | Apps page presents web first.                                                                                                                     | R6B implements Web first while retaining truthful macOS/iPhone preparation states and is independently accepted at `9da4516...`.                                                                                                | Preserve through later R6/R8 acceptance.                                                                                                                                                                                           |
| PRD-12 | Footer information architecture is improved consistently.                                                                                         | `OWNER-APPROVED` in the R6B authorization; the detailed public/workspace/local contract is implemented and independently accepted at `9da4516...`.                                                                              | Preserve the exact information architecture through R6C–R8.                                                                                                                                                                        |
| PRD-13 | Do not introduce avatar upload automatically.                                                                                                     | `BRIEF-RECORDED CONSTRAINT`.                                                                                                                                                                                                    | Any avatar work needs a separate owner decision and privacy/storage design.                                                                                                                                                        |
| PRD-14 | Lost/disposed are de-emphasized in main analytics UI without deleting backend states/history.                                                     | R6C applies secondary visual emphasis while preserving rows, counts, history and backend semantics; R6E 200% Analytics reflow passes without changing that contract.                                                            | `CLOSED` for R6; preserve through R8 and release acceptance.                                                                                                                                                                       |
| PRD-15 | R7 must provide bounded provider-neutral candidate preparation/QA/recommendation; manual upload stays equal and Owner explicitly publishes.       | `OWNER-APPROVED`; R7 is included in RC1. Cumulative R7 is independently accepted at `f642764...`; R7I closeout is accepted at `aaff1ec...`; RC1 is docs-frozen for separate R8 authorization.                                   | One CatalogueMedia system, external/interactive render handoff, narrow service authority, full rights/provenance and no auto-publication; R8/release remain separate gates.                                                        |
| PRD-16 | Social UI is simplified without discarding working social data.                                                                                   | `BRIEF-RECORDED DIRECTION`; R5E bounded functional route/return/focus consolidation is independently accepted with cumulative functional R5, while R6 presentation remains separate.                                            | Preserve current routes/data, exact capabilities and source-specific meaning; R6D may simplify presentation only.                                                                                                                  |
| PRD-17 | Existing saved public models/items, collections, and Community posts become one user-facing destination with filters.                             | `OWNER-APPROVED`; ADR-R5-002 accepted; original R5B received independent `NEEDS FIX`; corrected cumulative R5B/R5B.1 independently accepted at `2e8949f...`.                                                                    | Preserve typed source identity, neutral unavailable rows, Wishlist separation and no Catalogue bookmark/save-row migration; production remains frozen.                                                                             |
| PRD-19 | Personal Collection Navigator and owned multi-collection scope provide truthful, persistent browsing and Analytics without exposing finances.     | `OWNER-APPROVED`; cumulative R3D/R3D.1 accepted at `4596932b...`, R3E/R3E.1 at `6b860f6...`, and corrected R3F/R3F.1 with cumulative functional R3 at `a413214f...`; original R3F `NEEDS FIX` remains historical; not deployed. | Preserve exact/date/price/seller/URL contracts, 50-unique/100-raw all-or-nothing scope, independent Analytics scope/settings drafts and exact applied membership; R6/native-device/release/production acceptance remains separate. |

## Owner-approved programme principle

### PRD-18 — OMA VERSTAS: Simple Surface, Powerful Core

**Decision:** `OWNER-APPROVED` on 2026-10-26 for R2–R6.

Future interface work should keep primary screens visually simple, airy, understandable, and
pleasant while preserving backend capabilities, data, audit history, and specialist workflows.

- Keep primary screens free of unnecessary explanations, borders, and technical detail.
- Make primary actions immediately apparent.
- Reveal advanced settings and complex operations progressively.
- Use one visual hierarchy for cards, spacing, and typography.
- Optimize ordinary collector workflows for simplicity; keep specialist functions in
  administrative tools.
- Treat RU/EN, mobile/desktop, Light/Dark, keyboard/focus, and accessibility as acceptance
  dimensions.
- Never delete capabilities or data merely to simplify presentation.

The owner-nominated reference [moyakollektsiya.ru](https://moyakollektsiya.ru/) is a high-level cue
for clarity and compactness only. Do not copy its design, branding, or components. The OMA VERSTAS
identity remains distinct.

This principle guides later authorized packages; it does not itself authorize UI implementation
and caused no redesign in R1A.

### R6A — Current visual authority and implementation sequencing

**State:** independently accepted at `ed88158de27e2652cbe79e950b55670205dd9964`; its bounded
implementation slices still require their own authorization and acceptance.

The source-backed
[R6 Shared Design & Accessibility Contract](design/R6-shared-design-accessibility-contract.md)
is the current presentation authority beneath product/security/domain contracts and PRD-18. The
Collector Cabinet document remains historical evidence plus useful principles; OMA VERSTAS is the
current identity. The bounded sequence is R6B shell/product information, R6C collector core/
Analytics, R6D admin/social presentation and R6E accessibility/responsive closeout.

R6A requests no new Owner decision. Footer placement, token repair, spacing, component extraction
and responsive geometry are routine implementation choices inside the recorded directions. New
routes, changed domain/privacy policy or backend semantics remain out of scope and would need a
separate decision.

### R6E.1–R6E.3 — review disposition, not a product decision

**Record:** R6E.1's local `PASS` is historical; independent review marked it `NEEDS FIX`.
Independent review then accepted the bounded R6E.2 Messages application correction as `PASS` and
marked the R6E.2 package `PARTIAL`. R6E.3 is a documentation/harness/evidence closeout at the
unchanged application `38f0cf375333045a8d97cb54d44546ca22a42671`.

These are reviewer/package dispositions, not new Owner product decisions. R6E.3 does not change
roles, privacy, domain semantics, routes, UI behavior, dependencies, schema or budgets. The current
R6 evidence authority uses corrected circle-versus-effective-rectangle target geometry, a named
14-route `194/194` 200%-equivalent matrix, explicit current-viewport centre-hit separation, a
genuinely distinct Menu normal/hover/focus matrix, evidence-backed Axe glyph dispositions and three
consecutive exact-opener PhotoViewer runs. Historical R6E/R6E.1/R6E.2 records remain intact.

Cumulative R6 independent acceptance was still pending at the R6E.3 package boundary; subsequent
review accepted it at `64e208ac...`. Actual browser/text zoom, assistive-technology,
physical-device, native-runtime, production, deployment and release acceptance remain outside the
R6E.3 boundary. R7A is now separately authorized; bounded implementation stages and R8 still need
their own exact-SHA authorizations.

### PRD-15 — R7 mandatory inclusion and provider-neutral boundary

**Decision:** `OWNER-APPROVED` on 2026-11-01.

R7 is included in the next accumulated release. This decision is an input to R7A and is not an open
gate. R7A may limit and sequence the implementation for safety, but it must not recommend deferral,
manual-only substitution or an R8 start before cumulative R7 acceptance.

- Production backend does not call an image generator. A real render uses an explicitly bounded
  external or interactive handoff; provider/model/model version are provenance metadata.
- R7 registers an exact already-rendered raster as a normal CatalogueMedia candidate only after a
  complete subject/reference/rights/packet/result/QA chain. Registration never approves, selects,
  marks suitable or publishes.
- Manual and R7 candidates have identical technical, rights, Owner review, selection, suitability
  and publication gates. Manual upload remains fully usable during provider/R7 failure.
- Reviewer is read/recommend only. Owner alone performs every product-effect media/publication
  mutation. A service/worker gets a non-user, deny-by-default exact-operation capability and no
  Owner-equivalent credential.
- Private media, personal data and production credentials never enter research/provider packets.
  Live provider/generation calls never run in CI.
- Each job has deterministic manifests/checksums, bounded attempts, durable cancellation/resume,
  idempotency, audit, exact cleanup and rollback evidence. Dry-run has zero DB/storage/provider
  effects.
- R7 enters the accumulated candidate only after a controlled non-production pilot and independent
  cumulative acceptance. R8 and deployment remain separately authorized.

The detailed contract is
[R7 Controlled Media Recovery](design/R7-controlled-media-recovery-contract.md). A real technical
or legal blocker is reported against the affected stage; it does not silently change this decision
to `DEFER R7`.

### ADR-R7-001 — Controlled-media-recovery foundation

**Decision:** corrected foundation through R7B.4, R7C, R7D, corrected R7E/R7E.1 and corrected
R7F/R7F.1 are independently accepted. R7G and R7G.1 were independently `NEEDS FIX`; R7G.2
remained unaccepted; R7G.3 locally corrected its commit-time authority/full-manifest/exact-result/
versioned-storage findings but received independent `NEEDS FIX` for generic retention. R7G.4
locally corrects that bounded maintenance defect and awaits independent acceptance.

R7B complements the retained illustration tables with versioned `r7_*` operation/evidence tables
instead of rewriting history. Exact FSM transitions, immutable checksummed evidence, restrictive
links and typed transition audits are database-enforced. A non-user identity is permitted only for
an exact deny-by-default operation family and cannot impersonate Owner, access private media, or
moderate/select/decide suitability/publish/revoke. The legacy campaign apply boundary is Owner-only;
Reviewer remains read-only there and future recommendations are append-only advice. New R7 states
do not use `published`; only existing CatalogueMedia publication checkpoints establish public
availability. R7B authorizes no provider/render/raster/registration execution or pilot.

Independent review found that original R7B did not enforce insert states or complete lineage in
PostgreSQL, blocked required atomic outcome fields, collapsed case-sensitive URL identity and left
the correction successor lifecycle inconsistent. R7B.1 keeps the same bounded architecture and
corrects those implementation details: all eight initial states and FSM edge pairs are enforced,
typed edge outcomes are one-time and replay-bound, an accepted correction is consumed by exact
service authority with one successor attempt, and structural URL normalization preserves path/query
case. Because `20261101_0072` was unreleased, unaccepted and had no shared/non-ephemeral consumer,
it is corrected in place after destruction of isolated old-version volumes. R7C remains unstarted.

Independent review then marked R7B.1 `NEEDS FIX` for non-durable historical replay, optional audit
coupling, NULL outcome bypasses, actor/authority drift, incomplete child/job grant-state checks,
correction/cancellation races and destructive deletion. R7B.2 keeps the same bounded architecture:
PostgreSQL creates one exact immutable receipt transactionally; replay authorizes before audit
lookup; typed outcomes and exact actor pairs fail closed; children share the job grant and forward
work stops at cancellation/terminal state; fixed correction locks serialize cancellation; and all
18 R7 tables reject ordinary DELETE. The delete fence does not claim schema-owner or `TRUNCATE`
protection, and no hidden recovery job authority is added. `0072` remains the sole corrected
unreleased revision. At that checkpoint R7C remained unstarted pending independent R7B.2
acceptance; the later R7B.3 disposition below supersedes that gate.

Independent review marked R7B.2 `NEEDS FIX` because structural Owner actors were not tied to the
job's exact authorized Owner/current role, parent phases remained permissive, most child mutations
were not serialized against parent transitions, compound replay applied current gates too early
and job-create replay omitted actor/correlation identity. R7B.3 keeps the same foundation and adds
exact use-time Owner/Reviewer validation, a fail-closed phase allowlist, parent-first locking for
repository/direct child writes, immutable compound replay and complete job-create identity. The
same unreleased `0072` remains sole/current. R7C remains unstarted pending independent R7B.3
acceptance and separate authorization at that historical checkpoint.

Independent review retained R7B.3's exact-Owner/phase/compound-replay work but found that live role
checks and create replay could still use cached ORM state, generic replay looked up resources before
scope authorization, generation-packet membership was not sealed, rights decision authority was
ambiguous, zero UUID parity was incomplete and the raw direct-SQL lock-order claim was too broad.
R7B.4 adds fresh use-time authorization, non-disclosing parent/child/receipt lookup, one-time
Owner packet sealing with a canonical recomputed membership fingerprint, exact Owner-only rights
attribution, database/repository zero-UUID rejection and an explicit whole-transaction retry
contract for raw direct SQL. Corrected cumulative R7B–R7B.4 was independently accepted at
`c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`.

R7C chooses an internal operator CLI over one application service; no HTTP/public API is added.
The fixed `r7-orchestrator` identity validates one exact current Owner-authorized lineage, sealed
packet, current lawful rights disposition, completed QA and receipt-bound raster before creating a
normal CatalogueMedia candidate and normal processing job. The actor is not stored as a fake Owner
submitter, cannot supply storage keys/grants and has no moderation, selection, suitability or
publication authority. Manual and R7 candidates converge only at the ordinary quarantine/worker
pipeline and retain identical downstream Owner gates.

Additive migration `20261102_0073` records exact execution/restart facts and append-only stage
evidence without rewriting `20261101_0072` or historical media. Exact replay is idempotent; changed
facts conflict; same-item/output duplicates fail before mutation. PostgreSQL/media/job creation is
atomic, while storage uses explicit exact-key prepare/copy/verify/compensate stages. Registered is a
terminal successful registration state; a later temporary-object delete failure is recorded as
append-only `cleanup_required` stage evidence and is safely retried without invalidating or
duplicating the candidate. Broad orphan discovery remains R7G.

R7C deliberately supports `prototype_illustration` only. It was independently accepted at
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`.

R7D adds one canonical recursive-positive-schema export, a credential-free adapter protocol with
only `interactive_file_v1` and a deterministic local stub, immutable dispatch/acknowledgement,
decoded exact-result ingress and an existing-worker `r7_result_ingress` handler. The server derives
result/key identity, persists encrypted durable intent before the exact object write and fences the
domain commit with the live lease. Cancellation/timeout/replay are exact; a stale worker cannot
commit or clean another worker's object.

R7D stops at `accepted_for_qa`. It makes no live provider call, performs no automatic QA or R7C
registration, creates no CatalogueMedia/product/publication effect and adds no participant API/UI.
R7D was independently accepted at `1bd739a89d6f394cb4c27fb413f983ebd9174e03`.

### ADR-R7-002 — Rights, provenance and QA policy

**Decision:** implement `r7-rights-policy-v1` as engineering validation, never as legal advice.

Only current complete PD, CC0 and attribution-complete CC BY 4.0 generation-input evidence with
explicit transformation permission and no restrictions is eligible. Unknown, unverified,
restricted, forbidden, custom, incomplete or ambiguous evidence fails closed and creates a
protected immutable legal-review blocker where applicable. No qualified resolver exists; Owner,
Reviewer, operator, service and worker cannot resolve such a case as legal authority.

Source/rights corrections are immutable linear successors. One shared validator recomputes exact
Owner/item/subject/packet/instruction/reference membership and blockers for R7D export and R7C
registration. R7C additionally requires exact current passing technical and factual QA. Technical
QA enforces exact stored bytes and sealed-packet limits. Factual evidence is either a test-only
deterministic stub or a protected operator-evidence reference; there is no live model/provider
call. R7 receipt HMAC uses a versioned domain-separated subkey.

R7E adds no participant API/UI, qualified legal resolution, Reviewer recommendation, Owner product
effect, automatic registration, publication or pilot. R7F–R7I, R8, release and deployment remain
separately gated.

### ADR-R7-002 addendum — R7E.1 attribution and QA completeness

**Decision:** one provider-neutral `r7-public-attribution-v1` projection derives public credit only
from exact current eligible Owner-recorded rights. PD/CC0 produces `false/null`; CC BY 4.0 preserves
required normalized credit in packet order with exact deduplication and stable
U+0020/U+00B7/U+0020 delimiter.
Unsafe output blocks before dispatch. R7C registration v2 stores/revalidates this projection and
the ordinary CatalogueMedia fields without changing `rights_basis=generated` or granting product
effect.

Factual ruleset v2 requires one passing identity, geometry, colour and markings finding; explicit
coverage/ambiguity blockers derive fail or needs-review. Attempt completion binds the locked result
to the exact attempt in application code and includes result identity in replay fingerprint. Source
checksum v2 binds job, subject, key/version and original/canonical source identity. Historical v1
evidence remains preserved and fail closed. Additive `20261103_0075` provides structural/transition
parity; it is not claimed to reproduce every application SHA-256 calculation in PostgreSQL.

R7E.1 adds no UI, legal resolution, Reviewer product authority, provider call, automatic approval,
selection, suitability or publication. Corrected R7E + R7E.1 were subsequently independently
accepted at `47846be91f2d858f397210939e61da591002234e`, authorizing the exact R7F base.

### ADR-R7-002 addendum — R7F protected human review

**Decision:** Reviewer advice is append-only, exact-context evidence and never product authority.

Only an actionable `r7c-registration-v2` row with a current complete R7E/R7C graph, exact processed
CatalogueMedia, all three derivatives, public attribution and current item/media fingerprints may
receive a recommendation. The versioned review fingerprint binds those facts. Registration v1,
stale/superseded/tampered/legal-blocked evidence fails closed.

Reviewer may record only `recommend_approve`, `recommend_reject` or `needs_owner_review` with a
bounded reason. Exact retry is idempotent, changed replay conflicts and concurrent advice forms one
linear supersession chain. Current Reviewer role is checked at use time. Advice never approves,
rejects, selects, marks suitable, publishes, changes storage or grants service/worker authority.

The exact authorized Owner sees current advice/history but makes an explicit decision only through
the existing CatalogueMedia approve/reject operation. That transaction locks and revalidates the
complete R7 graph. Recommendation is optional advice: its absence neither creates an automatic
decision nor prevents an authorized Owner decision. Approve/reject does not imply selection,
suitability or publication; rejection preserves immutable R7 evidence. Manual upload remains on
the pre-existing path with the same downstream Owner gates.

R7F adds no schema, provider call, legal resolution, automatic product effect, pilot or production
action. R7G remains separately gated by independent R7F acceptance and exact-SHA authorization.

Independent review later marked R7F `NEEDS FIX`. It retained this product decision but established
that R7F had not proved cached-request role revocation, actual Garage bytes or post-cleanup-worker
history. The historical addendum above is retained; R7F.1 is the corrective implementation record.

### ADR-R7-002 addendum — R7F.1 fresh authority, exact bytes and terminal history

**Decision:** actionability requires both fresh mutation-time authority and exact current stored
bytes; immutable decided history is separately readable without restoring actionability.

- Reviewer and Owner mutations lock and refresh the authenticated user from the database before
  replay/target lookup, requiring active, non-deleted and current role. Owner still must equal the
  job's exact authorized Owner. A cached ORM identity is not authority.
- Recommendation, approve and reject read only the exact recorded original/thumbnail/gallery/detail
  keys and verify original facts plus deterministic ordinary-processor output. Missing, overwritten,
  swapped or malformed objects fail closed without storage-key disclosure.
- R7 rejection does not invoke generic media-object deletion. Until R7G records durable exact
  cleanup/rollback evidence, rejected objects remain in closed quarantine. Manual/non-R7 rejection
  keeps its existing behavior.
- Approved/rejected recommendation and Owner-decision facts remain protected immutable history
  after terminal parent state. That projection has no review fingerprint, mutation controls or
  dependency on preview availability.
- Recommendation reasons reject normalized Unicode control/format/surrogate content, including
  bidi isolates/overrides and zero-width spoofing, while retaining ordinary RU/EN.

This addendum changes no schema, authority role, manual-upload/publication contract or Owner-only
product effect. Corrected R7F/R7F.1 were subsequently independently accepted at `d0f1a6d...`,
authorizing R7G from that exact checkpoint.

### ADR-R7-001 addendum — R7G deterministic exact recovery

**Decision:** one strict manifest and durable exact targets are the only R7 cleanup/rollback
authority. Dry-run is read-only information, never reusable mutation authorization.

- `r7g-manifest-v1` binds an exact current Owner/job grant, ordered subject identities and item,
  packet, rights, QA and result fingerprints. Default size is 10, an explicit extended reference
  permits at most 25, and changed facts/unknown fields/conflicting replay fail closed.
- `r7g-dry-run-plan-v1` is produced by the same parser/assessment/target planner under PostgreSQL
  `SET TRANSACTION READ ONLY`. It creates no rows/jobs, mutates no storage, calls no provider and
  returns no mutation token.
- additive `20261103_0076` recorded append-only exact Owner authorization and per-target lineage,
  expected facts, processor boundary, attempts and outcomes. The historical R7G checkpoint had 22
  R7 durable tables fenced against ordinary DELETE; R7G.1 adds the separately fenced grant table.
  Neither checkpoint claims schema-owner/`TRUNCATE` protection or a separate least-privilege
  runtime DB role.
- the ordinary worker executes only an encrypted exact authorized event while holding the current
  lease. It performs exact object `get/delete` only; wildcard, prefix and bucket listing are absent.
- missing is idempotent `already_absent`; changed ownership/bytes/type is retained as `residual`;
  selection/suitability/publication makes every target `blocked_current`; aggregate success is
  impossible while a residual/blocked target remains.
- cancellation is checked before the next effect. Cancelled work cannot reopen automatically;
  unchanged-facts resume or a fourth attempt requires a fresh current-Owner authorization linked
  to the prior event. Owner product decisions are never replayed by recovery.
- processor/config/Pillow mismatch is its own fail-closed compatibility outcome and never evidence
  that current bytes are corrupt.
- empty schema downgrade/re-upgrade is supported. Data-bearing preflight blocks automatic downgrade
  below `0075`, preserves evidence/objects, disables R7 execution and requires a compatible forward
  fix/application rollback. It performs no automatic destructive export/delete.

R7G added no participant HTTP/UI, provider call, legal conclusion, automatic moderation/selection/
suitability/publication, pilot, release or production action. Independent review subsequently
marked it `NEEDS FIX`; the bullets above are retained as the historical local contract and are
superseded where corrected by R7G.1 below.

### ADR-R7-001 addendum — R7G.1 exact Owner consent and effect fence

**Decision:** R7 cleanup/rollback authority is an expiring server-issued grant from the exact
authenticated current Owner. Host/CLI access, a caller-supplied UUID or static phrase is not Owner
consent.

- The protected Owner path issues `execute`, `resume`, `extended_attempt` or exact cancellation
  authority bound to manifest, full graph, subject/event/prior-event, targets, nonce, expiry,
  idempotency and audit correlation. CLI/service may consume or dispatch it but cannot mint a
  user/Owner actor.
- Resume is per subject. Completed subjects never reopen; one eligible prior has at most one exact
  successor; durable original targets remain authoritative after partial effects.
- The chain-wide budget is three normal attempts plus one separately authorized bounded extension.
  Resume does not reset the budget and extension cannot repeat.
- Before every effect, PostgreSQL locks and revalidates the exact job, event, grant,
  authorization, target set and live lease/cancellation state. Direct SQL cannot add or mutate a
  target outside the sealed contiguous manifest.
- Garage's tested compatibility lacks versioned/conditional delete but enforces
  `CopySourceIfMatch`; an exact same-key conditional copy is the storage linearization fence under
  the database locks. Changed bytes are retained rather than deleted.
- Dry-run uses one `REPEATABLE READ READ ONLY` snapshot and has zero DB/storage/provider effects.
- Amended unreleased `0076` itself refuses downgrade when its R7G-owned rows exist. Broader v2
  registration/attribution/retained-media detection remains a distinct operational preflight and
  is not an intrinsic Alembic guarantee.

No public/ordinary frontend path, provider call, automatic moderation/selection/suitability/
publication, pilot, release or production action is authorized. Independent review subsequently
marked R7G.1 `NEEDS FIX`; its accepted-looking local claims remain historical and are superseded
where corrected by R7G.2 below.

### ADR-R7-001 addendum — R7G.2 current facts, consumption and provider-safe effects

**Decision:** one immutable operation manifest and one transactionally consumed exact Owner grant
are required for recovery. Immutable prior targets retain recovery identity, but never replace
current item, lineage, rights, QA, media or product-effect eligibility.

- Grant issuance and consumption lock/recompute the current item, job, subject, registration,
  packet/references, rights/legal, QA, result, media ownership and product-effect graph. A stale
  subject rejects the whole submitted request with no new authority or effect.
- Resume/extension retain the exact original manifest. A separate strict per-registration prior
  map chooses eligible successors; completed subjects remain in the manifest but never reopen.
- Operation idempotency and grant-issuance nonce are separate. An expired/session-invalid
  unconsumed grant stays immutable/unusable, while fresh Owner authentication can issue a new grant
  for the unchanged operation. Consumed work cannot be reauthorized.
- A grant is consumed and result-sealed before authorization/event/background insertion. A
  deferred PostgreSQL invariant requires the complete exact result set at commit. PostgreSQL and
  the worker independently require current Owner/session, `consumed` state and exact action,
  manifest, event, authorization, background and result parity.
- PostgreSQL `clock_timestamp()` is authoritative for session/grant validity, lease, operation
  deadline, final effect decision and security transition ordering.
- Exact historical cancellation replay is resolved before the current mutation gate. First new
  cancellation authority is limited to genuinely `planned` or `executing` work.
- Storage deletion is allowed only for a provider-addressable immutable exact version. Garage 2.3
  cannot provide that primitive, so R7 records `residual/atomic_delete_unavailable`, retains the
  object and requires bounded manual recovery. Conditional copy followed by unconditional delete
  is explicitly forbidden and is not described as atomic.
- R7G.1's Prettier PASS was false. R7G.2 preserves that historical correction, mechanically
  formats only the three inherited files and retains complete stdout/stderr/real exit evidence.

The amended unreleased sole head remains `20261103_0076`; no accepted migration through `0075`
changes. The contract does not claim schema-owner/disabled-trigger/`TRUNCATE` protection or a
separately proven least-privilege runtime DB role.

No public/ordinary frontend path, live provider/model/research call, automatic moderation/
selection/suitability/publication, pilot, release or production action is authorized. R7G.2
independent acceptance is pending. R7H requires that acceptance, separate explicit at-most-10-
subject pilot authorization, an exact synthetic allowlist, eligible rights with no open legal-
review cases, approved provider/DPA/retention/privacy terms, isolated credentials/storage and an
exact zero-residual cleanup plan.

Independent review retained R7G.2 evidence as authentic but did not accept its implementation;
the decisions above remain requirements and are tightened by the following bounded addendum.

### ADR-R7-001 addendum — R7G.3 commit authority and immutable-version storage

**Decision:** an R7 recovery result is authoritative only if the exact session/Owner/grant and the
whole durable result/background set are still valid at the serialized commit boundary.

- The canonical lock order is grant, exact issuing session, then exact Owner user. Application and
  PostgreSQL paths use the same order. If authority owns the locks first, revocation linearizes
  after it; if revocation commits first, authority fails closed.
- Immediate and deferred checks use PostgreSQL `clock_timestamp()` for session idle/absolute,
  grant expiry and current Owner eligibility. The deferred check repeats those facts instead of
  trusting an earlier trigger.
- The immutable full original manifest defines the authority/safety scope at issue, consume and
  resume. A separate selected-prior map controls only which successors create new effects. Any
  stale retained subject rejects the entire operation.
- PostgreSQL independently computes a canonical result identity map, result reference and result
  fingerprint. Exact authorization/event IDs and an immutable allowlisted background-job ID,
  kind and payload must match it at commit; extra, missing, forged or substituted rows fail.
- Missing, empty and literal-null S3 version identifiers are never treated as immutable. Exact-
  version delete requires bucket status `Enabled`. Exact-key `HEAD` after deletion must prove no
  older/newer/concurrent object resolves; otherwise the target remains an explicit residual and
  cleanup does not complete.

The sole head remains amended unreleased `20261103_0076`: the revision is confined to the
independently unaccepted R7G-series branch lineage, with no recorded shared/non-ephemeral consumer
or deployment. No accepted migration through `0075` changes and no production migration is
authorized.

No provider/model/research call, automatic product effect, pilot, R7H/R7I/R8, release or
deployment is authorized. Independent review assigned R7G.3 `NEEDS FIX` because its durable
background authority history collided with generic operational retention. The authority and
storage decisions above remain requirements.

### ADR-R7-001 addendum — R7G.4 durable authority-job retention

**Decision:** a background job with non-null `r7_authority_payload` is part of durable R7
authority/evidence history and is not owned by generic terminal-job retention.

- Generic old `SUCCEEDED` and `DEAD` pruning requires a null R7 authority payload. Ordinary
  30/90-day retention is otherwise unchanged.
- The payload, rather than a maintained string-kind list, is the boundary because migration
  `0076` already constrains the exact R7 kinds that may carry it.
- The existing immutable-history trigger and restrictive compensation-authorization FK remain
  active; direct deletion is still rejected.
- Startup and repeated maintenance must finish normally while retained R7 jobs remain available
  for exact inspection/replay.
- No archival/deletion lifecycle is inferred. A future policy must own the entire grant,
  authorization, event, target, result and background graph through a separate audited design.

No schema, API, frontend, provider, storage or product/publication change is authorized by this
addendum. R7G.4 and cumulative R7G were subsequently independently accepted at `b394073...`.

### ADR-R7-001 addendum — R7H pilot disposition and text-only evidence conflict

**Record:** Owner authorized the bounded R7H pilot from independently accepted checkpoint
`b394073...`, with no more than eight isolated synthetic subjects, no live provider/research, no
publication and no application/schema correction inside the pilot.

Mandatory P2 is not implementable at the accepted checkpoint without violating one side of the
contract: `research_grounded_text_only` permits no generation-input pixels/references, while the
packet-seal and rights/QA implementation plus PostgreSQL require at least one reference membership.
R7H therefore records `NEEDS FIX`; it does not invent a reference, weaken the database guard or
continue to a false pilot pass.

This is a disposition, not authorization to change the product. A separately authorized R7H.1
must version an explicit text-only evidence mode, keep a complete factual dossier, retain strict
rights-qualified membership for visual-conditioning modes and align Python/PostgreSQL fingerprints
and eligibility. Only after independent acceptance may the complete R7H pilot be rerun. R7I and R8
remain unstarted.

### ADR-R7-001 addendum — R7H.1 versioned packet evidence modes

**Record:** On 2026-11-08 the Owner authorized one bounded correction plus a conditional full R7H
rerun. The authoritative packet evidence modes are versioned and mutually exclusive:

- `licensed_visual_conditioning` supplies one or more OMA-managed, rights-qualified visual inputs
  and retains the existing byte-for-byte reference fingerprint;
- `research_grounded_text_only` supplies no visual pixels and instead binds a complete exact
  factual dossier; and
- `owner_guided_visual_reconstruction` supplies no OMA-managed pixels or URLs, binds a complete
  dossier plus an exact current-Owner attestation, and is restricted to the interactive/manual
  handoff. It is not an `allowed` licence disposition or qualified legal review.

All modes still require exact result receipt, technical and factual/visual QA, candidate
registration, ordinary CatalogueMedia processing and later human review. None approves, selects,
marks suitable, publishes or revokes automatically. Migration `20261108_0077` backfills prior
packets only as licensed visual without changing their packet JSON/checksum/fingerprint and blocks
lossy downgrade when nonvisual evidence exists.

Phase-A tested source is `8848b10b94c35e941add3fec18c45551a81d2607`; local correction gates
pass, independent acceptance is pending. The conditionally authorized fresh R7H rerun may proceed
only after the source/documentation checkpoint is frozen and may not patch another foundation
defect. Historical R7H `NEEDS FIX` remains unchanged. R7I and R8 are not authorized.

### ADR-R7-001 addendum — conditional R7H rerun disposition

**Record:** The frozen R7H.1 source was exercised through eight fresh isolated P1-P8 subjects.
Those pilot cases and the focused R7 regression selections passed with zero live-provider,
selection, suitability, publication or revocation effects. The mandatory shared full backend suite
then found that three operational restore/deploy smoke scripts and the deploy-safety expected-head
contract still target Alembic `20261103_0076`, while the additive repository/database head is
`20261108_0077`.

The Owner's Phase-B contract requires stopping rather than patching a second foundation defect
after the R7H.1 checkpoint is frozen. The rerun is therefore `NEEDS FIX`; the browser journey was
not started, R7I remains unauthorized, and useful pilot/focused evidence is retained without being
promoted to acceptance. A future R7H.2 requires separate authorization and must preserve the real
`0076 -> 0077` previous-head safety path while aligning current-head operational tooling.

### ADR-R7-001 addendum — R7H.2 operational-head alignment

**Record:** The Owner separately authorized R7H.2 from exact base `ba481992...`. Release tooling
now has one explicit expected head, `20261108_0077`, independently checked against both the
repository migration graph and exact database current output. P7.6 and P7.13 prove local fresh and
`0076 -> 0077` backup/restore behavior; Cloud.ru/production remains outside authorization and is
not inferred from source tests.

R7H.2 also completes the deferred real Owner/Reviewer browser gate without changing product UI.
An existing published image remains selected, suitable and public while an R7 candidate is
recommended, approved, rejected or fails closed. No service/Reviewer authority, automatic
publication or migration semantics change. R7H.2 is `LOCAL PASS` only; historical R7H and the
conditional rerun remain `NEEDS FIX`, independent acceptance is pending and R7I/R8 remain
unauthorized.

### ADR-R7-001 addendum — R7H.3 strict restore and A-before-B evidence

**Record:** Independent review retained R7H.2's local corrections but required complete database
revision parsing, missing-parent graph denial, an actually executed isolated INFRA-2B restore and
proof that public image A existed before candidate B preparation. R7H.3 keeps the expected head
independent, requires one complete database row equal to `20261108_0077`, and rejects malformed,
missing-parent, duplicate and cyclic literal migration graphs.

INFRA-2B now has one narrow shared pre-migration rule: declared source revision, immutable backup
metadata and the complete restored database revision set must match before any upgrade. The local
adapter executes that rule on disposable PostgreSQL/Garage/restic for both current `0077` and a
legitimate historical `0076 -> 0077` restore; Cloud.ru/production remains untested.

The acceptance harness must publish A through the ordinary layered publication path before it
creates B's current input graph. Exact A selection, suitability, publication and public derivative
identities must survive registration, worker processing and human review of B with zero new
revocation. This is evidence clarification only: it adds no automatic product effect, migration or
frontend behavior. R7H.3 and cumulative R7H require independent acceptance; R7I/R8 remain gated.

### ADR-R7-001 addendum — R7H acceptance and R7I cumulative handoff

**Record:** Owner records R7H.5 and corrected cumulative R7H as independently accepted at exact
checkpoint `f6427647fd2ba5d1819e0942fedbdba1319895c6`. Historical R7H–R7H.4 local and independent
dispositions remain historical truth.

R7I is authorized only to reconcile the complete R7 implementation/evidence at that frozen SHA.
Its local matrix satisfies the locally verifiable section 12 and 14 gates and produces the section
15 handoff. Explicit independent cumulative R7 acceptance remains a separate external decision.
R7I authorizes no product change, accumulated candidate, R8, production migration, release or
deployment.

### ADR-R7-001 addendum — independent R7 acceptance and RC1 preparation

**Record:** On 2026-11-08 independent review accepted cumulative R7 at frozen code
`f6427647fd2ba5d1819e0942fedbdba1319895c6` and accepted the R7I closeout at documentation SHA
`aaff1ec9009895071d2b46d8847833de68233568`. This later disposition does not rewrite R7I's
historical local verdict, earlier `NEEDS FIX` findings, raw archives or evidence.

The Owner authorizes one documentation-only RC-PREP branch directly from accepted R7I. RC1 fixes
the exact R0–R7/UX lineage, sole migration head, dependency lockfiles, invitation-only run mode,
residual limits and the two-phase R8 plan. It authorizes no application/schema/dependency change,
merge, tag, image/registry operation, provider call, production check, migration, release or
deployment.

R7 evidence attribution is corrected prospectively in the current matrix: R7H.1 changed packet
evidence modes, recovery fingerprints/eligibility and added `0077` after R7G.4; the compatibility
`77 passed` belongs to the R7H rerun/R7H.2, while R7H.3 separately records focused `81 passed`,
full backend `2337 passed / 2 expected skips` and A-before-B/role/browser evidence.

The next authorized action, if separately approved, is R8 Phase A against the exact frozen RC SHA.
R8 Phase B, release and deployment remain separate gates.

### PRD-12 — R6B product-information architecture

**Decision:** `OWNER-APPROVED` by the R6B implementation authorization on 2026-11-01; locally
implemented on `codex/renovation-r6b`; independent acceptance pending.

- Authenticated work navigation contains work. Terms, Privacy Policy, Community Guidelines and
  Contacts are not duplicated in its desktop sidebar/mobile drawer; Privacy & sharing and Apps
  remain tasks.
- The authenticated workspace footer and public footer each contain exactly Apps, Terms, Privacy,
  Guidelines, Contacts and Support.
- The local/native footer contains exactly Apps, Terms, Privacy and Contacts. Local backup/restore
  remains a workspace function, and local mode does not imply Community or server privileges.
- No About page or replacement settings architecture is required.
- Capability/role visibility, route authorization, legal meaning and local/server boundaries are
  unchanged. This exact resolution is approved from R6B onward and is not retroactive evidence of
  approval before the R6B prompt.

### PRD-19 — Personal Collection Navigation and Scope

**Decision:** `OWNER-APPROVED` on 2026-10-28 as R3 direction. R3D was separately authorized for the
one-Collection slice; R3E was separately authorized on 2026-10-30 for selected-owned browsing.
R3F was separately authorized; independent review required the bounded R3F.1 correction. That
correction and the cumulative planned functional R3 scope were subsequently independently accepted
at `a413214f18c47896f735bf104e9297cb99889d2d`. The original R3F findings remain historical.

- Preserve existing CollectionItem list sorting by name, creation time, manufacturer, natural
  model number and production date, plus current manufacturer/series/scale/condition/category/tag/
  vehicle filters.
- Add a Collection Navigator design for acquisition and production year/date ranges, exact model
  number and series issue, seller, acquisition price and presence/absence of those values. Add
  acquisition-date, purchase-price and seller sorting.
- Keep `created_at` distinct from actual acquisition date. Preserve historical date precision,
  unknown dates/prices, currency identity and user records without a Catalogue link.
- Natural values such as `A2` and `A20` must order naturally. Exact search must not introduce
  substring false positives. For magazine collections, `series + issue_number` may be a dedicated
  navigation dimension, but issue number, article, model number, scale-model production date and
  prototype-vehicle year remain distinct facts.
- Add one, several or all owned server collections as a future browsing and Analytics scope.
  Validate ownership of every `collection_id`; aggregate and paginate on the server; deduplicate
  according to an explicit contract; preserve lifecycle and valuations.
- Never silently total money across currencies. Collection-local categories cannot be assumed to
  form a global taxonomy.
- Follow Simple Surface, Powerful Core: search, scope and sort remain primary; advanced filters are
  disclosed; active conditions appear as compact chips; URL state survives refresh, Back/Forward
  and item-card navigation.
- Do not build a second collection system, migrate data or widen public access to financial or
  personal media information.

R3A completed the required discovery/API/UX audit and split the runtime work into small testable
packages. Cumulative R3C was independently accepted at `6dfd3a2...`. Cumulative R3D/R3D.1 was
accepted at `4596932b...`. R3E now implements browsing across one, selected several or all owned
server Collections; none of these packages authorizes R3F Analytics.

### R2 independent closeout and R3A discovery

**Record:** the subsequent independent review accepted R2D.2D.3 and closed the planned R2
functional scope at repository/package level at cumulative HEAD
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`. This happened after the D.3 local report; the report's
then-current “acceptance pending” statement remains valid historical evidence. The Renovation
programme remains `PARTIAL`, and production remains `NOT TESTED` and `NOT DEPLOYED`.

**R3A result:** the source-verified contracts and package sequence are recorded in
[R3 Personal Collection Contracts](design/R3-personal-collection-contracts.md). They implement no
runtime or policy change. In particular:

- the personal-image resolver shape, selected-owned API shape, 50-Collection implementation bound
  and package sequence are R3A proposals, not Owner-approved implementation details;
- R3A recommends an optional personal `issue_number`, distinct from article/model/Catalogue issue,
  but does not authorize a schema change;
- R3A recommends the label **Acquisition price** across recorded acquisition types, always
  currency-qualified; choosing purchase-only semantics is still an Owner decision;
- local/server separation, personal-media privacy, physical-item identity, currency grouping and
  authoritative Catalogue publication eligibility remain existing constraints rather than open
  policy choices.

**R3D resolution on 2026-10-30:** the Owner newly approved optional private
`CollectionItem.issue_number` (trimmed nullable text, 64 characters, leading zeroes preserved,
no inference/backfill/uniqueness) and the label **Acquisition price / Цена приобретения** over
recorded `Acquisition.price` for every acquisition type. Numeric range/sort requires one explicit
currency; zero is present, null is missing, no FX is implied and Analytics remains purchase-only.
These decisions apply from R3D and do not retrospectively convert R3A's proposal into prior
approval. Original R3D independent `NEEDS FIX` remains historical; R3D.1 closes it and cumulative
R3D/R3D.1 is accepted at `4596932b3ee4483db8797cfaa986fe3ad842058b`.

**R3E resolution on 2026-10-30:** selected browsing uses `scope=selected` with `1..50` unique owned
Collection UUIDs and a separate defensive `100` raw-value cap; `scope=all` accepts no IDs. The
complete selected set is validated in one owner-qualified query, malformed input is `422`, and any
missing/foreign ID rejects the whole set with non-disclosing `404`. Canonical URLs sort/deduplicate
IDs, Collection-local categories retain exact identity, pages remain live server views, and
mutation targets always remain one explicit Collection. This is local `PASS` on
`codex/renovation-r3e`; independent review required R3E.1, and cumulative R3E/R3E.1 was accepted at
`6b860f64352ee2275270a75b873939e93bb1e7b7`. Production remains `NOT TESTED`.

Corrected R3F/R3F.1 and cumulative functional R3 were later accepted at `a413214f...`. No later
package begins automatically.

### R3B — Personal image priority and Catalogue fallback

**Result:** repository/package `PASS` on `codex/renovation-r3b`; tested application code
`470ae2073eaf1dbf325c537bafaeff69197023b9`; production `NOT TESTED` and `NOT DEPLOYED`.

- One owner-authorized, set-wise projection now serves existing Collection list, personal search
  and physical-item detail endpoints.
- Ready private primary/ordered Media wins over an independently eligible current Catalogue
  photograph or prototype illustration; otherwise the UI uses the placeholder.
- Source identity, delivery availability and private processing summary remain separate. Known
  undeliverable media does not silently become absence or a lower-priority fallback.
- Catalogue bytes are not copied, public/profile/share DTOs are not widened, and private media
  remains excluded from every public surface.
- R3B added no schema, cache, second Collection/media system or policy decision for issue number,
  price, Navigator or selected-Collection Analytics.

R3C is the recommended next bounded slice, but remains unauthorized until a separate Owner prompt.

### R3B.1 — Continuity, recovery and simple collector image presentation

**Decision/result:** the Owner Addendum refines PRD-04 and replaces R3B's universal visible source
captions. The corrective package is local repository/package `PASS` on
`codex/renovation-r3b1`, tested application code
`9006e012b081c96d9da3ff196ace07b2788a3ecb`; independent acceptance is pending.

- Illustration research/reference URLs, generation prompts or notes, rights basis/evidence and
  authoring/review workflow remain protected administrative provenance. They are not collector
  presentation fields and are not inferred into `public_attribution`.
- Ordinary OMA `own_work`/`generated` media keeps `attribution_required=false` unless its exact
  existing media contract says otherwise. No historical flag or real publication is mass-reset.
- Collection/Home/search cards omit universal source captions. Item detail uses a quiet
  **From Catalogue / Из каталога** indication with an accessible optional explanation. An exact
  `attribution_required=true` credit remains visible beside the image.
- Successful item/lifecycle mutation responses preserve the authoritative projection; confirmed
  deletion and source changes cannot revive stale media; recovery is source-revision-fenced; upload
  feedback is scoped to exact current media IDs.
- No source-of-truth API, publication policy, schema, public-personal-media boundary or factual
  Catalogue Sources feature is removed or broadened.

This correction does not authorize R3C or later work.

### PRD-03 — Guest Catalogue continuity with protected Exchange

**Decision:** `OWNER-APPROVED` on 2026-10-27 for R1B.

- Published Catalogue list, detail, public images/characteristics, refresh, back navigation, and
  manufacturer/series destinations are guest-accessible in RU and EN.
- `GET /api/v1/catalogue/items/{id}/exchange-offers` retains `ParticipantAuth`; R1B does not make
  Exchange offers public and does not change backend authorization.
- An anonymous Catalogue detail must not call that endpoint. When the Exchange capability is on,
  it presents a localized sign-in invitation; when off, it presents no Exchange section.
- Authenticated 401 responses still invoke the existing global session-expiry behavior. R1B adds
  no broad interceptor exception and does not weaken private Collection, Wishlist mutation,
  Messaging, or other participant-only actions.
- A later proposal to expose Exchange offers to guests is a separate policy decision and must stop
  for owner approval before implementation.

This decision authorized only R1B. It did not authorize production deployment, R1C, R2, redesign,
or Catalogue image work.

### PRD-01 — Owner-Admin-Only Catalogue Governance

**Decision:** `OWNER-APPROVED` on 2026-10-27 for R1C.

- The global Catalogue is centralized administrative reference data and remains distinct from a
  collector's physical `CollectionItem`.
- Ordinary Users and Catalogue Reviewers cannot create new contribution/correction rows or mutate
  canonical Catalogue records.
- Catalogue Reviewers retain delegated canonical contribution/duplicate evidence inspection and
  previews. Global media queues/history/readiness are read-only for Reviewer; rejection,
  illustration actions and suitability require Owner under the R2B.2A amendment.
- Only Owner Admin may approve a historical contribution into canonical data, execute a duplicate
  merge, author/edit/publish/archive Catalogue records, or change a Catalogue-media publication
  state.
- Existing Catalogue UUIDs, data, media rows, rights, provenance, audit events, and historical
  contributions remain intact. Pending historical contributions are not auto-approved, rejected,
  migrated, or deleted.
- The exact matrix and endpoint boundary are normative in
  [ADR-R1-001](adr/ADR-R1-001-catalogue-governance.md).

This decision authorizes the bounded R1C policy/access correction and documentation reconciliation.
It does not authorize an administrative redesign, a new review-state machine, image processing,
production work, R2, or deployment.

### R2A — Catalogue Administration Workspace Foundation

**Decision:** `OWNER-AUTHORIZED` on 2026-10-27 from exact R1D HEAD
`428cda5dcd8da03759fa3ec8e95c85ae76981d37`.

- R2A may map the current Catalogue lifecycle and improve navigation, record creation/editing,
  responsive behavior, keyboard/focus behavior and explanatory copy on existing routes.
- It must preserve the R1C permission matrix, optimistic locking, separate draft/publish/archive
  actions, public Catalogue behavior, UUIDs, media/provenance/history and all backend states.
- It may propose R2B-R2D and an ADR where current contracts conflict, but it may not implement a new
  end-to-end media flow or silently choose new publication semantics.
- OPS-01 remains active; R2A authorizes no production access, merge, release gate or deployment.

This is package authorization, not an acceptance of ADR-R2-001 and not authorization for R2B.

### R2B.1 — Catalogue Media Publication Contract & Safety

**Decision:** `OWNER-AUTHORIZED` on 2026-10-27 from exact R2A HEAD
`c5598b8b06297ea28855534eef9887ff67fe43f2`.

- Accept ADR-R2-001 Option A and reconcile authoritative terminology.
- Use explicit active selection while preserving legacy `is_primary` fallback and all history.
- Implement the approved scope membership and optimistic expected-readiness contract when it fits a
  bounded, atomically testable slice.
- Preserve existing valid published images; withhold new, changed or removed members.
- Record, but do not implement, the conservative R2D merge contract.
- Do not build R2B.2 UI, R2C queue, R2D merge changes, image generation, migration or production
  work.

R2B.1 completed the bounded runtime/documentation slice without schema or data migration. OPS-01
remains active; no later package starts automatically.

### R2B.2 Revised Owner Contract / R2B.2A

**Decision:** `OWNER-AUTHORIZED` on 2026-10-27 from exact R2B.1 HEAD
`2cd08c83147eda7646a4cf29b533a094df52b5f8`.

- Manual one-model upload and future batch factory input are equal paths into one CatalogueMedia,
  provenance, selection, suitability and publication system. Manual work has no factory dependency.
- Every global-media mutation belongs to Owner Admin. Catalogue Reviewer is read-only for media
  queues, evidence, history and readiness; historical Reviewer decisions remain unchanged.
- One ready CatalogueItem can be published independently. Complete-cohort readiness is not required;
  historical cohort snapshots remain immutable compatibility authorization.
- Item publish uses an exact optimistic token and Owner checkpoint. Batch publication later composes
  independently revalidated items and reports honest per-item outcomes.
- A replacement may be staged without removing a still-valid current public image; changed invalid
  evidence for the published candidate still fails closed.
- R3 must implement private photo → eligible Catalogue fallback → placeholder without copying
  bytes, treating a load failure as absence, or disclosing private media.
- R7 may automate candidate preparation/QA/recommendations with narrow, provenance-rich operations,
  but autonomous approval/publication remains forbidden.

R2B.2A implemented only the architecture/security/backend foundation and the Reviewer restriction.
R2B.2B subsequently implemented the manual UI under its own authorization. R2C batch queue, R3
fallback and R7 factory integration remain separate packages. See
[ADR-R2-002](adr/ADR-R2-002-independent-item-media-publication.md).

### R2B.2B — Guided Owner Catalogue Workspace

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2B.2A HEAD
`6151656e89dc9daa5829ce0b7d1eba4d64b1864e`.

- Implement one exact-item workspace for create/resume, manual upload or existing-candidate reuse,
  technical review, selection, suitability, record publication and item-image publication.
- Keep backend mutations independent and explicit; no one-click hidden approval chain.
- Verify publication through the public Catalogue projection and loaded derivative rather than an
  administrative success response alone.
- Preserve the old eligible public image during replacement staging and every historical media,
  provenance, decision and publication row.
- Keep Reviewer read-only in UI and backend and use only synthetic data in isolated services.
- Record a baseline, complete real Owner browser/API/storage/worker acceptance and perform critical
  visual review across RU/EN, themes and supported narrow layouts.
- Do not start R2C, R2D, R3, R7, production work, real-candidate mutation or factory execution.

R2B.2B completed the bounded repository package without a migration. Combined R2B.2 is `PASS` on
the work branch; OPS-01 remains active and no later package begins automatically.

### R2B.2B Polish — Candidate-first visual hierarchy

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2B.2B HEAD
`780bdf445f2990aa958abbecc2b86a4a29d27faf`.

- Show a real candidate as the primary image when no public image exists; show public and prepared
  replacement together when both exist.
- Put mobile task/result and image before collapsed five-state diagnostics, candidates/history and
  the closed record editor.
- Treat published state as complete, retain one optional replacement action and keep Reviewer
  read-only neutral.
- Make multiple candidates countable, navigable, persistent and enlargeable without changing
  public DTOs or permissions.
- Audit the prior large Russian XLIFF diff and keep new translation changes bounded.
- Preserve all R2B.2A publication/security guarantees and do not start R2C.

The bounded Polish package is `PASS` on implementation commit
`8b06547fcf2f6bd3b49e7b3c8f973d928edc0245` after full frontend, real isolated E2E and visual
inspection. No backend, migration or domain policy changed.

### R2B.2C target — Owner Quick Publish

**Decision:** product/UX contract `OWNER-APPROVED` on 2026-10-28; bounded R2B.2C implementation is
complete with repository/package `PASS` and is not deployed.

- Offer **Save and publish** for an image personally prepared/checked by Owner and **Save as
  candidate** for deferred review.
- One explicit Owner authorization may allow a durable server workflow to complete technical
  approval, exact selection, suitability and independent item publication after mandatory file
  processing.
- Preserve separate domain evidence and audit for every step, exact rights/fingerprints,
  idempotency, stale/concurrent-change failure, privacy and the valid old public image during
  replacement.
- Claim success only after the real public DTO and allowed derivative agree with the exact media.
- Keep Reviewer read-only; do not start the factory, batch publication or R2C.

The architecture contract is [ADR-R2-003](adr/ADR-R2-003-owner-quick-publish.md). R2B.2C adds the
Owner-only intent/status/retry-verification endpoints, additive migration `20261028_0063`, narrow
worker orchestration and the two adjacent upload choices. R2B.2B Polish remains unchanged as its
accepted visual baseline. No factory/batch execution or Reviewer mutation was added.

### R2C.2 — Selective Owner Batch Publication

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2C.1 HEAD
`5b632955fbb8eb5dae9e9188511996fddb8c8dfd`; bounded implementation is complete with
repository/package `PASS` and is not deployed.

- Owner may select 1–20 Catalogue items, preview exact readiness and authorize one durable ordered
  batch using the fingerprints shown in that preview.
- Every model is revalidated and committed independently through ADR-R2-002; stale/blocked/failed
  members do not roll back valid siblings or bind to newer facts.
- Already-current media is `skipped` without another publication event; new/replacement success
  additionally requires real public projection and derivative verification.
- Browser reload is display-only recovery. A fenced worker receives only the batch UUID, preserves
  exact authorization/idempotency and resumes verification without blind republish.
- Reviewer may inspect protected preview/history/results read-only; only Owner can create a batch.
- Batch publication never approves media, selects candidates, writes suitability, publishes a
  draft record, runs the factory or extends Quick Publish authorization.

The normative contract is
[ADR-R2-004](adr/ADR-R2-004-durable-selective-batch-publication.md). Migration `20261028_0064` is
additive and local-test-only under OPS-01. No production data, real Catalogue media, R2D or R3 work
was authorized.

### R2D.1 — Duplicate Merge Safety & Owner-Friendly Review

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2C.2 HEAD
`f7a082b94bbda0fa6188bad033dadf9ed45fab8f`; bounded implementation is complete with
repository/package `PASS` and is not deployed.

- Merge preview must bind every current state that can change canonical rewiring or public image
  consequences, including selection, suitability, item/cohort publication, Quick Publish and batch
  membership.
- Execute must deterministically lock/rebuild and reject stale authorization with `409`; an active
  Quick Publish or unfinished active batch member blocks merge.
- Media may be administratively rewired, but selection/suitability/publication histories keep their
  original CatalogueItem identities and duplicate publication never transfers to the survivor.
- An unchanged valid survivor publication remains eligible. A moved candidate needs a new explicit
  selection, suitability and independent checkpoint.
- Reviewer may search/compare/preview; only Owner may provide a reason and execute. Protected image
  comparison cannot expose storage keys, originals, rights evidence or personal media.
- R2D.1 also closes bounded R2C.2 count/filter/evidence tails without changing ADR-R2-004.

The normative contract is
[ADR-R2-005](adr/ADR-R2-005-duplicate-merge-publication-safety.md). No schema migration was needed.
R2D.2 logos/provenance/activity integration, production merge/data access and R3 remain separately
gated.

### R2D.2A — Catalogue Administration Contracts & Release Build Hygiene

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2D.1 HEAD
`42f9cedd149f90a0b062ebf41ee04aadbdd261f3`; bounded implementation is complete with
repository/package `PASS` and is not deployed.

- The real optimized localized Angular build remains the required gate. Existing 4 kB warning and
  8 kB component-style error budgets are not raised, disabled or replaced by a development build.
- R2D.2A may improve merge consequence wording and add guarded synthetic real-browser acceptance,
  but ADR-R2-005 merge/publication/history/role semantics remain unchanged.
- Existing logo, provenance and media-review runtimes are discovery inputs only. R2D.2B, R2D.2C and
  R2D.2D are separate implementation packages requiring separate Owner authorization.
- Future logo replacement must keep the previous active logo until verified cutover and preserve
  rights/history; Timeline is a read-only projection over authoritative records; Owner-wide media
  audit extends the existing protected workspace and never includes private `CollectionItem` media.
- No new ADR is needed because R2D.2A changes no domain policy or architecture decision. The proposed
  implementation contract is
  [R2D.2 Catalogue Administration Contract](design/R2D2-catalogue-administration-contract.md).

No schema/public DTO/role change, production access, real merge/media/logo mutation, deployment,
R2D.2B/C/D implementation or R3 work was authorized.

### R2D.2B — Logos Administration UX & Reliability

**Decision:** `OWNER-AUTHORIZED` on 2026-10-28 from exact R2D.2A HEAD
`182d218ae20934ffe7141d2b0a2022b9ddf3f36d`; backend commit
`6195f9c0c8dcaa19af3d1ce38016982bafc16660`, Owner UI/E2E commit
`73e807ded3a08049fcb1427b6c0be6c801d58eba` and complete implementation/test source
`47d1c3f3d765f9eb1ca3a07511299faa60ad7884` have repository/package `PASS` and are not deployed.

- Logo targets remain exactly `manufacturer`, `series`, and `manufacturer_group` using existing
  `PUBLIC_MANUFACTURER_GROUPS` keys. The earlier “presentation groups” wording did not authorize a
  `CataloguePresentationGroup` target.
- Logo administration, including protected search, detail, history, evidence, operation status,
  upload, activation, verification retry and disable, is Owner-only. Catalogue Reviewer receives no
  logo-administration read permission.
- One exact command binds Owner, target, logo bytes/checksum, immutable rights request,
  idempotency key, and the expected active version. An explicitly supplied `null` means the Owner
  reviewed an empty target; it is not a missing precondition.
- Target-level serialization governs first activation, replacement, and disable. The old active
  logo remains public until the new bytes and derivatives exist and the compare-and-activate
  transaction commits. Exact stale commands do not mutate a newer version.
- Authoritative operation success is independent of a signed preview grant. Preview outage is a
  successful activation with temporarily unavailable preview, not a failed activation.
- Operation-specific original/display objects may be reconciled only when that operation did not
  commit them into referenced logo history. Quarantine remains owned by its `CatalogueLogo`; active
  and historical logo objects, vehicle media, and private personal media are never broad-cleaned.
- Public logo DTO semantics and localized text fallback remain unchanged. Additive migration
  `20261028_0065` stores durable operation evidence; no existing logo or history is rewritten.

No new ADR is required: this implements the already approved R2D.2 contract without changing logo
product policy, Catalogue-media publication, governance roles, or public visibility.

## Owner-approved programme operations

### OPS-01 — Renovation Production Freeze

**Decision:** `OWNER-APPROVED` on 2026-10-27.

Renovation R1–R7 and the subsequent agreed UX polish should be completed predominantly as local
work-branch packages before the next accumulated production candidate is proposed. Local isolated
tests, documentation, small ordinary commits, and pushes of working branches continue.

- No successful package triggers deployment or a full production release gate automatically.
- The next accumulated release candidate, its immutable SHA, its full gate, and deployment each
  require separate owner authorization.
- Registration remains invitation-only and broad public launch is deferred pending the required
  RKN procedure; this operational context does not weaken any security, privacy, backup, rollback,
  or release control.
- A confirmed critical security incident may justify a separately proposed and separately approved
  hotfix and gate. No package or operator may invoke that exception unilaterally.
- Production remains unchanged throughout the freeze unless one of those explicit approvals is
  recorded.

## ADR candidates

### ADR-R1-001 — Owner-Admin-Only Catalogue Governance

**State:** `ACCEPTED` on 2026-10-27 under PRD-01; media-role matrix amended in R2B.2A.

The ADR defines the complete Guest / Ordinary User / Catalogue Reviewer / Owner Admin matrix,
preserves historical workflows, and now makes global-media review mutation Owner-only while
retaining Reviewer read-only inspection. See
[ADR-R1-001](adr/ADR-R1-001-catalogue-governance.md).

### ADR-R2-001 — Catalogue Media Publication Boundary

**State:** `ACCEPTED` on 2026-10-27; layered foundation retained, mandatory complete-cohort unit
partially superseded by ADR-R2-002 in R2B.2A.

The Owner selected Option A, Layered Fail-Closed Publication. `CatalogueMedia.approved` is technical
approval; explicit selection, matching suitability and an Owner-authorized checkpoint remain
independent public gates. `/primary` remains legacy compatibility and is not
`/select`. Series, whole-manufacturer and presentation-group membership now follow the exact ADR
rules. Publish requires the Owner-reviewed readiness fingerprint and a coherent locked transaction;
public reads revalidate current item membership and the exact snapshot selection/decision/checksum.

Membership drift yields `update_required` without mass revocation: unchanged members may continue,
while new, changed and removed members fail closed. R2D.1 now implements the accepted merge clause
through ADR-R2-005: original-UUID histories are preserved, publication never transfers
automatically and affected moved media needs a new review/checkpoint.

For items with no per-item event, the historical rules remain. See
[ADR-R2-001](adr/ADR-R2-001-catalogue-media-publication-boundary.md).

### ADR-R2-002 — Independent Catalogue Item Media Publication

**State:** `ACCEPTED` and repository-implemented in R2B.2A on 2026-10-27; not deployed.

The latest per-item publish/revoke event has priority over historical cohort authorization. Exact
tokens bind current readiness plus the prior event, replacement staging preserves a still-valid old
candidate, invalid evidence fails closed, and repeated requests are idempotent. Cohort snapshots are
not migrated or deleted. The ADR also fixes the future R2C batch, R3 photo fallback and R7 factory
integration contracts. See
[ADR-R2-002](adr/ADR-R2-002-independent-item-media-publication.md).

### ADR-R2-003 — Owner Quick Publish Orchestration

**State:** `ACCEPTED` and implemented by bounded R2B.2C on 2026-10-28; not deployed.

One durable Owner intent may orchestrate the existing independent media steps after technical
processing, but only for the exact item/file/provenance and concurrency state the Owner authorized.
Each step remains independently evidenced and idempotent; stale or failed work stops without false
success. The contract retains Reviewer read-only, public DTO/privacy rules and safe replacement and
prohibits factory or batch execution. The implementation uses a durable intent plus append-only
step evidence, the existing fenced PostgreSQL job queue and a verification-only recovery action;
success is withheld until public projection and derivative storage agree. See
[ADR-R2-003](adr/ADR-R2-003-owner-quick-publish.md).

### ADR-R2-004 — Durable Selective Catalogue Publication

**State:** `ACCEPTED` and implemented by bounded R2C.2 on 2026-10-28; not deployed.

One exact Owner command freezes up to 20 ordered item publication fingerprints and delegates only
that batch UUID to the existing fenced worker. Each model uses independent transactions and the
ADR-R2-002 locks/readiness/checkpoint, records one honest terminal result and verifies the public
projection/derivative before success. Owner/key/payload replay is idempotent, changed payload is a
conflict, and committed verification resumes without duplicate publication. Reviewer remains
read-only and batch execution cannot approve/select/decide suitability or run the factory. See
[ADR-R2-004](adr/ADR-R2-004-durable-selective-batch-publication.md).

### ADR-R2-005 — Duplicate Merge Publication Safety

**State:** `ACCEPTED` and implemented by bounded R2D.1 on 2026-10-28; not deployed.

The exact preview hash covers the canonical graph plus media/derivatives, selection, suitability,
item/cohort publication, Quick Publish and batch state. Execute locks item UUIDs deterministically,
rebuilds the plan and fails stale/active-workflow conflicts without partial mutation. Publication
and decision events retain original item identities: moving media is not publication transfer, and
an unchanged valid survivor checkpoint remains eligible. Reviewer has read-only protected
comparison; Owner alone executes. See
[ADR-R2-005](adr/ADR-R2-005-duplicate-merge-publication-safety.md).

### ADR-R4-001 — Mistaken-entry correction versus archive-first deletion

**State:** `ACCEPTED`; implemented by bounded R4B and corrected through R4B.3 on 2026-10-30;
cumulative corrected implementation independently accepted at
`137776238ab4e5b88c3a98e57994c406ca7a5776`; production is unchanged/`NOT TESTED`.

The prior invariant allowed archive/delete only after a terminal lifecycle event. The Owner chose
the explicit narrow exception: keep `owned` plus the prior curated/duplicate role, enter
the existing exact 30-day deletion generation without archive or disposition, and reuse current
Recently Deleted, restore and purge. The terminal archive-first path remains unchanged.

In-place recovery preserves stored visibility/share/Exchange intent while every surface reapplies
its own eligibility, consent and revocation rules. Operational audit is sufficient; no new removal
ledger or collector timeline is introduced. A deleted Portable import receives new private IDs and
one fresh 30-day generation/job. Local deletion remains immediate and separately described; local
recovery is not part of R4B. See
[ADR-R4-001](adr/ADR-R4-001-recoverable-mistaken-entry-removal.md).

### ADR-R5-001 — Discoverability, followers, and incoming messages

**Decision:** `OWNER-APPROVED`. R5C accepts authenticated default-OFF discovery over public
handle/display name. The preference is independent of publication consent and exact public-profile
eligibility; every page rechecks account/profile/current-consent state and both block directions.
Search may be used by an eligible participant without a PublicProfile and grants no Follow,
message, Exchange or private-content permission.

R5C implemented Directory with migration `20261031_0070`; cumulative R5C is independently accepted
at `2a5798fbd7931cbd03caf281dc343a1297988de7`. On 2026-10-31 the Owner separately accepted for
R5D: private incoming follower management with an exact owner-private retained total and no public
graph/count; safe current identity or neutral **Private follower**; exact non-blocking removal;
symmetric suppression of social Follow effects without changing public Collection/Item ACLs; and
owner choice among `people_i_follow` (default, recipient → sender), `any_active_profile`, and
`nobody` for a new ordinary conversation. Existing conversations remain independent of initiation
preference. A live exact Exchange offer remains a separate contextual invitation and is rechecked
at Send with no ordinary fallback.

R5D implements that boundary locally at tested application
`85095873f947ce5891250c6510025c32f70f16d7` with migration `20261031_0071`; R5D.1 corrects the
bounded acceptance findings and corrected cumulative R5D is independently accepted at
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`. See
[ADR-R5-001](adr/ADR-R5-001-discovery-followers-incoming-messages.md).

### ADR-R5-002 — Unified Saved semantics

**Decision:** `OWNER-APPROVED`; detailed contract accepted for R5B. Original implementation at
`35eed81a077790e89a37fe9430fe845353814fae` received independent `NEEDS FIX`; R5B.1 corrected the
bounded findings and cumulative R5B was independently accepted at
`2e8949fce5e45f003cb917ba6951dd4861d085a8`. One user-facing Saved
destination aggregates existing public physical Item/Collection and Community Post relationships.
Wishlist remains separate acquisition intent.

Implemented boundary: preserve both stores/IDs/timestamps, add a bounded SQL aggregate read model with
typed identity and deterministic keyset order, retain surviving unavailable targets as neutral
removable entries, dispatch owner-only unsave to the source relationship, and preserve URL/return
state. Community OFF permits only neutral relationship listing/removal, never Post projection or a
new save. No Catalogue bookmark, target snapshot, generic save-table migration or destructive
rewrite is approved. See [ADR-R5-002](adr/ADR-R5-002-unified-saved.md).

R5B.1 does not change this product decision. It associates rows/count/cursor with exact applied
state, keeps bounded account-scoped Saved predecessors, reconciles confirmed removals idempotently
and uses one User-first SavedPost mutation lock order. Community OFF evidence remains integration
evidence; the corrected real browser ran with Community ON.

### ADR-R3-001 — Public personal photos, only if ever requested

**Decision needed only before exposing any personal item media publicly.** Current contracts keep
personal media private even when an item or collection has public metadata. A change would require
per-photo consent, safe derivatives and DTOs, revocation, export/erasure, cache/share-link, and
object-storage rules. PRD-04 does not itself authorize this change.

## Operational documentation reconciliation

Early sections of authoritative `DEPLOYMENT.md` and open questions still describe a pre-deployment
state, while later sections and the current release report document live production, object
storage, backup, and email decisions. The release report is newer current-state evidence, but it
does not outrank `DEPLOYMENT.md` under `AGENTS.md`. The contradiction should be stopped/reported and
reconciled in a dedicated documentation package without silently rewriting history.

## PROD-UAT-CORRECTIVE-20261110 decisions

- The historical 2026-11-10 production UAT keeps its `PARTIAL` verdict. A new local PASS never
  rewrites that evidence and production closure requires a new deployed regression.
- The first-item success status is persistent but belongs in normal document flow; only transient
  success feedback may use the shared sticky presentation.
- Opening the private-photo viewer requires current protected detail grants for every Ready image
  in that exact carousel. Grant refresh does not broaden Owner authorization or expose originals.
- Privacy Policy version `2026-11-10` records the verified Russia-based operator facts and current
  processing. Terms and dissemination-consent versions remain unchanged. `For You` is a concrete
  Article 3(2)(b) risk boundary for a person known to be in the EU and requires qualified review
  before enablement for that person.
- `catalogue-illustration-visual-standard-v2` is the forward visual authority. The source master is
  opaque 1536×1024 PNG; normal Catalogue processing emits public WebP derivatives. Numeric framing
  is advisory and a below-band result must be recorded as review rather than promoted to PASS.
- `smc-r7-order` is accepted as a narrow Owner-authenticated preparation entry point. It stops at
  an exact interactive handoff and grants no provider, Reviewer, worker or service identity Owner
  product authority. Manual upload remains an independent fallback.
- The current 11 moderate npm findings are development-tooling residuals accepted only for this
  corrective release, with mandatory review before the next release; zero Critical/High image
  findings and clean production dependency audits remain release gates.
- The authorized corrective deployment is committed at exact SHA
  `c48df0187584c30232726346e06b7e593c0af189` with exact immutable backend/worker/migrator and edge
  digests. The historical earlier production UAT remains `PARTIAL`; this is a later deployed
  correction and regression, not a rewrite of that verdict.
- Production was already at `20261108_0077`; strict preflight found zero pending migrations, so no
  migrator or DDL ran. The fresh verified backup/isolated restore is the recovery boundary for this
  cutover, while the prior 0061-to-0077 restore remains retained historical evidence.
- Cutover, bounded smoke, real Opera GX verification and the 1,227-second observation completed
  successfully. The protected deployment record is the authoritative production closeout record;
  post-deploy independent review remains a separate pending gate.

## PROD-UAT-CLOSEOUT-20261110 decisions

- The Saratov correction is scoped to the accepted 52-model registry. Exact bytes and ordinary
  Owner review checks supported seven review refreshes. Existing selection, suitability and
  publication govern public delivery, verified for all 52 gallery, detail and thumbnail images.
- The confirmed active Owner's exact-manifest purge removed 163 physical items, four photos and
  twelve derivatives. The account and default Collection were retained. The purge removed 16
  present objects totalling 6,950,480 bytes. Both HEAD and GET confirmed absence for all 30 exact
  keys. Repeating the same operation returned `already_applied`.
- Recovery from a retained pre-purge set requires the protected item replay under privacy
  quarantine. The off-host escrow matched the server receipt SHA-256
  `82978a54c3d947e266cbfd630b0e536f4d7d0f424351b2fd30409f480aed0155`.
- The single closed deployment used release `4b6cf318d088e3774e1f50ddd16c90629c51763a` and its
  verified immutable backend and edge digests at `20261108_0077`. Production smoke passed. The
  [closeout report](reports/2026-11-11-PROD-UAT-CLOSEOUT.md) records those digests, the completed
  16-sample observation and the protected `committed` result. Subsequent releases follow OPS-01.
