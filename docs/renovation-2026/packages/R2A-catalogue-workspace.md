# R2A — Catalogue Administration Workspace Foundation

> Historical R2A contract: its unresolved ADR-R2-001 stop was superseded on 2026-10-27 by the
> Owner-accepted Option A and the separately tested R2B.1 package.
> ADR-R2-002/R2B.2A later introduced independent item checkpoints and made Catalogue Reviewer
> read-only for global media; this package remains historical R2A evidence.

**Status:** `PASS` at repository/package level; not merged or deployed

**Authorized:** 2026-10-27

**Verified base:** R1D `428cda5dcd8da03759fa3ec8e95c85ae76981d37`

**Branch:** `codex/renovation-r2a`

## Objective

R2A makes the existing Catalogue administration routes understandable as one workspace without
creating a second admin application or changing the backend domain. It applies PRD-18, **Simple
Surface, Powerful Core**, to the first bounded UI slice:

- make Records, Images, Review queue, Duplicates and Logos discoverable according to role;
- make Catalogue record creation and editing clear, responsive and keyboard-operable;
- close the confirmed Catalogue-authoring instances of `AUD9-003`, `AUD9-006`, `AUD9-007`,
  `AUD9-008` and `AUD9-009`;
- map the real record/media/review/selection/publication lifecycle before proposing R2B;
- preserve every existing route, API, UUID, state, right, provenance record and role boundary.

R2A does not implement the guided media workflow proposed for R2B. The product choices required by
that workflow are recorded, but not accepted, in
[ADR-R2-001](../adr/ADR-R2-001-catalogue-media-publication-boundary.md).

## Actual lifecycle contract

The desired human journey is not one backend state machine. R2A found five independently durable
axes:

| Axis               | Current contract                                                                                                                                                                     | Mutation authority                                                                                                           |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Catalogue record   | Manufacturer, Series and CatalogueItem use `draft`, `published` and `archived`, with optimistic `lock_version`. HTTP create starts in `draft`; publish/archive are explicit.         | Owner Admin                                                                                                                  |
| CatalogueMedia     | Upload/processing/moderation runs through `awaiting_upload`, `quarantined`, `processing`, `pending_review`, `approved`, `rejected`, `withdrawn`, `hidden`, `duplicate` and `failed`. | Owner uploads/finalizes/approves/hides/restores; Reviewer or Owner may reject and use bounded non-publishing review actions. |
| Suitability        | Append-only `suitable` or `replacement_required`, bound to one selection fingerprint, media checksum and item version.                                                               | Catalogue Reviewer or Owner Admin                                                                                            |
| Current candidate  | Append-only active selection with factory/manual/migration source; resolver can fall back to a published factory attempt or approved primary before an explicit selection exists.    | Owner Admin selects.                                                                                                         |
| Cohort publication | Immutable manufacturer/series/presentation-group publication plus member snapshots under `complete-reviewed-series-v1`.                                                              | Owner Admin publishes/unpublishes; Reviewer may inspect readiness.                                                           |

`suitable` is not a publication action. A public image additionally requires an active matching
cohort snapshot, the current matching suitable decision, approved canonical media, an unchanged
checksum and the requested derivative. Any failed predicate produces the placeholder. The exact
map, source locations, screen inventory and replacement flow are in the
[R2 workspace blueprint](../design/R2-catalogue-workspace-blueprint.md).

## Implemented UI slice

### Role-correct workspace navigation

Existing URLs and guards remain authoritative:

| Destination       | Existing route            | Guest / Ordinary | Reviewer | Owner |
| ----------------- | ------------------------- | ---------------: | -------: | ----: |
| Public Catalogue  | `/catalogue`              |              Yes |      Yes |   Yes |
| Catalogue records | `/catalogue/manage`       |               No |       No |   Yes |
| Images            | `/catalogue/media`        |               No |       No |   Yes |
| Review queue      | `/catalogue/media-review` |               No |      Yes |   Yes |
| Duplicates        | `/catalogue/duplicates`   |               No |      Yes |   Yes |
| Logos             | `/catalogue/logos`        |               No |       No |   Yes |

The main navigation now exposes those existing destinations with concise names. Frontend visibility
is only orientation; `ownerAdminGuard`, `catalogueManagerGuard` and backend authorization remain the
security boundaries.

The Images empty target now directs an Owner to Catalogue records and the existing **Review or
upload images** link, rather than telling the Owner to start from a personal Collection item.

### Record authoring

- New and existing forms use entity-specific **manufacturer**, **series** and **model** headings.
- Canonical name guidance is visible before the first save and retains the post-create immutable
  explanation.
- Name and manufacturer/publisher show visible **Required** markers and accessible required
  semantics.
- Save and Save-and-next expose the exact missing prerequisite or the saving state.
- New record and existing-record selection move keyboard focus and the viewport to the editor.
- Narrow layouts add **Back to records** without changing browser history or the selected record.
- Manufacturer / Series / Models use a semantic tablist with roving focus, Arrow keys, Home/End,
  horizontal scrolling and a visible continuation hint.
- Grid and tab containers explicitly permit min-content shrinkage, preventing 320 px horizontal
  page overflow.
- A disabled searchable picker can no longer clear its locked selection.

Create still calls the existing authoring endpoint and returns a `draft`. R2A adds no implicit
publish call. Update and publish/archive keep their separate actions and optimistic-lock versions.
Only a real authoring stale-version response (HTTP 412 or
`CATALOGUE_AUTHORING_VERSION_CONFLICT`) opens the reload path; unrelated 409 domain conflicts keep
the ordinary save-error path and do not show **Reload latest version**.

## Permission and data boundary

ADR-R1-001 is unchanged:

- Guest and Ordinary User retain only public Catalogue access and their existing personal
  Collection/Wishlist scopes.
- Catalogue Reviewer sees Review queue and Duplicates, may perform only the delegated
  non-publishing operations already allowed by the backend, and never sees Owner Records, Images or
  Logos navigation.
- Owner Admin retains canonical authoring, shared media administration, candidate selection,
  cohort publication, merge execution and logo management.

R2A changes no endpoint, DTO, model, migration, feature flag, database row, object-store object,
Catalogue UUID or relation. Historical contributions, media, rights, provenance, selections,
decisions, cohort snapshots, merge history and audit events remain intact.

## Acceptance contract

The package gate requires:

1. Angular unit coverage for navigation by role, required fields, draft creation, editor reveal,
   tab keyboard behavior, picker disabling, failure retention and true conflict recovery.
2. EN/RU translation parity, lint, formatting and localized production builds.
3. Deterministic Playwright coverage for Owner/Reviewer/Ordinary navigation; 1440, 768, 390 and
   320 px; Light/Dark; EN/RU; keyboard/focus; no horizontal overflow; draft create/edit; service
   error; and version conflict.
4. Existing direct backend role/security and lifecycle regressions in an isolated test database,
   because browser route mocks are not proof of backend authorization.
5. Focused R1A-R1D regressions appropriate to this UI-only package.
6. Privacy-safe before/after screenshots from the exact R1D base and R2A candidate, with SHA-256
   checksums in the run report.

The browser suite fails every unhandled API request. Its synthetic records, UUIDs and identities
exist only in route fixtures and its screenshots redact UUID/email-shaped values. This provides
repeatable UX evidence, not a live-backend browser claim.

## Excluded and stopped

- no new end-to-end media flow, workspace DTO, queue API or combined mutation;
- no change to approval, primary, selection, suitability, cohort or public-image semantics;
- no Reviewer recommendation/countersignature state or permission change;
- no decision on cohort membership, publish concurrency, post-merge media state or
  primary-versus-selection behavior;
- no Catalogue image generation, mass processing or publication;
- no R3-R7 work, production access, deployment, migration or merge to `main`.

R2B domain work is stopped until the Owner accepts or rejects the choices in ADR-R2-001. A purely
presentational follow-up must still be separately authorized. OPS-01 remains active.

## Rollback

R2A has no schema or stored-data change. A normal Git revert of its frontend and documentation
commit restores the previous navigation/editor presentation. There is no production rollback
because production is untouched.
