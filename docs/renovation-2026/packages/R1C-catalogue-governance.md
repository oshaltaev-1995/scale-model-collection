# Package R1C — Owner-Admin-Only Catalogue Governance

> **Later amendment:** the Revised R2B.2 Owner Contract makes Catalogue Reviewer read-only for all
> global-media queues/state. R1C's recorded media rejection/suitability permissions are historical;
> canonical contribution rejection and duplicate preview retain their separate scopes.

**Run:** `R1C-20261027-01`

**State:** complete

**Package verdict:** `PASS`

**Programme verdict:** `PARTIAL`

**Branch:** `codex/renovation-r1c`

**Verified base:** R1B `2808de25cbc36c935b5b97de1d28c7324bce69ef`

**Schema/data/deploy changes:** none

## Objective

Close repository-level policy issue `AUD9-002` by making the global Catalogue an
Owner-Admin-governed reference database. Ordinary Users and Catalogue Reviewers must not create
new contributions/corrections or independently change canonical records/publication. Delegated
non-publishing review, historical records, public read-only Catalogue access, and personal
Collection workflows remain intact.

## Architectural contract

[ADR-R1-001](../adr/ADR-R1-001-catalogue-governance.md) is the accepted R1C contract. It defines
the full Guest / Ordinary User / Catalogue Reviewer / Owner Admin permission matrix and supersedes
the earlier contribution, duplicate-merge, and media clauses identified in the source-of-truth
reconciliation.

The bounded model uses existing roles and states:

- **Guest:** allowlisted public Catalogue read only.
- **Ordinary User:** public read, Catalogue UUID use in their own Collection/Wishlist, and
  owner-scoped history/withdrawal for old pending contributions; no new proposal write.
- **Catalogue Reviewer:** delegated queues, evidence inspection, duplicate preview, rejection, and
  non-publishing suitability work; no canonical or publication mutation.
- **Owner Admin:** canonical authoring/edit/lifecycle, historical contribution approval, merge
  execution, shared-media publication state, sources/provenance, and final publication.

No recommendation/countersignature state machine is introduced. A future one requires a separate
product/schema/API package.

## Included

- server-side Owner Admin enforcement on the legacy contribution create compatibility endpoint,
  contribution approval, duplicate merge execution, and Catalogue-media publication-state
  mutations;
- preservation of reviewer queue/read/preview/reject/suitability operations that do not grant
  publication;
- removal of contribution/correction creation from primary navigation, public Catalogue detail,
  linked/unlinked physical-item surfaces, and the active frontend service;
- conversion of the contribution page to authenticated history/delegated review, with approval
  shown only to Owner Admin;
- Owner-only duplicate confirmation while retaining reviewer comparison and preview;
- preservation of all Catalogue UUIDs, contributions, media, rights, provenance, audit/social
  history, pending statuses, and personal `CollectionItem` data;
- authoritative contract reconciliation, historical-document supersession notices, PRD-01/ADR
  closure, and the owner-approved Production Freeze;
- isolated role/security, frontend, i18n, browser, and R1A/R1B regression evidence.

## Excluded

- deletion, migration, automatic resolution, or bulk processing of Catalogue/history/media data;
- a new reviewer recommendation or Owner countersignature state;
- R2 administrative redesign, R1D, R3–R8 implementation, or UX polish;
- Catalogue image generation or mass image work;
- production access/change, merge to `main`, deployment, release migration, or QA-data cleanup;
- changes to R1A publication-consent controls, R1B Guest Catalogue continuity, Exchange policy,
  or personal Collection authorization.

## Endpoint boundary

The following routes become or remain Owner Admin only:

- `POST /api/v1/catalogue-contributions`;
- `POST /api/v1/catalogue-contribution-reviews/{id}/approve`;
- `POST /api/v1/catalogue-merge-reviews/execute`;
- `POST /api/v1/catalogue/review/media/{id}/approve`;
- `POST /api/v1/catalogue/review/media/{id}/hide`;
- `POST /api/v1/catalogue/review/media/{id}/unhide`;
- `POST /api/v1/catalogue/review/media/{id}/primary`.

Existing Owner-only canonical authoring, media upload/finalize/select, cohort
publish/unpublish, logo, and material-export routes remain unchanged. Reviewer queue/detail,
contribution/media rejection, duplicate candidates/preview, illustration review action, and
suitability decisions retain their bounded scopes.

## Historical workflow

- Existing approved/rejected/withdrawn contributions remain unchanged.
- Existing pending contributions remain pending until their author withdraws, a Reviewer/Owner
  rejects, or an Owner approves under the existing snapshot/staleness/locking checks.
- Contributor-scoped list/detail and pending withdrawal remain available.
- No UUID, foreign key, payload, evidence reference, review identity, provenance assertion, audit
  event, or social activity is rewritten or removed.
- Previously published historical contribution activity remains historical evidence; it is not a
  new write entry point.

## Acceptance matrix

| Requirement | Result | Evidence |
|---|---|---|
| No Guest/Ordinary/Reviewer contribution creation | `PASS` | Direct backend 401/403 matrix; zero new contribution rows. |
| Owner historical approval; Reviewer rejection only | `PASS` | Retained pending rows move only through authorized withdrawal/reject/Owner approval; canonical assertion included. |
| Reviewer preview; Owner merge execution | `PASS` | Reviewer preview succeeds, direct execution is 403/non-mutating; Owner UI executes synthetic plan. |
| Media publication state Owner-only | `PASS` | Direct Reviewer 403 for approve/hide/unhide/primary/select; Owner lifecycle and existing cohort publication pass. |
| No user-facing proposal path | `PASS` | Full frontend units plus RU/EN 390/320 px Playwright; no form/nav/detail/physical-item CTA. |
| Public read and personal Collection unchanged | `PASS` | Focused Catalogue/Collection tests and 4/4 real isolated R1B browser regression; no DTO/schema change. |
| R1A privacy controls unchanged | `PASS` | 40 focused changed-module privacy tests; R1A application sources untouched. |
| Data/history preservation | `PASS` | No migration; historical-row, graph non-mutation, provenance/reference regressions. |
| Documentation and freeze reconciled | `PASS` | ADR/source-of-truth updates, valid Markdown links, clean diff checks. |

## Operational boundary

Host/operator Catalogue tooling remains a trusted offline operational boundary and is not exposed
as an end-user HTTP route. It may be used only through the existing audited operator process with
explicit Owner authorization. R1C neither runs that tooling nor treats it as Reviewer application
authority.

## Rollback

R1C has no schema or data migration. A normal Git revert of its application/documentation commit
restores the previous route/UI policy. No production rollback exists because the package does not
touch production.

## Stop condition

Stop after R1C. R1D, R2, release gating, merge, migration, and deployment require separate owner
authorization under the Production Freeze.
