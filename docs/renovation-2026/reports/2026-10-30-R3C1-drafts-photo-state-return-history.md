# R3C.1 Drafts, Photo State and Return History — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3c1` from
`d4c5db06628e32cf0ded42799efc15531296b400`

**Tested application code:** `04241a42b848666d4e789d584639d5f7e8edc7fd`

**Final browser harness:** `cd9b15bdde4df024b915534c02137a116bb6eace`

**Alembic:** unchanged sole/current head `20261029_0067`; no migration and no drift

## Commits and implementation map

1. `7297160` — draft-safe server item adoption, exact-delete state, device-local generation fences,
   immutable bounded return contexts and the focused regression set.
2. `04241a4` — immediate copy of a restored return snapshot into its fresh working key, preserving
   browser Forward before another item click.
3. `cd9b15b` — final real-browser recovery assertion scoped to the photo manager and one bounded new
   screenshot instead of repeating R3C's accepted visual matrix.

The documentation commit follows these application/test commits. No published history was
rewritten.

## Red baseline and correction evidence

The new candidate regressions were first retained against the required base. The focused baseline
reported `7 failed / 117 passed`: one failure each for draft-preserving link mutation, late save,
delete-refresh failure, local item A/B photo state, Collection A/B read state, stale `section` and
mutable return-key history. The final focused run reports `136/136`; the final full Angular run
reports `632/632` across `94` files.

Deterministic deferred tests, rather than an ordinary happy-path browser journey, are the evidence
for the A/B races. They prove old successes, rejections and finalizers cannot change a newer item or
Collection, revoke its URLs or clear its busy state. The browser path supplies integration evidence
for the user-visible sequences and controlled refresh failure.

## Real server journey

The isolated fixture used one synthetic Ordinary owner, two synthetic Catalogue references and
Garage objects with exact fixture ownership:

1. entered `/collections?section=duplicate`, switched to the real Collection section, applied
   search A and opened item A with a bounded return key;
2. used browser Back and Forward and asserted both URL and rendered list/item identity;
3. edited item A, invoked the real Catalogue unlink endpoint and verified the unsaved name remained;
4. exercised the dirty Stay dialog, saved the overview, returned to search A, then traversed search
   B/item B and back to the older A history without the later B state rewriting it;
5. created a separate synthetic physical item and uploaded two generated PNG byte streams through
   the real private upload/finalize/worker path;
6. selected/reordered the second photo, let its real DELETE succeed, then injected `503` only into
   the immediately following media-list GET;
7. verified the deleted ID/card/actions were absent, the other photo remained, the manager showed
   error plus Retry, and Retry loaded only the authoritative remainder;
8. completed the existing RU route and last-photo deletion regression.

The final real server test passed `1/1` in `6.5 s`. Fixture verification found both reference items,
zero active/failed private media and both Catalogue publications. Exact cleanup subsequently
removed `2` synthetic private-media rows and completed `16/16` targeted object deletions. It did not
scan or remove a broad bucket prefix.

## Real local/offline journey

The inherited real browser-local journey passed `1/1` in `3.1 s` with real IndexedDB and no API
mutations. It created three original PNGs, persisted explicit primary/order state, reloaded, switched
to the RU localized PWA, waited for its installed manifest/controller, went offline and reloaded the
same bytes and metadata.

The new service regression supplies the missing semantic proof: exported order stays `[A, B, C]`
while `C` is primary and is not moved first. The restored photo bytes, order and explicit primary
all match. Portable ZIP remains version `1.3`.

## Executed versus inherited gate

| Gate                          | Status                                     | Result / provenance                                                    |
| ----------------------------- | ------------------------------------------ | ---------------------------------------------------------------------- |
| new red regressions           | executed on required base                  | `7 failed / 117 passed`, raw output retained                           |
| focused Angular               | executed after final application code      | `5` files / `136` tests pass                                           |
| full Angular                  | executed once after final application code | `94` files / `632` tests pass                                          |
| lint / changed E2E formatting | executed                                   | pass / pass                                                            |
| RU/EN parity                  | inherited because no strings changed       | unchanged `3,609 / 3,609` from R3C                                     |
| optimized localized web       | executed                                   | pass; initial `676.60 kB`, item `226.56 kB`, Collection `89.62 kB`     |
| optimized localized native    | executed                                   | pass with the same warning categories; build only, not a device test   |
| real server browser           | executed                                   | `1/1`; real isolated writes plus controlled post-DELETE GET failure    |
| real browser-local            | executed                                   | `1/1`; IndexedDB and RU offline PWA reload                             |
| backend/privacy               | unchanged and inherited                    | R3B.1 `9006e012...`, R3B.2 `68723561...`, cumulative R3B `57fda5ac...` |
| schema                        | executed                                   | sole/current `20261029_0067`; no drift/new operation                   |
| production / real data        | prohibited                                 | unchanged and `NOT TESTED`                                             |

## Visual review

Only `09-delete-refresh-failure-en-dark-320.png` is new. It was inspected at original size after the
assertions had proved that the deleted second photo was absent. It shows the remaining synthetic
photo, visible load error and Retry action with no horizontal document overflow. The screenshot is
evidence of the recovery state, not of the deferred A/B race mechanics. The eight R3C originals are
inherited because R3C.1 changes no layout, style or user-facing copy.

## Warnings and limitations

- Initial bundle is `676.60 kB` against the inherited `500 kB` warning and `1 MB` error threshold,
  an increase of `1.72 kB` from R3C. Existing stylesheet warnings remain; no hard budget failed.
- `media-review-page.scss` and `catalogue-item-workspace-page.scss` remain at the `8.00 kB` error
  boundary without exceeding it. R3C.1 did not move styles globally to evade budgets.
- The real browser uses controlled routing only for the GET after a successful real DELETE. Upload,
  DELETE, retry and all other successful mutations/responses use the isolated real stack.
- Deferred component tests are authoritative for old-response races; the package does not claim
  that the bounded browser journey deterministically reproduced every scheduler interleaving.
- Native evidence is an optimized build, not physical-device acceptance. Production, real users,
  real Catalogue records and real media were not accessed.
- R3D Navigator, selected Collection scope/Analytics, broad R6 polish and later roadmap work remain
  deferred and unauthorized.

## Evidence and stop

The ignored root `artifacts/renovation-2026/R3C1-20261030-01/` contains raw red/final logs, exit
statuses, Playwright JSON, the inspected original, fixture verification/cleanup and stopped-stack
evidence. A sanitized ZIP is generated after the final documentation commit so it can record exact
application, browser-harness and documentation SHAs without changing repository history.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, release candidate, real-data mutation or R3D work occurred. Stop after normal branch
push pending independent acceptance.
