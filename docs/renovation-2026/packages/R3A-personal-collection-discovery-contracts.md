# R3A Personal Collection Discovery, Display Contracts & Implementation Plan

**Date:** 2026-10-29

**Status:** `PASS` for the authorized documentation-only package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2d3` at
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`

**Final tested R2 code:** `e8cd4ba441ec1d8ca18421fe5e89a6fcbfe33bd9`

**Package branch:** `codex/renovation-r3a`

**Alembic:** unchanged sole head `20261029_0067`

## Boundary

R3A is discovery and documentation only. It reconciles the accepted PRD-04, PRD-18 and PRD-19
directions with the personal-collection implementation at the exact R2 closeout baseline. The
authoritative discovery result is
[R3 Personal Collection Contracts](../design/R3-personal-collection-contracts.md).

The package changes no application source, template, style, schema, dependency, build
configuration, data, route or API. It creates no mockup, test fixture, migration or runtime
feature. R3B and every later package require separate authorization.

## R2 closeout reconciliation

The Owner-provided independent review outcome accepts R2D.2D.3 and closes the planned R2
functional scope at repository/package level at cumulative HEAD
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`. This acceptance happened after the D.3 local report;
the historical report correctly remains a local `PASS` with acceptance pending at the time it was
written.

The Renovation programme remains `PARTIAL`. Production is unchanged, `NOT TESTED` and
`NOT DEPLOYED`. R3A retains rather than closes:

- `R2-UI-001`, published-state success distinction, for R6;
- `R2-UI-002`, light-sidebar Appearance contrast, for R6 accessibility;
- `R2-UI-003`, Timeline/Logos/media-audit proportions and mobile density, for R6;
- live audit cursors and the bounded 12-predecessor return window;
- inherited initial-bundle and near-limit component-CSS warnings;
- the local 10,000-row revoked-filter observation of `1731.848 ms`, as a later performance/release
  gate input and explicitly not a production SLA.

`AUD9-005` is now reconciled without rewriting its original R2B.2B finding: R2C.1 supplied the
server-paged visual queue/readiness preview and R2C.2 supplied bounded durable selective batch
publication. The old statement that aggregate/batch work “remains R2C” is retained as historical
context, while the current disposition records the completed packages and no deployment.

## Source-verified findings

### Capabilities to reuse

- the domain already models one physical `CollectionItem`, optional Catalogue linkage, multiple
  owned Collections with one default and separate owner-private acquisition/media facts;
- server private media already has upload/finalize/worker processing, derivatives, primary,
  ordering and deterministic promotion after primary deletion;
- Collection browsing already supports useful filters, bounded pagination and natural
  model-number ordering;
- Analytics already applies lifecycle/valuation rules, keeps currencies separate and preserves
  Collection identity for local categories;
- dedicated public/share DTOs exclude private media, financial and other owner-private facts;
- server collections and local/native IndexedDB/OPFS collections already have an explicit portable
  transfer boundary and no implicit synchronization.

### Real gaps

- owner item detail has an illustration-only Catalogue fallback; eligible Catalogue photographs
  are absent, and list/all-Collection projections have no Catalogue fallback or source metadata;
- personal-media delivery failure is distinguishable on detail, but list grant failure can fail the
  response and no shared source/delivery contract spans cards and detail;
- Collection filters, sort, page and display mode are component memory rather than durable URL
  state; item return uses a static route and route identity is snapshot-based;
- acquisition/production range, exact model/issue, seller, price/presence and their approved sorts
  are missing from the Navigator;
- Analytics supports `all` or one Collection, not an ownership-checked selected subset;
- no personal `issue_number` exists, so standalone magazine items cannot truthfully obtain exact
  issue navigation from an optional Catalogue link;
- local photo records contain order/primary fields, but the local workspace does not expose full
  server-equivalent primary/reorder behavior.

No runtime check was needed to establish these facts. They were verified from the baseline source,
contracts and existing test inventory; the tests were inspected, not rerun.

## Accepted display contract

Owner-private surfaces resolve, in order:

1. the valid ready personal primary photo;
2. otherwise the first ready active personal photo in deterministic stored order;
3. otherwise the eligible currently published Catalogue `photograph` or
   `prototype_illustration` for the linked canonical item;
4. otherwise the OMA placeholder.

A personal image request/delivery failure is not absence and must not silently select the
Catalogue fallback. Processing and failed-upload state is presented separately from the currently
displayable source. Deleting the last ready personal photo restores an eligible Catalogue fallback
without copying bytes. Public and bearer-share projections remain Catalogue-only and never expose
personal media.

The proposed implementation is a set-wise owner-private backend resolver shared by list, combined
search and item detail. It reuses the authoritative Catalogue publication projector, pages items
before enrichment, keeps SQL query count constant with page size and returns explicit source,
content-kind, delivery and personal-media state. The proposal requires no schema change.

## Navigator and scope contract

R3A specifies exact, bounded semantics for acquisition/production intervals and precision,
presence filters, exact model numbers, seller and currency-qualified acquisition price. It keeps
creation time, acquisition date, scale-model production date and prototype year separate, and it
keeps issue, article and model numbers separate. `A2` exact search never matches `A20`; natural
ordering remains stable.

The proposed combined browse API evolves the existing owner-private personal search rather than
creating another collection system. One or several requested Collection IDs are validated in one
owner-qualified operation, mixed-owner scope fails as a whole, distinct physical items never
collapse through a shared Catalogue link and paging remains server-bounded. Selected Analytics
extends the existing aggregate endpoint, retaining currency groups, category Collection identity,
lifecycle and valuation rules.

## Decisions still needed

Only the affected implementation slices need these product choices:

1. **Magazine issue storage:** R3A recommends an optional personal `issue_number`, independent of
   article/model number and available to standalone items. This is not schema authorization.
2. **Price wording and eligibility:** R3A recommends **Acquisition price** over any recorded
   acquisition, always qualified by currency. If the Owner chooses **Purchase price**, filters and
   sorting should be restricted to `acquisition_type=purchase`.

The recommended selected-scope implementation bound of 50 owned Collections is also proposed and
must be confirmed by measured query evidence; it is not a product-policy decision.

## Proposed separately authorized sequence

1. **R3B — Owner personal-image resolver and Collection-card vertical slice.** Complete personal
   photo -> eligible Catalogue photograph/illustration -> placeholder for server list/card/detail,
   with truthful delivery state and no N+1 queries.
2. **R3C — Physical-item and photo workspace continuity.** Add route-driven identity, return and
   dirty-state behavior, edit/error focus and coherent 1/2/10-photo management, including safe
   local primary/order parity where justified.
3. **R3D — Single-scope Collection Navigator.** Add exact/date/seller/price/presence filters, new
   sorts and durable URL state for one Collection.
4. **R3E — Selected-owned Collection browsing.** Extend the same Navigator to one, several or all
   owned server Collections with all-or-nothing ownership validation.
5. **R3F — Selected-owned Collection Analytics.** Apply the same scope to set-wise aggregates while
   keeping currencies and Collection-local categories truthful.

The detailed in/out scope, dependencies, acceptance cases and gates are recorded once in the design
document. No listed package starts automatically.

## Validation and stop

R3A validation is limited to the appropriate documentation gate:

- exact Git baseline, upstream and clean-worktree preflight;
- sole Alembic head verification;
- targeted source, contract and existing-test inspection;
- changed-document formatting, link/path and diff-scope checks;
- final branch/upstream equality and clean-worktree verification after push.

No backend, Angular, browser, build, migration or production test is claimed. OPS-01 remains active.
Stop after the ordinary documentation commit and branch push.
