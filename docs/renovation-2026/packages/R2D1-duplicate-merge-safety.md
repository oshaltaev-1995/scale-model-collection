# R2D.1 — Catalogue Duplicate Merge Safety & Review UX

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** `f7a082b94bbda0fa6188bad033dadf9ed45fab8f`

**Branch:** `codex/renovation-r2d1`

**Residual R2C.2 polish:** `ef2d6f47d8f807044d397ecffca24d93e387d9bf`

**Merge safety implementation:** `ae4b0b4d69470120e98c642378ddd17aaca23b34`

**Owner/Reviewer UX:** `b9e5bcfd91d19227807990806ef4110b007e34fb`

## Objective and result

R2D.1 reconciles the historical Catalogue duplicate merge with the R2B–R2C publication system.
Owner can find two records by readable data, explicitly choose which record survives, inspect real
facts, images and calculated consequences, provide a reason and confirm one atomic merge. Reviewer
can inspect the same protected plan without mutation controls.

The merge no longer treats its pre-R2B preview hash as sufficient. The exact plan now covers
selection, suitability, item/cohort publication, Quick Publish and selective batch state. Execute
rebuilds that plan after deterministic item locks and rejects stale or conflicting authorization
without partial changes. The accepted contract is
[ADR-R2-005](../adr/ADR-R2-005-duplicate-merge-publication-safety.md).

## Residual R2C.2 closeout

The first package commit replaces count-dependent grammar with stable **Publish: N**, **Ready: N**
and **Already published: N** formulations in EN/RU, with explicit 0/1/2/5/11/21 regressions. The
desktop Image status / Manufacturer controls receive bounded responsive geometry without restoring
the mobile filter wall.

A real isolated PostgreSQL preview verifies 10 selected models split into 8 ready and 2 blocked.
Existing focused integration coverage proves mixed outcomes, same-key idempotency, sibling
independence, safe replacement and interruption recovery. The recovery case creates a fresh Worker
handler object and resumes durable state; it is handler re-entry evidence, not a stopped OS process
or container restart. No batch architecture changed.

## Merge safety contract

- preview SHA-256 binds exact item and relationship state, including media/derivatives, selections,
  suitability, item publish/revoke events, cohort memberships, Quick Publish and batch rows;
- execute locks both item UUIDs deterministically, rebuilds the preview and returns `409` when the
  expected hash is stale or a conflict is active;
- active Quick Publish or unfinished active batch membership blocks merge;
- batch creation now locks requested items in UUID order and rejects tombstones, closing the
  merge-versus-batch admission race;
- media rows can move for administration, while original target, rights/provenance and all historical
  selection/decision/publication identities remain preserved;
- duplicate publication never grants survivor publication; moved media needs a new selection,
  suitability and checkpoint;
- an unchanged eligible survivor checkpoint remains public; safe staged replacement and the public
  fail-closed projector remain authoritative;
- CollectionItem and Wishlist links are reconciled transactionally without projecting private data;
- no schema change, factory action, approval, suitability or publication side effect is introduced.

## Owner and Reviewer surface

The existing `/catalogue/duplicates` route now provides:

1. readable search and explicit **Keep** / **Merge** selection, with UUID entry retained under
   advanced disclosure;
2. two comparable cards with manufacturer, series, issue/article, important facts and protected
   preview thumbnails;
3. consequence sections computed from the real preview: rewired links, retained history, active
   public image, publication transfer policy, required re-review and blockers;
4. technical IDs and preview hash under a disclosure rather than on the main surface;
5. an accessible reason/confirmation dialog with focus management and Escape cancellation;
6. real result links after execution and a neutral Reviewer read-only state with no Owner action.

Desktop shows two records side by side; tablet/mobile stacks them without horizontal overflow.
The interface is localized in EN/RU and uses existing Light/Dark tokens.

## Authorization and privacy

| Capability                              | Guest | Ordinary | Reviewer  | Owner |
| --------------------------------------- | ----: | -------: | --------- | ----: |
| Merge search/item/candidate/preview     |    No |       No | Read-only |   Yes |
| Execute duplicate merge                 |    No |       No | No        |   Yes |
| View protected derivative preview grant |    No |       No | Read-only |   Yes |

Preview/result DTOs omit storage keys, originals, rights evidence, personal media, actor/session
secrets and private CollectionItem data. Public Catalogue DTOs are unchanged. The signed thumbnail
grant is short-lived and does not confer mutation authority.

## Verification

- isolated PostgreSQL merge/media/batch integration: `PASS` — 18 tests;
- R2D.1 media/publication safety matrix: `PASS` — 10 focused cases plus existing merge/batch
  transactional, rollback, role and private-link regressions;
- backend Ruff and targeted mypy: `PASS`;
- focused Angular duplicate-review tests: `PASS` — 6 tests;
- R2C.2 counter/filter focused Angular tests: `PASS` — 21 tests;
- Angular lint and EN/RU parity: `PASS` — 3,263 / 3,263 after R2D.1 UI;
- localized development builds: `PASS` in EN and RU;
- Playwright visual/accessibility matrix: `PASS` — Owner/Reviewer, EN/RU, Light/Dark,
  1440/768/390/320, focus/Escape, Axe serious/critical and no horizontal overflow;
- original-resolution visual inspection: `PASS` — 20 SHA-256-indexed captures;
- Alembic remains at sole head `20261028_0064`; `alembic check` reports no new upgrade operation
  and no migration was added.

The browser visual matrix uses controlled API fixtures to exercise presentation and is not claimed
as a real merge runtime. Runtime integrity is proven by isolated PostgreSQL integration tests with
synthetic Catalogue, publication, CollectionItem and Wishlist rows. No production release gate was
run.

## Deferred R2D.2 recommendation

R2D.2 should begin with a bounded audit of the existing `/catalogue/logos` upload/finalize/disable
API and form, public item provenance projection and scattered audit histories. It should define:

- readable target lookup, replacement/active-state semantics and an honest per-file rights contract
  for logos;
- a unified read-only Owner/Reviewer activity DTO with bounded pagination and explicit event source,
  without rewriting domain histories;
- links between canonical facts, source evidence, media rights and relevant audit events;
- the scope/query/privacy contract for an Owner-wide media audit.

It must not redesign logo forms, build the timeline, broaden Reviewer rights or start an audit
dashboard until separately approved.

## Stop boundary

OPS-01 remains active. R2D.1 made no production access/change, real Catalogue merge, real media
mutation, production migration, merge to `main`, deployment, factory run or R2D.2/R3 work. Stop
after this package.
