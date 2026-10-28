# R2C.2 — Selective Owner Batch Publication

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** `5b632955fbb8eb5dae9e9188511996fddb8c8dfd`

**Branch:** `codex/renovation-r2c2`

**Residual R2C.1 UX commit:** `4c4e70b`

**Backend/migration commit:** `da443c2`

**Frontend/acceptance commit:** `435329d`

## Objective and result

Owner can select up to 20 models in the existing visual media queue, preview their exact readiness,
see how many will be newly published/replaced/already current/blocked, confirm once and leave the
page. One durable server command independently publishes only exact eligible states and restores
truthful mixed results after reload. Reviewer can inspect preview/history/results but receives no
publication control.

The package preserves ADR-R2-001 layered readiness, ADR-R2-002 item-first publication and safe
replacement, ADR-R2-003 Quick Publish, historical cohort fallback and ADR-R1-001 Owner-only global
media mutation. Batch publication does not approve media, choose a candidate, write suitability,
publish draft Catalogue records or run the factory.

## Small R2C.1 polish

The first commit keeps mobile search and fast image-state selection above an accessible **All
filters** disclosure, makes active filter/preview controls visibly enabled in both themes, moves
Reviewer UUID/checksum/fingerprint diagnostics behind technical disclosure and labels legacy
complete-cohort controls as historical/advanced. Preview copy is human and explicitly non-mutating.

The package also includes the requested public Catalogue Wishlist micro-polish: the heart and label
are separate spans laid out with `inline-flex`, centered alignment and `0.45rem` CSS gap. Neutral
state uses an outline muted heart; active state uses a filled terracotta heart. No localization
spaces or Wishlist behavior/API changed.

## Durable command

The accepted contract is [ADR-R2-004](../adr/ADR-R2-004-durable-selective-batch-publication.md).

- POST input is one UUID idempotency key plus 1–20 unique ordered `{item_id,
expected_publication_fingerprint}` entries from the current preview.
- Owner/key/payload replay returns the existing batch; payload mismatch returns `409`.
- The BackgroundJob payload contains only `batch_id`.
- Each model reuses existing item/publication locks and commits in its own transaction.
- `success`, `skipped`, `stale`, `blocked` and `failed` are durable per-item outcomes.
- A committed publication moves to `verifying`; restart/storage recovery verifies instead of
  creating a duplicate checkpoint.
- A storage interruption on one item does not prevent later independent members from completing.
- Public success requires both the real public projector and exact derivative object/size.

Migration `20261028_0064_catalogue_media_batch_publication.py` adds only the batch authorization and
per-item result ledgers. Existing media, selections, suitability, item/cohort publications,
provenance, rights and audit history are unchanged.

## User workflow

1. Select at most 20 cards; URL preserves filters, page, focus and selection.
2. **Preview readiness** displays real effects and blocker reasons.
3. Owner sees **Publish N images**, where N counts only `new` plus `replacement`, not unchanged.
4. One accessible confirmation states that blocked models stay unchanged.
5. Angular sends one POST and then only reads durable state. Reload/route navigation can restore the
   batch by UUID.
6. Completion shows aggregate counts and every individual result; stale/blocked/failed rows link
   back to exact-item review. History remains compact and Reviewer read-only.

No invented percentage, per-model confirmation sequence or browser-side mutation chain is used.

## Security and compatibility

| Capability                              | Guest | Ordinary | Reviewer  | Owner |
| --------------------------------------- | ----: | -------: | --------- | ----: |
| Protected queue / exact preview         |    No |       No | Read-only |   Yes |
| Create selective publication batch      |    No |       No | No        |   Yes |
| Read sanitized batch result/history     |    No |       No | Read-only |   Yes |
| Approval/selection/suitability mutation |    No |       No | No        |   Yes |

The response omits object keys, originals, rights evidence, job payloads and session/actor secrets.
Public DTOs are unchanged. Tests prove a stale replacement leaves the previously published image
available, unchanged images create no extra publication event, and verification recovery creates no
duplicate event. Legacy item/cohort projection and Quick Publish use their unchanged paths.

## Verification

- focused backend integration + reversible migration: `PASS` — 4 tests;
- Ruff and mypy: `PASS` — 172 source files checked;
- Alembic sole head/check: `PASS` — `20261028_0064`, no ungenerated operations;
- focused Angular service/page/Wishlist: `PASS` — 33 tests;
- Angular lint and EN/RU parity: `PASS` — 3,210 / 3,210;
- localized EN/RU low-memory build: `PASS`;
- real isolated PostgreSQL/Garage/FastAPI/worker/Angular/Playwright: `PASS` — 2/2;
- real API role matrix, one-command/reload, public DTO + derivative, Axe serious/critical and
  1440/768/390/320 no-overflow: `PASS`;
- original-resolution visual inspection: `PASS` — 11 SHA-256-indexed captures.

Adjacent R2B.2A/R2B.2C and R2C.1 regression suites already cover historical cohort precedence,
manual Quick Publish and the 251-item bounded queue; this package changes none of those contracts.
The expensive accumulated production release gate was intentionally not run.

## Evidence and stop boundary

Privacy-safe ignored evidence is in
`artifacts/renovation-2026/R2C2-20261028-01/`. It contains synthetic records/bytes only and a
SHA-256 manifest. Captures cover Owner preview, confirmation, completed mixed results, Reviewer
read-only, EN/RU, Light/Dark, 1440/768/390/320 and Wishlist neutral/active states.

OPS-01 remains active. No deployment, merge to main, production migration, production/real-data
access, real Catalogue publication, factory run, AI decision, R2D or R3 implementation occurred.
Stop after R2C.2.
