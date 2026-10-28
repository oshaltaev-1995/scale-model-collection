# R2D.2A — Catalogue Administration Contracts & Release Build Hygiene

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** `42f9cedd149f90a0b062ebf41ee04aadbdd261f3`

**Branch:** `codex/renovation-r2d2a`

**Build hygiene:** `529c11c`

**Merge UX and real acceptance:** `2569998`

**Production:** unchanged and `NOT TESTED`; OPS-01 remains active

## Objective and result

R2D.2A removes the confirmed optimized Angular build blocker without changing budgets, independently
executes one synthetic duplicate merge through the real browser/API/database/storage path, improves
the remaining merge consequence copy, and defines bounded future contracts for Logos, per-item
Provenance/Activity, and Owner-wide Catalogue Media Audit.

The package does not implement R2D.2B/C/D. Their proposed boundaries are recorded in
[R2D.2 Catalogue Administration Contract](../design/R2D2-catalogue-administration-contract.md) and
require separate Owner authorization.

## 1. Production build hygiene

The project release command is `npm run build`, which executes the optimized localized Angular
target (`ng build --localize`). Native is a separate optimized configuration through
`npm run build:native`. A detached exact-baseline worktree reproduced the R2D.1 failure:

| Component style                      | Baseline compiled CSS | 8 kB error result | R2D.2A compiled CSS |
| ------------------------------------ | --------------------: | ----------------: | ------------------: |
| `catalogue-item-workspace-page.scss` |               8.19 kB |        189 B over |             8.00 kB |
| `media-review-page.scss`             |              16.18 kB |      8.18 kB over |             7.68 kB |

The item workspace removed bounded duplicated declarations. The media review page already contained
four cohesive regions, so it was split into scoped child components rather than moving rules to a
global stylesheet:

- batch publication panel;
- queue summary;
- review card grid;
- media alternatives.

Inputs/outputs keep the parent behavior and existing R2C publication service calls; no publication,
selection, suitability, role, or DTO contract changed. The component error/warning thresholds remain
exactly 8/4 kB. No production configuration, optimization, global-style escape, or `!important`
workaround was introduced.

The final optimized localized web and native builds both exit `0`. The initial bundle changed from
667.13 kB to 667.85 kB (+0.72 kB) as a result of the explicit component boundaries. The existing
500 kB initial-bundle warning and component warning-budget entries remain visible; none is disguised
as success and none reaches the unchanged 8 kB error threshold.

## 2. Duplicate Merge UX closeout

The accepted R2D.1 composition is unchanged. The **What happens to images** section now states the
calculated outcome in human terms:

- the currently visible keeper image remains visible only when the preview reports `preserved`;
- otherwise the screen explicitly says the keeper will have no public image;
- the duplicate image is not published for the keeper automatically;
- other candidates remain available but require separate Owner review and publication.

Selection/suitability/publication/revocation, Quick Publish, batch history IDs, UUIDs and preview
fingerprint remain in **Technical details and IDs**. The irreversible warning and blockers remain on
the primary surface. EN/RU tests and real screenshots cover the preserved-image outcome, mobile
consequences, confirmation, success, stale conflict, and Reviewer read-only state.

## 3. Real browser merge acceptance

`make r2d2a-real-e2e` is a guarded test-only target. Its fixture refuses to run unless the environment
is `test`, database is PostgreSQL with a name ending in `_test`, and both explicit R2D.2A/database
test flags are present. It seeds fixed synthetic identities and removes them after verification.

The real stack used PostgreSQL, Garage, the worker, current FastAPI source, optimized Angular output,
and Playwright. The browser uploaded synthetic PNG bytes for keeper and duplicate, waited for real
processing/derivatives, performed technical approval, selection, suitability and per-item
publication, then used `/catalogue/duplicates` to execute the merge.

Post-run API and direct PostgreSQL assertions proved:

- one merge/audit event and the exact Owner reason;
- duplicate tombstone points to the keeper;
- keeper's original public media ID and accessible derivative remain unchanged;
- duplicate publication does not transfer or republish;
- both media rows remain with original-target identities, while administrative target is reconciled;
- duplicate selection, suitability and publication history remain on the original UUID;
- synthetic `CollectionItem` and Wishlist links move transactionally while their private metadata
  remains unchanged in PostgreSQL. The successful-path public item request used the Owner context
  and did not separately assert a private sentinel's absence; that public DTO assertion was not
  independently proved by this R2D.2A scenario.

An independent Owner session changed the duplicate after preview. Execute returned `409`, the UI
required a new preview, neither item was merged, and no merge record appeared. Reviewer could search,
compare, and preview in the real UI but had no mutation controls and received direct execute `403`.
Ordinary received protected-read/write `403`; Guest received `401`.

The repository Compose target attempted its normal image refresh but the external registry metadata
request stalled. It was interrupted before seeding. Acceptance then ran against the already isolated
automation PostgreSQL/Garage/worker with a one-off current-source FastAPI container, so no stale
backend image or mocked browser path was used. The one-off backend stopped and the fixture cleanup
verified zero package rows afterward.

## 4. R2D.2 discovery result

### Logos (future R2D.2B)

The existing Owner-only API already supports upload intent, untrusted-image processing, normalized
display derivative, transactional activation/replacement, disable, conditional rights evidence,
append-only history, active uniqueness, public attribution, and public text fallback.

The previous active logo survives every failure before the activation transaction. Confirmed future
reliability gaps are honest failed-state recording, idempotent/exact activation, post-commit status
after a grant/response failure, orphan-object reconciliation, bounded target/history reads, and a
searchable human target UI. R2D.2B should solve these in the existing Catalogue shell and must not
reuse vehicle-image Quick Publish or mix logos with `CatalogueMedia`.

### Provenance & Activity (future R2D.2C)

Authoritative history is distributed across canonical/source/fact records, media, explicit selection,
suitability, item/cohort publication, Quick Publish, batch results, merge, and supporting audit
events. The proposed protected Owner/Reviewer projection uses stable keyset order and bounded event
families over those tables. It creates no second event store and does not collapse cohort, per-item,
Quick, approval, selection, or suitability semantics into a fictional event.

### Owner-wide Media Audit (future R2D.2D)

The existing item review projection is already server-paged, filtered and set-wise; the older
media queue exposes only selected state groups. The proposed work extends `/catalogue/media-review`
with **Images**, **Needs attention**, and **History**, backed by protected bounded read projections,
keyset cursors, constant-query enrichment, explicit attention reasons, and no private personal
media. Existing R2C mutation/publication routes remain authoritative and separate.

## 5. Verification summary

| Check                                              | Result                                                       |
| -------------------------------------------------- | ------------------------------------------------------------ |
| Exact R2D.1 optimized production reproduction      | `PASS` as reproduction: exit `1`, 8.19/16.18 kB style errors |
| Optimized localized web build                      | `PASS`, exit `0`, EN/RU output                               |
| Optimized localized native build                   | `PASS`, exit `0`, EN/RU output                               |
| Budget configuration                               | `PASS`, unchanged 4 kB warning / 8 kB error                  |
| Focused media-review Angular tests                 | `PASS` — 21/21                                               |
| Focused duplicate-review Angular tests             | `PASS` — 6/6                                                 |
| Controlled duplicate visual/accessibility matrix   | `PASS` — 1/1 matrix                                          |
| Real PostgreSQL/Garage/worker/API/browser merge    | `PASS` — 3/3 scenarios                                       |
| Targeted PostgreSQL merge/media/batch regressions  | `PASS` — 20/20                                               |
| Fixture direct PostgreSQL verification and cleanup | `PASS`                                                       |
| Frontend lint, focused Prettier, EN/RU parity      | `PASS` — 3,263 / 3,263                                       |
| Backend Ruff / mypy                                | `PASS` — 446 formatted files, 172 typed source files         |
| Original-resolution visual review                  | `PASS` — 10/10 captures                                      |
| Evidence manifest                                  | `PASS` — 10/10 SHA-256                                       |
| Alembic                                            | sole head `20261028_0064`; no migration added                |

The final report records the last Markdown-link, diff, and Git checks. No full accumulated
production release gate was run.

### Independent-review reconciliation

The later independent reviewer accepted source and screenshots but did not rerun this local suite;
all R2D.2A counts and exit codes above remain Codex-run report evidence, not reviewer rerun evidence.
The reusable `make r2d2a-real-e2e` target calls `npm run build:low-memory`. That target's registry
refresh stalled and was interrupted before seed; the accepted fallback report says current optimized
Angular output was served after separate `npm run build` / `npm run build:native` successes, but no
complete raw fallback launch/build log exists in the retained R2D.2A artifact directory. It must not
be represented as independently reconstructed evidence.

Two non-blocking visual follow-ups are retained: restore an intentional success-color distinction
for **Published** in `catalogue-media-review-grid.scss`, and review the low-contrast light-theme
sidebar **Appearance** label during R6 shared-shell work. Neither changes R2D.2A merge/media runtime.

## 6. Evidence

Ignored root: `artifacts/renovation-2026/R2D2A-20261028-01/`.

The ten screenshots cover Owner selection/comparison/consequences/confirmation/stale/success,
Reviewer read-only, and the item/media-review workspaces affected by CSS remediation at
1440/768/390/320 in EN/RU and Light/Dark. Every capture was inspected at original resolution for
geometry, copy, theme, and horizontal overflow. `manifest.sha256` verifies every file.

## 7. Limits and stop boundary

- Production, real Catalogue rows/media/logos, production storage, deployment, and `main` remain
  untouched and `NOT TESTED`.
- Existing warning-level bundle/style debt is visible and not widened into this bounded package.
- Logo failure/idempotency/postcondition gaps are documented for R2D.2B; no logo runtime changed.
- Timeline and media audit are proposed read contracts only; no endpoint, table, UI, role, or public
  DTO was added.
- R2D.2B, R2D.2C, R2D.2D, R3, factory, and release work require separate authorization.

R2D.2A stops here under OPS-01.
