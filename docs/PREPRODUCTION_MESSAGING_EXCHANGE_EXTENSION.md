# Pre-production Product Extension — Private Messaging & Exchange Fund

**Decision date:** 2026-10-05

**Status:** CLOSED / implementation complete / production activation pending (C2 closed 2026-10-06)

## 1. Purpose and authority

This document is the canonical product and architecture boundary for a bounded pre-production
extension: private one-to-one messaging, owner-declared exchange intent on physical collection
items, public discovery of currently eligible exchange offers, and an optional exchange-offer
context on a direct message.

The amendment uses available development capacity before first production activation while the
externally activated parts of Platform Phase 7 remain pending. It does not reopen Platform Phase 6,
rewrite the closed Collection MVP boundary, or authorize a marketplace. The source-of-truth
documents retain their normal authority: `MVP_SCOPE.md` for delivery boundaries,
`DOMAIN_MODEL.md` for names and invariants, `SECURITY.md` for controls, and
`PLATFORM_MASTER_ROADMAP.md` for sequence. This document is the canonical detail for this
extension and those broader documents link here rather than duplicate the full specification.

## 2. Approved product boundary

The extension includes only:

- private plaintext direct messaging between exactly two collectors;
- unread/read state for each participant;
- user blocking, message reporting, and bounded abuse controls;
- owner-declared exchange intent on an owned physical `CollectionItem`;
- public exchange discovery derived only from offers whose current resources remain publicly
  eligible;
- a message entry point from an eligible offer and one optional typed exchange-offer context on a
  direct message;
- a single small-Closed-Alpha activation capability, OFF by default.

This extension explicitly excludes:

- sale listings, prices, checkout, payments, escrow, orders, shipping, auctions, settlement,
  reservations, ratings, reputation, disputes, and transactional exchange workflow;
- attachments, group chat, edit, unsend, user deletion of individual messages or conversations,
  typing indicators, presence, voice, and video;
- WebSocket, Server-Sent Events, Redis, RabbitMQ, another broker, a messaging microservice, or a
  generalized role/permission system;
- Wishlist matching, fuzzy matching, inferred wants, and automatic partner recommendations;
- a broad moderator conversation browser or access to private collection data.

Full trading and marketplace work remains a post-alpha direction that requires a separate product,
legal, moderation, and architecture decision.

## 3. Messaging model

### 3.1 Fixed one-to-one conversation

`DirectConversation` is a canonical pair of two participant slots, not a generic group-participant
model. While both accounts are live, there is at most one conversation for the unordered User pair.
Each slot is immutable after conversation creation and initially links to one active User. The slot,
not a permanent live User foreign key on each message, is the durable authorship boundary needed
for account erasure.

Only a current participant may read the conversation and its messages. Conversation creation and
sending require both participants to be active, not deleted, and unblocked in both directions.
History remains readable to a surviving participant after a block or participant erasure, but no
new message may be sent when either participant is blocked, inactive, deleted, or erased.

### 3.2 Messages and unread state

`DirectMessage` is immutable plaintext with a required, bounded body, a conversation-local
monotonic sequence, creation time, and an immutable `sender_slot`. A caller-supplied
`client_message_id` is idempotent and unique for the sending participant within the conversation.
The extension has no edit, unsend, hard delete, or conversation-delete operation. A moderation
removal is a separate lifecycle marker rendered as a neutral tombstone; it does not rewrite the
original authorship or reporting evidence.

Each conversation stores or derives a per-participant read-through sequence. Unread count is the
number of visible messages after that participant's read-through boundary which were sent by the
other slot. Read advancement is monotonic and cannot mark another participant's state.

Delivery is ordinary authenticated HTTP with bounded pagination and polling where needed. This
decision does not authorize realtime transport or a new infrastructure dependency.

### 3.3 Blocking and abuse boundary

`UserBlock` is a directed actor-to-target edge. Either direction prevents both collectors from
creating a new conversation or sending another message. Blocking does not erase history. Unblock
removes only the requesting actor's own edge; it cannot remove the other collector's edge.

The initial effect of `UserBlock` is deliberately limited to direct messaging. It does not change
Follow, Feed, public visibility, ShareLink, comments, notifications, or exchange-offer eligibility.
Message-send and conversation-create abuse controls must be bounded, account-based, privacy-safe,
and transactionally enforced without capturing message bodies in an operational event ledger.

## 4. Exchange intent and public discovery

`CollectionItemExchangeOffer` is an owner-controlled one-to-one extension of a physical
`CollectionItem`. Row existence means current exchange intent. There is no price, status machine,
free-text offer note, sale mode, reservation, or transaction state. The offer does not duplicate a
`catalogue_item_id`; the physical Item's current optional Catalogue link remains authoritative.

An offer is publicly discoverable only while every condition below is true:

1. the offer row exists;
2. its physical Item is still owned by the offering User;
3. the Item is active, public, not archived, and not deleted;
4. the Item has a current active canonical `CatalogueItem` link;
5. the owner User is active and not deleted;
6. the owner's `PublicProfile` is active and currently public.

The parent Collection may remain private. Follow state and ShareLink possession never grant offer
eligibility. Personal `Media`, private notes, acquisition/financial data, and private Collection
facts never enter the public offer projection. Eligibility is evaluated from current authoritative
state and fails closed when any dependency becomes unavailable.

Offer withdrawal deletes the intent row without changing the physical Item or its history.

## 5. Exchange context in direct messages

A `DirectMessage` may carry at most one optional typed immutable `ExchangeOffer` context in
addition to its required body. The context is a navigation aid explaining which currently eligible
public offer prompted contact; it is never an offer acceptance, reservation, order, exchange,
ownership transfer, or transaction record.

The message stores the stable context reference/type needed for lifecycle-safe projection, but
current display is re-authorized on every read. If the offer is withdrawn or any Item, Catalogue,
owner, profile, visibility, archive, or deletion condition becomes ineligible, the conversation and
message body remain while the context becomes a detail-free unavailable marker. No private or stale
offer detail is snapshotted into the message.

## 6. Approved account-erasure behaviour

For this extension, account erasure follows this approved product lifecycle policy:

1. all exchange offers owned by the erased User are deleted;
2. all block edges involving that User are removed;
3. the erased participant can neither initiate nor receive messages;
4. conversation history remains readable to the surviving participant;
5. live User and `PublicProfile` linkage is nullified;
6. the erased participant is rendered exactly as `Deleted collector` in EN and
   `Удалённый коллекционер` in RU;
7. message bodies remain legitimate history of the surviving participant;
8. authorship remains attributable only to the immutable conversation participant/sender slot,
   with no live User foreign key on the message;
9. handle, display name, email, and other account/profile metadata cannot be recovered through the
   erased identity;
10. an exchange context whose offer or related identity is erased becomes detail-free unavailable;
11. no further sends are allowed in a conversation with an erased participant;
12. historical backup snapshots expire under the P7.13 retention schedule and are not rewritten
    item by item.

This is an approved product lifecycle policy, not a statutory conclusion or substitute for the
bounded legal/privacy review still required by the applicable launch gate.

## 7. Direct-message reporting evidence and retention

`DirectMessageReport` and its `DirectMessageReportResolution` are separate from the existing
public-discussion report entity, while reusing the narrow moderator capability, queue philosophy,
immutable terminal resolution, and safe `AuditEvent` approach. A moderator may see only submitted
report evidence and cannot browse arbitrary conversations.

One report may preserve only the minimum immutable evidence required to decide that report:

- the exact reported message text;
- message and conversation timestamps;
- the minimum safe sender identity evidence needed for accountability;
- the constrained report reason;
- bounded reporter details needed to process the report;
- a safe structured context kind/state when relevant, without private Item data.

It must not snapshot the whole conversation, neighbouring message bodies by default, private Item
or Collection data, email addresses, or unrelated account/profile fields.

Retention is bounded:

- unresolved evidence is retained until final resolution;
- after final resolution, report evidence is retained for 90 days;
- at expiry, the body snapshot is purged, identity evidence is purged or anonymized, and reporter
  details no longer needed are purged;
- any bounded private moderator note is evidence, follows the same expiry, and is not durable
  audit metadata;
- a minimal audit record may remain: report identifier, outcome, lifecycle timestamps,
  lifecycle-safe moderator reference, and request/audit identity;
- `AuditEvent` never contains message body, reporter details, moderator note, or the full evidence;
- evidence is never retained indefinitely merely because it entered moderation storage;
- a documented legal or safety hold may postpone the scheduled purge.

This retention decision is product policy and does not claim a statutory retention period.

## 8. Activation boundary

The whole extension is controlled by one typed capability equivalent to
`SMC_MESSAGING_EXCHANGE_ENABLED=false`. The exact environment-to-settings binding belongs to a
later implementation package, but these semantics are fixed:

- default is OFF in every environment until explicitly enabled;
- additive migrations may be deployed while OFF;
- backend routes fail closed while OFF;
- navigation, routes, unread UI, exchange controls, and contact CTA are absent while OFF;
- the Angular application receives only a minimal safe boolean capability, not configuration or
  secret material;
- enabling requires configuration plus normal service restart, not a migration or data rewrite;
- both OFF and ON smoke paths are required;
- production enablement is limited to the deliberately small Closed Alpha and occurs only after the
  bounded P7 delta revalidation in section 10.

D0 records this contract only. It does not add configuration, routes, or frontend behavior.

## 9. Wishlist matching deferral

Wishlist matching is not part of this extension. `WishlistItem` has no authoritative Catalogue
foreign key today, so no exact or fuzzy exchange match may be inferred from names or other text.
Future mutual matching requires a separate consent, privacy, identity, and false-positive design.
The current offer discovery surface is therefore driven only by explicit owner offer rows and
current public eligibility.

## 10. Roadmap position and package sequence

The approved order is:

```text
completed local product work
        ↓
Platform P7 offline hardening and rehearsal
        ↓
this bounded pre-production extension
        ↓
bounded P7 delta revalidation for the changed release
        ↓
first production activation
        ↓
small Closed Alpha activation
```

Implementation must stop at every package boundary and reconcile the current code before work:

1. **D0 — Scope amendment:** this documentation-only decision package.
2. **M1 — Messaging persistence (CLOSED 2026-10-05):** fixed conversation, participant slots,
   immutable messages, sequence/read state, and additive migration. See
   [`PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md`](PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md).
3. **M2 — Block/report/abuse (CLOSED 2026-10-05):** directed blocks, minimal report evidence,
   retention lifecycle, bounded abuse controls, and moderator integration. See
   [`PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md`](PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md).
4. **M3 — Messaging API (CLOSED 2026-10-05):** participant-scoped HTTP contracts, pagination,
   idempotent send, read advancement, blocks, reports and bounded moderation routes. Feature-gate
   implementation remains C2. See
   [`PREPRODUCTION_M3_MESSAGING_API.md`](PREPRODUCTION_M3_MESSAGING_API.md).
5. **M4 — Messaging UI (CLOSED 2026-10-05):** responsive RU/EN
   inbox/conversation/unread/block/report surfaces and evidence-only moderator integration. See
   [`PREPRODUCTION_M4_MESSAGING_FRONTEND.md`](PREPRODUCTION_M4_MESSAGING_FRONTEND.md).
6. **X1 — ExchangeOffer domain (CLOSED 2026-10-05):** owner intent row, owner-only control API,
   and authoritative eligibility policy. See
   [`PREPRODUCTION_X1_EXCHANGE_DOMAIN.md`](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md).
7. **X2 — Public projections (CLOSED 2026-10-05):** contextual, privacy-safe eligible-offer
   browse/read DTOs with current-state counts and approved Catalogue imagery. See
   [`PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md`](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md).
8. **X3a — Minimal collector Catalogue browse/detail (CLOSED 2026-10-05):** authenticated browse,
   server search/filter/pagination, canonical detail and progressive provenance using the existing
   backend reads. See
   [`PREPRODUCTION_X3A_COLLECTOR_CATALOGUE.md`](PREPRODUCTION_X3A_COLLECTOR_CATALOGUE.md).
9. **X3b — Exchange UI (CLOSED 2026-10-05):** owner offer controls and contextual public
   discovery across Item, Catalogue, PublicProfile, and PublicItem. The generic M4 Message action
   remains unchanged; contextual Exchange contact belongs to I1. See
   [`PREPRODUCTION_X3B_EXCHANGE_FRONTEND.md`](PREPRODUCTION_X3B_EXCHANGE_FRONTEND.md).
10. **I1 — Context integration (CLOSED 2026-10-06):** optional immutable typed Message context,
    X1-authorized new sends, X2-safe current projection, bounded moderation evidence, and
    contextual Exchange compose/rendering. See
    [`PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md`](PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md).
11. **C1 — Data/privacy closure (CLOSED 2026-10-06):** host-authorized permanent erasure,
    Account Data Export 1.0, portable Collection 1.3 Exchange intent, operational evidence expiry,
    and integrated cross-user/privacy verification. See
    [`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`](PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md).
12. **C2 — Activation/P7 delta (CLOSED 2026-10-06):** typed OFF-by-default gate, dynamic runtime
    capability, Angular/dependency remediation, OFF/ON and exact-image smoke, restored 0041-to-0046
    migration, backup/restore/capacity/rollback/runbook delta. Production enablement remains gated;
    see
    [`PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`](PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md).

No package after D0 is authorized by this document alone. Each requires its own reviewed request;
D0 itself contains no application code, schema migration, API, UI, factory, or generated artifact.
