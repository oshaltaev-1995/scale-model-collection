# Scale Model Collection — Product Definition

## 1. Product Summary

Scale Model Collection is a private-by-default web application for people who collect scale models of transport. It replaces fragile spreadsheets with a structured record of each physical item while retaining the flexibility, notes, provenance, dates, and import/export behaviour that serious collectors need.

The MVP is a responsive RU/EN web application. It is not a global catalogue, marketplace, social network, billing platform, or AI identification service.

## 2. Target Users

Initial users are individual collectors who may organise collections by scale, manufacturer, geography, era, series, vehicle type, or theme. The product must serve mixed and specialist collections without treating one collector's spreadsheet or vocabulary as universal.

## 3. Core Product Concepts

### Collection

A user may have multiple collections. Exactly one is the default target for Quick Add, import, and wishlist conversion unless the user explicitly chooses another.

On onboarding, the application persists the default collection name in the selected registration locale: `My Collection` for English or `Моя коллекция` for Russian. It is ordinary user data after creation. Users may rename it and create further collections.

### CollectionItem

One `CollectionItem` represents one physical collectible and one ownership episode. Similar-looking items are allowed and must not be globally deduplicated. A personal item never requires a future catalogue link.

Condition is optional and uses stable codes: `mint`, `excellent`, `good`, `fair`, `poor`, `damaged`, `unknown`, and `other`. Restoration is not condition; it belongs to later history or a custom characteristic. Rarity/value classification is a user-defined category scoped to one collection, never a universal market score.

The user explicitly supplies only target collection and item name. Lifecycle defaults to `owned`; optional fields may be unknown or added later.

### Holding role

`holding_role` is independent of lifecycle:

- `collection` — currently part of the curated collection;
- `duplicate` — still owned, but held as duplicate, exchange stock, reserve, possible future sale, or another extra example.

An owned item can move between these roles without a sale, new acquisition, or new item. A duplicate remains in its selected collection and is not automatically a separate collection.

### Ownership lifecycle

The stable lifecycle values are `owned`, `sold`, `exchanged`, `gifted`, `lost`, and `disposed`.
`archived` is never a lifecycle value. Disposition kinds are `sale`, `exchange`, `gift`, `lost`,
`disposed`, and `other`; the last two both map to lifecycle `disposed`. Erroneous dispositions use
explicit void/correction rather than arbitrary lifecycle editing.

Reacquisition of the same physical object may create a new ownership episode in MVP.

### Archive and deletion

Archive is orthogonal to lifecycle and holding role. `archived_at` hides an item from normal active views without destroying its acquisition, packaging, valuations, disposition, custom history, photos, or relevant analytics.

Disposition never auto-archives. A terminal item remains visible in Former Items until the user explicitly archives it. Only terminal items (`sold`, `exchanged`, `gifted`, `lost`, or `disposed`) can be archived. Unarchive changes only visibility. Voiding the active disposition restores `owned`, restores the holding role recorded before disposition, and clears archive.

Normal removal after a real ownership outcome remains archive-first. An explicit `mistaken_entry`
correction is the sole exception: an owned curated or duplicate item enters the same 30-day
recoverable-deletion pipeline without a false disposition or archive. In both cases deletion is a
provisional soft delete followed by asynchronous purge, and nothing is automatically selected for
deletion. In-place recovery preserves stored visibility and share/Exchange intent, while every
surface independently reapplies its current eligibility, consent and revocation rules.

### Description and private notes

`description` describes the physical item. `private_notes` contains collector working notes, provenance, history, and comments. Both are private in MVP. Import/export keeps them distinct. `private_notes` must never become public automatically; any future publication of `description` requires explicit publication rules.

### Historical dates

Relevant production, acquisition, separately acquired packaging, disposition, valuation, and custom-event dates use a consistent representation where their precision is uncertain:

- `start`;
- `end`;
- `precision`: `exact_day`, `month`, `year`, `range`, `approximate`, or `unknown`;
- `display_text`.

Structured boundaries support sorting and analytics; display text preserves collector-friendly meaning.

### PackagingRecord

Packaging is history-preserving: an item may have multiple records. Presence is
`present | none | unknown`; only present packaging may additionally be classified as
`original | replacement | unknown` and `normal | damaged | unknown`.

A real packaging-state change appends a record; correction edits that event, and removal voids it.
Current packaging uses the latest non-void historical boundary with deterministic creation/ID ties.
Unknown-date events cannot outrank dated events. A general multi-component system is deferred.

### Valuation

Valuations form history. Incorrect entries are voided or superseded rather than silently erased. Current valuation is the latest valuation that is neither void nor superseded, ordered by valuation date and deterministic creation order, independently per currency.

Money is always an amount plus currency. Totals in different currencies remain separate; MVP has no automatic FX conversion.

### Timeline and CustomEvent

The timeline is a read model assembled from authoritative records:

- `Acquisition`;
- `PackagingRecord`;
- `Valuation[]`;
- `Disposition`;
- `CustomEvent[]`.

`CustomEvent` records restoration, repair, discovered defects, replaced parts, provenance notes, and collector-specific history that has no specialised entity. The product does not persist duplicate derived business-event rows as an alternative source of truth.

### WishlistItem

A wishlist entry is a desired model, not an owned physical item or lifecycle state. Only its name is required. Manufacturer/model/article/scale, desired variant/condition, private notes, low/normal/high priority, maximum desired price/currency, and a preferred target collection are optional. The target is a preference and may remain undecided.

Wishlist state is active, fulfilled, or dismissed. Fulfilment remains as provenance and links to exactly one created `CollectionItem`. Conversion is transactional and idempotent, uses a selected/still-valid preferred/default owned collection, and lets the user choose curated or duplicate holding role. Desired price, desired condition, and desired variant never become actual acquisition facts without separate confirmation.

### Post-MVP catalogue relationship

Platform P3.1 now allows a `CollectionItem` to optionally reference one global `CatalogueItem`. The
link is nullable, removable, and non-authoritative over personal item data. Catalogue never gates
physical-Item creation and never silently overwrites a user's fields. Catalogue tables, migration,
authenticated reference reads, and the compact Item-detail link are post-MVP platform scope; they do
not retroactively belong to the closed Collection MVP.

Platform P3.4 originally added an authenticated proposal workflow for missing Catalogue entries and
basic corrections. Renovation ADR-R1-001 supersedes that product policy: the global Catalogue is
centrally administered, so ordinary users and Catalogue Reviewers cannot create new contributions or
corrections. Historical proposals, evidence, outcomes, provenance and audit records remain intact;
only Owner/Admin may approve a still-pending historical proposal into canonical data. A Reviewer may
inspect delegated canonical evidence and reject an unsuitable historical contribution, but global
Catalogue media queues, readiness and history are read-only for that role. Only Owner/Admin changes
media review, selection, suitability or publication. None of these operations links or changes a
personal physical Item.

ADR-R2-002 permits Owner/Admin to publish one ready CatalogueItem image independently, without a
factory run or complete-cohort readiness. Manual and factory candidates share one rights-documented
CatalogueMedia workflow; technical approval is not publication, and every public image still needs
exact selection, suitability, derivatives and an explicit Owner checkpoint.

ADR-R2-004 lets Owner authorize a bounded selection of already prepared images with one command.
Every item still uses the same independent checkpoint and exact preview fingerprint; unchanged,
stale, blocked or failed members receive honest individual results. The batch cannot approve,
select, create suitability, publish a draft record or invoke the factory. Reviewer may inspect the
protected result read-only but cannot execute it.

PRD-15 requires R7 in the next accumulated release as a bounded provider-neutral preparation,
QA and recommendation integration. Render remains an explicit external or interactive handoff;
the production backend does not depend on a generator. R7 may register an exact, rights-qualified,
checksummed result as a normal CatalogueMedia candidate, but cannot approve, select, mark suitable
or publish it. Reviewer remains read/recommend only; Owner retains every product-effect media and
publication decision. Manual upload remains a complete equal fallback and continues to work during
provider or R7 failure. R7 implementation and its controlled non-production pilot require separate
bounded packages. Through corrected R7F/R7F.1, the typed foundation, registration, handoff,
rights/QA and protected recommendation/Owner review boundaries are independently accepted. R7G
locally adds deterministic no-write planning and exact durable cleanup/rollback without any
publication effect; independent acceptance is pending. The controlled R7H pilot and cumulative R7
acceptance remain separately authorized packages.

ADR-R2-005 makes Catalogue duplicate merge compatible with those publication workflows. Owner
chooses the survivor and executes an exact reviewed plan; Reviewer may compare and preview only.
Selections, suitability and publication history retain their original CatalogueItem identities.
Moving a duplicate's media never publishes it for the survivor, while an unchanged valid survivor
image remains available. Active Quick Publish or batch work blocks merge until resolved.

For authenticated personal collection views, PRD-04 requires display resolution in this order: a
ready personal primary/ordered photo, otherwise an eligible published Catalogue photograph or
prototype illustration as a truthfully indicated fallback, otherwise the placeholder. Item detail
quietly identifies a Catalogue fallback; ordinary list/search cards need not repeat the source.
Only an image with an explicit public-credit requirement renders its allowlisted attribution.
Internal illustration research, generation and rights provenance remains administrative. This is a
display lookup, not a copy into CollectionItem. A private-media load error is not absence, and no
private photo may enter public Catalogue DTOs. The full cross-surface implementation is R3.

## 4. Primary User Journeys

### Onboard and organise

Registration atomically creates a pending account and locale-named default collection; verification activates the account. The user may later rename it or create collections such as those organised by scale, series, geography, or theme, and can select a different default.

### Quick Add on mobile

The user selects a target collection or accepts the default, enters an item name, and saves. All other fields are optional. The flow must work comfortably on a phone without forcing taxonomy completion.

### Import an existing workbook

The user uploads an XLSX file, chooses a target collection (default preselected), maps columns, reviews parsed values and warnings, and approves an immutable preview. The approved import operation is applied exactly once and atomically in MVP where practical. Similar rows remain separate physical items.

### Document an item

The user can add optional identity data, structured/custom characteristics, description, private notes, acquisition, packaging, valuations, and original photos with generated derivatives.

### Manage duplicates

The user changes an owned item's holding role between curated collection and duplicate. Search, table, gallery, and analytics can include or exclude duplicates.

### Dispose, retain history, and archive

The user records sale, exchange, gift, loss, disposal, or another terminal outcome. The operation records disposition and lifecycle atomically and keeps the item in Former Items. Archive is a separate explicit action after disposition; deletion is explicit and recoverable before purge. Voiding a disposition restores ownership and the pre-disposition holding role without deleting history.

### Export portable data

The user requests a background export that can cover multiple collections. The ZIP contains a workbook, a manifest, and original accepted photos. Generated files may expire after a configurable period.

## 5. Collection Item UX Direction

An item page should expose:

- identity and optional characteristics;
- collection, lifecycle, holding role, and archive state;
- description and private notes with clear privacy language;
- acquisition and packaging;
- photo gallery;
- valuation history and current valuation;
- disposition;
- one assembled chronological timeline;
- explicit edit, void/correct, archive/restore, and delete actions.

User-visible history may include holding-role changes, but business truth remains in the specialised records.

## 6. Search, Views, and Analytics

Search, filter, table, and gallery must support multiple collections and the inclusion/exclusion of duplicates, disposed items, and archived items.

MVP analytics include:

- curated, duplicate, sold, exchanged, gifted, lost, disposed, and archived counts;
- acquisitions and spending by period, separated by currency;
- seller/source distribution and item counts;
- sales, exchanges, gifts where useful, and sale proceeds by period and currency;
- composition by model manufacturer, scale, vehicle type, value/rarity category, lifecycle, holding role, and collection;
- current valuation totals and valuation trends, separated by currency.

Analytics derive from canonical records. No manually maintained aggregate tables are required initially.

## 7. Privacy and Portability

Accounts, collections, financial data, seller/source data, notes, and photos are private by default. Private media uses protected storage and expiring access grants. The original accepted photo is retained until explicit deletion or a future approved policy, and portable exports include originals.

The product supports account/data export and controlled deletion. A full portable backup includes canonical data and original accepted photos; a separate readable XLSX presents one physical item per row without photos or internal identifiers. Backups expire under the backup-retention policy rather than being rewritten immediately for each deletion.

## 8. Languages and Mobile

RU and EN are supported from first implementation. Stable codes are stored in persistence/API contracts; labels are translated in the UI. User-entered text is not automatically translated.

Responsive mobile web is MVP. Quick Add, item view/edit, photo upload, search/filter, duplicates, lifecycle actions, and collection switching must be usable at phone widths with touch-friendly controls and no horizontal dependency for core workflows.

## 9. MVP Boundaries

MVP includes personal collection management, multiple collections, media, history, wishlist, import/export, analytics, security, and operational foundations described in `MVP_SCOPE.md`.

MVP excludes:

- AI;
- billing/subscriptions;
- global catalogue implementation;
- marketplace;
- community/social/chat features;
- native mobile applications;
- premature distributed infrastructure.

## 10. Launch Policy

An invite-only private beta may operate before full external legal review when the documented security and operational gates pass. Qualified legal/privacy review is required before public or commercial launch. Internal MVP recovery targets are not public SLA promises.

## 11. Product Non-Negotiables

- Physical items, not catalogue releases, are the authoritative personal records.
- Multiple legitimate similar items are preserved.
- One default collection always exists per active user.
- Holding role, ownership lifecycle, and archive remain separate concepts.
- Private notes never become public automatically.
- Historical and financial records are corrected explicitly, not silently destroyed.
- Different currencies are never combined without an approved FX source.
- The assembled timeline never becomes a second business authority.
- User originals remain portable.
- Mobile and RU/EN are first-class MVP requirements.

## 12. Approved Pre-production Extension (2026-10-05)

The owner has approved a bounded post-MVP, pre-production extension for private one-to-one
messaging and explicit exchange intent on eligible physical Items. It includes unread state,
blocking, minimal-evidence reporting, public discovery of currently eligible offer rows, and an
optional lifecycle-safe exchange context on a message. It is one OFF-by-default Closed-Alpha
capability.

This decision does not retroactively add chat or trading to the closed Collection MVP and does not
authorize a marketplace, sales, payments, reservations, settlement, shipment, ratings, disputes,
attachments, group chat, realtime transport, or Wishlist matching. Full scope, erasure policy,
data lifecycle closure, Account Data Export 1.0 and portable Exchange-intent behavior are recorded
in [`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`](PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md).
90-day post-resolution moderation-evidence retention, activation rules, and package order are
canonical in
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).

C2 closes this extension as **implementation complete / production activation pending**. The
feature remains OFF by default and contextual to the physical collection; disabling it hides and
blocks interaction without deleting user data or removing privacy/safety access. Production and
Closed Alpha have not started. See
[`PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`](PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md).
