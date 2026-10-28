# R2B.2C Owner Quick Publish — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2b2c`

**Exact base:** `cfd607e9d02617942e195f1eed76161c3df3896a`

**Backend implementation:** `a83e21f68e224bcf3671c383a98f6f41d78ae4c8`

**Workspace implementation:** `958ae32b28de0ca4b847aa1105eb9de21c2c33ad`

**Documentation closeout:** this report is committed afterward; final pushed HEAD, upstream
equality and clean status are recorded in the Git handoff because a commit cannot contain itself.

## Executive result

Owner can now choose a manual image, provide mandatory rights/provenance, confirm Catalogue use
and press **Save and publish** once. A draft adds one explicit checkbox authorizing publication of
that exact record version. After file finalize there are zero approval, selection, suitability or
publication clicks: the durable server workflow continues with the tab reloaded and reports success
only after public projection and derivative verification.

**Save as candidate** remains adjacent and unchanged in meaning. It uploads/processes the file but
does not create suitability, selection or publication automatically. No factory request is made.

## Durable lifecycle and exact authorization

The Owner-only create endpoint first creates the ordinary exact upload submission and one
`CatalogueMediaQuickPublishIntent`. The intent stores:

- Owner, CatalogueItem and CatalogueMedia identities plus idempotency/request fingerprint;
- exact rights declaration and upload-identity fingerprints;
- item lock version and image-significant facts fingerprint;
- prior active selection identity/media/fingerprint and latest publication ID/event number;
- separate suitability, item-publication and draft-record-publication permissions;
- accepted checksum/review fingerprint, resulting selection/decision/publication/derivative IDs;
- bounded status/error and append-only result history for each stage.

Ordinary media processing validates real bytes, strips metadata, creates thumbnail/gallery/detail
derivatives and binds checksum/review evidence. In that transaction it queues one idempotent narrow
job. The worker receives no Owner session; its encrypted payload contains only intent ID and a
verification-only flag.

Each later step locks and rechecks exact state, writes the ordinary domain row/audit event, records
one intent step, and commits independently. A fresh worker skips a proven completed step and checks
its stored domain ID before continuing. It does not manufacture AI, research or external-review
evidence: the `suitable` decision source is the named Owner authorization.

For draft items, record publication increments the lock version only after the original exact facts
and explicit opt-in pass. The intent records that effective version before the image checkpoint.
Any prior edit stops the old intent rather than adopting the new facts.

## Recovery and concurrency evidence

Backend integration covers:

- same-key sequential and concurrent double submit converging on one intent/media;
- separate fresh Worker instances resuming queue work;
- a storage read failure after checkpoint creation, normal retry, one selection/decision/
  publication and `retryable → succeeded` verification evidence;
- exact item edit, competing selection, prior-publication revocation, rights mutation and review
  fingerprint mutation stopping fail-closed;
- malformed bytes and incomplete licensed-rights declaration producing no publication;
- draft record authority, existing published item and safe A→B replacement;
- ordinary candidate deferral and Owner/Reviewer/Ordinary/Guest direct API matrix.

The public image A remained available while replacement B's finalize request was intentionally
paused. After B's exact checkpoint and verification, the public DTO changed to B and protected
history contained both candidates. A failed/stale B never receives a checkpoint and cannot remove
A under ADR-R2-002.

Verification failure never triggers another publication. The only recovery endpoint is Owner-only
and queues a verification-only job against the existing publication ID. Terminal statuses expose a
bounded error code, not provider/storage details.

## Real isolated browser/API acceptance

The final guarded run used synthetic records and users with isolated PostgreSQL, Garage, FastAPI,
the actual worker, localized Angular and Playwright. It passed 3/3 serial cases in 12.7 seconds:

1. ordinary candidate stays deferred; a separate draft uses one **Save and publish** action,
   reloads immediately after finalize, restores durable processing state, publishes the record and
   exact image, then loads the real public DTO and derivative;
2. published image A remains public while replacement B is paused in transfer, then cuts over only
   after B reaches verified `published`; RU 390/320 states and two-candidate history pass;
3. Reviewer and Ordinary direct writes/status reads return `403`, Guest write returns `401`, and
   Reviewer UI contains neither upload action.

The browser observed exactly one Quick-intent POST and no approve/select/suitability/publication or
factory requests. Thus Angular did not perform the privileged chain. Page reload, keyboard Enter
on the main CTA, Axe serious/critical, Light/Dark, EN/RU and 1440/768/390/320 no-overflow assertions
passed. Fixture cleanup passed.

## Verification results

| Check                                                                    | Result                                           |
| ------------------------------------------------------------------------ | ------------------------------------------------ |
| Ruff format/check                                                        | `PASS` — 439 files / no findings                 |
| Strict MyPy on 9 affected backend source files                           | `PASS`                                           |
| Quick Publish + CatalogueMedia + deploy-safety against isolated services | `PASS` — 54 tests                                |
| New and legacy migration-chain tests                                     | `PASS` — 20 tests / 78.37 s                      |
| Alembic heads/current/check                                              | `PASS` — sole/current `0063`; no pending ops     |
| Full Angular unit suite                                                  | `PASS` — 90 files / 511 tests                    |
| Prettier and Angular lint                                                | `PASS`                                           |
| i18n parity                                                              | `PASS` — 3,050 EN / 3,050 RU                     |
| Localized production build                                               | `PASS`; existing warning budgets remain warnings |
| Real PostgreSQL/Garage/worker/API/browser gate                           | `PASS` — 3/3 / 12.7 s                            |
| Axe, keyboard and 320/390 overflow checks                                | `PASS`                                           |
| Original screenshot visual review                                        | `PASS`                                           |
| `git diff --check`                                                       | `PASS` before implementation commits             |

The migration was downgraded to `20261027_0062` and upgraded to sole head `20261028_0063` in the
isolated database. No expensive full production release gate was run.

## Changed implementation surfaces

- additive `20261028_0063` migration and new intent/step models;
- Owner-only Quick Publish API and exact orchestration service;
- ordinary CatalogueMedia processing/finalize bridge and BackgroundJob handler/failure settlement;
- reusable catalogue record-publication revision helper;
- existing model editor, media service, RU/EN messages, focused unit and real E2E coverage;
- guarded synthetic fixture and Make target;
- migration-head assertions and operational smoke-script expected head.

Public Catalogue DTO shape, private CollectionItem media, Reviewer permissions, historical cohort
snapshots, existing selection/decision/publication rows and factory pipeline were not changed.

## Visual evidence SHA-256

Evidence directory (ignored by Git):
`artifacts/renovation-2026/R2B2C-20261028-01/browser/real/`.

| Capture                                                     | SHA-256                                                            |
| ----------------------------------------------------------- | ------------------------------------------------------------------ |
| `01-quick-publish-ready-en-light-1440.png`                  | `0414b014c78cf3b92461bf97ebeda5c6e62c7cc2281b542f41e8fa361b5b80be` |
| `02-quick-publish-ready-en-light-390.png`                   | `5a058ac91f1413cb0f11fa5b5a3c8a65595dfaaea5590003fb15e8e4fbf71899` |
| `03-quick-publish-ready-en-light-320.png`                   | `48cea36c46efc6f40ca6d2cff057037be0a86371ac0d5ada7de6cabd7dc44bcc` |
| `04-durable-status-after-reload-en-light-1440.png`          | `216bf19018142f37c3d261bf00e4676413da8358ec49f9bd4bd176547f8557aa` |
| `05-quick-published-en-light-1440.png`                      | `38d494ddb7d8c630276cd747cd0d37e76d330e8807215c9449fc65bff751b107` |
| `06-quick-published-en-dark-768.png`                        | `4c90bb593e20d3292c707a262c29934fa4d12484e90cc77ed4aaf7c1c568d0d0` |
| `07-replacement-uploading-a-still-public-en-light-1440.png` | `0419b720399e9057de65c509ea135de7074630f4d6465bfc2987517d3ac09c3c` |
| `08-replacement-published-en-light-1440.png`                | `d70774d23cb45856e15733bb9f9c9690620af8838d7b206a081741becfe5ff08` |
| `09-replacement-published-ru-light-390.png`                 | `8d6c91476a5aeae370bc2da71ae5611bb06f8f2db4d31c007e834a53f3969b87` |
| `10-replacement-published-ru-light-320.png`                 | `31a22e36f7f1e75f60367f809e94df8775638f9dcc0dc2c45951fd2a20a0220a` |

The captures were inspected, not merely generated. They show the required rights/draft warning,
adjacent candidate/Quick actions, durable processing after reload, verified completion, old A while
B is pending, B after cutover and RU narrow layouts without horizontal overflow.

## Limitations and stop

- Production, real CatalogueMedia, current production SHA and production migration are `NOT
TESTED`.
- The storage-outage recovery regression uses the real integration stack with a controlled failing
  storage adapter; the successful browser path uses real Garage, but no Garage container outage was
  induced.
- Worker restart is exercised through fresh Worker instances over the durable database; the real
  browser gate uses the actual worker but does not kill its container mid-job.
- Existing Angular initial/component warning budgets remain visible; no budget was raised and the
  modified workspace stylesheet remains below its error threshold.
- R2C batch/queue, R2D merge, R3 private-photo fallback and R7 factory work remain unstarted.

`PASS` is justified for this bounded slice: exact authorization is durable, execution no longer
depends on the tab, the role/concurrency/recovery/replacement boundaries pass integration tests,
and the real isolated public DTO/derivative path succeeds. The package stops here without merge,
release or deployment.
