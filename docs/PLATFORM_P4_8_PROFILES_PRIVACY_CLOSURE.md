# Platform P4.8 — Profiles, Privacy & Sharing Exit Audit and Phase 4 Closure

Status: **CLOSED** on 2026-09-16. Platform Phase 4 is **CLOSED / COMPLETE**. P5.1 was not started.

## Purpose and exit criteria

P4.8 is the integrated closure audit for Platform Phase 4. It adds no product feature or schema and
does not begin the social layer. The authoritative roadmap defines completion by seven criteria:

1. public profiles exist;
2. authentication identity remains private;
3. an explicit visibility model exists;
4. public Collections and Items work;
5. sensitive ownership fields remain private;
6. API authorization enforces visibility;
7. privacy tests are comprehensive.

All seven criteria pass. P4.1–P4.7 remain closed and their approved boundaries are unchanged.

## Exit evidence

| Criterion | Result | Integrated evidence |
| --- | --- | --- |
| Public profiles | PASS | `PublicProfile` is an explicit `User 1 -> 0..1` opt-in aggregate. Stable `/u/{handle}` identity and bounded public-content routes resolve only for active profiles and active accounts. Inactive profiles fail neutrally; owner lifecycle remains available at `/profile`. |
| Authentication identity stays private | PASS | Public/profile/share DTOs contain no email, internal User ID, verification/session state, locale, reviewer capability or authentication/audit metadata. Public identity is never derived from the account row. |
| Explicit visibility model | PASS | Collection, CollectionItem and owner-level Wishlist preference use only constrained `private | public`, default and migration backfill are private, and the central policy combines stored intent with account/profile/archive/delete state. Collection and Item do not inherit visibility; ShareLink remains a separate capability. |
| Public Collections and Items | PASS | Canonical anonymous routes use dedicated allowlists. Collections list/count only explicit public Items. A public Item under a private Collection resolves without parent context. P4.5 profiles compose only effective-public summaries; share-only resources stay absent. |
| Sensitive ownership remains private | PASS | Public/profile/share projections structurally exclude acquisition, price, valuation, seller/source, notes, lifecycle history, Tags, custom characteristics, Wishlist internals, import/job/audit state, hidden inventory totals and private parent context. Personal Media is never queried or granted; only approved shared CatalogueMedia may appear. |
| API authorization enforces visibility | PASS | Anonymous reads pass through server-side policy or validated bearer capability. Owner profile/privacy/visibility/ShareLink operations retain authenticated owner predicates and CSRF/origin checks. Known UUIDs/slugs, foreign authentication and frontend route state do not grant access. |
| Comprehensive privacy tests | PASS | Backend and browser suites cover profile absence/inactivity, mixed visibility, parent suppression, public-only counts, ShareLink lifecycle/isolation, account and resource lifecycle, direct URL attempts, two-user isolation, private Media, forbidden fields, EN/RU, responsive behavior and Axe smoke. |

## Integrated model and invariants

P4.1–P4.7 form one coherent privacy system:

- `User` remains private authentication identity; `PublicProfile` is optional public identity;
- stored resource visibility expresses owner intent, while effective visibility fails closed on
  account, profile and resource lifecycle;
- canonical public routes and bearer ShareLinks are independent access mechanisms;
- public Collection visibility never publishes a private Item;
- a standalone public Item never discloses a private parent Collection;
- creating, revoking or regenerating a ShareLink never changes visibility;
- profile deactivation suppresses canonical public routes without revoking ShareLinks;
- public profile content excludes private and share-only resources and reports public-only totals;
- archived/deleted targets and disabled/deleted owners fail closed;
- public and share projections are viewer-invariant allowlists, never owner DTOs with frontend
  hiding;
- personal Media stays owner-only regardless of visibility or capability possession.

The six anonymous response categories are PublicProfile identity, PublicProfile content, public
Collection, public Item, shared Collection and shared Item. Owner state is limited to the
authenticated PublicProfile, Collection/Item/Wishlist visibility, ShareLink management and bounded
privacy-overview endpoints. There is no anonymous Wishlist, private-media, global resource
enumeration or Phase 5 endpoint.

## Security and private-media conclusion

P4.7's direct URL/API and two-user audit remains authoritative: zero unresolved Critical and zero
unresolved High Phase 4 findings. Share tokens use 256 unpredictable bits; PostgreSQL stores only a
SHA-256 digest and non-secret hint. Revocation/regeneration, neutral failures, one-time raw-token
handling, unlisted profile behavior and lifecycle suppression remain covered.

Application logging does not include request URLs or secrets. A production reverse proxy/runtime
may log token-bearing paths; explicit redaction or suppression for `/s/...` and
`/api/v1/shared/...` remains Platform Phase 7 deployment hardening. Production npm dependencies and
Python dependencies have no known vulnerability. The reviewed Angular development-toolchain
advisories have no production dependency path.

Personal Item Media remains wholly separate from CatalogueMedia. Public/profile/share projections
cannot mint private grants or return object keys, filenames, captions or derivatives. Approved
Catalogue media may appear and prototype illustrations retain their explicit illustration and
exact/base/family semantics.

## Development-data integrity

The manual development database remained unchanged during P4.8:

- 990 CatalogueItems and 990 SourceLinks;
- 161 CollectionItems and three Collections;
- nine private Media rows;
- 260 CatalogueMedia rows, including 177 approved prototype illustrations, and 750 derivatives;
- 4,829 CatalogueFactAssertions;
- two Users;
- zero PublicProfiles, public Collections, public Items or ShareLinks.

The zero-public-content state is intentional proof that Phase 4 added capabilities without
silently publishing manual accounts or resources.

## Deferred work

The following are legitimate later enhancements, not failed Phase 4 exit criteria:

- dedicated PublicProfile avatar media pipeline and a future portability version;
- public Wishlist rendering;
- followers, enforceable audiences, Activity, feeds, reactions and social discovery (Phase 5);
- featured Items, collector directory/search and recommendation ordering;
- advanced bulk privacy controls and privacy-history UI;
- expiring, recipient-specific or password-protected links and viewer analytics;
- production proxy access-log redaction, TLS/CORS/proxy/monitoring decisions and final deployment
  hardening (Phase 7).

Public identity is complete without an avatar. Wishlist has a durable privacy preference but no
approved public consumer. Followers-only visibility would be unsafe before P5.1 supplies an
enforceable relationship model. None of these omissions negates the seven roadmap criteria.

## Verification and closure

The P4.8 closure gate completed with 386 backend tests passing and the explicit one-test Mailpit
gate passing; Ruff format/check and strict MyPy were clean. Frontend format/lint, 190 unit tests,
1,573 EN/RU message pairs and both localized production bundles passed. All 79 Playwright tests
passed, including responsive and Axe public/profile/share/privacy smoke. Markdown links, diff
hygiene, one Alembic head (`20260919_0026`) and `alembic check` were clean. Production npm and
Python dependency audits reported no known vulnerability.

No code, data or migration change was required. Platform Phase 4 — Profiles, Privacy & Sharing is
complete. The next explicit roadmap package is P5.1 — Follow model; it was not started here.
