# Platform P5.2 — Activity Model

Status: **CLOSED**

## Purpose

P5.2 introduces the smallest durable social-event boundary that P5.3 Feed and P5.6 feed privacy
enforcement can consume. A `SocialActivity` is an append-oriented candidate for later social
presentation. It is not the authoritative Collection, Item, Catalogue, audit, notification, or
Feed record.

No public Activity API, Activity page, Feed, notification, email, reaction, bookmark, comment, or
moderation feature is part of this package.

## Reconciliation

The repository already had several event-like concepts, none of which is social Activity:

- Item lifecycle/history and `CustomEvent` are private ownership history;
- `AuditEvent` is private operational/security evidence;
- `CatalogueContribution` retains proposal and review workflow state;
- `BackgroundJob` is delivery/runtime infrastructure;
- `PublicProfileFollow` is private social preference and future Feed input.

Those boundaries remain unchanged. Social Activity is a separate, safe aggregate.

## Actor

The actor is an active `PublicProfile`, never a raw User identity. Emission additionally requires
the profile owner account to be active and not deleted. An action by an account with no active
PublicProfile still completes normally but creates no social Activity. P5.2 never creates or
activates a profile.

Profile deactivation or account disable makes existing Activities currently ineligible without
rewriting them. Reactivation can restore eligibility only for a still-current publication epoch
and still-public subject.

## Initial Activity vocabulary

P5.2 implements exactly:

- `collection_published` for an explicit Collection `private -> public` transition;
- `item_published` for an explicit CollectionItem `private -> public` transition;
- `catalogue_contribution_published` when an approved contribution becomes canonical shared
  Catalogue knowledge and its contributor has an active public identity.

Items are created private, so P5.2 does not invent `public_item_added`. Public-content update
Activity is deferred to avoid noisy or privacy-sensitive diff semantics. Collection milestones are
deferred because no milestone domain exists. Follow, ShareLink, Wishlist, Media, profile setup,
archive/delete, and privacy-reduction actions create no Activity.

## Trusted emission and transaction semantics

There is no client `POST /activities` operation. Trusted existing domain transitions invoke the
Activity service inside their current database transaction:

- the owner visibility commands record publication or retire the prior publication epoch;
- Catalogue approval records contribution Activity after canonical mutation and provenance
  assertions succeed.

Activity failure rolls back the containing publication/approval transaction. Durable unique
idempotency keys bind Collection/Item Activity to the optimistic visibility mutation input and
Catalogue Activity to the contribution ID. Existing row locks plus the unique constraint prevent
retry/race duplication. Replaying an already-approved contribution does not retroactively create
Activity if the contributor had no active profile at original approval time.

## Subject and snapshot

Each row has exactly one constrained subject shape:

- a Collection;
- a CollectionItem; or
- a CatalogueContribution plus its resulting CatalogueItem.

Explicit foreign keys preserve referential integrity. The immutable snapshot contains only a
bounded `subject_title`, plus `missing_item | correction` context for a contribution. It contains
no general JSON and no private parent identity. Collection/Item deletion and permanent profile
deletion cascade the internal social row rather than leave an orphan.

Snapshots never contain acquisition price, seller/source/contact, valuation, totals, private
notes, lifecycle notes, Tags, custom characteristics, Wishlist state, personal Media, ShareLink
credentials/state, email, account identifiers, reviewer identity, evidence payload, audit data, or
job metadata. Shared media URLs are not snapshotted; a future Feed must resolve currently approved
Catalogue media through the existing safe projector.

## Publication withdrawal and re-publication

`retired_at` is the durable publication-epoch boundary:

1. `private -> public` may append a new Activity;
2. `public -> private` retires every unretired Activity for that subject in the same transaction;
3. `private -> public` again may append a new Activity with a new mutation idempotency key;
4. retired Activities remain ineligible permanently, so the old event cannot silently resurface.

Profile/account gating or archive/restore does not retire or create an epoch. Those are current
eligibility gates, not new publication intent. Profile reactivation therefore never emits duplicate
Activity.

## Current eligibility policy

Row existence is never evidence that content is public. The internal Activity policy requires:

- an unretired Activity;
- active actor PublicProfile and active, non-deleted owner account;
- a Collection still public and unarchived, owned by the actor; or
- an Item still public, unarchived and not recoverably deleted, owned by the actor; or
- an approved contribution still associated with its current unmerged resulting CatalogueItem and
  contributed by the actor owner.

The bounded `list_effective_activities_for_actor_profiles(...)` query provides chronological
`created_at DESC, id ASC` candidates and cursor primitives for P5.3. It does not apply Follow/viewer
composition, ranking, or expose an HTTP endpoint. P5.3 must combine it with the P5.1 effective
follow boundary; P5.6 must audit all viewer/subject privacy enforcement.

## Contribution credit

Only successful first-time approval emits. Pending, rejected, withdrawn, duplicate, conflicted,
stale, failed, and replayed approval attempts do not. The actor is the contributor PublicProfile,
not the reviewer or mutation service. The snapshot includes only the resulting Catalogue display
name and safe contribution kind.

## Historical data and portability

Migration `20260921_0028` is additive and creates zero rows. Existing public resources,
contributions, follows, or manual data are not interpreted as historical social intent, so there is
no Activity backfill. Activity export is deferred; the current Collection portability contract does
not export account-level social state.

## Security

- clients cannot manufacture or spoof Activity or actor identity;
- private actions have no Activity emission path;
- snapshots are structurally bounded scalar columns, not private DTOs or arbitrary payloads;
- privacy withdrawal durably retires the old publication epoch;
- actor and subject lifecycle are re-evaluated for every effective query;
- Follow is not authorization and Activity existence is not authorization;
- no private Media, ShareLink credential, reviewer identity, or ownership fact is stored;
- unique idempotency and foreign-key constraints are database enforced.

## Verification

Coverage proves safe publication, no-profile/inactive-profile suppression, repeat-safe emission,
withdrawal retirement, re-publication without stale resurrection, profile/account/archive/delete
eligibility, safe snapshots, silent ShareLink and Follow operations, contribution state gating,
reviewer exclusion, schema constraints, fresh/current upgrade, downgrade/re-upgrade, one Alembic
head, and no backfill.

## Boundaries and deferred work

P5.3 owns Feed composition and user-facing rendering. P5.6 owns the integrated Feed privacy audit.
Public-content update selection, real collection milestones, Feed ranking, follower composition,
Activity export/erasure refinement, reactions, bookmarks, notifications, comments, and moderation
remain deferred. P5.2 starts none of them.
