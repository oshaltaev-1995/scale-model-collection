# Technical Decisions Research

## 1. Status and Scope

Status: **research recommendations, not approved product policy**

Research date: **2026-08-19**

This document narrows the infrastructure and security questions in
[`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md) using current primary documentation and
OWASP guidance. It does not close an open question or override the document
authority defined in [`AGENTS.md`](../AGENTS.md). The owner must explicitly approve
the choices identified below before their implementation gates.

The recommendations retain the approved MVP shape:

- same-origin Angular and FastAPI modular monolith;
- PostgreSQL, including the initial durable queue;
- one separate worker process/container;
- private S3-compatible media storage;
- Brevo behind an application-owned email boundary;
- a single VPS deployment with off-server backups.

No evidence found in this pass justifies Redis, RabbitMQ, Kubernetes,
microservices or another distributed runtime dependency for MVP.

## 2. Decision Summary

| Topic | Recommended MVP baseline | Approval status |
|---|---|---|
| Sessions | Opaque, database-backed server session in a `__Host-` Secure HttpOnly cookie; 14-day idle and 30-day absolute default | Mechanics are technical; lifetime remains OQ-11 owner approval |
| CSRF | Session-bound synchronizer token mirrored in a readable secure cookie, Angular custom header, exact Origin/Referer validation | OQ-11 owner approval |
| Passwords and tokens | Argon2id benchmarked from the RFC 9106 memory-constrained profile; 15–128 characters; 24-hour verification and 1-hour reset tokens | User-facing policy and lifetimes remain OQ-11A owner approval |
| Images | Still JPEG, PNG, WebP, HEIC and HEIF; 20 MiB, 50 MP, 12,000 px maximum; quarantined decode and metadata-free WebP derivatives | Formats, limits and original retention remain OQ-12 owner approval |
| Jobs | PostgreSQL `FOR UPDATE SKIP LOCKED`, fenced renewable leases, at-least-once delivery, bounded retry and handler idempotency | Technical baseline; no new infrastructure approval needed |
| Private media | Quarantine upload through a short-lived signed grant; private immutable objects; short-lived authorized download grants | Provider/geography and retention remain OQ-15/OQ-14 owner approval |
| Email | Worker-owned provider port and Brevo adapter; stable idempotency key; authenticated domain; secured event webhooks | Provider, domain, sender identity and wording remain OQ-15 owner approval |
| Backup/restore | Daily custom-format logical dump into an encrypted off-server repository, object versioning, monthly isolated restore | RPO/RTO and retention promise remain owner approval |
| Admin/security | No broad admin panel; narrow audited operations, MFA-protected operator access, no direct DB editing | Operational surface remains OQ-13 owner approval |

The 14-day idle/30-day absolute session recommendation is intentionally shorter
than the 30-day idle/90-day absolute starting point in OQ-11. Current NIST guidance
recommends no more than a 30-day overall reauthentication period for AAL1, while
OWASP calls for both idle and absolute server-side expiry. This is new research
input, not a silent resolution of OQ-11.

## 3. Session Architecture and Lifetime

### Requirements

- Keep credentials out of browser `localStorage` and preserve the documented
  app-managed, server-managed session architecture.
- Support logout, logout-all, password-reset revocation, account disablement and
  independent expiry on every request.
- Prevent a database-only disclosure from immediately yielding usable sessions.
- Keep Angular and FastAPI same-origin in production; do not add credentialed
  cross-origin CORS for the initial deployment.
- Enforce timeouts server-side. Client expiry is user-interface behavior, not the
  security boundary.

OWASP requires idle and absolute timeouts and recommends renewal where the threat
model warrants it. It also recommends Secure, HttpOnly and restrictive SameSite
cookies. Current NIST guidance recommends a host-prefixed cookie, minimal scope,
opaque contents and a 30-day maximum overall AAL1 session lifetime. See the
[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
and [NIST SP 800-63B session guidance](https://pages.nist.gov/800-63-4/sp800-63b.html#sec7).

### Recommended MVP solution

- Store one row per session in PostgreSQL. Include the user, token digest,
  creation time, last-used time, idle expiry, absolute expiry, revocation time and
  limited device context for user-facing session management.
- Generate an opaque 32-byte CSPRNG token. Put only the raw token in the cookie;
  store its SHA-256 digest in PostgreSQL. A uniformly random 256-bit token does
  not need a slow password hash.
- Name the production cookie `__Host-session` and set `Secure`, `HttpOnly`,
  `SameSite=Lax`, `Path=/` and no `Domain`. Bound `Max-Age`/`Expires` to the
  remaining absolute lifetime.
- Start with a **14-day idle timeout and 30-day absolute timeout** for normal
  users. Update `last_used_at` at a throttled cadence, such as at most once every
  five minutes, to avoid a write on every API request.
- Rotate the session token at login and after authentication/privilege changes.
  Revoke all sessions after password reset; after an authenticated password
  change, rotate the current session and revoke the others.
- Use a shorter administrative session: 15-minute idle, 8-hour absolute, MFA at
  login, and reauthentication for destructive actions.
- Index active lookup by token digest and periodically delete expired rows after
  the audit/retention window.

### Rejected alternatives and why

- **Browser-stored bearer token:** XSS can read it, revocation is harder, and it
  conflicts with the documented HttpOnly-cookie baseline.
- **Self-contained JWT access sessions:** adds key rotation, revocation and stale
  authorization complexity without avoiding PostgreSQL, which is already the
  source of truth.
- **90-day absolute session as the technical default:** exceeds current NIST's
  recommended 30-day overall AAL1 reauthentication period.
- **Rotate on every request:** creates concurrency races across tabs and devices
  for little MVP benefit.
- **Fingerprint-bound session:** IP and User-Agent change legitimately and should
  be risk/audit signals, not brittle authentication factors.

### Security and operational risks

- XSS can still act as the user even though it cannot read the session cookie;
  CSP, output encoding and dependency controls remain necessary.
- Idle updates increase database writes; throttling must not allow the enforced
  expiry to exceed the documented value.
- Stolen cookies remain usable until expiry or revocation. Session inventory,
  logout-all, sensitive-action reauthentication and security event logging reduce
  this exposure.
- A shared parent domain with an untrusted sibling application can weaken
  SameSite assumptions. The `__Host-` prefix and no `Domain` attribute reduce
  cookie injection risk.

### Product-owner approval still required

- Approve the user-facing 14-day idle/30-day absolute lifetime, or choose shorter
  values, under **OQ-11**.
- Approve whether the UI offers a persistent “remember me” choice. The technical
  recommendation is one bounded persistent session, without a separate mode.
- The token format, digest storage, cookie flags and server-side enforcement are
  implementation controls and do not require a product-taste decision.

## 4. CSRF for Same-Origin Angular and FastAPI

### Requirements

- Protect every unsafe cookie-authenticated method, including login, logout,
  password/account changes and signed-upload grant creation.
- Keep the session cookie HttpOnly while supporting Angular's standard XSRF
  header flow.
- Treat SameSite as defense in depth, not the only CSRF control.
- Reject cross-origin credentialed API use in MVP.

Angular's `HttpClient` can read a configured XSRF cookie and copy it to a custom
header for mutating same-origin requests; the backend must issue and validate the
token. See [Angular security guidance](https://angular.dev/best-practices/security#httpclient-xsrf-csrf-security).
OWASP recommends synchronizer tokens for stateful applications, exact Origin or
Referer checks and a custom header; it explicitly treats SameSite as defense in
depth. See the
[OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### Recommended MVP solution

- Generate a 32-byte random CSRF value per authenticated session, store its digest
  with that session and rotate it whenever the session token rotates.
- Mirror the raw value in a separate `__Host-XSRF-TOKEN` cookie configured as
  `Secure`, `SameSite=Lax`, `Path=/`, no `Domain` and deliberately **not**
  `HttpOnly`. The session cookie remains HttpOnly. A CSRF token is protected by
  same-origin read rules; it is not an authentication credential by itself.
- Configure Angular to send it as `X-XSRF-TOKEN`. For `POST`, `PUT`, `PATCH` and
  `DELETE`, FastAPI must compare the header to the session-bound digest using a
  constant-time comparison.
- Also require an exact canonical-origin match. Check `Origin` first, fall back to
  exact origin parsed from `Referer`, and reject the request if both are absent.
  Never use suffix/substring matching. Optionally reject `Sec-Fetch-Site:
  cross-site` as an additional signal, not as the only check.
- Accept state-changing API bodies only with an explicit allowed content type,
  normally `application/json`, except the separately authorized direct object
  upload.
- Issue/refresh the XSRF cookie through the authenticated session bootstrap
  response with `Cache-Control: no-store`. Apply the same control to operations
  performed before authentication: the bootstrap creates short-lived anonymous
  CSRF state, and successful login replaces it with a newly rotated authenticated
  session/token pair.

### Rejected alternatives and why

- **SameSite alone:** browser behavior and same-site sibling origins make it an
  incomplete control.
- **HttpOnly CSRF cookie:** Angular cannot read it to create the proof-of-origin
  header. Only the session cookie should be HttpOnly.
- **Naive double-submit cookie:** an unbound value is more exposed to cookie
  injection; binding the token to the server-side session is only modest extra
  work.
- **SameSite=Strict as the default:** provides stronger isolation but degrades
  normal cross-site navigations such as returning from an email link. Explicit
  token and origin checks already protect unsafe methods.
- **Credentialed cross-origin CORS:** adds origin/preflight configuration and a
  larger attack surface without an MVP requirement.

### Security and operational risks

- XSS defeats CSRF defenses because same-origin script can read the CSRF cookie
  and issue requests. CSRF is not a substitute for XSS controls.
- Proxy-generated or rewritten host/scheme values can break origin validation.
  Compare with one configured canonical public origin, not untrusted forwarded
  headers unless the proxy trust boundary is explicit.
- Login CSRF and logout CSRF are easy to omit because no established user session
  may exist. Integration tests must cover them.
- Native/non-browser clients would need a separately designed authentication
  boundary; none is in MVP.

### Product-owner approval still required

- Approve OQ-11 Option 1 (`SameSite=Lax`, session-bound token and origin checks).
- If Strict behavior is preferred despite link-navigation friction, it must be an
  explicit owner choice and tested against verification/reset links.
- Header/cookie binding, exact origin validation and unsafe-method coverage are
  technical security controls, not product-policy questions.

## 5. Password Hashing and Account Tokens

### Requirements

- Resist offline password cracking without making a small VPS vulnerable to
  CPU/memory exhaustion during login bursts.
- Permit password-manager values and long passphrases without truncation.
- Avoid email enumeration and token disclosure in logs, database rows and queue
  diagnostics.
- Make verification/reset tokens unpredictable, single-use, purpose-bound,
  time-limited and safe under resend/retry races.

Current NIST guidance requires at least 15 characters for password-only
authentication, support for at least 64, no composition rules, no arbitrary
periodic rotation, Unicode normalization and comparison against a blocklist. See
[NIST SP 800-63B password requirements](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).
OWASP recommends Argon2id with at least 19 MiB memory, two iterations and one lane
and says the work factor should be benchmarked on the real server. See the
[OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
RFC 9106's memory-constrained recommended Argon2id profile uses 64 MiB, three
passes and four lanes. See [RFC 9106 section 7.4](https://www.rfc-editor.org/rfc/rfc9106.html#section-7.4).

### Recommended MVP solution

- Password policy: minimum **15** Unicode code points and maximum **128** after
  NFC normalization; allow spaces and all printable Unicode; never silently
  truncate; allow paste and password managers; no composition rule or scheduled
  rotation.
- Reject common/compromised values using a locally available blocklist. Do not
  send full passwords to an external service. Add account-specific words such as
  the email local part to the blocklist comparison.
- Start Argon2id at **64 MiB memory, 3 passes, 4 lanes, 16-byte random salt and
  32-byte output**, then benchmark on the actual VPS under concurrent login load.
  Target roughly 250–750 ms per verification while preserving worker/API memory
  headroom. Never tune below OWASP's floor. Store the algorithm and parameters in
  the encoded hash and rehash after successful login when policy increases.
- Rate-limit registration, login, reset and resend by normalized account key and
  IP/network signals. Use increasing delays and generic responses; avoid a
  permanent lockout that can be abused for denial of service.
- Generate verification/reset secrets as 32 random bytes encoded base64url. Store
  only a SHA-256 digest plus user, purpose, creation, expiry and consumed time.
  Use a configured canonical public URL when constructing links; never trust the
  request `Host` header.
- Recommended starting lifetimes: **24 hours for email verification** and **1
  hour for password reset**. A resend invalidates all older unconsumed tokens of
  the same purpose. Consuming a token and marking it used must be one transaction.
- Verification must not silently create an authenticated session. Password reset
  revokes all sessions and sends a separate account-security notification.
- Keep raw link secrets only in the short-lived encrypted email-job payload. Use a
  standard application AEAD with a versioned key outside PostgreSQL, a unique
  nonce, and the job ID/purpose as associated data. Do not log template parameters,
  and erase sensitive payload content after terminal job completion or expiry.

OWASP's reset guidance supports generic responses, secure single-use expiring URL
tokens, rate limiting and avoiding the request Host header. See the
[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### Rejected alternatives and why

- **Bcrypt/PBKDF2 as the default:** defensible in compatibility/FIPS contexts, but
  Argon2id is the documented baseline and offers memory-hard protection.
- **Fast SHA-256 password hashes:** unsuitable for human-selected secrets.
- **Eight characters plus composition rules:** contradicts current NIST guidance
  and tends to produce predictable mutations.
- **Periodic forced changes:** encourages weaker choices and is not recommended
  absent evidence of compromise.
- **Plaintext tokens in PostgreSQL:** a database disclosure would immediately
  expose active reset links.
- **Security questions or administrator-assigned passwords:** weak recovery
  factors and an unnecessary support liability.

### Security and operational risks

- The RFC profile consumes about 64 MiB per concurrent verification. Login
  throttling and measured concurrency limits are required to prevent memory
  pressure; tuning must occur on the production-sized VPS.
- A local compromised-password list becomes stale. Updating it is a maintenance
  task; an optional privacy-preserving k-anonymous check can be evaluated later.
- Invalidating prior tokens means an older delayed email presents an expired link.
  The page must explain how to request the latest link without revealing whether
  an account exists.
- Encryption key loss for queued email parameters makes unsent links unusable;
  key disclosure exposes only still-live raw link material. Keep the key outside
  the database, rotate deliberately and cap payload lifetime.

### Product-owner approval still required

- Approve the 15–128 character policy and 24-hour/1-hour lifetimes under OQ-11A.
- Approve user-facing wording and resend behavior in RU and EN.
- Argon2id parameter benchmarking, digest-only token storage, generic responses
  and session revocation are technical controls.

## 6. Image Upload and Thumbnail Pipeline

### Requirements

- Support desktop and current iPhone photo-library/camera uploads without accepting
  every decoder-supported format.
- Enforce the same compressed-byte limit at signed-upload issuance, object storage,
  reverse proxy where relevant and worker validation.
- Prevent decompression bombs, parser exploits, multi-frame surprises, metadata
  leakage and orientation errors.
- Generate efficient responsive derivatives without putting binary data in
  PostgreSQL or exposing permanent public URLs.

Apple documents HEIF as the iPhone “High Efficiency” photo format and notes that
users can choose a more compatible transfer format. Requiring users to change
that setting would undermine the MVP mobile requirement. See
[Apple's HEIF/HEVC support guidance](https://support.apple.com/en-gb/116944).
Pillow supports explicit decoder allowlists and decompression-bomb limits, and
`ImageOps.exif_transpose` applies orientation before removing the tag. See the
[Pillow Image reference](https://pillow.readthedocs.io/en/stable/reference/Image.html)
and [ImageOps reference](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose).

### Recommended MVP solution

- Accept **single-frame JPEG, PNG, WebP, HEIC and HEIF** only. Reject GIF,
  animated/multi-frame WebP, HEIF sequences, Live Photo video, SVG, TIFF, BMP,
  RAW/DNG and files accepted merely because a library can decode them.
- Set per-file limits of **20 MiB encoded bytes**, **50,000,000 decoded pixels**
  and **12,000 pixels on either axis**. These limits accommodate current 48 MP
  iPhone stills while bounding decode memory. The existing ten-active-photo item
  limit remains authoritative.
- Upload to an untrusted quarantine key. Before creating an active media object,
  verify the signature/decoded format, byte count, dimensions and frame count;
  perform a complete decode; reject truncation/corruption; and enforce worker
  memory, CPU and wall-time limits.
- Use Pillow with an explicit format allowlist and configured
  `MAX_IMAGE_PIXELS`. Register HEIF support through `pillow-heif`/`libheif` only
  while the dependency is maintained, patched and included in vulnerability
  review. Never disable libheif's built-in security limits. Recent official
  [libheif security advisories](https://github.com/strukturag/libheif/security/advisories)
  demonstrate why decoder patching is a release gate.
- Apply EXIF orientation before resizing, convert supported color profiles to
  sRGB, and strip EXIF/XMP/IPTC—including GPS—from every served derivative.
- Keep the validated original private under an immutable random key for export
  and future reprocessing, subject to owner approval of original retention. Do
  not serve it for normal list/detail views.
- Generate aspect-preserving, non-upscaled WebP derivatives at **480 px** and
  **1600 px** longest edge (quality near 82 as a measured starting point).
  Record dimensions, byte size, format and processing state. Use deterministic
  derivative keys tied to the media ID and processing version so retries overwrite
  only their own expected output.
- Mark media ready only after all required outputs exist. On rejection, delete
  quarantine content and retain a non-sensitive failure code. Clean orphaned
  quarantine objects after 24 hours.

The `pillow-heif` plugin can register a HEIF opener and exposes metadata/frame
handling; see its [Pillow plugin documentation](https://pillow-heif.readthedocs.io/en/latest/pillow-plugin.html).

### Rejected alternatives and why

- **JPEG/PNG/WebP only:** smaller decoder surface, but makes ordinary iPhone HEIC
  upload fail or depend on an obscure phone setting.
- **Any Pillow-supported format:** exposes unnecessary codecs and unpredictable
  multi-frame/vector behavior.
- **Trust extension or browser MIME:** both are attacker-controlled hints.
- **Synchronous API decode:** a malicious or large image can monopolize request
  workers and turn processing latency into API latency.
- **Keep metadata on served images:** can disclose location, device and private
  notes.
- **Store only derivatives:** reduces cost but weakens user export fidelity and
  prevents improved reprocessing; this trade-off needs an explicit product choice.

### Security and operational risks

- Image codecs are native-code attack surface. Pin patched packages/images,
  monitor advisories, run the worker without privilege and constrain its resources.
- A 50 MP RGBA decode can require roughly 200 MiB before library overhead. Process
  one large image per constrained worker slot until measured capacity supports
  more.
- Color conversion and HEIF decode can vary by library version. Maintain golden
  orientation/color fixtures and malformed/decompression-bomb tests.
- Original metadata remains private data even when derivatives are stripped.
  Access, deletion, backup and export rules must cover it.
- Generating only WebP relies on the project's eventual browser support matrix;
  add a JPEG derivative only if that matrix demonstrates a real compatibility need.

### Product-owner approval still required

- Approve HEIC/HEIF and the 20 MiB/50 MP/12,000 px limits under OQ-12.
- Approve whether validated originals are retained and included in export, plus
  their deletion/retention behavior under OQ-14.
- The quarantine, full-decode, orientation, metadata stripping and resource-limit
  controls are technical requirements.

## 7. PostgreSQL Durable Job Queue

### Requirements

- Survive API/worker restarts and allow more than one worker without duplicate
  claims.
- Release work after worker death, retry transient failures and retain inspectable
  terminal failures.
- Preserve business changes and their required job in one database transaction.
- Assume **at-least-once**, not exactly-once, delivery and make every side effect
  idempotent.
- Remain correct under polling; notifications may improve latency but cannot be
  required for correctness.

PostgreSQL explicitly documents `SKIP LOCKED` as unsuitable for a consistent
general-purpose view but appropriate for avoiding contention among consumers of a
queue-like table. See the current
[PostgreSQL `SELECT` locking clause](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE).

### Recommended MVP solution

- Keep the documented fields and add a claim-unique **lease token** (a random UUID
  is sufficient), plus optional `error_code` and bounded sanitized `last_error`.
  Index due pending jobs on `(run_after, created_at, id)` and expired running jobs
  on `lock_expires_at` with partial indexes.
- Claim a small batch in one short transaction:

  1. select due `pending` rows, plus reclaimable `running` rows whose lease has
     expired, ordered by `run_after`, `created_at`, `id`;
  2. lock them with `FOR UPDATE SKIP LOCKED` and a fixed `LIMIT`;
  3. update to `running`, increment `attempts`, set `locked_by`, a new lease token,
     `locked_at` and `lock_expires_at`, and return the claimed rows;
  4. commit **before** executing the handler.

- Use database time for lease comparisons. Start with a five-minute lease for
  email/thumbnail work and a 15-minute lease for import/export; renew at no more
  than one-third of the lease interval for demonstrably long work.
- Fence every heartbeat, success and failure update with `id`, `status=running`,
  `locked_by` and lease token. A stale worker whose lease was reclaimed must be
  unable to mark the newer attempt complete.
- On retriable failure, clear the lease and schedule exponential backoff with full
  jitter, initially around 1 minute, 5 minutes, 30 minutes, 2 hours and 8 hours.
  Default to six total attempts (the initial attempt plus five retries), allow
  job-type overrides and honor provider
  `Retry-After`. Mark validation/authentication/programming errors dead without
  pointless retries. Keep dead jobs inspectable and permit an audited manual replay
  only after the cause is addressed.
- Insert the job in the same transaction as the domain state that requires it
  (transactional outbox pattern). Use a stable `deduplication_key` with a unique
  constraint scoped by job type/operation.
- Make handlers convergent: deterministic media derivative keys and state checks;
  stable Brevo idempotency keys; import row/chunk keys; export generation IDs.
  A provider call that succeeds immediately before worker death must be safe to
  repeat or reconcile.
- Poll with bounded idle delay and jitter. PostgreSQL `LISTEN`/`NOTIFY` may be a
  wake-up hint later, but workers must still poll because notifications are not a
  durable queue.
- Emit metrics for queue age, due count, running leases, reclaim count, retries,
  dead jobs and handler duration. Alert on oldest-due age and any sustained dead
  count.

### Rejected alternatives and why

- **Hold the database transaction/row lock while handling:** long transactions
  retain locks and database resources and make external calls unsafe.
- **Delete-on-claim:** worker death loses the job.
- **Lease without a fencing token:** an expired first worker can overwrite the
  result of the worker that reclaimed the job.
- **Exactly-once claim:** process crashes around external side effects make this
  promise unattainable; idempotent at-least-once processing is explicit and testable.
- **Redis/RabbitMQ now:** no documented throughput, latency or isolation need
  offsets the new service, persistence and backup burden.
- **In-process FastAPI tasks:** API restart loses work and couples job capacity to
  request capacity.

### Security and operational risks

- Queue payloads may contain private data. Store resource IDs rather than full
  objects, encrypt the exceptional live token payload, restrict DB access and
  sanitize errors/logs.
- A lease shorter than real processing time causes duplicate execution; a lease
  too long slows crash recovery. Measure durations and alert before tuning.
- A poison job can consume retry capacity. Bounded attempts and dead-letter
  inspection are mandatory.
- Backlog consumes the same PostgreSQL resources as the API. Batch sizes, indexes,
  autovacuum and retention of completed rows need load tests; archive/delete old
  terminal rows on a scheduled policy.
- Stable idempotency keys need uniqueness and lifecycle rules so an intentional
  future operation is not suppressed.

### Product-owner approval still required

- None for the minimum locking, fencing, retry and idempotency semantics; they
  implement the already-approved PostgreSQL queue architecture.
- Owner approval is needed only if support expectations require a user-visible
  retry/cancel workflow or a materially tighter processing-time promise. Neither
  is currently MVP policy.

## 8. S3-Compatible Private-Media Access

### Requirements

- Keep buckets and objects private and provider URLs out of canonical domain data.
- Authorize every upload/download against the current user and item/media record.
- Avoid routing large binaries through FastAPI while preserving strict size/type
  validation and quarantine.
- Use only the portable S3-compatible subset verified against the selected provider.
- Coordinate database deletion, object lifecycle, backup and user export.

AWS documents that presigned URLs inherit the signer's permissions and remain
usable until expiry; uploading to an existing key replaces it. Its POST policies
can constrain exact keys and content length. See
[S3 presigned URL guidance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
and [Signature V4 POST policy conditions](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/sigv4-HTTPPOSTConstructPolicy.html).
AWS also recommends account/bucket
[Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
and bucket-owner-enforced ownership with ACLs disabled. Equivalent behavior must
be tested rather than assumed for another provider.

### Recommended MVP solution

- Use a dedicated private media bucket with public access disabled, ACLs disabled
  where supported, provider encryption at rest, TLS-only access and CORS restricted
  to the exact production app origin and required methods/headers.
- Limit the API signing credential to the underlying upload/download actions and
  expected prefixes represented by its grants. Give the worker read/write/delete
  access to quarantine and derivative prefixes. Keep backup/administrative
  credentials separate where the provider supports it.
- After tenant authorization and quota checks, create a `pending_upload` media row
  and a random, non-PII `quarantine/{uuid}` key. Return a grant valid for at most
  five minutes.
- Prefer a presigned POST with exact key and `content-length-range` when the chosen
  provider implements it compatibly. Otherwise use a five-minute presigned PUT,
  require a checksum where compatible, then verify object size and checksum via
  the API/worker before decode. Signed constraints are prefilters; the worker's
  full decode remains authoritative.
- Never allow a client-selected final key and never overwrite an original. Promote
  a validated upload to an immutable random final key, create deterministic
  versioned derivative keys, then atomically mark the database row ready.
- For reads, authorize the media ID in FastAPI and return a **60-second** presigned
  GET for the requested derivative. A 302 redirect is acceptable. Do not store or
  return a permanent provider URL. Use private/no-store browser caching until the
  privacy/product cache policy is explicitly designed.
- Enable object versioning when the selected provider supports it and align
  noncurrent-version expiry with database backup retention. AWS documents that
  versioning permits recovery from accidental overwrite/delete; see
  [S3 Versioning workflows](https://docs.aws.amazon.com/AmazonS3/latest/userguide/versioning-workflows.html).
- Delete abandoned quarantine objects after 24 hours. Reconcile database rows and
  object inventory regularly. Make final deletion asynchronous and idempotent.

OWASP independently recommends allowlisted formats, generated names, size limits,
authorized uploaders, out-of-webroot/different-host storage, CSRF protection and
current decoding libraries. See the
[OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

### Rejected alternatives and why

- **Public bucket with obscure UUIDs:** identifiers are not access control and can
  leak through logs, referrers or exports.
- **Permanent signed URLs:** become durable bearer credentials and are hard to
  revoke.
- **Proxy every image through FastAPI:** simplest authorization path, but consumes
  VPS bandwidth/connections and defeats the object-storage scaling boundary.
- **Client-chosen keys or overwrite:** permits collisions and makes retries,
  versioning and audit ambiguous.
- **Trust provider MIME/ETag as validation:** neither proves a safe, fully decoded
  still image; multipart ETags are not generally content hashes.
- **CDN/public cache in MVP:** conflicts with private-by-default media unless a
  private signed CDN design is approved later.

### Security and operational risks

- A leaked presigned URL grants access until expiry. Keep expiries short, avoid
  logging query strings and scope each grant to one exact key and operation.
- S3-compatible providers differ in POST policies, checksums, ACL defaults,
  versioning and conditional requests. Contract-test the selected provider.
- Versioning protects accidental logical deletion but is not an independent
  backup if the same account can permanently remove versions. Restrict destructive
  credentials and evaluate a separate-account/region copy as usage grows.
- Database restoration can resurrect references to deleted media. Immutable keys,
  object version retention and a reconciliation/restore runbook must be designed
  together; when versioning represents deletion with a delete marker, the runbook
  must recover the referenced version/remove the marker rather than assume a
  normal GET will succeed.
- Signed GET URLs may be copied by an authorized user. Preventing a user from
  redistributing a photo they can view is not a realistic control goal.

### Product-owner approval still required

- Select provider, region, legal/data-processing fit and credentials model under
  OQ-15 after compatibility tests.
- Approve media deletion/version retention under OQ-14 and any user-visible cache
  behavior.
- Private buckets, server authorization, short-lived exact-key grants and
  quarantine are technical controls.

## 9. Brevo Transactional-Email Boundary

### Requirements

- Keep account, verification, reset, locale, token lifetime and retry state in the
  application; Brevo is transport only.
- Send outside the request transaction through the durable queue.
- Avoid duplicate emails after ambiguous provider responses and classify transient
  versus permanent failures.
- Authenticate the sending domain and receive delivery/failure signals without
  trusting unsigned public callbacks.
- Keep provider keys and link secrets out of logs, source control and ordinary
  diagnostics.

Brevo's transactional API accepts a template and parameters and returns a provider
message ID. It also documents an `idempotencyKey` UUID with a 30-minute deduplication
window. See
[Send a transactional email](https://developers.brevo.com/reference/send-transac-email)
and [Brevo idempotency guidance](https://developers.brevo.com/docs/heterogenous-versions-batch-emails).
Brevo supports delivery, deferral, bounce, blocked, spam and error webhooks and
documents secured webhook options. See
[transactional webhooks](https://developers.brevo.com/docs/transactional-webhooks)
and [secured webhooks](https://developers.brevo.com/docs/secured-webhooks).

### Recommended MVP solution

- Define an application port such as `TransactionalEmailSender` with semantic
  methods/commands for verification, password reset and account-security notices.
  Its request contains locale, recipient, application template key, allowlisted
  parameters and a stable application email-intent ID—not a Brevo template ID.
- Keep the Brevo adapter in the worker/infrastructure layer. Map application
  template keys and locale to provider template IDs in environment configuration.
  The API never imports the Brevo SDK or calls Brevo in a user request.
- Authenticate to Brevo's HTTPS API with a dedicated transactional key injected
  only into the worker. Use a separate key per environment when the provider
  permits; rotate it through an operational runbook.
- Send the stable UUID email-intent ID as Brevo's `headers.idempotencyKey` and
  persist the returned message ID. On 429, 5xx or network failure, retry with queue
  backoff and the same key; honor `Retry-After`. Treat other validated 4xx
  responses as terminal configuration/data failures. Distinguish a definitive
  rejection from an ambiguous read timeout: if an ambiguous attempt cannot be
  retried within Brevo's documented 30-minute window, mark the outcome unknown for
  reconciliation/operator review instead of claiming duplicate prevention.
- Own link generation in the application using the canonical public URL and the
  token policy in section 5. Template parameters must contain no arbitrary HTML.
  Encrypt any raw live token in the queued payload and remove sensitive payload
  content at terminal completion/expiry.
- Before beta, authenticate a dedicated sending domain/subdomain with Brevo's
  verification and DKIM records, publish DMARC initially in monitored mode, verify
  alignment, and move toward quarantine/reject only after legitimate mail is
  confirmed. Brevo states that domain authentication improves deliverability and
  protects against spoofing; see
  [Brevo domain authentication](https://help.brevo.com/hc/en-us/articles/12163873383186-Authenticate-your-domain-with-Brevo-Brevo-code-DKIM-DMARC).
- Register only operational webhooks needed for sent/delivered/deferred,
  hard/soft bounce, blocked, spam and error. Secure with a strong bearer/custom
  secret (and IP allowlisting if operationally stable), deduplicate events, store
  only necessary fields and return 2xx after durable ingestion. Do not enable
  open/click tracking for account-security mail.
- Suppress repeatedly hard-bounced/blocked recipients from automatic loops while
  preserving a safe user-driven resend path and operator visibility.

Brevo documents its webhook retry behavior, including retries after certain
failures; the receiving endpoint must therefore be idempotent. See
[Brevo webhook retries](https://developers.brevo.com/docs/retry-mechanism).

### Rejected alternatives and why

- **SMTP directly from FastAPI:** couples request latency and account flow to
  provider availability and has weaker structured error/idempotency handling.
- **Brevo owns token/account state:** creates provider coupling and violates the
  documented application-owned identity boundary.
- **Hardcode provider template IDs in domain code:** leaks infrastructure choices
  into the application model and complicates RU/EN changes.
- **Retry every 4xx:** turns invalid recipient/template/configuration problems into
  queue storms.
- **Rely on open/click tracking:** unnecessary for transactional correctness and
  adds privacy/tracking surface.
- **Unsigned webhook endpoint:** permits forged delivery/bounce state and log noise.

### Security and operational risks

- Brevo's documented idempotency window is only 30 minutes. Application
  deduplication and persisted message IDs remain necessary; a retry after that
  window can duplicate a message whose first outcome was unknown. Contract-test
  single-recipient behavior and make this state visible before launch.
- DKIM/DMARC misconfiguration can make recovery mail unavailable. Test Gmail and
  another independent mailbox provider and monitor bounce/block events.
- Email is not confidential. Links must expose only random, short-lived secrets
  and pages must avoid leaking them through third-party resources or Referer.
- Webhook payloads are untrusted input even after transport authentication;
  validate schema, cap body size and sanitize logged values.
- Brevo outage must delay mail without rolling back the user's durable account
  state. Surface resend and operator status without exposing account existence.

### Product-owner approval still required

- Confirm Brevo, sending domain/subdomain, From/Reply-To identity, provider region
  and legal/data-processing fit under OQ-15.
- Approve RU/EN template wording and the user-visible verification/reset lifetimes
  under OQ-11A.
- Adapter isolation, stable idempotency, authenticated domain and secured webhook
  ingestion are technical requirements.

## 10. MVP VPS Backup and Restore

### Requirements

- Recover PostgreSQL, media references and the minimal deployment configuration
  after VPS loss, operator error or bad migration.
- Keep at least one encrypted copy off the VPS and outside the production host's
  local failure domain.
- Detect silent backup failure/corruption and prove restoration before beta.
- Avoid treating a live Docker volume copy as a PostgreSQL backup.
- Document recovery-point (RPO) and recovery-time (RTO) expectations and align
  media version retention with database retention.

PostgreSQL documents `pg_dump` as a consistent logical backup that does not block
readers or writers and `pg_restore` as the restore tool for custom-format archives.
See [`pg_dump`](https://www.postgresql.org/docs/current/app-pgdump.html) and
[`pg_restore`](https://www.postgresql.org/docs/current/app-pgrestore.html).
PostgreSQL also documents continuous WAL archiving/PITR as a more capable but more
complex strategy requiring an unbroken WAL sequence from a base backup. See
[continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html).

### Recommended MVP solution

- Set a starting operational target of **RPO no worse than 24 hours** and **RTO
  no worse than 4 hours** for a small database. The owner must approve these as a
  service promise before beta.
- Run an automated daily `pg_dump` in custom format using the same PostgreSQL major
  version's client. Also capture cluster globals needed to reconstruct roles, or
  manage roles declaratively in the deployment runbook. Take an additional
  recovery point immediately before a risky migration/deployment.
- Write the dump to a restrictive temporary path, verify command success, a
  non-empty archive and `pg_restore --list`, and record a checksum. Then send it
  with the non-secret deployment manifest and restore instructions to an
  **encrypted off-server restic repository** backed by a separate object-storage
  bucket/account. Delete the local temporary dump after successful upload.
- Keep the restic repository password/key and object-store credentials outside the
  repository, outside the database backup and in at least two controlled recovery
  locations. The production VPS should have append/backup capability without broad
  permission to erase all backup history where the backend permits.
- Apply the existing starting retention of **7 daily, 4 weekly and 3 monthly**
  snapshots until owner-approved retention replaces it. Run repository metadata
  checks weekly and rotate through full-data subsets so all packs are read on a
  bounded schedule. Restic recommends regular `check`/`check --read-data`; see its
  [official repository-integrity guidance](https://restic.readthedocs.io/en/stable/045_working_with_repos.html#checking-integrity-and-consistency).
- Enable versioning/lifecycle protection for the private media bucket and retain
  noncurrent objects for at least the oldest database backup that may reference
  them. Inventory/reconciliation reports must identify missing referenced objects
  and unreferenced objects.
- Before beta and monthly thereafter, restore a selected dump into an isolated
  PostgreSQL instance, run migrations only as the documented recovery procedure
  requires, execute row-count/constraint/tenant-integrity checks, start an isolated
  backend, verify representative authenticated/media flows and record duration,
  backup ID, commit/schema version and result. Never test restore over production.
- Maintain a short disaster runbook: provision clean host; restore secrets/config
  separately; restore DB; restore/reattach media; apply the matching application
  image; run integrity/smoke checks; rotate exposed credentials; switch traffic;
  record actual RPO/RTO.
- Alert when a scheduled backup, off-server upload, repository check or monthly
  restore is overdue/failed. Backup success is not inferred from cron execution.

Restic supports encrypted snapshots, restore and integrity checking; see its
[official introduction](https://restic.readthedocs.io/en/stable/010_introduction.html)
and [encryption documentation](https://restic.readthedocs.io/en/stable/070_encryption.html).

### Rejected alternatives and why

- **Copy the live PostgreSQL volume:** may be inconsistent unless PostgreSQL's
  documented physical-backup procedure is followed.
- **VPS/provider snapshot only:** useful as an additional fast recovery point but
  remains in the same provider/account failure domain and is not a portable tested
  database backup.
- **Daily dump left on the VPS:** host loss or compromise removes production and
  backup together.
- **PITR/WAL archiving immediately:** improves RPO but adds base-backup, WAL
  continuity, monitoring and restore complexity that the current requirements do
  not yet justify.
- **Media versioning alone:** an account-level destructive event can remove all
  versions, and a DB restore can still reference a version outside lifecycle.
- **Untested backup:** archive existence does not prove credentials, tooling,
  schema or media coordination can restore service.

### Security and operational risks

- Backups contain all tenant data and password/token digests. Encrypt them,
  minimize access, audit recovery credentials and never use production data in an
  unrestricted developer environment.
- If the restic password/key is lost, the backup is unrecoverable; if it is stored
  only on the VPS, off-server backup does not help. Recovery-key custody must be
  tested.
- Logical restore time grows with data size. Measure monthly and adopt physical
  backup/PITR before the RTO or 24-hour RPO becomes unacceptable.
- Daily DB dumps are not automatically point-consistent with object storage.
  Immutable keys and version retention provide a recoverable window; the runbook
  must report missing media rather than silently losing it.
- Retention and deletion promises interact with privacy obligations. Backup expiry
  cannot silently contradict the future OQ-14 policy.

### Product-owner approval still required

- Approve the 24-hour RPO, 4-hour RTO and 7-daily/4-weekly/3-monthly retention as
  service/privacy commitments.
- Select the off-server destination, account/geography and recovery-key custodians
  under OQ-15.
- Approve deletion behavior in backups and media versions under OQ-14.
- Consistent dumps, encryption, off-server isolation, monitoring and restore tests
  are technical requirements.

## 11. Minimum Admin and Security Capability Before Public Beta

### Requirements

- Operate compromised/abusive accounts, leaked sessions, failed jobs and malicious
  media without direct production database edits.
- Keep administrative authority explicit, least-privileged, strongly authenticated
  and attributable.
- Avoid a broad admin product/UI and user impersonation feature.
- Detect and investigate security events without storing credentials or excessive
  private data in logs.
- Provide tested operational responses for credential compromise, restore and
  dependency incidents.

OWASP recommends deny-by-default server-side authorization, permission checks on
every request and authorization tests. See the
[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
OWASP recommends MFA for administrative/high-privilege users and reauthentication
for sensitive actions. See its
[MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
and [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

### Recommended MVP solution

- Choose OQ-13 Option 1: an explicit `admin` role and narrow backend operations,
  with **no general admin UI**. Expose them initially as documented management
  commands or an internal-only endpoint reached through the controlled operator
  path—not as arbitrary SQL.
- Protect operator access with individual accounts, phishing-resistant MFA where
  the hosting/provider supports it, SSH keys (no password/root login), least
  privilege and the shorter administrative session described in section 3. Any
  web-accessible application admin login must enforce MFA before beta.
- Provide only these beta operations:

  - inspect account identity/status, verification state and active-session metadata
    without revealing password/token digests;
  - disable/re-enable an account and revoke one/all sessions;
  - trigger the normal verification/reset email workflow without seeing or setting
    a password/token;
  - inspect, replay or cancel dead/stuck jobs with reason and idempotency safeguards;
  - quarantine/remove malicious media and reconcile missing/orphaned objects;
  - view narrowly scoped security/admin audit records;
  - grant/revoke admin role through a separately protected command.

- Require actor, target, action, reason, timestamp, outcome and correlation ID for
  every admin mutation. Record before/after state codes where safe, but never
  passwords, cookies, raw reset/verification tokens, signed URLs, provider keys or
  full email-job parameters. Protect audit records from ordinary admin mutation.
- Deny by default, check admin authorization server-side for every operation and
  retain ordinary tenant scoping even in shared read paths. Do not implement
  “admin bypass” inside repository methods.
- Require recent MFA/reauthentication for account disable/enable, session revoke,
  media purge, dead-job replay and role change. Notify the affected user of
  security-sensitive account changes where safe.
- Before beta, also have runbooks and verified controls for secret rotation,
  dependency/security updates, backup restoration, account compromise, email
  outage, storage exposure and rollback. Configure alerting for repeated auth
  failures, admin actions, cross-tenant authorization failures, backup failure,
  queue dead jobs and storage/decoder rejection spikes.
- Perform a beta security gate covering session/CSRF behavior, password/reset
  flows, tenant isolation, upload attack cases, dependency/container scan, secret
  scan, production error leakage, DB/object-store public exposure, restore test and
  admin authorization/audit tests.

OWASP says application logging should cover administrative privilege use, user
administration, sensitive-data access, uploads and security events while excluding
or masking secrets and protecting logs against tampering. See the
[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### Rejected alternatives and why

- **Direct production SQL as the support interface:** bypasses invariants,
  authorization and audit and makes mistakes difficult to reconstruct.
- **Hidden admin URL with password-only login:** obscurity is not access control
  and privileged credential compromise has a large blast radius.
- **Broad CRUD admin panel:** premature scope and a large high-privilege attack
  surface.
- **User impersonation:** hard to audit safely and unnecessary for the listed beta
  incidents.
- **Shared admin account:** destroys attribution and makes offboarding/rotation
  unsafe.
- **No admin capability:** leaves account compromise, stuck work and malicious
  uploads to ad-hoc database changes.

### Security and operational risks

- The administrative path is the highest-value target. MFA recovery/break-glass
  must be at least as strong as normal enrollment and every use must alert/audit.
- A solo-operator micro-SaaS cannot always provide two-person approval. Compensate
  with narrow commands, explicit reason, reauthentication, immutable/off-host log
  copy and user notification where appropriate.
- Logs can become a secondary privacy breach. Minimize fields, set retention/access
  controls and test log injection/sanitization.
- Replaying jobs or restoring data can repeat external side effects. The same lease
  fencing and idempotency rules apply to admin-triggered recovery.
- “Internal-only” endpoints are not safe solely because a reverse proxy hides
  them; they still require authentication, authorization and CSRF protection if
  browser-accessible.

### Product-owner approval still required

- Approve OQ-13 Option 1 and whether management commands alone are acceptable or
  a minimal UI is required later.
- Name the initial administrators, MFA/recovery custody and support/audit retention
  owner.
- Account-deletion/restore powers cannot be finalized until OQ-14 is approved.
- Direct-DB prohibition, individual attributable access, MFA for privileged access,
  deny-by-default authorization and secret-safe audit are minimum technical controls.

## 12. Implementation Consequences

After owner approval, these recommendations should be converted into narrowly
reviewable architecture decision records or updates to the authoritative security
and deployment documents before feature code. In particular:

1. Close or revise OQ-11, OQ-11A, OQ-12, OQ-13, OQ-14 and OQ-15 explicitly; do not
   treat this research file as approval.
2. Add exact session, CSRF, password/token and admin acceptance tests to the
   authentication milestone.
3. Add provider contract tests for signed media grants and Brevo idempotency,
   failures and webhooks before provider-dependent feature work.
4. Build the generic PostgreSQL queue and concurrency/lease tests before email,
   media, import or export handlers.
5. Complete and record an isolated database/media restore before public beta.

No product application code should be created until those owner decisions are
recorded and Phase 0 foundation work is authorized.
