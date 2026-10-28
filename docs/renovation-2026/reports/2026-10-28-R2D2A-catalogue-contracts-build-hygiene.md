# R2D.2A Catalogue Contracts & Release Build Hygiene — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2d2a`

**Exact base:** `42f9cedd149f90a0b062ebf41ee04aadbdd261f3`

**Build hygiene:** `529c11c`

**Merge UX / real browser acceptance:** `2569998`

**Documentation closeout:** this report is committed afterward. Final full HEAD, upstream equality,
and clean worktree are recorded in the Git handoff because a commit cannot contain its own SHA.

## 1. Outcome

The true optimized localized Angular build now completes under the unchanged component-style
budgets. One real synthetic duplicate merge was completed from the Angular UI through FastAPI,
PostgreSQL, Garage and the worker, then independently verified in the database. A separately mutated
preview failed stale with `409` and no partial merge. Reviewer could inspect but not execute; Guest
and Ordinary remained outside the administrative boundary.

The residual merge copy now describes the actual image outcome without exposing workflow jargon on
the main surface. Discovery produced precise, bounded, separately gated contracts for existing logo
administration, a read-only per-item activity projection, and an extension of the existing media
workspace for Owner-wide audit. None of those future runtimes was started.

## 2. Build blocker: reproduction and correction

### Baseline reproduction

A temporary detached worktree at exact R2D.1 HEAD ran the real `npm run build` command. Angular
completed compilation, reported an initial total of 667.13 kB, then exited `1`:

- `catalogue-item-workspace-page.scss`: 8.19 kB, 189 B above 8 kB;
- `media-review-page.scss`: 16.18 kB, 8.18 kB above 8 kB.

This was not a development/localization substitute. The worktree was removed after measurement.

### Root cause and change

The media review route had accumulated logically independent queue summary, batch publication,
candidate alternatives and review-grid templates/styles inside one component boundary. The styles
were valid and used; deleting them would have damaged responsive states. R2D.2A extracted these
areas as focused presentational/interaction components and preserved the parent data/publication
orchestration. The item workspace removed a small duplicated scoped block.

The final compiled sizes are 8.00 kB for the item workspace and 7.68 kB for the media-review parent.
The extracted batch panel is 5.08 kB; every child remains below the 8 kB error threshold. No rule was
moved wholesale to a global stylesheet and no budget/configuration value changed.

### Final optimized outputs

Both commands exited `0` and produced localized EN/RU output:

```text
npm run build
npm run build:native
```

Both report 667.85 kB initial raw / 158.12 kB estimated transfer. The +0.72 kB raw initial delta is
the bounded component-boundary cost. The pre-existing 500 kB initial warning and warning-level
component styles remain reported. The important release condition is restored: no style reaches the
unchanged 8 kB error threshold, and the optimized build does not fail.

## 3. Merge UX before and after

Before R2D.2A, the visible image-consequence section mentioned selection, suitability, publication
checkpoints, Quick Publish, and batch history even though the Owner's decision is simply whether a
currently visible image remains and whether a duplicate image transfers.

After R2D.2A:

- a preserved keeper image is promised only from the calculated `preserved` outcome;
- the alternate outcome explicitly states that no keeper public image remains;
- duplicate publication is described as not becoming the keeper image;
- moved candidates are described as later options requiring separate Owner review/publication;
- detailed workflow identities remain available under **Technical details and IDs**;
- irreversible merge, active blockers, reason and confirmation remain visible.

The existing accessible dialog, focus entry/restoration, Escape/Cancel, read-only Reviewer state and
responsive comparison geometry are unchanged.

## 4. Real merge acceptance

### Guarded fixture

The fixture requires all of the following before it can seed:

- `SMC_R2D2A_REAL_MERGE=1`;
- `SMC_RUN_DATABASE_TESTS=1`;
- `SMC_ENVIRONMENT=test`;
- `postgresql+psycopg` and a database name ending in `_test`.

It uses fixed synthetic UUIDs, synthetic names and generated PNGs. Cleanup removes the exact fixture
graph and the reused isolated browser accounts; it cannot address production or the manual local
development database.

### Successful Owner path

The browser uploaded different synthetic keeper and duplicate images through the real storage
grant, then waited for processing and derivatives. It drove the existing protected technical
approval, selection, suitability and independent publication paths so both preview cards had real
protected derivatives.

Owner selected the pair in `/catalogue/duplicates`, reviewed the real plan, entered a reason,
confirmed the irreversible action and received the success result. API and PostgreSQL then proved:

- the exact `CatalogueMerge` and one `catalogue.items_merged` audit event;
- duplicate tombstone/redirect to the keeper;
- keeper public DTO still names the original keeper media and the derivative returns image bytes;
- duplicate media moved administratively but retains its original target identity;
- duplicate selection, suitability and item publication remain on the duplicate UUID;
- no duplicate publication became keeper authorization;
- `CollectionItem` and Wishlist links moved to the keeper, while private description/notes remained
  unchanged in PostgreSQL. The successful public item request used the Owner context and did not
  explicitly assert that a private sentinel was absent, so this scenario did not independently
  prove that additional public DTO non-disclosure assertion.

### Stale plan

A second authenticated Owner context changed the duplicate article after the first browser built the
preview. The original browser submitted the old SHA and received `409`. The UI displayed the need to
rebuild/review the plan. Both rows remained unmerged and PostgreSQL contained no merge record for the
pair.

### Roles

| Operation              | Guest | Ordinary |             Reviewer |   Owner |
| ---------------------- | ----: | -------: | -------------------: | ------: |
| Search/compare/preview | `401` |    `403` |              Allowed | Allowed |
| Execute merge          | `401` |    `403` | `403`; no UI control | Allowed |

No automatic mutation request was observed from the Reviewer view.

### Environment note

The normal `make r2d2a-real-e2e` path requested a Docker image metadata refresh and stalled at the
external registry. It was interrupted before seed. The final run reused only the isolated automation
PostgreSQL/Garage/worker and launched FastAPI from the current source in a one-off container; Angular
and Playwright used the current build. Thus the accepted test is a real current-source E2E, not a
mock or an old backend image. Database verification and cleanup passed, and the one-off backend was
stopped.

The reusable Make target invokes `npm run build:low-memory`; it is not itself proof of an optimized
build. The accepted report separately recorded successful `npm run build` and `npm run build:native`
and says that current optimized output was used by the fallback, but the retained R2D.2A artifact
directory contains screenshots plus their manifest, not a complete raw fallback launch/build log.
The independent reviewer inspected source/screenshots and did not rerun the local build/E2E suite;
the counts and exit codes in this report are therefore Codex-run evidence, not reviewer rerun
evidence.

Two non-blocking visual observations remain: the **Published** state lost its dedicated success color
when `catalogue-media-review-grid.scss` was extracted, and the light-theme sidebar **Appearance**
label has low contrast. They are tracked for bounded media-grid polish and R6 shared-shell review;
neither warrants an unrelated R2D.2B merge/media refactor.

## 5. Future contracts (proposed, not implemented)

The full proposal is
[R2D.2 Catalogue Administration Contract](../design/R2D2-catalogue-administration-contract.md).

### R2D.2B — Logos

Current safety is sound: image validation/object writes occur before the activation transaction, so
the previous active logo remains when those steps fail; activation locks the new row and the partial
unique index allows only one active target. Public grant outage falls back to text.

The bounded follow-up should add human target search, current-versus-history presentation,
conditional rights fields, exact/idempotent activation, durable postcondition read, explicit failed
state and object reconciliation. It must preserve append-only history, Owner-only mutation and the
distinction between an official mark and OMA VERSTAS-created art.

### R2D.2C — Provenance & Activity

Use domain tables as authoritative sources and `AuditEvent` only for supported context. A protected
Owner/Reviewer endpoint should keyset-page localized event codes over canonical record, source/fact,
media, selection, suitability, item/cohort publication, Quick, batch and merge records. It must not
copy history into a new table, infer actors, expose private evidence, or collapse semantically
different events.

### R2D.2D — Owner-wide Media Audit

Extend `/catalogue/media-review` with **Images**, **Needs attention**, and **History**. A dedicated
bounded read projection should expose global `CatalogueMedia` state, derived attention reasons and
orchestration links with keyset pagination and set-wise enrichment. R2C remains the only batch
publication workflow; Reviewer remains read-only; private `CollectionItem` media is excluded.

## 6. Verification evidence

| Verification                           | Result                                          |
| -------------------------------------- | ----------------------------------------------- |
| Baseline optimized build reproduction  | exit `1`; exact 8.19/16.18 kB errors            |
| Final `npm run build`                  | `PASS`, exit `0`; EN/RU; 667.85 kB initial      |
| Final `npm run build:native`           | `PASS`, exit `0`; EN/RU; 667.85 kB initial      |
| Component budgets                      | unchanged 4/8 kB; no error                      |
| Media-review focused Angular           | `PASS` — 21/21                                  |
| Duplicate-review focused Angular       | `PASS` — 6/6                                    |
| Duplicate controlled visual Playwright | `PASS` — 1/1 matrix                             |
| Real merge Playwright                  | `PASS` — 3/3                                    |
| Targeted PostgreSQL merge/media/batch  | `PASS` — 20/20                                  |
| Direct fixture verification / cleanup  | `PASS` / `PASS`                                 |
| Role/security direct requests          | `PASS` — Reviewer/Ordinary `403`, Guest `401`   |
| Frontend lint / targeted Prettier      | `PASS`                                          |
| i18n parity                            | `PASS` — 3,263 EN / 3,263 RU                    |
| Backend Ruff / mypy                    | `PASS` — 446 formatted / 172 typed source files |
| Original-resolution visual inspection  | `PASS` — 10/10                                  |
| Manifest verification                  | `PASS` — 10/10                                  |
| Alembic                                | sole head `20261028_0064`; no R2D.2A migration  |

Markdown links, `git diff --check`, final Git status and remote equality are recorded in the closing
handoff after documentation validation. The full multi-hour release gate was intentionally not run.

## 7. Visual evidence and SHA-256

Ignored root: `artifacts/renovation-2026/R2D2A-20261028-01/`.

| Capture                                         | SHA-256                                                            |
| ----------------------------------------------- | ------------------------------------------------------------------ |
| `01-owner-selection-en-light-1440.png`          | `cd2f861e864e9aca1e90923ef04c12f9444ba42c0c04a5a9bbed0618da06d70f` |
| `02-owner-comparison-en-dark-1440.png`          | `a926c80585b487a029baf57ee81750c36c477629d6bb57e1ffa0954ff55cb31f` |
| `03-owner-consequences-ru-light-390.png`        | `cf01e5c2c67ff15ffe1649484e62cdc5b1a521c767e315400992d5c61ac96eac` |
| `04-owner-confirm-ru-light-320.png`             | `4c2f4058ab0d38c6af934b9679f287d6cafa08d9e414471d8863f38ff9fdabe0` |
| `05-owner-stale-conflict-en-light-1440.png`     | `3fdf267f9371b0ce6c8a32e964c94f0141f0c46ae2e932a64583f34ae2c5b3e3` |
| `06-owner-success-ru-light-390.png`             | `25bc46e9cbb9f58d62a155d3a86c46b3e1e020f16e744a493b0e84f461a3f870` |
| `07-reviewer-read-only-en-light-390.png`        | `07a1ab476a8c702678fc716488440576173061b2c7d5c3e945d7f62d52657c38` |
| `08-item-workspace-after-css-en-light-1440.png` | `3013e44004a78d215cd490720d424f57e02d3884ba5ea5169c1f826b0dd23fe3` |
| `09-media-review-after-css-en-dark-768.png`     | `a1f11c868d5931e33040c4b78ddcb44b97e86024401b703622e5f45733ca000c` |
| `10-item-workspace-after-css-ru-light-320.png`  | `449bd845888806e4caf1793e5a1cf6fdaf4c9b5972bc3227210e5f3e21303bef` |

All ten captures were viewed at original resolution. The candidate images, calculated consequences,
confirmation, stale/success/read-only notices, themes, compact layouts and affected workspace
geometry are legible with no observed horizontal overflow.

## 8. Changed implementation areas

- four focused media-review child components and the reduced parent/workspace styles;
- duplicate consequence HTML, EN/RU XLIFF and focused visual/unit expectations;
- guarded R2D.2A fixture, real Playwright acceptance and Make target;
- package/report/design contract plus programme status/roadmap/backlog/decision updates.

No backend production domain module, schema, public DTO, role matrix or authoritative ADR changed.

## 9. Open issues and limits

- Warning-level initial/style budgets remain technical debt; they no longer block the optimized
  build and were not silently raised.
- Logo `failed` recording, finalize idempotency, exact concurrent replacement, post-commit status,
  orphan reconciliation and bounded history remain R2D.2B proposals.
- Timeline source correlation/query plans and audit keyset projections require implementation tests
  in their own packages.
- Production data scale, production storage, real logos/media/merges and production build host remain
  untested and prohibited.

## 10. Stop and production statement

R2D.2A stops after ordinary commits and branch push. It performed no deployment, `main` merge,
production access/migration, real Catalogue merge/media/logo mutation, factory action, history
rewrite, Reviewer-right expansion, or R2D.2B/C/D/R3 implementation.
