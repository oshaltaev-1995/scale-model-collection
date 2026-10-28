# R2D.2C Catalogue Provenance & Activity Timeline — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2c` from
`20368fd35bab7049543dcd6fe4292c95ac43ead4`

**Implementation commits:** Logos `9a3ebbd`; Timeline/API/tests `e603699`

## 1. Outcome

Owner and Catalogue Reviewer can now open one bounded **History / История** section for an exact
Catalogue item and understand its recorded origin, media decisions, publication/orchestration, and
merge history. This is a read-only projection of existing facts: no new event store, backfill,
historical rewrite, public DTO, or role expansion was introduced.

The package also closes the explicitly authorized Logos visual/race carry-over. Its durable backend
operation, exact active-version check, rights evidence, idempotency, upload recovery, and Owner-only
boundary are unchanged.

## 2. Implemented event coverage

| Family        | Authoritative sources represented                                                                            |
| ------------- | ------------------------------------------------------------------------------------------------------------ |
| `record`      | legacy `CatalogueItem.created_at`; allowlisted explicit authoring `AuditEvent` create/update/publish/archive |
| `provenance`  | source observed/reviewed/applied, source link, fact assertion                                                |
| `media`       | media submitted/reviewed, explicit hide/unhide/withdraw audit, selection, suitability                        |
| `publication` | independent item publish/revoke and historical cohort publish/revoke snapshots                               |
| `automation`  | Quick Publish authorization/steps and selective-batch authorization/item result                              |
| `merge`       | one merge event in both original duplicate and survivor histories                                            |

The source-to-event map records exact rows, timestamps, correlation, actor evidence, safe fields,
duplicate suppression, and known historical gaps. A matching authoring create audit suppresses the
legacy row-created event; domain-backed media/publication/orchestration/merge actions are not
duplicated from audit logs.

## 3. API, ordering and cursor behavior

The protected endpoint defaults to 25 events, caps at 50, returns no total, and accepts only six
enumerated family filters. Event order, emitted cursor, and keyset predicate all use descending
`(occurred_at, source_rank, event_id)`. The opaque cursor is bound to the exact item and sorted
filter context; malformed or incompatible cursors return `422`.

Static-history traversal is exact-once and terminating, including equal timestamps. New events may
appear ahead of an older cursor between requests; no cross-request snapshot isolation is claimed,
and refresh is the explicit way to include them.

Merged duplicates remain addressable through a narrow protected tombstone context. Their original
events keep the original item identity, while the merge event also supplies the survivor link. No
editing or publication control is re-enabled for a tombstone.

## 4. Role and privacy result

- Owner: timeline and exact protected thumbnail preview `200`.
- Catalogue Reviewer: the same safe read-only projection and preview `200`, with no mutation UI.
- Ordinary User: protected timeline and preview `403`.
- Guest: protected timeline and preview `401`.

Explicit DTO allowlists exclude raw JSON and all tested private sentinels. The initial preview
implementation was deliberately rejected during the package review because a presigned Garage URL
embedded the private object key. The final implementation instead exposes an opaque ReviewerAuth
proxy path, rechecks exact item/media ownership, streams only a processed JPEG/PNG/WebP thumbnail,
and sets `private, no-store`, `nosniff`, and restrictive CSP headers. E2E loaded real bytes through
that proxy and found no object path in the timeline response.

Actor labels use an active display-safe `PublicProfile` only. Missing/deleted evidence is presented
as unavailable, not email, current role, or fabricated “System”. Text history remains available
when the derivative or storage is unavailable.

## 5. Query and migration evidence

The endpoint pages the SQL union before actor/preview enrichment and remains at no more than six SQL
statements in the larger integration fixture. Representative plan evidence used 4,383 audit rows,
81 matching rows, and 500 unrelated per-test history rows.

| Plan                        | Rows/IO                                                          | Result   |
| --------------------------- | ---------------------------------------------------------------- | -------- |
| Normal PostgreSQL planner   | bitmap scan on `ix_audit_events_resource_created`; 6 shared hits | 0.156 ms |
| Forced sequential reference | 4,302 rows removed; 74 shared hits                               | 0.471 ms |

This justified the additive `(resource_type, resource_id, created_at, id)` audit index in migration
`20261029_0066`. Downgrade to `0065`, upgrade back to `0066`, `current`, and autogenerate drift
check all passed. No data migration or history copy exists.

## 6. User experience and Logos carry-over

History is collapsed/lazy by default, can be deep-linked with `?history=1`, and retains human
titles, date/time, safe actor, useful protected thumbnail, filters, Load more, and honest
loading/error/empty/end states. Technical IDs/codes stay in an accessible disclosure. Item,
filter, and pagination generation tokens prevent late responses from changing newer state.

Logos now uses Category plus an adaptive Manufacturer/Series/Catalogue section label, aligned
desktop controls and full-width stacked mobile controls. Its selected value is not repeated as a
visible paragraph, but remains available to assistive technology. Current status/preview are
compact, a new edit clears stale success, and delayed Load more success/failure/finalization cannot
replace a newer query or cursor.

## 7. Verification

| Command/check                      | Result                                              |
| ---------------------------------- | --------------------------------------------------- |
| Ruff format/check                  | `PASS`; 453 files / no findings                     |
| mypy                               | `PASS`; 173 source files                            |
| Timeline PostgreSQL integration    | `PASS`; 4/4 in 2.85 s                               |
| Focused Timeline/Workspace Angular | `PASS`; 33/33                                       |
| Complete Angular suite             | `PASS`; 92 files / 550 tests                        |
| Angular lint                       | `PASS`                                              |
| focused changed-file Prettier      | `PASS`                                              |
| i18n parity                        | `PASS`; 3,442 EN / 3,442 RU                         |
| exact `npm run build`              | `PASS`; exit 0, 668.20 kB initial, EN/RU            |
| exact `npm run build:native`       | `PASS`; exit 0, 668.20 kB initial, EN/RU            |
| `make r2d2c-real-e2e`              | `PASS`; 2/2 in 7.3 s, fixture verify/cleanup `PASS` |
| final `make r2d2b1-real-e2e`       | `PASS`; 3/3 in 8.3 s, fixture verify/cleanup `PASS` |
| Alembic round trip/current/check   | `PASS`; sole/current `20261029_0066`; no drift      |

The Timeline real acceptance uses synthetic PostgreSQL domain rows for historical states that
cannot be conveniently recreated, a real authoring API mutation for the newest recorded event,
real FastAPI role denials, real Garage thumbnail bytes, optimized Angular, and Playwright. It
proves all six families, pagination beyond 25, incompatible cursor rejection, Owner/Reviewer reads,
Guest/Ordinary denial, tombstone/survivor context, privacy sentinel absence, keyboard/focus,
RU/EN, Light/Dark, and 1440/768/390/320 no-overflow layouts. Fixture verification and cleanup
removed the exact synthetic rows and storage object.

Repository-wide Prettier returns `1` only for the unchanged R2C.2 E2E source and the inherited
unformatted item-workspace template; no formatting sweep was made. Focused package sources pass,
as do lint and `git diff --check`.

Both optimized builds retain the visible 668.20 kB initial warning. The Logos component is 7.98 kB
and the pre-existing workspace is 8.00 kB, below the unchanged 8 kB error budget. The new Timeline
component produces no component-style warning.

## 8. Visual evidence

All selected originals were inspected at their actual rendered sizes. Normal mobile viewport
captures are included; the tall editor capture is supplementary and does not substitute for the
390/320 viewport checks.

| Capture                                     | Coverage                                                  | SHA-256                                                            |
| ------------------------------------------- | --------------------------------------------------------- | ------------------------------------------------------------------ |
| `01-compact-empty-en-light-1440.png`        | Logos desktop alignment/default                           | `a6198d72a751d4c7ca7c4d0e0437f575fd0cc116fa061b0eb87e00907eb1d07b` |
| `02-complete-editor-en-light-1440.png`      | selected target/editor/legal action                       | `4aca943edfe3bc5d8be5cdf48c686c975797b6d3644b867c845cc81fe16fda64` |
| `05-calm-success-ru-light-390.png`          | long RU name, calm completed state                        | `0f3981c2ecb7bfc294794a7c04fd7c6cf3495bfa9d878ff5185d218f5da5b21d` |
| `06-mobile-editor-ru-dark-390.png`          | replacement after earlier success; supplemental full page | `51fea0712fd87a9dc14d53097d2f8adeb3b2d11cd583d685755759b1ca66a136` |
| `08-disabled-text-fallback-ru-dark-320.png` | long target, disabled/text fallback                       | `554a8bd92d348157c1465a6cc4e0f2b826e7ab3c6cd27756e8ad356684db91a8` |
| `09-history-populated-en-light-1440.png`    | populated desktop and Load more                           | `db6a35d92e91e4ed7435146e4c55d174dbb83f29be74a482cf4d3d2d31010edc` |
| `10-history-sources-en-dark-768.png`        | provenance filter/tablet dark                             | `5773868377f007e8b58a45a84d718e0a5e2a1bd95b1ecc7f191d12ffa74dcc58` |
| `11-history-media-ru-light-390.png`         | real protected previews/RU mobile                         | `f34ad8b8fa5d18eb2fc5fa201e818a268f9ab056eae113968a94e0bd5dfd35ce` |
| `12-history-details-ru-dark-320.png`        | keyboard disclosure/RU 320 dark                           | `23428883fb56698a4d1829284145e0a187332f89b923ea5f45a9a40cdfc8898a` |
| `13-merged-history-en-light-1440.png`       | duplicate tombstone/survivor context                      | `06e97e19c089edd7a9f540dab2e47fbcfa852d690614eb7441ae35ae0985e6a5` |
| `14-reviewer-history-en-dark-768.png`       | Reviewer read-only                                        | `7deb85277491add8b14cebcb47e773068d3d0fde5e49c09d04a299ea7323a903` |
| `15-history-empty-ru-light-390.png`         | truthful empty filtered state                             | `9c05c33185aeb36dd205de8c1e5f48a2914c68ab4969e229a29c8f159bdec536` |

## 9. Limitations and stop

Historical coverage is limited to timestamps and identities actually recorded by the existing
domain rows. The API does not reconstruct past edits from `updated_at`, infer missing actors, or
promise cross-request snapshot isolation. It provides refresh semantics for newly recorded events.

Production runtime/schema/storage/data and real Catalogue/Logo records are `NOT TESTED` and
unchanged. Production migration/rollback, native Tauri runtime, accumulated R8, and deployment were
not run. No real mutation, production access, PR, `main` merge, deployment, factory work, R3, or
R2D.2D occurred.

R2D.2D remains the next planned, separately authorized package. R2D.2C stops here under OPS-01.
