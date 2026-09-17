# Platform P6.7 — Moderation Roles

## Purpose and authoritative requirement

P6.7 establishes the smallest private least-privilege capability that the later P6.8 moderation
queue can authorize. The authoritative roadmap requires:

> Define narrow moderation permissions.
>
> Possible roles:
>
> - user;
> - moderator;
> - admin.
>
> Keep moderation powers explicit and auditable.
>
> Do not grant broad database-like access through the UI.

Repository reconciliation found ordinary authenticated Users, optional public `PublicProfile`
identity, the narrow `is_catalogue_reviewer` capability and host/operator-only maintenance flows.
It found no platform-admin/community-moderator model and no suitable generic role framework.
Community moderation support was therefore missing, not conflicting.

## Capability and persistence

P6.7 adds the single vocabulary `community_moderator` as
`User.is_community_moderator BOOLEAN NOT NULL DEFAULT FALSE`. A second direct flag is appropriate
because the repository already uses explicit narrow User capabilities, the current product needs
one orthogonal permission and a generic Role/Permission/Group matrix would add unused policy
surface.

The flag belongs to private account identity, never PublicProfile. Effective capability is derived
on every request as:

- stored flag is true;
- User status is active;
- User is not deleted.

No mutable effective value is stored. Account disable suppresses capability immediately while
preserving the flag; account restoration restores it unless separately revoked. Revocation sets the
flag false. Permanent User deletion removes the capability with the User row. A missing, active or
inactive PublicProfile produces the same moderation result.

Migration `20260930_0037` is additive and performs no backfill. Existing/new Users remain ordinary
by default, and existing Catalogue reviewer state is unchanged.

## Reviewer separation and least privilege

Catalogue review and community moderation are orthogonal. Reviewer-only, moderator-only, neither
and both combinations are all supported and tested. Neither flag implies the other. Comment
authorship, Item ownership, report submission and report volume confer no capability.

The capability grants only the ability to pass the future server-side moderation requirement. It
does not grant private Collection/Item/Media access, ShareLink access, account/private-owner state,
foreign Comment edit/delete, Report evidence or queue access. Moderators remain ordinary users on
all existing endpoints and receive no public badge, styling, directory, Activity, Feed entry,
Notification or email.

## Authorization and self projection

`can_moderate_community()` owns the live policy. `CommunityModeratorAuth` and
`CommunityModeratorUnsafeAuth` compose it with the established authenticated read and unsafe
request boundaries; future P6.8 endpoints must reuse them rather than inspect flags in controllers.
The dependency fails authenticated non-moderators with a non-disclosing forbidden result, while
anonymous callers fail at normal authentication.

`GET /api/v1/moderation/capabilities` is authenticated and self-only. Its complete DTO is:

```json
{"can_moderate_community": false}
```

It accepts no User ID and exposes no email, assignment metadata, reviewer state or other account
field. No moderation page/navigation is added before P6.8.

## Provisioning and audit boundary

The repository has no approved platform-admin role-management surface. P6.7 therefore exposes no
grant/revoke API and no User can self-escalate. Initial provisioning is a controlled trusted-operator
database change against a specifically verified User row; granting sets
`is_community_moderator = true`, and revocation sets it false. Production procedure must record the
operator, target, reason and time in the controlled change system. P6.7 does not fabricate an
application AuditEvent because the application performs no assignment mutation. No manual
development User is promoted.

## Security and package boundaries

Public/profile/Item/Comment/Follow/Feed/Like/Saved/Notification/Report-state DTOs expose no
moderation field. Session-derived identity and live database-backed User loading prevent client
role spoofing and indefinite privilege caching. There is no arbitrary-user capability lookup,
moderator list, role mutation, Report reader, evidence projection, queue, count, content action,
profile/account sanction, private-Media grant or ShareLink bypass.

P6.8 owns the moderation queue, safe Report projection and explicit audited actions. P6.9 owns
abuse/spam/blocking/sanction policy. P6.10 owns notification worker delivery. None was started by
P6.7.

## Verification and closure

Focused tests cover default false, the full reviewer/moderator matrix, active/disabled/restored/
revoked/deleted account behavior, no-profile and inactive-profile independence, self-only capability
projection, anonymous/ordinary authorization failures, absent role-management/queue routes, foreign
Comment and private Collection denial, no Report access, and public DTO non-disclosure. Migration
coverage verifies previous-head upgrade, default false/no backfill, reviewer preservation, User
deletion, downgrade and re-upgrade.

The full repository closure gates pass with 459 backend tests plus the expected normal-suite
Mailpit skip, the separate Mailpit test, 239 frontend tests and 102 Playwright scenarios. Ruff
format/check, strict MyPy, frontend format/lint, 1,736/1,736 EN/RU parity, localized production
builds, Markdown links, diff whitespace, dependency audits and Alembic schema parity pass. The
production npm tree and Python dependencies have no known vulnerability; three unchanged Angular
toolchain-only development advisories remain outside the runtime dependency tree.

The single Alembic head is `20260930_0037`. The additive migration leaves manual data unchanged:
990 CatalogueItems, 990 SourceLinks, 161 CollectionItems, 9 private Media, 260 CatalogueMedia (177
approved prototype illustrations), 750 derivatives, 4,829 assertions, 3 Collections and 2 Users.
One existing manual Catalogue reviewer remains unchanged; PublicProfiles, social/discussion state,
Notifications, explicit NotificationPreferences, Mentions and Reports remain zero, and the manual
community-moderator count is zero before and after. P6.7 is CLOSED. The next package is P6.8 —
Moderation queue; it was not started.
