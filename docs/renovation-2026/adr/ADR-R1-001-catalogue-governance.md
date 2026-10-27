# ADR-R1-001 — Owner-Admin-Only Catalogue Governance

**Status:** accepted; media-role amendment accepted in R2B.2A

**Decision date:** 2026-10-27

**Owner decision:** PRD-01, authorized in package R1C; global-media authority narrowed on
2026-10-27 by the Revised R2B.2 Owner Contract

## Context

The global `CatalogueItem` graph is centralized reference data. It is distinct from a collector's
physical `CollectionItem`, including the latter's private fields, media, lifecycle, and optional
Catalogue link.

Before R1C, authenticated users could create missing-item, missing-series, and correction
`CatalogueContribution` rows. A Catalogue Reviewer could approve those rows, execute duplicate
merges, and perform Catalogue-media operations whose documented state was public. Those actions
either mutate canonical Catalogue data, rewire its identity graph, or change publication. That
authority conflicts with the owner-approved administrative Catalogue model.

The current persistence model has no separate reviewer recommendation awaiting Owner publication.
R1C did not add one. R2B.2A further clarified that a Catalogue Reviewer is read-only for global
media, including negative and suitability decisions whose changes could make public state fail
closed. Historical decisions remain evidence; no replacement recommendation system is invented.

## Decision

Only an application Owner Admin may create or edit canonical Catalogue records, approve an old
contribution into the canonical graph, execute a duplicate merge, upload/finalize/review/reject/
approve/hide/restore/select global Catalogue media, record suitability, or publish/revoke a media
checkpoint. Direct authoring, source-material export, Catalogue logo and factory-control operations
remain Owner-only.

A Catalogue Reviewer may inspect delegated queues, media evidence, readiness, history and preview,
reject an unsuitable historical contribution, compare duplicate candidates, and build a merge
preview. For global Catalogue media the role is read-only: it cannot reject media, route an
illustration action, select a candidate, record or change suitability, or publish/revoke. Those
media mutations belong to Owner Admin because even a negative/suitability change can alter public
eligibility. Existing reviewer-authored media decisions are retained unchanged.

New contribution/correction submissions use the legacy contribution endpoint only as an
Owner-administered compatibility path. Ordinary Users and Catalogue Reviewers receive a server-side
denial. Normal Owner authoring uses `/api/v1/catalogue/authoring/*`.

Historical contributions are not migrated, deleted, rewritten, or automatically resolved:

- the original contributor may list and read only their own rows and may withdraw their own
  still-pending row;
- a Catalogue Reviewer or Owner Admin may inspect the pending queue and reject a row with a reason;
- only an Owner Admin may approve a pending row into canonical data;
- status, payload, snapshots, evidence, contributor/reviewer references, resulting UUIDs,
  provenance assertions, social/audit events, and timestamps remain governed by the existing
  retention and foreign-key rules.

Host/operator Catalogue tooling is a trusted operational boundary, not an end-user HTTP bypass.
It may run only on explicit Owner authorization under the existing audited operator procedures.
R1C does not expose it in the application or redesign it as application RBAC.

## Permission matrix

`Read` below means only the already allowlisted projection for that role. Personal collection
operations remain owner-scoped and are outside global Catalogue governance.

| Capability | Guest | Ordinary User | Catalogue Reviewer | Owner Admin |
|---|---:|---:|---:|---:|
| Published Catalogue list/detail/media/provenance | Read | Read | Read | Read |
| Search/use a Catalogue UUID for own Collection/Wishlist | — | Yes | Yes | Yes |
| Create contribution/correction | No | No | No | Administrative compatibility only |
| Read own historical contributions | No | Own only | Own + review queue | Own + review queue |
| Withdraw own pending historical contribution | No | Own only | Own only | Own only |
| Inspect/reject pending contribution | No | No | Yes | Yes |
| Approve contribution into canonical data | No | No | No | Yes |
| Create/edit/publish/archive canonical records | No | No | No | Yes |
| Inspect duplicate candidates / build preview | No | No | Yes | Yes |
| Execute duplicate merge | No | No | No | Yes |
| Upload/finalize shared Catalogue media | No | No | No | Yes |
| Inspect global media queue/evidence/history/readiness | No | No | Read only | Yes |
| Reject media / illustration action | No | No | No | Yes |
| Approve, hide, restore, or set primary media | No | No | No | Yes |
| Record illustration suitability | No | No | No | Yes |
| Select illustration candidate / publish or revoke item/cohort | No | No | No | Yes |
| Manage Catalogue logos / material exports | No | No | No | Yes |

## Endpoint contract

The R1C authorization changes are intentionally narrow:

- `POST /api/v1/catalogue-contributions` — Owner Admin only;
- `POST /api/v1/catalogue-contribution-reviews/{id}/approve` — Owner Admin only;
- `POST /api/v1/catalogue-merge-reviews/execute` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/approve` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/hide` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/unhide` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/primary` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/reject` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/illustration-action` — Owner Admin only;
- `PUT /api/v1/catalogue/review/illustrations/items/{id}/decision` — Owner Admin only;
- all selection and item/cohort publication/revocation endpoints — Owner Admin only.

Reviewer media reads and previews remain available, but all global-media writes are denied by the
backend and omitted from Reviewer UI. Contribution rejection and duplicate preview retain their
separate delegated scopes. Guest/public Catalogue reads and owner-scoped personal Catalogue
linking/matching and private `CollectionItem` photographs remain unchanged.

## Alternatives rejected

- **Keep reviewer approval and treat only the last cohort action as publication.** Rejected because
  the authoritative domain contract defines `CatalogueMedia.approved` as publication and
  contribution approval/merge execution already mutate the canonical graph.
- **Add reviewer recommendation and Owner countersignature states.** Deferred. It requires product,
  schema, API, migration, UI, and historical-state decisions that are not necessary for R1C.
- **Delete contribution tables or pending rows.** Rejected because it destroys provenance,
  evidence, audit, and user history.
- **Retain Reviewer negative media decisions because they do not publish.** Superseded by the
  Revised R2B.2 Owner Contract: rejection and suitability still change public eligibility, so the
  global-media role is read-only.
- **Remove all Reviewer access.** Rejected because delegated evidence/readiness inspection and
  canonical contribution/duplicate preview remain useful without media mutation.

## Consequences and follow-up

R1C can be delivered without a database migration and without changing Catalogue or Collection
UUIDs. Direct API calls cannot bypass the UI removals. Existing reviewer URLs remain useful for
inspection but must not render Owner-only mutation controls.

R2 may design a clearer Owner/reviewer workspace and, only after a separate product decision,
introduce a durable read-only recommendation/countersignature workflow. Until then, the
authorization matrix above is the complete contract. Factory/background services, if introduced in
R7, receive narrow operational capabilities and do not become ordinary accounts with Owner rights.
