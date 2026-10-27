# R2B.2A — Independent Catalogue Item Media Publication

**Status:** `PASS` at repository/package level; combined R2B.2 remains `PARTIAL` until R2B.2B

**Authorized:** 2026-10-27

**Exact base:** R2B.1 `2cd08c83147eda7646a4cf29b533a094df52b5f8`

**Implementation commit:** `d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`

**Verification commit:** `cff87f319414bc00f21d1abf90d7975e8aad42ed`

**Branch:** `codex/renovation-r2b2`

## Objective

Implement the bounded architectural/security foundation approved by the Revised Owner Contract:
independent publication of one ready CatalogueItem, exact optimistic concurrency, coexistence with
historical cohort snapshots, safe replacement staging, and Owner-only global-media mutation. Record
the manual/factory, R2C batch, R3 personal-photo and R7 automation contracts without starting those
packages.

## Approved product contract

- Manual upload is a first-class Catalogue input and never depends on the illustration factory.
- Manual and factory candidates converge in one `CatalogueMedia`/selection/suitability/publication
  history.
- Global-media writes belong only to Owner Admin; Catalogue Reviewer is read-only for evidence,
  queues, history and preview.
- One ready model may be published independently. A future batch is a set of independently checked
  item operations, not a complete-cohort gate or artificial mini-series.
- Existing cohort snapshots, media, rights, provenance, selections, decisions and audit history stay
  intact.
- A staged replacement must not remove a still-valid published image before the replacement is
  ready and explicitly published.
- Catalogue fallback for personal collection cards is a later R3 display-resolution rule, never a
  transfer of bytes or rights.
- Factory automation may recommend candidates later, but autonomous publication remains forbidden.

The normative decision is [ADR-R2-002](../adr/ADR-R2-002-independent-item-media-publication.md).
ADR-R2-001 remains authoritative for the five-layer fail-closed foundation and legacy cohort
compatibility; ADR-R1-001 now records the narrower Reviewer media role.

## Implemented slice

### Append-only item publication

Migration `20261027_0062_catalogue_item_media_publication` adds
`catalogue_media_item_publications`. Every item event has a monotonic number and is either an exact
`published` checkpoint or a reasoned `revoked` event. Published rows bind exact media, selection,
suitable decision, checksum, media/canonical review fingerprints, derivative manifest, item facts,
technical readiness, optimistic request token and actor. Restrictive foreign keys and database
checks preserve the frozen evidence.

### API and concurrency

- `GET /api/v1/catalogue/review/illustrations/items/{id}/publication` — Reviewer/Owner preview;
- `POST .../{id}/publication/publish` — Owner-only exact-token publication;
- `POST .../{id}/publication/revoke` — Owner-only explicit revocation.

The request token binds both current technical readiness and the latest item-event identity. Publish
locks/reloads the CatalogueItem and all readiness predicates in one transaction. A concurrent
selection, suitability/moderation change or revoke either serializes first or produces a stale
`409`; it cannot create a partial checkpoint. Repeating the same successful request returns the
existing event.

### Public projection and compatibility

The latest per-item event has priority. A valid item checkpoint exposes only its exact derivative;
an item revoke or stale item checkpoint cannot borrow a cohort snapshot. An item with no item event
may continue through a valid historical complete-cohort snapshot. Revoking a cohort does not revoke
a newer valid item checkpoint.

The projector revalidates published/non-merged item and parents, image-significant facts, exact
selection/decision/checksum, current technical and canonical rights review fingerprints, derivative
manifest and requested derivative. Item and cohort candidates are unioned and loaded in bounded
batches, preserving the existing public query budget.

### Safe replacement

Selecting a different candidate produces `replacement_staged`: the administrative selection and
decision move forward, while the old frozen checkpoint can continue to serve its still-valid media.
Publishing the ready replacement appends a new event and cuts over. A change to the published
candidate's own suitability, moderation/rights, checksum, derivatives or item facts yields
`update_required` and fails closed.

### Reviewer and UI boundary

Backend rejection, bounded illustration action and suitability decision are now Owner-only, joining
the already Owner-only approval/hide/restore/primary/select/publication routes. Reviewer retains
read-only queue/detail/history/readiness. The current Angular page hides and defensively blocks the
mutating comment/suitability/select/upload/cohort-publish controls for Reviewer.

No R2B.2B Owner workflow was built. Existing localized public-reason copy and Reviewer read-only
presentation were updated only as needed for this security boundary.

## Verification contract

- Guest/Ordinary/Reviewer/Owner direct-API role matrix;
- manual upload and real test-storage processing without factory state;
- exact item technical approval, selection, suitability, publish and public derivative;
- stale token, concurrent selection/publish, repeat request and revoke/republish behavior;
- historical cohort compatibility and item/cohort revocation precedence;
- safe replacement staging and cutover;
- item facts, parent, rights/review, checksum, derivative and suitability fail-closed cases;
- legacy primary/factory fallback selection materialization;
- migration upgrade/downgrade and public-query budget;
- repository-wide migration/deploy-safety head parity;
- focused Reviewer UI role, RU/EN, Light/Dark, keyboard/focus and 320/390/tablet/desktop evidence,
  plus a real isolated Reviewer login/page/direct-write-denial browser gate;
- representative R1A/R1B/R1C/R2A regressions.

## Preserved state

The migration creates no backfill and no data rewrite. Existing Catalogue UUIDs, cohort snapshots,
media/originals/derivatives, rights/provenance, `is_primary`, selections, decisions, factory lineage,
audit events, merge history and personal `CollectionItem` media remain intact. Historical Reviewer
decisions are not altered. No named real candidate, including Москвич-407, ГАЗ-12 ЗИМ or early
«Автолегенды СССР», was read, renamed, uploaded, regenerated or published.

## Deferred and explicitly unverified

- R2B.2B compact Owner create/upload/review/publish workflow, actions count and its real browser/API
  acceptance;
- R2C server-paged queue and batch result contract implementation;
- R3 private-photo priority → Catalogue fallback → placeholder across all web/native surfaces;
- R7 factory integration and any automated recommendation/QA tooling;
- R2D merge execution under the conservative original-UUID publication contract;
- production schema/data/runtime and an accumulated release gate.

The broad visual Playwright evidence uses controlled frontend API fixtures. A separate guarded
regression uses a synthetic Reviewer, real isolated PostgreSQL/backend/session/API and the localized
browser page to prove read access plus server/UI write denial. This still does not test the final
one-screen manual Owner journey, which does not exist until R2B.2B.

## Stop and rollback

R2B.2A stops here. No R2B.2B, R2C, R3, R7, main merge, production migration, real-data publication,
release gate or deployment is authorized. A normal Git revert removes runtime/API use; migration
downgrade removes only the new empty/local-test item-event table. Any future environment containing
real item events requires preservation/export analysis before downgrade. OPS-01 remains active.
