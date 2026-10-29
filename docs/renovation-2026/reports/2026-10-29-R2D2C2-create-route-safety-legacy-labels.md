# R2D.2C.2 Create-route Safety & Truthful Legacy Timeline Labels — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local corrective package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2c2` from
`6739b6da007345d1b191078dff12051f125e1751`

**Backend commit:** `452f980e7d025f4e10b8601d9690ad09e0006aed`
(`fix(catalogue): expose truthful legacy review evidence`)

**Frontend/route commit:** `86c8af63f4dfa3b73c3a46228e29160ad139d268`
(`fix(catalogue): reset reused create workspace safely`)

## Result

The create-route identity collision is closed. The empty normalized `new` ID no longer matches an
empty successful-create marker, so an existing record or merged tombstone cannot remain in the
create workspace. The legitimate non-empty saved-ID transition remains intact.

The Timeline now exposes the already-recorded allowlisted review evidence discriminator and shows a
short RU/EN qualification only for a row-only legacy current state. Current-handler immutable
audits remain ordinary actions. Legacy audits without item metadata remain separately identified
while their item relationship is still provable and are suppressed after a move.

No schema, merge execution, moderation policy, public Catalogue contract or role changed.

## Baseline reproduction and correction

Before the fix, the focused regression failed after changing the reused route from `item-a` to
`new`:

```text
expected 'Guided model' to be ''
```

The stale `record()` also selected the update branch in `saveRecord()`. After replacing the empty
string sentinel with a nullable, non-empty exact-ID contract, the focused suite passes 31/31 and
asserts one create call with no update call.

The actual Angular Router regression additionally proves:

- existing A → `new` clears the old canonical name and readonly state;
- tombstone → `new` removes the merged-record panel and presents an empty editor;
- `new` → saved ID keeps the newly created draft, success notice and image continuation;
- the prior delayed-response identity fence remains covered.

## Real isolated acceptance

The guarded stack used only synthetic data in the automation PostgreSQL database and Garage test
bucket, with the real FastAPI app, worker, optimized Angular and Playwright.

The create/history scenario performed A → list → `new`, jumped back to A and forward directly to
`new` through browser history, verified an empty form, then created B. Network and API assertions
proved:

- exactly one POST to the item authoring collection;
- no PATCH to A;
- B had a distinct UUID and the requested canonical name;
- A retained its ID, canonical name, lock version and selected authoritative fields;
- fixture verification found B, then cleanup removed B, its audits and exact synthetic objects.

The same run retained the real merge, history navigation, historical preview and role checks from
R2D.2C.1. All three browser scenarios passed. A focused one-scenario rerun produced the corrected
evidence framing after manual review found that the first capture scrolled the verified label out
of view.

## Legacy evidence behavior

PostgreSQL coverage exercises both allowlisted legacy values:

- a row-only approved state remains attributed to original D after the real merge and returns
  `legacy_current_state` in both message parameters and technical details;
- an audit without item metadata returns `legacy_unmoved_audit` before merge while current/original
  item IDs agree;
- after merge that audit is absent from survivor history instead of being falsely relabelled;
- a genuine handler approval retains its event ID/time and has `review_basis = null`;
- the existing real `D -> S -> T`, approve/reject/hide/unhide, preview and privacy assertions pass.

The corrected source map now states that unresolved first-seen source links are omitted from all
histories whenever event-time identity cannot be established.

## Verification results

| Gate | Result |
| --- | --- |
| baseline focused route regression | expected fail; stale `Guided model` reproduced |
| focused Workspace + Timeline Angular | 40/40 pass |
| complete Angular after final code | 92 files / 559 tests pass |
| affected PostgreSQL Timeline/merge/publication/media | 50/50 pass in 50.19 s |
| Ruff format/check | 453 files / no findings |
| mypy | 173 source files / no findings |
| Angular lint | pass |
| focused changed-file Prettier | pass |
| RU/EN parity | 3,456 / 3,456 |
| exact optimized web build | pass |
| exact optimized native build | pass |
| real optimized browser/API stack | 3/3 pass; fixture verify and cleanup pass |
| focused corrected screenshot rerun | 1/1 pass; fixture verify and cleanup pass |
| Alembic | sole `20261029_0066`; no drift; no migration |

Build warnings are inherited and remain visible: 668.20 kB initial bundle; workspace 8.00 kB,
Logos 7.98 kB and Timeline 4.03 kB component styles. Existing 500 kB initial and 4/8 kB component
budgets are unchanged.

## Visual evidence

All four original viewport captures were manually inspected after the final recapture.

| File | Coverage | SHA-256 |
| --- | --- | --- |
| `c2-01-empty-new-after-history-jump-en-light-390.png` | empty writable create form after A → history jump → `new` | `3251cccaa694d65f16f7af6fd85167df06be6f702d086976e4f3b7888cb58616` |
| `c2-02-distinct-b-created-en-light-1440.png` | distinct saved B, draft notice and image continuation | `75585085f8a7c608f7b95b6e4226de10f0ebaec26fc2f5deae99f3a825e2ed27` |
| `c2-03-legacy-review-label-en-dark-768.png` | visible EN legacy current-state qualification | `fda3ad0197e24dcdf3130f49dc89a34d04ef6b6136cb8a5c8f696e7c9351d75d` |
| `c2-04-legacy-review-label-ru-dark-320.png` | visible RU qualification at 320 px | `61c2aa40303a267bd1c3aca10ca11396337a12ca54978ddf92edfda16a1c2b1d` |

No horizontal overflow was detected. The wider Timeline/R6 proportions remain the already recorded
R6 backlog item and were not redesigned here.

## Evidence and stop

The ignored evidence root is
`artifacts/renovation-2026/R2D2C2-20261029-01/`. Its sanitized ZIP contains raw logs,
Playwright JSON, screenshots and SHA manifest, baseline/pass notes, A/B assertions, cleanup results,
source-map snapshot and Git metadata.

Production application, schema, storage and data are unchanged and `NOT TESTED`. No production
access, production migration, real Catalogue mutation, PR, `main` merge, deployment, release
candidate, R2D.2D, R3, factory integration, R6 redesign or R8 gate occurred. Stop after R2D.2C.2.
