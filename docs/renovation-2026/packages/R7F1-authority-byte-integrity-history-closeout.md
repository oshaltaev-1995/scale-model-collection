# R7F.1 — Authority, byte-integrity and history closeout

**Date:** 2026-11-03

**Status:** `R7F.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7f1`

**Exact R7F base:** `b5e2cff381e7555927416deedd8a610b47fc9f16`

**R7F tested application inherited at entry:** `2619c10c445aac5ba8a78a4b33c21b9954fc1629`

**Committed RED:** `ab91f3d1442ab1a38e915f451c28fe238c98f035`

**Real-Garage RED extension:** `9f706e2c4edccf70ac459026520845cf32372505`

**Implementation:** `399507c43817c4b720e22994f56df4f5744b1d80`

**Tested application:** `90e1f9816f8f456f1922f2ba2ee0d66fe48ef12d`

**Final browser harness:** `a9ca7027f144361215ee756bed8b4ca7a56794a4`

**Alembic:** unchanged sole/current `20261103_0075`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Entry disposition and bounded result

Independent review retained the useful R7F workflow but marked R7F `NEEDS FIX`. This package closes
only four demonstrated boundaries: mutation-time role freshness, exact stored-byte integrity,
R7-specific rejection/history retention, and hidden-Unicode input handling. It also repairs the
browser/Axe evidence quality required by that review.

The historical R7F report remains unchanged. Its three overclaims are corrected here explicitly:

1. R7F checked recorded database checksums and rows but did not read and verify actual Garage
   objects before recommendation or Owner moderation.
2. R7F's role-revocation evidence used a fresh session and did not reproduce a request session that
   retained an already-loaded ORM `User` identity.
3. R7F's rejected-candidate screenshot/evidence was captured before the ordinary cleanup worker
   drained its queue and therefore did not prove post-drain historical readability.

R7F.1 does not implement R7G, a durable cleanup event, a provider call, legal resolution,
selection, suitability, publication, pilot, production work or release assembly.

## 2. Finding → correction → regression map

| Independent finding | Correction | Regression evidence |
| --- | --- | --- |
| Cached Reviewer/Owner ORM identity survived a second-session role/status change | one locked `populate_existing=True` mutation-authority read validates active, non-deleted, current role before replay or target lookup | same-request/two-session Reviewer and Owner tests, including inactive/deleted cases and approve/reject handlers |
| Recorded rows could remain unchanged while exact Garage bytes were overwritten or removed | actionable mutations read only the exact recorded original/derivative keys and re-prove bytes, SHA-256, size, decoded type/dimensions and deterministic processor output | in-memory and real-Garage original/thumbnail/gallery/detail overwrite/delete matrices |
| R7 rejection enqueued generic media deletion and terminal parent state made history unreadable | R7 rejection never schedules generic deletion; the generic handler also refuses R7 objects; terminal safe history is separated from current actionability | reject → parent `completed` → ordinary worker drain → protected historical read, plus approved terminal history |
| bidi/zero-width/surrogate input survived normalization | normalized recommendation reasons reject Unicode `Cc`, `Cf` and `Cs`, then enforce 1–1000 characters | U+202E, U+2066, U+200B, surrogate negatives; safe RU/EN and whitespace positives |

## 3. Fresh mutation-time authority

Reviewer recommendation and R7 Owner approve/reject now start with the same authority protocol
inside the mutation transaction:

1. lock the exact authenticated `users` row;
2. force a database refresh with `populate_existing=True` rather than trusting `auth.user` or the
   session identity map;
3. require `status=active`, `deleted_at IS NULL` and the current required role;
4. only then inspect replay state or resolve the candidate/media graph.

Reviewer needs current `is_catalogue_reviewer`. Owner needs current `is_owner_admin` and still must
match the exact `authorized_owner_user_id`. An unrelated Owner continues to receive a
non-disclosing `404`; revoked/inactive/deleted authority is denied before resource or replay
disclosure. No service or worker receives an Owner credential or a new operation family.

## 4. Exact object integrity protocol

Actionable recommendation, approval and rejection now verify the actual private object store, not
only database metadata. The verifier:

- reads the exact recorded original, thumbnail, gallery and detail keys without bucket or prefix
  listing;
- checks original SHA-256, byte length, decoded media type and dimensions against the sealed R7
  result and `CatalogueMedia` facts;
- runs the existing deterministic `process_image()` pipeline over the verified original and
  compares every derivative's actual bytes and metadata with its canonical output;
- converts missing, overwritten, swapped, malformed or storage-unavailable evidence to the same
  sanitized stale/conflict boundary without returning keys or object details.

All verification occurs inside the bounded mutation protocol before the product-effect write. The
tests prove that a same-byte-length overwrite is rejected, so size checking is not the authority.
Each failed matrix case leaves recommendation, moderation audit and selection/suitability/
publication effects unchanged.

## 5. Rejection, quarantine and immutable history

R7 rejection no longer creates `delete_catalogue_media_objects`. Defense in depth in the generic
handler refuses to delete objects belonging to any R7 registration. The existing manual/non-R7
rejection behavior is unchanged.

Until separately authorized R7G supplies durable `R7CleanupEvent`/rollback evidence, rejected R7
objects remain in closed private quarantine. This is an explicit bounded residual, not an orphan
cleanup claim.

The read model now separates:

- **current actionable context**, which still requires running/current lineage, exact rights/QA,
  exact object bytes and a review fingerprint; and
- **sanitized immutable history**, which returns recorded recommendation and Owner-decision facts
  for approved/rejected candidates even after the parent job is terminal and never returns an
  actionable fingerprint or mutation controls.

Historical DTOs remain allowlisted and protected. They do not expose originals, storage keys,
provider/source details, rights evidence or worker payloads.

## 6. UI and evidence behavior

The existing R7 panel now renders a calm terminal Owner-decision section and optional preserved
recommendation history. Decided candidates expose no Reviewer/Owner mutation panel. A real actual-
object mismatch displays the changed-evidence blocker and no action controls.

Seven original viewport PNGs cover RU/EN, Light/Dark and 1440/768/390/320. The final terminal
capture is taken only after the parent job is `completed`, the ordinary worker has returned an
empty queue, zero generic cleanup jobs are recorded, and all four rejected-candidate objects remain.

Axe-core 4.13.0 produced zero violations and one `color-contrast` incomplete rule in each engine,
with all 29 targets/nodes retained. Manual classification is recorded rather than treating
`incomplete` as an automatic pass: the sidebar gradient prevents Axe from determining a flat
background; token calculation against the worst permitted 6% white gradient point gives a minimum
4.59:1 for the smallest label and at least 5.38:1 for the remaining tested shell text. The final
arrow target is `aria-hidden` decoration beside an accessible text label. No confirmed defect was
found in this incomplete set.

## 7. Verification summary

| Gate | Result |
| --- | --- |
| committed RED at `ab91f3d` | `10 failed, 15 passed`; exit 1 retained |
| real-Garage RED at `9f706e2` | `1 failed`; recommendation incorrectly returned 200 |
| focused R7F.1 | `33 passed in 21.52s` |
| cumulative R7B–R7F.1 | `275 passed in 165.79s` |
| manual/public/Quick Publish/campaign | `53 passed in 52.83s` |
| full backend unit + integration | `2166 passed, 2 skipped, 2 warnings in 1109.11s` |
| Ruff / mypy | passed / no issues in 189 source files |
| Alembic | fresh upgrade, sole/current `0075`, no drift |
| focused Angular | `6/6` |
| full Angular | `786/786` in 103 files |
| lint / i18n / formatting | passed; `3849 EN / 3849 RU` |
| optimized web/native | passed; initial `693.18 kB`, media-review lazy `175.00 kB` |
| real browser | phase 1 `6 passed`; terminal phase `1 passed`; Chromium/Firefox/WebKit covered |
| Axe | 0 violations; one fully retained and manually classified incomplete rule per engine |
| cleanup | package containers/volumes/network = 0; ports 55439/13908/18108/11028/18028/14308 free |

The two full-backend skips are explicit Mailpit opt-ins; S3 was enabled and the real Garage matrix
executed. The two warnings are inherited FastAPI `HTTP_422_UNPROCESSABLE_ENTITY` deprecations.
Build warnings remain inherited and visible; no budget or optimization was relaxed, and the R7
panel itself has no new component-budget warning.

## 8. Compatibility and residuals

- Manual upload, public projection, Quick Publish and campaign boundaries retain their existing
  behavior and dedicated regressions.
- Reviewer remains recommendation-only; Owner approval/rejection still creates no selection,
  suitability or publication.
- Historical `r7c-registration-v1` remains non-actionable.
- Rejected R7 bytes are intentionally retained privately pending R7G's separately reviewed durable
  cleanup/rollback contract.
- Production state, provider behavior, qualified legal resolution, a data-bearing `0075`
  downgrade, native devices and assistive-technology hardware are not tested.

Tracked evidence index:
[R7F.1 evidence index](../evidence/R7F1-evidence-index.md).

Ignored evidence root:
`artifacts/renovation-2026/R7F1-20261103-01/`.

Independent acceptance remains pending. R7G has not started.

**R7F.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
