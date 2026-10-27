# ADR-R1-001 — Owner-Admin-Only Catalogue Governance

**Status:** accepted

**Decision date:** 2026-10-27

**Owner decision:** PRD-01, authorized in package R1C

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
R1C does not add one. It uses the existing Owner/Admin and Catalogue Reviewer capabilities and
separates non-publishing review from canonical/publication mutation at the API boundary.

## Decision

Only an application Owner Admin may create or edit canonical Catalogue records, approve an old
contribution into the canonical graph, execute a duplicate merge, approve/hide/restore/select
primary Catalogue media, select an illustration candidate, or publish/unpublish a reviewed media
cohort. Direct authoring, source-material export, and Catalogue logo operations remain Owner-only.

A Catalogue Reviewer may inspect delegated queues and evidence, reject an unsuitable historical
contribution or media submission, route an illustration through the existing non-publishing review
action, compare duplicate candidates, build a merge preview, and record an illustration suitability
decision. Those actions do not independently create/edit a canonical Catalogue record or grant a
new publication. Changing an existing suitability decision can make a published snapshot fail
closed; only an Owner Admin can establish or renew publication.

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
| Inspect media queue / reject / non-publishing review action | No | No | Yes | Yes |
| Approve, hide, restore, or set primary media | No | No | No | Yes |
| Record illustration suitability | No | No | Yes | Yes |
| Select illustration candidate / publish cohort | No | No | No | Yes |
| Manage Catalogue logos / material exports | No | No | No | Yes |

## Endpoint contract

The R1C authorization changes are intentionally narrow:

- `POST /api/v1/catalogue-contributions` — Owner Admin only;
- `POST /api/v1/catalogue-contribution-reviews/{id}/approve` — Owner Admin only;
- `POST /api/v1/catalogue-merge-reviews/execute` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/approve` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/hide` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/unhide` — Owner Admin only;
- `POST /api/v1/catalogue/review/media/{id}/primary` — Owner Admin only.

Reviewer reads/previews, contribution/media rejection, the bounded illustration review action,
illustration suitability decisions, and already Owner-only authoring/upload/select/publication
routes retain their existing scopes. Guest/public Catalogue reads and owner-scoped personal
Catalogue linking/matching remain unchanged.

## Alternatives rejected

- **Keep reviewer approval and treat only the last cohort action as publication.** Rejected because
  the authoritative domain contract defines `CatalogueMedia.approved` as publication and
  contribution approval/merge execution already mutate the canonical graph.
- **Add reviewer recommendation and Owner countersignature states.** Deferred. It requires product,
  schema, API, migration, UI, and historical-state decisions that are not necessary for R1C.
- **Delete contribution tables or pending rows.** Rejected because it destroys provenance,
  evidence, audit, and user history.
- **Remove all reviewer access.** Rejected because delegated evidence inspection and
  non-publishing review remain part of PRD-01.

## Consequences and follow-up

R1C can be delivered without a database migration and without changing Catalogue or Collection
UUIDs. Direct API calls cannot bypass the UI removals. Existing reviewer URLs remain useful for
inspection but must not render Owner-only mutation controls.

R2 may design a clearer Owner/reviewer workspace and, only after a separate product decision,
introduce a durable reviewer-recommendation/countersignature workflow. Until then, the authorization
matrix above is the complete contract.
