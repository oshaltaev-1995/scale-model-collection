# R2D.2B.1 — Logo Recovery Fixes & Simple Owner UX

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded local corrective package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch:** `codex/renovation-r2d2b1`

**Starting checkpoint:** `18907f525751f4f50f0ad3c9d4ea69bf14cd4263`

**Backend correctness commit:** `bcfb10cc29d8ee859357b514c65fcb2d65e94c33`

**Owner UX/recovery/E2E commit:** `65e1af845dc1bd5a2d59a1df2a5fe60d615589c3`

## Classification

R2D.2B remains the implementation base, but its original repository-local `PASS` is historical.
Independent review subsequently classified it `NEEDS FIX` because fresh-session recovery could
dereference expired ORM state, target pagination used incompatible sort/cursor keys, frontend
requests could mix targets during races, and the recovery/visual flow was not sufficient. This B.1
package reproduces and corrects those findings; it does not relabel missing B coverage as previously
passed.

No schema was added. Existing Alembic head `20261028_0065`, the operation table, six rights bases,
Owner-only governance, append-only history, previous-logo-until-cutover behavior, public DTO and
text fallback remain unchanged.

## Corrected backend contract

- IDs and scalar snapshots cross rollback/commit boundaries; recovery then locks and reloads fresh
  persisted state. Fresh requests for both `activated` and `succeeded_preview_unavailable` complete
  without implicit async I/O, a second activation, active row, or activation audit.
- Target search emits and orders the same locale-specific effective label. SQL lower/`C` collation,
  UUID tie-break and cursor use one key; limited pages are not Python-resorted with another key.
  Manufacturer and series pagination progresses exactly once through missing translations,
  duplicate labels and RU/non-ASCII labels.
- Per-logo history retrieves only the latest operation for page members in SQL with a ranked
  subquery; it does not load and discard all historical operations.
- Expired processing-lease takeover compares a freshly locked persisted execution token/status.
  A paused old attempt is fenced after another session takes over.
- Owner-only, CSRF-protected `POST /api/v1/catalogue/logos/operations/{id}/resume-upload` issues a
  fresh grant only for the same persisted upload intent and returns its stored checksum. It cannot
  change target, file, rights or expected active version. Guest receives `401`; Ordinary and
  Reviewer receive `403`.

## Exact frontend intent and recovery

The component captures target, loaded target detail, observed active version, file, checksum,
rights/evidence, confirmation and idempotency key before its first asynchronous step. Relevant
controls are disabled while submitting. Target/detail/history/operation responses are sequence
fenced, stale content is cleared during target changes, and an operation from the URL must belong to
the selected target.

Changing target, file or rights invalidates the legal confirmation. An exact retry retains the
operation and key. A terminal stale result instead presents an explicit **Review and try again**
action; only that renewed authorization creates a new key and requires confirmation again.

For an interrupted upload, the same local file is selected again after reload, checked against the
saved checksum, retransmitted through the narrow resume grant, and finalized on the same operation.
A lost finalize response is reconciled from authoritative operation status. Repeated preview
verification failure remains the truthful successful `succeeded_preview_unavailable` state and
never repeats activation.

## Simple Owner surface

The existing `/catalogue/logos` route now uses a compact **Logos / Логотипы** hierarchy:

1. compact type/search controls;
2. selected human target and current logo or concise text-fallback state;
3. one **Add logo / Replace logo** action;
4. bounded current/new comparison and conditional rights form only while editing;
5. visible legal confirmation and activation consequence, one **Save and activate** action;
6. calm terminal result, with history and diagnostics collapsed;
7. a state-specific recovery action only when attention is required.

At 390/320 px the useful action precedes the large image, long target names remain readable, and
there is no horizontal overflow. At 768 px current/new images remain bounded. RU/EN, Light/Dark,
keyboard focus, disclosures, exact-disable confirmation and the existing shell are preserved.

## Verification

| Check                                             | Result                                  |
| ------------------------------------------------- | --------------------------------------- |
| Backend Ruff format/check                         | `PASS`; 449 files / no findings         |
| Backend mypy                                      | `PASS`; 172 source files                |
| Complete Catalogue-logo integration suite         | `PASS`; 11/11                           |
| Focused Angular logo component suite              | `PASS`; 11/11                           |
| Complete Angular unit suite                       | `PASS`; 540/540 across 90 files         |
| Frontend lint / changed-file Prettier             | `PASS`                                  |
| i18n parity                                       | `PASS`; 3,364 EN / 3,364 RU             |
| Exact `npm run build`                             | `PASS`; 668.20 kB initial; EN/RU        |
| Exact `npm run build:native`                      | `PASS`; 668.20 kB initial; EN/RU        |
| Real PostgreSQL/Garage/FastAPI/Angular/Playwright | `PASS`; 3/3 plus fixture verify/cleanup |
| Alembic head/current                              | `PASS`; sole/current `20261028_0065`    |
| Original-resolution visual inspection             | `PASS`; 8/8 SHA-256-indexed captures    |

The existing 500 kB initial-bundle warning remains. `catalogue-logo-page.scss` is 7.62 kB: above
the unchanged 4 kB warning and below the unchanged 8 kB error budget. No budget, optimization or
locale setting changed. Repository-wide `npm run format:check` still reports the pre-existing,
unmodified `e2e/r2c2-selective-batch-publication-real-api.spec.ts`; every B.1 changed frontend file
passes focused Prettier and the whole application passes lint.

The real acceptance uses only synthetic actors, targets, legal sentinel and image bytes in isolated
PostgreSQL/Garage. It proves a stale conflict caused by a second authenticated Owner session,
explicit same-file new authorization, a server-completed finalize whose response is deliberately
lost, reload reconciliation with no duplicate activation/audit, Owner-only resume grants, public
nonempty derivative/private-evidence absence, exact disable and Guest text fallback. Fixture DB rows
and exact object keys are removed afterward.

## Evidence and stop

Ignored evidence root: `artifacts/renovation-2026/R2D2B1-20261028-01/`. It contains structured
Playwright output, command/result metadata, fixture verification/cleanup record, eight original PNGs
and SHA-256 manifests. The sanitized ZIP is generated at package closeout.

Production schema/runtime/storage/data, real Catalogue logos/evidence, native Tauri runtime, full
R8 and deployment remain `NOT TESTED`. No production access or migration, real mutation, PR,
`main` merge, release candidate, deployment, R2D.2C/D, R3, R7 or factory work occurred.
