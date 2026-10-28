# R2C.2 Selective Owner Batch Publication — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2c2`

**Exact base:** `5b632955fbb8eb5dae9e9188511996fddb8c8dfd`

**Residual-polish commit:** `4c4e70b`

**Backend/migration commit:** `da443c2`

**Frontend/acceptance commit:** `435329d`

**Documentation closeout:** this report is committed afterward. Final pushed HEAD, upstream
equality and clean status are recorded by the Git handoff because a commit cannot contain itself.

## 1. Product and UX outcome

The existing `/catalogue/media-review` queue now completes the approved small-batch workflow without
becoming a technical dashboard. Owner selects up to 20 models, previews exact readiness, sees one
CTA counting only first publications and replacements, confirms once, and receives durable
individual results. Already-current and blocked models stay visible but do not inflate the CTA.
Reloading after acceptance restores the same batch from the server; the browser performs no
privileged item loop.

Reviewer sees preview, history and results as neutral read-only evidence. Mobile filters, Dark
enabled-button contrast, technical disclosures and human preview copy close the accepted R2C.1 UX
tails. The additional Catalogue detail defect is fixed through CSS—not translation spaces—with an
`inline-flex` Wishlist button and `0.45rem` icon/label gap. Visual evidence confirms outline neutral
and filled terracotta active hearts in EN/Light 390 and RU/Dark 320.

## 2. Backend orchestration

The new Owner-only POST persists the exact authorization before queueing one fenced
`catalogue_media_batch_publication` BackgroundJob. Its encrypted payload contains only the batch
UUID. The worker rechecks current Owner authority and runs the normal ADR-R2-002 one-item
publication service for each stored member.

Each item has independent preparation, publication and verification transactions. The executor
locks/rebuilds exact readiness twice around storage preflight and publication. It neither creates
approval/selection/suitability nor publishes a draft CatalogueItem. A failed/stale/blocked member
does not roll back completed siblings. Storage interruption keeps only that exact member resumable
while later members continue.

## 3. Database and migration

Additive migration `20261028_0064` creates:

- `catalogue_media_batch_publications` — actor, idempotency/request fingerprint, bounded count,
  aggregate state/counters and timestamps;
- `catalogue_media_batch_publication_items` — exact item/order/fingerprint, execution/result,
  bounded reasons, attempts and links to media/publication/derivative evidence.

Foreign keys are restrictive, important states/counts/fingerprint lengths have PostgreSQL checks,
and Owner+key plus batch item/order are unique. Upgrade/downgrade preserved existing Catalogue item
and item-publication counts. `alembic check` reported no pending model operation and the sole head is
`20261028_0064`.

## 4. Concurrency, idempotency and recovery

- Same Owner + same UUID key + identical ordered payload returns the original batch.
- The same key with a different fingerprint payload returns conflict.
- Every execution rebuilds the exact preview fingerprint under the existing item/publication lock;
  changed selection, suitability, item facts or publication state becomes `stale`/`blocked`.
- Already-current projection records `skipped` and appends no publication event.
- After a new checkpoint, durable `verifying` evidence prevents blind republish.
- A simulated storage interruption after the first checkpoint allowed the next member to publish;
  restart verified the first and left both with exactly one event.
- Worker retry exhaustion can fail only unfinished rows; completed sibling evidence is preserved.

No global queue lock or all-items transaction was introduced.

## 5. Role and security result

Direct API tests establish Owner create/read, Reviewer read-only, Ordinary `403` and unauthenticated
denial for both mutation and result inspection. Reviewer has no publication CTA in the real browser.
The worker receives no Owner token or general administrative credential.

Batch DTOs contain display names, state/result/counters, blocker codes and ordinary publication ID
only. They omit object keys, originals, rights evidence, request hash, job payload and actor/session
secrets. The public Catalogue DTO remains unchanged and was checked for storage/rights leakage.
R1A privacy/consent and personal CollectionItem media boundaries are unchanged.

## 6. Public projection and safe replacement

Terminal `success` is recorded only after the regular set-wise projector names the exact media and
derivative and object storage confirms the expected object size. `skipped` is verified against the
same projection. A stale replacement regression starts with public A, stages B, changes selection
after authorization and proves A remains the sole public gallery entry with no second publication.
Historical cohort fallback and item-first precedence remain under ADR-R2-001/ADR-R2-002.

## 7. Test evidence

| Check                                                | Result                                   |
| ---------------------------------------------------- | ---------------------------------------- |
| Backend Ruff / mypy                                  | `PASS`; 172 source files                 |
| Batch integration + reversible migration             | `PASS` — 4 tests                         |
| Alembic head/check                                   | `PASS` — `20261028_0064`                 |
| Focused Angular service/page/Wishlist                | `PASS` — 33 tests                        |
| Angular lint                                         | `PASS`                                   |
| EN/RU i18n parity                                    | `PASS` — 3,210 / 3,210                   |
| EN/RU low-memory build                               | `PASS`                                   |
| Real PostgreSQL/Garage/API/worker/browser acceptance | `PASS` — 2/2                             |
| Axe serious/critical, focus/Escape, no-overflow      | `PASS`                                   |
| Original-resolution screenshot inspection            | `PASS` — 11 captures                     |
| `git diff --check`                                   | `PASS` before each implementation commit |

The real acceptance created only synthetic published Catalogue records and generated PNG bytes,
used one Owner batch command, reloaded immediately, observed worker completion, checked
success/skipped/blocked outcomes, fetched the real public DTO and derivative, and made direct
Owner/Reviewer/Ordinary/Guest requests. Fixture cleanup removed the synthetic records and Wishlist
row. It is not a mocked frontend claim.

## 8. Visual evidence and SHA-256

Evidence root: `artifacts/renovation-2026/R2C2-20261028-01/`.

| Capture                                          | SHA-256                                                            |
| ------------------------------------------------ | ------------------------------------------------------------------ |
| `01-owner-preview-en-light-1440.png`             | `0818170c965eebc2c9ebb3965cb486edab3c1aa1dc30f35113823b1bac08d362` |
| `02-owner-confirm-en-light-1440.png`             | `853f6f52cde0e3096bb5db2f0c37b93da476cfbf91c780b5f03ac3efe86e5e7c` |
| `03-owner-results-en-light-1440.png`             | `13cc8ac6a83159d0178b3ae9c6e994240bcab10c566c045daa218ac1b92c012c` |
| `04-owner-results-en-dark-768.png`               | `b1cdca349c9fa782eb01b6d8db81c686e0006f931a06c6c42a3bc533450e40a6` |
| `05-owner-results-ru-light-390.png`              | `0c84d4632fde67af4eba0370d579907a1fa0d6bfd50a768592fb6717039f0f38` |
| `06-owner-results-ru-dark-320.png`               | `8179f1f95add9db0a0e27c4da1e5213752225f8601c90f1108a6e8560e62fb8f` |
| `07-wishlist-neutral-en-light-390.png`           | `58d472f803fcdbe82d378670a0992f2833d9fe0938914b876d71a57ac9211f65` |
| `08-wishlist-active-en-light-390.png`            | `c3ffccf5ddf3e4234034af5bd8ff17fa0cdda7f8a5a027c641cd41547dc4675d` |
| `09-wishlist-active-ru-dark-320.png`             | `8f89f3d5dc3f1d31e896c5cb997a00e1a97a5877c04a16b0f93cff81817ec90a` |
| `10-wishlist-neutral-ru-dark-320.png`            | `94708c372334aa0fedd426af2b00c18645f5bbe6f9b2339107d178dbdb0cca46` |
| `11-reviewer-results-read-only-en-light-390.png` | `bb44ae5e3cda7a094f65f0d89622cda795ff50a6ca43f766f4bab2daebdd0bbd` |

Original captures were inspected, not only stitched thumbnails. Owner preview and confirmation have
one clear CTA; desktop/tablet completion is calm; RU 390/320 exposes every mixed result without
horizontal overflow; Reviewer has no publish action. Wishlist screenshots show a visible CSS gap,
neutral outline heart and active filled terracotta heart in both themes/languages.

## 9. Limitations and deferred work

- Batch size is intentionally 1–20 and execution is sequential/independent; this is not bulk
  ingestion or factory infrastructure.
- There is no batch approval, candidate selection, suitability decision, draft-record publication,
  auto-retry with a new fingerprint or AI/factory action.
- Failed/stale/blocked rows return to exact-item review; a new state requires a new preview and
  Owner confirmation.
- Production volume, production object storage and real Catalogue data remain `NOT TESTED`.
- The full accumulated release gate was not run under OPS-01.
- PRD-19 Personal Collection Navigation remains future R3 discovery only.

## 10. Git and stop result

R2C.2 is complete on `codex/renovation-r2c2` with backend/migration commit `da443c2`,
frontend/acceptance commit `435329d` and this documentation closeout afterward. Final full SHA,
upstream equality and clean worktree are reported after the normal push.

`PASS` is justified for the bounded package: durable exact authorization, independent execution,
idempotent recovery, role/privacy boundaries, public verification, real browser/storage/worker
acceptance and inspected responsive evidence all passed. No production/deployment/main merge, real
media mutation, factory, R2D or R3 work occurred. Stop after R2C.2.
