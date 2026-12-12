# Catalogue logo sources and rights checkpoint

Status: owner workflow implemented and nine owner-generated navigation files
activated, 2026-10-22. Logo binaries remain in the owner's external working
folder and in private object storage after an approved upload; they are not
committed to Git and they are not Catalogue vehicle media.

## Local six-series append — 2026-10-23

Six additional owner-generated PNG originals are pinned by checksum and deterministic series ID in
`reference/catalogue/catalogue-navigation-logos-v3.json`: «Лучшее», «Спорт», «Милиция СССР»,
«СССР и Соцстран», «Спецвыпуски» and «УАЗ на службе». The extensionless `АЛ-лучшее` input was
decoded as PNG; all six inputs are 1536×1024 RGBA and retain transparency. Exact SHA-256 values are
in the manifest. Their isolated local activation preserved the originals and made only the normal
display WebP derivatives. It did not change the nine existing targets, vehicle media or personal
photos. This append is a local candidate only and is not active in production.

## Owner-approved OMA navigation artwork — 2026-10-22

The owner supplied nine generated files from the separate local
`original logo` folder and explicitly approved them for OMA Catalogue
navigation. They are not the 13 third-party/external candidates reviewed below.
Their file names, exact SHA-256 values, target IDs and approved context are
versioned in
`reference/catalogue/catalogue-navigation-logos-v2.json`. `rights_basis` is
`generated`; there is no invented source URL, outside author, publisher licence
or partnership claim.

The nine targets are the four existing DeAgostini series, the persistent
`saratov-lineage` and `nash-avtoprom` presentation groups, and the explicit
empty IST Models and DiP Models manufacturer placeholders, plus the DeAgostini
manufacturer/publisher card. Originals remain byte-for-byte in private object storage. A
display-only WebP derivative trims transparent outer canvas with a safe margin and preserves alpha;
it does not crop visible artwork. The files remain separate from `CatalogueMedia` and personal
photographs.

### Production activation record

All nine approved files were activated append-only through the Owner/Admin
workflow on 2026-10-22. The recorded SHA-256 values match the source-controlled
manifest exactly. Each immutable original is stored under
`catalogue-logos/<logo-id>/original.png`; the optimized transparent public
derivative is stored under `catalogue-logos/<logo-id>/display.webp`.

| File | Target | Active logo ID | Public surface |
|---|---|---|---|
| `Авторский логотип Автолегенды СССР.png` | series `9247bf3c-4983-4377-9e6b-b305c685d627` | `c85c45a5-002a-4d67-ab97-4089cb56da36` | `/ru/catalogue/series/9247bf3c-4983-4377-9e6b-b305c685d627` |
| `Автолегенды СССР — грузовики-1.png` | series `cbc4c49c-28d8-4b74-8c13-aa57633ce4bb` | `b944ce78-2f0e-40f5-9ea5-305ca08d4d19` | `/ru/catalogue/series/cbc4c49c-28d8-4b74-8c13-aa57633ce4bb` |
| `Автолегенды_ новая эпоха-2.png` | series `e852564d-fb53-4e64-a41c-43e808315426` | `113bda07-448a-4cdc-a625-d167f3d24d75` | `/ru/catalogue/series/e852564d-fb53-4e64-a41c-43e808315426` |
| `Исправленная буква Л в логотипе-4.png` | series `21c5ddb8-a0ad-47ee-8e8d-e9c9769a29e4` | `1a8b79b2-2c66-4f7e-8c06-a285a240bed8` | `/ru/catalogue/series/21c5ddb8-a0ad-47ee-8e8d-e9c9769a29e4` |
| `Исправленный логотип Саратовская линия.png` | group `saratov-lineage` | `434dfe73-d4be-4b2e-8e3c-3445ef05c003` | `/ru/catalogue` and the Saratov group route |
| `Типографический знак Наш автопром-6.png` | group `nash-avtoprom` | `f28ade0b-2127-40d4-9cbf-f739561b1f5f` | `/ru/catalogue` and the NAP group route |
| `Каталожный логотип IST Models-9.png` | manufacturer `36be965d-6008-5df4-9d2c-872123272b57` | `647ae55d-2f14-4823-a663-5441eadd1f08` | `/ru/catalogue/manufacturers/36be965d-6008-5df4-9d2c-872123272b57` |
| `Редакционный логотип DIP MODELS-7.png` | manufacturer `082e239a-3f2d-5c4a-944a-3aa6a6cc16a0` | `3deb02d9-44bf-4017-8e29-5db1ce4f2e16` | `/ru/catalogue/manufacturers/082e239a-3f2d-5c4a-944a-3aa6a6cc16a0` |
| `Винтажный логотип DEAGOSTINI с подчёркиванием.png` | manufacturer `b9f200e2-d4dd-4b82-801b-09b131384cfc` | `88c044b1-5b2b-43b8-a2ac-76e0dc788262` | `/ru/catalogue/manufacturers/b9f200e2-d4dd-4b82-801b-09b131384cfc` |

RU/EN public overview and the DeAgostini four-series view are checked after activation. The general
DeAgostini card now uses the owner-approved generated navigation artwork; it is not presented as an
official publisher binary or partnership claim.

## Display context and legal decision rule

OMA VERSTAS may show an enabled logo only as a small factual identity mark next
to the matching publisher, catalogue or series name, its descriptive data and
the recorded source. It must not be presented as OMA branding, advertising, or
an official partnership.

The file-specific review applies two independent layers:

1. Copyright. Articles 1229 and 1274 of the Civil Code are considered
   separately. Article 1274 does not make every publicly available PNG free:
   an informational citation must concern a lawfully disclosed work, identify
   the author and source, and use only the extent justified by the purpose.
   Paragraph 98 of Supreme Court Plenum Resolution No. 10 of 23 April 2019
   confirms that the rule can concern any kind of work but does not remove
   those conditions. The 2024 Supreme Court Internet-copyright review also
   requires the author and source to be unambiguously identifiable at the
   citation.
2. Trademark. Article 1484 protects use of a mark for individualising goods,
   work, or services and prohibits confusing use for the covered or similar
   goods. Paragraph 157 of Resolution No. 10 gives a narrower example for words
   used in their ordinary meaning; it is not a blanket permission to reproduce
   a graphical mark.

Primary references:

- [Civil Code, article 1229](https://www.consultant.ru/document/cons_doc_LAW_64629/98ad2641f95945c4b7956150260564c8b44028d9/)
- [Civil Code, article 1274](https://www.consultant.ru/document/cons_doc_LAW_64629/84bbd636598a59112a4fe972432343dd4f51da1d/)
- [Civil Code, article 1484](https://www.consultant.ru/document/cons_doc_LAW_64629/7d076153e9adb1b3534c04eb371e2f7c6df713f8/)
- [Supreme Court Plenum Resolution No. 10](https://www.vsrf.ru/documents/all/27773)
- [Supreme Court 2024 Internet-copyright review](https://storage.consultant.ru/site20/202405/29/vs_290524_int.pdf)

An official page or binary proves identity and lawful source availability, not
permission. Absence of a permission letter is not an automatic ban either: an
exact file can use `statutory_exception` only after the conditions above are
documented. The application consequently requires an identified author and
visible attribution for that basis. `licensed` and
`rights_holder_permission` require the identified rights holder. A legal note
remains mandatory in every case.

## Implemented owner workflow

`/ru/catalogue/logos` and `/en/catalogue/logos` are Owner/Admin only. The owner
chooses an exact manufacturer, series, or persistent catalogue section,
uploads PNG/JPEG/WebP through a short-lived quarantine grant and records source,
author/rightsholder, rights basis, display context, legal note and public
attribution. The backend validates and decodes the untrusted bytes, preserves
the original, creates a bounded WebP display derivative, calculates SHA-256 and
activates the new row append-only. A replaced or disabled row and its metadata
remain in history. Server authorization is independent of route visibility.

Active logo projection is separate from `CatalogueMedia`, illustration review,
complete-cohort publication and personal `CollectionItem` photographs. Public
cards preserve aspect ratio with a stable contain frame and localized text
fallback. A source/attribution link is shown with an active logo.

### Language-specific artwork (local implementation, 10 December 2026)

The prepared backend migration `20261209_0081` adds independent `default`, `ru`
and `en` slots to each exact target. Public reads select the requested
`X-OMA-Locale` slot, then fall back to `default`; they never substitute the
opposite language's explicit slot. The existing artwork remains in `default`,
with its UUID, rights evidence, storage keys and operation history preserved.
Language-unspecified legacy requests still address `default`.

The administration form explicitly selects the artwork language. The language
of the administration page does not determine the upload slot. Active artwork,
history, upload intent and recovery all stay within the selected target and
scope. A group logo is its own target: publish the group slot explicitly for
DeAgostini, NAP and the Saratov lineage rather than assuming a manufacturer's
localized logo overrides an existing group logo.

The Owner-provided English originals were reviewed on 10 December 2026:
`reference/catalogue/catalogue-english-logos-v1.json` maps 44 PNGs to 45 targets
(28 manufacturers, three groups and 14 series). Eleven files are byte-identical
to the corresponding language-neutral originals; 33 files have localized
lettering. The English Soviet remakes file serves both its manufacturer and
series. The Owner supplied the English Dosug original during acceptance; it is
included in the same manifest. No source gaps remain in this inventory.

This inventory and the local preview do **not** record a production deployment
or activation. The production database was read-only checked at revision
`20261117_0080`; migrate and release the language-aware API before using scoped
uploads there. Keep original binaries outside Git. See
`docs/development/CATALOGUE_PREVIEW.md` for the optional local preview manifest.

## Unified Russo One artwork — local preview, 12 December 2026

The owner requested a common typeface and palette for manufacturers, groups and series in both
languages: Russo One 400, cream #F5EFE8, navy #243447 and red #A63D40. This is newly created,
Codex-assisted project typography under `own_work`, using the licensed Russo One font. It is not
an official manufacturer/publisher mark and does not change the earlier source/activation records.

The editable source is
[`catalogue-navigation-artwork-russo-v1.json`](../reference/catalogue/catalogue-navigation-artwork-russo-v1.json).
It binds 59 existing targets to 56 signs and 112 RU/EN variants, including the existing hidden remakes
container alias. New path-only SVG and transparent PNG masters remain in the owner's external
working folder; old originals, production active rows and rights history remain unchanged.
The optional local V2 preview supports independent RU/EN bindings and lossless display preparation.
No production upload, activation or migration was performed. See the
[implementation report](renovation-2026/reports/2026-12-12-russo-navigation-artwork.md).

### Readability V2 — local preview, 12 December 2026

The additive source
[`catalogue-navigation-artwork-russo-v2.json`](../reference/catalogue/catalogue-navigation-artwork-russo-v2.json)
keeps all 118 locale/target bindings from V1: 56 signs, 112 RU/EN variants and 59 existing targets,
including the hidden remakes-container alias. Primary lines share a type size within each wordmark;
IST/DiP initials, their rules and NAP bracket clearances were adjusted for readable small display.
The previous 224 SVG/PNG masters were verified unchanged. These remain project-created,
Codex-assisted vector outlines using the same licensed font under `own_work`, not official marks.

Local preparation uses `--lossless-vector --shared-frame`: a fixed transparent master crop
`(108,132,1428,892)` becomes a 960×553 PNG, preserving a common scale instead of enlarging each
alpha-trimmed acronym. Visible alpha outside the crop is rejected. The loader's independent RU/EN
bindings, UUID/label preservation, source checksums and historical activation boundaries remain
unchanged. Compact cards use a dark logo area with cream captions; their responsive layout and
Home/series image containment were checked separately from source-artwork geometry.

V1 source links and original production logo evidence above remain authoritative for their own
files. V2 binaries remain outside Git; no production upload, activation or migration is recorded
by this local follow-up. See the [readability report](renovation-2026/reports/2026-12-12-navigation-artwork-readability.md)
and [local preview contract](development/CATALOGUE_PREVIEW.md).

## Exact external-folder review

Snapshot of `/Users/olegshaltaev/Desktop/каталог/logo` on 2026-10-21 contains
13 candidate files. `FALLBACK` means that the corresponding entity remains a
working text card; it does not prevent the Catalogue from being published.

| File | Intended identity | SHA-256 | File-specific result | Reason / source |
|---|---|---|---|---|
| `1111-768x575.png` | «Автомобиль на службе» | `a9365d3bdcf0abca1a72b686fe68297240cd8650247f0eda54775bd4c516f777` | `FALLBACK` | The observed copy is hosted by a third-party collection site. The historical official source/binary, graphic author and reuse basis were not established. |
| `2026-03-23-22-10-18-9-768x768.png` | «Автолегенды СССР. УАЗ на службе» | `05d658f5a53a06cf69862a3561883362a65195b22d5b2e0e6d9010a83b4e02e0` | `FALLBACK / NO TARGET` | Third-party file, author and original source unknown; there is no approved current OMA series to create from this badge. |
| `2026-04-11-14-31-21-2-768x768.png` | «Автолегенды СССР. Спецвыпуск: Милиция» | `e2438495db85aa93a7820bf0ca4b64ca1dc9ad2057e831c1006ca216c67ddfb3` | `FALLBACK / NO TARGET` | Same provenance gap; a visual badge is not authority to invent a new series. |
| `4a591308-5cdd-4f16-b80c-44ff7ff86bd3-768x768.png` | «Автолегенды СССР. Спецвыпуски» | `6b9efa48a752d75c5b57d9bc5d9a4039fd5406c46a7e653677852b2d8f283385` | `FALLBACK / NO TARGET` | Third-party file with no exact publisher original, author or rights statement. |
| `5f4f8bfb-ef1b-4e80-b346-4bac1392189b.png` | DiP Models | `b150c29976638942a61a4f595ed46098de9aa0966c50d02a2c80634d964005f1` | `FALLBACK` | Matching secondary copy found, but no official exact binary, graphic author or documented basis. |
| `ChatGPT-Image-29-мар.-2026-г.-16_39_00.png` | «Наш Автопром» reconstruction | `380b2bff682ff0b75d834f46d989e8314e7c213b9318df0cadc6c9be71f88d78` | `FALLBACK` | Generated reconstruction with no retained prompt/source-mark provenance and no basis for the source brand elements. It is not treated as `own_work`. |
| `IST-500x500-1.png` | IST Models | `806c3a5415840df5c8049d3b83406cd70974fa6e9c4ec1aa146ca3fbf507a2bb` | `FALLBACK` | Exact rightsholder source, author and permitted context are not recorded. |
| `Vabr9RPEJVt1B4d6IRbrN2Q2YUY-1920.png` | Start Scale Models | `e4afcd0d3ddc263e715e28014870783b3c4f00407e7bed9f7593b118480ca49f` | `FALLBACK` | Exact rightsholder source, author and permitted context are not recorded. |
| `a3ea1dcb-aae6-48f1-87cc-fc61fe6ddaa4-768x768.png` | «Автолегенды СССР. Спорт. Спецвыпуск» | `19a463b47b58f9d48732f7e749acec98ed9d39f01ddbae03e4d3d0a02ec6418d` | `FALLBACK / NO TARGET` | Third-party file and no approved exact current OMA series. |
| `deagostini-logo1.png` | De Agostini publisher | `576a61c7f7a4e0f2da51859f686cac18af39fe0c03d6f3838b37f9d3d3bb93a4` | `FALLBACK` | Publisher identity is official, but this exact third-party binary is not an official brand-kit file; graphic author and reuse basis are absent. |
| `logo-legendy.png` | «Автолегенды СССР» | `3aa243ef39b7fd36b922db278919cfbef83c307d2e7f44e604242e20ed054ddf` | `OFFICIAL EXACT SOURCE / FALLBACK` | Byte-identical to [the official De Agostini archive binary](https://gaz.deagostini.ru/assets/gaz/i/logo-legendy.png). The source is established, but the graphic author required for article 1274 was not identified and no licence/permission was found. |
| `АЛГ-Лучшее.png` | «Автолегенды СССР. Лучшее» | `6743fcdc7980d5743acd416854be16fe2bcb83e288dbd1aff59efc4012262ca2` | `FALLBACK / INCOMPLETE TARGET` | Third-party copy; the source dataset is staged/incomplete and must not gain a public card from its badge alone. |
| `АЛГ-и-соцстран.png` | «Автолегенды СССР и соцстран» | `d9ed252948de9c8c8abe6d16b26a05b30caa1cdea5e23a2f37645b5376beb23a` | `FALLBACK / NO TARGET` | Third-party copy and not a separately applied current OMA series. |

No local candidate currently satisfies all conditions for activation, so the
release intentionally activates none of these 13 files. This is a per-file
decision, not a global ban. The owner mechanism and public projection are
complete and usable as soon as one exact file has sufficient evidence.

## Official-byte comparison

Read-only retrieval from the known official archives produced:

| Official binary | SHA-256 | Local match |
|---|---|---|
| [`cars.deagostini.ru/.../avtologo.png`](https://cars.deagostini.ru/assets/cars/i/avtologo.png) | `20fad195866db301cebc4e8c74d73f825bc6de90a68f39faf1021c20e28cab80` | none |
| [`gaz.deagostini.ru/.../logo-legendy.png`](https://gaz.deagostini.ru/assets/gaz/i/logo-legendy.png) | `3aa243ef39b7fd36b922db278919cfbef83c307d2e7f44e604242e20ed054ddf` | exact `logo-legendy.png` |
| [`auto.deagostini.ru/.../logo.png`](https://auto.deagostini.ru/assets/auto/i/logo.png) | `22fd61cbfa53205566eb7535c4f076ae9d2e211800578c53507952a90247f68d` | none |

The current official [Trucks collection page](https://www.deagostini.ru/kollekcii/modelizm/avtolegendy-sssr-gruzoviki/)
confirms the series identity but does not expose a reuse licence. The known
historical `speccars.deagostini.ru` source did not yield an authoritative exact
binary during this review. Official hosting does not change the legal result
without the remaining author/basis evidence.

## Taxonomy safeguards

- The 52-record Saratov lineage remains a persistent presentation group, not a
  manufacturer. Tantal, Radon, Agat, Mossar, Argon and other historical
  identities are preserved.
- De Agostini is a publisher/manufacturer-level identity; its journal lines are
  series identities. One logo cannot silently stand in for the other.
- A discovered badge never creates a new Catalogue entity.
- Logo rights analysis does not transfer to photographs, illustrations or
  personal media.

## Smallest owner follow-up

For any desired fallback, provide one exact official/authoritative binary plus
either (a) licence or permission naming its display scope, (b) public-domain
evidence, or (c) for a proposed statutory exception, the identified graphic
author, original source and a file-specific explanation of why the small
informational display and attribution meet the exception. The owner can then
activate that exact checksum without a code release.
