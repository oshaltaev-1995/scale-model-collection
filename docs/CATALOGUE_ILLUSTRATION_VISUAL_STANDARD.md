# Catalogue Illustration Visual Standard

## Status and authority

`catalogue-illustration-visual-standard-v2` is the single active visual contract for future OMA
VERSTAS Catalogue illustration work. It keeps the accepted late V2/R4 museum presentation while
adopting the Owner's 2026-11-10 Saratov-line framing calibration. Historical v1 packets and media
remain immutable.

R7 is included in the next accumulated release through a new bounded provider-neutral integration.
This visual standard is one versioned QA input to that contract, not generation authority and not a
publication decision. R7 may replace it only through an explicit versioned standard/checksum; old
attempts retain the standard version under which they were assessed.

The historical evidence is:

- `docs/PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md`: V2 fixed the museum-catalogue viewpoint,
  complete-vehicle framing, ivory backdrop, archival studio lighting and restrained rendering;
- `docs/PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`: R4 resolved viewpoint ambiguity to
  nose-left / rear-right / driver-side-visible, prohibited raster mirroring and retained 176
  canonical images plus one documented near-frontal exemption;
- `artifacts/catalogue-illustration-factory/r4-audit/approved-index.json`: ignored local evidence
  for accepted late-campaign examples and their checksums;
- `reference/catalogue/catalogue-illustration-style-audit-v1.json`: source-controlled read-only
  classification of the latest Saratov and related candidates.

Older V1 outputs and early experiments remain immutable evidence, not active style authority. This
contract is forward-only: it does not rewrite, demote or silently normalize historical approved
media.

## Canonical contract

### Canvas and background

- PNG master: exactly **1536 × 1024 pixels**, opaque, 3:2 landscape.
- The source master is 3:2; the frontend's 4:3 presentation frame is a separate display concern.
- Background: visually uniform warm museum ivory **`#F3EAD8`**.
- No scenery, road, showroom, floor texture, horizon, gradient, vignette or coloured background
  variation.
- Only a restrained, realistic contact shadow below the vehicle.

### Orientation and camera

- Front three-quarter at approximately headlamp height.
- Nose/front on the **left** of the canvas; rear on the **right**.
- Driver's longitudinal side visible.
- Natural perspective without wide-angle distortion.
- Never horizontally mirror a completed raster. A genuine exception requires an explicit recorded
  reason and approval.

### Scale and framing

- One complete, visually centred vehicle with balanced breathing room.
- All bumpers, wheels, mirrors, overhangs, roof signs, beacons, antennas and service equipment must
  remain visible.
- For ordinary passenger cars, target approximately **69% of canvas width** and **56% of canvas
  height**. The automated advisory band is 65–73% width and 51–61% height.
- The separate 4:3 Catalogue-card calibration is approximately 78% of card width and 56% of card
  height. It is measured in the rendered UI and is not achieved by distorting the source raster.
- Those percentages are calibration guidance, not blind hard-rejection thresholds. Vehicle type,
  genuine proportions and tall equipment take priority, but extreme whitespace, clipping and
  oversized subjects require review.

### Lighting and rendering

- Neutral, restrained archival catalogue lighting and consistent colour temperature.
- Clean paint, legible detail and realistic full-size vehicle proportions.
- No cinematic contrast, HDR, excessive gloss, dramatic reflections, filters or toy-like finish.
- Historically verified factory/service palette only; no invented graphics, letters or symbols.

Historical identity remains independent of style conformance. Body, generation, fascia, lamps,
grille, bumpers, trim, wheels/hubcaps, windows, service livery and equipment still require factual
evidence review. A technically perfect image does not become historically verified automatically.

### Subject identity acceptance

Before accepting a master, record positive feature matches between the actual full reference
images and the actual full output. Name the defining geometry for that prototype: cab and bonnet
shape, grille layout, the panel containing each lamp, window/door sequence, stock versus stretched
body proportions, and visible service equipment. A generic checklist such as “rectangular lamps,
three axles, angular cab” is insufficient. Uncertain defining features keep the image under review.

Limits on exact casting, paint or hidden mechanisms do not waive visible structural mismatches.
Canvas, framing, SHA, publication and WebP checks are separate evidence and cannot prove subject
identity. After an Owner-reported identity failure, compare the corrected output independently
against the references a second time before publication. Record withdrawal of the affected old
master's subject approval and its SHA, preserve history, and accept only the reviewed replacement.
This strengthens factual review without changing the canonical raster/style version or checksum.
The [MiniGrad correction record](renovation-2026/reports/2026-11-30-MINIGRAD-THREE-CORRECTIONS.md)
identifies three withdrawn masters and their reviewed replacements; it supersedes their old subject
approvals while retaining the original evidence.

### Actual reference inputs and generation mode

For the Owner's reference-redraw workflow, use reviewed vehicle/model images as actual geometry
inputs to the generator, then create the new catalogue illustration under the canonical camera,
background and framing contract. Record each dispatched input's path, SHA and role. Viewing a
photograph and translating it into text does not constitute photo-conditioning. A call without any
dispatched image inputs is `research_grounded_text_only`. Editing only an earlier generated image
does not establish that the real prototype photographs were supplied. A style anchor is not a
substitute for geometry references.

Do not impose zero external image inputs as a blanket batch default. Qualify usable inputs under
the applicable source/rights rules and the Owner's instructions. If a particular reference cannot
be supplied, seek a suitable alternative or report an unresolved input gap; do not silently replace
the requested workflow with text-only generation. Any text-only exception must be explicit in the
job scope before generation and clearly identified in its report. The
[reference-input audit](renovation-2026/reports/2026-11-30-FACTORY-REFERENCE-INPUT-AUDIT.md)
records the earlier mismatch between the expected workflow and actual dispatched arguments.
The [quality revalidation queue](renovation-2026/reports/2026-11-30-FACTORY-QUALITY-REVALIDATION.md)
records current masters with confirmed defects, unresolved references and outstanding individual
checks. Consult its latest status before reuse; historical technical/publication PASS does not
clear a flagged subject mismatch or all variants sharing that master.

## Reusable generation instruction block

The application appends the following versioned block to every active V2, R4 and research-grounded
text-only packet. The implementation is
`backend/src/scale_model_collection/catalogue_illustration_visual_standard.py`.

```text
Canonical visual standard: catalogue-illustration-visual-standard-v2
Canonical visual standard checksum: b171d79ba72e40b4f0a85ccccff3946feb7883127c4dd6e907f81d360b97edda
Canvas: 1536×1024 pixels exactly, 3:2 landscape; no crop
Viewpoint: front three-quarter at approximately headlamp height; vehicle nose on canvas left, rear on canvas right, driver's longitudinal side visible; never mirror a finished raster
Framing: one complete vehicle, visually centred; ordinary passenger-car target approximately 69% canvas width and 56% canvas height (65–73% × 51–61% advisory band); never distort proportions to meet a numeric target; preserve all mirrors and service equipment
Background: uniform warm museum ivory #F3EAD8; no gradient, vignette, horizon, floor texture, scenery, showroom, road or coloured variation
Lighting: neutral restrained archival studio illumination with one soft realistic contact shadow; no dramatic reflections, cinematic contrast or HDR
Rendering: precise premium museum-catalogue illustration, realistic full-size vehicle proportions, clean paint and consistent restrained detail; never toy-like
```

Historically sensitive work must additionally separate geometry references from livery references,
bind every generation-conditioning input to the existing licence allowlist and record factual
uncertainties. Owner-supplied or third-party images may be consulted as verification evidence, but
their pixels may be supplied to generation only when the existing rights policy permits it.

## Reconciled prompt discrepancies

Before this recovery, active prompt builders repeated similar but non-identical fragments:

| Previous active behavior                                                                                                              | Recovered behavior                                                                                           |
| ------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `1536×1024 landscape preferred`                                                                                                       | exact 1536×1024 opaque 3:2 contract                                                                          |
| v1 recovered 80–88% width and natural 55–75% height calibration                                                                       | v2 applies the Owner's 69% × 56% canvas target and records the separate 78% × 56% 4:3 card calibration       |
| R4 added orientation metadata but did not guarantee that the prompt contained the full style block                                    | R4 now carries the common version, style anchor, output specification and idempotently appended prompt block |
| Text-only research duplicated weaker scene/framing wording                                                                            | text-only packets consume the same canonical style/output helpers                                            |
| Technical QA accepted any raster with a minimum dimension of 768 and treated transparent or broadly neutral backgrounds as acceptable | factory imports now require the exact canvas and canonical ivory border/background                           |
| Crop QA only checked an approximate 2% margin                                                                                         | canonical QA records scale and margins, rejects clipping and routes borderline cases to review               |
| High average semantic score could hide missing orientation/style review                                                               | a missing or uncertain canonical manual review can no longer auto-pass                                       |

The original V1 feasibility path remains historical and unchanged. New factory candidate imports and
R4 replacements enforce the recovered standard. Previously recorded binaries and QA are not
retroactively rewritten.

## Enforcement boundary

Reliable automated checks:

1. exact width, height, opacity and aspect contract;
2. border/corner consistency against `#F3EAD8`;
3. coarse foreground bounding box, scale and margins;
4. clipping and excessive-whitespace warning/failure.

Mandatory structured visual review:

1. nose-left orientation or documented exemption;
2. camera height and natural perspective;
3. complete-vehicle visibility and balanced framing;
4. restrained lighting, uniform background and consistency against late V2/R4 examples;
5. historical identity and release-specific execution.

Subject segmentation is intentionally advisory: pale paint, soft shadows and roof equipment make a
fully automatic geometric verdict unreliable. The manual assessment is stored separately from
semantic vehicle scores so visual style cannot masquerade as factual verification.

## Recent-candidate audit and correction

The exact checksums, raster metrics and reasons are in
`reference/catalogue/catalogue-illustration-style-audit-v1.json`. The compact ignored owner-review
sheet is:

`artifacts/catalogue-recovery-saratov-continuation/visual-standard-audit-v1/catalogue-style-drift-contact-sheet-v1.jpg`

The historical v1 classification was produced before the new Owner framing calibration. The bounded
recalculation and local staging are recorded in
[`CATALOGUE_RECOVERY_V2R4_CORRECTION.md`](CATALOGUE_RECOVERY_V2R4_CORRECTION.md) and
`reference/catalogue/catalogue-v2r4-correction-v1.json`.

Updated result:

- retained without change: A2, A8, A14, A17, A23 and A26;
- technically normalized append-only: A13;
- regenerated once and then technically canvas-normalized: A3, A4, A5, A6, A19 and A12;
- no automatic retries and no missing-owner-reference blocker;
- all seven staged media remain `pending_review` in the isolated local visual Catalogue;
- A19 was reconstructed nose-left, never mirrored;
- A4/A6 are split candidates and cannot remap their CatalogueItems until explicit approval;
- every release remains pending historical owner review; no candidate was promoted to
  `VERIFIED_EXACT` or public eligibility.

Production media, production mappings and public Catalogue eligibility were not changed. Public
Catalogue media remain fail-closed under the Recovery 1 policy.

## Operational use

Future bounded generation must:

1. start from the candidate's factual dossier and lawful inputs;
2. use accepted late V2/R4 assets as visual calibration without overwriting them;
3. include the shared instruction block automatically;
4. record raster QA plus the structured manual visual assessment;
5. preserve every prior attempt, checksum and moderation decision;
6. stop for evidence review when style and identity evidence conflict.

The active packet records both the version and the deterministic SHA-256 of the canonical JSON
contract. The source master remains an opaque 1536×1024 PNG; normal Catalogue processing emits the
public WebP derivative. A later standard never changes the version/checksum of an existing sealed
packet.

This document does not authorize a new batch, unrestricted planner, normalization run, media
publication, production change, push or deployment.
