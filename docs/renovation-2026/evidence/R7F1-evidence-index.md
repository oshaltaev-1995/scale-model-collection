# R7F.1 evidence index

**Run:** `R7F1-20261103-01`

**Exact base:** `b5e2cff381e7555927416deedd8a610b47fc9f16`

**Committed RED:** `ab91f3d1442ab1a38e915f451c28fe238c98f035`

**Real-Garage RED extension:** `9f706e2c4edccf70ac459026520845cf32372505`

**Implementation:** `399507c43817c4b720e22994f56df4f5744b1d80`

**Tested application:** `90e1f9816f8f456f1922f2ba2ee0d66fe48ef12d`

**Final browser harness:** `a9ca7027f144361215ee756bed8b4ca7a56794a4`

**Final documentation SHA:** recorded by the external `git-state.txt` and final handoff because a
commit cannot truthfully embed its own SHA.

**Status:** `R7F.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7F1-20261103-01/`;
- ZIP: `artifacts/renovation-2026/R7F1-20261103-01-evidence.zip`;
- external checksum:
  `artifacts/renovation-2026/R7F1-20261103-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The external checksum is intentionally not embedded in this tracked document: the ZIP contains
final documentation snapshots, so embedding its checksum would create a circular artifact.

## Evidence inventory

| Path | Meaning |
| --- | --- |
| `commands.tsv` | sanitized command, exit and gate ledger |
| `logs/red-ab91f3d-focused.log` | exact committed RED: `10 failed, 15 passed` |
| `logs/red-9f706e2-real-garage.log` | real Garage same-size overwrite RED |
| `logs/backend-focused-r7f1.log` | final focused `33 passed` |
| `logs/backend-r7b-r7f1.log` | cumulative `275 passed` |
| `logs/backend-regressions.log` | manual/public/Quick Publish/campaign `53 passed` |
| `logs/backend-full.log` | complete unit/integration execution: `2166 passed, 2 skipped` |
| `logs/backend-ruff.log`, `logs/backend-mypy.log` | static backend gates |
| `logs/alembic-head-current-drift.log` | fresh upgrade, sole/current head and no-drift |
| `logs/frontend-r7f-focused.log`, `logs/frontend-test-full.log` | focused and full Angular gates |
| `logs/frontend-lint.log`, `logs/frontend-i18n.log`, `logs/frontend-format.log` | frontend static/i18n gates |
| `logs/frontend-build-web.log`, `logs/frontend-build-native.log` | optimized localized builds |
| `logs/playwright-r7f*.log`, `logs/playwright-r7f*-results.json` | real browser phases and final JSON |
| `logs/e2e-terminalize-worker-drain.log` | terminal parent and ordinary worker-drain result |
| `logs/e2e-fixture-verify.log` | exact states, recommendations, object counts and zero effects |
| `logs/e2e-object-inventory-after-actions.json` | role-labelled, key-hashed 12-object inventory |
| `logs/e2e-cleanup-*.log` | isolated teardown and free-port proof |
| `axe/*.json` | full Axe engine/rule/impact/target/node results |
| `matrices/authority-matrix.md` | mutation-time authority evidence |
| `matrices/garage-byte-integrity.md` | original/derivative overwrite/delete evidence |
| `matrices/axe-manual-classification.md` | honest incomplete-rule classification |
| `matrices/gate-summary.md` | exact executed/inherited gate summary |
| `matrices/not-tested.md` | explicit stop and untested boundaries |
| `matrices/screenshot-manifest.sha256` | seven original PNG hashes |
| `screenshots/*.png` | inspected native viewport evidence |
| `patches/*.patch` | exact base→application, application→harness/docs and base→final diffs |
| `documentation/*.md` | exact final tracked snapshots named in the evidence claim |
| `git-state.txt` | lineage, final SHA, remote equality, divergence and worktree state |

The raw fixture manifest contains isolated login material and exact storage keys and is excluded
from the sanitized ZIP. The evidence inventory replaces it with role-labelled IDs/hashes and the
verified counts needed to audit outcomes and cleanup.

## Screenshot set

1. `01-reviewer-queue-en-light-1440.png` — settled protected queue;
2. `02-reviewer-recommendation-en-dark-768.png` — saved advisory recommendation/history;
3. `03-reviewer-result-ru-dark-390.png` — Russian mobile advisory result;
4. `04-owner-approved-ru-light-320.png` — explicit approval without select/publish claim;
5. `05-owner-rejected-en-light-390.png` — explicit rejection and preserved-history message;
6. `06-tampered-fail-closed-ru-dark-320.png` — visible actual-object changed-evidence blocker;
7. `07-rejected-terminal-history-en-dark-390.png` — expanded history after parent terminal state
   and ordinary worker drain.

All originals were inspected at native dimensions. Browser assertions checked no horizontal
overflow; images were not edited or generated to manufacture evidence.

Production is unchanged and `NOT TESTED / NOT DEPLOYED`. R7G has not started.
