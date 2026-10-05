# X1 — Exchange Fund Domain & Owner Control

**Decision date:** 2026-10-05

**Status:** CLOSED

**Alembic revision:** `20261005_0044`

**Next package:** X2 — privacy-safe public Exchange projections

## 1. Scope

X1 adds the durable owner intent behind the approved Exchange Fund. It introduces one small
aggregate, one canonical effective-eligibility policy, and owner-only state/mutation routes. It
does not add public discovery, Angular UI, messaging context, Wishlist matching, Notifications,
email, or the C2 feature gate.

## 2. Schema and ownership invariant

`collection_item_exchange_offers` contains only:

- `id` UUID primary key;
- `owner_user_id` UUID;
- `collection_item_id` UUID;
- `created_at` and `updated_at`.

`UNIQUE(collection_item_id)` permits at most one stored intent per physical Item. The composite
foreign key `(collection_item_id, owner_user_id) -> collection_items(id, owner_user_id)` rejects a
forged/cross-owner row and uses `ON DELETE CASCADE`, so physical Item purge removes the offer.
There is no duplicated Catalogue identifier, status, price, quantity, note, reservation, or
transaction field.

The owner/time index `(owner_user_id, created_at, id)` supports the future bounded owner/public
query shape. The unique Item index also supports one-to-one lookup and cascade enforcement. X1
does not add speculative covering indexes; X2 must measure its join/query plan.

## 3. Stored intent

Row existence means only: “the owner is willing to consider exchanging this physical Item.”
Stored intent does not publish or mutate the Item, Collection, profile, Catalogue link, Media,
ShareLink, Follow, Block, or messaging state.

A new row may be created only while the Item is:

- not deleted;
- not archived;
- `lifecycle_status = owned`.

Private visibility, missing/inactive PublicProfile, and a missing Catalogue link do not prevent
stored intent. A terminal or archived Item may retain an existing row but cannot receive a new
one. Because dispositions can be voided, the row survives `owned -> terminal -> owned`; it becomes
effective again automatically if every other gate passes. Soft deletion hides the offer and final
Item purge cascades it. The ordinary owner route does not expose soft-deleted Items.

## 4. Effective public eligibility

`exchange_offer_eligibility` in the focused Exchange-domain module is authoritative. An offer is
effectively public only when all of these current facts hold:

1. an offer row exists;
2. the Item is not deleted;
3. the Item is not archived;
4. the Item lifecycle is `owned`;
5. the Item visibility is `public`;
6. the Item has a Catalogue link;
7. the linked CatalogueItem exists and is active canonical, not a merged tombstone;
8. the owner User is active and not deleted;
9. the owner has an active PublicProfile.

Parent Collection visibility is deliberately absent: a public standalone Item in a private
Collection remains eligible. Follow, ShareLink, UserBlock, DirectConversation, DirectMessage, and
messaging availability are also deliberately absent.

Stable owner reason codes are:

- `no_offer`;
- `public_eligible`;
- `item_private`;
- `item_archived`;
- `item_deleted`;
- `item_not_owned`;
- `catalogue_link_missing`;
- `catalogue_item_unavailable`;
- `owner_unavailable`;
- `public_profile_unavailable`.

Future public X2 endpoints must exclude ineligible rows rather than expose these owner diagnostics.

## 5. Catalogue lifecycle

Unlinking an Item preserves its offer and returns `catalogue_link_missing`; relinking recalculates
eligibility. P3.5 duplicate merge already rewires `CollectionItem.catalogue_item_id` to the
survivor. The offer stays attached to the physical CollectionItem and requires no merge mutation.
A stale direct tombstone link fails closed as `catalogue_item_unavailable`.

## 6. Owner HTTP contract

All routes require an authenticated Item owner and foreign/missing Item IDs use the existing
non-disclosing `RESOURCE_NOT_FOUND` response:

- `GET /api/v1/items/{item_id}/exchange-offer`;
- `PUT /api/v1/items/{item_id}/exchange-offer`;
- `DELETE /api/v1/items/{item_id}/exchange-offer`.

The response is:

```json
{
  "offered": true,
  "effectively_public": false,
  "reason": "item_private",
  "offer": {
    "id": "00000000-0000-0000-0000-000000000000",
    "created_at": "2026-10-05T00:00:00Z",
    "updated_at": "2026-10-05T00:00:00Z"
  }
}
```

`GET` is read-only. `PUT` is idempotent and returns the existing row when present; it creates
stored intent without repairing privacy/profile/Catalogue prerequisites. `DELETE` is idempotent,
removes the row when present, and returns `offered=false`, `effectively_public=false`,
`reason=no_offer`. No route accepts `owner_user_id`.

No generic AuditEvent is added. The row is a small reversible owner preference without sensitive
body or financial data, and existing Item/ShareLink policy does not require a generic event for
every preference mutation. Request logging contains no private Item fields.

## 7. Privacy and security evidence

Coverage proves:

- composite ownership and one-offer constraints;
- cascade on physical Item purge;
- anonymous rejection and owner/foreign IDOR isolation for GET/PUT/DELETE;
- idempotent PUT/DELETE;
- no visibility, profile, Catalogue-link, or private-Media auto-publication;
- every eligibility gate plus reversible privacy/profile/link/lifecycle suppression;
- private parent Collection independence;
- Follow, ShareLink, and UserBlock non-effects;
- Catalogue merge rewiring without offer duplication or mutation;
- absence of public Exchange endpoints.

The additive migration is exercised through `0043 -> 0044 -> 0043 -> head`, including its
constraints and indexes. Targeted tests, relevant lifecycle/privacy/Catalogue/auth regressions, the
full backend suite, Ruff, strict mypy, Alembic drift, Markdown-link, secret-hygiene, and diff checks
are closure gates.

Closure evidence:

- focused plus lifecycle/privacy/Catalogue/auth regression set: 40 passed;
- updated historical-head assertions: 7 passed;
- full backend suite: 1336 passed, 2 conditional mail tests skipped;
- Ruff format/check and strict mypy: passed;
- Alembic current/head: `20261005_0044`; autogenerate drift: none;
- local Markdown links, secret hygiene, and `git diff --check`: passed.

## 8. Explicit deferrals

- X2 owns public Catalogue/Profile Exchange browse/read projections and privacy-safe DTOs.
- X3b owns owner/public Angular Exchange UX and EN/RU runtime strings.
- I1 owns typed Exchange-to-DM context; X1 does not touch messaging tables or policy.
- C1 owns the portable-export version decision; portable export 1.2 is unchanged.
- C2 owns `SMC_MESSAGING_EXCHANGE_ENABLED` and OFF/ON activation.
- Wishlist matching and all marketplace/sale/transaction behavior remain excluded.
- The existing Angular Router SSR advisory remains a separate pre-deploy follow-up.
