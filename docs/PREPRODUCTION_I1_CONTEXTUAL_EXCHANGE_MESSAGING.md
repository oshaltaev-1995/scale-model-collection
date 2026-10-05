# I1 — Contextual Exchange → Direct Messaging Integration

**Decision date:** 2026-10-06
**Status:** implemented and verified; C1 is next

## Boundary

I1 connects the closed Exchange and Messaging slices without creating a transaction domain. A
collector can choose **Propose exchange / Предложить обмен** on an eligible public offer, write a
required plaintext message, and send it through the existing canonical one-to-one conversation.
The action is a navigation aid only: there is no proposal status, acceptance, reservation, price,
order, notification, email, Wishlist match, global Exchange page, or feature gate in this package.

## Persistence and migration

Alembic revision `20261006_0045` adds nullable `context_kind` and `exchange_offer_id` columns to
`direct_messages`. The latter references `collection_item_exchange_offers.id` with `ON DELETE SET
NULL`. Checks admit exactly these states:

- no context: both columns are null;
- live Exchange context: `context_kind = 'exchange_offer'` and the reference is non-null;
- historical unavailable Exchange context: `context_kind = 'exchange_offer'` and the reference is
  null.

No other context kind is valid. Offer deletion never cascades to a Message, and creating a later
Offer for the same physical Item cannot relink historical Messages. No endpoint edits, removes, or
replaces Message context.

The same migration adds nullable `evidence_context_kind` and `evidence_context_state` to
`direct_message_reports`. Report evidence accepts only the pair `exchange_offer` plus `available`
or `unavailable`, or two nulls. No Offer, Item, Catalogue, Collection, image, or User identifier is
copied into report context evidence.

## Typed HTTP contract

The existing endpoints accept an optional discriminated context:

```json
{
  "body": "Could we discuss this model?",
  "client_message_id": "uuid",
  "context": {
    "kind": "exchange_offer",
    "offer_id": "public-offer-uuid"
  }
}
```

Conversation start additionally retains the existing `target_handle`. Arbitrary JSON, unknown
kinds, Item identifiers, owner identifiers, and copied display fields are rejected. Participant
responses return either `context: null`, an `available` Exchange context containing the existing
X2 safe public projection, or a detail-free `{kind: exchange_offer, state: unavailable}` marker.
Owner-only eligibility reasons never enter Messaging responses.

## Authorization, eligibility, and retry ordering

A genuinely new contextual Message is accepted only when the referenced Offer currently passes
the canonical X1 policy and its owner is the other live participant. On conversation start, the
Offer owner must also match `target_handle`. Self, third-party, missing, private, lifecycle-hidden,
unlinked, and otherwise ineligible Offers fail with the same neutral
`EXCHANGE_CONTEXT_UNAVAILABLE` response. Existing M3 block, account/profile, body, and quota rules
still apply.

M1 idempotency deliberately runs first. The persistence helper resolves an existing
`client_message_id` before I1 validates current Exchange state. If the logical Message already
exists, the server returns it without revalidating, rewriting context, consuming another quota, or
creating another Message—even when the Offer was withdrawn after commit. Only a newly created
Message is eligible for context attachment.

## Current projection and query behavior

Context display is dynamic. The implementation collects all unique non-null Offer references for
an inbox/history page, resolves them in one set-wise query through the X1 eligibility predicate,
and sends those rows through the exact X2 safe projector. The number of Exchange resolution
queries is therefore bounded independently of contextual Message count. Approved Catalogue media
is the only projected image; personal Item media and private parent Collection data are never
loaded as context fallbacks.

Privacy and reversible lifecycle changes fail closed. Private Item, inactive profile, non-owned
Item, or removed Catalogue linkage produces only the unavailable marker on the next read; restoring
the same surviving Offer's eligibility can make the current projection available again. Offer
withdrawal nulls the FK and is permanently unavailable for that historical Message.

## Moderation and retention

At report creation, the current context contributes only kind and current `available` /
`unavailable` state. Moderators see that bounded fact beside the existing exact reported-message
evidence; they do not receive an Exchange resource snapshot. A `message_removed` decision first
preserves report evidence, then clears the canonical Message body, `context_kind`, and
`exchange_offer_id`. Participant projection therefore contains only the existing moderation
tombstone, with no context card or unavailable label.

The existing 90-day post-resolution purge clears both context-evidence fields together with the
body, sender identity, reporter details, and moderator note. Legal/safety hold semantics are
unchanged, and I1 does not extend retention.

## User experience

The contextual action appears on another collector's eligible Offer in Catalogue detail,
PublicProfile Exchange cards, and eligible PublicItem status. It is absent for self and anonymous
viewers, following the existing M4 authentication behavior; the generic **Message / Написать**
action remains unchanged.

Clicking the action creates no server resource. A focused responsive dialog shows recipient
identity, a compact read-only X2-safe context preview, and a required empty plaintext composer.
Send uses one `client_message_id` for all retries and the existing start endpoint, which creates or
reuses the pair's canonical Conversation. A stale Offer error remains contextual and never silently
downgrades to a generic Message.

Conversation history renders a compact referenced-object card on the individual Message. Current
unavailability removes all stale names, images, conditions, and links. Moderation tombstones
suppress context entirely. EN/RU strings, keyboard focus, semantic labels, mobile layouts, and
serious/critical Axe coverage are included.

## Verification

Coverage includes schema shapes and FK deletion, new-send owner/participant matching, current X1
eligibility, idempotent retry after withdrawal, quota stability, reversible privacy/profile/
lifecycle/Catalogue transitions, permanent withdrawal history, X2 allowlisting, set-wise query
count, bounded report evidence, purge, and moderation redaction. Frontend tests cover typed payloads,
required body, cancel/no-create, stable retry ID, all entry-point visibility rules, available and
unavailable cards, generic messages, and tombstone suppression. Playwright covers the primary
compose/send/read flow, live privacy loss/restoration, withdrawal/non-relink behavior, mobile RU,
overflow, and Axe.

## Next package

C1 owns data/privacy closure, including account erasure, expiry and export/deletion impact. A future
Account Data Export must preserve the fact that a Message had typed Exchange context without
exporting resource details that are private or unavailable at export time. I1 does not begin C1.
