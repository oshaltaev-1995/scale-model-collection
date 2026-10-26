# Package R0 — Discovery and Roadmap Bootstrap

**Run:** `R0-20261026-01`

**State:** complete

**Programme verdict:** `PARTIAL`

**Code/schema/deploy changes:** none

## Objective

Establish a trustworthy renovation baseline without reimplementing known features, changing domain
behaviour, mutating production, or advancing automatically to R1.

## Included

- canonical repository, branch, remotes, SHA, worktree, and migration-head inventory;
- authority and contract review under the repository rules;
- code/rights/route inventory for Catalogue, media, contributions, item lifecycle, acquisition,
  packaging, import/export, profiles/consent, follow/DM/block/report, Community/Saved,
  notifications, native, UI/i18n, and release/backup gates;
- review of the four exact owner-supplied archives, including Social QA PDFs/screenshots;
- normalized Audit 1–9 and owner-observation backlog;
- `COMPLETE / PARTIAL / MISSING / CONFLICT` reconciliation;
- ADR candidates, dependency map, evidence policy, and R0–R8 package roadmap;
- bounded read-only runtime observations and focused non-mutating tests;
- one proposed first implementation package.

## Excluded

- backend, frontend, schema, infrastructure, or production change;
- QA/real-data cleanup, destructive SQL, feature-flag or registration-policy changes;
- media generation/upload/publication or retired-pipeline activation;
- deployment, migration, or a full release gate;
- automatic start of R1.

## Method

1. Confirmed the canonical working copy rather than the stale detached clone.
2. Read repository rules and authority documents before interpreting the renovation brief.
3. Indexed exact archive hashes; reviewed text and rendered PDF/image evidence locally.
4. Cross-checked claims against current routes, guards, services, models, migrations, and tests.
5. Performed only bounded read-only web observations and focused local test commands.
6. Preserved uncertainty: owner observations are not blanket PASS; code hypotheses are not runtime
   root causes without reproduction.
7. Wrote only this additive documentation set and the ignored-artifact rule.

## Acceptance result

| Required result | Result | Evidence |
|---|---|---|
| Code/rights/migration inventory | `PASS` | [Baseline](../BASELINE.md), migration head `20261023_0061`. |
| Audit/owner/social normalized backlog | `PASS` | [Backlog](../BACKLOG.md); `AUD9-013` intentionally not invented. |
| R0–R8 roadmap and dependencies | `PASS` | [Roadmap](../ROADMAP.md). |
| Soft-delete and social opt-in ADR candidates | `PASS` | [Decisions](../DECISIONS.md). |
| Detailed factual run report | `PASS` | [Run report](../reports/2026-10-26-R0-discovery.md). |
| Evidence/naming/privacy plan | `PASS` | [Evidence policy](../evidence/README.md). |
| One first R1 proposal, no implementation | `PASS` | R1A in [Status](../STATUS.md). |
| Full programme/release acceptance | `NOT APPLICABLE` | R0 is discovery; open defects and `NOT TESTED` items remain. |

## Reconciliation summary

### Complete core

Catalogue public API and owner/reviewer core; private item/media core; acquisition/packaging;
import/export/portable restore; follow/DM/block/report and Community foundations; lifecycle/history;
native foundation; release and backup records.

### Partial

Guest browser detail, unified Catalogue administration, Catalogue destinations/fallbacks, consent
predicate correction/re-acceptance, Community notification deep links, native/current-device
verification, and shared UI polish.

### Missing targets

Opt-in collector directory/search/followers UX, aggregate Saved UI, scroll restoration, simplified
analytics presentation, web-first Apps presentation, and several responsive/accessibility targets.

### Conflicts

Ordinary Catalogue contributions versus PRD-01; direct mistaken-owned-item deletion versus the
archive-first invariant; any public personal photo exposure versus current private-media contracts.

## Rollback

R0 changes documentation and an ignored-artifact rule only. A normal Git revert of the R0 docs
commit removes the programme control plane. It does not affect application state or production.

## Next gate

Stop after publishing the R0 report. Begin only the narrow R1A consent-predicate security fix after
owner approval; do not bundle guest Catalogue, role policy, social UX, or later product decisions.
