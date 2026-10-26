# Renovation Decision Register

**Status:** R1B record. `BRIEF-RECORDED DIRECTION` means the owner-supplied roadmap describes a
prior product agreement. It is planning context, not fresh authorization to implement and not
proof that the authoritative contract has already changed. `OWNER-APPROVED` records a direct
decision in the current renovation programme; implementation still requires the relevant package.

## Product directions from the owner brief

| ID | Direction | R0 state | Implementation condition |
|---|---|---|---|
| PRD-01 | Catalogue authoring is owner-admin only; retire ordinary-user contribution/correction writes while preserving history. | `BRIEF-RECORDED DIRECTION`; `CONFLICT` with current contribution contracts and live routes. | Obtain package approval; decide reviewer authoring scope; update ADR/source of truth; enforce server-side before UI removal. |
| PRD-02 | Catalogue reference records and physical collection items remain separate. | `BRIEF-RECORDED DIRECTION`, also a current invariant. | Preserve throughout every package. |
| PRD-03 | Guests can move continuously from Catalogue list to public detail. Exchange offers remain participant-only. | `OWNER-APPROVED` for R1B on 2026-10-27; implemented and fix-verified on the R1B work branch, not deployed. | Preserve anonymous list/detail/navigation and prevent guest Exchange requests. Any public-Exchange policy change requires a separate owner decision. |
| PRD-04 | Personal item photo has priority; approved Catalogue image is a labelled fallback. | `BRIEF-RECORDED DIRECTION`, partial implementation. | Preserve private-media boundary and add consistent card fallback. |
| PRD-05 | `description` and `private_notes` remain distinct. | `BRIEF-RECORDED DIRECTION`, also implemented. | No schema collapse. |
| PRD-06 | Acquisition, packaging, tags, categories, and characteristics are retained. | `BRIEF-RECORDED DIRECTION`, core implemented. | Regression coverage in R3/R4. |
| PRD-07 | One removal experience covers disposition and mistaken entry; recoverable deletion must not create a foreign item. | `BRIEF-RECORDED DIRECTION`; `CONFLICT` for an owned mistaken item. | ADR-R4-001 and package approval before changing lifecycle or deletion rules. |
| PRD-08 | Social relationship is subscription/follow, with optional public handle and opt-in search. | `BRIEF-RECORDED DIRECTION`, directory/search missing. | ADR-R5-001 privacy and messaging policy. |
| PRD-09 | Theme icons are semantically clear; Support heart stays terracotta; Wishlist heart is filled only when selected. | `BRIEF-RECORDED DIRECTION`, polish pending. | R6 visual/accessibility evidence. |
| PRD-10 | Maker/series destinations are consistent, including NAP and Saratov. | `BRIEF-RECORDED DIRECTION`, partial. | Define stable destination URLs and redirects. |
| PRD-11 | Apps page presents web first. | `BRIEF-RECORDED DIRECTION`, not implemented. | R6 content/layout change. |
| PRD-12 | Footer information architecture is improved consistently. | `BRIEF-RECORDED DIRECTION`, detailed target pending. | R6 design spec and responsive checks. |
| PRD-13 | Do not introduce avatar upload automatically. | `BRIEF-RECORDED CONSTRAINT`. | Any avatar work needs a separate owner decision and privacy/storage design. |
| PRD-14 | Lost/disposed are de-emphasized in main analytics UI without deleting backend states/history. | `BRIEF-RECORDED DIRECTION`. | R6 presentation-only change plus regression. |
| PRD-15 | R7 uses exact approved media style; retired factory/matcher remain off. | `BRIEF-RECORDED CONSTRAINT`. | Explicit cohort, rights, owner review, dry-run, and rollback. |
| PRD-16 | Social UI is simplified without discarding working social data. | `BRIEF-RECORDED DIRECTION`. | R5 interaction map before visual work. |
| PRD-17 | Existing saved public models/items, collections, and Community posts become one user-facing destination with filters. | `BRIEF-RECORDED PROPOSAL`, pending detailed sign-off. | ADR-R5-002 defines aggregation, pagination, unavailable states, removal, refresh, and navigation; Wishlist remains separate. |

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

## ADR candidates

### ADR-R1-001 — Retire ordinary Catalogue contributions

**Brief-recorded direction:** ordinary users lose new contribution/correction writes while
historical submissions remain preserved. Implementation still requires explicit package approval.

**Decision still needed:** whether reviewers may author or only review, how pending submissions are
handled, and which source-of-truth clauses explicitly supersede the old contribution contract.

Current approved docs and implementation allow an authenticated user to create, list, inspect, and
withdraw a contribution. The new direction forbids that path. If approved, the safe sequence is:

1. update the authoritative role contract;
2. reject ordinary-user writes server-side while preserving read/history and existing rows;
3. cover owner, reviewer, ordinary-user, and guest authorization;
4. remove or replace contribution and correction UI entry points;
5. document handling of pending historical contributions.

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
