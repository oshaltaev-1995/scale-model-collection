# IMPORT-UX — import and analytics acceptance

Status: **production release and authorised owner import complete**.

## Scope

This package keeps the existing XLSX/CSV/DOCX staging, mapping, background preview, Catalogue
decision and atomic exactly-once apply architecture. It adds a compact collector-facing preview,
whole-preview filters/counts and bounded versioned scalar row corrections. It does not create global
Catalogue entries, infer ambiguous data, implement portable ZIP restore or add a currency service.

## Real owner workbook

- Source: `/Users/olegshaltaev/Desktop/каталог/original logo/143.xlsx`.
- SHA-256: `1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081`.
- Source is retained unchanged.
- `Коллекция`: 166 source rows. Rows 6–163 contain 158 physical items; rows 164–170 are blank and
  row 171 is a totals/formula row. Six invalid packaging-date cells are explicitly overridden,
  preserving `Репринт` as packaging description where needed. The eight non-item rows are skipped.
- `Бывшие`: one data row without a sheet-local header or reliable historical status contract.
  It is not imported as current ownership. Safe history-preserving import is a separate decision.
- Control identity: `Москвич-408 / A1 / ПО «Тантал»` must resolve to
  `b5cab3c2-412e-460e-accf-e8378aa629f2` and survive preview rebuild/reopen.

## Acceptance boundaries

- Two identical source rows remain two physical `CollectionItem` rows.
- Unlinked personal items remain valid but never increase Catalogue/series completeness.
- `owned`, duplicate holding role, terminal dispositions and archive remain independent.
- RUB and EUR are never combined; explicit zero is known and blank is unknown.
- Exact dates, month/year, year and unknown remain distinguishable without timezone day shift.
- Readable XLSX is one physical item per row. Portable ZIP is a checksum-bearing export, not a
  restore claim. Account-data ZIP remains user isolated.
- The DeAgostini navigation logo is separate from Catalogue vehicle media and personal photos.

## Production acceptance — 2026-10-23

- Release `5c1032d02f3a2b1a3628fe1ff436c4a40a568940` is live at schema
  `20261022_0060`. The backend image is unchanged at
  `sha256:7461c36ba4e21a4a26a09a12d405ad47120d705f727881d1bf269dae2f6e1e4a`; the edge image is
  `sha256:7de1048c1f68066f7e24f00bb6bd9dad93bfd990c42e3d8db09edb2f987a7d63`.
- The exact Selectel gate passed: 1,719 backend tests passed and 4 skipped, 423 frontend unit tests
  passed, and 164 Playwright tests passed with 1 skipped. Immutable image scanning found zero
  Critical/High findings. GitHub Actions were not used.
- Independent backup `20261022T220825Z-b29b6b0a` / restic snapshot
  `69660aa6f0474c03d0e419b645227aa236a81a7cc97809020a011666654e2d9c` is the rollback data point.
  The protected deployment record is
  `/var/lib/omaverstas/deployments/release-5c1032d02f3a2b1a3628fe1ff436c4a40a568940/20261023T000601Z`;
  the previous-code rollback target is `94d9a84c30a17fd7b1ab2fa8125e2cec1e919ba0`.
- Owner-authorised production job `2d8bf5d5-037c-4f6d-9a60-f1002201b0a3` completed atomically at
  mapping revision 12 into private collection `6969a92a-b84e-4163-837f-5f9b2c514114`: 158 items
  created, 8 rows skipped, 110 Catalogue links retained and 48 rows explicitly left unlinked. The
  global Catalogue remained at 1,042 records. The required A1 identity is
  `b5cab3c2-412e-460e-accf-e8378aa629f2`.
- Production analytics and SQL independently agree on 158 current physical items, 36 distinct
  linked Catalogue identities, 743,800 RUB acquisition spend and 429,900 RUB packaging spend.
  Zero remains known rather than missing; currencies are not combined.
- Readable XLSX export job `281aacec-223d-4cb9-bf84-7d5a25dfc978` completed and downloaded. Its
  158 rows, Cyrillic text, articles, RUB totals and SHA-256
  `a9952743983a5963eebe8b1f07a502f0084b03779e031dcfa936dd7eb6f780e8` match the production
  snapshot; the archive container is valid and contains no formula cells.
- Portable ZIP job `e8317ea9-93f9-4038-ab9c-f638baab7cba` completed at format 1.3 and SHA-256
  `14c70ea542eac52bcdefc4c64cfab357a27f89fc9fd9557ba7d3bd3a059f4386`. The canonical data and
  convenience workbook hashes match the manifest. It contains 158 CollectionItems, 158
  Acquisitions, 158 Packaging rows and 36 distinct Catalogue references; this collection currently
  has no personal media, so no photo payload was expected or omitted.
- Account-data ZIP job `935e7deb-ecc6-427c-b13f-52a761982aac` completed at format 1.3 and SHA-256
  `81b706c3f5ecc10b7972fc1ea6dc42b69cb0cff75b6a8998d835d065eb9b30d2`. It contains only the
  owner's account-data scope and its manifest integrity check passes. Successful creation and
  download of either ZIP is not represented as a restore test.
- `Бывшие` was not applied. Its one data row still lacks a sheet-local header and an explicit
  historical disposition mapping; importing it as current ownership would be incorrect.
- The owner-provided DeAgostini artwork was activated append-only for manufacturer
  `b9f200e2-d4dd-4b82-801b-09b131384cfc` as logo
  `88c044b1-5b2b-43b8-a2ac-76e0dc788262`, source SHA-256
  `5c1342c81747125c03a5072ef9a85eeeee1923b8cce3d5527e6c16a9abe2c9db`. The prior eight active
  logos, Catalogue media and personal photos were unchanged.

The production root, live and ready checks pass. No application 5xx occurred during the bounded
post-release/import window. The host retains 21 GiB free (73% root-disk use); 221 MiB of 2 GiB swap
was in use and is recorded as a resource warning rather than hidden.
