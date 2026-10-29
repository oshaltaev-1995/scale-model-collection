# R3B Personal Image Priority & Catalogue Fallback

**Date:** 2026-10-29

**Status:** `PASS` at repository/package level

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3a` at
`4e6d714c6b26382394441fbe7d7426f9011d84e9`

**Tested application code:** `470ae2073eaf1dbf325c537bafaeff69197023b9`

**Package branch:** `codex/renovation-r3b`

**Alembic:** unchanged sole head `20261029_0067`; no drift

## Boundary

R3B implements only the authorized owner-private display-image vertical slice. It gives existing
authenticated Collection list cards, personal search and physical-item detail one server-owned
source contract. It does not add Navigator filters, selected-Collection scope, Analytics, local
photo ordering, a second media system or a public-personal-media policy.

Here, **owner** means the authenticated owner of the physical `CollectionItem`, including an
ordinary account. Global Catalogue authoring, media and publication permissions remain unchanged.

## Authoritative resolver

`personal_image_projection.owner_image_projections()` receives an already authorized and paged
set of physical Items and resolves each item in this order:

1. active, ready, owner-matching private primary `Media`;
2. otherwise the first active, ready private `Media` by `sort_order`, `created_at`, ID;
3. otherwise the linked canonical item's eligible current published Catalogue `photograph` or
   `prototype_illustration`, using the existing publication projector;
4. otherwise no source, rendered by the existing placeholder.

The ordered private fallback is read-only: GET never repairs `is_primary`. Catalogue bytes are not
copied into personal storage. Multiple physical Items linked to one Catalogue item remain separate
physical results.

The projection is applied to all three existing owner paths:

- `GET /api/v1/collections/{collection_id}/items` (`thumbnail`);
- `GET /api/v1/search/items` (`thumbnail`);
- `GET /api/v1/items/{item_id}?image_kind=thumbnail|detail` (detail defaults to `detail`).

Items are filtered, sorted and paged before enrichment. One batched private-media/derivative query
and one batched Catalogue projection cover the page. Delivery grants are deduplicated by exact
source media and derivative key; storage failures are isolated per selected image.

## Owner DTO contract

The existing owner DTOs add:

- `display_image`: `source`, exact `media_id`, `content_kind`, short-lived authorized `url` and
  expiry, dimensions/type/alt text, public Catalogue attribution when applicable and nullable
  `is_primary`;
- `display_delivery_state`: `ready | unavailable | none`;
- `personal_media_state`: `ready | processing | failed | none`;
- `personal_media_summary`: independent ready, processing and failed counts.

`display_image=null` means no eligible selected source. A known source with a missing object,
derivative/grant failure or failed browser delivery keeps its identity and becomes `unavailable`;
it is not silently replaced. Summary precedence is ready, then processing, then failed, then none,
while the independent counts keep mixed progress/failures visible.

Legacy `primary_media_id` and thumbnail fields retain their private-only meaning and are populated
only for an actual ready private primary. An ordered non-primary fallback and Catalogue media never
enter those fields.

## Existing UI integration

- Collection gallery/cards and current personal-search results use the shared source field and
  show short RU/EN labels for personal photo, Catalogue photograph and Catalogue illustration.
- Item detail uses the server projection for both Catalogue content kinds instead of guessing an
  illustration from a separate request. Catalogue fallback is labelled as a reference image, is
  not a private gallery member and receives no private media actions.
- Existing explicit personal gallery selection remains local to the current detail session.
- Upload polling, set-primary, reorder, deletion and Catalogue link changes refresh the exact item
  projection. Generation/item/link/media fences prevent a late response from restoring a stale
  source.
- One bounded image-error recovery asks the exact authorized endpoint for a fresh delivery
  reference. A second failure remains visibly unavailable without a retry loop.
- Upload progress is independent of the current image. A terminal worker failure replaces the
  temporary processing message with a truthful error while preserving the usable current image.

Local/native offline collections remain on their existing local-photo-or-placeholder path and do
not fetch server private media or treat imported Catalogue snapshots as current publication.

## Privacy and compatibility

- Item ownership is established before resolution; foreign Items remain the existing neutral
  owner-resource `404`, and Guest remains `401`.
- Private grants remain authenticated and exact item/media scoped. The additive projection omits
  storage-key fields, originals, rights evidence and operation payloads.
- Public profile and bearer-share DTOs remain Catalogue-only. Public Catalogue DTO and publication
  eligibility are unchanged.
- Existing upload quotas, processing, retry, primary/order/delete, acquisition, lifecycle,
  valuation, import/export and Catalogue merge/publication behavior are unchanged.
- No migration, data backfill, cache, event store or new media store was introduced.

## Acceptance evidence

- affected PostgreSQL run: `43 passed`, `5` pre-existing S3-flagged tests skipped; the changed path
  is additionally covered against real Garage below;
- focused R3B integration: `2 passed`, including real merge and moderation/publication helpers;
- measured Collection page: `8` SELECTs for both 1 and 50 Items; signing attempts are `1` and `2`
  respectively because 49 Items share one Catalogue derivative and one private derivative is
  intentionally unavailable;
- Angular focused: `4` files / `115` tests; full suite: `93` files / `584` tests;
- Ruff, affected mypy, Angular lint, changed-file Prettier and `3,590/3,590` RU/EN parity pass;
- optimized localized web and native builds pass with unchanged hard budgets;
- real isolated PostgreSQL + Garage + FastAPI + worker + Angular/Playwright: `1/1` ordinary-owner
  scenario passes Catalogue fallback → uploaded ready personal photo → delete-last → restored
  fallback, corrupt-media failure, Catalogue revocation and Guest/foreign-owner denial;
- fixture verification observed one active and one failed synthetic private row before exact
  cleanup; cleanup removed two rows' nine targeted objects, and the automation stack was stopped.

Six original screenshots were inspected at 1440/768/390/320 CSS px across RU/EN and Light/Dark.
They are kept only in the ignored evidence bundle, not Git.

## Limitations and deferred work

- Whole-page Axe also reproduced an inherited dark-theme `Edit` button contrast of `3.04:1`.
  Serious/critical checks for the changed image and photo-management surfaces pass; the shared
  token issue remains an explicit R6 input rather than an R3B side redesign.
- The repository-wide Prettier gate still reports the two inherited unchanged files recorded in
  the run report; every R3B frontend file passes Prettier.
- Existing initial-bundle and component-style warnings remain. R3B creates no new hard budget
  failure; changed Collection and item-detail styles remain below their component warning limit.
- Signed URLs already delivered to an authorized browser cannot be revoked instantaneously. The
  next authoritative read fails closed under current Catalogue publication policy.
- Issue-number and acquisition-price policy remain unresolved for R3D. R3C–R3F, R4–R7 and the
  accumulated production gate remain separately authorized work.

Stop after the normal R3B documentation commit and branch push. No PR, main merge, deployment,
factory execution or later package is part of R3B.
