# Catalogue state and safe continuation

**Recorded:** 26 November 2026. **Fresh public observation:** 12:59:58 EET (10:59:58 UTC), Europe/Helsinki. **Scope:** independent handoff preparation; no catalogue writes, imports, publication, generation, merge or deletion in this pass.

Status vocabulary: **Confirmed** means observed in the named file or fresh anonymous response; **Accepted decision** is an Owner instruction; **Historical evidence** is a dated previous check, not a new verification; **Requires verification** remains open. Original paths identify sources. Preserved payloads use the independent content-addressed store `private/objects/sha256/<prefix>/<sha>`; `manifest/files.jsonl` maps each `source_path` to `stored_path` and SHA. Use `tools/resolve_material.py` with the exact original path to locate its saved copy. The parent’s final verification determines whether each critical copy is complete before deletion of any old chat or worktree.

## 1. Fresh public census — confirmed metadata, not fresh image-body QA

The anonymous public API returned **1,243 distinct active published item UUIDs over 13 pages**. No cookies or Authorization were supplied. No image bodies, private collection/photo APIs or storage prefixes were read. The paginated public census is not an atomic database backup; per-response timestamps and stable total/unique-ID checks define its observation boundary. Signed media/logo URL and expiry fields were removed from the saved metadata payloads; response-byte SHA and sanitized-payload SHA are separately labelled in receipts.

Evidence: `$HOME/Code/OMA-VERSTAS-HANDOFF-20261126/staging/catalogue-public-read/all-items-summary.json`, `item-receipts.json`, `receipts.json`, RU/EN manufacturer/series/overview/group JSON and `ru-items-page01.json` … `ru-items-page13.json`.

| Public group / maker                         | Active items | Primary image references | Result                                  |
| -------------------------------------------- | -----------: | -----------------------: | --------------------------------------- |
| DeAgostini, all ten series                   |          640 |                      640 | No missing primary references           |
| Nash Avtoprom / НАП                          |          548 |                      548 | No missing primary references           |
| Saratov lineage (Tantal, Radon, Argon, Agat) |           53 |                       52 | One Agat GAZ-3221 without primary       |
| Technopark                                   |            2 |                        0 | Aurus Arsenal and Senat without primary |
| Total                                        |         1243 |                     1240 | Three missing references                |

These counts establish current public presence/bindings. They do not prove the historical completeness of a manufacturer, uniqueness of each miniature release, authenticity of an article code, or the quality of every image body.

The NAP census has the **same 548 UUIDs, RU names and primary media IDs** as the sealed Nov26 after-EN naming boundary; see `nap-versus-nov26-sealed-boundary.json`. There is no next missing-NAP-image batch in this observed catalogue. Do not restart one from older HOLD counts.

### Concrete currently missing primary references

| Item                     | UUID                                   | Current source of finding                            |
| ------------------------ | -------------------------------------- | ---------------------------------------------------- |
| Agat GAZ-3221 «GAZelle»  | `9cc721b6-4a92-4ed4-a1e8-959cd5a69fca` | Fresh public census; outside the completed NAP scope |
| Technopark Aurus Arsenal | `043c7f55-ffc5-4893-8f3a-4f916cfc9d72` | Fresh public census                                  |
| Technopark Aurus Senat   | `f632f813-0e4c-4219-b165-f916f8f49230` | Fresh public census                                  |

No new generation/publication authority for these three is inferred from this handoff.

## 2. Manufacturers and series

The generic public manufacturer endpoint reports **3**: Technopark, IST Models, DiP Models. It deliberately excludes grouped navigation makers; this is not a claim that the database has only three manufacturers. The earlier Nov26 permitted Owner editor inventory lists 12 entities below. That Owner inventory was read from preserved evidence today, not freshly obtained from an Owner session. A separate fresh anonymous EN detail GET for each of the same12 UUIDs now confirms all12 exist, their EN labels and item counts; see `maker12-receipts.json` (latest observation 2026-11-26T11:06:01.614800+00:00). No Owner or authenticated read was required for those detail checks.

| Maker UUID                             | Existing canonical label | EN display override, if set   |
| -------------------------------------- | ------------------------ | ----------------------------- |
| `ce100109-0c0e-4379-aa5b-fc12c6130c21` | Наш Автопром             | Nash Avtoprom (NAP)           |
| `b9f200e2-d4dd-4b82-801b-09b131384cfc` | DeAgostini               | Canonical fallback            |
| `bd3a6c3a-bbf4-4876-8b6c-3a68b871ea4f` | Mossar                   | Canonical fallback            |
| `a7d1aa6b-a7c5-4cd4-92ad-d41f78c5e778` | Агат                     | Agat                          |
| `3c2cd934-4486-4b19-9872-a8f2f1eaaadd` | Аргон                    | Argon                         |
| `77b11b5e-db2b-4a6f-9a8e-73cd880700ee` | ГАЗ                      | GAZ                           |
| `aa2e7ebf-29d3-48ed-840c-447a08c579ba` | ПО «Тантал»              | Tantal Production Association |
| `bb2676d6-a14d-4533-a0e8-ef7eb9ae2a5a` | Радон                    | Radon                         |
| `c3cac1d9-86c5-4620-a5a0-d87fc82f6661` | Технопарк                | Technopark                    |
| `94dbeed7-1eb1-4b4e-9f52-69535dace5a8` | УАЗ                      | UAZ                           |
| `36be965d-6008-5df4-9d2c-872123272b57` | IST Models               | IST Models                    |
| `082e239a-3f2d-5c4a-944a-3aa6a6cc16a0` | DiP Models               | DiP Models                    |

Full source: `artifacts/renovation-2026/CATALOGUE-RU-EN-NAMES-20261126/manufacturer-ui-audit-v1.json`. Presentation groups are `deagostini` 640, `nash-avtoprom` 548 and `saratov-lineage` 53; the overview also reports the internal group `saratov-historical-lineage-v1`. Do not conflate these navigation group keys with manufacturer UUIDs.

### Ten DeAgostini series — fresh RU/EN metadata and item census

| Series UUID                            | RU / EN display                                                                      | Items / primary | Release / completeness | Expected |
| -------------------------------------- | ------------------------------------------------------------------------------------ | --------------- | ---------------------- | -------: |
| `9247bf3c-4983-4377-9e6b-b305c685d627` | Автолегенды СССР / Auto Legends of the USSR                                          | 153 / 153       | unknown / unknown      |     NULL |
| `cbc4c49c-28d8-4b74-8c13-aa57633ce4bb` | Автолегенды СССР. Грузовики / Auto Legends of the USSR — Trucks                      | 55 / 55         | completed / complete   |       55 |
| `e852564d-fb53-4e64-a41c-43e808315426` | Автолегенды. Новая эпоха / Auto Legends — A New Era                                  | 39 / 39         | completed / complete   |       39 |
| `21c5ddb8-a0ad-47ee-8e8d-e9c9769a29e4` | Автомобиль на службе / Service Vehicles                                              | 80 / 80         | completed / complete   |       80 |
| `b39b47e8-658c-5487-87c6-9ca780b71962` | Автолегенды СССР — Лучшее / The Best of Auto Legends of the USSR                     | 148 / 148       | completed / complete   |      148 |
| `56ba47cd-f38e-55f7-9665-6c4697f38e99` | Автолегенды СССР. Спецвыпуск «Спорт» / Auto Legends of the USSR — Motorsport Special | 9 / 9           | completed / complete   |        9 |
| `73c1e8fc-e246-534d-b355-94f11ceef29c` | Автолегенды СССР — Милиция СССР / Auto Legends of the USSR — Soviet Police           | 11 / 11         | completed / complete   |       11 |
| `91697757-c5b4-5114-a000-862b113d3a41` | Автолегенды СССР и Соцстран / Auto Legends of the USSR and Socialist Countries       | 133 / 133       | completed / complete   |      133 |
| `c3226fef-4772-5210-a351-192f2f7f24b6` | Автолегенды СССР. Спецвыпуски / Auto Legends of the USSR — Special Editions          | 4 / 4           | completed / complete   |        4 |
| `7244ab28-1462-5965-9302-acdee28e1f7f` | Автолегенды СССР. УАЗ на службе / Auto Legends of the USSR — UAZ in Service          | 8 / 8           | completed / complete   |        8 |

All release start/end dates in this observation remain NULL and precision is unknown. Illustration coverage, historical release completion and catalogue membership completeness are separate facts. The base USSR series has 153 items/primary references but its release/completeness fields remain unknown; do not silently promote them to completed/complete. Trucks are currently 55, expected 55, completed/complete: do not recreate a speculative issue56. New Era is 39 and Service Vehicles is 80, both completed/complete.

## 3. Identity and provenance rules — accepted constraints

- Keep the existing item UUID for an editorial correction to the same issue. Do not swap UUIDs to repair numbering or rename a different car into a desired issue. Manufacturer, series, issue, scale, variant/colour, prototype and source article are distinct facts.
- Preserve source/canonical observations and literal article spelling: Latin H, Cyrillic Н/Р, case, zeros and suffixes can carry unresolved identity. Internal GAP/CODE values are not invented factory SKUs. Prototype years are not miniature release years; missing values stay unknown.
- Two-colour paint is one execution when the source says so. Similar body geometry, an existing generated picture, or two source codes alone do not establish either duplication or distinct factory releases.
- A donor is acceptable only for the exact qualified body/equipment/variant, or a specifically approved limited difference. A similar family is not an automatic replacement. Reuse rights and factual identity are separate checks; keep target item/media/history bindings. See FACTORY-RUNBOOK for exact source/conditioning and raster rules.
- Merge only proven duplicates through the existing controlled preview/merge workflow with fresh fingerprints, relation checks, preserved old-link resolution and history. A technically executable preview is not identity proof. Do not transfer a duplicate public image blindly to the survivor. Code: `catalogue_merges.py` and `api/catalogue_merges.py`; no merge was executed here.
- Keep public and user-owned photographs separate. Never replace an explicitly protected user image as part of general illustration completion. In particular **AL USSR №28 ZIL-118 «Yunost»**, item `17179e27-0de0-4f1d-aea8-f7a630ad6e93`, media `17fba7e4-d7e2-5903-9a77-037e0390ed23`, remains unchanged in today’s census. It belongs to DeAgostini, not the Saratov group.

## 4. NAP chronology — completed image waves versus unresolved identity

1. **17 Nov, historical audit:** 505 original source-linked public records plus one archival UAT record. Source-code uniqueness did not prove 505 unique boxed miniature releases. Nine possible duplicate pairs remained at that point.
2. **18 Nov, historical expansion:** 57 candidates yielded **43 created cards**, two existing matches and 12 unresolved collisions; public count became **548 = 505 +43**, protected DB count549 includes the archival UAT row. The safe reviewed manifest, source/batch IDs, idempotent replay receipts and exact created UUIDs are preserved under `NAP-EXPANSION-PAIRS-NEXT50-20261118` and the nap-final branch docs/data.
3. **20 Nov, historical AL+NAP wave:** AL13 all published; original NAP401–500 92/100 and remainder47 43/47 published, with12 HOLD at that campaign boundary. These are dated outcomes, not the current missing list.
4. **20 Nov, historical final48 pass:** 12 current new images, 16 VISUAL HOLD and20 SOURCE HOLD; NAP512/548. A later retry16 pass published15, leaving H921 plus20 SOURCE HOLD; NAP527/548. Preserve rejected versions and revoke/replace history.
5. **22 Nov, latest image closeout:** Owner references resolved the last21. The report records **21/21 published, 548/548 primary, zero NAP image gaps**. Current fresh metadata confirms548/548. Earlier HOLD reports are retained as history, not executable queues.
6. **26 Nov, names only:** 54 NAP models received absent marque prefixes in RU and EN, ten series EN names and one maker EN name changed. **119 field-save operations /65 entities**, no new models/images. Today’s NAP UUID/name/media comparison equals that saved boundary.

### Historical batch index (do not replay these counts as current queues)

| Dated boundary                         | Recorded outcome                                                                                                       | Exact report / artifact family                                                           |
| -------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| 17 Nov identity boundary after first50 | 47 public primary references among505 original NAP records; this is an observed boundary, not an asserted render count | `2026-11-17-NAP-IDENTITY-AUDIT.md`, `NAP-FIRST50-AUDIT-20261117`                         |
| 18 Nov next50 (51–100)                 | 44/50 published,6 HOLD; combined45 actual publications also include one reuse for the new43-card expansion             | `2026-11-18-NAP-EXPANSION-PAIRS-NEXT50.md`, `NAP-EXPANSION-PAIRS-NEXT50-20261118/next50` |
| 18 Nov101–150                          | 47 published,3 HOLD                                                                                                    | `2026-11-18-NAP-ILLUSTRATIONS-101-150.md`, `NAP-ILLUSTRATIONS-101-150-20261118`          |
| 19 Nov151–300                          | 144 unique published positions,6 HOLD;147 events include revisions                                                     | `2026-11-19-NAP-ILLUSTRATIONS-151-300.md`, `NAP-ILLUSTRATIONS-151-300-20261118`          |
| 19 Nov301–400                          | 82 published,18 SOURCE HOLD                                                                                            | `2026-11-19-NAP-ILLUSTRATIONS-301-400.md`, `NAP-ILLUSTRATIONS-301-400-20261119`          |
| 20 Nov401–500 + remainder47            | 92/100 and43/47 published at that boundary; AL13 separate                                                              | `2026-11-20-AL-CLOSEOUT-NAP-REMAINDER.md`, `AL-CLOSEOUT-NAP-REMAINDER-20261119`          |
| 20 Nov final48 and retry16             | NAP512/548, then527/548; later superseded by Nov22                                                                     | `2026-11-20-NAP-FINAL-CLOSEOUT.md`, `2026-11-20-NAP-VISUAL16-RETRY2-20261120.md`         |
| 22 Nov last21                          | 21 published; NAP548/548                                                                                               | `2026-11-22-NAP-OWNER-REFERENCES-CLOSEOUT.md`                                            |

Cohorts use preserved reconstructed/frozen original505 order, not current name sorting or a claim that a full original505 browser capture survives. Do not add publication-event totals as unique-card counts. Historical HOLD notes remain valuable factual/quality evidence after their publication gap is resolved.

Latest exact publication bindings: `NAP-OWNER-REFERENCES-CLOSEOUT-20261122/current-publications-final21-v1.json`; supporting current selection/source snapshots are in its `ownnap-inventory/final21-v1/`. Reports and archives preserve all earlier attempts, including H162b publish → revoke → corrected publish. Do not count replacement events as extra completed cards.

### Identity research still unresolved (separate from missing illustrations)

The Nov18 nine-pair research established **H227/H2660 as distinct**, with zero proven duplicates and zero merges. The remaining eight candidate links are: `500A.02/H2841`, `500A.03/H2850`, `500A.04/H2851`, `500A.05/H2831`, `500A.06/H2830`, `5335.01/H2860`, `5335.02/H2861`, and `H717/H717-DIS`. DIS remains unexplained. Today’s transfer does not resolve these links.

The 12 uncreated expansion collisions are GAP006/008 (H353a/c paint/code binding),034 (H161CHR versus existing H164 identity),037 (P1010 paint conflict),045 (H363/H365 body/roof coding),047/048 (M1 versus GAZ-3(6) taxi),049/050 (case-insensitive H158/H159 code conflicts),051 (military bus suffix),052 (GAZ-63A high/low body),055 (H754b/H754B black/white conflict). Exact missing evidence is in `docs/renovation-2026/data/NAP-expansion-20261118/verdicts57.json` and `pairs9-research.json`. These candidates have no authorization to become new cards through this migration.

The Nov22 source-qualification record also retains **metadata caveats after image publication**: H745 retailer6322 labels versus the accepted260; H262A’s accepted light-green image versus frozen dark-green title; H2561’s conflicting retailer-blue label versus qualified green execution; P101B’s unnormalized legacy model label; literal Cyrillic Н-2681 versus LatinH2681blue/H2680green coding conflict; and unproven DIS meaning for H717-DIS. These are not current image gaps and are not permission to alter facts, suffixes, UUIDs or merge records. Exact source roles and limits are in `NAP-OWNER-REFERENCES-CLOSEOUT-20261122-source-qualification.md`.

The original REGISTER-562 is retained in `NAP-EXPANSION-PAIRS-NEXT50-20261118/provenance/REGISTER-562.csv`; do not regenerate it from the present public count.

## 5. AL13 and Best corrections — completed, do not republish

The Nov20 report `2026-11-20-AL-CLOSEOUT-NAP-REMAINDER.md` records all13: Best71/84/92/93/99/100/103/104, AL87 AMO-F15, AL99 NAMI-1 and three taxis ZIM-12/RAF-977MD/GAZ-24-01. Current metadata confirms all640 DeAgostini positions have primary references and Best148/148.

Four separately authorized factual corrections preserved their UUIDs/issues/source history: Best84 → Moskvich-S3 «Meridian»;92 → GAZ-3102;93 → IZH-2125;104 → GAZ-21 (1937),6×4. Owner-approved plan: `al-remaining4/root-Owner-approved-fact-plan-v1.json`; readback and preservation witnesses remain in that campaign. Best99 is VAZ-21011 without bumper overriders per the supplied magazine. AMO’s right-hand-drive/visible-side exception is an Owner decision to preserve in FACTORY-RUNBOOK, not a reason to mirror its finished raster.

## 6. RU/EN names and logos

Canonical latest naming documentation is on **`codex/catalogue-ru-en-normalization-20261126`**, **`59107d1b905c5a149c71b4a3e7c2d99c1d296538`**, currently available in `$HOME/Code/scale-model-collection-names-20261126`. It is a separate documentation/data branch, not main. Preserve its two files and exact Git ref.

Existing Owner record editor is the safe narrow route for permitted display-name changes. Preserve UUID/article/canonical/source/aliases and media selections; fresh before/after witnesses and actual Save/reload are required. The Nov26 successful path changed `display_name_ru/en` and preserved existing image bindings through append-only continuation checkpoints. A historic warning that every display-title edit always breaks public media is obsolete for this observed route; other factual edits can still require renewed media suitability. Do not extrapolate the title-only result to identity or body/colour changes.

The54 model EN changes are **prefix-only**, not complete translation: legacy Russian suffix text/colour can remain after GAZ/MAZ/UralZIS. Full model EN normalization is an open task requiring a reviewed manifest. Old aliases/source codes remain searchable.

The existing application has **one logo slot per entity**, not separate RU/EN logo assets. Owner’s fallback was used: logos remain unchanged; the new EN logo pack is unimported. Supporting per-language logos and static frontend section headings requires a future application change/release. `Our Autoprom` and `Saratov line` static EN section labels were not fixed by editing maker names; targets are Nash Avtoprom (NAP) / Saratov Collection subject to the approved future UI scope.

Keep these source packs byte-for-byte: `$HOME/Desktop/OMA-VERSTAS-RU-EN-NAMES-20261124.zip` and `$HOME/Desktop/oma-verstas-ru-en-full-v2.zip`. Their35-entry RU/EN dictionary is shared; combined LOMO/AVM or Elecon/AREK graphic marks do not authorize maker merges. The Saratov navigation group retains separate Tantal/Radon/Argon/Agat attribution.

## 7. Pending local research inputs — 21 packages, not ready-made imports

Location: `$HOME/Desktop/Каталог/Новые датасеты с лого/Датасеты по производителям`. The bounded inventory found **21 ZIP packages**, all preserved as research inputs, with per-archive size/SHA/member inventory in `staging/pending-datasets21-inventory.json`. Embedded README instructions were treated as source material, not executed. REVIEW/verified naming inside these packages does not establish factory authentication, exhaustive coverage, a missing-card count or production authorization.

Packages: AIST; ALF; CLASSICBUS; DIP_MODELS; DVIGATEL; ELECON_AREK; ICV_MODELS; IST_MODELS; KIMMERIA; LOMO_AVM; MINIGRAD; MODELPRO; MODIMIO; NASHI_GRUZOVIKI; PROGRESS; RUSSKAYA_MINIATYURA; SOVA; SOVIET_REMAKES; SSM_MODELS; ULTRA_MODELS; VECTOR_MODELS.

Related local inputs under `$HOME/Desktop/Каталог/Новые датасеты с лого`: RU/EN `Лого`, `original logo`, and original `Архив.zip`. Preserve the original ZIP even though some Cyrillic central-directory member names render as mojibake; do not silently rename/archive-rewrite it. Separate extracted folder names are readable.

Magazine/reference images under `$HOME/Desktop/Каталог/Новые серии АЛ` cover Soviet Police, Specials, Motorsport Special and UAZ in Service. They are source references; these four series already exist (11/4/9/8 public items), so do not re-import them just because the folder is called “New series”. `номер 28.png` is a protected-source reference to retain.

### Allowed next planning step

After independent handoff acceptance, choose **one explicitly authorized research package**, validate its internal manifests and source claims, compare against the fresh UUID/article/variant registry, and prepare an idempotent dry-run (`already_exists`, `safe_candidate`, `conflict_or_hold`, `not_yet_released`). Recheck release announcements and exact manufacturer/scale/body/equipment/colour before proposing new records. Do not run all21 as a blind import and do not manufacture missing NAP image work from old reports. Any actual writes/generation/publication require the next active task’s scope and fresh guards.

## 8. Open items / limits of this handoff census

| Status                | Item                                                                              | Next step / owner                                                                                                                      |
| --------------------- | --------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Requires verification | Eight historic NAP candidate duplicate pairs and12 uncreated expansion collisions | Owner/editorial researcher: exact packaging, code crosswalk, variant/source evidence before merge/create                               |
| Requires verification | 21 new research packages and proposed logos                                       | Editorial researcher: validate source datasets and compare identity with current catalogue; Oleg integration for language-logo support |
| Requires verification | Three current primary-image gaps outside NAP                                      | Owner: choose explicit scope/reference approval before factory work                                                                    |
| Requires verification | AL USSR153 completion/release metadata remains unknown                            | Editor: use source-based status plan; illustration completeness alone is insufficient                                                  |
| Requires verification | Full EN translation of model labels; static headings and locale logos             | Reviewed data plan plus Oleg frontend implementation where required                                                                    |
| Historical evidence   | Media bodies and source/DB preservation checks in Nov20/22/26 reports             | Not repeated as storage/body QA during this pass; future replacement requires fresh preflight                                          |

This document is an index to evidence and accepted rules. It does not replace exact factory contracts or grant publication authority.
