# Phase 1 Identity, Sessions, and Tenant Boundary

## Status and Scope

Implemented on 2026-08-22. This phase adds account identity, default-collection onboarding,
opaque PostgreSQL sessions, same-origin CSRF controls, password recovery, and only the durable
job/worker/email boundary required by authentication.

It does not add general collection CRUD, `CollectionItem`, media, import/export, analytics,
wishlist, catalogue, billing, AI, marketplace, or community features.

## Persistence and Migration

Alembic revision `20260822_0001` creates:

- `users` with canonical unique email and `pending_verification | active | disabled` status;
- `collections` with a partial unique index allowing at most one default per owner;
- `sessions` with token/CSRF digests, idle/absolute expiry, last-seen, and revocation state;
- separate `email_verification_tokens` and `password_reset_tokens` with hash-only,
  single-use, expiry, invalidation state, and at most one live token per user/purpose;
- `background_jobs` with due ordering, lease ownership/token/expiry, retries, dead state,
  provider message identity, and unique kind/idempotency intent;
- narrow `audit_events` and PostgreSQL-backed `auth_rate_limits`.

Registration originally inserted the pending user, exactly one stored `My Collection`, verification token,
encrypted email job, and audit event in one transaction. Phase 2 corrected the stored name to
`My Collection` for EN or `Моя коллекция` for RU based on the selected registration locale. A uniqueness race returns the same
generic accepted response, while transaction failure leaves no user, collection, token, or job.
Phase 1 used application onboarding plus PostgreSQL's at-most-one partial index. Phase 2 adds
the owned `User.default_collection_id` pointer and serialised default switching, establishing
the exact-one invariant while retaining the partial index for concurrent protection.

## Passwords, Tokens, and Account State

- Password input is NFC-normalised, 15–128 Unicode code points, checked against a small local
  high-risk blocklist/account-specific term rule, and never truncated.
- Argon2id defaults to RFC 9106's memory-constrained profile: 64 MiB, three passes, four lanes,
  16-byte salt, and 32-byte output. Production tuning remains a measured deployment gate; tests
  use an explicit lower-cost configuration without changing production defaults.
- Verification tokens last 24 hours; password-reset tokens last one hour. Both use 32 random
  bytes, SHA-256 digests at rest, row locking for concurrent consumption, and single-use state.
- Resend/reset issuance invalidates all older live tokens for the same user and purpose.
- Successful password reset updates the Argon2id hash, consumes the reset token, and revokes all
  sessions in one transaction.
- Login verifies an active, email-verified user and returns generic credential failures. No JWT,
  bearer token, password, or raw account token is persisted in browser storage.

## Sessions, Cookies, and CSRF

Sessions use independent 256-bit opaque bearer and CSRF values; PostgreSQL stores only their
SHA-256 digests. Idle expiry is 14 days, absolute expiry is 30 days, and throttled activity
renewal is capped by the absolute deadline. Logout revokes one session; logout-all and password
reset revoke every active session. Expired sessions are rejected and marked revoked; disabled or
deleted users cannot authenticate with an otherwise valid session.

Staging/production configuration requires an HTTPS `__Host-` session cookie with `Secure`,
`HttpOnly`, `SameSite=Lax`, `Path=/`, and no `Domain`. Local HTTP deliberately uses the explicit
non-production `smc-session` name without `Secure`; production validation rejects that shape.

Every unsafe auth request uses JSON, exact configured `Origin` or exact parsed `Referer`
fallback, and `X-XSRF-TOKEN`. Authenticated requests compare the header/cookie value with the
session digest. Pre-auth flows use a signed one-hour bootstrap value; after login it is replaced
with session-bound state. Reload/bootstrap preserves or safely rotates the authenticated CSRF
state. No state-changing business endpoint uses GET.

## Durable Auth Email Boundary

Verification and reset requests never send email in the FastAPI request path and never use
in-process background tasks. The same database transaction that issues a token inserts an
encrypted email job. AES-256-GCM uses a versioned payload, a unique nonce, and job ID as
associated data; the key comes from environment/secret management. Terminal jobs erase the
encrypted live-link payload.

The separate worker discards expired authentication-email intents without calling the provider
and erases their encrypted payload. For a live intent it:

1. claims one deterministic due/reclaimable row using `FOR UPDATE SKIP LOCKED` in a short
   transaction;
2. uses PostgreSQL time, increments attempts, and assigns a worker ID, new fencing token, and
   five-minute lease;
3. calls the provider-neutral `EmailService` outside the claim transaction;
4. completes/fails only when job, running state, owner, and fencing token still match;
5. retries transient failures with bounded full-jitter backoff, honours numeric provider
   `Retry-After` up to one day, and moves exhausted/permanent work to `dead`;
6. uses stable application intent IDs for the provider idempotency key.

The five-minute auth-email lease exceeds the adapter's bounded 15-second provider timeout. A
fenced renewal operation is available for future demonstrably long handlers; these short Phase 1
handlers do not need periodic renewal. Operational heartbeat/stale detection and queue metrics
remain Phase 8 private-beta gates.

Brevo is implemented behind the adapter and remains the preferred, not final, provider. An
ambiguous Brevo outcome is retried only while still within a conservative part of its documented
idempotency window; later ambiguity becomes inspectable dead work instead of claiming duplicate
prevention. Normal local development uses the same provider-neutral boundary with a local-only
SMTP adapter and Mailpit browser inbox. The mode-0600 file adapter remains for specialised
low-level tests; CI needs no live provider or credentials, and raw links are never logged.

## API and Tenant Boundary

Versioned `/api/v1/auth/` endpoints provide CSRF bootstrap, registration, verification/resend,
login, current user, logout/logout-all, reset request/completion, and a read-only onboarding
collection proof. Errors use stable codes, and enumeration-sensitive flows return generic
accepted responses.

The collection proof requires both collection ID and authenticated owner ID. Tests create two
users and prove owner reads work while a foreign/manual UUID returns 404 and an owner-scoped
update affects zero rows. Phase 2 repositories must reuse this explicit owner-context pattern;
UUID knowledge is never authorisation.

## Responsive RU/EN Frontend

Angular provides responsive registration, login, verification/resend, forgot/reset password,
logout, and a minimal authenticated account shell. Native build-time English/Russian messages
map backend codes to localised copy. `HttpClient` uses same-origin cookies and the XSRF cookie /
custom-header convention. A representative phone Playwright flow verifies RU and EN layout,
actual XSRF header emission, authenticated navigation, and absence of auth material in
`localStorage`/`sessionStorage`.

Email action links use the configured public origin plus an explicit per-locale Angular mount
path. Local EN/RU development servers use empty mount paths because each serves router paths at
its own origin root. The standard localised production output uses `/en` and `/ru`; staging and
production must configure both mount paths to match how those immutable builds are published.
The raw token is URL-encoded only as the `token` query value and is not written to logs.

## Operations and Configuration

`compose.yaml` adds a private worker service built from the backend image and a loopback-only
Mailpit v1.31.0 local inbox. Relevant settings are
documented in `.env.example`: session/token lifetimes, cookie/CSRF names and secrets, Argon2id,
rate limits, encryption key, provider/templates, and lease/retry controls. Non-local settings
reject HTTP public URLs, non-`__Host-` session cookies, placeholder security keys, and both local
email adapters. The worker additionally rejects incomplete Brevo configuration, allowing the
provider API key to remain absent from the API process.

Phase 1 rate limits use a concurrency-safe PostgreSQL upsert keyed by flow and normalised account
identifier. A trustworthy IP/network dimension is intentionally deferred until the reverse-proxy
trust boundary is selected; accepting forwarded client headers before then would be spoofable.

Run migrations before starting normal worker processing. `make worker-once` is a diagnostic for
one due job; the normal Compose worker polls continuously and survives temporary database/missing-
migration failures without losing durable work.

## Validation and Exit Evidence

The Phase 1 suite covers password boundaries/hashing configuration, canonical/duplicate/concurrent
registration, transaction rollback, default uniqueness, verification expiry/replay/resend,
login account states, idle/absolute expiry, logout/logout-all, password-reset reuse/revocation,
cookie flags, CSRF token/origin/referer failures, two-user tenant isolation, competing workers,
lease expiry/reclaim/fencing, idempotent fake delivery, encrypted-payload erasure, migration from a
fresh database, RU/EN production builds, and mobile browser flows.

Production Argon2id benchmarking, final Brevo/sending-domain selection, broader admin job recovery,
and capacity/backup operations remain later deployment/private-beta gates. Phase 2 must not treat
this completion as approval to begin Phase 3.
