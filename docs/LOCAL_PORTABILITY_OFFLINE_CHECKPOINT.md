# Local Portability & Offline Development Checkpoint

This checkpoint records the owner-authorized local-only development sequence begun on
2026-10-23. It does not authorize a production deploy, production data access, GitHub Actions,
or a push/merge to `main`.

## Package 1 — Import UX audit follow-ups

Status: **COMPLETE locally**.

- The DeAgostini overview group now reuses its already active, reviewed manufacturer logo when no
  separate group logo is active. No logo asset, provenance record, target URL, or activation state
  is changed.
- Completed imports retain their immutable result summary. The preview API now explicitly reports
  whether row-level details still exist. When retention cleanup has removed `ImportRow` details,
  the UI preserves the real summary counters and explains that detailed rows expired instead of
  presenting an empty import. Retained completed previews are read-only.
- Personal analytics now labels manufacturer, series, and scale values as user-recorded physical
  item metadata and explicitly separates them from linked Catalogue identities and Catalogue
  series coverage.
- Export download audit: the owner-scoped download-grant endpoint issues a short-lived signed read
  URL and remains covered by integration and browser contracts. The observed
  `ERR_BLOCKED_BY_CLIENT` is a client-side navigation block (typically a content-blocking extension
  or managed browser policy), not an application HTTP/CORS/CSP response. The safe workaround is a
  clean browser profile or an allow-rule for the configured object-storage host. No authentication,
  CSP, CORS, expiry, or private-storage boundary was weakened.

Verification:

- focused Angular tests: 34 passed;
- EN/RU message parity: 2,636 / 2,636;
- backend Ruff: passed;
- isolated PostgreSQL integration tests for completed-preview retention and DeAgostini group-logo
  fallback: 2 passed.

## Package 2 — Portable ZIP v1.3 restore

Status: **NEXT**.

The owner-supplied `/Users/olegshaltaev/Desktop/каталог/photo/1.zip` is not a Portable ZIP: it has
no `manifest.json` or `data.json`. It contains 24 image files plus macOS metadata and is accepted
only as a bounded photo-fixture source for restore tests. The archive itself remains unchanged.

## Package 3 — Device-local collection mode

Status: **PENDING Package 2**.

## Package 4 — PWA and offline shell

Status: **PENDING Package 3**.

All four packages preserve the existing server mode and CollectionItem identity rules. Production,
Selectel, GitHub Actions, and remote object storage remain outside this local sequence.
