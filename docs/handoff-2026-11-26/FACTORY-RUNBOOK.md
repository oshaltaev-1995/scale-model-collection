# OMA VERSTAS image factory — preserved operating context

Checked locally on **26 November 2026, Europe/Helsinki**. This runbook preserves existing authority; it does not authorize a new generation, upload, catalogue edit, replacement, publication, or deployment. Migration acceptance is read-only. Generation is nondeterministic; the actual approved images and exact dispatched prompts are therefore essential assets.

## 1. Read the correct sources and independent copies

The canonical directory `$HOME/Code/scale-model-collection` is checked out at **8239b49fbb027b2bb1b99ba45547ff48c74a96aa**, an older application checkout. Its operation code still contains historical restrictions. **Do not infer current behavior from that checkout alone.** The production application baseline reported by the latest content closeout is `origin/main` **2d7afe9a438d82ca4dfa04a5f419412d177c2cb1**. The local NAP worktree `$HOME/Code/scale-model-collection-nap-final-20261120` at **e53ae3a57709b4caacefdf7ffc2c451bab6a484b** contains that application code plus later documentation. The code facts below were read there. Today’s production evidence belongs in PROJECT-STATE/CATALOGUE-STATE; a historical report is not a fresh runtime check.

`../staging/factory-critical-materials.json` records exact source paths, purposes, criticality, file hashes and native-output provenance. Its source paths are provenance, **not dependencies on surviving old worktrees or this chat**. Resolve the independent archived object from `../manifest/files.jsonl`:

```sh
oma_pkg=$HOME/Code/OMA-VERSTAS-HANDOFF-20261126
python3 "$oma_pkg/tools/resolve_material.py" --source $HOME/Code/scale-model-collection-nap-final-20261120/docs/CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md
```

The printed object path under `private/objects/sha256/` is the independent copy. Read/copy it with its original extension when required. Use this resolver for every absolute source below if the original path no longer exists. Restore a coherent repository from the saved Git refs/bundle before importing Python modules; do not attempt to execute isolated hash-named source objects.

Read these **exact originals**, not only this summary:

- `docs/CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md` and `backend/src/scale_model_collection/catalogue_illustration_visual_standard.py` — active visual authority.
- `docs/CATALOGUE_OWNER_WORKSPACE.md`; `catalogue_media_review.py`, `api/catalogue_authoring.py`, `api/catalogue_media.py`, `catalogue_quick_publish.py` — current application effects and safe naming.
- `docs/renovation-2026/design/R7-controlled-media-recovery-contract.md` plus R7C/D/E/F/G package documents — sealed provider-neutral registration, authority, rights, lineage and recovery.
- Historical `PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md` / `PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md` — preserve provenance and earlier corpus; their old campaign totals and role commands are not current authorization.
- Latest NAP documents under `docs/renovation-2026/{packages,reports,data,evidence}/...NAP-OWNER-REFERENCES-CLOSEOUT-20261122...` at e53ae3a. Their chronological successors outrank earlier HOLD lists for the same UUID.

## 2. Exact visual contract and the accepted camera anchor

Active standard: **`catalogue-illustration-visual-standard-v2`**. Deterministic contract checksum: **`b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda`**. The SHA of a source file is a separate value; do not confuse it with this canonical JSON contract checksum.

| Property                           | Exact active rule                                                                                                                                            |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Native master                      | Opaque PNG, exactly **1536×1024**, landscape **3:2**                                                                                                         |
| Background                         | Warm museum ivory **#F3EAD8**, RGB **243,234,216**; visually uniform                                                                                         |
| Scene                              | One complete vehicle; no road, horizon, showroom, floor texture, gradient, vignette, people, props, frames, labels or watermark                              |
| Camera                             | Moderate front three-quarter, approximately headlamp height; **nose LEFT / rear RIGHT**; natural perspective; no profile or nearly head-on substitute        |
| Visible side                       | Driver’s longitudinal side normally visible; preserve the explicit per-release right-hand-drive exceptions below                                             |
| Ordinary passenger-car calibration | Target about **69% width /56% height** of the source canvas; advisory bands65–73% /51–61%                                                                    |
| Rendered 4:3 card                  | Separate UI calibration about78% width /56% height, using **contain**; never change the master to4:3                                                         |
| Framing                            | Entire bumpers, wheels, mirrors, overhangs, antennas, beacons and service equipment remain visible; balanced breathing room, genuine proportions             |
| Light/render                       | Restrained neutral archival studio light and one soft contact shadow; full-size vehicle proportions, clean paint, no toy treatment/HDR/cinematic reflections |
| Palette/details                    | Historically supported execution; no invented graphics, letters, service markings or interchangeable fascia                                                  |

The ordinary passenger band is **advisory**. A limousine, articulated set, dump truck, rocket launcher or excavator must retain its real geometry and complete equipment. Do not stretch it to meet two percentages. Borderline metrics require an explicit visual explanation; they are not silently relabelled numeric PASS.

**The Owner’s “do it like the good Katyusha” anchor has been located and visually inspected during this transfer:**

`$HOME/Code/scale-model-collection/artifacts/renovation-2026/RKN-OPEN-SHOWCASE-PASS2-20261117/editorial/masters/GRUZ-002-ZIS151-BM13-v5.png`

SHA-256 **`d4d934f69689ccd8b504b30c2ba4fb5b5f3cf6752a349de8a97ef7fe44425467`**. This is the complete nose-left ZIS-151/BM-13 with a balanced moderate front¾ view, not the earlier near-profile or excessively frontal interpretations. Its accepted role is **camera/light/framing only**. Never copy launcher equipment, camouflage, lamps, wheel layout or markings into a different vehicle. `NAP-FIRST50-AUDIT-20261117/NAP-FIRST50-AUDIT.md`, correction packets and NAP101–150 generation receipts explicitly pin this asset. No numeric camera angle was recovered; do not invent a degree value.

Read the saved native PNG before judging a new camera. A later accepted limousine example, `NAP-OWNER-REFERENCES-CLOSEOUT-20261122/identity8/H164-nov22-a2-native.png`, was also visually inspected. Its actual prompt preserves the car and camera while specifying target width1070px and x233–1303. Those numbers are that correction’s measured composition, not a new universal contract.

Known explicit exceptions from the Owner’s messages in the preserved conversation: **Lada Riva Estate №276 nose-left with passenger side visible**; AMO-F15’s right-hand steering seen on the passenger side was accepted. These are Owner-provided decisions; their separate decision dates were not established by this file audit. Do not mirror either raster to manufacture the ordinary driver-side rule. Historical near-frontal UAZ-3741 exemption belongs to the old R4 corpus, not blanket permission for new frontal images.

### Recovered Owner input images: Start and Katyusha references

Four original message-image payloads were recovered on **26 November 2026** from the native source history. **2026-11-17T11:10:28.214Z is the timestamp of the original Owner message**, not the recovery date. They are readable independent files under this package’s `private/recovered-inputs/`, inventoried in `../staging/conversation-input-images-recovery.json` and the factory-critical inventory. Their file hashes were checked during this addendum. These are **the exact image bytes as stored in the conversation**; byte identity to the original Desktop files is not verified and must not be claimed.

| Owner filename association | Package-local recovered file                                             | Dimensions | Role and inspection                                                                                                                                                                                                             |
| -------------------------- | ------------------------------------------------------------------------ | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sddefault.jpg`            | `private/recovered-inputs/sddefault-as-stored-in-conversation.jpg`       | 640×480    | Visually inspected: green/dark-teal Start with red upper window frame, long side glazing and rear fins, left-facing side view on a road with black letterbox bands. Matches the Owner’s Start reference in the attached prompt. |
| `start_start_1_2.jpg`      | `private/recovered-inputs/start_start_1_2-as-stored-in-conversation.jpg` | 730×472    | Visually inspected: pale-blue/white Start, twin round headlamps on each side, broad slatted fascia, forward glazing and raised rear fins, photographed from a high front¾ view. Matches the Owner’s second Start reference.     |
| `0416.webp`                | `private/recovered-inputs/0416-as-stored-in-conversation.webp`           | 524×591    | Parent-associated Katyusha reference supplied in that same message; do not relabel it a Start photograph. Source recovery and local hash verified; not visually re-reviewed by this addendum.                                   |
| `151342_384955.jpg`        | `private/recovered-inputs/151342_384955-as-stored-in-conversation.jpg`   | 924×1200   | Parent-associated AL Trucks№2/ZIS-151 Katyusha cover from that same message; source recovery and local hash verified, without claiming a new factual acceptance.                                                                |

Use the Start photographs for body, glazing, fascia, fins and supported paint facts. Their profile/high camera and outdoor scenery **do not override the accepted Katyusha camera or the ivory studio contract**. Recovery does not confer conditioning rights: the existing source-role/rights rules still apply. The machine-readable reconciliation is `../staging/source-recovery-addendum.json`; no other agent’s PROJECT-STATE/CATALOGUE-STATE was edited for this addendum.

## 3. Identity, sources, donor reuse and rights

Start from the exact stable CatalogueItem UUID and release/article, not a similar-looking family. Separately identify miniature manufacturer/publisher, real vehicle marque, prototype modification, body/cab/facelift, axle/wheel arrangement, fascia/grille/lamps, bumper/overriders, windows/doors, trim, wheel/hubcap and spare-wheel position, paint/livery and service equipment. Consult the specific journal cover and miniature/packaging where appropriate. Record contradictions instead of resolving them from visual similarity.

Keep three source roles distinct:

1. **Factual/visual verification only:** magazine covers, shop photographs, packaging, Owner screenshots and research pages. Their availability or inclusion in an Owner ZIP does not grant pixel-conditioning rights.
2. **Lawful generation input:** checksum-bound own accepted/generated assets, or primary-verified images permitted by the existing rights allowlist (historical factory PD/CC0/CC BY paths). Preserve author/licence/source and actual input hash. Rights and image-quality QA are separate gates.
3. **Style calibration:** the exact own Katyusha anchor, restricted to camera/light/framing. A style reference is not identity evidence or a mechanical donor.

Latest successful NAP work used own-image editing or factual text reconstruction; foreign shop photos were facts/QA only, with **zero foreign input pixels**. Gemini comparison screenshots are analysis material, never independent maker/article authority. Keep literal Cyrillic `Н` versus Latin `H`, suffixes and frozen source keys; GAP queue IDs are not manufacturer articles.

**Reuse first:** search accepted assets in AL USSR, socialist-country continuation, Trucks, New Era, Best, service series and earlier NAP. Reuse only after comparing the exact body/execution and public suitability context. One correct master may serve several releases after separate per-release selection/suitability/publication. Never substitute a generic family donor merely to close a gap; sets of multiple distinct vehicles remain sets.

For “АЛ СССР — Лучшее”, the Owner allowed reuse without colour change when the vehicle is otherwise correct and recolouring would be wasteful. That is a bounded series decision, not permission to ignore NAP article/colour variants. If a colour change is justified and permitted, use an explicit original-generation/edit instruction and new native master/receipt; do not silently recolour an approved historical master. Current Nov20/22 campaigns used **no raster crop, pad, mirror, resample or recolour**. Preserve old attempts even when an earlier historical package used a different technical normalization procedure.

Missing references or conflicting identity produce a specific identity/source HOLD. Adequate evidence with a wrong candidate produces a visual HOLD. A rejected raster’s SHA remains blocked even after a later replacement for the same UUID is accepted.

## 4. Prompt and generation procedure

Read the exact versioned instruction block in the canonical source. Active packet builders use `canonical_style_anchor()`, `canonical_output_specification()`, and idempotent `apply_generation_instruction_block()`; the full block appears in the preserved visual-standard document. Preserve the actual dispatched prompt, not a reconstructed “equivalent” summary. Earlier NAP301–400 records explicitly distinguish reconstructed shell-prefix history from actual-dispatch receipts.

A new authorized packet should contain the UUID/release identity; input source roles and byte hashes; precise factual geometry/livery; own edit-target errors that **must change**; the narrowly scoped camera anchor; the complete canonical visual block; explicit output/no-transform requirements; planned attempt budget; and what would force HOLD. For edits, say which details are preserved and which must change. Do not accidentally condition on the wrong previous result or include all rejected versions.

Historical live mechanism: **built-in `image_gen` / imagegen**, with local referenced-image paths, opaque background and native output. Latest saved tool arguments are in `mechanical5/sealed/*-tool-args.json`, `next7/sealed/`, identity8 preseal files and raw prompt TXT files. A specific reproducible model version, seed or universal quality parameter is **not established** by these receipts; old symbolic `configured-built-in-model` metadata is not a pinned model. Discover the new chat’s actual available image tool and read its skill before generation. Do not invent an API key, provider adapter, seed, resolution option or promise identical pixels.

Before each call, seal the exact prompt/tool arguments and input hashes. After the call, preserve generator-native output immediately in a project-independent archive, recording source path, copied-native path, SHA, dimensions, mode, actual call index and `transforms: []`. Keep the original as well until independently verified. A wrong canvas is not repaired by silent crop/pad/resize under the latest native-only campaign contract.

**Retries are bounded and authorization-specific.** Historical factory default was one initial plus two corrections. Nov20 separately authorized two additional results per each of16 visual HOLD. Nov22 initially planned two per UUID and recorded four bounded extensions to a third result for H2411T, H745, ZIS-6/literalН-2681 and GAP021. Recovery suffixes like “recovery7” are historical labels, not seven calls under the current authorization. Do not carry these exhausted budgets into a new wave or auto-retry after HOLD.

Latest source package local check on26Nov verified **41/41 native generator originals byte-equal to independent project copies**, and all **21 selected final master SHA** resolve to those copies. All26 unpacked Owner reference files match their recorded original member hashes. The original Desktop `NAP 22.11.zip` container is now missing; its recorded SHA and26 exact payloads remain preserved. The previously sealed evidence ZIP contains those payloads, not the missing original input ZIP container. This distinction must remain in the final manifest.

## 5. Mandatory technical and visual QA

Use the pure `inspect_visual_standard_raster(path)` function from the exact current source. It performs no database/storage writes. Exact canvas, opacity, complete decode, actual file type and SHA are hard checks. Background checks sample a192px-wide perimeter: mean delta≤15, p95≤28 and corner-patch spread≤12. Foreground segmentation and car-size bands are deliberately advisory. A detected margin below1% is clipping fail,1–2% requires review, otherwise pass; pale paint/shadows/equipment need visual judgment.

Record the structured `ManualVisualStandardAssessment`: compliant orientation or explicit exemption/reason, headlamp-height camera, complete vehicle, balanced frame, restrained catalogue lighting, uniform background and comparison to lateV2/R4. Then record **separate** exact historical facts. A high semantic score cannot replace camera/identity review.

Inspect the full-size actual PNG alongside the exact source evidence and accepted anchor. Compare body/cab geometry, front and side treatment, wheel count, spares, trim, equipment and markings. Review a sheet for consistency plus individual full images for details. A second agent’s review is independent within the team, not an external user acceptance. A producer PASS is not root adoption or Owner publication authority.

Preserve all QA decisions chronologically, including a later HOLD that supersedes an earlier PASS. The separate blocked-SHA register prevents an old “good” receipt from re-authorizing a rejected binary.

## 6. Publication, replacement and resume — exact item, exact bytes

Current accepted manual path is Owner/Admin’s application workflow, independent of the historical factory planner:

1. Verify the actual signed-in actor and correct target UUID; read current record, lock version, selected/public media and history. Freeze the authorized cohort and exclusion/before-state set.
2. From `/ru/catalogue/media?catalogueItemId=<uuid>` (EN equivalent), upload the exact accepted PNG using its stable `client_request_id`. Declare **generated prototype illustration**, appropriate exact/base/family granularity, own rights and a durable evidence/provenance note.
3. Upload goes to quarantine; finalization is CSRF/origin protected and repeat-safe. Worker decodes, validates, strips metadata, retains the private original and creates registered derivatives. Await processing; no manual object-store write replaces this flow.
4. Separately record technical approval, explicit item selection and item suitability. Bind each decision to current selection fingerprint, exact media SHA and item lock version. Upload or approval alone is not publication.
5. Inspect the exact readiness token and explicitly publish that item. The server rechecks and appends a checkpoint binding media, selected version, decision, rights, derivative manifest and image-significant facts. Preserve its event/history IDs.
6. Verify anonymous RU **and** EN DTOs plus actual registered WebP bodies: mediaID, decode, dimensions, SHA, MIME and noEXIF/GPS/XMP. Check the exact thumbnail/gallery/detail variants. Verify protected outside-scope UUID/media/source/history/personal-link state. Owner-session screenshots are not anonymous-access proof.

Preparation or technical approval of a different candidate does not replace a still-valid frozen public image. New bytes cut over only through their own suitability/publication checkpoint. Explicit revocation, changed image identity or lost authorization can legitimately withhold the old image; do not promise unconditional availability after those actions. Prior originals, derivatives, rejected attempts and history remain retained after successful replacement. Rollback is a new audited Owner selection/suitability/publication of a valid prior candidate, not an overwrite or deletion of storage/history.

The optional current **Save and publish / Quick Publish** stores a durable exact Owner intent and advances the same separate audit facts. It is not a bypass of QA/rights/selection. A draft requires explicit version-bound opt-in for record publication. For this migration, neither manual publication nor Quick Publish is allowed.

On timeout, first find the already-created exact request/media/SHA and its durable status. Do not repeat upload or approval blindly. H2411T Nov22 and GAP012 Nov20 provide successful examples of continuing only remaining effects after fresh guard/lock checks. Preserve reservation, guard expiry, root-accepted SHA, actor, request IDs and before/after proof. Recheck current state after interruption; a stale historical pin is not a current mutation token.

## 7. Current application limits and permissions

At application baseline2d7afe9, Owner/Admin alone uploads shared Catalogue media and makes approval/selection/suitability/publication or canonical changes. Reviewer is read-only for those product effects; bounded R7 recommendations do not confer publication authority. Community Moderator alone and ordinary collectors have no shared-upload permission. Personal `Media` is a separate owner-scoped aggregate.

**The historical50-upload-intents-per24h limit is absent from the current Owner upload implementation.** It remains visible in old checkout8239b49; do not apply that obsolete warning to the current baseline. The active-candidate count per item/submitter is still enforced through `media_max_photos_per_item` with `CATALOGUE_MEDIA_ACTIVE_CANDIDATE_LIMIT_REACHED`.

Code defaults (not a fresh assertion about overridden production settings): max input20MiB, max50,000,000 pixels, max dimension12,000, active candidates per item10, upload expiry24h; upload grant300s (allowed30–900), read grant60s (allowed15–300). Owner is not exempt from resource, format, rights, stale-state or active-candidate bounds. Do not invent daily generation-credit availability. Read actual runtime-safe settings/capabilities only through an authorized current route before a new wave.

## 8. Native master, derivatives, privacy and protected material

Normal `media_processing.py` uses Pillow13.0.0 / pillow-heif1.5.0 in the saved lockfile, Python3.14. It fully decodes, orients EXIF, normalizes colour and emits fresh WebP with **quality82, method6, exact=True** while preserving aspect using LANCZOS thumbnailing. Registered bounds are thumbnail320×320, gallery960×960, detail1600×1600. For a1536×1024 master, observed Nov22 outputs are **thumbnail320×213, gallery960×640 and detail1536×1024**. The canonical packet’s generic “WebP960 maximum edge” wording is less specific than this actual registered-variant pipeline: gallery uses960, while detail retains1536 here. Preserve both source statements and use the current registered variant manifest; do not manually downsample every detail to960 or crop a master. Do not confuse an older export-only crop helper with production master preparation.

Storage prefixes distinguish private personal media, Catalogue quarantine/original/derivatives and factory candidates. Never publish an original storage key or a persistent public private-original URL; signed URLs expire. Preserve original filenames privately but strip metadata/private filenames from guest projection. Existing own-collection portable export and Owner’s bounded technical source/material export remain separate authorized scenarios.

Factory changes never replace a user’s personal photos, change collection/item public consent or publish an old gallery. Catalogue fallback does not become a personal `Media` row. Treat every existing manual/user-supplied Catalogue image and every outside-cohort UUID as protected until an explicit exact replacement authorization and provenance review say otherwise. No complete global UUID denylist of user-supplied Catalogue images was recovered in this bounded audit; do not infer that an unlisted record is free to replace. New work must use a positive exact allowlist and preserve the complement.

No watermarks or user-facing image-download buttons are introduced by this workflow. Do not remove an owner’s own pre-existing signature from an uploaded photo. Browser-native save behavior is ordinary browser behavior; do not implement a fake block. Existing export/Owner source operations are preserved.

## 9. Safe RU/EN naming now

Use audited Owner authoring with current `expected_lock_version`, editing **`display_name_ru` / `display_name_en`** and additive aliases. Canonical source `name`, UUID, original source records and history remain stable; do not update raw SQL or rewrite a media fingerprint by hand.

Current2d7afe9 `api/catalogue_authoring.py` classifies a normalized diff containing display titles and only editorial fields (descriptions, display_order, prototype production-year text/source) as editorial. It rejects active Quick Publish/R7 work with `CATALOGUE_AUTHORING_MEDIA_WORK_ACTIVE`. For an already-valid independent public image, `editable_item_publication()` + `continue_item_publication()` append a successor checkpoint for **the same exact previously published selection, decision, media SHA and derivative fingerprints**, even if a different candidate is currently selected administratively. It refuses to resurrect a stale prior event. Repeating identical values produces no extra change.

Changing **prototype_model** or **colour_name** invalidates suitability; changing article/issue/taxonomy/other image-significant facts is not a harmless title edit. Inspect consequences and re-review/re-publish as required. Do not carry the old blanket “a rename always removes publication” restriction into the new chat, and do not stretch editorial continuation to approve a different vehicle. Verify RU/EN public names and unchanged exact media after any later authorized edit.

## 10. Chronological state: closed visual gaps versus remaining identity caveats

Historical progression, not today’s independent production census:

- Final48/Nov20 documented unresolved source/visual entries.
- Nov20 Visual16 retry wave published15 and left H921 visual plus20 source HOLD; those lists remain immutable evidence.
- **Nov22 Owner references closeout superseded those image gaps:21/21 published, NAP548/548 public primary images,0 image gaps in that scope.** It did not prove every article is unique or resolve every metadata bridge. Consult CATALOGUE-STATE for today’s anonymous readback before choosing any next work.

| Record                                             | Latest documented image result22Nov                                                                                                   | Rejected older SHA that remains blocked                                                                                          | Residual identity caveat                                                                       |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| H553B, UUID25a2efaa-b218-457e-a5e6-80e10c346acf    | final2 published; media4adc36c1-ce4d-5ace-b8eb-c3d9938a5219; master`da640e7a54913f549ba53cc9265ce2843925c8e0b81649d8b1be5b91497cb230` | `d4aac247442cabe08616bf202e00f0d5941f76821e1bddb9dba0f943f2f2201f` (missing thin horizontal chrome radiator crossbar)            | Brown/mustard terminology was not normalized or used to rename the record                      |
| H717-DIS, UUIDd427db8f-80ac-4594-9565-f47eb2b4ead0 | final2 published; media8edd6bcf-4751-561a-9028-34ee4b7dbd49; master`97e2f453921b1943f4523c59f13be5457bc8ad6850020d35aa1201418fbe13ac` | `4433e8f36d72cfb62d13de04bee9e3c263b86e4dc5d10e1e988fea3864c96e28` (wrong broad grille, missing badge/lamps/wiper/mirror detail) | MeaningDIS / physical distinction fromH717 remains unproved; no merge or global alias was made |

Other retained source caveats include literalН-2681 green versus LatinH2681 blue code mapping, H262A/B shade terminology, P101B packaging carrying onlyP101, retailer disagreement forH2561, and GAP020/021 null manufacturer articles. Their accepted image executions do not authorize metadata invention. Source-qualification document and row-linked root receipts give exact reasons.

## 11. Commands and resumption boundaries

The saved `backend/pyproject.toml` and `backend/uv.lock` define the real tools and versions. After restoring a coherent verified checkout and its **isolated intended environment**, CLI `--help` and pure file/hash/raster checks may be used. Even read-only database commands require the correct environment; never let a default database become a scratch target.

```sh
oma_repo=$HOME/Code/scale-model-collection-nap-final-20261120
uv run --frozen --project "$oma_repo/backend" smc-illustration-factory --help
uv run --frozen --project "$oma_repo/backend" smc-r7-order --help
uv run --frozen --project "$oma_repo/backend" smc-r7-handoff --help
uv run --frozen --project "$oma_repo/backend" smc-r7-register-candidate --help
```

These examples were derived from the actual parser/entry-point source; no generation/registration command was run for this transfer. `smc-illustration-factory` exposes metrics/workload/campaign-summary/review-bundle/export-evidence and legacy preview/planning commands. Do not append `--apply` or resume an old backlog as a migration check.

**Current code explicitly retires `smc-illustration-factory record-candidate --apply`.** Eligible sealed R7 results use `smc-r7-register-candidate --request <exact-json>` with separate explicit confirmation for effects. R7 order/handoff/ingress/dispatch/registration are bounded authority-bearing operations, not universal shell shortcuts. A dry-run is not permission to consume a grant; source packet, current authority, rights, attempt/input hashes, schema and result integrity must match. Manual Owner upload remains independent of R7.

For a future authorized wave: read the newest per-UUID ledger and current public state; exclude completed/protected entries; verify source identity and donor; freeze a small exact batch with budget and current before-state; seal input/prompt; generate and copy native output; perform technical plus independent factual/visual QA; root adopt; use supported Owner actions; anonymous-read back all variants; append evidence and update current status. If interrupted, resume the same exact candidate after current-state inspection instead of recreating it.

## 12. Transfer acceptance and known gaps

The independent new chat must resolve the exact contract, Katyusha PNG, selected/latest rejected-master maps, raw prompts,41 native provenance pairs,26 Nov22 source payloads, four recovered Nov17 conversation input images and current code from the archived manifest; visually compare the camera anchor; and explain the safe publishing/naming/resume rules **without calling a generator or publishing a test item**. Validate file hashes and semantic coverage separately. Readability/hash equality alone is not proof that all relevant chat decisions were extracted.

Explicit gaps: missing originalDesktopZIP container (26 payloads survive with verified hashes); original Desktop byte identity of the four recovered Nov17 message images remains unverified, although their exact conversation-stored payloads now exist independently; no reproducible generator model/seed guarantee; no numeric camera-angle value; no global recovered user-Catalogue-image denylist; live overridden resource settings/available generation credits are not established by this local code audit. The Start reference content is recovered and must not remain labelled lost merely because its former Desktop path is absent. Original sources and old summaries that still sayH553B/H717-DIS are HOLD must be read with the later Nov22 closure. Do not delete the old chat, source files or generated-image tree on the basis of this runbook alone; independent transfer acceptance and the full history/source archive remain separate gates.
