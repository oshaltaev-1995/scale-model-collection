# Renovation Decision Register

**Status:** R2A record. `BRIEF-RECORDED DIRECTION` means the owner-supplied roadmap describes a
prior product agreement. It is planning context, not fresh authorization to implement and not
proof that the authoritative contract has already changed. `OWNER-APPROVED` records a direct
decision in the current renovation programme; implementation still requires the relevant package.

## Product directions from the owner brief

| ID     | Direction                                                                                                              | R0 state                                                                                                              | Implementation condition                                                                                                                             |
| ------ | ---------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| PRD-01 | Catalogue authoring is owner-admin only; retire ordinary-user contribution/correction writes while preserving history. | `OWNER-APPROVED` for R1C on 2026-10-27; resolved by ADR-R1-001 and fix-verified on the R1C work branch, not deployed. | Enforce Owner-only canonical/publication mutations; preserve delegated non-publishing review and all historical records.                             |
| PRD-02 | Catalogue reference records and physical collection items remain separate.                                             | `BRIEF-RECORDED DIRECTION`, also a current invariant.                                                                 | Preserve throughout every package.                                                                                                                   |
| PRD-03 | Guests can move continuously from Catalogue list to public detail. Exchange offers remain participant-only.            | `OWNER-APPROVED` for R1B on 2026-10-27; implemented and fix-verified on the R1B work branch, not deployed.            | Preserve anonymous list/detail/navigation and prevent guest Exchange requests. Any public-Exchange policy change requires a separate owner decision. |
| PRD-04 | Personal item photo has priority; approved Catalogue image is a labelled fallback.                                     | `BRIEF-RECORDED DIRECTION`, partial implementation.                                                                   | Preserve private-media boundary and add consistent card fallback.                                                                                    |
| PRD-05 | `description` and `private_notes` remain distinct.                                                                     | `BRIEF-RECORDED DIRECTION`, also implemented.                                                                         | No schema collapse.                                                                                                                                  |
| PRD-06 | Acquisition, packaging, tags, categories, and characteristics are retained.                                            | `BRIEF-RECORDED DIRECTION`, core implemented.                                                                         | Regression coverage in R3/R4.                                                                                                                        |
| PRD-07 | One removal experience covers disposition and mistaken entry; recoverable deletion must not create a foreign item.     | `BRIEF-RECORDED DIRECTION`; `CONFLICT` for an owned mistaken item.                                                    | ADR-R4-001 and package approval before changing lifecycle or deletion rules.                                                                         |
| PRD-08 | Social relationship is subscription/follow, with optional public handle and opt-in search.                             | `BRIEF-RECORDED DIRECTION`, directory/search missing.                                                                 | ADR-R5-001 privacy and messaging policy.                                                                                                             |
| PRD-09 | Theme icons are semantically clear; Support heart stays terracotta; Wishlist heart is filled only when selected.       | `BRIEF-RECORDED DIRECTION`, polish pending.                                                                           | R6 visual/accessibility evidence.                                                                                                                    |
| PRD-10 | Maker/series destinations are consistent, including NAP and Saratov.                                                   | `BRIEF-RECORDED DIRECTION`, partial.                                                                                  | Define stable destination URLs and redirects.                                                                                                        |
| PRD-11 | Apps page presents web first.                                                                                          | `BRIEF-RECORDED DIRECTION`, not implemented.                                                                          | R6 content/layout change.                                                                                                                            |
| PRD-12 | Footer information architecture is improved consistently.                                                              | `BRIEF-RECORDED DIRECTION`, detailed target pending.                                                                  | R6 design spec and responsive checks.                                                                                                                |
| PRD-13 | Do not introduce avatar upload automatically.                                                                          | `BRIEF-RECORDED CONSTRAINT`.                                                                                          | Any avatar work needs a separate owner decision and privacy/storage design.                                                                          |
| PRD-14 | Lost/disposed are de-emphasized in main analytics UI without deleting backend states/history.                          | `BRIEF-RECORDED DIRECTION`.                                                                                           | R6 presentation-only change plus regression.                                                                                                         |
| PRD-15 | R7 uses exact approved media style; retired factory/matcher remain off.                                                | `BRIEF-RECORDED CONSTRAINT`.                                                                                          | Explicit cohort, rights, owner review, dry-run, and rollback.                                                                                        |
| PRD-16 | Social UI is simplified without discarding working social data.                                                        | `BRIEF-RECORDED DIRECTION`.                                                                                           | R5 interaction map before visual work.                                                                                                               |
| PRD-17 | Existing saved public models/items, collections, and Community posts become one user-facing destination with filters.  | `BRIEF-RECORDED PROPOSAL`, pending detailed sign-off.                                                                 | ADR-R5-002 defines aggregation, pagination, unavailable states, removal, refresh, and navigation; Wishlist remains separate.                         |

## Owner-approved programme principle

### PRD-18 — OMA VERSTAS: Simple Surface, Powerful Core

**Decision:** `OWNER-APPROVED` on 2026-10-26 for R2–R6.

Future interface work should keep primary screens visually simple, airy, understandable, and
pleasant while preserving backend capabilities, data, audit history, and specialist workflows.

- Keep primary screens free of unnecessary explanations, borders, and technical detail.
- Make primary actions immediately apparent.
- Reveal advanced settings and complex operations progressively.
- Use one visual hierarchy for cards, spacing, and typography.
- Optimize ordinary collector workflows for simplicity; keep specialist functions in
  administrative tools.
- Treat RU/EN, mobile/desktop, Light/Dark, keyboard/focus, and accessibility as acceptance
  dimensions.
- Never delete capabilities or data merely to simplify presentation.

The owner-nominated reference [moyakollektsiya.ru](https://moyakollektsiya.ru/) is a high-level cue
for clarity and compactness only. Do not copy its design, branding, or components. The OMA VERSTAS
identity remains distinct.

This principle guides later authorized packages; it does not itself authorize UI implementation
and caused no redesign in R1A.

### PRD-03 — Guest Catalogue continuity with protected Exchange

**Decision:** `OWNER-APPROVED` on 2026-10-27 for R1B.

- Published Catalogue list, detail, public images/characteristics, refresh, back navigation, and
  manufacturer/series destinations are guest-accessible in RU and EN.
- `GET /api/v1/catalogue/items/{id}/exchange-offers` retains `ParticipantAuth`; R1B does not make
  Exchange offers public and does not change backend authorization.
- An anonymous Catalogue detail must not call that endpoint. When the Exchange capability is on,
  it presents a localized sign-in invitation; when off, it presents no Exchange section.
- Authenticated 401 responses still invoke the existing global session-expiry behavior. R1B adds
  no broad interceptor exception and does not weaken private Collection, Wishlist mutation,
  Messaging, or other participant-only actions.
- A later proposal to expose Exchange offers to guests is a separate policy decision and must stop
  for owner approval before implementation.

This decision authorized only R1B. It did not authorize production deployment, R1C, R2, redesign,
or Catalogue image work.

### PRD-01 — Owner-Admin-Only Catalogue Governance

**Decision:** `OWNER-APPROVED` on 2026-10-27 for R1C.

- The global Catalogue is centralized administrative reference data and remains distinct from a
  collector's physical `CollectionItem`.
- Ordinary Users and Catalogue Reviewers cannot create new contribution/correction rows or mutate
  canonical Catalogue records.
- Catalogue Reviewers retain delegated evidence inspection, queues, previews, suitability work,
  and negative review decisions that do not grant publication.
- Only Owner Admin may approve a historical contribution into canonical data, execute a duplicate
  merge, author/edit/publish/archive Catalogue records, or change a Catalogue-media publication
  state.
- Existing Catalogue UUIDs, data, media rows, rights, provenance, audit events, and historical
  contributions remain intact. Pending historical contributions are not auto-approved, rejected,
  migrated, or deleted.
- The exact matrix and endpoint boundary are normative in
  [ADR-R1-001](adr/ADR-R1-001-catalogue-governance.md).

This decision authorizes the bounded R1C policy/access correction and documentation reconciliation.
It does not authorize an administrative redesign, a new review-state machine, image processing,
production work, R2, or deployment.

### R2A — Catalogue Administration Workspace Foundation

**Decision:** `OWNER-AUTHORIZED` on 2026-10-27 from exact R1D HEAD
`428cda5dcd8da03759fa3ec8e95c85ae76981d37`.

- R2A may map the current Catalogue lifecycle and improve navigation, record creation/editing,
  responsive behavior, keyboard/focus behavior and explanatory copy on existing routes.
- It must preserve the R1C permission matrix, optimistic locking, separate draft/publish/archive
  actions, public Catalogue behavior, UUIDs, media/provenance/history and all backend states.
- It may propose R2B-R2D and an ADR where current contracts conflict, but it may not implement a new
  end-to-end media flow or silently choose new publication semantics.
- OPS-01 remains active; R2A authorizes no production access, merge, release gate or deployment.

This is package authorization, not an acceptance of ADR-R2-001 and not authorization for R2B.

### R2B.1 — Catalogue Media Publication Contract & Safety

**Decision:** `OWNER-AUTHORIZED` on 2026-10-27 from exact R2A HEAD
`c5598b8b06297ea28855534eef9887ff67fe43f2`.

- Accept ADR-R2-001 Option A and reconcile authoritative terminology.
- Use explicit active selection while preserving legacy `is_primary` fallback and all history.
- Implement the approved scope membership and optimistic expected-readiness contract when it fits a
  bounded, atomically testable slice.
- Preserve existing valid published images; withhold new, changed or removed members.
- Record, but do not implement, the conservative R2D merge contract.
- Do not build R2B.2 UI, R2C queue, R2D merge changes, image generation, migration or production
  work.

R2B.1 completed the bounded runtime/documentation slice without schema or data migration. OPS-01
remains active; no later package starts automatically.

## Owner-approved programme operations

### OPS-01 — Renovation Production Freeze

**Decision:** `OWNER-APPROVED` on 2026-10-27.

Renovation R1–R7 and the subsequent agreed UX polish should be completed predominantly as local
work-branch packages before the next accumulated production candidate is proposed. Local isolated
tests, documentation, small ordinary commits, and pushes of working branches continue.

- No successful package triggers deployment or a full production release gate automatically.
- The next accumulated release candidate, its immutable SHA, its full gate, and deployment each
  require separate owner authorization.
- Registration remains invitation-only and broad public launch is deferred pending the required
  RKN procedure; this operational context does not weaken any security, privacy, backup, rollback,
  or release control.
- A confirmed critical security incident may justify a separately proposed and separately approved
  hotfix and gate. No package or operator may invoke that exception unilaterally.
- Production remains unchanged throughout the freeze unless one of those explicit approvals is
  recorded.

## ADR candidates

### ADR-R1-001 — Owner-Admin-Only Catalogue Governance

**State:** `ACCEPTED` on 2026-10-27 under PRD-01.

The ADR defines the complete Guest / Ordinary User / Catalogue Reviewer / Owner Admin matrix,
preserves historical workflows without migration, and separates delegated non-publishing review
from canonical and publication mutations. See
[ADR-R1-001](adr/ADR-R1-001-catalogue-governance.md).

### ADR-R2-001 — Catalogue Media Publication Boundary

**State:** `ACCEPTED` on 2026-10-27; bounded safety implementation completed in R2B.1.

The Owner selected Option A, Layered Fail-Closed Publication. `CatalogueMedia.approved` is technical
approval; explicit active selection, current matching suitability and an Owner-authorized cohort
snapshot remain independent public gates. `/primary` remains legacy compatibility and is not
`/select`. Series, whole-manufacturer and presentation-group membership now follow the exact ADR
rules. Publish requires the Owner-reviewed readiness fingerprint and a coherent locked transaction;
public reads revalidate current item membership and the exact snapshot selection/decision/checksum.

Membership drift yields `update_required` without mass revocation: unchanged members may continue,
while new, changed and removed members fail closed. Merge execution is unchanged in R2B.1; R2D must
preserve original-UUID histories, avoid automatic publication transfer and require new review/
checkpoint for affected survivor media.

See [ADR-R2-001](adr/ADR-R2-001-catalogue-media-publication-boundary.md). Acceptance and R2B.1 do
not authorize R2B.2, R2C, R2D, production access, release or deployment.

### ADR-R4-001 — Mistaken-entry correction versus archive-first deletion

**Decision needed:** whether a newly created, still-owned physical item may enter recoverable
deletion without a disposition event.

The present invariant allows archive/delete only after a terminal lifecycle event. A product-level
mistake correction could be modelled as a dedicated tombstone/correction event, or as an explicit
exception. It must not silently manufacture a sale, exchange, gift, loss, disposal, or foreign
collection item. The decision must preserve audit, restore, import/export, analytics, and the
30-day purge contract.

### ADR-R5-001 — Discoverability, followers, and incoming messages

**Decision needed:** the opt-in fields and predicates for directory/search visibility, incoming
subscriber visibility, and DM initiation.

At minimum define: default-off discoverability; handle requirements; who can follow or message;
block filtering; whether followers are public; what opt-out/revocation does to search results and
old conversations; and which projections must use the same consent predicate.

### ADR-R5-002 — Unified Saved semantics

**Decision needed:** whether the owner approves one user-facing Saved destination over the existing
saved public models/items, collections, and Community posts.

R0 recommends an aggregate read model over the existing collection/item save store and Community
post save store. Direct Catalogue Wishlist represents acquisition intent and remains separate; this
proposal does not add a Catalogue bookmark or merge Wishlist. Detailed sign-off must cover the
stable all-sort, pagination, consent/unavailable states, removal, i18n, refresh, and navigation. It
must keep source-specific authorization/deletion semantics and avoid a destructive data migration.

### ADR-R3-001 — Public personal photos, only if ever requested

**Decision needed only before exposing any personal item media publicly.** Current contracts keep
personal media private even when an item or collection has public metadata. A change would require
per-photo consent, safe derivatives and DTOs, revocation, export/erasure, cache/share-link, and
object-storage rules. PRD-04 does not itself authorize this change.

## Operational documentation reconciliation

Early sections of authoritative `DEPLOYMENT.md` and open questions still describe a pre-deployment
state, while later sections and the current release report document live production, object
storage, backup, and email decisions. The release report is newer current-state evidence, but it
does not outrank `DEPLOYMENT.md` under `AGENTS.md`. The contradiction should be stopped/reported and
reconciled in a dedicated documentation package without silently rewriting history.
