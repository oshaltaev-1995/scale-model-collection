# Closed Alpha access control

**Package:** ALPHA-1 + ROLE-1

**Date:** 2026-10-16
**Current production state (2026-11-17):** release
`2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, schema `20261117_0080`, admits registration without an
invitation (`SMC_REGISTRATION_INVITE_ONLY=false`). Email verification, current-document checks,
private defaults and independent Community/Messaging/Exchange gates remain enforced. New accounts
have ordinary participation and no privileged role. See the
[Pass 2 deployment report](renovation-2026/reports/2026-11-17-RKN-OPEN-SHOWCASE-PASS2.md).

**Historical production state (2026-10-18):** the verified inbound privacy-contact and deployment gates passed;
Community and Messaging/Exchange are active for invited Closed Alpha participants. The paired
fail-closed activation/rollback contract below remains authoritative.

## Boundary

`SMC_CLOSED_ALPHA_ENFORCED=true` requires an active `closed_alpha_participant` account for
protected social operations. Candidate admission is governed by `SMC_REGISTRATION_INVITE_ONLY`,
which defaults to `true` in production. An explicit `false` admits new accounts without an
invitation. New accounts remain pending until email verification and start with ordinary
participation, a private default Collection and no public profile or privileged role. Community routes additionally
require `SMC_COMMUNITY_NETWORK_ENABLED=true`; Messaging/Exchange routes additionally require
`SMC_MESSAGING_EXCHANGE_ENABLED=true`. Both product flags remain true in the approved
production configuration; `SMC_CLOSED_ALPHA_ENFORCED=true` remains enforced.

Open registration was exercised on the isolated web stand and in the controlled production
RU/EN email-confirmation journeys of 2026-11-17. With both `SMC_CLOSED_ALPHA_ENFORCED=true`
and `SMC_REGISTRATION_INVITE_ONLY=false`, verified new collectors have ordinary participant
access, including the existing Profile settings and their own collection operations. The ordinary
participant flag is not Owner, Reviewer or Moderator authority. An invitation is still recognized
by the normal registration path when present. Visiting a verification URL does not verify an
account; an explicit CSRF-protected POST does. The stored account and receipts survive return to
invite-only mode.

When enforcement is active, protected social operations also require evidence that the account
accepted the current Terms and acknowledged the current Privacy Policy. New registrations write
that evidence transactionally; existing accounts must confirm both current documents in Account
settings. This is independent from optional public-profile dissemination consent.

Invitations are single-use database records keyed by a domain-separated HMAC of the normalized
email. The address and any invitation secret are not stored in Git or returned by the API.
With invite-only admission enabled, an uninvited registration returns the same generic
accepted response as a duplicate or successful request. Returning to invite-only admission
preserves existing accounts and their participation. Existing accounts receive no participation
or role capability automatically.
Rotating the HMAC source secret intentionally invalidates unused invitations; the operator must
reissue those bounded entries after such a rotation.

## Application capabilities

| Persona     | Persisted capability                                                                                |
| ----------- | --------------------------------------------------------------------------------------------------- |
| Owner/Admin | `is_owner_admin=true`; implies participant, Catalogue review and Community moderation authorization |
| Moderator   | explicit participant + `is_catalogue_reviewer=true` + `is_community_moderator=true`                 |
| User        | explicit `closed_alpha_participant=true`                                                            |
| Guest       | no persisted role                                                                                   |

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

## Historical controlled-alpha matrix (2026-10-18/19)

- the permanent Owner/Admin, one Moderator + Catalogue Reviewer and two ordinary users completed
  normal invitation registration and email verification; an anonymous guest supplies the fifth
  authorization persona;
- the owner-controlled cross-account matrix exercised publication, Community, direct messaging,
  Exchange, block/report and moderation behavior in production; the 2026-10-19 two-session replay
  verified block→unblock without reload, bidirectional message persistence, A17 withdraw/relist
  persistence and Exchange availability after unblock. Protected evidence is retained with release
  `8438335785ad644f62bb283346b40ca1ae581656`;
- broader external invitations still require resolution of the remaining RELEASE-LEGAL/P7.19
  jurisdiction and qualified-review items.

The permanent verified Owner/Admin assignment is complete. The minimal `/admin` surface is
documented in [`CLOSED_ALPHA_ADMIN_PANEL.md`](CLOSED_ALPHA_ADMIN_PANEL.md). The production domain
mailbox is operational and monitored; its contract remains in
[`PRODUCTION_DOMAIN_MAILBOX.md`](PRODUCTION_DOMAIN_MAILBOX.md). Deployment of the legal `0053`
migration and the admin release is tracked by the current P7.19 release evidence rather than being
treated as a social-feature activation.

The original production rollout admitted explicitly invited Closed Alpha users and did not
complete RELEASE-LEGAL or P7.19. The open-registration switch is separate from the authorization
for a production change. Invitation creation does not create an account, set a password or send a
message; an invitee completes normal browser registration and email verification.

## Historical 0052/0053 rollback floor

Migrations `20261016_0052` and `20261017_0053` are additive; `0053` has an explicit downgrade to
`0052`. The previous runtime intentionally refuses a newer exact schema revision. Rollback therefore
stops candidate API/worker processes, treats schema downgrade as a separate operator decision, and
only then restores the previous image. Because that previous public release predates invite-only
registration, production rollback must keep the public edge unavailable until the Closed Alpha
boundary is restored; it must never silently reopen unrestricted registration.

## Current 0080 recovery boundary

The previous backend expects `20261116_0079` and rejects `0080` at readiness. Prefer closing new
admissions with the existing invitation-only flag or withholding selected photos by setting the
affected Collection to `catalogue_only`, preserving ordinary accounts and private media. A reviewed
`0080` downgrade removes the new showcase selections/modes and requires explicit photo selection
again after re-upgrade. A full database restore requires separately approved replacement targets;
it must not erase signups or edits made after the backup boundary as an ordinary application rollback.
