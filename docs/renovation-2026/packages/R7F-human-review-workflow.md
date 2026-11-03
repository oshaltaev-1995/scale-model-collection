# R7F — Protected Reviewer recommendation and explicit Owner review

**Date:** 2026-11-03

**Status:** `R7F LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7f`

**Exact accepted R7E.1 base:** `47846be91f2d858f397210939e61da591002234e`

**Predecessor tested application:** `ccfd22aff52ae807f1b9388087706b600ce947f9`

**RED commit:** `03587527748bc842dee2e9d0a01fb71cbe6dcf3d`

**Backend implementation:** `f82ea9ba53dc5be065ee99515e12d36cafe62035`

**Frontend implementation:** `4844f46bd803f2cd7e2567872d674ec83e7b4091`

**Tested application and browser harness:** `2619c10c445aac5ba8a78a4b33c21b9954fc1629`

**Alembic:** unchanged sole/current `20261103_0075`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Entry and bounded result

The Owner authorization records independent `PASS` for R7E + R7E.1 and pins this package to exact
R7E.1 documentation SHA `47846be...`. R7 remains included in the next accumulated release by Owner
decision. R7F adds only the protected human-review boundary between an exact processed R7 candidate
and the existing CatalogueMedia Owner moderation operations.

R7F does not implement R7G–R7I, a provider call, legal resolution, selection, suitability,
publication, a second media pipeline or production work.

## 2. Reconciliation of existing boundaries

The existing `r7_reviewer_recommendations` table already provides immutable recommendation
identity, candidate registration/media linkage, exact review fingerprint, actor/correlation
identity and a linear `supersedes_id` relation. No migration is needed.

The implementation reuses rather than replaces:

- `validate_r7_packet_eligibility()` and the R7C registration/rights/QA fingerprint helpers;
- the ordinary CatalogueMedia processing worker and three existing derivative kinds;
- the existing protected Owner `approve` and `reject` routes;
- the existing exact-item/media protected derivative proxy;
- the existing Catalogue media-review workspace and role guards;
- the historical campaign fence that keeps product-effect campaign review Owner-only.

Manual upload has no R7 registration row, so it continues through its existing review predicate and
does not depend on the new R7 review service or UI.

## 3. Canonical exact review context

`build_r7_review_context()` is the single R7F currentness proof. It accepts only a registered
`r7c-registration-v2` operation and binds:

- exact job, authorized Owner, CatalogueItem and item-facts fingerprint;
- subject identity and sealed generation packet;
- ordered current source/rights rows through shared R7E validation and checksum v2;
- exact render attempt and external result bytes/checksum/type/size;
- complete technical and factual/visual QA v2 evidence;
- exact CatalogueMedia content, review fingerprint, public attribution and all three derivatives;
- registration request/evidence fingerprints and attribution projection.

The versioned `r7-review-context-v1` SHA-256 fingerprint includes those identities and current facts.
Registration v1, changed lineage, superseded evidence, stale item facts, incomplete derivatives,
changed media bytes/review fingerprint or changed public attribution fail closed. Mutation callers
lock the registration and exact graph and recompute the context inside the transaction.

The protected DTO is an allowlist. It contains human model context, safe current statuses, public
credit when required, a protected thumbnail URL and advisory history. It contains no storage keys,
original/signed URLs, provider/model identifiers, credentials, raw source URLs, private evidence
blobs or worker payloads.

## 4. Protected API

R7F adds the following administrative routes under the existing Reviewer/Owner authentication
boundary:

- `GET /api/v1/catalogue/review/r7-candidates` — bounded queue with `pending`, `decided` or `all`,
  deterministic `(created_at DESC, registration_id DESC)` cursor order, default 24 and maximum 50;
- `GET /api/v1/catalogue/review/r7-candidates/{registration_id}` — exact sanitized detail and
  immutable recommendation history;
- `POST /api/v1/catalogue/review/r7-candidates/{registration_id}/recommendations` — Reviewer-only
  advisory append.

The cursor is opaque, versioned, state-bound and limited to 1024 characters. Invalid/mismatched
cursor input returns predictable `422`. Stale/currentness and concurrency conflicts return `409`;
unrelated Owner mutation returns non-disclosing `404`; Guest/ordinary boundaries remain `401/403`.

Recommendation outcomes are exactly:

- `recommend_approve`;
- `recommend_reject`;
- `needs_owner_review`.

The reason is required, whitespace-normalized, limited to 1000 characters and rejects hidden
control data. An identical exact-context retry by the same Reviewer is idempotent. A changed replay
conflicts. New recommendations append and linearly supersede the prior current row under the
registration lock; concurrent Reviewers produce one chain rather than two heads. Current Reviewer
role is re-read at mutation time, so revocation takes effect immediately.

## 5. Advisory recommendation and explicit Owner authority

A recommendation has no product effect. It does not modify CatalogueMedia moderation, selection,
suitability, item publication or public projection. The Owner sees current advice plus immutable
history and uses only the existing explicit approve/reject operations.

For an R7 candidate, those existing operations now atomically re-prove the exact R7 context,
authorized Owner binding, attribution and media integrity before moderation. An unrelated Owner is
denied without target disclosure. Approve changes only moderation state to `approved`; reject
changes only moderation state to `rejected` and preserves all R7/recommendation evidence. Neither
operation selects, marks suitable or publishes.

The recommendation is advisory, not a prerequisite. An exact authorized Owner can decide without a
recommendation after the same locked checks. Absence of advice never creates an automatic decision.

## 6. UI and accessibility

The existing `/catalogue/media-review` workspace gains a fifth `Prepared candidates` view. It
provides:

- Reviewer queue, exact detail, preview fallback, recommendation form and readable history;
- Owner detail/history with the existing explicit approve/reject controls;
- honest loading, empty, changed/stale, conflict, forbidden, validation and unavailable-image
  states;
- RU/EN copy without provider, storage or FSM terminology;
- query-backed view/detail state, Escape return focus and fenced late responses;
- keyboard operation, accessible names/errors, Light/Dark and 1440/768/390/320 reflow.

The final focus regression waits for the detail DOM to settle before focusing its heading and
restores focus to the exact connected candidate button after Escape. The UI never calls an Owner
mutation from the recommendation action.

## 7. Schema and compatibility

No model, schema, migration, dependency or lockfile change is part of R7F. Sole/current Alembic
remains `20261103_0075`, and `alembic check` reports no drift.

Historical `r7c-registration-v1` remains readable history but is non-actionable. Existing manual
upload, public projection, Quick Publish and campaign behavior is covered by focused regressions.
The existing warning remains a release carry-forward: downgrading `0075` with persisted v2
registration rows needs an explicit rollback/data policy before R7G/R8; R7F does not claim a tested
data-bearing rollback.

## 8. Verification summary

| Gate | Result |
| --- | --- |
| committed RED | expected `9 failed`; exit 1 retained |
| cumulative focused R7B–R7F backend | `253 passed, 2 skipped` |
| manual/public/Quick Publish/campaign regressions | `53 passed` |
| complete backend inventory | `2148 tests collected` |
| Ruff / mypy | passed / no issues in `189` source files |
| Alembic | sole/current `0075`; no drift |
| focused Angular | `5/5` |
| full Angular | `785/785` in `103` files |
| lint / i18n / formatting | passed; `3846 EN / 3846 RU` |
| optimized web/native | passed; initial `693.18 kB`, media-review lazy `174.23 kB` |
| real browser | `6 passed`, `10` intentional project-matrix skips |
| Axe | `0` violations in Chromium/Firefox/WebKit; `1` incomplete per engine retained |
| real post-review verification | approve/reject/tamper states correct; `0/0/0` downstream effects for each |
| cleanup | exact isolated containers/volumes/network removed; six ports closed |

The two backend skips are isolated-S3 opt-in tests; R7F's real Garage/ordinary-worker path ran in
the browser stack. The full backend unit/integration inventory was collected and parsed; R7F does
not mislabel that inventory as a complete 2148-test execution. The three Axe incomplete items are
retained as unresolved manual-review classifications, not claimed as violations or passes.

## 9. Evidence and stop

Tracked evidence index:
[R7F evidence index](../evidence/R7F-evidence-index.md).

Ignored original evidence directory:
`artifacts/renovation-2026/R7F-20261103-01/`.

It contains raw RED/GREEN logs, browser JSON, matrices, six inspected original screenshots,
cleanup proof, exact documentation snapshots and a payload SHA-256 manifest. The ZIP and its
external SHA-256 file are created beside that directory after the final documentation checkpoint.

Independent R7F acceptance remains pending. R7G, cumulative R7, accumulated-candidate assembly,
R8, release and deployment have not started.

**R7F LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
