# R7F.1 authority, byte-integrity and history closeout — run report

**Run date:** 2026-11-03

**Verdict:** **R7F.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7f1`

**Exact base:** `b5e2cff381e7555927416deedd8a610b47fc9f16`

**Committed RED:** `ab91f3d1442ab1a38e915f451c28fe238c98f035`

**Real-Garage RED extension:** `9f706e2c4edccf70ac459026520845cf32372505`

**Implementation:** `399507c43817c4b720e22994f56df4f5744b1d80`

**Tested application:** `90e1f9816f8f456f1922f2ba2ee0d66fe48ef12d`

**Final browser harness:** `a9ca7027f144361215ee756bed8b4ca7a56794a4`

**Final documentation SHA:** recorded in the external evidence Git state and final handoff because a
commit cannot truthfully contain its own SHA.

**Alembic:** unchanged sole/current `20261103_0075`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Preflight and independent disposition

The branch was created from the exact R7F documentation checkpoint `b5e2cff...`. The source branch,
upstream and remote matched with divergence `0/0`; the tracked worktree was clean and Alembic had
one current head `20261103_0075`. Published history was not rewritten.

Independent review marked R7F `NEEDS FIX` while retaining its existing protected review workflow,
role separation and zero product effects. R7F.1 records that disposition without editing the
historical R7F package/report. R7 remains included by Owner decision; this package does not infer
cumulative R7 acceptance or authorization for R7G.

## 2. Committed RED evidence

Commit `ab91f3d...` adds behavioral regressions for cached-session authority, actual object
overwrite/delete, terminal history/generic cleanup and hidden Unicode. An exact detached-worktree
run after a fresh `0075` migration produced:

- `10 failed, 15 passed in 12.29s`;
- four Unicode-format/surrogate failures;
- stale cached Reviewer disclosure (`review_not_found` instead of authority denial);
- three stale Owner role/status/deletion mutations that remained allowed;
- actual byte overwrite recommendation returning `200` instead of `409`;
- one forbidden generic cleanup job after R7 rejection.

Commit `9f706e2...` adds the actual Garage matrix. Its isolated real-object RED run failed exactly
because a same-size overwritten original still accepted a recommendation with `200`.

Both raw exit-1 logs are retained. The detached RED worktree and its dedicated PostgreSQL/Garage
volumes were removed after capture.

## 3. Implemented correction

Commit `399507c...` supplies the bounded backend and UI correction:

- one fresh locked authority helper reloads the user row with `populate_existing=True` and checks
  active/non-deleted/current Reviewer or Owner role before target/replay resolution;
- R7 Owner approve/reject also retains exact authorized-Owner binding and non-disclosing unrelated-
  Owner behavior;
- the exact object verifier reads one original and three recorded derivatives, re-proves recorded
  original facts and compares derivative bytes to the existing deterministic media processor;
- recommendation, approve and reject share that fail-closed verifier;
- R7 rejection does not enqueue generic object deletion, and the generic cleanup handler refuses
  R7-owned objects in depth;
- terminal approved/rejected candidates return sanitized immutable decision/history facts with no
  fingerprint or controls;
- reason normalization rejects Unicode `Cc`/`Cf`/`Cs` while preserving normal RU/EN and safe
  whitespace;
- the existing R7 review panel renders the terminal Owner outcome and history without a new admin
  route.

Commit `90e1f98...` removes the transient R7 component-style warning by reusing the existing history
styles. It does not move styles globally or relax the 4/8 kB budgets.

The final browser-only commit `a9ca702...` opens the existing history disclosure and scopes the
assertion to the exact recommendation row. Two exploratory terminal reruns are retained: the first
found two truthful matching text nodes; the second proved the history row existed but was hidden in
its collapsed disclosure. The corrected final rerun passed. No application code changed in that
commit, so `90e1f98...` remains the tested application SHA and `a9ca702...` is the final harness SHA.

## 4. Authority matrix

| Actor/state | Read safe current/history | Recommend | Approve/reject | Result |
| --- | --- | --- | --- | --- |
| Guest | no | no | no | `401` protected boundary |
| Ordinary participant | no | no | no | `403` |
| current active Reviewer | yes | yes, advisory append only | no | recommendation leaves all product effects zero |
| revoked/inactive/deleted cached Reviewer | no mutation/replay disclosure | no | no | fresh locked row denies before lookup |
| exact current active Owner | yes | no Reviewer impersonation | yes, explicit | moderation only; no selection/suitability/publication |
| revoked/inactive/deleted cached Owner | historical read only where separately authorized | no | no | both approve and reject deny before resource resolution |
| unrelated current Owner | no exact mutation disclosure | no | no | non-disclosing `404` retained |
| worker/service | only pre-existing exact operation allowlist | no | no | no participant or Owner credential |

The tests use one request session that loads and commits the user identity, a second session/DB
connection that revokes role or changes status/deletion, and the original session for the attempted
mutation. They also cover exact replay and unknown-resource ordering.

## 5. Exact byte-integrity matrix

The in-memory and real Garage matrices apply both same-length overwrite and deletion to each exact
object:

| Exact object | Same-size overwrite | Delete | Mutations attempted |
| --- | --- | --- | --- |
| original | blocked | blocked | Reviewer recommendation, Owner approve, Owner reject |
| thumbnail | blocked | blocked | same three |
| gallery | blocked | blocked | same three |
| detail | blocked | blocked | same three |

This is 24 fail-closed mutation cases per storage matrix. No list/prefix operation is used. Every
case restores its exact test object before the next case and asserts unchanged recommendation,
moderation audit, selection, suitability, publication and cleanup counts. The real browser adds a
separate actual Garage original overwrite with identical byte length and an unchanged database;
the UI shows the changed-evidence blocker and no controls.

Post-browser inventory used only manifest-recorded keys and recorded role plus hashed object
references in evidence. It found 12/12 objects. Approve and reject each retained one readable JPEG
original and three canonical WebP derivatives. The tampered original retained the recorded byte
length (`789`) but had SHA-256 `5df746...`, differed from sealed SHA-256 `9bd5d4...`, and was not a
decodable image; its three derivatives remained present. This candidate stayed `pending_review`
with zero recommendations and zero product effects.

## 6. Rejection and history after worker drain

The real flow recorded one Reviewer recommendation and one explicit Owner rejection, moved the
parent job to `completed`, and drained the ordinary worker until `run_once()` returned false.
Verification then proved:

- generic cleanup jobs: `0`;
- rejected candidate objects retained: `4`;
- candidate state: `rejected`;
- one immutable recommendation and one Owner decision are readable;
- `actionable=false`, `review_fingerprint=null`, no recommendation/Owner controls;
- selection/suitability/publication counts: `0/0/0`.

Approved history received the same terminal-parent/no-actionability backend coverage. Manual media
rejection retains its existing generic cleanup behavior.

## 7. Automated gates

### Backend and schema

| Gate | Result |
| --- | --- |
| focused R7F.1 | `33 passed in 21.52s` |
| cumulative R7B–R7F.1 | `275 passed in 165.79s` |
| manual/public/Quick Publish/campaign regression | `53 passed in 52.83s` |
| full `tests/unit tests/integration` | `2166 passed, 2 skipped, 2 warnings in 1109.11s` |
| Ruff | all checks passed |
| mypy | no issues in 189 source files |
| Alembic | fresh upgrade; sole/current `20261103_0075`; no upgrade operations detected |

The complete backend suite was executed, not merely collected. Both skips are explicit
Mailpit-enabled tests; real S3/Garage tests ran. The two inherited warnings are the FastAPI 422
deprecation in existing Catalogue tests.

### Frontend and optimized builds

| Gate | Result |
| --- | --- |
| focused R7 panel | `1` file, `6/6` |
| full Angular | `103` files, `786/786` |
| lint | passed |
| RU/EN | `3849/3849` |
| changed-file Prettier | passed, including final E2E harness |
| optimized localized web | passed; initial `693.18 kB`; media-review lazy `175.00 kB` |
| optimized localized native | passed; same application sizes |

Existing initial/component budget warnings remain visible in both logs. No limit or optimization
was disabled. `r7-review-panel.scss` produces no final component warning.

### Real browser and Axe

The final isolated stack used fresh PostgreSQL, Garage, FastAPI, the ordinary worker and the actual
optimized localized Angular application. No API/browser response was mocked.

- phase 1: `6 passed`, `14` intentional project-matrix skips;
- terminal phase after drain: `1 passed`, `3` intentional engine/project skips;
- Chromium, Firefox and WebKit each exercised protected queue, keyboard navigation/focus, image
  delivery, responsive layout and Axe;
- stateful Chromium exercised Guest/ordinary/Reviewer denials, Reviewer recommendation, explicit
  Owner approve/reject, actual-object blocker and post-drain terminal history.

Axe-core 4.13.0 recorded 0 violations and one serious-impact `color-contrast` incomplete rule with
29 targets in each engine. The complete rule ID, impact, target, HTML/failure summary and engine are
in the JSON. Manual token analysis classified it as a tool limitation for the tested gradient:
minimum calculated text contrast is 4.59:1 at the brightest permitted background point; other
tested shell text is at least 5.38:1. The non-text arrow node is `aria-hidden` decoration and the
link retains its accessible text. This classification does not generalize to untested production,
OS contrast settings or assistive-technology hardware.

Seven originals were inspected at native dimensions. The 320px tamper capture visibly contains the
changed-evidence blocker; the 390px terminal capture visibly contains expanded Reviewer and Owner
history after drain. Browser assertions found no horizontal overflow.

## 8. Cleanup

Only Compose project `oma-r7f1` was removed. Its five containers, three named volumes and network
were deleted. Ports `55439`, `13908`, `18108`, `11028`, `18028` and `14308` were all confirmed
free. The RED-evidence and schema-check projects were independently removed with their named
volumes/networks. No broad bucket delete, unrelated Docker resource or user data was touched.

Fixture verification before teardown proved all exact synthetic outcomes and object counts; volume
removal then removed the isolated database and object store as the package-owned cleanup boundary.

## 9. Evidence package and limitations

Evidence root:
`artifacts/renovation-2026/R7F1-20261103-01/`.

The package contains raw RED/GREEN/full-suite/build/browser logs, Playwright JSON, full Axe JSON,
sanitized matrices, exact-object hashes, seven original PNGs and their hashes, cleanup proof,
patches, Git state and final documentation snapshots. `manifest.sha256` hashes the payload without
hashing itself. The ZIP checksum is stored beside, not inside, the ZIP.

Explicitly not tested: production; deployment/release/merge; live provider/model/research; qualified
legal resolution; data-bearing `0075` downgrade; physical/native devices; assistive-technology
hardware; R7G–R7I; cumulative R7; accumulated candidate and R8.

Rejected R7 objects remain in private quarantine pending a separately authorized R7G durable
cleanup/rollback contract. This residual blocks no manual CatalogueMedia operation but is not
described as cleanup-complete.

Independent acceptance remains pending.

**R7F.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7F.1.
