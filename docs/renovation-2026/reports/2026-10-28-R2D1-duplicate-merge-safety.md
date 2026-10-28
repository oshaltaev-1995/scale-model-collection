# R2D.1 Duplicate Merge Safety & Owner-Friendly Review — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2d1`

**Exact base:** `f7a082b94bbda0fa6188bad033dadf9ed45fab8f`

**Residual R2C.2 polish:** `ef2d6f47d8f807044d397ecffca24d93e387d9bf`

**Merge safety:** `ae4b0b4d69470120e98c642378ddd17aaca23b34`

**Owner/Reviewer UX:** `b9e5bcfd91d19227807990806ef4110b007e34fb`

**Documentation closeout:** this report is committed afterward. Final pushed HEAD, upstream
equality and clean status are recorded by the Git handoff because a commit cannot contain itself.

## 1. Result

The historical duplicate workflow is now compatible with independent media publication, Quick
Publish and selective batch execution. Owner can search two readable records, deliberately choose
**Keep** and **Merge**, compare their facts and images, see calculated graph/publication
consequences, provide a reason and confirm one exact plan. Reviewer sees the same protected evidence
read-only.

The duplicate's public image is never transferred to the survivor. Media candidates can remain
available for later Owner review, but they need a new survivor selection, current suitability and
independent checkpoint. The survivor's own unchanged valid checkpoint remains eligible. Stale
authorization, active Quick Publish or unfinished active batch work fails closed without a partial
merge.

## 2. Root causes

### Merge safety

P3.5 was written before the R2B/R2C ledgers. Its preview hash covered item snapshots, older
relationships and media rows, but did not cover all newer state capable of changing public-image
meaning:

- explicit active selection and supersession;
- exact suitability decision and its selection fingerprint;
- per-item publish/revoke event stream;
- historical cohort publication membership;
- pending/advancing Quick Publish authorization;
- queued/running selective batch membership.

Execute correctly rebuilt the old plan after item locks, but a mutation in one of those omitted
relationships could leave the old SHA apparently valid. Batch command admission also loaded items
without row locks or rejecting tombstones, leaving a merge-versus-batch creation race.

### Review UX

The old route made raw UUID input the primary selection method and rendered a mostly technical plan.
It did not show the exact records' images or translate media/publication consequences into an Owner
decision. Survivor/duplicate direction, Reviewer read-only state and the post-merge destination were
not sufficiently obvious on narrow layouts.

### Residual R2C.2 UX

Count strings coupled numbers to grammar (`Publish 1 images`, compressed RU labels), and desktop
filter columns had insufficient minimum geometry. Existing interruption recovery used durable state
and a newly constructed Worker handler; that proves handler re-entry, not an OS/container restart.

## 3. Exact merge fingerprint and policy

ADR-R2-005 extends the preview payload with exact IDs, state, timestamps and fingerprints for:

- CatalogueMedia, original target, status, legacy primary, checksum, duplicate link, review
  fingerprint and every derivative;
- selections and suitability decisions, including exact media/checksum/fingerprint and supersession;
- every item publish/revoke event and exact frozen readiness evidence;
- cohort publication membership and selection/media evidence;
- Quick Publish status/current step, expected facts/selection/publication and produced evidence;
- batch/member state, exact request/publication fingerprints and resulting publication/media;
- existing CollectionItem, Wishlist, presentation-group, source/evidence, aliases/variants and
  other relationships changed or retained by merge.

Preview additionally returns a sanitized per-side media summary, protected thumbnail, active
workflow counts and explicit outcomes: survivor image `preserved` or `remains_unpublished`, duplicate
image `not_transferred` or `none`, and whether moved media requires new selection, suitability and
publication.

Selection, suitability, item/cohort publication, Quick Publish and batch rows stay on their
original CatalogueItem IDs. Their event IDs are never rewritten. `CatalogueMedia` can move to the
survivor while retaining `original_target_catalogue_item_id`, rights and provenance. Legacy
`is_primary` may be reconciled administratively, but the public projector never treats it as an
item checkpoint.

## 4. Lock ordering and concurrent operations

There is no global Catalogue lock.

1. Merge execute locks the two CatalogueItem rows in ascending UUID order, then rebuilds the entire
   plan and compares the expected SHA.
2. Batch creation now locks all requested CatalogueItems in ascending UUID order before persisting
   command/member rows and rejects missing/tombstoned items.
3. Quick intent creation already locks its exact item. The Quick worker locks intent then item;
   merge does not lock the intent row, sees its active state and exits, so it does not form the
   inverse intent/item wait cycle.
4. Batch execution locks its batch/member state before the item publication lock; merge reads those
   rows without locking and exits on active membership.
5. Selection, suitability and item publication already serialize on CatalogueItem; any committed
   mutation changes the rebuilt plan and produces stale `409`.

If a batch is admitted first, merge is blocked. If merge commits first, later batch creation wakes
on the item lock and rejects the tombstone. Active Quick states are `awaiting_upload`, `processing`,
`advancing` and `verification_failed`; relevant unfinished members of `queued`/`running` batches
also block.

## 5. Data, public projection and privacy

- CollectionItem foreign keys are rewired to the survivor while their private fields and child
  aggregates remain untouched.
- Wishlist history is retained. A duplicate-side active collision is dismissed before rewiring,
  rather than deleted.
- Source/fact/media provenance and original target identities remain available for history.
- The duplicate receives the existing tombstone/redirect and the merge keeps the reviewed plan,
  reason, actor and audit identity.
- The real fail-closed Catalogue projector verifies public behavior. A tombstoned duplicate cannot
  continue to project through an old cohort or item event, and duplicate authorization does not
  become survivor authorization.
- Public Catalogue DTOs are unchanged. Protected preview grants omit storage keys, originals,
  rights evidence, worker payloads, actor/session material and personal media.

## 6. API and role result

R2D.1 keeps the existing base `/api/v1/catalogue-merge-reviews` and adds readable protected lookup:

- `GET /search?q=...` — bounded active-record lookup for Reviewer/Owner;
- `GET /items/{catalogue_item_id}` — resolve one protected comparison record;
- existing candidate and `POST /preview` now include human facts and sanitized media consequences;
- existing `POST /execute` remains Owner-only and requires exact preview SHA, reason and normal
  unsafe-request protections.

| Capability                      | Guest | Ordinary | Reviewer  | Owner |
| ------------------------------- | ----: | -------: | --------- | ----: |
| Search/item/candidate/preview   |    No |       No | Read-only |   Yes |
| Protected derivative comparison |    No |       No | Read-only |   Yes |
| Execute merge                   |    No |       No | No        |   Yes |

Tests include direct Guest/Ordinary denial, Reviewer preview/execute denial, Owner execution,
repeat behavior and absence of private fields in protected/public projections.

## 7. UX before and after

Before, the main task began with two UUID fields and a technical plan. After R2D.1:

- readable search and record summaries are primary; UUID input lives under technical disclosure;
- **Keep** and **Merge** direction is explicit in selection, preview and confirmation;
- two cards show manufacturer, series, issue/article, important differing facts and real candidate
  thumbnails;
- relationship rewiring, retained history, public-image outcome, re-review requirement and active
  blockers come from the real preview rather than generic copy;
- the reason and irreversible consequence remain visible in an accessible confirmation dialog;
- focus enters the dialog, Escape/cancel restores focus, and result links return to the surviving
  Catalogue record;
- Reviewer sees one neutral read-only explanation and no execute mutation controls;
- desktop comparison is side by side; 768/390/320 stack without horizontal overflow.

The R2C.2 tail now uses grammar-stable counter labels for 0/1/2/5/11/21 and more robust desktop
filter grid geometry. No localization spaces or batch behavior changed.

## 8. Test evidence

| Check                                           | Result                                                                                                                                                 |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Isolated PostgreSQL merge/media/batch group     | `PASS` — 18/18 in 22.78s                                                                                                                               |
| New merge-publication safety matrix             | `PASS` — 10 focused cases                                                                                                                              |
| Backend Ruff                                    | `PASS`                                                                                                                                                 |
| Targeted mypy                                   | `PASS` — 3 source files                                                                                                                                |
| Focused Angular duplicate + R2C.2 queue         | `PASS` — 27/27                                                                                                                                         |
| Angular lint                                    | `PASS`                                                                                                                                                 |
| Targeted Prettier                               | `PASS`                                                                                                                                                 |
| EN/RU i18n parity                               | `PASS` — 3,263 / 3,263                                                                                                                                 |
| EN/RU sequential localized build                | `PASS`                                                                                                                                                 |
| Production-budget build                         | `KNOWN REPOSITORY LIMIT` — compiled, then failed existing 8 kB component budgets for `catalogue-item-workspace-page.scss` and `media-review-page.scss` |
| Playwright Owner/Reviewer visual matrix         | `PASS` — 1/1 matrix, 20 captures                                                                                                                       |
| Axe serious/critical, focus/Escape, no-overflow | `PASS`                                                                                                                                                 |
| Alembic                                         | `PASS` — sole head `20261028_0064`, no new upgrade operations; no R2D.1 migration                                                                      |
| Evidence manifest verification                  | `PASS` — 20/20 SHA-256                                                                                                                                 |

The 18 PostgreSQL scenarios cover duplicate-only/survivor-only/both-public cases, different and
matching media, different selections, suitability/publication/revocation staleness, survivor fact
staleness, staged replacement, cohort overlap, active Quick/batch conflict, merge-first tombstone
rejection from a later batch, real public projection, history preservation, CollectionItem/Wishlist
links, rollback and role boundaries.

The controlled browser matrix validates presentation and accessibility; it does not execute a real
merge API. The real runtime claim comes from isolated PostgreSQL integration. R2C.2 recovery proves
durable handler re-entry/partial-step idempotency with a fresh Worker object, not a stopped
OS/container worker restart. No full production release gate was run.

## 9. Visual evidence and SHA-256

Ignored privacy-safe evidence root:
`artifacts/renovation-2026/R2D1-20261028-01/`.

The verified manifest `SHA256SUMS.txt` contains all 20 original viewport captures. Representative
hashes:

| Capture                                    | SHA-256                                                            |
| ------------------------------------------ | ------------------------------------------------------------------ |
| `01-selection-owner-en-light-1440.png`     | `bc1056c3df17efcd411ed8ad83bb3a1f430cfe7096531d1094fa36ee1eb376d4` |
| `01-selection-owner-ru-light-320.png`      | `adb9f3a92ada7528f69b4e5cf63b2eac106ba4646c23dcfaf86d87e0f6d8f20c` |
| `02-preview-owner-en-light-1440.png`       | `9213458fc8c6e5ed19d06636022f1caf73936aeee4117a319480c59df5547e10` |
| `02-preview-owner-ru-light-320.png`        | `201de927dae70662978bf6c028f3d375743c2115fd066737717735f1a09c4173` |
| `02b-consequences-owner-en-light-1440.png` | `9281add780c97db662fb81e6373a33d04779b0598d444356eda28f6d794557a5` |
| `02b-consequences-owner-ru-light-320.png`  | `e50e903498c8abb1ad0993b595d9b567552aca89449a97fd69e757d056f1e795` |
| `03-confirm-en-light-1440.png`             | `33c4a9411a58ebcf18cb702b613fcd1bbfcb0f8200acbb8782e0f55ff46d54a3` |
| `03-confirm-ru-light-320.png`              | `a97d407f4f72b04b6ec61577a01670a7929046c8fad94c5ad75e7461adac7c64` |
| `04-reviewer-read-only-ru-light-390.png`   | `608faa2464013a578ccdf58990206cec0130e91887525a7db6a5ba3dc8fd64ec` |

All captures were inspected at original resolution. Selection is readable and airy, the two images
are visible in preview, consequences remain visible on mobile, the confirmation dialog fits 320 px,
and Reviewer has no mutation action. A discovered label/count spacing defect was corrected with CSS
layout gaps rather than translation whitespace before the final matrix.

## 10. Limitations and remaining risks

- Production data volume, production object storage, real Catalogue records and production merge
  execution remain `NOT TESTED` and prohibited.
- The accumulated full release gate was intentionally not run under OPS-01.
- The production Angular build still enforces legacy component-style budgets already exceeded by
  the large item/media-review workspaces. Localized development builds, lint and the affected UI
  tests pass; budget remediation is a separate repository-wide concern, not silently waived here.
- R2D.1 blocks rather than synchronizes an active Quick Publish/batch conflict. Owner must finish or
  resolve the workflow and preview again, as the accepted fail-closed policy requires.
- Legacy `is_primary` remains for compatibility and can change during media consolidation, but it
  is not public authorization. Future work must continue to prefer explicit selection.

## 11. R2D.2 recommendation

Current code already provides Owner-only `/catalogue/logos` upload intent, finalize/activate,
disable, checksum, source/author/rightsholder/rights fields, public attribution and active public
logo projection. Catalogue item provenance has a bounded public read projection, while authoring,
media, selection, suitability, publication and merge each keep separate audit/history records.

R2D.2 should first approve exact contracts for:

1. readable logo target search plus replacement/active/failure semantics and file-specific evidence;
2. a bounded read-only Owner/Reviewer activity DTO that links existing events rather than copying or
   rewriting them;
3. navigation among canonical fact assertions, source records, media rights and audit events;
4. Owner-wide media-audit scope, filters, pagination/query budget and privacy omissions.

Logo-form redesign, unified timeline UI and the Owner-wide audit surface should follow only after
that audit/contract package is separately authorized. R2D.1 implements none of them.

## 12. Git and stop result

R2D.1 is complete on `codex/renovation-r2d1` with three reviewable implementation commits and this
documentation closeout afterward. Final full SHA, upstream equality and clean worktree are reported
after the normal push.

`PASS` is justified for the bounded package: exact merge authorization, deterministic concurrency,
original-UUID history, no publication transfer, transactional personal links, role/privacy
boundaries, real PostgreSQL regressions and inspected responsive UX all pass. No production change,
real merge/media mutation, main merge, deployment, factory, R2D.2 or R3 work occurred. Stop after
R2D.1.
