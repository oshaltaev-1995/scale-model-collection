# R6A — Shared Design & Accessibility Reconciliation

**Date:** 2026-11-01 (Europe/Helsinki; isolated runtime audit began 2026-10-31)

**Status:** local `PASS` for the authorized discovery/current-state visual audit/design-contract
package; independent R6A acceptance pending

**Accepted base:** `codex/renovation-r5e` at
`36bbf17834489b68d2270ee81c961235d5fb6ade`

**Package branch:** `codex/renovation-r6a`

**Alembic:** migration files unchanged; isolated PostgreSQL reports sole/current
`20261031_0071`, `alembic check` clean

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R6A establishes the current visual and accessibility contract before implementation. It combines
targeted source inspection with a bounded isolated 32-screen runtime audit and documentation
reconciliation.

It changes documentation only. It changes no backend/frontend application source, test/harness,
SCSS, template, translation, dependency, schema, migration, infrastructure, data or runtime
setting. It does not implement R6B–R6E, run R7/R8, create a PR, merge or deploy.

The detailed result is
[R6 Shared Design & Accessibility Contract](../design/R6-shared-design-accessibility-contract.md).

## Accepted entry state

Independent review accepts R5E and cumulative functional R5 at the exact base. Historical
`NEEDS FIX` records remain intact. The accepted R5E evidence is attributed precisely:

- exact-base Saved red `2 failed / 16 passed`;
- focused Angular `83/83`, Saved `18/18`, full Angular `751/751`;
- affected backend `50/50`;
- R5E real browser `4/4` and strengthened R5D carry-over `4/4`;
- RU/EN `3774/3774` and optimized web/native builds;
- sole/current Alembic `20261031_0071`, no drift;
- independent review inspected code/evidence but did not rerun the complete stack.

R6A inherits those application/build results. It does not present them as fresh R6A executions.

## Discovery result

The current application already has a coherent identity: OMA VERSTAS wordmark, warm museum-like
surfaces, restrained terracotta/forest accents, media-first collector pages, operational sans and
limited editorial display type. Light/Dark applied correctly in all sampled states; no screenshot
had document-level horizontal overflow or broken media.

The design system is nevertheless distributed across overlapping token vocabularies and large
route-local styles. The current source includes undefined shell references to
`--ov-rust-300/400/500`, 166 literal color-function locations, 128 page TS/HTML/SCSS files and
about 375.7 kB of component SCSS. These numbers describe maintenance risk; they are not a mandate
for a wholesale rewrite.

Top current findings:

1. Axe reproduces a serious dark-theme contrast failure on physical Item **Edit**.
2. Target-size sampling finds sub-44 px targets on 30/32 screens; standalone icon/touch controls
   require triage, while inline-link exceptions remain legitimate.
3. Physical Item skips from `h1` to Share-link `h3` before an `h2`.
4. Saved no-image cards are oversized; Community/Followers and admin History/Attention are too
   tall at 320/390.
5. Analytics underuses desktop width and retains a collapsed-panel gap risk.
6. Public/workspace/local footer and product-link rules differ without one documented contract;
   Apps remains native-first.
7. Guided Owner paths are materially better, but specialist admin copy/status/filter geometry is
   still dense.
8. Public-profile emergency wrapping can split a human name mid-word.

No current functional blocker was established. Expected Guest `/auth/me` 401 responses and the
no-active-Quick-Publish-intent 404 were observed as current absence/session probes, not broken
pages. Page-close/focus-sampling request aborts occurred after settled captures and did not alter
the audited state.

## Package sequence

R6A recommends the bounded dependency chain:

1. **R6B Global Shell, Navigation & Product Information** — first implementation package;
2. **R6C Collector Core & Analytics**;
3. **R6D Catalogue Administration & Social Presentation**;
4. **R6E Accessibility & Responsive Visual Closeout**.

Every slice has an explicit scope, preservation boundary, test/screenshot matrix and CSS-budget
risk in the design contract. None is authorized by completion of R6A.

## Evidence executed by R6A

The ignored local evidence root is:

`artifacts/renovation-2026/R6A-20261031-01/`

Executed evidence:

- exact Git base/ancestry/remote/worktree preflight and creation of the package branch;
- targeted review of authoritative product/domain/security/architecture/theme/visual/UX/R3–R5
  contracts and current routes/shell/tokens/representative templates/styles;
- `52/52` declared route paths represented in the source-backed surface inventory;
- isolated PostgreSQL + Garage + FastAPI + worker + optimized localized Angular runtime;
- 32 settled viewport captures: EN `17`, RU `15`; Light `17`, Dark `15`; 1440 `8`, 768 `7`,
  390 `10`, 320 `7`;
- current geometry/landmark/heading/focus-order/target-size/media/overflow sampling;
- Axe on 16 representative states: one serious contrast violation and 28 incomplete/manual-review
  results; no certification claim;
- Chromium representative item render; Firefox/WebKit unavailable because their Playwright
  executables were not installed;
- source/style/route inventory, screenshot dimensions and SHA-256 manifest;
- exact guarded fixture cleanup and package-stack/volume/network removal;
- Alembic `heads`, `current` and `check`, all exit `0`, sole/current `20261031_0071`, no generated
  upgrade operations.

The 32 originals were inspected at source resolution. Contact sheets are local review aids only;
the originals and their per-file hashes are the evidence.

## Validation boundary

R6A deliberately does not rerun backend/Angular full suites or optimized builds because no
application source changed. It inherits the accepted R5E application/build provenance listed
above.

Firefox, WebKit, physical Safari/iOS, native devices, screen readers, production PWA/network,
production data and deployment behavior are `NOT TESTED`. These limits are assigned to R6E/R8,
not reported as current passes.

## Cleanup and stop

Cleanup was exact and guarded:

- R5E: 26 target Posts and 26 Saved relationships removed; zero residual fixture rows;
- R5D: 6 target users and associated follows/conversations/Catalogue fixture removed; zero
  residual users/follows/conversations/Catalogue items;
- R2D.2D: exact audit rows and objects removed;
- R3B: 6/6 exact object deletes completed and private-media rows are zero;
- `oma-r6a` containers, PostgreSQL/Garage/Mailpit volumes and network removed; frontend listener
  stopped.

Stop after a documentation-only commit and normal push to `codex/renovation-r6a`. Independent
acceptance is the next gate. Production remains unchanged and `NOT TESTED` / `NOT DEPLOYED`.
