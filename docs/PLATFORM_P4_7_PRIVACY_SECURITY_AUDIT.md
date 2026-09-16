# Platform P4.7 — Privacy & Security Audit

Status: **CLOSED** on 2026-09-16. P4.8 and Phase 5 were not started.

## Purpose and authoritative gate

P4.7 attacks the integrated P4.1–P4.6 privacy system through direct URLs and APIs rather than
trusting frontend visibility. The authoritative roadmap requires private profile and Collection
access, public Item access, mixed visibility, archived/deleted content, direct URL attempts and API
tenant isolation to be tested, with no private data protected only by UI hiding.

The audit found no conflicting policy, no unresolved Critical or High Phase 4 privacy issue and no
need for a migration or production-domain redesign. One focused two-user regression closes the
remaining cross-endpoint coverage gap; all other conclusions reuse existing P4 integration,
browser and domain tests.

## Endpoint inventory

Anonymous read-only endpoints are deliberately limited to:

- `GET /api/v1/public-profiles/{handle}`;
- `GET /api/v1/public-profiles/{handle}/content`;
- `GET /api/v1/public-profiles/{handle}/collections/{collection_slug}`;
- `GET /api/v1/public-profiles/{handle}/items/{public_item_id}`;
- `GET /api/v1/shared/{token}`.

Authenticated owner endpoints are:

- `GET|POST|PATCH /api/v1/public-profile`;
- `GET /api/v1/privacy/overview`;
- `GET|PUT /api/v1/privacy/collections/{collection_id}`;
- `GET|PUT /api/v1/privacy/items/{item_id}`;
- `GET|PUT /api/v1/privacy/wishlist`;
- `GET|POST /api/v1/share-links/{collections|items}/{target_id}`;
- `POST .../revoke` and `POST .../regenerate` for the same target.

The corresponding browser routes are `/u/{handle}`, its Collection/Item children, `/s/{token}`,
and authenticated `/profile` and `/privacy`. There is no anonymous Wishlist, private-Media,
owner-inventory, global profile directory, ShareLink enumeration or social endpoint.

## Access matrix

| Target state | Owner route | Anonymous/foreign canonical route | Valid ShareLink | Private Media |
| --- | --- | --- | --- | --- |
| Active private Collection/Item | owner only | unavailable | safe projection only when explicitly linked | owner only |
| Active public Collection | owner only | public allowlist; explicit public Items only | independent if linked | owner only |
| Public Item in private Collection | owner only | Item allowlist; parent absent | Item allowlist; parent absent unless independently public | owner only |
| Inactive/missing PublicProfile | owner only | profile/Collection/Item unavailable | remains available while account/target are active | owner only |
| Archived or recoverably deleted target | recovery rules for owner | unavailable | unavailable | owner recovery rules only |
| Disabled/deleted owner account | session unavailable | unavailable | unavailable | unavailable |
| Revoked/regenerated old capability | unchanged | visibility decides canonical route | unavailable | owner only |

Public routes are viewer-invariant: the authenticated owner, another authenticated user and an
anonymous visitor receive the same public DTO. A bearer capability changes only authorization to
the safe shared projection; it never changes stored visibility or grants owner API/Media access.

## Privacy invariants and direct-access results

All P4.7 hard invariants pass:

- account identity and `PublicProfile` remain separate; active identity publishes no content by
  itself;
- private Collection/Item identifiers, including known UUIDs and slugs, do not bypass server-side
  policy;
- public Collections filter and count only explicit public active Items;
- standalone public Items never reveal a private parent;
- profile content excludes private and ShareLink-only targets and exposes public-only totals;
- profile deactivation suppresses canonical routes without rewriting visibility or revoking links;
- making a resource private preserves its link, while link revocation preserves visibility;
- archived/deleted resources and disabled/deleted accounts fail closed on public and share reads;
- owner mutations and reads scope identifiers by authenticated owner and return non-disclosing
  failures for foreign targets;
- public/share/profile projections structurally exclude purchase/acquisition amounts, valuations,
  sellers/sources, notes, Tags, custom characteristics, Wishlist state, lifecycle/audit internals,
  private totals and private `Media`;
- private photo lists and derivative read grants remain authenticated and owner-scoped even when a
  target is public or shared;
- approved active `CatalogueMedia` is the only shared image source, and generated assets retain
  prototype-illustration plus exact/base/family semantics.

Unavailable public resources return the same neutral `PUBLIC_RESOURCE_NOT_FOUND`; unavailable
capabilities return `SHARED_RESOURCE_NOT_FOUND`. Owner management may describe the authenticated
owner's effective state without exposing it to anonymous callers.

## ShareLink security

Tokens use `secrets.token_bytes(32)` and URL-safe base64 without padding: 256 unpredictable bits in
43 characters. PostgreSQL stores only the 32-byte SHA-256 digest and an eight-character recognition
hint. Digest uniqueness and partial target indexes provide bounded lookup and one active link per
target. Create/regenerate returns plaintext once; revoke and regeneration invalidate the old row
immediately. Audits contain target type and identifiers, never the token.

Frontend code retains a fresh URL only in component signals. It does not use localStorage,
sessionStorage, IndexedDB, query parameters or persistent application state. Share pages set
`noindex, nofollow, noarchive`; the application-wide `no-referrer` policy prevents Referer leakage
and the page embeds no arbitrary external resource.

Application structured logs contain an allowlisted message and request ID, not request URLs or
payloads. Generic Uvicorn/reverse-proxy access logging can record URL paths, including capability
tokens. Production path redaction or disabled access logging remains a documented Platform Phase 7
deployment-hardening requirement; the final reverse proxy is not selected in Phase 4.

## CSRF, origin, DTO and data-minimization review

Every owner mutation continues through `UnsafeAuth`, which requires an active session, exact
same-origin Origin/Referer, JSON content type and matching session-bound CSRF value. Anonymous
endpoints are GET-only. No permissive CORS middleware is configured; local and intended production
routing are same-origin.

Public, shared and profile responses are separate Pydantic allowlists. They never serialize owner
Collection/Item DTOs. Queries begin with public/owner predicates and load only public identity,
safe Item facts, optional Catalogue identity and approved shared image data. The P4.6 overview is
authenticated, owner-scoped and bounded; it exposes only stored-public resources, active-link
management state and the approved hint.

Portable export includes visibility preferences but neither `ShareLink` rows nor raw/digested
credentials. Imports, Quick Add and Wishlist conversion construct Items with the database/ORM
private default; no source visibility is trusted. No public Wishlist consumer, global publication
operation, follower/audience visibility or Phase 5 domain exists.

## Findings and dependency review

- **Critical:** none.
- **High Phase 4/runtime:** none.
- **Medium, deferred production hardening:** generic infrastructure access logs require explicit
  `/s/...` and `/api/v1/shared/...` path redaction or suppression when the production proxy/runtime
  is selected in Platform Phase 7.
- **Informational tooling:** `npm audit --omit=dev --audit-level=high` reports zero production
  vulnerabilities. A full development-tree audit reports one High (`fast-uri`) and two Moderate
  (`hono`, `qs`) advisories, all transitively under Angular CLI/build-time tooling and absent from
  the production dependency tree. They do not provide a Phase 4 runtime path and should be resolved
  through a reviewed upstream toolchain update rather than an unbounded audit fix.
- **Python:** `pip-audit` reports no known vulnerabilities; the local project itself is correctly
  skipped because it is not a PyPI package.

No product defect required correction. The audit adds only targeted isolation coverage and this
closure record.

## Verification and decision

The automated matrix covers anonymous, owner, foreign authenticated and bearer-token viewers over
private/public/shared/archived/deleted/profile-suppressed/account-suppressed states. Focused tests
also exercise neutral failures, private Media grants, public-only counts, parent suppression,
capability lifecycle, client token lifetime and EN/RU browser behavior.

The closure gate completed with 386 backend tests passing and the explicit one-test Mailpit gate
passing; Ruff format/check and strict MyPy were clean. Frontend format/lint, 190 unit tests, 1,573
EN/RU message pairs and both localized production bundles passed. All 79 Playwright tests passed,
including the existing responsive and Axe privacy/public/share smoke. Markdown links, diff hygiene,
one Alembic head (`20260919_0026`) and `alembic check` were clean. Production npm dependencies and
Python dependencies reported no known vulnerability; the full development npm tree produced only
the reviewed toolchain findings above.

P4.7 passes all 22 closure criteria. P4.8 remains the explicit Profiles/Privacy exit gate; Phase 4
is not closed by this package.
