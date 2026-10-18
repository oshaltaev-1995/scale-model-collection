# Closed Alpha application administration

**Roadmap placement:** P7.19 continuation of ALPHA-1 + ROLE-1 and P7.15  
**Scope:** application accounts, invitations, delegated capabilities and administrative audit only

## Boundary

The authenticated `/admin` surface is available only to an active, non-deleted
`is_owner_admin` account. It does not expose host, deployment, database, storage or secret
management. The backend rechecks Owner/Admin authorization for every read and mutation; frontend
route and button visibility are convenience controls, not an authorization boundary.

Owner/Admin assignment remains an exact-target, audited host operation. The application panel can
view that capability but cannot grant, revoke or modify an Owner/Admin account. The host recovery
command refuses to revoke the final active Owner/Admin.

## Supported operations

- Search active, disabled and pending non-deleted accounts by email fragment or exact UUID and view
  verification state, access status and all four capability flags.
- Grant or revoke `closed_alpha_participant`, `is_catalogue_reviewer` and
  `is_community_moderator` independently for a non-owner account.
- Disable a non-owner account, immediately revoking all live sessions, or restore a verified
  disabled account. The panel cannot promote an unverified account or change email verification.
- Create or revoke a single-use Closed Alpha invitation. Email addresses remain pseudonymized with
  the existing domain-separated HMAC and are never returned by the API. Existing invitations are
  therefore listed by opaque ID and state only; accepted invitations remain immutable.
- Open the existing Catalogue review and Community moderation queues.
- Read the bounded administrative audit trail for panel and host role/invitation operations.

Every successful capability, status or invitation mutation appends an `AuditEvent` containing the
actor, target/resource, request ID and non-secret before/after state. Password hashes, tokens,
invitation digests and application secrets are absent from all admin responses.

## Role model

| Presentation | Persisted authorization |
| --- | --- |
| Owner/Admin | `is_owner_admin=true`; host-managed and protected |
| Moderator + Catalogue Reviewer | independent moderator, reviewer and participant booleans |
| User | `closed_alpha_participant=true` only |
| Guest | no account; public routes only |

The label “Moderator” never collapses reviewer, community moderation and participation into one
database role. Owner/Admin continues to imply effective reviewer/moderator/participant access in
the authorization helpers without weakening the independent persisted flags.

## Operational use

Open `/admin` after signing in as the verified permanent owner. Use exact email/UUID search before
any mutation. Invitation email is accepted only at creation time and is intentionally not
recoverable from the stored record. Role/status changes and invitation revocation require the
normal authenticated CSRF-protected application session.

Community and Messaging/Exchange flags remain independent activation decisions. Passing this
panel's tests does not establish that either social product is production-ready.
