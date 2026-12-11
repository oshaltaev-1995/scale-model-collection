# Scale Model Collection — Security Baseline

## 1. Objective and Authority

This document is authoritative for MVP security controls. The detailed evidence and rejected alternatives are in `TECHNICAL_DECISIONS_RESEARCH.md`. Collection records, notes, seller/source data, money, images, exports, jobs, and account data are private by default.

## 2. Principles

- Enforce authorisation on the server for every private resource.
- Treat UUIDs, session presence, filenames, and storage URLs as identifiers, not authorisation.
- Fail closed and minimise privileges.
- Preserve security-relevant history and audit important operational actions.
- Treat uploads, imports, email callbacks, and provider data as untrusted.
- Do not weaken controls because the product is MVP.

## 3. Passwords and Authentication

- Minimum accepted password length: 15 characters.
- Maximum accepted password length: 128 characters.
- Do not require arbitrary uppercase/lowercase/number/symbol composition.
- Do not require periodic rotation without a security reason.
- Hash with Argon2id using the RFC 9106 memory-constrained profile as the baseline.
- Benchmark/tune on the measured production VPS before external launch; do not silently weaken hashing to solve capacity problems.
- Apply generic responses and rate limits to login, verification resend, reset request, and sensitive account operations.
- Revoke relevant sessions after password reset and other security-sensitive account changes according to the operation's threat model.

### 3.1 Private account self-service (local account-settings package)

The optional account name is private User data; changing it does not create or publish a
PublicProfile or alter legal-consent history. Email change requires the current password and
single-use proof delivered to the new inbox. Until verification, the current login email remains
authoritative; requests and uniqueness conflicts retain generic responses. Password changes
preserve the requesting session and revoke other sessions. Verified email changes and deletion
requests revoke every session; credential changes invalidate outstanding account tokens.

Login validates fresh credentials and status while holding the User row lock through session
creation. Reset issuance rechecks the requested email/status under that lock and refreshes the
recipient. Verification/reset redemption and account credential changes use User → purpose-token
lock order with a fresh token reread after waiting. Rejected optional authentication ends its
implicit transaction before an anonymous capability command begins. Capability POSTs still require
exact-origin JSON and valid anonymous or session-bound CSRF; GET email links never mutate state.

Self-service deletion disables access and preserves data during a 30-day recovery window. Only
the exact eligible pending generation can be recovered; old sessions remain revoked. Final erasure
uses the existing reviewed journaled operator workflow after the grace period. This package adds
no automatic final purge. Endpoint, export and delivery limits are in
[ACCOUNT_SETTINGS.md](development/ACCOUNT_SETTINGS.md); this implementation is local, not a
production activation record.

## 4. Server-Managed Sessions

Sessions use opaque high-entropy bearer tokens; PostgreSQL stores only a suitable token hash and server-side state.

The authentication cookie is:

```text
name:     __Host-<application-session-name>
Secure:   true
HttpOnly: true
SameSite: Lax
Path:     /
Domain:   absent
```

- Idle lifetime: 14 days.
- Absolute lifetime: 30 days from creation.
- Activity-based renewal updates idle expiry but never extends absolute expiry.
- Logout revokes the server record and expires the cookie.
- Disabled/deleted accounts and expired/revoked sessions are rejected on every request.
- Security-sensitive actions may revoke all or selected sessions.
- Cookie/session tokens are never logged or stored in browser local storage.

## 5. CSRF and Same-Origin Policy

MVP serves Angular and the API from the same origin. Unsafe methods (`POST`, `PUT`, `PATCH`, `DELETE`) require all of:

- a valid authenticated session where the endpoint requires one;
- a session-bound high-entropy CSRF token in a custom request header;
- exact allowed `Origin`, with a strict `Referer` fallback only where needed;
- appropriate content-type validation.

There are no state-changing `GET` endpoints. Missing/mismatched CSRF tokens or origin evidence fail closed. CORS is disabled or restricted to exact approved origins; wildcard credentialed CORS is forbidden. `SameSite=Lax` is defense in depth, not the sole CSRF control.

## 6. Tenant Isolation

- Every private query and mutation includes the authenticated owner/tenant constraint.
- Parent and child ownership are validated together; nested identifiers never bypass the parent boundary.
- Storage keys, job payloads, imports, exports, media grants, and admin support operations are owner-scoped.
- Repository/query abstractions should require owner context instead of relying on callers to remember it.

Phase 2 denormalizes `owner_user_id` onto collection-scoped personal-item records and uses composite foreign keys to require agreement with the owning collection. Phase 3 applies the same composite owner/item boundary to valuations, dispositions, and custom events; every history, archive, delete, restore, and timeline query also carries the authenticated owner predicate. P2.3b keeps that boundary on every packaging list/create/correction/void command and uses composite owner/item persistence, so packaging IDs remain identifiers rather than authorization. Phase 5 keeps Wishlist user scoped, validates every target collection against the current owner, requires a same-owner fulfilment link, and locks conversion so retries/tabs cannot create a second item. P2.3a retains that composite tenant check while using targeted `ON DELETE SET NULL` for only the item-ID column: final item purge cannot null or transfer Wishlist ownership, and the surviving fulfilled row cannot be converted again. Personal search always carries the owner predicate and excludes soft-deleted records. Default switching and lifecycle corrections lock their authoritative rows, and tenant tests cover direct and nested foreign identifiers.

Collection slugs are routing identifiers, not authorization. Private collection reads and mutations
remain owner-scoped by UUID/owner predicates. Archived collections remain private and owner-readable,
while all existing inbound ownership-data paths require an active owned target.

Phase 7 analytics resolve collection scope through the authenticated owner, reject ambiguous filters, and apply the owner boundary to every canonical aggregate query. Soft-deleted records are excluded. Foreign collection identifiers return the normal non-disclosing not-found response. Analytics responses, seller/source distributions, and monetary totals remain private application data and must not be emitted to logs or telemetry.
P2.12 keeps the same private endpoint and owner predicates for recent additions, personal brand/series
values, and completeness counts. Photo completeness uses an owner-qualified correlated existence
check for ready, non-deleted Media; it exposes only a count and never a storage key or grant.

- PostgreSQL row-level security may be evaluated later but is not a substitute for application checks or tests.

Required tests attempt cross-user list, read, create-under-foreign-parent, update, delete, archive, media grant, import, export, and job access. Responses must not leak whether a foreign private resource exists.

Platform P3.1 Catalogue reference data is global but its initial read API remains authenticated.
Catalogue DTOs expose no ownership aggregates or private Item data. Global mutation has no ordinary
collector endpoint and is confined to an internal transaction-composable service pending reviewed
ingestion/admin authorization. Link/unlink is an unsafe owner-scoped Item operation under the
existing session-bound CSRF and Origin policy; foreign Item IDs remain non-disclosing. Catalogue
deletion uses `ON DELETE SET NULL` so maintenance cannot cascade into private physical Items.

P3.2a Catalogue ingestion mutation is host/process-authorized through the internal CLI, not an
ordinary collector endpoint and not a fabricated admin role. Every review mutation requires an
operator reference for attribution, but that string is not authentication. A future HTTP admin
surface still requires its own approved administrator/MFA design. External source material remains
untrusted: adapters emit bounded factual JSON, sanitized stable errors, and no database UUIDs;
ordinary Catalogue DTOs expose neither raw payloads nor provenance. Snapshot/page bodies, paths,
credentials, and stack traces are excluded from audit and CLI failure output. Encrypted job payloads
carry only resource IDs, candidate hash, and operator reference.

P3.2b live fetch is not a configurable crawler. Every adapter requires HTTPS and an exact built-in
host/path allowlist; userinfo, non-default ports, query/fragment input, and redirect escape are
rejected. HTML/XHTML media type, page/manifest byte size, page count, redirect count, and timeouts
are bounded. Requests are sequential, anonymous, cookie-free, and retry-free; remote scripts and
media are never executed or fetched. Discovered pagination/detail links are revalidated, and unsafe
detail links fall back to the observed list page. Exact duplicate factual cards may be collapsed
with a warning, while conflicting identities fail closed. Competitor collection-management
catalogues are not ingestion authorities. Incomplete snapshots cannot enter bulk clean-create
approval and never support absence derivation.

P3.2c treats the curated Saratov workbook as private input. The adapter verifies its exact approved
SHA-256 but emits only allowlisted factory/catalogue facts from the versioned sanitized manifest.
Seller identities, acquisition/box amounts and dates, valuations, condition/restoration remarks,
personal notes, and local filesystem paths never enter SourceRecord raw payloads, Catalogue rows,
collector APIs, or audit metadata. The private workbook remains ignored and is not required at
runtime. Specialist references contribute bounded factual URLs/claims only; copied pages, forum
text, commercial descriptions, and media are not persisted. Conflict records cannot be approved as
creates, and the source is permanently incomplete, so it cannot imply deletion.

P3.3 suggestion reads resolve the physical Item with both Item ID and authenticated owner ID;
foreign IDs receive the normal non-disclosing not-found response. Link, unlink, and dismissal are
unsafe session-authenticated operations under the existing CSRF and exact-origin controls. The
database repeats ownership enforcement for dismissals through the composite Item/owner foreign key.
Suggestions expose only global Catalogue display facts, strength/ambiguity, and allowlisted reason
codes—never private Item evidence, global provenance payloads, or the internal ordering weight.
Dismissal audit records contain resource IDs but no personal matching fields.

P3.4 contribution creation is an unsafe Owner/Admin-only compatibility request protected by the
existing exact Origin and session-bound CSRF controls. Ordinary users and Catalogue Reviewers cannot
create new proposals. Ordinary users can read and withdraw only their own pending historical rows.
The review queue and rejection require the persisted `is_catalogue_reviewer` server capability;
approval into canonical data requires Owner/Admin. This is a narrow Catalogue capability, not
general RBAC or authorization based on frontend navigation.

Persisted proposal payloads are type-specific and revalidated before application. Correction keys
are allow-listed; arbitrary IDs, ownership/audit fields, historical-evidence structures, and unknown
JSON keys are rejected. A locked submission snapshot prevents stale overwrite, and locked status
plus the recorded result prevents retry duplication. Evidence URLs are untrusted bounded strings:
the server does not fetch, scrape, redirect to, or mirror them. Contribution approval audits only
identifiers; full evidence and proposed values remain in the contribution provenance row. Approval
never changes CollectionItem fields or links.

P3.5 candidate inspection and preview require the persisted Catalogue Reviewer capability or
Owner/Admin. Execute requires Owner/Admin plus the normal unsafe-request CSRF token and exact Origin;
typed payloads accept only the two Item IDs, reviewed SHA-256, bounded reason, and literal
confirmation. The server never trusts
frontend route visibility, candidate membership, or client-supplied affected counts. It locks and
reloads both records, independently rebuilds the complete plan, blocks identity conflicts,
self/cycle/obsolete destinations, active Quick Publish/unfinished batch work, and rejects stale
fingerprints before mutation. The fingerprint includes media/derivatives, exact selections,
suitability, per-item publication/revocation, cohort membership, Quick Publish and selective batch
state. Neither a changed plan nor a moved media row is accepted as publication authority.

The atomic operation changes only global Catalogue relationships and the nullable Catalogue FK on
affected personal Items. It does not load personal fields into merge/audit payloads and cannot alter
personal metadata or child aggregates. Normal Catalogue DTOs expose tombstone redirect state but not
reviewer identity, reason, plan summary, contribution evidence, or ingestion payloads. Repeat-safe
execution returns the existing decision and emits no second audit event.

Protected merge search/item/preview responses may include short-lived derivative grants for
Reviewer/Owner comparison, but never storage keys, originals, rights evidence, personal Item media,
actor/session material or private CollectionItem fields. Guest and Ordinary User cannot use those
privileged reads. Selection, suitability and publication histories retain their original item IDs;
only a new explicit survivor checkpoint can authorize moved media. Wishlist collision handling
preserves history and does not expose another user's rows.

P3.6 shared Catalogue media is a separate authorization and storage domain from private Item media.
Linking, importing, exporting, matching, or choosing a private primary never copies or publishes a
private photo. Submission is an unsafe Owner/Admin request protected by exact Origin and CSRF,
resolves only an active canonical CatalogueItem, applies the bounded active quota, and creates only
server-chosen `catalogue-media/...` keys. Clients cannot submit object keys, review status, checksum,
primary state, or reviewer identity.

Finalization requires an explicit allow-listed rights basis and basis-specific evidence. Evidence
URLs are bounded untrusted text and are never fetched. The worker validates actual decoded content,
size, pixels, dimensions, animation, and type before creating metadata-free derivatives. The raw
original is never a normal read. Short-lived signed derivative URLs are produced from trusted keys
and are neither persisted nor logged.

Normal users can read only their own historical submission rows and layered public projections.
The narrow Catalogue Reviewer capability is rechecked server-side for read-only queue, evidence,
readiness and history inspection. Every global-media mutation—upload/finalize, rejection,
illustration action, approval, hide/unhide, primary/active selection, suitability and publication/
revocation—requires Owner/Admin; incomplete, duplicate, unready, or stale-fingerprint submissions
fail closed. Approval records an explicit reason. Only approved media can carry legacy
primary, and a partial unique database index enforces one per Item. Public Catalogue DTOs omit storage keys,
original filename, submitter/reviewer identity,
internal evidence, and review notes. Technical approval alone never publishes bytes. Public media
also requires exact checkpoint selection/suitability, checksum, current rights/moderation state and
the requested derivative. New publication uses an Owner-only per-item event; legacy items may retain
a valid cohort snapshot. Per-item publish binds the latest event plus exact readiness in its request
fingerprint, locks/rechecks the item in one transaction, and returns conflict without a partial
event on any concurrent change. A latest per-item revoke or invalid event cannot fall back to a
cohort. Cohort compatibility publication retains its separate locked readiness contract. Audit
metadata contains
identifiers and bounded actions, not
image bytes, signed URLs, credentials, or private Collection fields.

Factory/background tooling, if authorized in R7, receives narrow operational capability and records
its source/rule/model/evidence; it is not an ordinary user account with Owner rights and cannot
autonomously publish. Manual and factory candidates pass the same rights and public checks.

R7 is included in the next accumulated release, but implementation must use a non-user,
deny-by-default operation identity bound to one exact job/resource/state/fingerprint. The service
and worker cannot call Owner endpoints, hold an Owner session/token, read private `Media` or
CollectionItem fields, or approve, reject with product effect, select, mark suitable, publish or
unpublish. External providers receive only a versioned sanitized packet and no application/storage
credential, personal data or private media. Live research/generation calls are forbidden in CI.
Candidate registration verifies the complete rights/packet/result/QA checksum chain and creates
only a normal non-public CatalogueMedia candidate plus its processing job. Every operation,
cancellation, retry, cleanup and compensation is auditable and exact-key scoped.

R7B implements only the typed identities, exact operation-family policy, immutable evidence graph,
FSM/idempotency/conflict fields and transition audit. Database and Python policy both deny unknown
non-user identities/operations. No R7B operation grants private `Media`/`CollectionItem` access or
an Owner product-effect transition, and no execution endpoint, raster/storage path, provider call
or candidate-processing enqueue exists at this boundary.

R7G recovery is internal/operator-only. Dry-run executes in a server-enforced read-only PostgreSQL
transaction and returns no reusable authority. Execution requires an append-only exact current-
Owner authorization, encrypted exact worker payload and current lease token. Every object target is
recorded durably with expected checksum/size/type, ownership and processor fingerprints; production
code performs no wildcard, prefix or bucket-list discovery. Changed/current objects are retained,
missing objects are idempotent, and a processor-version mismatch is not classified as corruption.
The worker/recovery identities cannot moderate, select, decide suitability, publish or unpublish.
Data-bearing downgrade is fail-closed and preserves evidence/objects for a forward fix.

Expiry, processing retries, hiding, withdrawal, and merge consolidation use deterministic per-row
keys and never content-address across private/Catalogue boundaries. A recoverable processing job is
not destroyed by expiry cleanup. Restrictive submitter/reviewer FKs conservatively retain rights
and moderation history; final account-deletion and later withdrawal policy requires legal/privacy
approval. Hiding and restoration remain non-destructive Owner/Admin actions.

P3.6B generated prototype candidates use an internal-only `generated` rights basis. Collector
request schemas cannot select it. Only PD, CC0, and attribution-complete CC BY references are
generation eligible; verified page/file URLs, licence data, retrieval time, and server-computed
checksums remain durable, while third-party reference bytes remain outside application storage.
Commons template markup/style leakage is removed from bounded creator/credit fields before
persistence. This preserves evidence without treating scraped markup as trusted presentation.

Ordinary public pages may additionally be recorded as `visual_verification_only` metadata to verify
vehicle facts. Their licence need not permit redistribution because their bytes are not retained,
published, or supplied to a generator. The operator contract accepts only credential-free public
HTTPS page URLs and bounded notes. A verification-only record can support factual text in a
research-grounded packet but can never become an image-conditioning input. The packet prompt is
constructed only from verified facts and contains no verification URL or third-party pixels;
missing facts/geometry or a variant conflict fails closed to human review.

Generated attempt objects use deterministic `catalogue-illustration/candidates/...` keys and enter
publication only by a second P3.6 quarantine copy followed by the existing decoder, MIME/size/pixel
limits, derivative worker, fingerprint, reviewer authorization, Origin/CSRF checks, and audit. No
provider credential is stored in the repository or browser. Normal CI does not call live source or
generation services. Private `Media` bytes and CollectionItem fields never enter planning,
generation packets, review bundles, or shared-media rows.

Generated-candidate moderation also locks and rechecks the selected QA-pass attempt, current
`needs_human_review` job, and at least one targeted Item plan. A retained candidate whose plans were
superseded cannot be approved through a stale queue response or a direct API request.

The retained historical assistant-campaign implementation previously accepted an active Catalogue
Reviewer for technical approval/rejection under `--apply`. R7B fences that mutation and replay path
to active Owner authority before any row lock or effect; Reviewer preview remains read-only.
Historical decisions and audit evidence remain immutable. A future R7F append-only Reviewer
recommendation surface still must not change CatalogueMedia moderation, selection, suitability or
publication. Direct negative tests continue to require Reviewer, service and worker denial for
every Owner-only transition.

P3.7 Catalogue fact provenance is authenticated, read-only to collectors, bounded to 200 assertions,
and projected from global Catalogue evidence only. It never joins or serializes CollectionItem,
seller, acquisition, valuation, private-note, private-media, contributor-identity, reviewer-identity,
credential, filesystem-path, or raw-ingestion-payload data. Displayable external links must be
credential-free public-network HTTP(S); local/private-network targets are suppressed, and the
service does not fetch, redirect to, scrape, or mirror links.

Assertions can be created only by reviewed ingestion, approved contribution, or the explicit
host-authorized deterministic backfill. A contribution that is pending, rejected, withdrawn, stale,
or self-reviewed cannot become canonical support. Evidence-only operations cannot mutate canonical
Catalogue fields. Value fingerprints prevent older evidence from being presented as support for a
later changed value, while merge preserves original targets and audit history.

## 7. Verification and Reset Tokens

- Email verification lifetime: 24 hours.
- Password reset lifetime: 1 hour.
- Account-token tables store only high-entropy, single-use, purpose-bound token hashes. Raw live
  secrets needed by the asynchronous email worker exist only inside authenticated encryption and
  are erased at terminal job completion/failure.
- Successful use marks the token used and invalidates it for all future requests.
- Resend/reset request behaviour is rate-limited.
- Issuing a new token invalidates older live tokens for the same user/purpose, or uses an equally unambiguous generation rule; implementation must choose and test one documented mechanism.
- Responses do not permit account enumeration.

## 8. Input, SQL, and API Safety

- Validate schema, type, length, enum, identifier, pagination, and sort fields server-side.
- Use parameterised SQL/ORM APIs; never interpolate untrusted values into SQL.
- Protect resource-intensive endpoints with request/body/time limits and rate limits.
- Return generic errors externally and correlated detail internally.
- Enforce security headers including HSTS in production, CSP appropriate to the Angular build, `X-Content-Type-Options: nosniff`, a restrictive referrer policy, and framing protection.
- Do not expose stack traces, SQL, paths, secrets, or provider responses to clients.

## 9. Image Upload Security

Desired accepted formats are JPEG, PNG, WebP, HEIC, and HEIF. HEIC/HEIF support is conditional on a maintained decoder and successful security/integration tests; otherwise reject clearly rather than use unsafe code.

Enforce:

- 20 MiB maximum input file;
- 50 megapixel maximum decoded image;
- 12,000 px maximum single dimension;
- 10 active photos per item;
- agreement among reverse proxy, API, and worker limits where relevant.

Pipeline:

1. Authorise the intended item and create a server-controlled upload intent/key.
2. Upload into a private quarantine namespace using a short-lived grant or controlled API path.
3. Validate actual bytes/signature and size; do not trust extension or client MIME.
4. Decode with resource/time limits and reject malformed/polyglot/decompression-bomb inputs.
5. Apply EXIF orientation to pixels, strip metadata from derivatives, and re-encode thumbnail/gallery/detail outputs.
6. Persist the retained original from the exact byte buffer that passed validation, not from a later copy of mutable quarantine state.
7. Mark media active only after successful processing; clean quarantine failures idempotently.

The accepted original remains private and retained until explicit deletion or a future approved retention policy. Derivatives never replace the only original. User-controlled filenames are metadata only, not storage paths.

Implemented Phase 4 defaults are a 300-second exact-key signed POST, 60-second authorised derivative GET, and 24-hour unfinished-upload expiry. JPEG/PNG/WebP and gated HEIC/HEIF are fully decoded; animated/multi-frame input is rejected. WebP derivatives are orientation-normalised and metadata stripped. Only ready media is trusted display content. Photo deletion and final item purge use durable idempotent object cleanup; item soft delete preserves originals/derivatives through recovery. Garage 2.3 validates this contract in local/CI and is not a production-provider decision.

Because a signed POST can remain reusable until its short expiry, the later upload-intent expiry job
removes the quarantine key even if media has already become ready, failed, or logically deleted.
That settled-state sweep never removes a ready original or derivative and does not change media
state.

R3B's additive personal display projection is available only after the existing authenticated
Collection/CollectionItem ownership check. Guest remains `401`; a foreign or missing owner
resource remains the same non-browsable `404`. The server selects only one ready private derivative
or an independently eligible public Catalogue derivative and returns a short-lived exact delivery
reference. DTO allowlists omit object keys, originals, rights evidence and operation payloads;
ShareLink and public Catalogue DTOs never receive personal Media. Canonical public showcase DTOs
can separately address selected, sanitized derivatives through the exact-context proxy (§17.3). A known selected
source with delivery failure remains explicitly unavailable and is not silently treated as absence
or replaced by a lower-priority image. The personal owner projection may return only the existing
allowlisted `public_attribution` when the exact Catalogue media explicitly requires it. It does not
return research/reference URLs, generation prompts or notes, rights basis/evidence, review workflow
or other administrative authoring provenance.

Catalogue Owner Quick Publish uses the same untrusted-file pipeline and limits. Its Owner-only
intent is persisted before upload and binds the exact media submission, rights declaration, item
facts/version and prior selection/publication state. The worker has no Owner credential and may act
only on that intent. Checksum/review, selection, suitability, publication and public derivative are
revalidated stepwise; changed facts terminate rather than silently refreshing authorization.
Protected status omits storage keys, private originals, rights evidence and job payloads. Guest,
Ordinary User and Catalogue Reviewer receive no create/read/retry access to the intent.

Selective Catalogue publication under ADR-R2-004 is a different Owner-only mutation. The command
contains 1–20 exact preview fingerprints and a UUID idempotency key; the server freezes the ordered
payload before a narrow worker runs. Reviewer may read sanitized protected results, while Ordinary
User and Guest cannot inspect them. Worker payload contains only the batch UUID. Every item
rechecks Owner authority, ADR-R2-002 readiness, selection/suitability, checksum/rights, derivative
and prior publication under existing locks. Public success requires real projector and object
verification. Responses omit request hashes, object keys, originals, rights evidence, actor/session
data and job payloads.

## 10. Private Object Storage

- Use a private S3-compatible bucket/container.
- Store opaque internal object keys in PostgreSQL; permanent public URLs are not canonical data.
- Issue short-lived signed upload/download grants only after owner authorisation.
- Restrict grant operation, key, content constraints, and duration.
- Keep quarantine, originals, derivatives, imports, and exports under distinct controlled prefixes or buckets.
- Apply least-privilege worker/API credentials and an explicit provider encryption/protection policy.
- Export downloads are private and expire independently of source content.

P7.7 selects Yandex Object Storage `ru-central1` as a future private target, not an activated
provider. Initial versioning is OFF: retained old versions would otherwise undermine permanent
deletion without an all-versions purge. Production HTTPS and narrow CORS are required; no real
S3 key is present. Provider durability does not replace P7.13 independent off-host backup.
See `PLATFORM_P7_7_PRODUCTION_OBJECT_STORAGE.md`.

## 11. Imports, Exports, and Jobs

- XLSX and CSV input use server-generated exact-key private quarantine uploads. XLSX ZIP/OOXML preflight rejects encryption, path traversal, macros, external links/relationships, dangerous XML declarations, unsupported compression, and excessive archive/resource expansion before the maintained parser reads cells.
- CSV accepts only UTF-8/UTF-8 BOM and strict comma, semicolon, or tab records. Auto delimiter selection is bounded and fails on ambiguity. The common 20 MiB, 10,000-record, 200-column, 250,000-cell, and 32,767-character limits apply before preview; formula-like CSV text is inert literal data.
- Formula cells are detected from worksheet XML, never executed, and never imported as facts. Embedded workbook media is reported and ignored. Parser/API/worker limits are the same configured policy.
- Preview is non-mutating and shows source values, normalized values, warnings, and blocking errors. Approval binds to the source digest, selected sheet/header, complete mapping, and normalized row snapshot; a mapping change invalidates it.
- Private Tags are imported only from an explicit Tags column. Preview may classify only the
  authenticated owner's definitions and freezes owner-safe IDs/normalized identities without
  mutation. Apply revalidates reviewed existing Tags, resolves planned normalized identities under
  the owner uniqueness constraint, and creates assignments in the atomic import transaction. Tag
  names remain absent from security audit metadata.
- The approved operation applies exactly once under an owner-scoped row lock and one transaction. Similar-looking rows always create separate physical items; no descriptive deduplication is attempted.
- Do not deduplicate physical items from similar descriptive fields.
- Export authorisation and manifest/photo selection are owner-scoped at execution and download. Portable `data.json`, the convenience workbook, and every original photo remain inside the same private granted archive. Internal storage keys are absent from both structured outputs and the public API, exports never contain derivatives in place of originals, and a missing or changed expected original fails the job before publication.
- Export text is written as literal strings with formula/URL auto-conversion disabled. Portable `data.json` preserves complete valid text while XLSX overflow is explicitly marked; no cell-writer truncation is accepted silently. The manifest hashes exact archived bytes for JSON, workbook, and photos. ZIPs remain private, use a fresh short read grant, and expire after 24 hours without deleting source records or photos.
- PostgreSQL jobs are at-least-once with `FOR UPDATE SKIP LOCKED`, renewable leases, an ownership/fencing token, bounded exponential-style backoff, explicit `dead` state, and idempotent handlers.
- Quick Publish adds append-only per-step evidence and stable intent/job keys above the coarse queue
  state. Restart resumes only proven-safe steps; duplicate submission does not duplicate selection,
  suitability or publication events. Verification retry checks the existing checkpoint and cannot
  republish blindly.
- Selective publication adds a stable Owner/key/request fingerprint and independent per-item
  execution records. A storage interruption leaves a committed checkpoint in verification state,
  allows unrelated members to continue and resumes without a duplicate publication event.
- A stale worker cannot acknowledge/fail work after losing its lease.
- Lease renewal also requires an unexpired current fence. Loss cancels the local coroutine where
  possible and its return value is discarded; deterministic external operations and database
  fencing still provide the at-least-once boundary.
- Worker process IDs are unique per start. Durable heartbeat rows contain only process identity,
  timestamps, and state—no payload, user data, endpoint, or credential.
- Operator queue commands are read-only and return aggregates or sanitised dead-job metadata; they
  never return encrypted payloads, lease tokens, provider responses, email addresses, or secrets.
- SIGTERM/SIGINT stops new claims and drains the active job within a bounded grace. Hard termination
  is visible as a stale heartbeat and recovery waits for the fenced lease to expire.
- Terminal parse, preview, or apply exhaustion synchronizes only the matching import stage and reviewed generation to a sanitized failed code. Terminal export-generation exhaustion likewise settles only the matching queued/running owner ExportJob and never overwrites READY. These transitions prevent endless polling without exposing storage/OS exception detail.
- Job errors are sanitised; payloads contain references rather than unnecessary secrets/private content.
- Import and export job foreign keys restrict collection deletion. Application-level conflict checks
  provide a stable response, while the database prevents races from erasing operation history.

Current item, acquisition, packaging, valuation, disposition, event, import/export, and timeline DTOs
are private-owner representations. Future public collection/profile APIs must define separate explicit
public projections; they must not reuse these DTOs or automatically serialize acquisition prices,
seller/source details, private notes, valuations, private events, or other ownership metadata.

Personal Tags have authenticated private endpoints separate from Item/public projections. Tag lists,
usage counts, CRUD, Item assignments, and filters are always owner-scoped. Composite database foreign
keys require Tag and CollectionItem owners to agree even for direct SQL, while UUID lookup failures
remain non-disclosing. Normal Tag create/rename/delete and assignment changes are not copied into the
security audit log, and Tag names are not placed in telemetry. Portable export is the only approved
bulk disclosure path and remains owner-authorised and private.

## 12. Transactional Email

The final 2026-10-11 production decision retired the unactivated Brevo and Postbox candidates.
Mailganer is behind the same application-owned adapter and uses its direct transactional HTTPS
API. Only the worker receives the API key. Production rejects retired providers, generic
SMTP/file, placeholder credentials and a non-canonical sender.
Application job/idempotency state remains authoritative.
Inline EN/RU HTML escapes user-controlled context; errors expose neither provider bodies nor
credentials. P7.8 remains open until live DNS, readiness and controlled delivery pass. See
`PLATFORM_P7_8_TRANSACTIONAL_EMAIL_PREPARATION.md` and
`RELEASE_CLOSURE_2_MAILGANER.md`.

Local development uses a loopback-only Mailpit SMTP catcher through a local-only adapter. Staging and production configuration rejects Mailpit/local SMTP and the file adapter. Raw verification/reset tokens remain confined to encrypted queued payloads and the intended local inbox message; they are not logged.

## 13. Secrets, Logging, and Audit

- Public liveness/readiness responses are fixed minimal JSON with `Cache-Control: no-store`; they
  disclose no database/schema revision, provider, endpoint, worker identity/count, exception,
  secret path, or build metadata. They accept no caller-supplied diagnostic target.
- Readiness uses only the runtime database credential and is read-only. Mailganer stays worker-only;
  strict runtime diagnostics report local configuration without pretending to prove remote domain
  verification. Provider UI/API evidence plus controlled live sends prove that separately. See
  `PLATFORM_P7_11_HEALTH_READINESS.md`.
- Structured application logs serialize only allowlisted fields. They use route templates rather
  than raw token-bearing paths, reduce worker identity to a random suffix, JSON-escape controls,
  omit provider bodies/payloads, and record only exception categories/types. Trusted raw IP remains
  confined to the bounded edge access log. Observability adds no Docker socket, admin credential,
  public diagnostic target, user tracking, or new secret; see
  `PLATFORM_P7_12_OBSERVABILITY_PREPARATION.md`.

- Deployed secrets come from owner-only host files through service-specific read-only Compose
  mounts and `SMC_*_FILE`; direct values are rejected in staging/production. Neither source control,
  image/build arguments, ordinary container environment nor frontend bundles carry their values.
- Runtime, migration and PostgreSQL-admin passwords are distinct. API/worker receive only the
  runtime DB credential; the Mailganer credential is worker-only; TLS is edge-only. See
  `PLATFORM_P7_9_PRODUCTION_SECRETS.md` for the actual inventory and rotation/compromise contract.
- Logs are structured and correlated but never contain passwords, session/CSRF/reset/verification tokens, signed URLs, object credentials, full sensitive payloads, or unnecessary notes/financial data.
- Wishlist maximum price and conversion acquisition data are private; conversion audits store identifiers/action only, never desired/actual prices, notes, seller, or source.
- Audit important account disable, session revocation, admin, correction, deletion/recovery, import intent/finalization/mapping/approval/application request/completion, export request/completion/download grant, and job-retry actions.
- Audit Catalogue batch request/completion/failure and candidate approve/reject/ignore/apply using
  identifiers, stable error codes, and operator reference only; source payloads are provenance rows,
  not audit metadata.
- Audit records identify actor, target, action, resource, time, and request/correlation ID without becoming a copy of private content.

## 14. Admin and Support Security

MVP has narrow operational capabilities, not a broad admin dashboard and not routine direct production-database editing. Minimum needs are:

- disable an account;
- revoke sessions;
- inspect failed/dead jobs with redacted detail;
- retry eligible jobs safely;
- perform explicitly documented recovery/support operations.

Admin accounts require MFA before external beta. Important actions require explicit authorisation, confirmation where destructive, and audit. Support impersonation is not included unless separately designed and approved.

## 15. Deletion and Retention

Provisionally:

- soft delete;
- 30-day recovery window;
- asynchronous idempotent purge.

Collection-item removal after a real ownership outcome is archive-first and limited to archived
terminal items. The sole owned-state exception is an explicit authenticated-owner
`mistaken_entry` correction for an unarchived curated or duplicate item; it creates no disposition
and grants no administrative privilege. Nothing is automatically selected for deletion. The
durable purge job carries owner, item, purpose and exact deletion-generation authority; execution
reauthorises/locks that generation, runs only after `purge_after`, and treats restore, replacement
or prior purge as an idempotent no-op. Restore preserves stored visibility/share/Exchange intent,
but public, capability-share and Exchange paths each reapply their own current eligibility,
consent and revocation rules. Purge includes canonical database records and storage objects under
the explicit ownership manifest. Backups expire under approved retention rather than being
rewritten immediately for individual deletion. Final legal policy is required before
public/commercial launch.

## 16. Database, Network, and Containers

- PostgreSQL is never publicly exposed in production.
- Only the reverse proxy exposes public HTTP(S); backend, worker, and database use private networks.
- Containers run without unnecessary privileges, use pinned/scanned dependencies, and avoid writable host mounts in production.
- Migrations run as a controlled deployment step, not concurrently from every app replica.
- Least-privilege database/object-storage credentials are used by role.
- Destructive integration fixtures require an explicit test environment and validated `*_test` database; real storage tests require a separately named test bucket. Automated workflows never target manual local-development persistence.

## 17. Backups and Recovery Security

- Daily encrypted PostgreSQL backups are stored off-server.
- Backup results are verified automatically and alerted on failure/staleness.
- Object-storage versioning/protection is enabled where supported.
- Restore is tested in isolation at least monthly.
- Internal MVP/private-beta targets: RPO ≤ 24 hours and RTO ≤ 8 hours.
- Restore tests verify data integrity, migration compatibility, access controls, and representative media references.
- Backup encryption keys and credentials are separated from the protected host where practical.

These are internal targets, not public SLA promises, and must be re-evaluated before larger commercial launch.

## 17.1 Public profile security (Platform P4.1)

- Public profile creation is explicit opt-in; migration and account creation create no profile.
- The unauthenticated DTO is an allowlist over `PublicProfile`, never a serialized `User` or owner
  aggregate. Email, user ID, verification/session state, locale, capabilities, Collections, Items,
  Wishlist, money and private Media are structurally absent.
- Missing, inactive, disabled-owner and deleted-owner profiles return the same non-disclosing 404.
- Owner mutations require the normal authenticated unsafe-request controls, lock the profile and
  compare `expected_updated_at`; other users have no profile-ID mutation route.
- Handles are bounded, normalized, globally unique, route-safe and protected by an explicit bounded
  reserved set. They are immutable and remain reserved during deactivation.
- Bio/location/interests/link labels are bounded plain text with control-character checks. Explicit
  links use the existing safe external URL policy and render with defensive `rel` attributes; no
  URL fetching, embedded HTML, script schemes or avatar hotlinking is introduced.
- Account disable/soft deletion suppresses the public profile. Private CollectionItem `Media` and
  Catalogue media cannot be used as a profile avatar; avatar remains deferred pending its own safe
  public-media aggregate.
- `directory_discoverable` is a separate owner-only default-false preference. The authenticated
  `/api/v1/collectors` projection requires Closed Alpha participant access and rechecks active
  account/profile state, exact current publication consent, opt-in and `UserBlock` in either
  direction on every page. Its DTO contains only handle, display name and canonical profile path;
  it exposes no owner UUID, email, profile details, private content, suppression reason or media.
  Strict query-bound cursors grant no authority, and empty input never enumerates the directory.
- `incoming_message_policy` is owner-only, absent from every public profile DTO and preserved when
  omitted from unrelated profile updates. It defaults to `people_i_follow` and grants no Directory,
  content or Exchange access.

## 17.2 Resource visibility security (Platform P4.2)

- `private` is the database and application default; migration backfills every existing personal
  resource without publishing it.
- `public` is stored eligibility, not authorization by itself. Effective eligibility also requires
  an active account, active PublicProfile, and non-archived/non-deleted resource.
- Owner mutations remain tenant-scoped, CSRF/origin protected, row-locked, stale-safe and audited.
  UUID knowledge grants no visibility read or mutation authority.
- Collection and Item state never inherits implicitly. A public Item cannot disclose a private
  parent Collection, and a public Collection cannot publish a private Item.
- Private originals, object keys and owner read grants remain owner-bound regardless of Item
  visibility. Explicit selection for the public showcase never changes Item visibility or makes an
  original public. Approved Catalogue media is a distinct shared source of truth.
- P4.2 creates no anonymous resource retrieval or enumeration endpoint. P4.3 must enforce the
  central policy server-side and use explicit public DTO allowlists.
- No follower/approved-audience option is stored until such an audience can be enforced.

## 17.3 Public Collection/Item projection security (Platform P4.3)

- Anonymous Collection and Item endpoints call the central P4.2 evaluator and return one neutral
  404 for nonexistent, private, profile/account-suppressed, archived, deleted, invalid or
  cross-owner resources.
- Responses are explicit allowlists, not owner DTOs. Email/user IDs, money, sellers, private notes,
  personal history, Tags/custom fields, operational metadata and hidden parent membership are not
  selected or serialized.
- Public Collection pagination filters/counts public active Items only; hidden inventory size cannot
  be inferred from a total.
- Item UUID and Collection slug are route identifiers, never authorization or secret links. No
  anonymous global enumeration/search endpoint exists.
- Personal `Media` and grant endpoints remain authenticated owner-only. The optional showcase is
  a dedicated allowlist: `catalogue_only` shows eligible shared Catalogue media or a placeholder.
  `selected_photos` additionally requires the currently public parent Collection, public Item,
  active verified profile consent and exact owner/item/collection selection for ready Media.
  ShareLink, feed, saved and Exchange projections retain their previous photo boundary.
- Only a processed, metadata-stripped WebP derivative can be served. The same-origin public
  endpoint rechecks all predicates for every request. It neither returns originals, source
  names, keys or signed URLs, nor trusts cookies or a UI preview marker. It uses `no-store`;
  there is no independent bearer URL TTL for these photos. Once revocation is committed, a new
  request fails; already fetched bytes and in-flight delivery are outside that guarantee.
- Public responses are viewer-invariant: an authenticated owner receives no extra fields on the
  public route. Unsafe visibility mutations remain CSRF/origin protected and stale-safe.
- P4.3 performs no arbitrary URL fetch and adds no caching that could outlive a visibility change.

## 17.4 Share-link capability security (Platform P4.4)

- A share token is a 256-bit random bearer capability in one neutral `/s/{token}` namespace. It
  contains no user/resource identifier; PostgreSQL and audits retain no plaintext token.
- SHA-256 lookup is appropriate because the input has cryptographic entropy. Digest and partial
  active-target unique indexes prevent scans and multiple simultaneous capabilities per target.
- Unknown, malformed, revoked, disabled-owner, archived and deleted targets use the same neutral 404. Account/resource state is evaluated on every read; visibility changes are independent.
- Owner management is tenant-scoped and unsafe create/revoke/regenerate calls keep existing
  session, origin/CSRF, lock, stale-state and audit controls. Audits never contain the raw URL.
- The anonymous response is a dedicated allowlist. It cannot invoke owner mutations, mint personal
  media grants, expose money/sellers/notes/history, enumerate other targets, or infer a private
  parent from a directly shared Item.
- Share pages use `noindex, nofollow, noarchive`; the application uses a `no-referrer` browser
  policy and embeds no arbitrary third-party resource. Production reverse-proxy/access-log token
  redaction remains an explicit deployment-hardening task because infrastructure can log paths.
- Raw credentials and digests are excluded from portable export. Loss of the creation-time URL is
  handled by regeneration, not plaintext storage or bespoke encryption.

## 17.5 Public-profile content security (Platform P4.5)

- Profile content requires the same active account and active PublicProfile identity gate as P4.3
  and evaluates Collection/Item effective visibility server-side.
- The content endpoint is an explicit bounded allowlist. Counts include public eligible rows only;
  private inventory size, ownership totals, money, sellers, notes and operational metadata are not
  selected or serialized.
- A public Item under a private Collection has no parent context. A public Collection never causes a
  private Item to appear or contribute to its count or hero.
- `ShareLink` is not joined or projected. An active bearer capability cannot make its private target
  discoverable through a profile, and no token, digest, hint or link count is exposed.
- Personal originals, object keys and read grants remain owner-only. Independent Item cards can
  use the selected showcase cover under the exact live rules in §17.3. Other profile image
  surfaces retain their existing Catalogue/absence contract.
- Responses are viewer-invariant for anonymous visitors, other authenticated users and the owner.
  P4.5 adds no enumeration endpoint beyond a known active handle and no cache that can outlive a
  visibility change.

## 17.6 Privacy-management security (Platform P4.6)

- `/api/v1/privacy/overview` is authenticated and owner-scoped; anonymous and cross-owner requests
  cannot enumerate exposure state.
- It lists stored-public Collections/Items and active ShareLinks only. It does not bulk-return the
  owner's private inventory, personal Media, email, financial/seller/note data or security state.
- Share summaries contain the already-approved recognition hint, target and lifecycle state, never
  the raw token or digest. Regenerated raw URLs are returned by P4.4 once and retained only in
  transient frontend memory.
- Make-private, revoke and regenerate reuse the existing CSRF/origin, tenant, row-lock,
  optimistic-concurrency and audit boundaries. No frontend status is authorization.
- Profile deactivation, visibility changes and ShareLink lifecycle remain independent and are
  explained rather than silently coupled. The overview adds no cache that can delay restriction.

## 17.7 Integrated Phase 4 privacy audit (Platform P4.7)

- Direct anonymous, foreign-user and bearer-token attempts confirm that frontend route visibility
  is never authorization; all private identifiers remain server-scoped.
- Public profile, content, Collection and Item responses plus ShareLink responses are distinct
  allowlists. Forbidden ownership, financial, seller, note, Tag/custom-field, audit and private
  Media data is structurally absent.
- Cross-tenant tests cover owner Collection/Item reads, visibility mutations, Wishlist preference,
  ShareLink state/create/revoke/regenerate, privacy overview and private Media grants.
- Account/profile/archive/delete gates are evaluated on every relevant read. Neutral public/share
  errors do not disclose private state; profile deactivation and visibility/link lifecycle remain
  independent as documented.
- Production dependency audit is clean. Development-only Angular toolchain advisories have no
  production dependency path and remain a reviewed-toolchain update, not a runtime exception.
- Generic runtime/reverse-proxy access logs may record bearer-token paths; the selected Platform
  Phase 7 deployment must redact or suppress `/s/...` and `/api/v1/shared/...` credentials.
- P4.7 closes with no Critical or High Phase 4 privacy/security finding. See
  `PLATFORM_P4_7_PRIVACY_SECURITY_AUDIT.md`.

## 17.8 Platform Phase 4 closure (Platform P4.8)

- All seven Phase 4 exit criteria pass without weakening the P4.7 controls or adding a new
  anonymous, owner-mutation, Media or social endpoint.
- Public identity, canonical public resources and bearer capability reads remain separate bounded
  allowlists; authentication identity and ownership DTOs remain private.
- Private-by-default visibility, lifecycle suppression, parent/child independence, ShareLink
  independence and owner tenant isolation remain server-enforced and regression-covered.
- Personal Media remains owner-only in every public/profile/share combination; approved
  CatalogueMedia is the only shared visual projection.
- Phase 4 closes with zero unresolved Critical and zero unresolved High privacy/security finding.
  Production access-log handling of bearer-token paths remains the explicit Platform Phase 7
  dependency recorded by P4.7. See `PLATFORM_P4_8_PROFILES_PRIVACY_CLOSURE.md`.

## 17.9 Follow relationship security (Platform P5.1)

- Follow mutation and list/state operations require an active authenticated session; unsafe
  operations retain same-origin Origin/Referer and session-bound CSRF enforcement.
- The server derives `follower_user_id` for outgoing operations and target owner for incoming
  operations from the session. Every list/removal query includes that owner predicate; no endpoint
  enumerates another user's graph. Public and foreign viewers receive neither identities nor
  counts.
- A new target must be an active PublicProfile owned by an active account. Self-follow is rejected,
  database uniqueness prevents duplicate edges, and temporary profile/account suppression is
  derived without rewriting stored intent.
- Active rows return only the existing safe PublicProfile summary. Incoming identity projection
  additionally rechecks current consent/account/profile state and symmetric block without requiring
  Directory opt-in. Unavailable rows expose only an owner-authorized opaque relationship ID and
  relationship time, with no handle, display name, email, User ID, former identity, block direction
  or lifecycle reason.
- Incoming pagination is bounded and deterministic; the exact private total counts all retained
  incoming rows, including neutral rows. Exact target-owner removal is retry-safe and cannot remove
  a later refollow because relationship UUID, owner and row lock must all still match.
- Follow/Unfollow/incoming removal and Block use one canonical User-pair lock order. Either block
  direction neutrally denies new Follow and suppresses effective legacy Feed/Community/Directory/
  contact use without deleting the edge or changing public Collection/Item authorization.
- Following is not authorization: it never changes visibility, creates a ShareLink, bypasses
  PublicProfile gating, unlocks private Collections/Items/Media, or establishes a follower audience.
- Follow/unfollow audits contain no private credentials and enqueue no Activity, Feed, notification
  or email job. The public profile/content/share DTOs expose no graph, relationship state or count.
- The Following page is authenticated and bounded; personalized state is never cached in the
  anonymous PublicProfile response.

## 17.10 Social Activity security (Platform P5.2)

- No client Activity-create endpoint exists. Actor identity comes only from the authenticated
  owner publication or approved-contribution transition and resolves to an active PublicProfile.
- Activity subject shapes and types are database constrained. The immutable snapshot has bounded
  scalar fields and structurally cannot hold owner DTOs, money, sellers, valuations, notes, Tags,
  custom characteristics, private Media, ShareLink credentials, email, reviewer or audit data.
- Publication emission shares the authoritative mutation transaction and uses a durable unique
  source key. Retries cannot create duplicate events or a partial publish-without-Activity result.
- `public -> private` retires prior subject Activity in the same transaction. A new publication
  creates a new epoch, and retired Activity can never silently resurface.
- Row existence is not authorization. The effective policy rechecks actor account/profile and
  Collection/Item visibility/archive/delete state or approved current Catalogue result on every
  query.
- Follow, ShareLink, profile creation, private edits, privacy reduction and lifecycle operations
  emit no social event. There is no public Activity/Feed API, fan-out, notification or email path.

## 17.11 Personalized Feed security (Platform P5.3)

- `/api/v1/feed` requires an active authenticated session and derives the viewer from it; no User ID
  or arbitrary actor list is accepted.
- Candidates are the intersection of P5.1 effective follows and P5.2 currently effective Activity.
  Inactive actors and retired/private/archived/deleted subjects are filtered server-side.
- Feed cards are a dedicated allowlist containing public actor identity, bounded safe snapshot,
  current public route and optional approved Catalogue projection. They contain no account,
  financial, seller, note, ShareLink, private-parent or personal-Media data.
- Activity existence and Follow never authorize a subject. Current subjects are reloaded before DTO
  construction and canonical public routes independently enforce P4 policy.
- The cursor is length-bounded and validates only a timezone-aware timestamp and UUID. Feed queries
  are owner-specific, bounded and never publicly cached or persisted as follower inboxes.
- Unfollow and privacy withdrawal affect the next query immediately. Retired publication epochs
  remain excluded after re-publication; ShareLink-only content has no Feed path.

## 17.12 Activity Like security (Platform P5.4)

- Like/Unlike requires an active authenticated session plus the existing origin/CSRF controls; the
  server derives User identity and accepts no client actor or arbitrary target type.
- Mutation intersects P5.1 effective follows with P5.2 effective Activity policy. Unknown,
  non-followed, retired, private, archived, deleted or actor-ineligible Activity receives one
  neutral unavailable response; self-reaction is independently denied.
- A database unique constraint and conflict-safe insert make Like repeat-safe; Unlike is repeat-safe
  while the target remains eligible. User and Activity permanent deletion cascade Like rows.
- Feed publishes only integer aggregate count and the current viewer's boolean state. No endpoint
  exposes liker IDs, handles, email, account state or another viewer's reaction state.
- Counts and viewer state are batch-aggregated for the already-authorized page. Reaction never
  affects Feed order, cursor, inclusion, authorization, canonical routes or private field/media
  projection.
- Unfollow and lifecycle/privacy suppression hide Activity and reaction state together without
  deleting the Like. A retired epoch cannot resurface, and its Likes never transfer to a new
  publication Activity.
- Like/Unlike creates no SocialActivity, ShareLink, visibility mutation, notification, email,
  audit-history UI, ranking input, public profile metric or gamification path.

## 17.13 Saved public-content security (Platform P5.5)

- Save/list/remove requires an active authenticated session and existing CSRF/origin protections;
  User identity comes only from the session and every relation removal/list query is owner-scoped.
- New saves resolve canonical handle/resource identity and reuse P4 effective-public policy.
  Guessed private IDs, inactive profiles/accounts, archived/deleted targets and ShareLink-only
  capabilities all receive the same neutral unavailable result.
- The relation stores no target snapshot or ShareLink credential. An unavailable list row projects
  no title, owner, image, parent or lifecycle/privacy reason and cannot authorize the target.
- Self-save is denied, uniqueness makes duplicate creation safe, removal is repeat-safe, and User or
  permanent target deletion cascades relationship cleanup.
- Public Collection/Item DTOs remain viewer-independent. There is no anonymous Saved endpoint,
  saver list, target count, public profile metric or arbitrary User lookup.
- Available cards reuse only P4 allowlisted fields and approved current CatalogueMedia. Financial,
  seller, note, Tag, private-parent, private-Media and ShareLink data remain absent.
- Save/unsave changes no Wishlist, Like, Follow, Activity, visibility or Feed ordering and emits no
  notification, email, job, ranking or recommendation signal.

## 17.14 Integrated Feed privacy enforcement (Platform P5.6)

- Social state is never an ACL. Feed is the intersection of effective follows and effective
  Activities; Like mutation reuses that same intersection; Saved creation independently requires
  current canonical P4 public eligibility.
- Each request and cursor continuation rechecks actor account/profile state plus subject
  visibility/archive/delete state. Like and Saved batch enrichment occurs only after Feed candidate
  authorization and cannot widen the result set.
- Public-to-private retirement is transactional with visibility reduction. Re-publication creates a
  distinct Activity, and old Likes remain isolated on the permanently retired epoch. A canonical
  Saved relation may become available again only if the target independently passes current policy.
- Unavailable Saved rows contain only the owner-authorized relationship ID, target kind and saved
  timestamp. Feed, Like and Saved DTOs contain no private Media, money, seller/source, notes, Tags,
  custom characteristics, ShareLink credentials, account identity or reactor/saver graph.
- Direct Activity/target/relationship identifiers, malformed cursors, non-followed actors and
  foreign Saved rows fail closed. Unsafe Follow, Like and Saved operations retain authenticated
  session, exact-origin and session-bound CSRF enforcement.
- Client Feed/Saved state is not durably persisted. A neutral unavailable Save response now triggers
  an authoritative Feed refetch so a stale card is removed immediately.
- P5.6 closes with zero unresolved Critical and zero unresolved High social privacy/security finding.
  See `PLATFORM_P5_6_FEED_PRIVACY_ENFORCEMENT.md`.

## 17.15 Platform Phase 5 closure (Platform P5.7)

- All six Phase 5 exit criteria pass without adding a public social graph, arbitrary-user Feed,
  client-created Activity, public liker/saver surface or new authorization mechanism.
- Follow, Activity, Feed membership, Like and Saved remain identifiers/preferences, never ACL
  evidence. Phase 4 effective visibility, canonical routes and private-Media authorization remain
  decisive on every current request.
- Session-derived ownership, effective actor/subject policy, transactional publication retirement,
  detail-free unavailable bookmarks, neutral direct-ID failures and existing CSRF/origin controls
  remain regression-covered.
- Phase 5 closes with zero unresolved Critical and zero unresolved High social/runtime security
  finding. Production bearer-path log redaction remains Platform Phase 7 hardening. See
  `PLATFORM_P5_7_SOCIAL_LAYER_CLOSURE.md`.

## 17.16 Public Item discussion security (Platform P6.1)

- Anonymous list and authenticated create resolve the target through the same canonical P4 public
  Item policy on every request. Private, ShareLink-only, archived, deleted or actor-ineligible Items
  return neutral public-not-found behavior and reveal no comment existence/count/author.
- Comment authorship is session User to active PublicProfile. No client author identifier is
  accepted and the public DTO contains only handle/display name, comment ID/body/time—not User ID,
  email, role, locale or account status.
- Bodies are normalized bounded plain text. Empty, over-2,000-character and unsafe control input is
  rejected; Angular interpolation renders HTML/URLs as inert text and attachments are unsupported.
- Author-only deletion is enforced server-side. Item ownership grants no deletion/moderation power,
  and unknown/foreign identifiers receive the same non-disclosing response.
- Inactive/disabled authors and unavailable targets are filtered live. P6.2 preserves visible
  foreign replies behind a detail-free root tombstone and changes permanent author cleanup to a
  nullable `ON DELETE SET NULL` identity reference; authorless replies stay hidden. Permanent Item
  deletion still cascades the complete discussion.
- Existing authenticated unsafe-request origin and CSRF controls apply to create/delete. Comment
  state never authorizes Item/Media/ShareLink access and exposes no private Item fields or Media.
- Reply creation and author editing/deletion use the same session-derived identity, body validator,
  live target policy and origin/CSRF boundary. Only roots accept replies; same-Item composite FK and
  service checks block cross-target/deep structures. Root/reply pagination, counts and previews
  include only currently renderable authors and never reveal tombstone identity/body/reason.
- Create/reply/edit/delete emits no SocialActivity, email or background job. P6.3 adds only a
  private durable Notification row for new foreign roots/replies; ordinary edit/delete remain
  silent. P6.5 adds bounded Mention metadata and permits only a genuinely first-time Mention added
  by edit to notify. Reporting, moderation and abuse systems remain later Phase 6 boundaries. See
  `PLATFORM_P6_1_COMMENTS_DISCUSSIONS.md` and `PLATFORM_P6_2_DISCUSSION_STRUCTURE.md`.

## 17.17 Private notification security (Platform P6.3)

- Recipient identity is session-derived `User` state. List, unread count and read mutations are
  authenticated and owner-scoped; foreign/unknown UUIDs fail neutrally. Unsafe mutations retain
  exact-origin and session-bound CSRF validation.
- Trusted root/reply creation emits through one service in the same database transaction. Actor
  equals recipient is suppressed and database idempotency prevents retry duplicates. Users cannot
  submit recipient/actor IDs or manufacture notifications.
- Projection re-evaluates source comment, actor profile/account and canonical P4 Item eligibility.
  Ineligible rows expose only notification ID/time/read state and do not contribute to the unread
  badge. Restoration does not duplicate the row or rewrite read state.
- Storage and DTOs contain no comment body, account/email identity, private Item fields, private
  Media, price, seller, valuation, notes, taxonomy, ShareLink data or arbitrary JSON snapshot.
  Normal navigation is only the canonical public Item route and must pass its own policy.
- Notification is never ACL evidence and creates no Media/ShareLink grant. No email, push, job,
  polling, WebSocket or local-storage authority exists. P6.4/P6.5 add narrowly constrained
  preferences/Mentions without widening that boundary. See `PLATFORM_P6_3_NOTIFICATIONS_DOMAIN.md`.

## 17.18 Notification preference security (Platform P6.4)

- Preference ownership is the authenticated session User; there is no User-ID path/payload,
  anonymous/public route or PublicProfile requirement. GET is owner-only and PUT retains exact
  origin plus session-bound CSRF enforcement.
- Only explicit current discussion notification types and strict booleans are accepted. P6.5 adds
  `mention_created` as the third real type; database type and User/type uniqueness constraints
  prevent a generic settings key space or duplicate rows.
- Emission checks preferences internally; comment/reply responses reveal no recipient setting and
  opt-out never changes discussion authorization or success. Self-suppression and enabled-event
  rollback/idempotency remain intact.
- Preferences are prospective only. Inbox/history/read/unread projection does not consult them,
  and re-enable never fabricates missed events. DTOs expose only current allowlisted booleans—no
  email, identity, source, counts or history.
- Updates create no Notification, SocialActivity, email or job. No delivery, mute, frequency or
  moderation preference exists. See `PLATFORM_P6_4_NOTIFICATION_PREFERENCES.md` and
  `PLATFORM_P6_5_MENTIONS.md`.

## 17.19 Discussion Mention security (Platform P6.5)

- Mention syntax reuses the canonical P4.1 handle grammar and safe token boundaries. At most ten
  distinct syntactic handles are accepted before resolution, so limit behavior cannot enumerate
  which profiles exist. Unknown, inactive, disabled or deleted targets remain plain text and return
  no diagnostic.
- One trusted parser/reconciliation service runs inside root/reply/edit transactions. Clients
  cannot submit target User/Profile IDs or manufacture Mention rows. Durable uniqueness plus
  first-time-only notification semantics prevent duplicate-token and remove/re-add spam.
- Mention targets are PublicProfiles; notification recipients are privately resolved Users. Self
  notifications are suppressed. Enabled base comment/reply notification takes precedence for the
  same recipient/source, while preference combinations remain effective and third-party Mention
  recipients stay independent.
- Public DTOs expose only currently active mentioned handles. Angular renders plain text plus
  approved router links through interpolation, never `innerHTML`; email-like strings, unknown
  handles and lifecycle-withdrawn identities remain inert text.
- Mention Notifications store no body/token/identity snapshot. Removed relations, deleted comments,
  unavailable Items and inactive actors project as the existing detail-free unavailable card.
  Recipient profile deactivation does not expose private identity or remove their account-owned
  inbox; permanent profile deletion nulls the relation target and exposes no stale handle.
- Mention is never authorization and creates no Follow, Activity, Feed, Saved, Media or ShareLink
  access. No directory/autocomplete, email/push job, reporting, moderation or blocking path was
  introduced. See `PLATFORM_P6_5_MENTIONS.md`.

## 17.20 Discussion reporting security (Platform P6.6)

- Report ownership is the authenticated session User; no PublicProfile, client reporter ID or
  arbitrary target context is accepted. POST retains exact-origin and session-bound CSRF controls.
- The service independently proves that the target is a currently visible active root/reply under
  the canonical P4 Item and P6 author lifecycle policy. Private, ShareLink-only, archived,
  deleted, lifecycle-hidden and tombstone UUIDs fail with neutral public-unavailable behavior.
  Self-reporting is rejected server-side; visible replies behind a tombstone remain reportable.
- Reason is a five-value database constraint. Details are normalized plain text bounded to 1,000
  characters, `other` requires context, and one partial unique reporter/Comment index makes
  duplicate/concurrent submission safe.
- The immutable report-time body snapshot is private moderation evidence. No Report field or state
  is added to public Comment/Profile/Item/Feed/Notification/Mention DTOs. Evidence excludes email,
  User IDs in any response, private Item fields, personal Media, ShareLink data and broad identity
  snapshots.
- Reporter, reported author, Comment and Item deletion nulls only the relevant reference; evidence
  survives without stale identity and never becomes ACL evidence for unavailable content. The
  owner-state endpoint returns only the session User's own reported IDs for at most 50 requested
  Comments and exposes no reason, details, other reporter, count or workflow state.
- Report creation does not hide/edit/delete content, punish an author, notify an author/Item owner,
  send email, enqueue work or change Follow, Activity, Feed, Like, Saved, Notification,
  NotificationPreference or Mention. P6.7–P6.9 own roles, queue/actions and broader abuse controls.
  See `PLATFORM_P6_6_REPORTING.md`.

## 17.21 Community moderation capability security (Platform P6.7)

- Community moderation is a private default-false User capability, not a PublicProfile field,
  public badge, Catalogue-reviewer implication, client role token or generic RBAC assignment.
- Authentication reloads the current User on every request. Effective authority requires both the
  stored capability and an active/non-deleted account, so disable/revocation takes effect on the
  next request while profile deactivation has no effect.
- The self endpoint returns only `can_moderate_community` for the session User. There is no
  arbitrary-User lookup, moderator list or self-service grant/revoke mutation.
- The reusable server dependency returns forbidden for authenticated ordinary Users and does not
  confer access by itself. Existing owner predicates, public policy and bearer-token boundaries
  remain authoritative for Comments, Items, Media, ShareLinks, Notifications and other private
  state.
- A moderator still cannot edit/delete another author's Comment or read P6.6 Report evidence. No
  queue, moderation action, sanction, Notification, email/job, Activity or Feed event exists in
  P6.7. P6.8 must explicitly authorize and safely project its own queue/actions.
- Trusted operator provisioning is outside public HTTP and must use controlled change records;
  P6.7 creates no fabricated application AuditEvent for an action the application cannot perform.
  See `PLATFORM_P6_7_MODERATION_ROLES.md`.

## 17.22 Moderation queue security (Platform P6.8)

- Queue, detail and resolve endpoints require the live P6.7 capability; anonymous, ordinary,
  disabled and revoked accounts fail before evidence access. Catalogue reviewer status, Item
  ownership, reporting and PublicProfile state do not imply authority. Unsafe resolution retains
  exact-origin and session-bound CSRF enforcement.
- Report evidence is private and bounded. Projection exposes no reporter User ID/email, moderator
  identity, account metadata, private Item fields, private Media, ShareLink credentials or broad
  target-owner state. Current context is returned only through the canonical public Item and active
  author policy; unavailable targets remain evidence-only.
- One database-unique, row-locked Resolution makes concurrent/repeated decisions terminal and
  deterministic. The outcome constraint permits only `no_action` and `content_removed`; note is
  normalized plain text bounded to 1,000 characters and is never copied into AuditEvent metadata.
- Content removal is atomic with Resolution and is an explicit moderation marker, not hard deletion.
  Roots preserve visible replies through a detail-free tombstone; replies disappear; edits/new
  replies/new reports fail; author deletion remains available. Existing Report evidence is never
  rewritten, and downstream Notification/Mention state becomes unavailable without exposing text.
- AuditEvent records acting moderator, Report resource, outcome and request context. It stores no
  reporter details, evidence body, moderator note or private target data. Permanent moderator
  erasure nulls the Resolution identity reference without erasing the decision/audit history.
- Resolution creates no author/reporter Notification, email, worker job, Activity, Feed event,
  warning, restriction, suspension or public moderation signal. P6.9 owns abuse controls and P6.10
  owns delivery integration. See `PLATFORM_P6_8_MODERATION_QUEUE.md`.

## 17.23 Community abuse-control security (Platform P6.9)

- Posting restrictions are private User state and can be imposed/revoked only through the live
  P6.7 moderator unsafe dependency. Target identity is derived from a P6.6 Report's reported
  PublicProfile; clients cannot submit a User/Profile target, and self-restriction is rejected.
- The affected User self endpoint returns only effective state and expiry. Public discussion,
  profile, Item, Feed and social DTOs contain no flag, reason, source Report, moderator or history.
  Moderation detail exposes only dates/identifier required for action; private reason is excluded
  from AuditEvent metadata.
- Restriction blocks root/reply creation and edits only. Read, author deletion and Report creation
  remain available; it grants no access and does not alter User/PublicProfile status, Item
  visibility, ShareLink, private Media, Follow, Activity, Feed, Like, Saved or Notification state.
- Same-account mutation limits are serialized by a User row lock and counted by minimal durable
  type/timestamp events in the same transaction. Failed actions roll back their event. Duplicate
  Reports are checked under the same lock and consume no slot; invalid/private targets fail
  eligibility before rate evaluation.
- Safe errors expose only restriction expiry or an approximate retry interval. CSRF/origin,
  authenticated session ownership, public-target eligibility and plain-text/XSS boundaries remain
  authoritative.
- There is no automatic sanction, block graph, permanent/full/shadow suspension, warning, trust
  score, IP/device fingerprint, spam classifier, notification, email or worker integration. See
  `PLATFORM_P6_9_ABUSE_CONTROLS.md`.

## 17.24 Notification email delivery security (Platform P6.10)

- Social email is a private default-off User channel. P6.4 type settings still decide whether a
  Notification exists; email cannot bypass that decision, create an inbox row or reveal recipient
  settings to the actor. Channel changes are prospective and create no backfill.
- Each eligible new Notification creates at most one delivery and encrypted PostgreSQL job in the
  same transaction. The payload contains only a delivery UUID—never email, Comment/Mention body,
  Item title, actor text, ShareLink or private ownership data.
- The worker re-evaluates active recipient account, verified current email, channel opt-in and the
  existing P6.3/P6.5 effective Notification projection immediately before sending. Private,
  archived, deleted or moderator-removed sources, deleted comments, removed mentions and inactive
  actors terminally suppress without retry or later resurrection. Recipient PublicProfile state
  and Notification read state are irrelevant.
- Provider-neutral EN/RU messages contain only escaped current public actor summary, public Item
  name and canonical configured application URL. No body/evidence/private Media/financial fields,
  ShareLink token, tracking pixel or user-controlled href is emitted.
- Transient provider failures retain existing retry/backoff; terminal sent/suppressed handlers are
  idempotent. No Redis/RabbitMQ, push/SMS/realtime transport, delivery-status UI or production
  provider/domain configuration was introduced. See
  `PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.

## 17.25 Platform Phase 6 closure (Platform P6.11)

- All eight Phase 6 exit criteria pass without adding a private-content bypass, public moderation
  signal, automatic sanction, new discussion target, new Notification type or Phase 7 deployment
  component.
- Public discussion and Report creation independently re-evaluate the canonical Phase 4 Item and
  author policy. Direct Comment/reply identifiers reveal no private discussion state.
- Notification, Report, moderation Resolution, restriction and delivery/job records are separate
  constrained domains. None is authorization for the underlying Item, Comment, Media or account.
- Community moderator capability grants only the explicit Report queue/actions. When a target is
  private or unavailable, the queue exposes immutable Report evidence rather than current private
  content or ownership fields.
- Moderation removal is atomic, explicit and auditable; rate limits and temporary restrictions are
  account-serialized and bounded without becoming bans or public reputation state.
- Optional email copies re-evaluate current eligibility and pass only minimal escaped public-safe
  context through the provider-neutral adapter. No body/evidence, private Media, ShareLink or
  moderator/restriction text enters delivery.
- Phase 6 closes with zero unresolved Critical and zero unresolved High runtime/security finding.
  Production provider/domain controls and the documented send-success/process-crash review remain
  Platform Phase 7 work. See
  `PLATFORM_P6_11_DISCUSSIONS_NOTIFICATIONS_MODERATION_CLOSURE.md`.

## 17.26 Initial production topology security boundary (Platform P7.1)

- The reverse proxy is the sole normal public ingress. Localized Angular assets are static and
  contain no server secrets; FastAPI, worker and PostgreSQL have no direct internet exposure.
- Same-origin Angular plus `/api` routing preserves the approved `__Host-` cookie, session-bound
  CSRF and exact Origin/Referer design. A Notification, Report, moderator capability or public
  route never becomes infrastructure authorization.
- PostgreSQL remains private to backend, worker, migrations and narrow trusted operations. There
  is no public database administration UI, Redis/RabbitMQ broker or new service credential plane.
- S3-compatible storage remains private and provider-neutral. Backend/worker use server
  credentials; browsers receive only approved short-lived scoped grants. Garage is local/CI only.
- Transactional email remains behind the worker-owned provider adapter. Mailpit and file/SMTP
  adapters are local/test only; no provider configuration or credential is selected by P7.1.
- `/s/{token}` and `/api/v1/shared/{token}` are sensitive bearer paths. P7.5/P7.12/P7.16 must
  suppress or redact token values in proxy/access/error/telemetry logs; signed URLs and query
  credentials also remain excluded.
- PostgreSQL backup and object-storage protection must leave the application-host failure domain.
  At least one uptime observer must also be external so total host loss is detectable.
- P7.1 recorded secret categories. P7.9 now provides environment/role separation, file-backed
  injection and a rotation contract; no real secret belongs in source control, Compose defaults or
  Angular output. Real provider activation remains deferred.

This is a trust-boundary decision, not the P7.16 hardening audit. Provider, firewall, proxy/TLS,
monitoring and backup controls remain unimplemented until their assigned Phase 7 packages. See
`PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md`.

## 17.27 Environment configuration security boundary (Platform P7.3)

- `SMC_ENVIRONMENT` accepts only `local`, `test`, `staging`, and `production`; misspellings and
  aliases fail rather than inheriting development behavior.
- FastAPI and the worker construct the same typed Settings and run the same safety policy before
  serving requests or claiming durable jobs.
- Staging/production reject repository test database names, loopback databases, local/test
  credentials, local Garage endpoints/region/buckets, Mailpit/File/SMTP adapters, HTTP/localhost
  public URLs, placeholder secrets, and debug mode. Staging and production resource identities are
  also mutually separated.
- Destructive tests still require both `SMC_ENVIRONMENT=test` and known test-scoped DB/bucket
  names; local reset and the capacity harness retain their additional exact confirmation guards.
- Deployed cookies use the approved Secure, HttpOnly, SameSite=Lax, Path `/`, host-only design and
  exact-origin CSRF. No wildcard credentialed CORS or trusted-forwarded-header shortcut was added.
- Angular uses relative `/api/v1`; production assets and versioned environment templates contain
  no database, S3, email, session, or CSRF secret.
- Validation errors and the offline configuration check identify unsafe categories without
  returning credential-bearing URLs or secret values.

This is not the P7.16 security-hardening audit and does not configure a domain, TLS proxy,
production provider, credential, secret manager, or infrastructure resource. See
`PLATFORM_P7_3_ENVIRONMENT_SEPARATION.md`.

## 17.28 Public-host security contract (Platform P7.4)

- `https://omaverstas.com` is the **intended**, not yet owned or served, canonical production
  origin. The existing `SMC_PUBLIC_APP_URL` will provide it only when later deployment is ready;
  local/test origins stay isolated and production templates remain non-runnable.
- Frontend and `/api/v1` share that origin. Exact-origin CSRF remains narrow; no wildcard CORS,
  wildcard subdomain trust or separate public API host is added. Redirect-only `www` is not a
  normal authenticated application origin.
- Session cookies remain host-only `__Host-`, Secure, HttpOnly and SameSite=Lax, with no broad
  `.omaverstas.com` Domain attribute. The worker and PostgreSQL have no public hostnames.
- Future transactional-email authentication may use `mail.omaverstas.com`; this does not grant
  application-origin trust or configure a provider. ShareLink bearer paths and signed URLs still
  require P7.5/P7.12/P7.16 access-log suppression/redaction.

No domain purchase, DNS record, TLS endpoint or public service was created by P7.4. See
`PLATFORM_P7_4_DOMAIN_DNS.md`.

## 17.29 Offline-verified edge security boundary (Platform P7.5)

- Nginx is the sole intended public ingress; unknown Host/SNI fails neutrally, HTTP and `www`
  canonicalize to HTTPS apex, and TLS is limited to 1.2/1.3. One-day HSTS is issued only on the
  canonical HTTPS host; live exposure waits for real certificate/domain verification.
- The edge overwrites client forwarding headers. Uvicorn's production launcher trusts exactly
  one configured private proxy peer, never `*` or a whole subnet. Backend request-line access logs
  are disabled; P6.9 account-based community limits are unchanged.
- Access logs omit all query strings and redact ShareLink/shared-API bearer paths. Edge error
  logging is intentionally critical-only until P7.12 can provide a token-safe richer pipeline.
  Cookies, Authorization/CSRF headers, bodies and signed URLs are not logged.
- API responses receive `no-store`, while only build-fingerprinted Angular assets are immutable.
  Static gzip does not compress dynamic authenticated API responses. Global no-referrer preserves
  the stronger ShareLink privacy policy; existing secure cookie/exact-origin CSRF remain in force.
- The offline test uses ephemeral self-signed keys outside Git and isolated containers. No live
  certificate, ACME state, production credential, DNS record or public deployment exists.

See `PLATFORM_P7_5_REVERSE_PROXY_TLS.md`. A tested Angular CSP and broader application audit
remain P7.16 work, not an implied P7.5 completion claim.

## 17.30 Private PostgreSQL security boundary (Platform P7.6)

The production-style database unit publishes no host port and accepts only SCRAM-authenticated
runtime/migration roles from the private database network. Local administration uses peer auth;
neither FastAPI nor the worker receives the `postgres` or schema-owner credential. Runtime has
only dedicated-DB CONNECT, schema USAGE, table CRUD and sequence use, not DDL, role creation or
superuser privileges. A distinct controlled migration runner owns schema changes. Secret files
are externally supplied, URLs are encoded without logging passwords, and database dumps are
private evidence containing user data—not public artifacts or same-host disaster recovery.

Offline checks reject wrong passwords, verify no trust rule or host publication, test privilege
denial and preserve data through migration, backup/restore and restart. INFRA-2B later verified the
real off-host encrypted recovery path; live database scheduling, operational alerts and external
exposure verification remain open. See `PLATFORM_P7_6_PRODUCTION_POSTGRESQL.md`.

## 17.31 Encrypted backup boundary (Platform P7.13A)

Database state and referenced retained media are packaged with a versioned checksum manifest and
encrypted client-side in a restic repository. The repository password, source read credential and
independent destination credential follow P7.9 host-file mounts and never enter Git, image layers,
arguments, manifests or logs. Anonymous destination list/read/write is denied. Restore requires a
separate empty database and bucket plus an exact target-bound confirmation; it refuses same-source
targets, wrong keys, corruption, unsupported schema/format and missing objects. Historical backups
are sensitive user data and can retain previously deleted bytes until the documented retention
window expires. INFRA-2B later verified real Cloud.ru off-host protection; independent password
escrow remains mandatory before production reliance. See
`PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`.

## 17.32 Migration/deployment security boundary (Platform P7.14)

Only a clean, locally resolved Git commit is a deploy candidate. The preflight derives revisions
from the single Alembic graph, rejects unknown/ahead/branched database state, requires verified
backup evidence, and blocks irreversible operations without explicit approval and restore plan.
One mode-0600 host lock excludes concurrent procedures. The sole migrator receives only the P7.9
migration password; API/worker retain runtime credentials. Operator records allowlist release,
revision, phase and safe result category and exclude secrets, private data and provider responses.
No shell `eval`, arbitrary migration path, automatic stamp/downgrade, or production activation was
introduced. See `PLATFORM_P7_14_MIGRATIONS_DEPLOY_SAFETY.md`.

## 17.33 Admin-recovery security boundary (Platform P7.15)

Operator recovery is available only as a trusted-host CLI using the P7.9 runtime database secret. There is
no `/admin`, arbitrary SQL/field mutation, password setter/reveal, token reveal, impersonation,
email replacement, broad role or payload replay. Exact targets, row locks, bounded operator/reason,
dry-run and `RECOVER:<uuid>:<action>` confirmation fail closed. Each mutation and allowlisted
`AuditEvent` commit atomically; outputs/logs omit tokens, payloads, lease tokens, provider errors and
private content. Running jobs—including expired leases—remain under P7.10 reclaim/fencing; only
dead eligible email intent is reconstructed into a new bounded job while preserving dead evidence.
The operator label is attribution, not authentication. Production named access plus strong second
factor remains mandatory before external alpha and is not claimed active. See
`PLATFORM_P7_15_ADMIN_RECOVERY.md`.

## 17.34 Focused pre-alpha hardening boundary (Platform P7.16)

The P7.16 threat and authorization review leaves no open Critical or High finding. Existing opaque
database sessions, exact-origin/double-submit CSRF, generic authentication responses, one-time
hashed reset/verification tokens, private object grants, explicit public projections, bounded
upload/import parsing, role-separated moderation, P7.9 secrets and exact proxy trust remain the
primary controls. New adversarial origin tests cover confusing suffix/query/userinfo/path forms.

The production edge now enforces a self-only CSP with the selected Yandex object endpoint as the
only external media/connect origin, no `unsafe-eval`, denied framing and denied unused browser
capabilities. Staging/production omit interactive API docs/schema while local/test retain them. The
backend runtime moves from Debian Bookworm to Trixie after current official advisory review. Full
npm development-tool advisories remain explicitly non-runtime maintenance items; the shipped npm
and Python dependency audits are clean. Exact immutable release images must still be rebuilt,
pinned and rescanned at deployment. See `PLATFORM_P7_16_SECURITY_HARDENING.md`.

## 17.35 Deployment and rollback security boundary (Platform P7.18A)

Production candidates require an exact clean Git SHA, digest-pinned backend/edge images, green
gates and the P7.16 exact-image scan. Host deployment records allowlist only release, schema,
backup reference, gate outcomes and timestamps; they are mode 0600 and reject secret-like fields.
Rollback never automatically restores the database, downgrades schema, reverts credentials or
selects a release with a known Critical/High finding. Restore remains a high-friction P7.13 coherent
DB/media operation, and provider/credential incidents retain their own non-destructive paths. The
offline rehearsal creates no live secret or public infrastructure. See
`PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md`.

When GitHub-hosted capacity is unavailable, the same green-gate contract may be produced by the
Selectel rootless release builder. It has no sudo, production group, rootful Docker socket,
production secret, network, volume or database access. Candidate Compose is rejected before
execution if it requests host networking, public binds, privileged mode, devices, added
capabilities or writable bind mounts. Only an exact current `origin/main` commit is eligible; image
publication, SBOM/provenance and zero Critical/High scanning remain mandatory. See
`SELECTEL_RELEASE_GATE.md`.

## 17.36 Pre-production messaging and exchange security boundary

I1 treats the public Offer UUID as a locator, never authority. A new context is accepted only when
X1 currently returns `public_eligible`, the Offer owner is the intended target and other immutable
Conversation participant, and normal M3 authorization passes. Reads re-authorize current display
set-wise through X1/X2 and collapse every failure to one detail-free unavailable state. Reports
copy only context kind/state; moderation removal clears canonical context, and the existing purge
clears report context evidence. See
[`PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md`](PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md).

Direct conversations and messages are participant-private resources: exact participant checks are
required on every list/read/send/read-state operation, and identifiers confer no access. Either
direction of a `UserBlock` fails conversation creation and send closed without erasing history.
Messages are immutable, have bounded required plaintext bodies and sender-scoped idempotency, and
use immutable participant/sender slots so a surviving participant can retain legitimate history
after account erasure without retaining a live identity link.

For a new ordinary conversation, the server applies the recipient's owner-private policy only after
resolving that no canonical conversation exists. `people_i_follow` requires the recipient's current
effective Follow of the sender; sender → recipient never substitutes. The profile action receives
only `existing`, `available`, viewer-prerequisite or neutral unavailable state, never the recipient's
policy or block direction. Send rechecks the policy and exact pair state under canonical locks in
the same transaction as first-message persistence; rejection rolls back conversation, Message and
abuse reservation. Existing conversation history remains readable and its sends retain live-profile
and symmetric-block checks without reapplying initiation preference. A live exact Exchange offer is
a separate contextual permission under every ordinary preference, but stale/withdrawn/foreign
context fails closed and cannot fall back to ordinary initiation.

Erasure deletes the User's offers and all involving block edges, prevents further messaging,
nullifies User/profile linkage, renders only `Deleted collector` / `Удалённый коллекционер`, and
cannot reveal handle, display name, email, or account metadata. Exchange context is re-authorized
from current public state and collapses to a detail-free unavailable marker. Historical backup
bytes expire through P7.13 retention and are not rewritten item by item.

A direct-message moderator sees only submitted minimal evidence: the exact reported body,
timestamps, minimum safe sender identity evidence, constrained reason, bounded reporter details,
and safe structured context kind/state if relevant. No whole-conversation browser, neighbouring
bodies by default, private Item data, email, or unrelated profile/account snapshot is authorized.
Unresolved evidence remains until resolution; 90 days after final resolution the body is purged,
identity evidence is purged or anonymized, and unnecessary reporter details are purged unless a
documented legal/safety hold applies. `AuditEvent` contains none of the body, reporter details,
moderator note, or full evidence.

M2 enforces Block/send serialization by locking the canonical User pair before querying either
directed edge. Report creation locks the source Message, derives recipient and sender slots from its
Conversation, and captures only the submitted Message plus approved public identity fields. Its
moderator list/detail service selects Report/Resolution evidence only and exposes no Conversation
reader. Resolution row-locks the Report, atomically tombstones the source Message when selected,
sets the exact 90-day deadline, and appends outcome-only audit. The bounded purge uses row locks,
skips unresolved and actively held Reports, and removes body, public identity snapshot, reporter
details, and moderator note. Messaging rate reservations serialize by authenticated User and store
only event type/time; no IP, device, body, target or reason enters the ledger. See
[`PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md`](PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md).

M3 applies the existing active session to every messaging read and mutation, plus existing
Origin/content-type/CSRF enforcement to every mutation. Conversation and Message identifiers are
never authorization: foreign and missing resources use the same non-browsable 404 contracts.
Initiation resolves only an active public handle; inactive/missing/self/blocked targets collapse to
`MESSAGING_UNAVAILABLE`, and existing sends use the same neutral result for either-direction block
or participant/profile/account ineligibility. History remains participant-readable without turning
GET into a read-state mutation. Participant DTOs omit User UUID, email, peer read state, private
profile fields, block direction, abuse counters and moderation evidence. Moderator queue responses
omit evidence; detail returns only M2's submitted snapshot and never a Conversation transcript.
Normal request logs and ordinary messaging operations record no body, preview, report evidence,
details or moderator note and create no new AuditEvent. See
[`PREPRODUCTION_M3_MESSAGING_API.md`](PREPRODUCTION_M3_MESSAGING_API.md).

Public offer projection requires every live eligibility predicate and never exposes personal
`Media`, private notes, acquisition/financial data, or private Collection facts. One
OFF-by-default typed capability gates the entire extension at backend and Angular boundaries;
OFF/ON smoke and a focused authorization/privacy/backup/restore/deploy delta are mandatory before
small-alpha enablement. Full controls are canonical in
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).

X1 derives offer ownership exclusively from the authenticated session plus the composite
`CollectionItem(id, owner_user_id)` identity; no client owner identifier exists. Foreign/missing
Items collapse to the same owner-resource 404, PUT never publishes or repairs prerequisites, and
the canonical policy deliberately ignores parent Collection privacy, Follow, ShareLink, UserBlock,
and messaging state. See
[`PREPRODUCTION_X1_EXCHANGE_DOMAIN.md`](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md).

X2 exposes only contextual public reads. Catalogue listings retain Catalogue authentication;
PublicProfile listings and public-Item offer reads are anonymous but require the same live public
identity and every X1 eligibility gate. Their allowlisted DTO contains only opaque Offer/time,
public handle/display name, minimal physical Item identity/condition, canonical Catalogue identity
and approved Catalogue primary image. All unavailable Item/Offer/profile/account causes collapse to
one neutral public 404 without owner reason codes. Eligible-only totals, current-state evaluation,
private-parent omission and the absence of personal Media prevent hidden inventory disclosure.
Offer UUID remains a reference, never authorization. See
[`PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md`](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md).

## 17.37 C1 erasure/export boundary

Permanent erasure is host-authorized and exact-target confirmed. Sessions are revoked before the
destructive phase; pending attributable job payloads are cleared; private Garage objects are
deleted; all database changes then occur under User/Conversation locks. The resulting audit record
contains bounded operator attribution, reason and counts but no account email/handle, message body,
report evidence, private object key or secret. Participant history remains readable only to the
surviving participant and exposes no erased identity.

Account Data Export remains authenticated, owner-scoped, private and expiring. It excludes other
collectors' private profile/account data, incoming block edges, moderator notes/identities, report
evidence snapshots, holds, abuse counters, private Item media and stale unavailable Exchange
details. Context is re-authorized set-wise at snapshot time. Cross-owner job/grant access retains
neutral 404 behavior. See
[`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`](PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md).

## 17.38 COMMUNITY-1 security boundary

Community mutations use the normal active session, exact Origin/content-type and session-bound CSRF
checks; target UUIDs are identifiers, not authorization. A user may link only an active Catalogue
reference or their own currently public active Collection/CollectionItem. Reads re-evaluate current
P4 identity/privacy set-wise and return one detail-free unavailable object instead of stale private
facts. Safe projections omit User IDs/email, private parent Collection membership, personal Item
media, notes, money, storage keys and provider URLs. Only approved Catalogue illustration media may
represent a linked physical Item.

Post images remain in the private bucket under server-selected keys. Signed upload grants are
bounded by key, time and size; the worker revalidates decoded content and serves only short-lived
derivative grants. Delete and erasure remove object keys without publishing the bucket. Public
erased-author Posts retain only the neutral author tombstone; follower-only Posts become
unavailable. The separate default-false Community capability fails closed at API, route and
navigation boundaries without deleting content. Create/edit limits reuse the existing serialized
abuse ledger. Post reports and moderator evidence remain deferred to COMMUNITY-2. See
[`COMMUNITY_NETWORK.md`](COMMUNITY_NETWORK.md).

## 17.39 COMMUNITY-4 recommendation privacy boundary

Interest profiles are private derived personal data. Their tables are never joined into public
profile/Post DTOs, normal logs do not serialize them, and the For You API returns only the existing
Post projection. Internal affinity, rank features, source labels and scores are absent from the
wire response and UI. Account Data Export 1.2 discloses the requester's source-attributed term
identity/evidence count for portability but omits internal strength and ranking scores; permanent
User erasure removes every user-interest row by cascade.

Global For You admits only currently eligible PUBLIC Posts. Current delete/moderation,
author/profile/account state, linked-object privacy, and blocks in either direction fail closed
before ranking and again during hydration. FOLLOWERS content stays in Following. The ranked cursor
is HMAC-authenticated, viewer-bound, versioned and bounded, so mutation cannot silently change its
viewer or delivered-ID history. `SMC_COMMUNITY_NETWORK_ENABLED=false` remains the fail-closed
production state. See
[`COMMUNITY_RECOMMENDATION_V1.md`](COMMUNITY_RECOMMENDATION_V1.md).

## 17.40 COMMUNITY-5 recommendation telemetry boundary

A For You API response does not create an impression. The client receives a short-lived signed
delivery claim bound to its authenticated viewer and acknowledges it only after the card remains at
least half visible for one continuous second. The backend rechecks signature, age, ranker version,
position, viewer and current PUBLIC eligibility; a uniqueness constraint makes replay idempotent.
Claims and rows contain no score or feature vector.

Impressions are private transient data retained for 90 days and purged in bounded worker batches.
Post hides, Not interested, and author recommendation suppressions are explicit reversible private
preferences; they do not become reports, blocks, moderation evidence, notifications, or public
quality labels. Account Data Export 1.3 exports exact preferences and only an aggregate retained
impression summary. User erasure cascades impressions and preferences. The API and UI expose no
InterestTerms, penalties, diversity/exploration decisions, or scores. See
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md).

## 17.41 COMMUNITY-7 automated review boundary

Community authorship uses typed validation, the existing per-user serialized quotas, and then a
bounded domain-neutral deterministic evaluator. It rejects only exact recent duplicates, explicit
executable schemes and excessive link floods; lower-confidence repetition/link/delete-loop signals
create a private moderator review record without hiding content or changing recommendation reach.
Legitimate Catalogue-linked series Posts bypass textual-similarity review, and comments compare
only within the same Post. The client receives no internal rule or score.

Automated reports carry no reporter identity and expose only target, source, bounded rule, copied
target body under existing 90-day evidence retention, and eventual explicit moderator outcome.
Automation cannot remove content, permanently ban, shadow-ban, or sanction an account. The
provider-neutral interface can only allow or request review; provider failure fails back to the
deterministic decision without logging content. Stored text remains escaped plain text, media keeps
the existing private decoded-image validation pipeline, and no external classifier was added. See
[`COMMUNITY_ACCEPTANCE.md`](COMMUNITY_ACCEPTANCE.md).

## 17.42 Closed Alpha access-control boundary

Production registration requires a live, unused invitation selected by a domain-separated HMAC of
the normalized email under an existing file-backed server secret. Invitation rows contain no
plaintext address; missing, consumed, revoked and duplicate-account attempts retain the same
generic response. Selection and consumption share the User-creation transaction and row lock.

Owner/Admin and participant flags default false for all existing and new accounts. No identifier,
email domain or registration order implies privilege. Protected social routes enforce active
participation at the backend; Community and Messaging/Exchange additionally require their existing
runtime gates. Owner/Admin delegation excludes Owner/Admin itself, forbids self-targeting, locks
both actor and target, and records allowlisted before/after state in `AuditEvent`. The only initial
Owner/Admin path is the existing exact-target, dry-run, deterministic-confirmation host procedure
and requires an active verified account. These capabilities never grant database, SSH, deployment,
storage or private cross-tenant access. See
[`CLOSED_ALPHA_ACCESS_CONTROL.md`](CLOSED_ALPHA_ACCESS_CONTROL.md).

The application administration API independently enforces active Owner/Admin authorization on all
reads and CSRF-protected mutations. It never returns password/token material or invitation email
digests. Delegated-role changes exclude self and all owner targets. Account disabling excludes self
and owners, revokes every live target session in the same transaction, and restoration requires a
verified email. Invitation emails are normalized and HMACed server-side; accepted invitations are
immutable. All successful changes append safe before/after metadata to `AuditEvent`. The host
recovery path refuses to revoke the last active non-deleted Owner/Admin.

## 17.43 Catalogue logo administration security boundary (Renovation R2D.2B)

All logo-administration search, detail, bounded history, evidence, operation status, upload,
activation, verification retry and disable endpoints require Owner Admin and normal app-managed
session/CSRF enforcement. Catalogue Reviewer has no read exception on this surface: Reviewer and
Ordinary receive `403`, Guest receives `401`. The existing public projection remains narrow and may
return only the active display derivative and allowed public attribution; private originals, object
keys, legal notes, rights-holder evidence, operation payloads and actor/session material remain
protected.

The server trims required and conditional rights evidence before minimum/maximum validation;
whitespace cannot satisfy author, rightsholder, attribution, usage-context or legal-note rules. It
does not infer a rights basis or official status. Exact content checksum, target, expected active
version and owner-scoped idempotency prevent a retry from authorizing changed bytes/state. A
target-level advisory lock gives deterministic stale rejection even for two first activations;
the unique active-target index remains defense in depth. Exact disable cannot affect a later
replacement.

Operation status is authoritative without generating a signed grant. Storage reconciliation uses
persisted operation-owned keys only and refuses referenced objects; it never scans by filename or
crosses into vehicle/private media. The isolated R2D.2B acceptance fixture uses only synthetic
actors/targets and exact test keys, verifies public non-disclosure, then separately verifies database
and object cleanup.

## 18. Release Gates

Before invite-only private beta:

- tenant-isolation suite passes;
- session/CSRF/password/token controls pass;
- upload pipeline and limits pass adversarial tests;
- admin MFA and narrow operations are ready;
- daily backup verification and at least one isolated restore test have succeeded;
- dead-job inspection/retry and incident runbooks exist;
- secrets, logging, dependency, and exposure reviews pass.

Registration admission has a separate production-default-true `SMC_REGISTRATION_INVITE_ONLY`
switch. Opening it keeps email verification, duplicate-response and rate-limit protections,
private Collection defaults, independent social flags and the protected social participant
and current-legal-document checks. Closing it affects new admissions and preserves existing
accounts. New users acquire no Owner, Reviewer or Moderator authority through registration.

Before enabling the messaging/exchange capability in a small Closed Alpha:

- the feature remains verified absent and fail-closed while OFF;
- cross-user, participant, block, erasure, report-evidence, retention, and offer-visibility tests
  pass while ON;
- the changed release passes the bounded P7 security, backup/restore, deployment, smoke, and
  runbook delta review.

Before public/commercial launch:

- qualified legal/privacy review is complete;
- final providers, geography, domain, sending domain, and production topology are approved;
- public threat/capacity/recovery review passes;
- recovery targets and any external promises are re-approved.

## 19. Remaining Security Decisions

Only physical placement/capacity, provider/geography choices, concrete production controls and
final public-launch legal/privacy policy remain open. The P7.1 logical topology and approved
controls above are not optional implementation suggestions.

## 20. C2 activation and recovery delta

Interactive Messaging and Exchange are protected by one OFF-by-default typed runtime gate. OFF
returns neutral 404 from user routes and removes frontend entry points, but never disables
moderation resolution, evidence purge, Account Data Export, erasure, backup/restore or admin
recovery. The anonymous capability response contains one boolean and no environment detail.

Angular 22.2.1 resolves the prior Router advisory; current Python and npm dependency audits are
clean. RELEASE-CLOSURE-1 replaced the blocked Debian backend runtime with the exact published
linux/amd64 Alpine artifact and scanned that artifact at 0 Critical / 0 High without ignoring base
findings. The unchanged exact edge artifact is also 0 Critical / 0 High. Immutable identities and
the prior gcc-14/zlib disposition are recorded in
[`RELEASE_SECURITY_GATES.md`](RELEASE_SECURITY_GATES.md).

The independent minimal UUID/timestamp/operation erasure journal and fail-closed privacy quarantine
are implemented. Permanent erasure is journal-first; restored state cannot serve normal traffic or
run workers until signed immutable mandates and expired exports have been reconciled and the
separate release check succeeds. Provider architecture, retention and operator recovery are in
[`ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md`](ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md). Live provider
drill evidence passed on 2026-10-10 using synthetic identities only: immutable retention, writer
delete denial, anonymous denial, restore quarantine, authoritative replay and explicit release were
all verified.

## 21. INFRA-1 host bootstrap boundary

The production host contract installs Docker only from its official Ubuntu stable APT repository,
keeps administration behind sudo rather than the root-equivalent `docker` group, exposes no Docker
TCP socket, preserves Docker iptables integration, and bounds default/per-service JSON logs. The
bootstrap refuses conflicting packages, existing containers and an unreviewed daemon configuration
instead of removing or overwriting them.

Only the explicitly profiled edge may eventually publish 80/443; PostgreSQL, API, worker,
migration and verification helpers have no host ports. INFRA-1 does not start edge or weaken the
existing SSH/UFW policy. Operator execution and full-reboot survival passed without changing sudo,
adding a Docker-group member or starting the public edge. See
`INFRA1_PRODUCTION_HOST_BOOTSTRAP.md`.

## 22. INFRA-2 object-storage security boundary

Production S3 credentials are accepted only through a non-echoing root/TTY helper and stored in
root:root 0600 files under the existing root:root 0700 secret directory. The installer refuses
replacement; credentials never belong in argv, tracked environment files, Compose renderings,
migration output or chat. Separate temporary source credentials are migration-only.

Migration evidence is root-only because object keys may identify users. Data moves from a
loopback-only Garage endpoint through an SSH reverse tunnel to verified HTTPS; no public source
listener or new firewall port is allowed. The tool does not trust ETag: it hashes actual source and
target bytes, refuses mismatched target objects, uses create-only writes and independently compares
complete manifests. Live acceptance requires anonymous denial, KMS evidence, signed POST/GET and
SDK read/write/copy/delete proof. Garage remains unchanged for rollback.

Live acceptance passed for the private KMS-backed target and exact 5,978-object corpus. Independent
target hashing found no missing, extra or mismatched key; the temporary loopback Garage tunnel was
removed afterward. Detailed manifests remain root-only on the VPS and are not source-controlled.

The primary Yandex bucket is not a backup. Independent client-side-encrypted restic storage outside
both the VPS and primary Yandex account, plus the independent erasure journal, remain hard external
gates. INFRA-2 does not waive the separate backend/worker image High-CVE gate. See
`INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md`.

## 23. INFRA-2B independent backup security boundary

The independent destination is a private Cloud.ru Evolution Object Storage bucket, separate from
both the Selectel VPS and primary Yandex media account. Tenant ID, Key ID, Key Secret, assembled
access identifier and restic password are accepted only through a root/TTY non-echoing installer.
They remain root-owned mode-0600 files under the root:root 0700 secret directory and never belong in
argv, Git, Compose output, evidence or chat. The nonsecret endpoint is `https://s3.cloud.ru` and the
region is `ru-central-1`.

The real restore drill imports the already verified P7.13 checkpoint through restic, so Cloud.ru
stores data encrypted with an independent repository key. Recovery uses only Cloud.ru plus fresh
internal-only PostgreSQL/Garage targets; it must not contact Yandex or the original Garage/DB.
Wrong-key rejection, exact manifest reconciliation and `restic check --read-data` are mandatory.
Corruption testing uses and deletes a unique disposable repository prefix rather than damaging the
canonical repository. Messaging/Exchange, email, jobs and public traffic remain OFF throughout.

The 2026-10-09 real drill verified private Cloud.ru round-trip/delete, encrypted import, wrong-key
rejection, `restic check --read-data`, exact restoration of 4,556 objects / 2,128,470,643 bytes,
schema 0041→0046 migration, isolated backend/worker smoke, retention dry-run and temporary
corruption detection/cleanup without Yandex, Garage or an original PostgreSQL dependency. Root-only
evidence remains on the VPS; no application service or public listener was left running.

Backup activation does not satisfy the separate post-erasure journal requirement and does not waive
the backend/worker image High-CVE gate. See
`INFRA2_INDEPENDENT_OFFHOST_BACKUP.md`.
