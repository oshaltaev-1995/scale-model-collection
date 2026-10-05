# X2 — Public Exchange Projections

**Closed:** 2026-10-05

**Schema head:** `20261005_0044` (unchanged)

**Prerequisite:** [X1 Exchange domain](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md)

## 1. Closed boundary

X2 adds contextual, current-state reads for eligible `CollectionItemExchangeOffer` rows. It does
not create a global Exchange workspace, alter owner intent, add frontend code, attach offers to
messages, match Wishlist text, send Notifications, or implement the future activation capability.

The endpoint surface is:

- authenticated `GET /api/v1/catalogue/items/{catalogue_item_id}/exchange-offers`;
- anonymous `GET /api/v1/public-profiles/{handle}/exchange-offers`;
- anonymous `GET /api/v1/public-profiles/{handle}/items/{public_item_id}/exchange-offer`.

The Catalogue route retains the existing Catalogue authentication boundary. A merged Catalogue ID
is resolved through the canonical merge chain and returns the survivor's offers. The two public
routes require a currently active public identity. Missing, malformed, cross-owner, private,
ineligible and suppressed resources collapse to `PUBLIC_RESOURCE_NOT_FOUND`; they never expose an
X1 owner reason.

## 2. Public DTO allowlist

Every route uses one explicit `PublicExchangeOfferSummary`:

```text
offer_id
offered_at
collector
  handle
  display_name
item
  public_id
  name
  condition
  catalogue
    id
    name
    manufacturer
    brand
    series
    scale
    primary_image
```

`primary_image` is exactly the existing approved Catalogue primary-image projection, including its
approved attribution fields, or `null`. Personal Item `Media` is never queried or used as fallback.

The allowlist deliberately excludes User/owner IDs, email, profile bio/location/interests/links,
parent Collection identity, packaging/completeness, private notes, description, acquisition,
seller/source, price, valuation, lifecycle/history, Tags, custom characteristics, personal media,
object keys, ShareLinks, Wishlist, Follow, UserBlock, and messaging state.

`offer_id` is a stable opaque public UUID reference. It is useful for the future I1 context, but is
not authorization. Withdrawal or any current eligibility failure makes it unavailable, and I1 must
revalidate the complete policy before using it.

## 3. Eligibility, privacy and counts

`exchange_offer_eligibility()` remains the authoritative X1 decision. X2 adds
`public_exchange_offer_predicates()` beside that policy for set-wise SQL narrowing; every selected
row is then verified again by the X1 evaluator before projection. Route handlers do not maintain an
independent eligibility list.

The SQL gates and final verifier require the stored Offer, active/non-deleted/non-archived `owned`
public Item, active canonical Catalogue link, active/non-deleted owner and active PublicProfile.
Parent Collection visibility, Follow, ShareLink, UserBlock and messaging state remain irrelevant.
A public Item in a private Collection can therefore appear, but no parent name, slug, relationship
or count is present.

List results use an opaque timestamp/UUID keyset cursor, default limit 12, maximum 48, ordered by
`offered_at DESC, offer_id DESC`. `total` is recomputed from the current shared eligibility
predicates and counts eligible rows only; the cursor does not change the total. There is no hidden,
suppressed, owner or physical-holdings count. No cache was introduced, so withdrawal and lifecycle,
visibility, profile, account, or Catalogue changes affect the next request.

Catalogue detail itself remains unchanged. The separate list response owns both its items and
eligible total, avoiding Exchange coupling and a duplicate query in the core Catalogue DTO.

## 4. Query shape and measured plans

The loader joins Offer, physical Item, Catalogue identity, User and PublicProfile in one set-wise
query. Manufacturer/brand/series/scale are joined in that query. The existing Catalogue media
projector receives one deduplicated batch of Catalogue rows, so it performs its existing bounded
primary/factory-media queries and read-grant generation rather than per-offer database reads. A
query-count acceptance test projects multiple offers in at most five SQL statements; count does not
grow with the number of cards.

`EXPLAIN (ANALYZE, BUFFERS)` was run in isolated PostgreSQL 18.6 after `ANALYZE` on 4,000 public
Items/Offers distributed across 20 owners and 20 CatalogueItems:

| Shape | Relevant plan | Measured execution |
|---|---|---:|
| CatalogueItem → Offers | bitmap index scan on `ix_collection_items_catalogue_item`; hash join over 4,000 Offers | 3.801 ms |
| PublicProfile owner → Offers | backward index scan on `ix_collection_item_exchange_offers_owner_created` satisfying filter/order | 0.328 ms |
| one public Item → Offer | unique index scan on `uq_collection_item_exchange_offers_item` | 0.932 ms |

The Catalogue plan's sequential scan of the 4,000-row Offer table is a planner-selected small-table
hash input for a 200-row Catalogue candidate set; the selective Catalogue side uses its existing
index. Sequential scans of 20-row User/Profile tables are likewise harmless. At Closed Alpha scale,
all shapes are bounded and fast. A new index would duplicate existing Item/owner paths or encourage
the forbidden denormalization of `catalogue_item_id` onto Offer, so X2 adds no migration and leaves
Alembic at `20261005_0044`.

## 5. Verification

Integration coverage proves:

- Catalogue auth and anonymous PublicProfile/PublicItem boundaries;
- exact DTO keys and absence of private/profile/account/Collection/financial/media/social fields;
- eligible-only counts, owner isolation, live suppression and neutral public 404s;
- deterministic keyset pagination, malformed-cursor rejection and bounded limits;
- private-parent/public-Item behavior;
- approved Catalogue imagery with attribution, plus no personal-photo or storage-key fallback;
- survivor and tombstone Catalogue routes converge after merge without duplicating the Offer;
- constant query count and representative PostgreSQL index plans;
- no global `/api/v1/exchange/offers` endpoint.

X1 owner controls/reasons and P4 public projections remain unchanged.

## 6. Frontend reconciliation and next package

The current Angular routes contain no collector-facing `/catalogue` browse or CatalogueItem detail.
`frontend/src/app/catalogue/` contains contribution, media submission and reviewer duplicate/media
workflows; the private physical Item page can fetch a linked Catalogue record, but that is not a
standalone collector Catalogue surface. Public profile and public Item routes already exist.

Classification: **X3a REQUIRED** before X3b can attach contextual Catalogue discovery to a real
collector browse/detail surface. X3b can separately reuse the existing public profile/item pages.
Neither X3a nor X3b is started by X2.
