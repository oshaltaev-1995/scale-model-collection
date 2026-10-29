# R3B.1 Personal Image Continuity, Recovery & Truthful Feedback — run report

**Run date:** 2026-10-29

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3b1` from
`8c1b5518733423064f394ab7263d4440204fd560`

**Tested application code:** `9006e012b081c96d9da3ff196ace07b2788a3ecb`

**Implementation commits:**

- `96eec12` — authoritative mutation projections and PostgreSQL regressions;
- `9006e01` — frontend continuity, simple collector presentation and real-stack evidence.

**Alembic:** unchanged sole head `20261029_0067`; no drift

## Finding → correction → regression map

| Independent finding                                                                                                                   | Correction                                                                                                                                                           | Regression evidence                                                                                                |
| ------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Successful overview/lifecycle mutations returned projection defaults and hid a valid fallback until reload.                           | The affected existing mutation responses now resolve the committed owner projection server-side.                                                                     | PostgreSQL mutation-continuity cases plus real browser overview save before reload.                                |
| Delete-last could leave the deleted personal photo current when projection refresh failed.                                            | Confirmed removal invalidates the obsolete source before refresh; pending/error/Retry are explicit and fenced.                                                       | Component delete/refresh-failure/retry sequence and real delete-last fallback restoration.                         |
| Late Collection/Home errors could hide a newer URL; duplicate Home occurrences could consume one another's retry.                     | Recovery has source-revision identity plus in-flight/completed/exhausted state; compatible Home occurrences share success.                                           | Focused late-error, duplicate-occurrence and duplicate-error tests.                                                |
| Any historical failed media row could make the current ready upload report failure.                                                   | Feedback is tied to exact IDs in the active attempt and reports a truthful mixed aggregate.                                                                          | Unit regressions and real corrupt upload → later valid ready upload.                                               |
| Known delivery failures looked like absence; card credits were omitted; universal source labels exposed unnecessary process language. | Unavailable and absent states are distinct; cards are quiet; detail uses “From Catalogue” with accessible optional explanation; explicit required credit is compact. | RU/EN unit assertions, injected browser failure, no-credit generated fixture and separate required-credit fixture. |

## Owner clarification applied

Ordinary collector surfaces do not expose internal generation/reference provenance. The synthetic
normal illustration includes internal fixture evidence in the protected media record, but its owner
DTO and UI expose neither that note nor source/reference fields and render no credit because
`attribution_required=false`. A separate synthetic Catalogue photograph proves that an explicit
`attribution_required=true` still renders only `public_attribution` next to the image.

No real record or historical attribution flag was changed. The separate factual Catalogue Sources
feature and administrative evidence remain intact.

## Validation

| Gate                                                                   | Result                                                                        |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| baseline focused Angular regressions                                   | `4 failed / 96 passed` before application fixes                               |
| final focused Angular                                                  | `3` files / `106` tests pass                                                  |
| final full Angular                                                     | `93` files / `594` tests pass                                                 |
| focused PostgreSQL R3B.1                                               | `5 passed`                                                                    |
| affected Collections/private media/R3B.1 PostgreSQL + isolated S3 flag | `32 passed`                                                                   |
| Ruff / affected mypy                                                   | pass / pass                                                                   |
| Angular lint                                                           | pass                                                                          |
| changed-file formatting                                                | pass; XLIFF excluded because Prettier has no XLIFF parser                     |
| full repository formatting                                             | expected inherited failure in two unchanged files                             |
| RU/EN parity                                                           | `3,596` EN / `3,596` RU, complete                                             |
| optimized localized web build                                          | pass; initial `667.76 kB`; inherited warning `167.76 kB`                      |
| optimized localized native build                                       | pass with the same hard-budget result/warning set                             |
| real PostgreSQL/Garage/worker/API/browser                              | `1/1` pass, `12.5 s`                                                          |
| fixture verify / exact cleanup                                         | `3` private rows, `2` Catalogue publications; `17/17` targeted object deletes |
| schema                                                                 | sole `20261029_0067`; no migration; `alembic check` clean                     |

The two inherited full-format findings are
`frontend/e2e/r2c2-selective-batch-publication-real-api.spec.ts` and
`frontend/src/app/catalogue/catalogue-item-workspace-page.html`. R3B.1 did not rewrite them.

The relevant backend set ran with `SMC_RUN_S3_TESTS=1`, and the end-to-end path used real isolated
Garage bytes and grants. The accumulated full S3/security suite and full R8/production gate were not
run.

## Real acceptance path

The final guarded path used one ordinary Collection owner, a separate ordinary account and a
synthetic Owner Admin only for prerequisite Catalogue publication/revocation:

1. the no-credit generated illustration appeared as a clean Catalogue fallback in list/search/detail;
2. detail showed only the quiet Catalogue indication and accessible optional explanation; internal
   evidence and rights fields were absent;
3. the separate required-credit image rendered its allowlisted public credit outside the artwork;
4. an ordinary overview save retained the fallback in its mutation response without reload;
5. a real private upload wrote bytes to Garage, processed through the worker and became primary;
6. deleting the last ready private photo restored the Catalogue fallback;
7. an injected delivery-refresh `503` showed unavailable + Retry and recovered without stale-source
   revival;
8. a malformed retained upload failed, then a subsequent valid upload reported success for its own
   media ID;
9. the foreign account could not obtain the ready private media grant; publication revocation
   produced confirmed absence without leaking private media into the public DTO;
10. exact fixture verification and cleanup completed before the final stack stop.

The injected `503` is explicitly a browser failure-injection assertion; successful upload,
processing, deletion, fallback and authorization paths used the real stack and were not mocked.

## Screenshot evidence

All four originals were opened at original resolution and inspected. They show no horizontal page
overflow or authoring-provenance panel.

| Original                                                     | State                                                        | SHA-256                                                            |
| ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------------ |
| `01-detail-catalogue-fallback-ru-dark-390.png`               | quiet RU Catalogue fallback and info control                 | `250bc75265f659562a938519d24f6fdfb642dfc4dba133f0d81a6b9969fecf7b` |
| `02-explicit-credit-en-light-768.png`                        | explicit required-credit exception                           | `ff852317eb78238f551f3442598bc431de52e4bdb4ae7ee6d5283239cdb30119` |
| `03-injected-unavailable-en-light-390.png`                   | known Catalogue source, injected unavailable state and Retry | `ae61d55647ab5d2ecdfe99633c83f84e16d508621e1749c0302de4a67be814a6` |
| `04-current-upload-success-with-old-failure-en-dark-320.png` | current upload success despite retained historical failure   | `297d25374458657eb265f6c8468bf5730f3073d30a5840de1b73d795c16fb3fd` |

The ignored evidence root is
`artifacts/renovation-2026/R3B1-20261029-01/`. The final sanitized ZIP and its checksum are generated
after the documentation commit so the archive can record both tested code and final documentation
SHAs without a self-referential Git hash.

## Warnings, limitations and stop

- Existing build warnings remain: initial bundle `667.76 kB`; `home-page.scss` is `7.98 kB` and the
  inherited Catalogue workspace/media-review styles remain at the `8.00 kB` hard-limit boundary.
  Builds pass; R3B.1 introduces no hard-budget error.
- Instant revocation of an already delivered short-lived signed URL is not promised. UI source
  identity and subsequent authorized reads fail closed.
- Broader editor/photo/navigation continuity remains R3C; no R3C, Navigator, multi-scope,
  Analytics, R6, factory or production work occurred.

Production and real user/Catalogue data were not accessed or tested. No PR, main merge, production
migration, deployment or release candidate was created. Stop after normal branch push pending
independent acceptance.
