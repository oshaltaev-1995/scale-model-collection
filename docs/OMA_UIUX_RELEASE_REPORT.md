# OMA VERSTAS UI/UX Correction Release Report

**Status:** local candidate validation passed; Selectel gate pending  
**Baseline production release:** `134c164093125989300d0ae201c650c7c75602b7`  
**Schema:** `20261023_0061` (no schema change in this package)

This record is completed only from immutable gate, backup and deployment evidence. A local test
result must not be substituted for production release evidence.

## Candidate and gate

| Field | Evidence |
|---|---|
| Release SHA | Pending final commit |
| Changed production components | backend, edge |
| Local backend | `1726 passed, 4 skipped`; Ruff/format PASS |
| Local frontend | `88` files / `455` tests; lint/format PASS; i18n `2848 / 2848` |
| Local browser | targeted correction/accessibility suite `23 passed` |
| Selectel gate | NOT RUN for final SHA |
| Critical / High | Pending image scan |

The first immutable candidate `a2fb5d8400ba255a07ccdb8b2ff96063b4aed6e4` was correctly
rejected by the gate: the new public-profile consent guard added one database round trip to the
bounded public Exchange projection (`6` statements versus the enforced maximum of `5`). No
frontend, Playwright, image build, backup or deployment step ran for that failed candidate. The
consent predicate is now composed into the existing identity query; all evidence for the failed
SHA remains non-reusable.

The replacement candidate `ae408e67ae32f5ed4a034672d778bc361f136c5d` passed backend format,
lint, types, Alembic and the full backend suite (`1733 passed, 4 skipped`), dependency audit,
frontend format/lint, the frontend unit suite (`455 passed`) and the production build. Its gate
then correctly stopped at Playwright (`168 passed, 1 skipped, 7 failed`). One failure exposed an
incorrect root redirect for a remembered authenticated session. The remaining failures were stale
browser actions and assertions that addressed the now-hidden desktop theme selector instead of the
accepted mobile navigation drawer. No image publication, backup or production deployment ran for
this failed SHA. The root contract was restored and the seven affected browser scenarios now pass
locally against a fresh production build; the failed SHA evidence remains non-reusable.

## Backup, deployment and rollback

| Field | Evidence |
|---|---|
| Fresh independent backup | Pending |
| Restic snapshot / manifest verification | Pending |
| Production deployment | NOT STARTED |
| Backend digest | Pending |
| Edge digest | Pending |
| Rollback target | `134c164093125989300d0ae201c650c7c75602b7` and its recorded immutable images |

No destructive schema downgrade is planned. Since this correction has no migration, image rollback
remains schema-compatible subject to the normal P7.18 verification.

## Required production integrity

| Invariant | Before | After |
|---|---:|---:|
| CatalogueItem | Pending read-only preflight | Pending |
| DeAgostini | Pending | Pending |
| Saratov published | Pending | Pending |
| Owner physical items | Pending | Pending |
| Catalogue links / unlinked / unique linked | Pending | Pending |
| Acquisition / packaging RUB | Pending | Pending |
| Relationship fingerprint | Pending | Pending |

Expected values are `1198`, `641`, `52`, `158`, `110 / 48 / 36`, `743800 / 429900`
and `7749117c6b87904b377ab4c23c9fcbce`. A mismatch is investigated and never auto-corrected.

## Post-deployment acceptance

Pending: health/live/readiness, worker and monitoring, no unexpected 5xx, guest Catalogue RU/EN,
profile consent fail-closed, registration/mobile navigation, existing conversation lookup,
Analytics/Collections/footer, social-card raw HTML/image/robots, Closed Alpha/feature flags and data
fingerprint comparison.

External messenger preview caches and physical iPhone acceptance are reported separately and are
not prerequisites invented after the immutable gate.
