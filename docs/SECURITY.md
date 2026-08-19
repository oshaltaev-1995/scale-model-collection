# Scale Model Collection — Security Baseline

**Status:** Draft v1  
**Applies to:** MVP and later releases

## 1. Objective

Protect private collection data, photos, credentials and transaction history while keeping operations simple enough for a micro-SaaS.

Primary risks:

- account takeover;
- cross-user access;
- insecure sessions;
- malicious uploads;
- leaked secrets;
- public DB/storage exposure;
- destructive bugs;
- unsafe admin actions;
- vulnerable dependencies;
- data loss;
- unsafe future AI/billing integrations.

## 2. Principles

1. Private by default.
2. Least privilege.
3. Explicit ownership checks.
4. Server-side enforcement.
5. Secure production defaults.
6. Defence in depth.
7. Audit important actions.
8. Backups are security.
9. AI is untrusted assistance.
10. IDs are not authorisation.

## 3. Authentication

Preferred:

```text
email + password
server-managed session
Secure HttpOnly cookie
```

Avoid auth credentials in browser `localStorage`.

Required:

- unique normalised email;
- email verification;
- modern password hashing;
- login throttling;
- reset;
- session revocation;
- disabled-account handling.

Preferred hash: `Argon2id`.

## 4. Session Security

Production cookie:

```text
HttpOnly
Secure
SameSite
```

Final SameSite value and CSRF mechanism must be designed together.

Support:

- revoke one session;
- revoke all;
- expiry;
- account disable.

Raw session token should not be stored where practical; store hash.

## 5. CSRF

Cookie-authenticated state-changing requests require CSRF protection.

Final mechanism should combine suitable controls such as:

- SameSite;
- explicit CSRF token for unsafe methods;
- Origin/Referer verification as additional protection.

Do not invent custom crypto.

## 6. Tenant Isolation

Highest-priority application security rule:

> User A must never access User B's private resources.

Canonical ownership:

```text
CollectionItem -> Collection -> owner_user_id
```

Apply equivalent scoping to media, acquisition, packaging, valuations, events, wishlist, imports and exports.

Never fetch by ID and assume UUID secrecy is enough.

## 7. Required Cross-User Tests

For each private resource:

```text
User A creates resource
User B authenticates
User B tries read/update/delete
Expected: 403 or 404
Never: resource data
```

Also test nested-resource attacks.

## 8. Verification / Reset Tokens

Tokens must be:

- random/high entropy;
- single-use;
- time-limited;
- stored hashed if persisted;
- invalid after use.

Reset request returns generic response to avoid email enumeration.

Reset revokes appropriate existing sessions.

## 9. Rate Limiting

Protect at minimum:

- registration;
- login;
- reset request;
- verification resend;
- uploads;
- expensive imports/exports;
- future AI endpoints.

Limits are operational config, not product constants.

## 10. Input Validation

Backend validates:

- string lengths;
- enums/stable codes;
- date ranges;
- money precision;
- currencies;
- pagination;
- sort/filter allowlists;
- custom-field types;
- IDs;
- upload/import sizes.

Frontend validation is UX only.

## 11. SQL Safety

Use ORM parameterisation. Dynamic sorting/filtering maps user input to explicit allowlists.

## 12. File Upload Security

Treat images as untrusted.

Validate:

- declared MIME;
- actual decoded format;
- allowed formats;
- max bytes;
- pixel dimensions;
- corrupted/decompression-bomb cases.

Use server-generated storage keys. User filename is metadata only.

## 13. Object Storage

User media private by default.

Requirements:

- bucket not broadly public;
- internal object keys;
- signed/controlled access;
- least-privilege credentials;
- no permanent public URL as canonical media ID.

Future public sharing must be a separate explicit publication path.

## 14. Database Exposure

Production PostgreSQL must not bind publicly.

Remote administration should use controlled tunnel/VPN/SSH path if needed.

## 15. Secrets

Never commit:

- DB credentials;
- session secrets;
- email/S3 keys;
- deployment keys;
- future billing/AI secrets.

Commit `.env.example`, ignore real `.env`.

## 16. Logging

Useful fields:

```text
timestamp
service
request_id
route
status
duration
error_code
user_id where appropriate
```

Never log passwords, cookies, tokens or provider secrets.

## 17. Error Handling

Production responses must not expose stack traces, SQL, filesystem paths, env values or secrets.

## 18. Security Headers

Evaluate/test:

- HSTS;
- CSP;
- X-Content-Type-Options;
- Referrer-Policy;
- frame policy;
- Permissions-Policy.

Do not copy a CSP blindly; test against actual app.

## 19. CORS

Preferred same-origin API minimises CORS.

If later needed:

- explicit origins;
- no wildcard with credentials;
- environment-specific allowlist.

## 20. Admin Security

- explicit admin role;
- server-side authorisation;
- audit important admin actions;
- no hidden-URL security;
- minimal admin mutation surface.

## 21. Audit

Audit security-sensitive actions such as email change, sessions revoked, account disabled, permanent deletion, admin action and future billing entitlement changes.

Audit log is separate from collector-facing timeline.

## 22. Destructive Operations

Business states are not deletion:

```text
sold != deleted
exchanged != deleted
gifted != deleted
```

Permanent deletion needs explicit workflow and retention policy.

## 23. Background Jobs

- persist only needed data;
- prefer resource IDs over copying sensitive payloads;
- least-privilege credentials;
- safe retries;
- ownership-safe execution.

## 24. Import Security

Treat spreadsheets as untrusted.

Protect against oversized/malformed files, huge strings and duplicate/retry corruption.

Preview before apply is mandatory.

Exports must mitigate spreadsheet formula injection for user-controlled cells.

## 25. Dependencies

Before production:

- lock/pin appropriately;
- review known critical vulnerabilities;
- maintained Python/Node/container bases;
- regular updates;
- no blind major auto-upgrade to production.

## 26. Containers

- no privileged mode;
- only required mounts;
- private DB;
- separate API/worker;
- secrets injected, not baked.

## 27. Backups

Backups are private data.

Requirements:

- off-server copy;
- restricted access;
- retention;
- encryption where appropriate/provider-supported;
- restore tests.

## 28. Future Billing

When added:

- provider handles payment credentials;
- store provider IDs/status, not raw card data;
- verify webhook signatures;
- idempotent webhook handling;
- auditable entitlement changes;
- success redirect alone never grants access.

## 29. Future AI

When added:

- output treated as untrusted;
- strict structured validation;
- no direct authoritative mutations;
- user confirmation;
- send only necessary private data;
- provider abstraction;
- rate-limit costly endpoints.

## 30. Release Gate

No public launch until:

- HTTPS works;
- secure cookie strategy tested;
- modern password hash configured;
- verification/reset tested;
- CSRF implemented;
- tenant isolation tests pass;
- DB private;
- upload validation works;
- backups automated;
- restore test passed;
- secrets absent from Git;
- production errors safe;
- critical dependency review done;
- admin access reviewed.

## 31. Open Security Decisions

- session lifetime;
- exact CSRF mechanism;
- rate limits;
- accepted image formats/sizes;
- CSP details;
- stronger admin auth requirement;
- account-deletion retention;
- backup encryption/provider details;
- legal/privacy obligations before launch.

Codex may propose options, not silently finalise policy.
