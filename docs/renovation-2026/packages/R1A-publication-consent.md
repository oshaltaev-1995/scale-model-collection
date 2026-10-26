# Package R1A — Publication Consent Fail-Closed Correction

**Run:** `R1A-20261026-01`

**State:** complete

**Package verdict:** `PASS`

**Programme verdict:** `PARTIAL`

**Schema/data/deploy changes:** none

## Objective

Close `AUD4-001` by making direct and correlated publication-consent checks enforce the same
fail-closed contract, then verify every current public or cross-account consumer in an isolated
PostgreSQL environment. No production incident or direct disclosure of the `location` value was
assumed.

## Included

- one authoritative required/optional-field contract for the correlated SQL predicate;
- optional `location` coverage and exact-empty scalar semantics matching the direct helper;
- central grant, omitted-field, stale-version, revoke, absent-field, and whitespace parity tests;
- two-account Follow suppression/restoration without deleting the durable relationship;
- legacy and Community Notification suppression, unread-count parity, and restoration without
  deleting the durable notification;
- consent gates for Community linked Collection/Item projections, discussion-report eligibility,
  and owner Exchange effective-public state;
- static audit plus affected-module regressions for Profile, public Collection/Item, Follow,
  Feed/Activity, Community, comments, mentions, Saved, Notifications, Messaging, Exchange,
  ShareLinks, and linked-object projections;
- R1A documentation and the owner-approved future UX principle PRD-18.

## Excluded

- deployment, production mutation, real-account inspection, or production migration;
- Guest Catalogue continuity (`R1B`), Catalogue role changes, Saved aggregation, or social/UI
  redesign;
- image generation, media publication, and unrelated frontend work;
- a new reason/copy contract for the owner-only Privacy overview.

## Corrected contract

1. Only the latest append-only consent event controls dissemination.
2. The event must be a `grant` for `PUBLIC_PROFILE_CONSENT_VERSION`.
3. It must cover every required field and every optional field whose value is populated.
4. For scalar optional fields, only `NULL` and exactly `""` are absent. Whitespace is data and
   requires consent.
5. Required and optional field names come from the legal constants; correlated rules fail closed
   if their optional-field mapping drifts.
6. Profile/account status, blocks, resource visibility, moderation, and audience remain additional
   consumer gates.
7. Suppression does not delete durable Follow, Saved, DM, Notification, or ShareLink records.

## Acceptance result

| Requirement | Result | Evidence |
|---|---|---|
| Every optional field has direct/correlated parity | `PASS` | Parameterized isolated PostgreSQL contract test derives fields from the legal constants. |
| Complete grant / missing populated field / stale version / revoke | `PASS` | Both direct and correlated checks agree; public profile is 200 only for the valid grant. |
| Absent optional field and scalar whitespace semantics | `PASS` | Missing absent field remains eligible; whitespace without consent is suppressed. |
| Hidden profile and disabled account | `PASS` | Existing lifecycle regression retained and run. |
| Two-account Follow suppression/restoration | `PASS` | Stored edge remains; target/state/effective IDs and DTO fail closed, then restore after re-grant. |
| Notification actor/owner suppression and Community unread parity | `PASS` | Stored rows remain unavailable, identity/source allowlists stay empty, unread/read-all exclude them, then restore. |
| Other public/cross-account consumers | `PASS` | Static call-site audit plus affected integration modules and full backend suite. |
| Ruff format/check and strict mypy | `PASS` | Isolated `make backend-check`; 168 source files checked by mypy. |
| Full backend pytest | `PASS` | 1741 passed, 4 environment-gated skips, 2 deprecation warnings. |
| Alembic current/head/check and security hygiene | `PASS` | Single head/current `20261023_0061`, no upgrade operations; dependency, secret, link, and diff checks passed. |
| Deployment | `NOT APPLICABLE` | Explicitly prohibited in R1A. |

## Consumer semantics preserved

- Follow/Saved records remain present as unavailable placeholders.
- DM history remains participant-private; lookup/start/send eligibility is suppressed.
- Notification rows remain recipient-owned; suppressed entries contain no actor/source identity.
- ShareLink bearer access remains independent; only its optional public owner summary is omitted.
- Community erased-author tombstones preserve permitted content without reviving identity.
- Reports, moderation evidence, account export, and relationship cleanup retain their separate
  private/legal semantics.

## Rollback

R1A has no schema or data migration. A normal Git revert of its commit restores the previous code
and tests. No production rollback exists because the package was not deployed.

## Next gate

Stop after R1A. `R1B — Guest Catalogue continuity` is the recommended next slice only after fresh
owner authorization; R1A does not start it.
