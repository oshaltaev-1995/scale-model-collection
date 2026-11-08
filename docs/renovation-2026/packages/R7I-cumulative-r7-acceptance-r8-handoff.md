# R7I — cumulative R7 acceptance and R8 handoff

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7i`

**Exact accepted base / frozen R7 checkpoint:**
`f6427647fd2ba5d1819e0942fedbdba1319895c6`

**R7H.5 tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Sole/current Alembic head:** `20261108_0077`

**Status:** `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`

## 1. Authority and boundary

The Owner records R7H.5 and corrected cumulative R7H as independently accepted at exact checkpoint
`f642764...`. Historical `NEEDS FIX` reports remain unchanged. Whole-R7 independent acceptance has
not been awarded.

R7I is a documentation/evidence acceptance package. It changes no backend, frontend, schema,
dependency, infrastructure or runtime behavior; creates no release candidate; and starts neither
R8 nor deployment work. OPS-01 remains active.

## 2. Acceptance method

The package reconciles every mandatory section 12 capability and every section 14 criterion in one
[cumulative matrix](../design/R7I-cumulative-acceptance-matrix.md). Each row identifies behavior,
code/schema/API, source tested SHA, concrete test or artifact, final-checkpoint applicability and
limitations.

Applicability is based on path-level diffs and migration/dependency hashes, not ancestry alone. The
fresh P1–P8 pilot source has no later domain/frontend/schema/dependency change. R7H.3 and R7H.5
changes are limited to acceptance harness and operational restore isolation. The frozen checkpoint
adds only R7H.5 documentation after tested source `eaee99d...`.

## 3. Result

All eleven mandatory section 12 rows are implemented and evidenced at the frozen checkpoint:

- provider-neutral durable state and sole schema head;
- narrow service/worker authority and no Owner-equivalent product effect;
- normal CatalogueMedia registration without automatic approval/publication;
- explicit external/interactive handoff without a backend generator;
- versioned rights/provenance/checksum/QA chain;
- Reviewer recommendation separated from Owner decisions and publication;
- read-only dry-run, bounded manifests/attempts and durable cancellation;
- idempotency, restart, orphan reconciliation and exact cleanup;
- eight-subject isolated pilot covering the required lifecycle cases;
- direct role/privacy, real PostgreSQL/Garage/worker and no-network adapter evidence; and
- unchanged public projection with chronological A-before-B continuity.

The final section 14 requirement—explicit independent cumulative R7 acceptance—is deliberately the
next external gate. This package does not self-award it.

## 4. Evidence truth

P1–P8 passed `8/8` at `95886331...`. P5 proves cancellation, while resume is proven separately by
the R7G recovery tests. P6 proves the real interactive-file contract using a deterministic local
raster under the synthetic harness; it is not a live generator/provider call and not a human-run
CLI session.

R7H.3 supplies the later full backend `2337 passed / 2 expected mail opt-in skips`, real
A-before-B chronology, complete Guest/Ordinary public DTO comparison, protected role denials and
browser `7 passed / 17 expected project skips`. R7H.5 supplies the final local restore/isolation
checks and exact cleanup. Frontend source is unchanged from the accepted R7G.3/R7G.4 evidence:
Angular `786/786`, RU/EN `3849/3849`, lint/Prettier and optimized web/native builds remain
applicable. A native build is not device evidence.

The R7I archive verification ledger checks all cited ZIPs and their internal payload manifests.
The R7H rerun ZIP has no historical external sidecar; R7I computes its external hash locally while
still verifying all 26 internal manifest entries. This is retained as a provenance limitation.

## 5. Migration and operational handoff

The exact chain is `0071 -> 0072 -> 0073 -> 0074 -> 0075 -> 0076 -> 0077`, with one current head.
R7H.3/H.5 prove current restore, historical `0076 -> 0077`, strict metadata/current checks and R7
constraints on restored data. Data-bearing `0076` and nonvisual `0077` downgrade paths fail closed;
operational rollback must preserve durable evidence and use an explicitly compatible forward or
application rollback. Production migration is not authorized.

The R8 handoff includes operation/role/source mappings, pilot/cleanup evidence, dependency/SBOM
delta, manual fallback, restart/restore/rollback truth and residual limits. No secret values are
copied; future configuration must use the existing controlled secret locations.

## 6. Stop

Independent R7 acceptance is pending. Accumulated-candidate assembly, R8, production migration,
release and deployment remain unauthorized. Production is unchanged — `NOT TESTED / NOT
DEPLOYED`.
