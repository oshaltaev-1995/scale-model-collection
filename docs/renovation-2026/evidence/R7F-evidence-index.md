# R7F evidence index

**Run:** `R7F-20261103-01`

**Exact base:** `47846be91f2d858f397210939e61da591002234e`

**RED:** `03587527748bc842dee2e9d0a01fb71cbe6dcf3d`

**Backend implementation:** `f82ea9ba53dc5be065ee99515e12d36cafe62035`

**Frontend implementation:** `4844f46bd803f2cd7e2567872d674ec83e7b4091`

**Tested application/browser harness:** `2619c10c445aac5ba8a78a4b33c21b9954fc1629`

**Final documentation SHA:** recorded by the external `git-state.txt` and final handoff because a
commit cannot truthfully embed its own SHA.

**Status:** `R7F LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence directory:
  `artifacts/renovation-2026/R7F-20261103-01/`;
- ZIP: `artifacts/renovation-2026/R7F-20261103-01-evidence.zip`;
- external checksum:
  `artifacts/renovation-2026/R7F-20261103-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The external checksum is intentionally not embedded in this tracked file: the final ZIP includes
exact documentation snapshots, so embedding its own checksum would create a circular artifact.

## Contents and source of truth

| Path | Meaning |
| --- | --- |
| `commands.tsv` | sanitized command/exit ledger; credentials and isolated DSN values removed |
| `logs/red-r7f-contract.log` | expected committed RED failure (`9 failed`) |
| `logs/backend-r7b-r7f.log` | final cumulative focused backend result |
| `logs/backend-regressions.log` | manual/public/Quick Publish/campaign regressions |
| `logs/backend-test-inventory.log` | complete collected backend test inventory |
| `logs/backend-ruff.log`, `logs/backend-mypy.log` | static backend gates |
| `logs/alembic-head-current-drift.log` | sole/current head and no-drift proof |
| `logs/frontend-r7f-focus-fix.log`, `logs/frontend-test-full.log` | focused and full Angular runs |
| `logs/frontend-static.log` | lint/i18n/formatting |
| `logs/frontend-build-web.log`, `logs/frontend-build-native.log` | genuine optimized localized builds |
| `logs/playwright-r7f.log`, `logs/playwright-r7f-results.json` | real multi-engine/browser evidence |
| `logs/e2e-post-review-verification.log` | exact moderation/object/effect assertions |
| `logs/cleanup.log` | exact package cleanup and free-port proof |
| `matrices/role-authority-product-effects.md` | tested role and zero-effect matrix |
| `matrices/test-inventory.md` | parsed executed gate totals and caveats |
| `matrices/not-tested.md` | explicit untested/deferred boundary |
| `matrices/real-fixture.json` | sanitized synthetic IDs and exact object-key inventory |
| `matrices/screenshot-manifest.sha256` | six original screenshot hashes |
| `screenshots/*.png` | inspected original RU/EN, Light/Dark, 1440/768/390/320 captures |
| `patches/*.patch` | exact base→application and application→documentation patches |
| `documentation/*.md` | actual final tracked snapshots named in the evidence claim |
| `git-state.txt` | exact lineage, final SHA, remote equality, divergence and worktree state |

Exploratory isolated reseed/setup logs are retained rather than silently discarded. Final gate
authority comes from the files named above, especially the final Playwright JSON and post-review
verification. The fixture credential was removed after the stack stopped; the manifest contains
only synthetic IDs/keys needed to audit cleanup.

## Screenshots

1. `01-reviewer-queue-en-light-1440.png` — settled Reviewer queue;
2. `02-reviewer-recommendation-en-dark-768.png` — exact recommendation detail;
3. `03-reviewer-result-ru-dark-390.png` — saved advisory result and candidate image;
4. `04-owner-approved-ru-light-320.png` — explicit Owner approval, no publish claim;
5. `05-owner-rejected-en-light-390.png` — explicit Owner rejection and preserved history;
6. `06-tampered-fail-closed-ru-dark-320.png` — changed-evidence blocker.

All originals were inspected at their native dimensions. Browser assertions required loaded images
where availability was claimed and no horizontal overflow. No image was generated or edited to
manufacture evidence.

## Packaging correction carried from R7E.1

This package does not merely claim documentation snapshots: after the final documentation commit,
the exact package, report, evidence index, R7 contract, STATUS, ROADMAP, BACKLOG and DECISIONS files
are copied into `documentation/` before the payload manifest and ZIP are built. The extracted ZIP
is then verified. The checksum remains outside the ZIP.

Production is unchanged and `NOT TESTED / NOT DEPLOYED`. R7G has not started.
