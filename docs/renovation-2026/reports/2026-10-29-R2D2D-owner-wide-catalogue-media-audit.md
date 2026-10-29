# R2D.2D Owner-wide Catalogue Media Audit — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2d` from
`a765310d92b823a443ca528fd0de530764c033c6`

**Backend commit:** `729b0ca8316b923ec108905d5864b606c42f1b3c`

**Frontend commit:** `398e9bf3287fff8dce3e714d2dcaab3d430dba66`

**Final test-fence commit / tested application:**
`ab17b2df3e3663d388aecc3218dbb7c971cb1bc4`

## Result

The existing `/catalogue/media-review` workspace now provides one coherent protected administration
surface:

1. **Models** preserves the R2C item-readiness, real no-image and selective-batch workflow.
2. **Images** shows every current and historical global `CatalogueMedia` candidate as its own media
   identity.
3. **Needs attention** filters the same candidates by explicit server-derived reasons.
4. **History** shows recorded media decisions and outcomes without treating pending queue state as
   a completed action.

The implementation adds no parallel admin route, event store, queue table, factory command,
historical backfill or implicit media mutation. Audit navigation and preview requests are read-only.
Existing Owner approval, selection, suitability, Quick Publish, item publication, revocation and
batch commands keep their established exact-command and role boundaries.

## Exact candidate and history semantics

- technical state, rights completeness, dimensions, duplicate relationship and error code belong
  to the exact media row;
- active selection requires the exact non-superseded item/media selection; older selections are
  historical;
- current suitability requires the exact active selection, media UUID, checksum and fingerprint;
- current publication is resolved through the existing fail-closed projector and must return the
  exact media UUID; item and cohort history alone never means currently public;
- manual/factory/migration lineage is derived only from exact candidate evidence and otherwise
  returns `unknown`;
- Quick Publish and batch state attach only through recorded exact media identity; authorizer and
  executor meaning remain distinct;
- current attachment and immutable original/event-time item identity stay distinct through real
  merge history, including `D -> S -> T`;
- C.2 `legacy_current_state`, `legacy_unmoved_audit` and genuine audit distinctions are preserved;
  unverifiable legacy associations are omitted rather than relabelled.

The global history is one bounded SQL union over the accepted R2D.2C immutable sources. It does not
call every item Timeline and does not assemble all events in Python or the browser.

## Protected API, permissions and privacy

Implemented projections:

```text
GET /api/v1/catalogue/review/media/audit
GET /api/v1/catalogue/review/media/audit/history
```

Owner and Catalogue Reviewer receive protected reads. Reviewer remains read-only. Direct Ordinary
requests return `403`; Guest requests return `401`. The tests also prove that unrelated item/media
pairs cannot use the protected preview.

The DTOs are explicit allowlists. They contain no private `CollectionItem`/`Media`, CatalogueLogo,
original, object key, signed storage URL, rights evidence body, legal note, raw audit/worker payload,
token, grant, email or collector/financial data. The private synthetic sentinel is absent from every
response. The list performs no object-storage `HEAD`, original fetch or read-grant generation.
Visible thumbnails use the accepted exact item/media proxy; a later storage failure becomes a local
readable fallback without hiding the text record or starting a retry loop.

## Filters, cursors and live queue behavior

The candidate projection supports localized human search, manufacturer/series, exact item/media,
evidenced source, technical state, rights completeness, selection, suitability, publication,
attention reason, Quick/batch state and timezone-aware date instants. History supports its compatible
human/item/media/source/event/date filters. Invalid combinations return bounded `422` responses.

Maximum page size is 50. Opaque cursors are versioned and bound to view, filter digest and exact SQL
order. Tests cover timestamp ties, malformed Base64/JSON, wrong view/filter/item, booleans,
non-finite exponent values, oversized integers and invalid ranks. Static traversal has no duplicate
or omission.

This is deliberately a live keyset, not snapshot isolation. An insert before the cursor is seen on
refresh; deletion removes a record; a mutable status/attention change can move membership. The UI
clears pagination when view/filter context changes and shows a refreshed truthful state rather than
retaining the wrong row. No unbounded total count is required or claimed.

## Query and migration evidence

The final performance fixture created 1,000 synthetic items with 10 media candidates each and mixed
processing, lineage, selection, publication and orchestration states. Only a small exact set of
synthetic storage objects was created. Every filter/order/`LIMIT + 1` is applied in PostgreSQL before
page enrichment.

| Projection | Rows returned | Queries | Local latency | Bytes |
| --- | ---: | ---: | ---: | ---: |
| small Images control | 7 | 12 | 149.619 ms | 9,345 |
| Images at 10,000 | 25 | 12 | 48.968 ms | 30,281 |
| Needs attention at 10,000 | 25 | 13 | 73.839 ms | 29,440 |
| History at 10,000 | 25 | 4 | 386.186 ms | 22,344 |
| manufacturer + approved | 25 | 12 | 38.572 ms | 29,125 |

Query counts remain fixed between the small and large datasets. The plans justify additive index
`ix_catalogue_media_item_created_id` over `(catalogue_item_id, created_at, id)`. Migration
`20261029_0067` was downgraded to `0066`, upgraded again and checked for drift in the isolated local
database. There is one Alembic head: `20261029_0067`. No production migration occurred.

PostgreSQL JIT is disabled only for the attention read transaction because measured compile cost of
the multi-predicate reason expression exceeded its execution cost. The instrumented cold History
plan remains slower than the warmed API result; at 10,000 rows the bounded API is 386 ms/four
statements. This is retained as honest future scale-monitoring evidence, not hidden behind a new
cache or state table.

## Workspace behavior

The interface uses four clear view labels and the existing OMA VERSTAS tokens. Primary filters stay
compact; additional controls are in an accessible disclosure, active filters remain visible and can
be cleared. Cards show human model context and short exact states, with UUIDs/details under
disclosure. Mobile cards do not repeat a large technical matrix.

View/filter/page/return/focus state is URL-driven. Late requests, errors and finalizers are fenced;
duplicate Load more is blocked. Opening one exact candidate and returning restores that candidate's
focus. Back/Forward and route reuse do not show a previous record. The existing Models no-image and
unique-item selection workflow remains available, and multiple media rows never create duplicate
batch targets or change the active candidate.

The final real run makes no mutation request while browsing Images, Attention or History. Reviewer
sees one neutral read-only explanation and no Owner-only controls. RU/EN, Light/Dark, keyboard,
1440/768/390/320 and no-horizontal-overflow checks pass.

## Verification results

| Gate | Result |
| --- | --- |
| Ruff format/check | pass; 457 files / no findings |
| strict mypy | pass; 174 source files |
| affected PostgreSQL media/Timeline/merge/Quick/batch | 71/71 pass in 72.48 s |
| Alembic downgrade/upgrade/heads/check | pass; sole `20261029_0067`; no drift |
| Angular lint | pass |
| RU/EN parity | 3,578 / 3,578 |
| complete Angular after final application code | 93 files / 564 tests pass |
| exact optimized `npm run build` | pass |
| exact optimized `npm run build:native` | pass |
| final `make r2d2d-real-e2e` | 3/3 pass; fixture verify and cleanup pass |
| 10,000-row performance fixture | pass; 10,000 exact rows removed, zero remain |

The first final browser attempt exposed a race in the new test itself: the route-driven selection
reload could replace the checkbox DOM between adjacent assertions. No application behavior failed.
The test now waits for the persisted URL identity and asserts the new DOM; the full clean rerun then
passed. Both attempt logs are retained.

Repository-wide Prettier reports two inherited unrelated files:
`e2e/r2c2-selective-batch-publication-real-api.spec.ts` and
`catalogue-item-workspace-page.html`. All R2D.2D changed files pass formatting; no unrelated sweep was
performed.

Optimized web/native output remains 668.20 kB initial against the inherited 500 kB warning. The new
audit component is 5.97 kB, the parent workspace 7.98 kB, and the existing item workspace 8.00 kB
against unchanged 4 kB warning / 8 kB error budgets. Both builds exit `0`; optimization and budgets
were not weakened.

## Visual evidence

All nine original settled captures were manually inspected after the final localized build.

| File | Coverage | SHA-256 |
| --- | --- | --- |
| `01-images-exact-facts-en-light-1440.png` | compact Images view and separate candidate facts | `be999dd8046742840c3a2513b222ed0a3494ec6a2bb5f0b78fe7cc1e7aeaa925` |
| `02-return-context-en-dark-390.png` | exact candidate focus restored after workspace round trip | `62bbf2e7471c2050f4cb80c98fef636049d1ff7da74e465ec0a485cd25431fae` |
| `03-attention-reason-ru-dark-390.png` | RU mobile processing-failure reason | `93eae1b44ecebc6011726224ddef734cf93d1519db31f9e1b86ae186c4dd4424` |
| `04-history-outcomes-en-dark-768.png` | loaded immutable outcomes and qualified legacy evidence | `8d1f80eafd442aa86da6c08c01da038ef2ea3821c61e4ad95ab544e0bcbacb75` |
| `05-unavailable-preview-ru-light-320.png` | readable unavailable-preview fallback | `0fed2e30cbebca31b6399c3da461f18aa520a610f5b14d0b40a23e918f5a41c8` |
| `06-models-no-image-selection-en-light-1440.png` | preserved real no-image Models selection | `dca6581a58322f16bd28b399619d777b23b40dd53f652b8cd5dfd6d8bda752ae` |
| `07-reviewer-readonly-ru-dark-320.png` | Reviewer read-only mobile state | `47ddb65eca5f27ed92c94ea312400118c1c8e51bf45fdb93d094e21a0bc5fe07` |
| `08-empty-active-filter-en-light-390.png` | light-theme active filter and truthful no-results state | `a7942b230f990800f7ec1dfc8921144aa21c0105a3c91293015f44ccdc20a0db` |
| `09-history-filter-reviewer-en-light-390.png` | Reviewer history filter and recorded approval | `d2b6e3fd7eddf099f01bbc79cd3ae369ff0ab67a7a711ec32a5d1bee8a00abbb` |

## Limitations and deferred work

1. Live cursors do not freeze mutable queue membership; this is documented and tested.
2. Unknown legacy identity is omitted/qualified rather than reconstructed.
3. No total count is calculated; `returned_count` is the current page only.
4. Broader shared typography/spacing remains R2-UI-003/R6 and was not redesigned.
5. Private CollectionItem photo priority remains R3; factory integration remains R7.
6. No production scale, data or storage behavior was tested.

## Evidence, cleanup and stop

Ignored evidence root:
`artifacts/renovation-2026/R2D2D-20261029-01/`. It contains exact command logs and exit results,
Playwright JSON, 10,000-row measurements and plans, screenshot originals and manifest, Git state,
contract snapshots and exact database/storage cleanup results. The sanitized ZIP and SHA-256 are
reported in the final handoff.

Production application, schema, storage and data are unchanged and `NOT TESTED`. No production
access, production migration, real Catalogue/Logo mutation, PR, `main` merge, deployment, release
candidate, R3, R6 redesign, R7 factory integration or later package occurred. Stop after R2D.2D.
