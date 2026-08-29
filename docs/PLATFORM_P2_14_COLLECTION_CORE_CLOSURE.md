# Platform P2.14 — Collection Core Closure

## Closure status and boundary

**Platform Phase 2 — Collection Core: CLOSED.**

P2.14 completed the release-gate regression, security, migration, scale, and documentation
reconciliation from baseline commit `0d4538406c97eb7057e067ce266c72b304d549e8`. The closure package
changes only Playwright fixtures/scenario control and living documentation. It changes no backend
source, Angular production source, API contract, domain behavior, database schema, or migration.

## Acceptance and security result

The final audit found no security, authorization, privacy-separation, data-loss, migration,
portability, or P3-readiness blocker. Authenticated Collection Core operations remain server-side
owner scoped, including Collections, Items and history, Tags, Wishlist, media, imports, exports, and
Analytics. Cross-owner identifiers remain non-disclosing, CSRF and opaque session behavior remain
authoritative, and explicit session-expiry tests continue to prove that a private API 401 clears the
authenticated shell and returns to the localized auth entry.

The three failing browser scenarios were test-harness defects:

- authenticated Item and Home fixtures omitted current private API dependencies, allowing an
  unrelated request to reach the isolated backend and correctly return 401;
- the Home search scenario tested route construction but unnecessarily initialized ItemPage;
- export-history failure/retry used request ordinals instead of named, controlled response phases.

The repaired fixtures provide only the bounded private responses required by each scenario. No
catch-all success route, interceptor bypass, retry increase, sleep, skipped test, or production-code
change was introduced.

## Data, migrations, media, and portability

PostgreSQL remains authoritative at the single Alembic head `20260829_0012`. `alembic current` and
`alembic heads` agree, and `alembic check` reports no new upgrade operations. P2.14 creates no
migration and does not transform imported real collection data.

The regression gate preserves the shared atomic XLSX/CSV import pipeline, explicit Tag import,
private provider-neutral media with retained originals, readable XLSX export, and portable export
`1.2`. Canonical `data.json`, convenience `collection.xlsx`, manifest integrity metadata, original
ready photos, Tags, and ItemTag assignments retain their documented boundaries. Portable restore
remains unimplemented rather than being implied by export completeness.

## Scale and automated verification

The P2.14 audit's representative personal-collection checks passed at 100 and 5,000 Items with
bounded query/result behavior and no evidence justifying new search infrastructure or indexes.
Final closure verification passed:

- backend: 185 passed, with one intentional opt-in Mailpit test skipped; Ruff format/lint and strict
  MyPy clean;
- frontend: 132 unit/component tests across 18 files; Prettier, Angular lint, application and spec
  TypeScript, and localized production build clean;
- browser: 62 of 62 Playwright cases green in the isolated automation environment;
- accessibility: all six bounded axe surfaces retained zero serious or critical findings, alongside
  the existing keyboard, reduced-motion, narrow-phone, and 200%-text-equivalent checks;
- localization: synchronized catalogues with 999 EN messages and 999 RU translations;
- repository/migration: `git diff --check` clean, one Alembic head, no schema drift, and no generated
  artifacts selected for commit.

The axe smoke is a bounded regression gate, not a WCAG certification. The scale checks are practical
Collection Core sanity evidence, not a claim about global Catalogue scale.

## Documented deferrals

The following remain intentional later-scope work rather than Phase 2 failures:

- portable restore and CSV export;
- bulk Tag operations and Tag colors, hierarchy, aliases, or merge;
- media captions and persisted media checksum/deduplication;
- Packaging filtering/analytics, Acquisition-period filtering, and cross-currency numeric valuation
  sorting;
- public visibility, Catalogue, profiles, social, marketplace, billing, and AI;
- production infrastructure, provider selection, rate-limit hardening, backup retention/off-host
  storage, and restore drills owned by Platform Phase 7.

## P3 readiness

CollectionItem remains the stable private physical-item and ownership-history aggregate, distinct
from a future Catalogue item and marketplace Listing. Catalogue linkage can remain optional, and
private acquisition, valuation, seller/source, notes, events, Tags, and media continue to have
separable owner-only boundaries. The next package is P3.1 — Catalogue domain specification; no P3
implementation or design is included in this closure.
