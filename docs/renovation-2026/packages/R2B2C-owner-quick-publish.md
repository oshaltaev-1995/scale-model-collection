# R2B.2C — Owner Quick Publish

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** R2B.2B Polish `cfd607e9d02617942e195f1eed76161c3df3896a`

**Backend implementation:** `a83e21f68e224bcf3671c383a98f6f41d78ae4c8`

**Workspace implementation:** `958ae32b28de0ca4b847aa1105eb9de21c2c33ad`

**Branch:** `codex/renovation-r2b2c`

## Objective and boundary

Let Owner Admin submit one personally checked manual image and give one explicit publication
authorization. Mandatory file/rights processing and the five ADR-R2-001/R2-002 facts remain
separate; a durable server intent completes them without another browser action. The existing
**Save as candidate** path remains non-automatic.

This package covers one CatalogueItem at a time in the existing
`/catalogue/manage/items/:id` editor. It does not add batch selection, factory/AI work, Reviewer
mutation, a second media pipeline or a new admin route. OPS-01 remains active.

## Exact Owner interaction

For a published item, Owner performs three required preparation interactions — choose the file,
enter/confirm sufficient rights/provenance, and confirm Catalogue use — followed by one publication
action: **Save and publish**. For a draft there is one additional explicit checkbox authorizing
publication of that exact model version. There are **zero follow-up approval, selection,
suitability or publication clicks**.

The alternative button **Save as candidate** uses the same file and rights form but only uploads
and processes the candidate. It creates no Quick Publish intent and no automatic editorial facts.

## Durable authorization and schema

Additive migration `20261028_0063_catalogue_media_quick_publish` creates:

- `catalogue_media_quick_publish_intents` — exact Owner/item/media authorization, request and
  authorization fingerprints, immutable rights/upload/facts expectations, prior active
  selection/publication state, separate suitability/item/record-publication flags, accepted
  checksum/review fingerprint, resulting domain IDs and bounded lifecycle;
- `catalogue_media_quick_publish_steps` — append-only per-attempt results for processing,
  technical approval, selection, suitability, optional record publication, image publication and
  public verification.

Foreign keys are `RESTRICT`; existing media, decisions, selections and publication history are not
rewritten. The sole repository Alembic head becomes `20261028_0063`. No production migration ran.

## Protected API and worker

Owner-only endpoints create/read the intent and retry only a failed final verification. Guest,
Ordinary User and Reviewer cannot create, read, alter, retry or execute it. Responses omit rights
evidence payloads, storage keys, originals, worker payloads and actor/session data.

The ordinary upload grant/finalize and `process_catalogue_media` job remain authoritative for
untrusted bytes. In the same processing transaction that establishes exact checksum, review
fingerprint and all required derivatives, the system queues one stable
`catalogue_media_quick_publish` job. Its encrypted payload carries only intent ID plus a bounded
verification-only flag.

The worker performs separately committed, recoverable steps:

1. revalidate Owner authority, exact item facts/version, prior selection/publication, rights,
   upload identity, checksum, review fingerprint and derivative set;
2. append technical approval of those processed bytes;
3. append the exact active selection;
4. append Owner-sourced `suitable` for that selection fingerprint without inventing AI/research
   evidence;
5. publish the exact draft record only when the separate version-bound opt-in exists;
6. re-read locked readiness and append the ADR-R2-002 per-item publication checkpoint;
7. resolve the normal public projection, issue a real read grant and `HEAD` the expected detail
   derivative before marking the intent `published`.

The frontend only creates the intent, uploads/finalizes the file and reads durable status. It does
not call approve/select/decision/publication endpoints or run a timer-driven privileged chain.

## Recovery, concurrency and replacement

- Intent and background-job idempotency keys make double submit converge on one media/intent.
- A completed step is discovered from append-only evidence and is not repeated after worker
  restart; stored selection/decision/publication IDs are revalidated before continuing.
- Concurrent item edit, selection, revocation/publication or rights/review mutation terminates
  fail-closed. The old authorization is never rebound to a new fingerprint.
- Transient object-storage failure uses normal bounded worker retry. If checkpoint creation
  succeeded but verification ultimately failed, Owner may retry only verification.
- A current public image A remains eligible while B uploads/processes. B cuts over only after its
  own exact publication checkpoint; failure/staleness leaves A and both histories intact.
- Partial success is not presented as publication success.

## UI and truthful state

The polished candidate-first workspace is retained. Owner sees one of: uploading, processing,
publishing, published, or review required after failure/change. Reload/login restores the latest
Owner intent for the item. Draft publication is visibly opt-in. RU/EN, Light/Dark, 1440/768/390/320,
keyboard focus and no-overflow behavior are covered. Reviewer retains the neutral read-only view
and sees no Quick Publish controls.

## Acceptance

- backend Quick Publish, CatalogueMedia and deploy-safety: `PASS` — 54 tests against isolated
  PostgreSQL/Garage;
- migration-chain compatibility: `PASS` — 20 tests;
- Alembic heads/current/check: `PASS` — sole/current `20261028_0063`, no pending operations;
- Ruff format/check and strict MyPy for affected source: `PASS`;
- full Angular suite: `PASS` — 90 files / 511 tests;
- Prettier, Angular lint and i18n: `PASS` — 3,050 EN / 3,050 RU;
- localized production build: `PASS` (existing warning budgets remain warnings);
- real PostgreSQL/Garage/FastAPI/worker/Angular/Playwright gate: `PASS` — 3/3;
- visual inspection of privacy-safe viewport evidence: `PASS`.

The real gate proves ordinary candidate deferral, draft Quick Publish, tab reload after finalize,
real bytes/derivatives, public DTO, role denials, safe A→B replacement, history preservation,
RU/EN, Light/Dark and supported narrow widths. Backend regressions cover worker restart,
idempotency, partial-step recovery, malformed/rights/storage failures and stale concurrent changes.

## Stop boundary

Production, real Catalogue media/data, factory jobs, batch publication, R2C, R2D, R3, R7, main
merge and deployment were not touched. The package stops after R2B.2C. The full release gate and
production migration/runtime remain `NOT TESTED`.
