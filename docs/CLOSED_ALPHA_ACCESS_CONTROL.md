# Closed Alpha access control

**Package:** ALPHA-1 + ROLE-1

**Date:** 2026-10-16
**Production activation contract:** Community and Messaging/Exchange remain disabled.

## Boundary

`SMC_CLOSED_ALPHA_ENFORCED=true` makes new registration invite-only and requires an active
`closed_alpha_participant` account for protected social operations. Community routes additionally
require `SMC_COMMUNITY_NETWORK_ENABLED=true`; Messaging/Exchange routes additionally require
`SMC_MESSAGING_EXCHANGE_ENABLED=true`. These product flags remain false until a later reviewed
activation.

Invitations are single-use database records keyed by a domain-separated HMAC of the normalized
email. The address and any invitation secret are not stored in Git or returned by the API.
Uninvited and duplicate registration attempts return the same generic accepted response. Existing
accounts are preserved and receive no participation or role capability automatically.
Rotating the HMAC source secret intentionally invalidates unused invitations; the operator must
reissue those bounded entries after such a rotation.

## Application capabilities

| Persona | Persisted capability |
| --- | --- |
| Owner/Admin | `is_owner_admin=true`; implies participant, Catalogue review and Community moderation authorization |
| Moderator | explicit participant + `is_catalogue_reviewer=true` + `is_community_moderator=true` |
| User | explicit `closed_alpha_participant=true` |
| Guest | no persisted role |

Initial Owner/Admin assignment is host-only, requires an active email-verified exact account and
sets all four capabilities atomically; revocation removes the same four-capability bundle. An Owner/Admin may delegate only participant, Catalogue
reviewer and Community moderator capabilities to a different active account through the narrow
audited API. That API cannot set Owner/Admin and rejects self-targeted changes.

## Host operator procedure

Run the commands with the digest-pinned production backend image through the protected production
Compose wrapper. Put one exact email in a root-owned mode `0600` temporary file; do not place
addresses or credentials in Git. Every mutation first uses `--dry-run`, then the exact confirmation
returned by that check.

```text
python -m scale_model_collection.admin_recovery invitations grant \
  --email-file /run/operator/exact-email \
  --operator <named-operator> --reason <bounded-reason> --dry-run

python -m scale_model_collection.admin_recovery roles grant \
  --role closed_alpha_participant --user-id <exact-user-uuid> \
  --operator <named-operator> --reason <bounded-reason> --dry-run

python -m scale_model_collection.admin_recovery roles grant \
  --role owner_admin --user-id <verified-owner-user-uuid> \
  --operator <named-operator> --reason <bounded-reason> --dry-run
```

Grant/revoke supports `closed_alpha_participant`, `catalogue_reviewer`,
`community_moderator` and `owner_admin`. Invitation grant/revoke is separate. All successful
mutations write an append-only `AuditEvent`; accepted invitations cannot be recycled or revoked.
The tool never sets passwords, verifies email, creates sessions or grants host/infrastructure
access.

## Protected routes and preserved behavior

Participant enforcement covers Follow, legacy Feed, public-item discussion mutations and reports,
Notifications/preferences, Public Profile owner operations, reactions, saved content and
moderation surfaces. Community and Messaging/Exchange mutations require both their product flag
and participation. Existing explicitly public Community/Exchange reads remain guest-readable while
their product flag is enabled; audience-sensitive optional-auth reads reject a signed-in
non-participant rather than granting follower/owner visibility. Public read visibility and private
collection ownership remain independent;
personal collection, wishlist, privacy, erasure and account-recovery behavior is unchanged.

## Remaining activation gates

- classify the existing production accounts and grant only the four controlled personas;
- complete exact verified Owner/Admin assignment through the audited operator procedure;
- perform independent black-box authorization testing with all four accounts and a guest;
- resolve remaining RELEASE-LEGAL/P7.19 blockers;
- explicitly review and activate the two product flags in a later package.

This package does not admit external users and does not complete RELEASE-LEGAL or P7.19.

## Rollback floor

Migration `20261016_0052` is additive and has an explicit tested downgrade to `20261010_0051`, but
the previous runtime intentionally refuses a newer exact schema revision. Rollback therefore
stops candidate API/worker processes, treats schema downgrade as a separate operator decision, and
only then restores the previous image. Because that previous public release predates invite-only
registration, production rollback must keep the public edge unavailable until the Closed Alpha
boundary is restored; it must never silently reopen unrestricted registration.
