# R2D.2B — Logos Administration UX & Reliability

**Date:** 2026-10-28

**Verdict:** `PASS` at repository/package level; production `NOT TESTED`, `NOT DEPLOYED`

**Branch:** `codex/renovation-r2d2b`

**Starting checkpoint:** `182d218ae20934ffe7141d2b0a2022b9ddf3f36d`

**Backend commit:** `6195f9c0c8dcaa19af3d1ce38016982bafc16660`

**Owner UI/E2E commit:** `73e807ded3a08049fcb1427b6c0be6c801d58eba`

**Complete implementation/test source SHA:** `47d1c3f3d765f9eb1ca3a07511299faa60ad7884`

> Historical status notice (2026-10-28): this document preserves the package author's original
> local `PASS`. A later independent review classified R2D.2B as `NEEDS FIX`; fresh-session recovery,
> pagination, frontend intent races, exact interrupted-upload recovery and visual hierarchy were not
> proven by the evidence recorded below. R2D.2B is therefore an implementation base, not the last
> independently accepted package. Corrective package R2D.2B.1 resolves and re-tests those findings.

## Scope and classification

R2D.2B changes only the existing global Catalogue-logo administration path. `CatalogueLogo`
remains distinct from vehicle `CatalogueMedia`, Quick Publish, factory output and private
`CollectionItem` media.

| Requested capability                                                                                           | Before R2D.2B                                                 | Package result                                                                              |
| -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| Separate safe logo processing, six rights bases, Owner-only writes, one-active invariant, public text fallback | Existing                                                      | Preserved                                                                                   |
| Replacement keeps the old active logo before cutover                                                           | Partial: safe happy-path order existed                        | Exact and concurrency-tested                                                                |
| Human target selection and current/history UI                                                                  | Partial: flat all-row preload and UUID/key-first presentation | Server-bounded human picker and per-target editor                                           |
| Exact retry/concurrency/status                                                                                 | Missing                                                       | Durable operation, idempotency, explicit expected active, target lock, authoritative status |
| Failure recovery and storage reconciliation                                                                    | Missing/ambiguous                                             | Bounded failure codes and operation-owned reconciliation                                    |

The supported target kinds are exactly:

- `manufacturer`;
- `series`;
- `manufacturer_group`, limited to existing `PUBLIC_MANUFACTURER_GROUPS` keys.

No `CataloguePresentationGroup` logo target was added.

## Owner workflow

The existing `/catalogue/logos` route now presents one guided flow:

1. Search a bounded human-labelled target, with type and parent context.
2. See the current public logo or a truthful **No logo** state.
3. Select and preview one proposed replacement beside the current version.
4. Choose one of the six existing rights bases and provide only its relevant fields.
5. Explicitly confirm rights; the checkbox is never preselected.
6. Select **Save and activate** once.
7. See authoritative success, stale/failure recovery, or preview-unavailable state.

The selected kind, target, operation and safe return context survive in the URL. History is collapsed
and cursor-paged. Human information leads; IDs and checksum stay in a technical disclosure. Exact
disable is a separate confirmation and explains that public navigation returns to its text label.

The page keeps existing tokens and provides RU/EN, Light/Dark, keyboard/Escape/focus behavior and
responsive 1440/768/390/320 layouts. It does not impose vehicle-image composition rules on logos.

## Protected API contract

| Endpoint                                                          | Contract                                                                                          |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `GET /api/v1/catalogue/logos/targets`                             | Owner-only search; `q`, optional kind, default/max 20/50 and opaque filter-bound cursor           |
| `GET /api/v1/catalogue/logos/targets/{kind}/{key}`                | Owner-only current version, default/max 10/25 history, latest operation and opaque history cursor |
| `GET /api/v1/catalogue/logos/operations/{id}`                     | Owner-scoped authoritative operation result; no signed preview dependency                         |
| `GET /api/v1/catalogue/logos/{id}/evidence`                       | Owner-only full rights evidence; not included in broad history/public DTOs                        |
| `POST /api/v1/catalogue/logos/upload-intent`                      | Exact durable Owner authorization created before upload grant                                     |
| `POST /api/v1/catalogue/logos/operations/{id}/finalize`           | Validates exact bytes, processes, stores and compare-and-activates                                |
| `POST /api/v1/catalogue/logos/operations/{id}/retry-verification` | Rechecks a committed exact result without repeating activation                                    |
| `POST /api/v1/catalogue/logos/{id}/disable`                       | Exact idempotent disable of the observed active version                                           |

Every route above is Owner-only. Reviewer and Ordinary receive `403`; Guest receives `401`.
Existing public Catalogue navigation/logo access is unchanged.

## Durable operation and concurrency

Migration `20261028_0065_catalogue_logo_operations` adds one narrow table. It stores Owner actor,
owner-scoped idempotency key, command fingerprint, target, exact logo, expected active logo, expected
checksum, bounded state/result/failure, retry/reconciliation markers, deterministic object keys,
execution lease/token and lifecycle timestamps.

`expected_active_logo_id = null` is an explicit claim that the Owner observed no active logo. A
missing field is rejected. Same Owner/key/fingerprint returns the same command/result; a changed
command returns conflict.

First activation, replacement and disable take the same target-derived PostgreSQL advisory lock.
The existing partial unique active-target index remains defense in depth. Two first activations or
two replacements produce one winner and one explicit stale result. An old page cannot disable a
newer replacement.

The lifecycle is:

`awaiting_upload → processing → activated → succeeded | succeeded_preview_unavailable`

with terminal/recoverable `failed` and exact `stale` alternatives. A short execution lease prevents
double finalize work. The database result is authoritative: failure to issue a preview grant after
commit is reported as activated with preview temporarily unavailable, not as failed activation.

## Rights and storage boundary

Server-side trimming precedes required/minimum/maximum checks. Whitespace cannot satisfy author,
rightsholder, public attribution, usage context or legal note. The existing URL and length bounds
remain unchanged. Positive and negative tests cover all six bases without inferring legal status.

The previous active logo stays public until byte validation, derivative creation, both object writes
and compare-and-activate commit succeed. Quarantine is owned by its append-only `CatalogueLogo` row.
Original/display objects use deterministic operation-owned keys. Reconciliation holds the operation
row lock, checks references and may delete only those exact unreferenced keys after a failed/stale
operation. It never scans the bucket or touches active/history logo objects, vehicle media or private
personal media.

## Verification

| Check                                                           | Result                                                       |
| --------------------------------------------------------------- | ------------------------------------------------------------ |
| Backend Ruff format/check                                       | `PASS` — 449 files / no findings                             |
| Backend mypy                                                    | `PASS` — 172 source files                                    |
| Focused PostgreSQL API/security/concurrency/storage + migration | `PASS` — 9/9                                                 |
| Existing logo/generated-artwork regressions                     | `PASS` — 2/2 selected                                        |
| Focused Angular logo/picker                                     | `PASS` — 12/12                                               |
| Full Angular unit suite                                         | `PASS` — 535/535 across 90 files                             |
| Frontend lint / focused Prettier                                | `PASS`                                                       |
| i18n parity                                                     | `PASS` — 3,338 EN / 3,338 RU                                 |
| Exact `npm run build`                                           | `PASS`, exit 0; 668.20 kB initial; EN/RU                     |
| Exact `npm run build:native`                                    | `PASS`, exit 0; 668.20 kB initial; EN/RU                     |
| Real PostgreSQL/Garage/FastAPI/Angular/Playwright               | `PASS` — 3/3                                                 |
| Alembic heads/current/check                                     | `PASS` — sole/current `20261028_0065`; no missing operations |
| Original-resolution screenshot inspection                       | `PASS` — 7/7 SHA-256-indexed captures                        |

The unchanged 500 kB initial warning remains. `catalogue-logo-page.scss` is 7.95 kB: above the 4 kB
warning but below the unchanged 8 kB error budget. No budget was raised or moved to global CSS.

The full Angular suite initially exposed an accepted R2D.2A test-only merge fixture missing its now
required `media` field. R2D.2B adds a truthful empty summary to that fixture only; no merge runtime
or contract changed.

## Real acceptance and evidence

`make r2d2b-real-e2e` uses the isolated automation PostgreSQL database ending in `_test`, Garage,
current FastAPI source and an exact optimized Angular build. It seeds only fixed synthetic actors,
parents, logos and bytes. The browser proves bounded search, first activation, public nonempty bytes,
replacement cutover, authoritative reload, controlled stale-file preservation, exact disable,
fresh Guest text fallback, private-sentinel absence from public DTOs and denied non-Owner evidence/
status reads. The fixture then verifies history/audits and separately removes exact database rows and
object keys.

Ignored evidence root:
`artifacts/renovation-2026/R2D2B-20261028-01/`.

The bundle contains complete build/test/E2E logs with exit codes, structured Playwright results,
tool/environment metadata, launch commands, cleanup output, original PNGs and SHA-256 manifests.

## R2D.2A review reconciliation

R2D.2B also records the accepted independent-review notes without changing merge/media runtime:

- `make r2d2a-real-e2e` uses `build:low-memory`; the accepted report separately recorded optimized
  builds, but the reviewer did not rerun them and no complete raw fallback launch/build log survives;
- R2D.2A's successful public item request used Owner context and did not explicitly assert a private
  sentinel's absence; database preservation and public non-disclosure are now described separately;
- the lost **Published** success color remains a bounded media-grid follow-up;
- the low-contrast light-theme **Appearance** label remains an R6 shared-shell follow-up.

## Boundaries and stop

Production data, storage and schema were not accessed or changed. Production is `NOT TESTED`; no
deployment, `main` merge, PR, real logo mutation, factory work, release preparation or R8 gate ran.
R2D.2C, R2D.2D, R3 and R7 require separate Owner authorization.

## Independent review addendum

The later `NEEDS FIX` review found concrete behavior outside this original matrix: rollback-expired
ORM attributes in fresh recovery requests, incompatible SQL/Python pagination keys, stale response
and mutable-command races in the Angular component, and recovery labels that did not retransmit the
authorized bytes. Those paths must not be read as previously passed. See
`R2D2B1-logo-recovery-simple-owner-ux.md` for the bounded correction and new evidence.
