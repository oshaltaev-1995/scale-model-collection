# Closed Alpha application administration

**Roadmap placement:** P7.19 continuation of ALPHA-1 + ROLE-1 and P7.15  
**Scope:** application accounts, invitations, delegated capabilities and administrative audit only

## Boundary

An active, non-deleted owner or site administrator can open `/admin`. The backend checks
every read and write. Host, deployment, database, storage and secret management remain outside
the application panel.

Only the host can assign or revoke `is_owner_admin`. The host recovery command refuses to revoke
the final active owner. The owner has all site and catalogue permissions regardless of the other
checkboxes. Only an owner can grant or revoke `is_site_admin`. Assignment requires an active
account with a verified email. An administrator cannot edit themselves, another administrator or
the owner, including through account disable/enable. Account mutations recheck the actor and
target under row locks. Role edits send only changed capabilities.

## Supported operations

- Browse active, disabled and pending non-deleted accounts in pages of 25. Search by a literal
  email fragment or exact UUID and view verification, access and roles.
- Manage `closed_alpha_participant` for eligible accounts. Owners can also manage
  `is_site_admin`. The accounts API rejects retired catalogue and community moderator fields,
  including when they are mixed with an otherwise valid change.
- Disable an eligible account, immediately revoking all live sessions, or restore a verified
  disabled account. The panel cannot promote an unverified account or change email verification.
- Create or revoke a single-use Closed Alpha invitation. Email addresses remain pseudonymized with
  the existing domain-separated HMAC and are never returned by the API. Existing invitations are
  therefore listed by opaque ID and state only; accepted invitations remain immutable.
- Open the catalogue review queue at `/catalogue/review`. Community moderation has a separate flag.
- Read the bounded administrative audit trail for panel and host role/invitation operations.

Every successful capability, status or invitation mutation appends an `AuditEvent` containing the
actor, target/resource, request ID and non-secret before/after state. Password hashes, tokens,
invitation digests and application secrets are absent from all admin responses.

## Role model

| Presentation | Persisted authorization |
| --- | --- |
| Owner | `is_owner_admin` grants all existing owner permissions, including site management and appointment of administrators. |
| Site administrator | `is_site_admin` grants account management, invitation and audit access, catalogue authoring, logo management, archive and standard image publishing. Host recovery, owner assignments and owner-only batch operations stay separate. |
| Participant | `closed_alpha_participant` remains separate from administrative access. |

Catalogue review and recommendations are included in site administration. The historical
`is_catalogue_reviewer` column is inert. Migration `20261223_0089` also applies this rule to
the PostgreSQL checks on illustration decisions. Existing grants do not promote anyone.
Community safety remains separately gated and cannot be delegated through account management.

## Operational use

Open `/admin` after signing in as the owner or a site administrator. Use exact email/UUID search before
any mutation. Invitation email is accepted only at creation time and is intentionally not
recoverable from the stored record. Role/status changes and invitation revocation require the
normal authenticated CSRF-protected application session.

Community and Messaging/Exchange flags remain independent activation decisions. Passing this
panel's tests does not establish that either social product is production-ready.
