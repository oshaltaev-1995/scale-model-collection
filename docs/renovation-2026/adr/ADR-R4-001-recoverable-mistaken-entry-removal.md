# ADR-R4-001 — Recoverable Mistaken-entry Removal

**Status:** `ACCEPTED — OWNER APPROVED FOR R4B`

**Proposal date:** 2026-10-30

**Package:** R4A source discovery; Owner decision adopted by R4B

**Implementation:** corrected R4B/R4B.1–R4B.3 independently accepted at
`137776238ab4e5b88c3a98e57994c406ca7a5776`; future-tense statements below preserve the
decision-time contract rather than implying the policy is still unimplemented

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Context

OMA VERSTAS currently distinguishes four independent facts about a physical `CollectionItem`:

- ownership lifecycle: `owned`, then an optional terminal outcome such as `sold` or `gifted`;
- holding role while owned: curated `collection` or `duplicate`;
- archive visibility, which is allowed only for a terminal item;
- recoverable deletion, which currently requires an archived terminal item.

This is internally consistent for a real model that left the collection. It is not a truthful way
to correct a record that was added by mistake while the collector still owns no corresponding
physical object. The current API would force the collector to invent a disposition and then
archive it before the existing 30-day Recently Deleted flow becomes available.

The present constraints and commands are authoritative until a later package adopts a decision:

- `CollectionItem` permits archive only when lifecycle is not `owned` and permits deletion only
  when `archived_at` is present (`models.py`, `CollectionItem`, lines 2759–2887);
- disposition atomically appends a `Disposition` and changes lifecycle, but does not archive
  (`api/history.py`, `dispose_item`, lines 499–568);
- void restores `owned`, the recorded prior holding role and active visibility while preserving the
  voided row (`void_disposition`, lines 569–611);
- archive/unarchive change visibility only and require a terminal item (lines 613–667);
- soft delete sets `deleted_at`, `purge_after = now + 30 days`, and an exact-generation durable
  purge job in one transaction (lines 669–718);
- restore cancels only that queued/retry purge generation and clears deletion before the deadline
  (lines 721–765);
- the worker revalidates owner, item and deletion generation, waits for media processing to settle,
  removes exact media objects, then re-locks and deletes the aggregate (`jobs.py`,
  `_purge_collection_item`, lines 1202–1288).

No current entity represents a transfer of ownership between accounts or an atomic multi-item
exchange. `CollectionItemExchangeOffer` is durable offer intent and a `Disposition(kind=exchange)`
is one item's outcome. The `transfers.py` module is import/export/Portable transfer, not physical
ownership transfer.

## Decision

Adopt a **narrow policy exception on the existing recoverable-deletion pipeline** for an explicit
collector command `mistaken_entry`. The Owner approved this option for R4B on 2026-10-30. R4A
remains a documentation-only historical checkpoint; implementation and runtime evidence belong to
R4B and do not imply deployment or production testing.

The command would:

1. require the authenticated owner and lock the exact active `CollectionItem`;
2. require lifecycle `owned`, either holding role, no existing deletion and an explicit
   `mistaken_entry` purpose;
3. set the existing `deleted_at` and `purge_after`, enqueue the existing exact-generation purge job
   and write an audit record in the same transaction;
4. create no `Disposition`, lifecycle value, acquisition, financial event, other user's item or
   synthetic transfer;
5. retain the same UUID and every dependent record during the 30-day recovery window;
6. restore that same owned item and prior holding role if recovery succeeds before the deadline;
7. use the existing purge boundary after the deadline.

The existing terminal path remains unchanged: a real outcome is recorded as a disposition, the
terminal item remains in Former Items, archive is explicit, and only then may the collector remove
that historical record into Recently Deleted.

### Database invariant

The constraint admits exactly three coherent states:

1. active: `deleted_at IS NULL AND purge_after IS NULL`;
2. terminal removal: both deletion timestamps are present, lifecycle is terminal and
   `archived_at IS NOT NULL`;
3. mistaken-entry removal: both deletion timestamps are present, lifecycle is `owned` and
   `archived_at IS NULL`.

The existing archive constraint remains unchanged. An owned item does not become archived merely
to satisfy deletion. Mixed timestamp states, deleted-owned-and-archived state, and deleted-terminal-
but-active state remain invalid.

This requires one additive/replacement check-constraint migration. It requires no new
lifecycle enum, no backfill and no generic event store.

## Owner-approved policy details

1. Option A is authoritative: an owned curated or duplicate item may enter the existing 30-day
   recovery pipeline only through an explicit `mistaken_entry` command. It is not archived and no
   disposition is fabricated.
2. In-place restore preserves stored visibility and ShareLink/Exchange intent. Each public,
   capability-share and Exchange surface independently reapplies its own current eligibility,
   consent and revocation rules; restore creates no permission and cannot revive revoked or invalid
   authority. The collector is warned before removal that still-valid surfaces may become available
   again after restore.
3. Existing operational audit is sufficient. R4B adds neither a removal ledger nor a generic event
   store or collector-visible removal timeline.
4. Server Portable import of a valid deleted row creates a private copy with new identifiers and one
   fresh 30-day deletion generation plus its exact purge job. Source deletion timestamps are
   evidence, not the effective deadline of the new copy.
5. Local/offline deletion remains immediate in R4B and must say so truthfully. Local recovery needs
   a separate Owner decision; R4B does not claim server/local parity or close the whole R4 programme.

## Alternatives considered

### A. Explicit deletion-policy exception — recommended

Reuse `deleted_at`, `purge_after`, the exact purge generation, Recently Deleted and restore. Record
the explicit purpose in the command/audit metadata; infer the active deletion branch from coherent
domain state while the row exists.

Benefits:

- corrects the mistake without inventing a business outcome;
- preserves UUID, children, photos and current recovery machinery;
- makes the smallest domain/schema/API change;
- retains existing list, Analytics, public/share and worker fail-closed predicates.

Costs:

- the deletion invariant becomes a two-purpose policy rather than archive-only;
- the ordinary item timeline still does not project archive/delete/restore audit events;
- Portable restore of a deleted row needs an explicit safe generation policy before compatibility
  can be claimed.

### B. Dedicated `CollectionItemRemoval` ledger — viable only if durable user-visible chronology is required

Append an exact removal/restoration record with purpose, generation and timestamps, while still
using the existing deletion fields and purge job.

Benefits: strong durable chronology and explicit idempotency identity after restoration.

Costs: a new table, DTOs, migration, queries and purge/history policy for a single narrow
correction; it overlaps the existing audit/deletion generation and is not justified merely to make
the command work. Choose this only if the Owner requires removal/restore to remain a first-class
collector-visible event after restoration or permanent purge.

### C. New lifecycle value or fabricated disposition — rejected

Values such as `mistake`, `deleted` or an `other` disposition would mix data-entry correction with
physical ownership history, distort Analytics and make a false historical claim. `CustomEvent` is
also explicitly non-authoritative when a specialized operation exists.

### D. Allow archive while owned — rejected

This would weaken a stable invariant across lists, Analytics, public/share eligibility and existing
UX merely to reach deletion. Archive means retained terminal history, not an intermediate delete
flag.

### E. Immediate hard delete — rejected

This discards the approved recovery window, races with media cleanup, destroys meaningful history
and creates a materially different privacy/reliability boundary.

## Transition contract

| Starting state                               | Command                                  | Proposed result                                                             | History truth                                                    |
| -------------------------------------------- | ---------------------------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| owned + curated                              | Remove → Added by mistake                | same UUID in Recently Deleted for 30 days                                   | no disposition; audit records correction purpose                 |
| owned + duplicate                            | Remove → Added by mistake                | same behavior; role remains `duplicate`                                     | no disposition; role is restored unchanged                       |
| owned + meaningful acquisition/media/history | same command after explicit warning      | children retained until purge; same recovery                                | existing facts are not rewritten or converted into a disposition |
| terminal + active                            | Record already represents a real outcome | remain in Former Items; offer Archive                                       | existing active disposition remains authoritative                |
| terminal + archived                          | Delete                                   | unchanged current 30-day removal                                            | disposition/archive truth remains intact                         |
| recoverably deleted, before deadline         | Restore                                  | same UUID and dependent state return                                        | no new acquisition/disposition; audit restoration                |
| recoverably deleted, deadline passed         | Restore                                  | conflict; worker owns the due purge boundary                                | no silent deadline extension                                     |
| owned + active disposition race              | row lock orders commands                 | first committed valid transition wins; later incompatible command conflicts | never both mistaken removal and a new disposition                |

### Repeat and concurrency semantics

- The server, not the UI, validates the command purpose and starting state.
- Lifecycle, holding-role, archive, remove and restore commands serialize on the exact item row.
- A repeated remove for the same already-deleted generation and purpose should return the current
  deleted representation without enqueueing another job. A different purpose or stale generation
  returns `409`.
- Restore is bound to the current deletion generation. A stale client may not restore a later
  removal. The existing endpoint does not currently accept an expected generation; the first
  implementation slice should add an exact optimistic token or equivalent request contract rather
  than relying on a browser snapshot alone.
- Disposition-first makes mistaken removal invalid; mistaken-removal-first makes ordinary item
  mutations unavailable until restoration. No command is automatically broadened or replayed on a
  new fingerprint.
- A purge that observes restore or a different deletion generation remains an idempotent no-op.

## Recovery and compatibility consequences

### Identity, children and money

Restore preserves the same `CollectionItem.id`. Acquisition, packaging, valuations, Tags,
characteristics, private notes, Catalogue linkage, media and stored Exchange intent remain attached
during recovery. No amount/currency or purchase-only Analytics fact is synthesized. Permanent purge
uses existing cascades; the fulfilled Wishlist link is intentionally set to null while the
fulfilled Wishlist state survives.

### Lists and Analytics

Current owner list/search, Navigator and Analytics already exclude every row with
`deleted_at IS NOT NULL`. Recently Deleted is the explicit owner-only view. Clearing deletion on
restore naturally returns an owned item to its prior curated/duplicate population. This behavior
must be regression-tested for one, selected and All owned Collection scopes; it is not newly proven
by this ADR.

### Media and Catalogue fallback

Private originals/derivatives remain owner-scoped and retained through the 30-day window. Purge
deletes exact media objects before the database aggregate. Restore must preserve primary/order and
the existing private-photo → eligible Catalogue image → placeholder resolver. No Catalogue media is
copied and no rights/publication state changes.

### Public, share and Exchange projections

Current projections fail closed while an item is archived or deleted. Stored ShareLink and
Exchange-offer intent are not themselves a new consent grant. Restoring the exact owned mistaken
entry would, under current predicates, make its previously public/share/offer state eligible again
when all other current gates still pass.

Restore preserves stored state and intent, with a visible warning before removal. Effective access
is still derived separately: public pages apply public-profile/visibility policy, ShareLinks apply
their capability and revocation policy, and Exchange applies its own consent/eligibility policy.
No surface inherits another surface's prerequisites, and restore never mints a new grant.

### Portable ZIP v1.3 and local/offline

Portable export currently includes soft-deleted server rows and their timestamps. Server Portable
restore copies those fields to new IDs but does not enqueue a corresponding purge job. Copying an
old deadline without a job is not a complete recovery contract. The approved server policy imports
a valid deleted row into a **fresh 30-day recovery generation with a new exact purge job**,
preserving its coherent owned-versus-terminal state and trustworthy source evidence but not a stale
wall-clock deadline. Legacy evidence that cannot establish a purpose remains unknown and is never
relabelled as `mistaken_entry`.

The local IndexedDB model has lifecycle/holding strings but no archive, Recently Deleted,
background purge or recovery state. Local delete removes photos and the item immediately. Portable
local import retains the source JSON as `portableSource`, but it presents imported rows as ordinary
local items. R4 must not claim server/local parity or add synchronization. The recommended first
slice keeps the local behavior explicitly separate and warns before immediate local deletion;
recoverable local removal is a later separately approved storage/UX decision.

Historical Portable formats and `issue_number` remain supported. No mass rewrite or backfill is
proposed.

## Collector interaction proposal

Use one primary action, **Remove / Убрать**, followed by a truthful choice:

- **I no longer own this model / Модель больше не у меня** — opens the existing sale, exchange,
  gift, loss or disposal flow; the record stays in Former Items and may later be archived.
- **I added it by mistake / Я добавил модель по ошибке** — explains the 30-day recovery deadline
  and dependent data that will be permanently removed after it; confirms recoverable correction.

Existing terminal items use **Archive / В архив**, then **Delete / Удалить** with the established
deadline. Recently Deleted uses **Restore / Восстановить**. A wrong real-world outcome uses
**Correct disposition / Исправить событие**, not deletion.

Internal lifecycle codes, UUIDs, purge jobs and deletion generations remain outside ordinary copy.
Material loss, public/share/offer reappearance on restore, and the recovery deadline stay visible;
they are not hidden behind help text.

## Consequences

Option A supplies the smallest truthful vertical slice and reuses almost all current mechanisms. It
does not solve a general transaction/exchange system, cross-account transfer, local recovery or
broad R6 presentation work. R4B must still pass its isolated implementation gates and independent
acceptance; production remains unchanged and `NOT TESTED` under OPS-01.
