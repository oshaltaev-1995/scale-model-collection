# OMA VERSTAS UI/UX Correction Release Report

**Status:** deployed and verified

**Production release:** `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`

**Previous release / rollback target:** `134c164093125989300d0ae201c650c7c75602b7`

**Schema:** `20261023_0061` → `20261023_0061` (zero migrations)

**Deployment completed:** `2026-10-25T23:57:49Z`

## Candidate and protected gate

| Field | Evidence |
|---|---|
| Release SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6` |
| Changed production components | backend, edge (worker uses the backend image) |
| Backend | `1733 passed, 4 skipped`; format, Ruff, mypy and Alembic drift PASS |
| Frontend | `455 passed`; format/lint/build PASS; i18n `2848 / 2848` |
| Browser matrix | `175 passed, 1 skipped` |
| Foundation rehearsals | P7.5, P7.6, P7.9, P7.11, P7.12, P7.13, P7.14 and P7.18 PASS |
| Dependency audits | Python and npm PASS |
| Image security | Critical `0`, High `0` |
| Gate result | PASS (`2026-10-25T22:06:41Z`–`22:50:26Z`) |

Two earlier immutable candidates remain useful negative evidence. `a2fb5d8` stopped on the public
Exchange statement budget. `ae408e6` stopped on seven Playwright regressions. Neither candidate
was published or deployed. Their fixes are included in the final SHA and all gate evidence was
regenerated for that SHA.

## Immutable images

| Component | Digest |
|---|---|
| Backend / worker | `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:2f022e4b4ef923e6fb75ae57b0061f76c61412d31d891c419badd37377fa9612` |
| Edge | `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:0a91874f88a5c2675c8db31f4bb5482268f5726c0182c48150870fad04988ff5` |

## Backup, deployment and rollback

| Field | Evidence |
|---|---|
| Fresh independent backup | `20261025T225313Z-25c66591` (`verified`, within RPO) |
| Restic snapshot | `49d867b5d9a878f85751734b810957720b2de44bf3c4df18a73742bfb48c7fac` |
| Backup scope | full database plus full media bucket; manifest/checksums verified |
| Deployment record | `/var/lib/omaverstas/deployments/release-63784d18f9a69f52761a1b84fcfa17b93ebec6c6/deployment.json` |
| Rollback | previous digest-pinned release `134c164...`; schema-compatible image rollback |

The first two cutover attempts exercised the bounded rollback path. One used an obsolete
`p7_12_host_status.py --strict` invocation; another treated the documented resource warning exit
code as fatal. A later diagnostic also established that `/ru/apps` and `/en/apps` use the expected
directory-slash redirect before returning metadata-bearing HTML. No database mutation occurred in
these attempts. The final cutover used the documented warning/critical distinction and verified
the redirect chain explicitly.

## Production integrity

| Invariant | Before | After |
|---|---:|---:|
| CatalogueItem | 1198 | 1198 |
| DeAgostini items / series | 641 / 10 | 641 / 10 |
| Active managed logos | 15 | 15 |
| Saratov published | 52 | 52 |
| Owner physical items | 158 | 158 |
| Catalogue links / unlinked / unique linked | 110 / 48 / 36 | 110 / 48 / 36 |
| Acquisition / packaging RUB | 743800 / 429900 | 743800 / 429900 |
| Orphan owner links / Catalogue FKs | 0 / 0 | 0 / 0 |
| Relationship fingerprint | `7749117c6b87904b377ab4c23c9fcbce` | unchanged |

## Production acceptance

- `/health/live` and `/health/ready`: HTTP 200; backend, worker, edge and PostgreSQL healthy.
- Bounded authenticated production smoke: readiness, collection and Catalogue PASS.
- Guest Catalogue overview: HTTP 200 without session data; guest Wishlist remains an auth prompt.
- `/`, `/ru/`, `/en/`, Apps, Catalogue and login routes: HTTP 200 after the expected redirects.
- Social metadata is present in raw final HTML without Angular execution. The approved PNG is
  public as `image/png` and retains SHA-256
  `a6c5e6478ecec621722b57d9f24a2f577007f574676f3e4eadb1a58398e360ab`.
- Closed Alpha remains enforced. Community and Messaging/Exchange retain their prior enabled
  state; no feature flag was changed by this release.
- No unexpected backend or worker 5xx/error sequence was found after cutover.

## Residuals

- **BLOCKER:** none.
- **IMPORTANT FOLLOW-UP:** external Telegram/WhatsApp/LinkedIn/VK card rendering remains NOT
  TESTED; their caches may retain the older preview until refreshed.
- **NON-BLOCKING OPERATIONS:** root disk is about 73–74% used (warning at 70%, critical at 85%) and
  about 234 MiB swap is allocated. Approximately 21 GiB remains free; monitor and use only the
  bounded cache procedure if capacity grows.
- **NON-BLOCKING UX:** the previously recorded 320 px public-header overflow remains a follow-up;
  390 px is covered and functional.
