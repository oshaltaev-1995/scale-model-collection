# R3B.2 Bounded Image Recovery & Complete Upload Outcomes — run report

**Run date:** 2026-10-29

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3b2` from
`c4d08fd7276b74c37072e3279c3526351d6a2941`

**Tested application code:** `68723561ca602e8200be023a09e74dbf7314e979`

**Implementation commits:**

- `0730550` — bounded logical-image recovery, durable replacement requirement and complete upload
  outcomes with component regressions;
- `8e567f0` — exact fixture cleanup failure propagation and deterministic tests;
- `6872356` — real browser delivery-failure counting and manual-retry acceptance.

**Alembic:** unchanged sole head `20261029_0067`; no drift

## Executed validation

| Gate                                      | Result                                                               |
| ----------------------------------------- | -------------------------------------------------------------------- |
| pre-fix focused Angular                   | expected red: `6 failed / 106 passed`                                |
| pre-fix fixture cleanup                   | expected red: `1 failed / 1 passed` (`StorageError` swallowed)       |
| final focused Angular                     | `3` files / `112` tests pass                                         |
| final full Angular                        | `93` files / `600` tests pass                                        |
| fixture cleanup unit tests                | `3 passed`                                                           |
| changed Python Ruff / mypy                | pass / pass                                                          |
| Angular lint                              | pass                                                                 |
| changed-file formatting                   | pass                                                                 |
| RU/EN parity                              | `3,596` EN / `3,596` RU, complete                                    |
| optimized localized web build             | pass; initial `667.76 kB`, inherited `167.76 kB` warning             |
| optimized localized native build          | pass with the same warning set                                       |
| real PostgreSQL/Garage/worker/API/browser | `1/1` pass, `13.6 s`                                                 |
| fixture verify / exact cleanup            | `3` private rows, `2` Catalogue publications; `17/17` object deletes |
| schema                                    | sole `20261029_0067`; current=head; no drift                         |

The final changed-file checks were run against the tested code SHA. Full-repository Prettier was
not repeated: R3B.1 already records inherited unrelated formatting findings in
`frontend/e2e/r2c2-selective-batch-publication-real-api.spec.ts` and
`frontend/src/app/catalogue/catalogue-item-workspace-page.html`; neither file changed here.

No application-backend file or schema changed. The accumulated backend/publication/security and
10k campaigns were not repeated. R3B.1's `32 passed` affected PostgreSQL/S3 result, backend API
acceptance and bounded-query evidence are inherited from
`9006e012b081c96d9da3ff196ace07b2788a3ecb`.

## Real acceptance path

The existing guarded R3B scenario ran once on final code with isolated PostgreSQL, Garage, worker,
FastAPI and the optimized localized Angular build. Its accepted upload, processing, deletion,
privacy and fallback steps remain unchanged. The narrow recovery assertion now does this:

1. start from the real eligible Catalogue fallback and capture its exact signed derivative URL;
2. abort that derivative delivery;
3. allow the real owner item API to return a changed signed URL and expiry;
4. abort the renewed derivative delivery too;
5. assert the browser made exactly **one** automatic `GET /api/v1/items/{id}?image_kind=detail`;
6. observe **Image temporarily unavailable** and the explicit **Retry** action;
7. click Retry, observe exactly one further metadata GET, and verify the real derivative loads.

Only the two identified derivative deliveries were injected as failures. The item API, grants,
worker, object storage, upload, delete-last restoration, cross-owner denial and final cleanup were
real isolated-stack operations.

## Evidence

The ignored root is `artifacts/renovation-2026/R3B2-20261029-01/`. Important records include:

- `logs/baseline-focused-angular-red.log` and `logs/baseline-fixture-cleanup-red.log`;
- final focused/full/static/build logs;
- `logs/real-browser-e2e.log` and `metadata/playwright-results.json`;
- Alembic head/current/check output;
- seed, verify and exact `17/17` cleanup output.

The four inspected R3B.1 screenshots remain the visual evidence for unchanged presentation:

| Inherited original                                           | SHA-256                                                            |
| ------------------------------------------------------------ | ------------------------------------------------------------------ |
| `01-detail-catalogue-fallback-ru-dark-390.png`               | `250bc75265f659562a938519d24f6fdfb642dfc4dba133f0d81a6b9969fecf7b` |
| `02-explicit-credit-en-light-768.png`                        | `ff852317eb78238f551f3442598bc431de52e4bdb4ae7ee6d5283239cdb30119` |
| `03-injected-unavailable-en-light-390.png`                   | `ae61d55647ab5d2ecdfe99633c83f84e16d508621e1749c0302de4a67be814a6` |
| `04-current-upload-success-with-old-failure-en-dark-320.png` | `297d25374458657eb265f6c8468bf5730f3073d30a5840de1b73d795c16fb3fd` |

One new original was retained and inspected: the R3B.2 bounded two-failure unavailable/Retry state
at 390 px, `03-injected-unavailable-en-light-390.png`, SHA-256
`ae61d55647ab5d2ecdfe99633c83f84e16d508621e1749c0302de4a67be814a6`. Its identical hash confirms
that the correction changes retry behavior, not the accepted visual presentation.

The sanitized ZIP and its SHA-256 are generated after the documentation commit so the archive can
record both the tested application SHA and final documentation SHA without a self-referential Git
hash.

## Warnings, limitations and stop

- Existing build warnings remain. Initial bundle is `667.76 kB`; `home-page.scss` is `7.98 kB` and
  inherited Catalogue workspace/media-review styles remain at the `8.00 kB` hard-limit boundary.
  This package changes no stylesheet and introduces no hard-budget error.
- A short-lived signed URL already delivered to an authorized browser is not instantly revoked.
  Subsequent owner reads and logical/transport identity checks remain fail-closed.
- R3C workspace/navigation continuity, Navigator, selected-Collection scope, Analytics, R6,
  factory and release work remain separate approvals.

Production and real user/Catalogue data were not accessed or tested. No PR, main merge, production
migration, deployment or release candidate was created. Stop after normal branch push pending
independent acceptance.
