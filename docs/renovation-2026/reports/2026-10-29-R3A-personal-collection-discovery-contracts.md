# R3A Personal Collection Discovery, Display Contracts & Implementation Plan — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized documentation-only package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3a` from
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`

**Final tested R2 code:** `e8cd4ba441ec1d8ca18421fe5e89a6fcbfe33bd9`

**Alembic:** unchanged sole head `20261029_0067`

## Result

R3A completed the authorized source/API/UX discovery without changing runtime behavior. The
current-state matrix, personal-image resolution behavior, physical-item interaction map,
Navigator/multi-Collection API contract and five-package implementation sequence are centralized
in [R3 Personal Collection Contracts](../design/R3-personal-collection-contracts.md). The package
record is [R3A Personal Collection Discovery](../packages/R3A-personal-collection-discovery-contracts.md).

The subsequent independent review outcome is now recorded truthfully: R2D.2D.3 and the planned R2
functional scope are accepted at cumulative HEAD `0ed81f5...`, after the historical D.3 local
report. Renovation remains `PARTIAL`; production remains frozen and untested.

## Inspection scope

R3A read the authoritative product/domain/MVP/architecture/security/native/local contracts,
renovation decisions/status/backlog/roadmap, ADR-R2-002, the R2 blueprint and R2D.2D.3 closeout. It
then inspected the exact-baseline implementation and relevant existing tests for:

- Collection and physical-item CRUD, ownership/default/lifecycle/valuation behavior;
- Collection list and all-Collection personal search filters, sorts and pagination;
- private-media upload, processing, derivatives, grants, primary/order/delete behavior;
- item detail/photo/fallback/error and navigation behavior;
- acquisition, packaging, Tags, Collection-local category/characteristic behavior;
- Catalogue image projection and merge linkage;
- Analytics scopes and currency/category aggregation;
- public profile and bearer-share safe projections;
- local/native IndexedDB/OPFS photo and portable transfer boundaries.

All findings are labelled **implemented**, **partial**, **missing**, **decision needed**,
**approved target** or **proposed**. No inspected test was reported as executed.

## Key findings

1. The physical-item model and private-media pipeline are reusable; no second Collection or media
   system is justified.
2. The existing detail fallback is partial: it accepts only Catalogue prototype illustrations.
   Catalogue photographs and list/search fallback are missing.
3. A failed private-media request is already treated differently from no media on detail. The R3
   contract preserves and generalizes this fail-truthful behavior rather than silently substituting
   Catalogue media.
4. List/search image enrichment is page-bounded but still creates delivery grants per row and a
   storage error can fail the response. R3B needs set-wise metadata resolution and isolated image
   delivery failure without per-item SQL.
5. Existing filters and natural model-number ordering are substantial, but URL durability and the
   approved date/exact/seller/price dimensions are absent.
6. Analytics correctly separates currencies and Collection-local category identities, but has no
   selected-owned subset.
7. Public/share DTOs already form the correct privacy boundary: they exclude private photos,
   finances, seller/source, private notes, Tags and characteristics. R3 does not widen it.
8. Local/native storage is deliberately separate from server Collections. R3 may improve local
   photo controls but must not invent synchronization or treat an offline Catalogue snapshot as
   current publication authority.

## R2 closeout disposition

- independent R2 repository/package `PASS`: recorded at `0ed81f5...`;
- `AUD9-005`: historical R2B.2B wording retained, current status reconciled to completed
  R2C.1/R2C.2 aggregate/batch work;
- `R2-UI-001`, `R2-UI-002`, `R2-UI-003`: still open for R6;
- revoked-filter local 10k observation: `1731.848 ms`, retained for a later gate, not an SLA;
- live cursors, 12-predecessor return window, bundle/CSS warnings: retained limitations;
- no extra R2 correction, runtime gate or visual package was started.

## Proposed implementation and decisions

The recommended first implementation package is **R3B**, a server-side owner-private set-wise
display resolver plus one useful Collection-card/detail vertical slice. It reuses existing private
media and authoritative Catalogue publication predicates, requires no expected schema change and
must prove constant SQL query count, privacy, real processing/delivery behavior and list/detail
source parity.

R3C then addresses physical-item/photo continuity; R3D adds the single-Collection Navigator; R3E
adds selected-owned browsing; R3F adds selected-owned Analytics. None is authorized by R3A.

Before the affected slices, the Owner should choose:

- optional personal `issue_number` (recommended) versus another explicit magazine-issue policy;
- **Acquisition price** across recorded acquisition types (recommended) versus
  purchase-only semantics labelled **Purchase price**.

## Validation performed

| Check                                              | Result                                                     |
| -------------------------------------------------- | ---------------------------------------------------------- |
| exact starting branch/HEAD and ancestry            | pass; `codex/renovation-r2d2d3` at required `0ed81f5...`   |
| origin/upstream equality and clean baseline        | pass; divergence `0/0`, no conflicting changes             |
| package branch                                     | `codex/renovation-r3a` created from the exact baseline     |
| Alembic chain                                      | sole head `20261029_0067`; unchanged                       |
| targeted source/contracts/existing-test inspection | complete; no runtime execution claimed                     |
| application/schema/dependency diff                 | none                                                       |
| documentation formatting/path/link consistency     | pass at closeout                                           |
| final branch/upstream/worktree                     | recorded by final Git handoff after the documentation push |

No backend, Angular, Playwright, optimized build, migration upgrade/downgrade or production command
was run; none was required for this documentation-only package.

## Limitations and stop

The contracts intentionally do not claim runtime performance, browser acceptance or production
behavior. The selected-Collection maximum of 50 is a proposed bound pending measured evidence. The
issue-number and price-label decisions are unresolved. Offset paging remains a live-view proposal,
not snapshot isolation.

Production and real user/Catalogue/media data remain unchanged and `NOT TESTED`. No PR, main merge,
release candidate, deployment, factory, R3 implementation, R4, R5, R6 or R7 work occurred. Stop
after the normal `codex/renovation-r3a` documentation push.
